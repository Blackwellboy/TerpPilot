"""Keys and mouse on wlroots desktops, Hyprland and niri, through zwp_virtual_keyboard_v1 and zwlr_virtual_pointer_v1. Needs no rights and no other program.

A virtual keyboard brings its own layout. Combos and plain English go through a US one, so every key is where programs expect it. Any other text gets a layout
made for it, with one key for each character: so Cyrillic, umlauts and emoji are typed for real, whatever keyboard the user has, and the clipboard stays theirs.
One exception: Chromium cuts the number of a character to 16 bits, so there a line with emoji in it is pasted, and the clipboard given back.
"""
from __future__ import annotations

import os
import re
import time
from typing import Any

from ..core import Trouble
from ..desktops.wayland import Lost, Wayland
from . import combo
from .base import KeyHands

BITS = {42: 1, 29: 4, 56: 8, 125: 64, 100: 128}         # evdev code of a modifier: its bit
FAR = {248: 84}                                         # a keymap for X11 programs ends at 255, so these sit on a free key
ALWAYS = {" ": 57, "\t": 15, "\n": 28}
# Only keys that write something: Chromium looks at which key it is, and drops text that comes from a key it knows as F13 or as nothing at all
ROOM = sorted({code for c, (code, _) in combo._US.items() if c not in " \t\n\r"}) + [86, 89, 124]
PACE = .0015                                            # between two characters. A program that is asleep could not take in thousands at once
SETTLE = .02                                            # programs read a new layout before the next key, X11 ones ask for it on their own


def layout_text(keys: dict[int, tuple[int, ...]]) -> str:
    """An xkb keymap: {evdev code: (keysym, the one with shift)}, with the modifiers where they always are."""
    keys = {**keys, **{combo.MODS[m][1]: (combo.MODS[m][0],) for m in combo.MODS}, 58: (0xffe5,), 69: (0xff7f,)}
    names = "".join(f"<K{c}> = {c + 8};" for c in sorted(keys))
    syms = "".join(f"key <K{c}> {{ [ {', '.join(f'{s:#x}' for s in keys[c])} ] }};" for c in sorted(keys))
    mods = "".join(f"modifier_map {m} {{ <K{c}> }};" for m, c in (("Shift", 42), ("Lock", 58), ("Control", 29), ("Mod1", 56), ("Mod2", 69), ("Mod4", 125), ("Mod5", 100)))
    return (f'xkb_keymap {{ xkb_keycodes "terp" {{ minimum = 8; maximum = 255; {names} }}; xkb_types "terp" {{ include "complete" }}; '
            f'xkb_compatibility "terp" {{ include "complete" }}; xkb_symbols "terp" {{ {syms} {mods} }}; }};')


def _plain() -> dict[int, tuple[int, ...]]:
    keys = {FAR.get(code, code): (sym,) for sym, code in combo.KEYS.values()}
    rows: dict[int, list[int]] = {}
    for c, (code, held) in combo._US.items():
        if c not in " \t\n\r":
            rows.setdefault(code, [0, 0])[held] = ord(c)
    return {**keys, **{code: tuple(v) for code, v in rows.items()}}


def pieces(text: str) -> list[tuple[str, dict[str, int]]]:
    """Cuts it where the keys are used up: [(part, {character: evdev code})]."""
    out: list[tuple[str, dict[str, int]]] = []
    at = 0
    while at < len(text):
        seen: dict[str, None] = {}
        end = at
        while end < len(text) and (text[end] in ALWAYS or text[end] in seen or len(seen) < len(ROOM)):
            if text[end] not in ALWAYS:
                seen[text[end]] = None
            end += 1
        keys = {c: combo._US[c][0] for c in seen if c in combo._US and not combo._US[c][1]}      # a letter sits on its own key if it can
        free = iter([k for k in ROOM if k not in keys.values()])
        keys.update({c: next(free) for c in seen if c not in keys})
        out.append((text[at:end], {**keys, **ALWAYS}))
        at = end
    return out


def chromium(app: str, pid: int) -> bool:
    """Is it Chromium, or a program built on it? Its files tell, or else its name."""
    if pid > 0:
        try:
            at = os.path.dirname(os.readlink(f"/proc/{pid}/exe"))
            return any(os.path.exists(f"/proc/{pid}/root{at}/{f}") for f in ("chrome_100_percent.pak", "v8_context_snapshot.bin", "snapshot_blob.bin")) or at.endswith("/libexec") and "webengine" in app.lower()
        except OSError:
            pass
    return bool(re.search(r"(?i)chrom|electron|brave|vivaldi|opera|edge|^code|codium|cursor|slack|discord|signal|spotify|obsidian|teams|element|notion|whatsapp|figma|postman", app))


class WlrHands(KeyHands):
    """`wide`: does the program in front take characters beyond 16 bits, emoji for one, from the keyboard? None: it is looked up when that matters."""
    name = "wlr"

    def __init__(self):
        super().__init__()
        self.way: Wayland | None = None
        self.keyboard: Any = None
        self.pointer: Any = None
        self.mods = 0
        self.now: Any = None                # which layout is in place: "plain", or the characters it was made for
        self.typed = 0.0
        self.wide: bool | None = None

    @staticmethod
    def here() -> bool:
        try:
            way = Wayland(patience=1)
        except Trouble:
            return False
        try:
            return way.has("zwp_virtual_keyboard_manager_v1") and way.has("zwlr_virtual_pointer_manager_v1")
        finally:
            way.close()

    def _open(self) -> None:
        if self.way and not self.way.dead:
            try:
                self.way.wait(lambda: True, 0)      # takes in what changed, and notices when the desktop is gone
                return
            except Lost:
                pass
        if self.way:
            self.way.close()
        self._down.clear()
        self.mods, self.now = 0, None
        self.way = way = Wayland()
        if not way.has("zwp_virtual_keyboard_manager_v1") or not way.has("zwlr_virtual_pointer_manager_v1"):
            way.close()
            raise Trouble("this desktop does not let other programs use the keyboard and mouse")
        self.keyboard = way.bind("zwp_virtual_keyboard_manager_v1").create_virtual_keyboard(way.seat)
        self.pointer = way.bind("zwlr_virtual_pointer_manager_v1", 2).create_virtual_pointer(way.seat)
        self._lay("plain", _plain())
        way.layout()

    def _keys(self) -> None:
        """The layout is always ours, so the user's one does not matter."""
        return None

    def _lay(self, name: Any, keys: dict[int, tuple[int, ...]]) -> None:
        """Puts a layout in place, after what was typed with the last one has arrived."""
        if self.now == name:
            return
        self.way.roundtrip()
        time.sleep(max(0, min(SETTLE, self.typed + SETTLE - time.monotonic())))
        raw = layout_text(keys).encode() + b"\0"
        fd = os.memfd_create("terp-keys", os.MFD_CLOEXEC)
        try:
            os.write(fd, raw)
            self.keyboard.keymap(1, fd, len(raw))
            self.keyboard.modifiers(self.mods, 0, 0, 0)
            self.way.roundtrip()
        finally:
            os.close(fd)
        self.now = name
        time.sleep(SETTLE)

    @staticmethod
    def _time() -> int:
        return int(time.monotonic() * 1000) & 0xffffffff

    def _code(self, code: int, down: bool) -> None:
        bit = BITS.get(code, 0)
        self.keyboard.key(self._time(), FAR.get(code, code), int(down))
        if bit:
            self.mods = self.mods | bit if down else self.mods & ~bit
            self.keyboard.modifiers(self.mods, 0, 0, 0)
        self.typed = time.monotonic()

    def _move(self, x: float, y: float) -> None:
        a, b = self.way.layout().share(x, y)
        full = 1 << 24
        self.pointer.motion_absolute(self._time(), round(a * full), round(b * full), full, full)
        self.pointer.frame()

    def _button(self, code: int, down: bool) -> None:
        self.pointer.button(self._time(), code, int(down))
        self.pointer.frame()

    def _wheel(self, dx: int, dy: int) -> None:
        self.pointer.axis_source(0)
        for axis, n in ((1, dx), (0, dy)):
            if n:
                self.pointer.axis_discrete(self._time(), axis, 15 * n, n)
        self.pointer.frame()

    def key(self, text: str) -> None:
        mods, key = combo.parse(text)
        with self._lock:
            self._open()
            if len(key) == 1 and key not in combo._US or key not in combo.KEYS and key not in combo.MODS and len(key) > 1:
                self._lay((key,), {**_plain(), 86: (combo.keysym(key),)})      # "ctrl+ö", or a key that only xkb has a name for
                self._tap(86, tuple(combo.keycode(m) for m in mods))
            else:
                self._lay("plain", _plain())
                super().key(text)
            self.way.roundtrip()

    def hold(self, keys: str, seconds: float) -> None:
        with self._lock:
            self._open()
            self._lay("plain", _plain())
            super().hold(keys, seconds)
            self.way.roundtrip()

    def type(self, text: str) -> None:
        text = "".join(c for c in text.replace("\r\n", "\n").replace("\r", "\n") if c in "\n\t" or c >= " " and not "\x7f" <= c <= "\x9f" and not "\ud800" <= c <= "\udfff")
        if not text:
            return
        with self._lock:
            self._open()
            if max(text) > "\uffff" and not (self._wide() if self.wide is None else self.wide):
                for n, line in enumerate(text.split("\n")):
                    if n:
                        self.key("enter")
                    if not self._pasted(line):
                        self._write(line)
            else:
                self._write(text)
            self.way.roundtrip()

    @staticmethod
    def _wide() -> bool:
        from ..desktops import hyprland, sway, wlr
        for kind in (sway.Sway, hyprland.Hyprland, wlr.Wlr):
            try:
                if kind.here():
                    desk = kind()
                    try:
                        return not any(chromium(w.app, w.pid) for w in desk.windows() if w.current)
                    finally:
                        desk.close()
            except Trouble:
                pass
        return True

    def _pasted(self, line: str) -> bool:
        if not line or max(line) <= "\uffff":
            return False
        from .. import clipboard
        try:
            clipboard.lend(line)
        except Trouble:                     # better the rest of the line than nothing
            return False
        self.key(self.paste)
        self._rest(.12)
        return True

    def _write(self, text: str) -> None:
        if all(c in combo._US for c in text):
            if text:
                self._lay("plain", _plain())
            for n, c in enumerate(text):
                self._stroke(n, *combo._US[c])
            return
        for part, keys in pieces(text):
            if not isinstance(self.now, dict) or any(self.now.get(c) != keys[c] for c in part):
                self._lay(keys, {code: (combo.keysym_of_char(c),) for c, code in keys.items()})
            for n, c in enumerate(part):
                self._stroke(n, keys[c], False)

    def _stroke(self, n: int, code: int, held: bool) -> None:
        self.check()
        if n % 32 == 31:
            self.way.roundtrip()
        try:
            for k in (42, code) if held else (code,):
                self._hold(k)
        finally:
            self._let_go()
        time.sleep(PACE)

    def click(self, *a: Any, **k: Any) -> None:
        super().click(*a, **k)
        self.way.roundtrip()

    def drag(self, *a: Any, **k: Any) -> None:
        super().drag(*a, **k)
        self.way.roundtrip()

    def close(self) -> None:
        super().close()
        with self._lock:
            if self.way:
                if not self.way.dead:
                    try:
                        self.keyboard.destroy()
                        self.pointer.destroy()
                        self.way.roundtrip(.5)
                    except Trouble:
                        pass
                self.way.close()
                self.way = None
