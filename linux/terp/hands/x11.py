"""Real keys and the real mouse on X11, through the XTEST extension. Needs python-xlib, and works on every X11 desktop without any permission.

Text is typed as the keyboard in use has it. What is not on that keyboard (é on an American one, 漢, 😀) gets a key that means nothing on it, for as
long as it takes. All such keys are given out at once and not used for something else before the program has read what was typed, because programs look up
what a key means when they get to it, not when it is pressed. They are taken back a moment later.

What goes down always comes up again: after an error, after "stop", and through a small helper also when TerpPilot is ended in the middle of a press.
"""
from __future__ import annotations

import contextlib
import subprocess
import sys
import threading
import time
import unicodedata
from pathlib import Path
from typing import Any, Callable

from ..core import Trouble, quote
from ..desktops import x11 as desk
from . import combo as keys_

BUTTONS = {"up": 4, "down": 5, "left": 6, "right": 7}
SHIFT, LOCK, MODS = 1, 2, 0xff & ~2
IDLE = 2.5                                  # seconds until borrowed keys are given back


class X11Hands:
    name = "x11"

    def __init__(self, check: Callable[[], None] | None = None):
        self.check = check or (lambda: None)        # asked again and again. It ends what runs here by raising Halt
        self._lock, self._d = threading.RLock(), None
        self._timer: threading.Timer | None = None
        self._helper: subprocess.Popen | None = None
        self._start()

    @staticmethod
    def here() -> bool:
        if not desk.on_x11():
            return False
        try:
            d = desk.connect()
            try:
                return bool(d.has_extension("XTEST"))
            finally:
                d.close()
        except Trouble:
            return False

    def _start(self) -> None:
        self._d = d = desk.connect()
        if not d.has_extension("XTEST"):
            self._d = None
            d.close()
            raise Trouble("this X server does not let programs press keys (it has no XTEST)")
        d.xtest_grab_control(True)                  # a program that holds the server for a moment does not hold up our keys
        self._root = d.screen().root
        self._down: list[tuple[str, int]] = []      # ("k", keycode) and ("b", button), in the order they went down
        self._lent: dict[int, int] = {}             # keycode -> the keysym it stands for now
        self._used: dict[int, float] = {}
        self._pings = 0
        self._typed: Any = None                     # the window that got text last
        self._xkb = _Xkb(d)

    def close(self) -> None:
        with self._lock:
            if self._timer:
                self._timer.cancel()
            if self._d:
                with contextlib.suppress(Exception):
                    self._let_go()
                    if self._lent:
                        self._read(.3, at=self._typed)
                    self._give_back()
                    self._d.sync()
                    self._d.close()
            self._d = None
            if self._helper:
                with contextlib.suppress(Exception):
                    self._helper.stdin.close()
                    self._helper.wait(2)
                self._helper = None

    # ---- the smallest parts ----

    def _fake(self, what: str, n: int, on: bool) -> None:
        from Xlib import X
        if on:
            self._note(f"+{what}{n}")
            self._down.append((what, n))
        self._d.xtest_fake_input({"k": (X.KeyRelease, X.KeyPress), "b": (X.ButtonRelease, X.ButtonPress)}[what][on], n)
        if not on:
            with contextlib.suppress(ValueError):
                self._down.remove((what, n))
            self._note(f"-{what}{n}")

    def _go(self, x: float, y: float) -> None:
        from Xlib import X
        self._d.xtest_fake_input(X.MotionNotify, 0, root=self._root, x=max(-32768, min(32767, round(x))), y=max(-32768, min(32767, round(y))))
        self._d.flush()

    def _let_go(self) -> None:
        """The last one down comes up first."""
        for what, n in reversed(self._down[:]):
            self._fake(what, n, False)
        self._d.sync()

    def _rest(self, seconds: float) -> None:
        self._d.flush()
        end = time.monotonic() + seconds
        while True:
            self.check()
            left = end - time.monotonic()
            if left <= 0:
                return
            time.sleep(min(.015, left))

    def _note(self, line: str) -> None:
        """For the helper, who lets go if this program is ended in the middle."""
        if self._helper:
            try:
                self._helper.stdin.write(line.encode() + b"\n")
            except (OSError, ValueError):
                self._helper = None

    def _guard(self) -> None:
        """Starts the helper. A short press does without it."""
        if self._helper and self._helper.poll() is None:
            return
        with contextlib.suppress(OSError):
            code = "import sys; sys.path.insert(0, sys.argv[1]); from terp.hands.x11 import helper; helper()"
            self._helper = subprocess.Popen([sys.executable, "-c", code, str(Path(__file__).resolve().parents[2])], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, bufsize=0, start_new_session=True, cwd="/")
            for code in self._lent:
                self._note(f"+m{code}")
            for what, n in self._down:
                self._note(f"+{what}{n}")

    # ---- the keyboard as it is now ----

    def _learn(self) -> None:
        """Reads the layout again. It may have been switched since."""
        d = self._d
        low, high = d.display.info.min_keycode, d.display.info.max_keycode
        self._map = {low + n: list(row) for n, row in enumerate(d.get_keyboard_mapping(low, high - low + 1))}
        self._wide = max(4, max(map(len, self._map.values())))
        rows = d.get_modifier_mapping()
        self._mods = {k: 1 << n for n, row in enumerate(rows) for k in row if k}
        for code, sym in list(self._lent.items()):
            if self._map.get(code, [0])[0] != sym:          # somebody set a new layout, and ours is gone with the old one
                self._forget(code)
        self._spare = [k for k, row in self._map.items() if not any(row) and k not in self._mods or k in self._lent]
        self._spare = [k for k in self._spare if k > 8] or self._spare      # 8 is no key at all on Linux, and some programs know that
        self._group = self._xkb.state()[2] if self._xkb.there else self._root.query_pointer().mask >> 13 & 3
        self._chars: dict[str, tuple[int, int]] = {}
        third = self._key_of(0xfe03) if any(self._mods.get(k) for k in self._where(0xfe03)) else 0
        self._third = third
        for code, row in self._map.items():
            if code in self._lent or self._group > 1:       # with a third layout in use, all of it goes through borrowed keys
                continue
            row = row + [0] * (8 - len(row))
            at = self._group * 2
            if not any(row[at:at + 2]):
                at = 0                                      # this key has the same meaning in all layouts
            for level, sym in enumerate((row[at], row[at + 1], *(row[4 + at:6 + at] if third else ()))):
                c = _char(sym)
                if c and (c not in self._chars or (code == 94, level) < (self._chars[c][0] == 94, self._chars[c][1])):      # 94 is a key that many keyboards don't have
                    self._chars[c] = (code, level)
        self._chars.pop("\0", None)

    def _where(self, sym: int, at: tuple[int, ...] = (0,)) -> list[int]:
        return [k for k, row in self._map.items() if any(n < len(row) and row[n] == sym for n in at)]

    def _key_of(self, sym: int) -> int:
        return next(iter(self._where(sym) or self._where(sym, (2, 1, 3))), 0)

    def _mod_key(self, name: str) -> int:
        for sym in {"ctrl": (0xffe3, 0xffe4), "alt": (0xffe9, 0xffea), "shift": (0xffe1, 0xffe2), "super": (0xffeb, 0xffec), "altgr": (0xfe03, 0xff7e, 0xffea)}[name]:
            if k := next((k for k in self._where(sym) if self._mods.get(k)), 0) or self._key_of(sym):
                return k
        raise Trouble(f"this keyboard has no {name} key")

    def _borrow(self, syms: list[int]) -> dict[int, int]:
        """Gives each of these a key of its own: keysym -> keycode. There may not be more of them than spare keys."""
        out = {s: k for k, s in self._lent.items() if s in syms}
        new = [s for s in dict.fromkeys(syms) if s not in out]
        if new:
            free = [k for k in self._spare if k not in self._lent]
            old = sorted((k for k in self._lent if k not in out.values()), key=lambda k: self._used.get(k, 0))
            if len(new) > len(free) + len(old):
                raise Trouble("this keyboard has no spare key for that character")
            if len(new) > len(free):
                if self._read(10, at=self._typed) is False:         # the program has to be done with what these keys meant before
                    raise Trouble("the program does not keep up with the typing, so I stopped")
            # Neighbours go in one message: programs read the whole keyboard again after each.
            took, runs = sorted((free[::-1] + old)[:len(new)]), []
            for code, sym in zip(took, new):
                if runs and runs[-1][0] + len(runs[-1][1]) == code:
                    runs[-1][1].append([sym] * self._wide)
                else:
                    runs.append((code, [[sym] * self._wide]))
                self._note(f"+m{code}")
                self._lent[code], out[sym] = sym, code
            self._guard()
            for first, rows in runs:
                self._d.change_keyboard_mapping(first, rows)
            self._d.sync()
        now = time.monotonic()
        for s in syms:
            self._used[out[s]] = now
        self._later()
        return out

    def _forget(self, code: int) -> None:
        self._lent.pop(code, None), self._used.pop(code, None)
        self._note(f"-m{code}")

    def _give_back(self) -> None:
        runs: list[list[int]] = []                          # in as few messages as can be: Openbox needs a tenth of a second after each, and shows no new window meanwhile
        for code, sym in sorted(self._lent.items()):
            if not _is(self._d, code, sym):
                self._forget(code)
            elif runs and runs[-1][-1] == code - 1:
                runs[-1].append(code)
            else:
                runs.append([code])
        for run in runs:
            self._d.change_keyboard_mapping(run[0], [[0] * self._wide] * len(run))
            for code in run:
                self._forget(code)
        self._d.sync()

    def _later(self) -> None:
        if self._timer:
            self._timer.cancel()
        self._timer = threading.Timer(IDLE, self._idle)
        self._timer.daemon = True
        self._timer.start()

    def _idle(self) -> None:
        with self._lock:
            if self._d is None or not self._lent:
                return
            if self._used and time.monotonic() - max(self._used.values()) < IDLE - .2:
                return self._later()
            with contextlib.suppress(Exception):
                if self._read(.5, at=self._typed) is False:
                    return self._later()            # it hangs, and has not read them yet
                self._give_back()

    # ---- whether the program keeps up ----

    def _top(self, at_all: bool = True) -> Any:
        """The window that gets the keys, or None. `at_all`: also one that the window manager does not know."""
        f = self._d.get_input_focus().focus
        if isinstance(f, int) or f.id == self._root.id:
            return None
        state = self._d.intern_atom("WM_STATE")
        w = f
        for _ in range(12):
            if w.get_full_property(state, 0):
                return w
            w = w.query_tree().parent
            if not w or w.id == self._root.id:
                break
        return f if at_all else None

    def _settled(self) -> Any:
        """The same, once it is there. While a window comes or goes, the keys belong to nobody for a moment."""
        end = time.monotonic() + .2
        while not (w := self._top(False)) and time.monotonic() < end:
            time.sleep(.005)
        return w or self._top()

    def _moved(self, to: Any) -> bool:
        """Another window has the keys now, and not the one that got them so far."""
        now = self._top(False)
        if to and now and now.id == to.id:
            return False
        now = self._settled()
        return (now and now.id) != (to and to.id)

    def _read(self, patience: float, sure: bool = True, at: Any = None) -> bool | None:
        """Waits until the program in front, or that of the window `at`, has read all keys so far. It answers a ping in the order things came in. False: not yet.
        None: it never says, or it is gone. `sure`: then it gets a little time."""
        from Xlib import X, error
        from Xlib.protocol import event
        d = self._d
        with contextlib.suppress(error.XError):
            w, ping = at or self._top(), d.intern_atom("_NET_WM_PING")
            if not w:
                return None
            speaks = w.get_full_property(d.intern_atom("WM_PROTOCOLS"), 0)
            if speaks and ping in speaks.value:
                self._pings = self._pings % 0x7ffffff0 + 1
                self._root.change_attributes(event_mask=X.SubstructureNotifyMask | X.StructureNotifyMask)      # Qt answers to the second one
                try:
                    w.send_event(event.ClientMessage(window=w, client_type=d.intern_atom("WM_PROTOCOLS"), data=(32, [ping, self._pings, w.id, 0, 0])))
                    d.flush()
                    end = time.monotonic() + patience
                    while (left := end - time.monotonic()) > 0:
                        self.check()
                        if not d.pending_events():
                            desk.select.select([d.fileno()], [], [], min(left, .02))
                            continue
                        e = d.next_event()
                        if e.type == X.ClientMessage and e.data[0] == 32 and list(e.data[1])[:2] == [ping, self._pings]:
                            return True
                    return False
                finally:
                    self._root.change_attributes(event_mask=0)
                    d.sync()
                    while d.pending_events():
                        d.next_event()
        if sure:
            self._rest(min(patience, .3))
        return None

    def _free(self) -> None:
        """Ctrl that the user still holds would turn typing into shortcuts. First it gets a moment to come up by itself."""
        if self._xkb.there:
            self._xkb.unlatch()
        ours = {n for w, n in self._down if w == "k"}
        end, asked = time.monotonic() + .6, False
        while True:
            pressed = self._d.query_keymap()
            held = [k for k in self._mods if pressed[k // 8] >> k % 8 & 1 and k not in ours and self._mods[k] != LOCK and self._map[k][0] not in (0xff7f, 0xff14)]
            if not held:
                return
            if time.monotonic() > end:
                if asked:
                    raise Trouble("a key like Ctrl or Shift is being held down")
                for k in held:                      # never pressed again afterwards: the user may have let go by then, and nobody would
                    self._d.xtest_fake_input(3, k)
                self._d.sync()
                asked, end = True, time.monotonic() + .05
            self.check()
            time.sleep(.01)

    @contextlib.contextmanager
    def _small(self):
        """Without Caps Lock."""
        on = self._xkb.there and self._xkb.state()[1] & LOCK
        if on:
            self._xkb.lock(LOCK, 0)
        try:
            yield
        finally:
            if on:
                self._xkb.lock(LOCK, LOCK)
                self._d.sync()

    # ---- keys ----

    @desk._quiet
    def key(self, combo: str) -> None:
        c = keys_.parse(combo)
        self._learn()
        self._free()
        beside, code = [self._mod_key(m) for m in c.mods], 0
        if c.key in keys_.MODS:
            code = self._mod_key(c.key)
        elif len(c.key) == 1 and c.key != " ":
            code, more = self._char_key(c.key, bool({"ctrl", "alt", "super"}.intersection(c.mods)))
            beside += [m for m in more if m not in beside]
        else:
            code = self._named_key(c.key)
        if c.key == "escape":
            desk.escaped = time.monotonic()
        try:
            for m in beside:
                self._fake("k", m, True)
            self._fake("k", code, True)
            self._rest(.012)
        finally:
            self._let_go()
            if c.key == "escape":
                desk.escaped = time.monotonic()

    def _char_key(self, ch: str, command: bool) -> tuple[int, list[int]]:
        """The key for a character, and what has to be held beside it."""
        if ch in self._chars:
            code, level = self._chars[ch]
            return code, [self._mod_key("shift")] * (level & 1) + [self._third] * (level >> 1)
        if command:                                 # Ctrl+S with a Russian layout: programs look for the key that has S in the other one
            for code, row in self._map.items():
                for level, sym in enumerate(row):
                    if code not in self._lent and sym and _char(sym) == ch and level in (0, 2):
                        return code, []
        return self._borrow([keys_.keysym_of_char(ch)])[keys_.keysym_of_char(ch)], []

    def _named_key(self, name: str) -> int:
        sym = keys_.keysym(name)
        return next((k for k in self._where(sym) if k not in self._lent), 0) or self._borrow([sym])[sym]

    @desk._quiet
    def type(self, text: str) -> None:
        text = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
        text = "".join(c for c in text if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cs"))
        if not text:
            return
        self._learn()
        self._free()
        room = len(self._spare)
        with self._small():
            at = 0
            while at < len(text):                   # as much at once as there are keys to borrow
                syms: dict[str, int] = {}
                end = at
                while end < len(text):
                    c = text[end]
                    if c not in "\n\t" and c not in self._chars and c not in syms:
                        if len(syms) == room:
                            break
                        syms[c] = keys_.keysym_of_char(c)
                    end += 1
                if end == at:
                    raise Trouble("this keyboard has no spare key for that character")
                self._write(text[at:end], syms)
                at = end

    def _write(self, text: str, syms: dict[str, int]) -> None:
        got = self._borrow(list(syms.values())) if syms else {}
        shift, enter, tab = self._mod_key("shift"), self._named_key("enter"), self._named_key("tab")
        to, sent, held = self._settled(), 0, 0
        self._typed = to
        try:
            for c in text:
                code, level = (enter, 0) if c == "\n" else (tab, 0) if c == "\t" else (got[syms[c]], 0) if c in syms else self._chars[c]
                if level != held:
                    for bit, k in ((1, shift), (2, self._third)):
                        if (level ^ held) & bit:
                            self._fake("k", k, bool(level & bit))
                    held = level
                self._fake("k", code, True)
                self._fake("k", code, False)
                sent += 1
                # Not faster than the program reads. If another window came to the front meanwhile, the rest is not for it.
                if sent % 32 == 0 or c in "\n\t":
                    self.check()
                    kept = self._read(1.0, sure=False)
                    if c in "\n\t":                 # this may have closed a dialog or opened something
                        to = self._typed = self._settled()
                    elif sent < len(text) and self._moved(to):
                        raise Trouble("another window came to the front, so I stopped typing")
                    if not kept:
                        time.sleep(.01)
                elif sent % 4 == 0:
                    self._d.flush()
                    time.sleep(.001)
        finally:
            self._let_go()
        self._read(.5, sure=False)
        now = time.monotonic()
        for s in syms.values():
            self._used[got[s]] = now

    @desk._quiet
    def hold(self, keys: str, seconds: float) -> None:
        names = keys_.keys(keys)
        self._learn()
        self._free()
        codes = [self._mod_key(n) if n in keys_.MODS else self._char_key(n, True)[0] if len(n) == 1 and n != " " else self._named_key(n) for n in names]
        self._guard()
        to = self._settled()
        try:
            for k in codes:
                self._fake("k", k, True)
            end = time.monotonic() + max(.05, min(20, seconds))
            while (left := end - time.monotonic()) > 0:
                self._rest(min(.08, left))
                if left > .1 and self._moved(to):
                    raise Trouble("another window came to the front, so I let go")
                for s in self._used:
                    self._used[s] = time.monotonic()
        finally:
            self._let_go()

    # ---- the mouse ----

    def _to(self, x: float, y: float, still: float = .02) -> None:
        self._go(x - 2, y - 1)                      # some notice only a mouse that moves
        self._rest(.008)
        self._go(x, y)
        self._rest(still)

    @desk._quiet
    def move(self, x: int, y: int) -> None:
        self._go(x, y)
        self._d.sync()

    @desk._quiet
    def click(self, x: int, y: int, how: str = "", seconds: float | None = None) -> None:
        """`seconds` is for "press", that keeps the button down. It is one unless this says otherwise."""
        if how not in ("", "double", "right", "middle", "hover", "press"):
            raise Trouble(f"I can't click like that: {quote(how)}")
        if how == "hover":
            return self._to(x, y, .05)
        button, long = {"middle": 2, "right": 3}.get(how, 1), .035
        if how == "press":
            self._guard()
            long = max(.05, min(10, 1 if seconds is None else seconds))
        self._to(x, y)
        try:
            for n in range(2 if how == "double" else 1):
                if n:
                    self._rest(.05)
                self._fake("b", button, True)
                self._rest(long)
                self._fake("b", button, False)
        finally:
            self._let_go()

    @desk._quiet
    def drag(self, path: list[tuple[int, int]], seconds: float = .4) -> None:
        if len(path) < 2:
            raise Trouble("a drag needs two places")
        self._guard()
        self._to(*path[0], still=.03)
        long = max(.1, min(10, seconds)) / (len(path) - 1)
        try:
            self._fake("b", 1, True)
            self._rest(.05)
            for (ax, ay), (bx, by) in zip(path, path[1:]):
                n = max(4, int(long / .012))
                start = time.monotonic()
                for i in range(1, n + 1):
                    self._go(ax + (bx - ax) * i / n, ay + (by - ay) * i / n)
                    self._rest(max(0, start + long * i / n - time.monotonic()))
            self._rest(.06)                         # some let go only of what lies still
        finally:
            self._let_go()

    @desk._quiet
    def wheel(self, x: int | None, y: int | None, way: str, clicks: int = 3) -> None:
        if way not in BUTTONS:
            raise Trouble(f"I can't scroll {quote(way)}")
        if x is not None and y is not None:
            self._to(x, y)
        try:
            for _ in range(max(1, min(100, int(clicks)))):
                self._fake("b", BUTTONS[way], True)
                self._fake("b", BUTTONS[way], False)
                self._rest(.006)
        finally:
            self._let_go()


def _char(sym: int) -> str:
    """The character that a keysym types, or nothing."""
    if 0x20 <= sym < 0x7f or 0xa0 <= sym < 0x100:
        return chr(sym)
    if 0x01000100 <= sym <= 0x0110ffff:
        return chr(sym - 0x01000000)
    if not sym or sym > 0x20ff or sym < 0x100:      # function keys, dead keys, the number pad and the like
        return ""
    if sym not in _old:
        n = 0
        if l := keys_._xkb():
            n = l.xkb_keysym_to_utf32(sym)
        _old[sym] = chr(n) if n >= 0xa0 else ""
    return _old[sym]


_old: dict[int, str] = {}


def _is(d: Any, code: int, sym: int) -> bool:
    row = d.get_keyboard_mapping(code, 1)[0]
    return bool(row) and row[0] == sym


class _Xkb:
    """The few requests of the XKEYBOARD extension that python-xlib does not have."""

    def __init__(self, d: Any):
        self.d, self.there = d, False
        from Xlib import error
        from Xlib.protocol import rq
        info = d.query_extension("XKEYBOARD")
        if not info or not info.present:
            return
        self.op = info.major_opcode

        class Use(rq.ReplyRequest):
            _request = rq.Struct(rq.Card8("opcode"), rq.Opcode(0), rq.RequestLength(), rq.Card16("major"), rq.Card16("minor"))
            _reply = rq.Struct(rq.ReplyCode(), rq.Bool("supported"), rq.Card16("sequence_number"), rq.ReplyLength(), rq.Card16("major"), rq.Card16("minor"), rq.Pad(20))

        class State(rq.ReplyRequest):
            _request = rq.Struct(rq.Card8("opcode"), rq.Opcode(4), rq.RequestLength(), rq.Card16("device"), rq.Pad(2))
            _reply = rq.Struct(rq.ReplyCode(), rq.Card8("device"), rq.Card16("sequence_number"), rq.ReplyLength(), rq.Card8("mods"), rq.Card8("base"), rq.Card8("latched"), rq.Card8("locked"), rq.Card8("group"), rq.Card8("locked_group"), rq.Pad(18))

        class Lock(rq.Request):
            _request = rq.Struct(rq.Card8("opcode"), rq.Opcode(5), rq.RequestLength(), rq.Card16("device"), rq.Card8("which"), rq.Card8("locks"), rq.Bool("lock_group"), rq.Card8("group"),
                                 rq.Card8("which_latches"), rq.Card8("latches"), rq.Pad(1), rq.Bool("latch_group"), rq.Int16("group_latch"))
        self._state, self._lock = State, Lock
        try:
            self.there = bool(Use(display=d.display, opcode=self.op, major=1, minor=0).supported)
        except error.XError:
            pass

    def state(self) -> tuple[int, int, int]:
        """What is held, what is locked, and which layout is in use."""
        r = self._state(display=self.d.display, opcode=self.op, device=0x100)
        return r.base, r.locked, r.group

    def lock(self, which: int, on: int, latches: int = 0) -> None:
        self._lock(display=self.d.display, opcode=self.op, device=0x100, which=which, locks=on, lock_group=0, group=0, which_latches=latches, latches=0, latch_group=0, group_latch=0)

    def unlatch(self) -> None:
        self.lock(0, 0, 0xff)


def helper() -> None:
    """The helper itself. It hears of each press before it happens, and reads until TerpPilot is gone. What is down then comes up."""
    import signal
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, signal.SIG_IGN)            # it ends by itself, right after TerpPilot
    down: list[str] = []
    for line in sys.stdin.buffer:
        line = line.decode("ascii", "ignore").strip()
        if line[1:] in down:
            down.remove(line[1:])
        if line[:1] == "+":
            down.append(line[1:])
    if not down:
        return
    d = desk.connect()
    for k in reversed(down):
        n = int(k[1:])
        if k[0] == "m":
            row = d.get_keyboard_mapping(n, 1)[0]
            d.change_keyboard_mapping(n, [[0] * max(4, len(row))])
        else:
            d.xtest_fake_input(3 if k[0] == "k" else 5, n)
    d.sync()
    d.close()
