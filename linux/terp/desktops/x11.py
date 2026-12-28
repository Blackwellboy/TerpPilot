"""X11: the windows of Cinnamon, MATE, XFCE, LXQt, Plasma on X11 and every other window manager that keeps to EWMH. Needs python-xlib and nothing else.

    X11()                       core.Compositor. A handle is the window's X number
    X11().at(x, y)              the window that lies at that place, or None
    X11Hotkeys({"ctrl+alt+l": f}, double_escape=g)      keys that work everywhere: f(True) when it goes down, f(False) when it comes up
"""
from __future__ import annotations

import contextlib
import os
import re
import select
import struct
import sys
import threading
import time
import zlib
from typing import Any, Callable

from ..core import Rect, Trouble, WindowInfo, flat, quote

GONE = "that window is gone"
NOT = 0xffffffff                            # "on all desktops", in _NET_WM_DESKTOP
# Parts of the desktop, and what comes and goes by itself
_PARTS = {"_NET_WM_WINDOW_TYPE_" + t for t in ("DESKTOP", "DOCK", "TOOLBAR", "MENU", "SPLASH", "DROPDOWN_MENU", "POPUP_MENU", "TOOLTIP", "NOTIFICATION", "COMBO", "DND")}
_MAX = ("_NET_WM_STATE_MAXIMIZED_VERT", "_NET_WM_STATE_MAXIMIZED_HORZ")
_FULL = "_NET_WM_STATE_FULLSCREEN"
_PLACES = {"left half": (0, 0, 1 / 2, 1), "right half": (1 / 2, 0, 1 / 2, 1), "top half": (0, 0, 1, 1 / 2), "bottom half": (0, 1 / 2, 1, 1 / 2),
           "left third": (0, 0, 1 / 3, 1), "left two thirds": (0, 0, 2 / 3, 1), "right third": (2 / 3, 0, 1 / 3, 1), "right two thirds": (1 / 3, 0, 2 / 3, 1)}


def on_x11() -> bool:
    """An X11 session, and not the X server that Wayland desktops run for old programs."""
    return bool(os.environ.get("DISPLAY")) and not os.environ.get("WAYLAND_DISPLAY") and os.environ.get("XDG_SESSION_TYPE", "x11") != "wayland"


def connect() -> Any:
    """A connection to the X server. Errors of requests that nobody waits for are not worth a word: the window was gone."""
    try:
        from Xlib import display, error, xauth
    except ImportError:
        raise Trouble("python3-xlib is not installed") from None
    xauth.print = lambda *_: None                               # it warns on stdout where there is no .Xauthority. Taking stdout away meanwhile would take it from all threads
    try:
        d = display.Display()
    except (error.DisplayError, error.ConnectionClosedError, OSError, AssertionError) as e:
        raise Trouble("the X11 desktop cannot be reached") from e
    d.set_error_handler(lambda *_: None)
    return d


def _wait(ok: Callable[[], Any], seconds: float) -> bool:
    end = time.monotonic() + seconds
    while not ok():
        if time.monotonic() > end:
            return False
        time.sleep(.004)
    return True


def _quiet(f):
    """Runs a method with the lock held and turns what Xlib raises into sentences. A connection that broke is made anew the next time."""
    def g(self, *a, **k):
        from Xlib import error
        with self._lock:
            if self._d is None:
                self._start()
            try:
                return f(self, *a, **k)
            except (error.BadWindow, error.BadDrawable) as e:
                raise Trouble(GONE) from e
            except (error.ConnectionClosedError, BrokenPipeError, ConnectionError) as e:
                self._d = None
                raise Trouble("the X11 desktop cannot be reached") from e
            except error.XError as e:
                raise Trouble("the X11 desktop turned that down") from e
    g.__name__, g.__doc__ = f.__name__, f.__doc__
    return g


def png(width: int, height: int, rgb: bytes) -> bytes:
    """Three bytes for each pixel, as a PNG."""
    row = width * 3
    raw = b"".join(b"\0" + rgb[y * row:(y + 1) * row] for y in range(height))

    def part(name: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(raw, 2)) + part(b"IEND", b"")


def _common(a: Rect, b: Rect) -> Rect:
    x, y = max(a.x, b.x), max(a.y, b.y)
    return Rect(x, y, max(0, min(a.x + a.w, b.x + b.w) - x), max(0, min(a.y + a.h, b.y + b.h) - y))


def _area(r: Rect) -> int:
    return r.w * r.h


class X11:
    name = "x11"

    def __init__(self):
        self.own: set[int] = {os.getpid()}          # programs whose windows are left out, because they are TerpPilot's
        self._lock, self._d = threading.RLock(), None
        self._start()

    @staticmethod
    def here() -> bool:
        if not on_x11():
            return False
        try:
            connect().close()
            return True
        except Trouble:
            return False

    def close(self) -> None:
        with self._lock:
            d, self._d = self._d, None
            with contextlib.suppress(Exception):
                d and d.close()

    # ---- the connection ----

    def _start(self) -> None:
        from Xlib import X
        self._d = d = connect()
        self._root = d.screen().root
        self._atoms: dict[str, int] = {}
        self._names: dict[int, str] = {}
        self._who: dict[int, tuple] = {}            # window -> (app, bundle, pid), and what they were found by
        self._before: dict[int, Rect] = {}
        self._clock = self._root.create_window(-5, -5, 1, 1, 0, X.CopyFromParent, X.InputOnly, event_mask=X.PropertyChangeMask, override_redirect=True)

    def _atom(self, name: str) -> int:
        if name not in self._atoms:
            self._atoms[name] = self._d.intern_atom(name)
        return self._atoms[name]

    def _called(self, atom: int) -> str:
        if atom not in self._names:
            from Xlib import error
            try:
                self._names[atom] = self._d.get_atom_name(atom)
            except error.XError:
                return ""
        return self._names[atom]

    def _get(self, w: Any, name: str) -> Any:
        """A property: a list of numbers, or bytes. None where there is none."""
        p = w.get_full_property(self._atom(name), 0)
        if p is None or p.format == 0:
            return None
        return (p.value if isinstance(p.value, bytes) else str(p.value).encode()) if p.format == 8 else list(p.value)

    def _text(self, w: Any, name: str) -> str:
        v = self._get(w, name)
        if not isinstance(v, bytes):
            return ""
        try:
            return v.decode()
        except UnicodeDecodeError:
            return v.decode("latin-1")

    def _first(self, w: Any, name: str) -> int | None:
        v = self._get(w, name)
        return v[0] if isinstance(v, list) and v else None

    def _now(self) -> int:
        """The server's time. A window that is brought up with it is newer than anything the user did, so no desktop holds it back."""
        from Xlib import X, Xatom
        d = self._d
        while d.pending_events():
            d.next_event()
        self._clock.change_property(self._atom("TERPPILOT_TIME"), Xatom.STRING, 8, b"")
        d.flush()
        end = time.monotonic() + .5
        while time.monotonic() < end:
            if not d.pending_events():
                select.select([d.fileno()], [], [], .05)
                continue
            e = d.next_event()
            if e.type == X.PropertyNotify:
                return e.time
        return X.CurrentTime

    def _tell(self, w: Any, what: str, *data: int) -> None:
        """Asks the window manager for something."""
        from Xlib import X
        from Xlib.protocol import event
        e = event.ClientMessage(window=w, client_type=self._atom(what), data=(32, (list(data) + [0] * 5)[:5]))
        self._root.send_event(e, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
        self._d.flush()

    # ---- which windows there are ----

    def _list(self) -> list[int]:
        """From the back to the front, or in no order where the window manager gives none."""
        for name in ("_NET_CLIENT_LIST_STACKING", "_NET_CLIENT_LIST"):
            if isinstance(v := self._get(self._root, name), list):
                return list(dict.fromkeys(v))
        found = []                                  # a window manager from before EWMH
        for w in self._root.query_tree().children:
            for c in [w, *w.query_tree().children]:
                if self._get(c, "WM_STATE"):
                    found.append(c.id)
        return found

    def _pid(self, w: Any) -> int:
        """Whose window it is. The X server knows it for sure, also for a Flatpak, that counts its programs in its own way."""
        with contextlib.suppress(Exception):
            if self._d.has_extension("X-Resource"):
                from Xlib.ext import res
                for i in self._d.res_query_client_ids([{"client": w.id, "mask": res.LocalClientPIDMask}]).ids:
                    if i.value and i.value[0]:
                        return int(i.value[0])
        return self._first(w, "_NET_WM_PID") or 0

    def _about(self, w: Any) -> tuple[str, str, int]:
        cls_, told = self._text(w, "WM_CLASS"), self._first(w, "_NET_WM_PID")
        if (was := self._who.get(w.id)) and was[1:] == (cls_, told) and os.path.exists(f"/proc/{was[0][2]}"):        # the X server gives the number of a closed window to the next program
            return was[0]
        both = [p for p in cls_.split("\0") if p]
        cls, pid = (both or [""])[-1], self._pid(w)
        ident = self._text(w, "_GTK_APPLICATION_ID") or self._text(w, "_KDE_NET_WM_DESKTOP_FILE") or _flatpak(pid) or cls or _comm(pid)
        ident = re.sub(r"\.desktop$", "", os.path.basename(ident.strip("\0")))
        name = cls or ident
        if re.fullmatch(r"\w+(\.[\w-]+){2,}", name):
            name = name.rsplit(".", 1)[1]
        name = re.sub(r"[-_]+", " ", name).strip()
        got = (name[:1].upper() + name[1:], ident.lower(), pid)
        if both or pid:
            self._who[w.id] = got, cls_, told
        return got

    def _own(self, w: Any) -> bool:
        return self._about(w)[2] in self.own or "terppilot" in self._text(w, "WM_CLASS").lower().split("\0")

    @_quiet
    def own_frames(self) -> list[Rect]:
        """TerpPilot's own windows, also those that no window manager knows. Not the one for its marks, which is as large as the screen and lets clicks through."""
        from Xlib import X, error
        whole, out = self._root.get_geometry(), []
        for w in [*self._root.query_tree().children, *(self._d.create_resource_object("window", n) for n in self._list())]:
            try:
                if w.get_attributes().map_state == X.IsViewable and self._own(w) and (r := self._inside(w)) and r.w * r.h < .5 * whole.width * whole.height:
                    out.append(r)
            except error.XError:
                continue
        return out

    def _states(self, w: Any) -> set[str]:
        return {self._called(a) for a in self._get(w, "_NET_WM_STATE") or []}

    def _hidden(self, w: Any, states: set[str] | None = None) -> bool:
        return self._first(w, "WM_STATE") == 3 or "_NET_WM_STATE_HIDDEN" in (self._states(w) if states is None else states)

    def _part(self, w: Any, states: set[str]) -> bool:
        """Part of the desktop, and no window for the user."""
        kinds = [self._called(a) for a in self._get(w, "_NET_WM_WINDOW_TYPE") or []]
        if any(k in _PARTS for k in kinds[:1]):
            return True
        return "_NET_WM_STATE_SKIP_TASKBAR" in states and "_NET_WM_WINDOW_TYPE_DIALOG" not in kinds and not self._first(w, "WM_TRANSIENT_FOR")

    def _frame(self, w: Any) -> Rect:
        """As the user sees it: with the bar that the window manager draws, without the shadow that the program draws."""
        r = self._inside(w)
        a, b, c, e = ((self._get(w, "_NET_FRAME_EXTENTS") or []) + [0] * 4)[:4]
        if g := self._get(w, "_GTK_FRAME_EXTENTS"):
            a, b, c, e = a - g[0], b - g[1], c - g[2], e - g[3]
        return Rect(r.x - a, r.y - c, max(1, r.w + a + b), max(1, r.h + c + e))

    def _inside(self, w: Any) -> Rect:
        g, at = w.get_geometry(), self._root.translate_coords(w, 0, 0)
        return Rect(at.x, at.y, g.width, g.height)

    def _title(self, w: Any) -> str:
        return flat(self._text(w, "_NET_WM_NAME") or self._text(w, "WM_NAME"))

    def _active(self) -> int:
        return self._first(self._root, "_NET_ACTIVE_WINDOW") or 0

    @_quiet
    def windows(self) -> list[WindowInfo]:
        """Front to back: what is on this desktop first, then what is on the others, then what is minimized."""
        from Xlib import error
        d, active, here, all_ = self._d, self._active(), self._first(self._root, "_NET_CURRENT_DESKTOP"), self._list()
        for gone in set(self._who) - set(all_):
            self._who.pop(gone), self._before.pop(gone, None)
        found, own = [], False
        for wid in reversed(all_):
            w = d.create_resource_object("window", wid)
            try:
                states = self._states(w)
                if self._own(w):
                    own = own or wid == active
                    continue
                if self._part(w, states) and wid != active or self._get(w, "_NET_WM_WINDOW_TYPE") == [self._atom("_NET_WM_WINDOW_TYPE_DESKTOP")]:
                    continue
                app, bundle, pid = self._about(w)
                info = WindowInfo(0, app, self._title(w), wid == active, bundle, pid, wid, self._frame(w), self._hidden(w, states))
                on = self._first(w, "_NET_WM_DESKTOP")
                found.append((0 if info.current else 3 if info.minimized else 1 if None in (on, here) or on in (here, NOT) else 2, info))
            except error.XError:
                continue                            # it closed just now
        found.sort(key=lambda f: f[0])
        out = [i for _, i in found]
        if own and found and found[0][0] == 1:
            out[0].current = True                   # TerpPilot's own window is in front: the one behind it is meant
            out[0].behind_terppilot = True
        for n, i in enumerate(out, 1):
            i.number = n
        return out

    @_quiet
    def at(self, x: int, y: int) -> WindowInfo | None:
        """The window that a click there would reach. None: the desktop itself, or a menu that belongs to no window."""
        w = self._root
        for _ in range(12):
            child = self._root.translate_coords(self._root, x, y).child if w is self._root else w.translate_coords(self._root, x, y).child
            if not child:
                return None
            w = child
            if self._get(w, "WM_STATE"):
                app, bundle, pid = self._about(w)
                return WindowInfo(0, app, self._title(w), w.id == self._active(), bundle, pid, w.id, self._frame(w))
        return None

    def _window(self, handle: Any) -> Any:
        w = self._d.create_resource_object("window", int(handle))
        w.get_attributes()                          # raises when it is gone
        return w

    # ---- doing something with one ----

    def _front(self, w: Any) -> bool:
        """It is in front, or a dialog of it is, that has to be answered first."""
        from Xlib import error
        on, seen = self._active(), 0
        while on and seen < 5:
            if on == w.id:
                return True
            v = self._d.create_resource_object("window", on)
            try:
                up = self._first(v, "WM_TRANSIENT_FOR")
                if up in (None, 0, self._root.id):
                    return "_NET_WM_STATE_MODAL" in self._states(v) and self._about(v)[2] == self._about(w)[2] != 0
            except error.BadWindow:                 # the one that was in front has just been closed, and the window manager still names it
                return False
            on, seen = up, seen + 1
        return False

    @_quiet
    def activate(self, handle: Any) -> None:
        self._activate(self._window(handle))

    def _activate(self, w: Any) -> None:
        from Xlib import X
        if self._front(w) and not self._hidden(w) and self._keys_arrive(w):         # what it says may still be about a window that is gone
            return
        on, here = self._first(w, "_NET_WM_DESKTOP"), self._first(self._root, "_NET_CURRENT_DESKTOP")
        if on not in (None, NOT, here) and here is not None:
            self._tell(self._root, "_NET_CURRENT_DESKTOP", on, self._now())
            _wait(lambda: self._first(self._root, "_NET_CURRENT_DESKTOP") == on, .4)
        for hard, patience in ((False, .6), (True, .6), (False, 1.5)):       # a busy computer needs longer
            t = self._now()
            if hard:                                # a window manager that does not know the message
                w.map()
                w.configure(stack_mode=X.Above)
                self._d.sync()
                if self._mapped(w):
                    w.set_input_focus(X.RevertToParent, t)
            self._tell(w, "_NET_ACTIVE_WINDOW", 2, t, self._active())       # 2: this is the user's wish, and not a program that pushes itself forward
            if _wait(lambda: self._front(w) and not self._hidden(w), patience) and (self._keys_arrive(w) or patience > 1):         # some windows never take the keys
                return
        raise Trouble(f"{self._about(w)[0] or 'that window'} does not come to the front")

    def _mapped(self, w: Any) -> bool:
        return w.get_attributes().map_state == 2

    def _keys_arrive(self, w: Any) -> bool:
        """A window manager says that a window is in front a moment before it gives it the keys."""
        def there() -> bool:
            f = self._d.get_input_focus().focus
            if isinstance(f, int):
                return False
            for _ in range(12):
                if f.id in (w.id, self._active()):
                    return True
                f = f.query_tree().parent
                if not f or f.id == self._root.id:
                    return False
            return False
        with contextlib.suppress(Exception):
            return _wait(there, .15)
        return False

    def _state(self, w: Any, on: bool, *names: str) -> bool:
        self._tell(w, "_NET_WM_STATE", int(on), self._atom(names[0]), self._atom(names[1]) if len(names) > 1 else 0, 2)
        return _wait(lambda: self._states(w).issuperset(names) if on else self._states(w).isdisjoint(names), 1)

    def _loose(self, w: Any) -> None:
        """Neither minimized, full screen nor maximized, so that it can stand anywhere."""
        if self._hidden(w):
            self._activate(w)
        s, was = self._states(w), self._frame(w)
        if _FULL in s:
            self._state(w, False, _FULL)
        if s.intersection(_MAX):
            self._state(w, False, *_MAX)
        self._settle(w, was if s.intersection((_FULL, *_MAX)) else None)

    def _settle(self, w: Any, old: Rect | None = None, seconds: float = .4) -> Rect:
        """Where it stands once it has stopped moving. `old`: waits until it has left that place."""
        end, last, since = time.monotonic() + seconds, self._frame(w), time.monotonic()
        while time.monotonic() < end:
            time.sleep(.006)
            now = self._frame(w)
            if now != last:
                last, since = now, time.monotonic()
            elif time.monotonic() - since > .03 and now != old:
                break
        return last

    def _fills(self, w: Any, place: Rect) -> None:
        """Waits until it is as large as that, or is not going to be."""
        _wait(lambda: max(abs(a - b) for a, b in zip(self._frame(w), place)) < 4, .5)

    def _put(self, w: Any, to: Rect) -> None:
        """Window managers don't agree on what a place means, so it is looked at afterwards and corrected."""
        ask, now = self._inside(w), self._settle(w, None, .1)
        known = self._atom("_NET_MOVERESIZE_WINDOW") in (self._get(self._root, "_NET_SUPPORTED") or [])
        for _ in range(3):
            if max(abs(a - b) for a, b in zip(now, to)) <= 1:
                return
            ask = Rect(ask.x + to.x - now.x, ask.y + to.y - now.y, max(1, ask.w + to.w - now.w), max(1, ask.h + to.h - now.h))
            if known:                               # 10: the place is that of the window itself, and not of the frame around it
                self._tell(w, "_NET_MOVERESIZE_WINDOW", 10 | 0xf << 8 | 2 << 12, ask.x & 0xffffffff, ask.y & 0xffffffff, ask.w, ask.h)
            else:
                w.configure(x=ask.x, y=ask.y, width=ask.w, height=ask.h)
                self._d.flush()
            was, now = now, self._settle(w, now)
            if now == was:
                break
            if abs(now.w - to.w) > 1 or abs(now.h - to.h) > 1:      # it has a smallest size, or grows in steps: then only the place is put right
                to = Rect(to.x, to.y, now.w, now.h)
        if abs(now.x - to.x) > 40 or abs(now.y - to.y) > 40:
            raise Trouble("that window does not let itself be moved")

    @_quiet
    def move(self, handle: Any, to: Rect) -> None:
        w = self._window(handle)
        was = self._frame(w)
        self._loose(w)
        self._put(w, Rect(*(int(v) for v in to)))
        self._before[w.id] = was

    @_quiet
    def act(self, handle: Any, what: str) -> None:
        w, s = self._window(handle), {"full screen": "fullscreen", "leave full screen": "leave fullscreen"}.get(what, what)
        states = self._states(w)
        if s == "minimize":
            if not self._hidden(w):
                self._tell(w, "WM_CHANGE_STATE", 3)
                if not _wait(lambda: self._hidden(w), 1):
                    raise Trouble("that window cannot be minimized")
        elif s == "maximize":
            if self._hidden(w):
                self._activate(w)
            if _FULL in states:
                self._state(w, False, _FULL)
            if not self._states(w).issuperset(_MAX) and not self._state(w, True, *_MAX):
                raise Trouble("that window cannot be maximized")
            self._fills(w, self._free(self._screen_of(w)))
        elif s == "restore":
            if self._hidden(w, states):
                self._activate(w)
            elif _FULL in states or states.intersection(_MAX):
                self._loose(w)
                if self._states(w).intersection((_FULL, *_MAX)):
                    raise Trouble("that window cannot be made smaller")
            elif w.id in self._before:
                self._put(w, self._before.pop(w.id))
            else:
                raise Trouble("I did not move that window")
        elif s in ("fullscreen", "leave fullscreen"):
            on, was = s == "fullscreen", self._frame(w)
            if on and self._hidden(w):
                self._activate(w)
            if (_FULL in states) != on and not self._state(w, on, _FULL):
                raise Trouble("that window cannot go full screen" if on else "that window does not leave full screen")
            self._fills(w, self._screen_of(w)) if on else self._settle(w, was, .4)
        elif s == "close":
            self._tell(w, "_NET_CLOSE_WINDOW", self._now(), 2)
        elif s in _PLACES:
            free = self._free(self._screen_of(w))
            x, y, wide, high = _PLACES[s]
            was = self._frame(w)
            self._loose(w)
            left, top = free.x + round(free.w * x), free.y + round(free.h * y)
            self._put(w, Rect(left, top, free.x + round(free.w * (x + wide)) - left, free.y + round(free.h * (y + high)) - top))
            self._before[w.id] = was
        elif s == "other screen":
            self._other(w, states)
        else:
            raise Trouble(f"I can't do {quote(what)} with a window")

    def _other(self, w: Any, states: set[str]) -> None:
        all_ = [r for _, r, _ in self._screens()]
        if len(all_) < 2:
            raise Trouble("there is only one screen")
        here, was = self._screen_of(w), self._frame(w)
        self._loose(w)
        a, b, now = self._free(here), self._free(all_[(all_.index(here) + 1) % len(all_)]), self._frame(w)       # with three, it goes round
        wide, high = min(now.w, b.w), min(now.h, b.h)

        def along(v: int, free: int, room: int) -> int:             # as far from the edges as before
            return round(min(1, max(0, v / free)) * room) if free > 1 else 0
        self._put(w, Rect(b.x + along(now.x - a.x, a.w - now.w, b.w - wide), b.y + along(now.y - a.y, a.h - now.h, b.h - high), wide, high))
        if states.intersection(_MAX):
            self._state(w, True, *_MAX)
        if _FULL in states:
            self._state(w, True, _FULL)
        self._before[w.id] = was

    # ---- screens ----

    @_quiet
    def screens(self) -> list[tuple[str, Rect, float]]:
        return self._screens()

    def _screens(self) -> list[tuple[str, Rect, float]]:
        from Xlib import error
        g, scale = self._root.get_geometry(), self._scale()
        whole, found = Rect(0, 0, g.width, g.height), []
        try:
            if self._d.has_extension("RANDR"):
                v = self._d.xrandr_query_version()
                if (v.major_version, v.minor_version) >= (1, 5):
                    for m in self._root.xrandr_get_monitors().monitors:
                        if m.width_in_pixels and m.height_in_pixels:
                            found.append((not m.primary, self._called(m.name), Rect(m.x, m.y, m.width_in_pixels, m.height_in_pixels)))
        except (error.XError, AttributeError):
            pass
        found.sort(key=lambda f: f[0])
        seen, out = set(), []
        for _, name, r in found:
            if r not in seen:                       # two screens that show the same
                seen.add(r)
                out.append((name, r, scale))
        return out or [("screen", whole, scale)]

    def _scale(self) -> float:
        """X11 has one scale for all screens."""
        if m := re.search(r"^Xft\.dpi:\s*([\d.]+)", self._text(self._root, "RESOURCE_MANAGER"), re.M):
            if .5 <= (s := float(m[1]) / 96) <= 6:
                return round(s, 2)
        with contextlib.suppress(Exception):
            owner = self._d.get_selection_owner(self._atom(f"_XSETTINGS_S{self._d.get_default_screen()}"))
            return float(_xsettings(self._get(owner, "_XSETTINGS_SETTINGS")).get("Gdk/WindowScalingFactor", 1) or 1)
        return 1.0

    def _screen_of(self, w: Any) -> Rect:
        f = self._frame(w)
        return max((r for _, r, _ in self._screens()), key=lambda r: _area(_common(r, f)))

    def _free(self, screen: Rect) -> Rect:
        """The part of a screen that no panel covers."""
        from Xlib import error
        desk = self._first(self._root, "_NET_CURRENT_DESKTOP") or 0
        v = self._get(self._root, f"_GTK_WORKAREAS_D{desk}") or []         # Cinnamon and GNOME say it for each screen
        found = [Rect(*v[i:i + 4]) for i in range(0, len(v) - 3, 4)]
        if found and _area(best := max((_common(r, screen) for r in found), key=_area)) * 2 > _area(screen):
            return best
        g = self._root.get_geometry()
        x1, y1, x2, y2 = screen.x, screen.y, screen.x + screen.w, screen.y + screen.h
        for wid in self._list():
            w = self._d.create_resource_object("window", wid)
            try:
                s, on = self._get(w, "_NET_WM_STRUT_PARTIAL"), self._first(w, "_NET_WM_DESKTOP")
                if not s:
                    old = self._get(w, "_NET_WM_STRUT")
                    s = old and old[:4] + [0, g.height, 0, g.height, 0, g.width, 0, g.width]
            except error.XError:
                continue
            if not s or len(s) < 12 or on not in (None, NOT, desk):
                continue
            across, down = (lambda a, b: a < screen.x + screen.w and b >= screen.x), (lambda a, b: a < screen.y + screen.h and b >= screen.y)
            left, right, top, bottom = s[0], g.width - s[1], s[2], g.height - s[3]
            if s[0] and down(s[4], s[5]) and screen.x < left < screen.x + screen.w / 2:
                x1 = max(x1, left)
            if s[1] and down(s[6], s[7]) and screen.x + screen.w / 2 < right < screen.x + screen.w:
                x2 = min(x2, right)
            if s[2] and across(s[8], s[9]) and screen.y < top < screen.y + screen.h / 2:
                y1 = max(y1, top)
            if s[3] and across(s[10], s[11]) and screen.y + screen.h / 2 < bottom < screen.y + screen.h:
                y2 = min(y2, bottom)
        free = Rect(x1, y1, x2 - x1, y2 - y1)
        v = (self._get(self._root, "_NET_WORKAREA") or [])[desk * 4:desk * 4 + 4]       # one for all screens together, but it knows panels that are no windows
        if len(v) == 4 and _area(both := _common(free, Rect(*v))) * 2 > _area(screen):
            return both
        return free

    # ---- pictures ----

    @_quiet
    def picture(self, area: Rect | None = None) -> bytes:
        from Xlib import X
        g = self._root.get_geometry()
        whole = Rect(0, 0, g.width, g.height)
        r = _common(whole, Rect(*(int(v) for v in area))) if area else whole
        if not r.w or not r.h:
            raise Trouble("there is nothing to see at that place")
        # First a copy inside the server, so that nothing moves while it is fetched. Then in pieces, because Xlib is slow with long answers.
        copy = self._root.create_pixmap(r.w, r.h, g.depth)
        pen = self._root.create_gc(subwindow_mode=X.IncludeInferiors, graphics_exposures=0)
        try:
            copy.copy_area(pen, self._root, r.x, r.y, r.w, r.h, 0, 0)
            bits = next((f.bits_per_pixel for f in self._d.display.info.pixmap_formats if f.depth == g.depth), 32)
            pad = next((f.scanline_pad for f in self._d.display.info.pixmap_formats if f.depth == g.depth), 32)
            rows = max(1, 120000 // max(1, r.w * bits // 8))
            data = b"".join(copy.get_image(0, y, r.w, min(rows, r.h - y), X.ZPixmap, 0xffffffff).data for y in range(0, r.h, rows))
        finally:
            copy.free()
            pen.free()
        return png(r.w, r.h, self._rgb(data, r.w, r.h, bits, pad))

    def _rgb(self, data: bytes, w: int, h: int, bits: int, pad: int) -> bytes:
        s = self._d.screen()
        v = next((v for d in s.allowed_depths for v in d.visuals if v.visual_id == s.root_visual), None)
        masks = (v.red_mask, v.green_mask, v.blue_mask) if v else (0xff0000, 0xff00, 0xff)
        big = self._d.display.info.image_byte_order == 1
        if bits == 32 and all(m in (0xff, 0xff00, 0xff0000, 0xff000000) for m in masks):
            out = bytearray(w * h * 3)
            for n, m in enumerate(masks):
                at = (m.bit_length() - 1) // 8
                out[n::3] = data[3 - at if big else at::4]
            return bytes(out)
        try:
            import numpy as np                      # screens with 16 or 30 bits are rare
        except ImportError:
            raise Trouble("I can't take pictures of a screen with so many colors without python3-numpy") from None
        size = bits // 8
        line = (w * bits + pad - 1) // pad * pad // 8
        if size not in (2, 4):
            raise Trouble("I can't take pictures of a screen with so few colors")
        a = np.frombuffer(data, np.uint8).reshape(h, line)[:, :w * size].copy().view((">" if big else "<") + f"u{size}").astype(np.uint32)
        out = np.empty((h, w, 3), np.uint8)
        for n, m in enumerate(masks):
            low = (m & -m).bit_length() - 1
            out[:, :, n] = ((a & m) >> low) * 255 // (m >> low)
        return out.tobytes()


def _comm(pid: int) -> str:
    try:
        with open(f"/proc/{int(pid)}/comm") as f:
            return f.read().strip()
    except OSError:
        return ""


def _flatpak(pid: int) -> str:
    try:
        with open(f"/proc/{int(pid)}/root/.flatpak-info") as f:
            return m[1].strip() if (m := re.search(r"^name=(.+)$", f.read(20000), re.M)) else ""
    except OSError:
        return ""


def _xsettings(raw: bytes) -> dict[str, Any]:
    """What a settings daemon tells all programs."""
    end, out = "<" if raw[0] == 0 else ">", {}
    n, at = struct.unpack_from(end + "I", raw, 8)[0], 12
    for _ in range(min(n, 500)):
        kind, size = raw[at], struct.unpack_from(end + "H", raw, at + 2)[0]
        name = raw[at + 4:at + 4 + size].decode("latin-1")
        at += 4 + (size + 3 & ~3) + 4
        if kind == 0:
            out[name] = struct.unpack_from(end + "i", raw, at)[0]
            at += 4
        elif kind == 1:
            size = struct.unpack_from(end + "I", raw, at)[0]
            out[name] = raw[at + 4:at + 4 + size].decode("utf-8", "replace")
            at += 4 + (size + 3 & ~3)
        else:
            at += 8
    return out


# ---- keys that work everywhere ----

escaped = 0.0                               # when TerpPilot's own hands pressed Escape last: that is not the user's


class X11Hotkeys:
    """Takes these keys from all programs until close(). Each function gets True when the key goes down and False when it comes up, on a thread of its own, one after the other.
    `double_escape` is called when the user presses Escape twice. Escape still goes to the program in front. Raises Trouble when another program has a key already."""

    def __init__(self, combos: dict[str, Callable[[bool], Any]], double_escape: Callable[[], Any] | None = None, within: float = .5):
        from ..hands import combo
        self._want = [(combo.parse(c), c, f) for c, f in combos.items()]
        self._double, self._within = double_escape, within
        self._down: tuple[int, Callable] | None = None
        self._grabs: dict[tuple[int, int], Callable] = {}
        self._d = d = connect()
        self._root = d.screen().root
        self._r, self._w = os.pipe()
        self._escape: set[int] = set()
        self._last, self._up = 0.0, True
        self.watches_escape = False                 # False: this X server cannot tell, so double_escape is never called
        try:
            self._take()
            if double_escape:
                self._watch()
        except BaseException:
            d.close(), os.close(self._r), os.close(self._w)
            raise
        self._thread = threading.Thread(target=self._loop, name="x11 hotkeys", daemon=True)
        self._thread.start()

    def close(self) -> None:
        if self._thread.is_alive():
            with contextlib.suppress(OSError):
                os.write(self._w, b"x")
            if threading.current_thread() is not self._thread:
                self._thread.join(2)

    # ---- which keys ----

    def _find(self, c) -> tuple[int, int, int]:
        """The key's number, what is held beside it, and what may be on or off meanwhile."""
        from Xlib import X
        from ..hands import combo
        d, table = self._d, self._d.get_modifier_mapping()

        def mod(*syms: int) -> int:
            codes = {k for s in syms for k, _ in d.keysym_to_keycodes(s)}
            return next((1 << n for n, row in enumerate(table) if n != 1 and codes.intersection(k for k in row if k)), 0)
        bits = {"ctrl": X.ControlMask, "shift": X.ShiftMask, "alt": mod(0xffe9, 0xffea) or X.Mod1Mask, "super": mod(0xffeb, 0xffec) or X.Mod4Mask, "altgr": mod(0xfe03, 0xff7e)}
        found = sorted(d.keysym_to_keycodes(combo.keysym(c.key)), key=lambda k: (k[1], k[0]))
        if not found or c.key in combo.MODS:
            raise Trouble(f"{combo.written(c)} can't be used as a shortcut on this keyboard")
        code, at = found[0]
        held = 0
        for m in c.mods:
            held |= bits[m]
        if len(c.key) == 1 and at % 2 and not c.key.isalpha():
            held |= X.ShiftMask
        return code, held, X.LockMask | mod(0xff7f) | mod(0xff14)

    def _take(self) -> None:
        from Xlib import X, error
        from ..hands import combo
        got: dict[tuple[int, int], Callable] = {}
        plan = [(c, f, *self._find(c)) for c, _, f in self._want]
        for code, mods in self._grabs:
            self._root.ungrab_key(code, mods)
        self._grabs = got
        for c, f, code, held, loose in plan:
            bits, taken = [1 << n for n in range(8) if loose >> n & 1 and not held >> n & 1], error.CatchError(error.BadAccess)
            for n in range(1 << len(bits)):
                mods = held | sum(b for i, b in enumerate(bits) if n >> i & 1)
                self._root.grab_key(code, mods, False, X.GrabModeAsync, X.GrabModeAsync, onerror=taken)
                got[code, mods] = f
            self._d.sync()
            if taken.get_error():
                for code, mods in got:
                    self._root.ungrab_key(code, mods, onerror=error.CatchError())
                self._d.sync()
                self._grabs = {}
                raise Trouble(f"{combo.written(c)} is already taken by another program")

    def _watch(self) -> None:
        from Xlib import error
        with contextlib.suppress(error.XError, AttributeError, KeyError):
            if not self._d.has_extension("XInputExtension"):
                return
            from Xlib.ext import xinput             # 2.2: from 2.1 on, the raw keys come also while a menu or a game holds the keyboard
            v = xinput.XIQueryVersion(display=self._d.display, opcode=self._d.display.get_extension_major("XInputExtension"), major_version=2, minor_version=2)
            if v.major_version < 2:
                return
            self._root.xinput_select_events([(1, 1 << 13 | 1 << 14)])       # raw presses and releases, on all keyboards. They are only watched
            self._d.sync()
            self._escape = {k for k, _ in self._d.keysym_to_keycodes(0xff1b)}
            self.watches_escape = True

    # ---- what comes in ----

    def _loop(self) -> None:
        d = self._d
        try:
            while True:
                if not d.pending_events():
                    ready = select.select([d.fileno(), self._r], [], [], .1 if self._down else None)[0]
                    if self._r in ready:
                        break
                    if self._down and not ready and not self._held(self._down[0]):
                        self._let()                 # the release went to somebody else, a screen lock for one
                    if not d.pending_events():
                        continue
                self._event(d.next_event())
        except Exception as e:                      # the X server is gone
            if type(e).__name__ not in ("ConnectionClosedError", "BrokenPipeError"):
                print(f"hotkeys: {type(e).__name__}", file=sys.stderr)
        self._let()
        with contextlib.suppress(Exception):
            d.close()                               # gives the keys back
        os.close(self._r), os.close(self._w)

    def _held(self, code: int) -> bool:
        return bool(self._d.query_keymap()[code // 8] >> code % 8 & 1)

    def _call(self, f: Callable, *a) -> None:
        try:
            f(*a)
        except Exception as e:
            print(f"hotkeys: {type(e).__name__}", file=sys.stderr)

    def _let(self) -> None:
        down, self._down = self._down, None
        if down:
            self._call(down[1], False)

    def _event(self, e: Any) -> None:
        from Xlib import X
        if e.type == X.KeyPress:
            f = self._grabs.get((e.detail, e.state & 0xff))
            if f and not self._down:
                self._down = (e.detail, f)
                self._call(f, True)
        elif e.type == X.KeyRelease:
            # A key that repeats itself sends a release and a press each time, but it is still down.
            if self._down and e.detail == self._down[0] and not self._held(e.detail):
                self._let()
        elif e.type == X.MappingNotify and e.request != X.MappingPointer:
            old = set(self._d.keysym_to_keycodes(0xff1b))
            self._d.refresh_keyboard_mapping(e)
            self._escape = {k for k, _ in self._d.keysym_to_keycodes(0xff1b) or old} if self.watches_escape else set()
            with contextlib.suppress(Trouble):      # the user has another keyboard layout now
                if {self._find(c)[:2] for c, _, _ in self._want} - set(self._grabs):
                    self._take()
        elif e.type == 35 and getattr(e, "evtype", 0) in (13, 14):
            code = struct.unpack_from("=I", e.data, 6)[0] if isinstance(e.data, bytes) else 0
            if e.evtype == 14:
                self._up = self._up or code in self._escape
            elif code not in self._escape:
                self._last = 0.0
            elif self._up and time.monotonic() - escaped > .06:
                now, self._up = time.monotonic(), False
                if now - self._last < self._within:
                    self._last = 0.0
                    self._call(self._double)
                else:
                    self._last = now
