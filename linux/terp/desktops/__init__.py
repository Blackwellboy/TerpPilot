"""The apps and windows of this PC: what the window manager knows (a Compositor), what the apps tell about themselves (AT-SPI), and which apps there are.

    desk = pick()                   finds out which desktop runs
    desk.current()                  the Screen in front, never one of TerpPilot's own
    desk.open("the calculator")     starts it, or brings it up

Without a Compositor (name "plain") AT-SPI alone lists the windows and knows the active one.
"""
from __future__ import annotations

import functools
import glob
import importlib
import os
import re
import stat
import struct
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

from .. import closed as shut
from ..apps import App, Apps, Started, address, fold, plain
from ..core import Compositor, Halt, Hands, Rect, Row, Screen, Trouble, WindowInfo, cut, flat, quote

# TerpPilot does not look at the windows in which the desktop asks for a password or a permission, and never presses anything there. closed.py knows most of them.
_NEVER = re.compile(r"(?i)(?:ssh-askpass|ksshaskpass|swaylock|hyprlock|screenlock|unlock-screen|kwallet-query)")
_PORTAL = re.compile(r"(?i)xdg-desktop-portal|portal-(?:gtk|gnome|kde|hyprland|wlr|lxqt)")
_CHOOSER = re.compile(r"(?i)\b(?:open|save|upload|files?|folder|attach|import|export|select|image|picture)\b")
_GRANT = re.compile(r"(?i)\b(?:screen|share|sharing|remote|control|allow|access|permission|desktop|record|cast|camera|microphone|location|input)\b")
_SHELL = re.compile(r"(?i)^(?:gnome-shell|org\.gnome\.shell|plasmashell|org\.kde\.plasmashell|xfdesktop|xfce4-panel|cinnamon|mate-panel|caja-desktop|nemo-desktop|pcmanfm-desktop|lxpanel|lxqt-panel|budgie-panel|waybar|desktop_window)$")
_OURS = re.compile(r"(?i)(?:^|[./_-])terp-?pilot(?:$|[-_.])")
_LATE = 15.0                            # so long an app may take until its window is there
_SLOW = 40.0                            # the first start of a Snap or a Flatpak


def off_limits(w: WindowInfo) -> bool:
    """A window that nobody may look at or press in: a password question, a permission, the lock screen."""
    if shut.system_ask(w.bundle, w.app, w.title) or _NEVER.search(w.bundle) or not w.bundle and _NEVER.search(w.app):
        return True
    return bool(_PORTAL.search(w.bundle or w.app)) and not (_CHOOSER.search(w.title) and not _GRANT.search(w.title))


def size(png: bytes) -> tuple[int, int]:
    """Of a PNG, from its head."""
    if len(png) < 24 or png[:8] != b"\x89PNG\r\n\x1a\n":
        raise Trouble("the picture of the screen could not be read")
    return struct.unpack(">II", png[16:24])


def _overlap(a: Rect, b: Rect) -> Rect | None:
    x, y, r, d = max(a.x, b.x), max(a.y, b.y), min(a.x + a.w, b.x + b.w), min(a.y + a.h, b.y + b.h)
    return Rect(x, y, r - x, d - y) if r > x and d > y else None


def retouch(png: bytes, shown: Rect, want: Rect | None = None, stack: list[tuple[Rect, bool]] = ()) -> tuple[bytes, Rect]:
    """Cuts `want` out of a picture of `shown`, and blackens what is private. `stack`: the windows from the front to the back, and whether each is private."""
    want = _overlap(want, shown) if want else shown
    if want is None:
        raise Trouble("that window is not on the screen")
    if want == shown and not any(p for _, p in stack):
        return png, shown
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf
    load = GdkPixbuf.PixbufLoader.new_with_type("png")
    try:
        load.write(png)
        load.close()
    except Exception:
        raise Trouble("the picture of the screen could not be read") from None
    whole = load.get_pixbuf()
    across, down = whole.get_width() / shown.w, whole.get_height() / shown.h
    def cut_out(r: Rect):
        x, y = round((r.x - shown.x) * across), round((r.y - shown.y) * down)
        return x, y, max(1, min(round(r.w * across), whole.get_width() - x)), max(1, min(round(r.h * down), whole.get_height() - y))
    out = whole.copy()
    if any(p for _, p in stack):
        for at, private in reversed(stack):         # from the back to the front: what lies over a private window is seen again
            if o := _overlap(at, shown):
                x, y, w, h = cut_out(o)
                if private:
                    out.new_subpixbuf(x, y, w, h).fill(0x000000ff)
                else:
                    whole.copy_area(x, y, w, h, out, x, y)
    ok, data = out.new_subpixbuf(*cut_out(want)).save_to_bufferv("png", ["compression"], ["1"])
    if not ok:
        raise Trouble("the picture of the screen could not be made")
    return bytes(data), want


# ---- a window that tells nothing about itself ----

class BlindScreen:
    """A window without accessibility, as games and some terminals have. It can be looked at, and worked with real keys and the real mouse."""
    url = host = ""
    partial = False
    dialog = None
    blind = True                                                    # the pilot adds what is drawn in it (eyes.Painted)

    def __init__(self, desk: "LinuxDesktop", info: WindowInfo, key: int):
        self._desk, self._info, self.key = desk, info, key
        self.app, self.bundle, self.title, self.pid, self.frame = info.app or "the app", info.bundle, info.title, info.pid, info.frame
        self.rows: list[Row] = []
        self.is_browser = desk.browses(info)

    def _no(self) -> Trouble:
        return Trouble(f"{self.app} does not tell me what is in its window. Keys and the mouse work there")

    def _now(self) -> WindowInfo:
        w = self._desk.same(self._info)
        if w is None:
            raise Trouble(f"the window of {self.app} is gone")
        self._info, self.title, self.frame = w, w.title, w.frame
        return w

    def _ready(self) -> tuple[WindowInfo, Hands]:
        """In front, and allowed. Keys go to whoever is in front, so this comes before each of them."""
        self._desk.check()
        w = self._now()
        if off_limits(w):
            raise Trouble("I don't press anything there")
        shut.check(w, self._desk.closed)
        if self._desk.hands is None:
            raise Trouble("I have no way to use the keyboard and the mouse here")
        if not w.current:
            self._desk.front(w)
        return self._now(), self._desk.hands

    def read(self) -> None:
        self._desk.check()
        shut.check(self._now(), self._desk.closed)

    read_all = read

    def press(self, row: Row) -> None: raise self._no()
    def set(self, row: Row, value: str, add: bool = False) -> None: raise self._no()
    def focus(self, row: Row) -> None: raise self._no()
    def menu(self, path: list[str]) -> None: raise self._no()
    def menu_commands(self) -> list[list[str]]: return []
    def shortcut(self, path: list[str]) -> str: return ""
    def focused(self) -> Row | None: return None
    def whole(self, row: Row) -> str: return row.value
    def selection(self) -> str: return ""
    def replace(self, text: str) -> Callable[[], None]: raise self._no()

    def type(self, text: str) -> None:
        if re.search(r"[\x00-\x08\x0a-\x1f\x7f]", text):        # a new line could send what stands there, so that is a key of its own and is judged as one
            raise Trouble("one line at a time here, and enter with key")
        hands = self._ready()[1]
        app = self._desk.app_of(self._info)
        if hasattr(hands, "paste"):
            hands.paste = "ctrl+shift+v" if app and "TerminalEmulator" in app.categories else "ctrl+v"
        hands.type(text.replace("\t", " "))        # as a key it goes to the next control

    def key_press(self, combo: str) -> None:
        self._ready()[1].key(combo)

    def scroll(self, way: str, row: Row | None = None) -> None:
        w, hands = self._ready()
        at = w.frame.middle if w.frame else (None, None)
        hands.wheel(*at, "up" if way in ("up", "top") else "down", 60 if way in ("top", "bottom") else 5)

    def raise_(self) -> None:
        self._desk.front(self._now())

    def window(self, act: str) -> None:
        self._desk.act(self._now(), act)

    def move(self, to: Rect) -> None:
        self._desk.move(self._now(), to)

    def touch(self, act: dict) -> None:
        w, hands = self._ready()
        touch(hands, act, w.frame, f"the desktop does not say where the window of {self.app} is")

    def twin(self) -> "BlindScreen":
        return BlindScreen(self._desk, self._info, self.key)


def _spot(v: Any) -> tuple[int, int]:
    try:
        x, y = v
        return int(x), int(y)
    except (TypeError, ValueError, OverflowError):
        raise Trouble("that is not a place on the screen") from None


def touch(hands: Hands, act: dict, inside: Rect | None, lost: str = "") -> None:
    """Does a point, drag, wheel or hold step. Every place has to be inside that window."""
    def seconds(or_: float) -> float:
        try:
            return min(10.0, max(0.0, float(act.get("seconds") or or_)))
        except (TypeError, ValueError):
            return or_
    do = act.get("do")
    if do == "hold":
        return hands.hold(str(act.get("keys") or ""), seconds(.5))
    if inside is None:
        raise Trouble(lost or "the desktop does not say where that window is")
    if do == "drag":
        path = [_spot(p) for p in (act.get("path") or [act.get("from"), act.get("to")])]
    elif do == "wheel" and act.get("x") is None:
        path = [inside.middle]
    else:
        path = [_spot((act.get("x"), act.get("y")))]
    if len(path) > 500 or not all(inside.holds(*p) for p in path):
        raise Trouble("that place is outside the window")
    if do == "point":
        how = str(act.get("how") or "")
        if how not in ("", "double", "right", "middle", "hover", "press"):
            raise Trouble(f"I can't click like that: {quote(cut(how, 20))}")
        if how == "press" and act.get("seconds"):
            hands.drag([path[0], path[0]], seconds(1))          # kept down in one place
        else:
            hands.click(*path[0], how)
    elif do == "drag":
        if len(path) < 2:
            raise Trouble("a drag needs two places")
        hands.drag(path, seconds(.4))
    elif do == "wheel":
        try:
            clicks = max(1, min(50, int(act.get("clicks") or 3)))
        except (TypeError, ValueError):
            clicks = 3
        hands.wheel(*path[0], str(act.get("way") or "down"), clicks)
    else:
        raise Trouble("I can't do that with the mouse")


class WholeScreen(BlindScreen):
    """A whole display, for what belongs to no window: a panel, or something dragged from one app to another."""
    blind = False

    def __init__(self, desk: "LinuxDesktop", number: int, at: Rect):
        self._desk, self.key, self.frame, self.rows = desk, -1_000_000 - number, at, []
        self.app, self.bundle, self.pid, self.is_browser = "Linux", "", 0, False
        self.title = "The whole screen" if number == 1 else f"Screen {number}"
        self._number = number

    def _no(self) -> Trouble:
        return Trouble("this is the whole screen. Use point, drag and hold here, or look to get back to the window in front")

    def _now(self): raise self._no()
    def read(self) -> None: self._desk.check()
    read_all = read
    def type(self, text: str) -> None: raise self._no()
    def key_press(self, combo: str) -> None: raise self._no()
    def scroll(self, way: str, row: Row | None = None) -> None: raise self._no()
    def raise_(self) -> None: pass
    def twin(self) -> "WholeScreen": return WholeScreen(self._desk, self._number, self.frame)

    def touch(self, act: dict) -> None:
        self._desk.check()
        if self._desk.hands is None:
            raise Trouble("I have no way to use the keyboard and the mouse here")
        stack = self._desk.stack()
        spots = [act.get("from"), act.get("to"), *(act.get("path") or [])] if act.get("do") == "drag" else [(act.get("x"), act.get("y"))] if act.get("x") is not None else []
        if act.get("do") == "hold":
            if any(w.current and (off_limits(w) or self._desk.private(w)) for w in stack) or self._desk.guarded():
                raise Trouble("I don't press anything there")
        for p in spots:
            if p is None:
                continue
            x, y = _spot(p)
            top = next((w for w in stack if w.frame and not w.minimized and w.frame.holds(x, y)), None)
            if top and (off_limits(top) or self._desk.private(top)):
                raise Trouble("that is private, so I stay out of it")
        touch(self._desk.hands, act, self.frame)


# ---- the desktop ----

class LinuxDesktop:
    """`closed` is the user's list of what is private (closed.Closed). Password managers are private without it, too."""
    def __init__(self, compositor: Compositor | None = None, *, apps: Apps | None = None, hands: Hands | None = None, closed: shut.Closed | None = None, spi: Any = None, portal: Callable[[], bytes] | None = None):
        self.comp, self.apps, self.hands, self.closed, self._portal = compositor, apps or Apps(), hands, closed, portal
        self.name = compositor.name if compositor else "plain"
        self._spi_module = spi
        self._lock = threading.RLock()
        self._stop: Callable[[], bool] = lambda: False
        self._made: dict[Any, tuple[Screen, float]] = {}            # by window: what was made for it, and when
        self._keys: dict[Any, int] = {}
        self._listed: list[WindowInfo] = []
        self._front: Any = None                                     # the last window that was in front
        self._mute: set[str] = set()                                # programs that were asked once and told nothing
        self.apps.running = self._running
        if hasattr(hands, "check"):
            hands.check = self.check                                # so that "stop" ends a drag or a long text

    # -- small things --

    @property
    def _spi(self) -> Any:
        if self._spi_module is None:
            try:
                self._spi_module = importlib.import_module("..atspi", __package__)
            except Exception:
                self._spi_module = False
        return self._spi_module or None

    def until(self, stop: Callable[[], bool]) -> None:
        self._stop = stop

    def check(self) -> None:
        if self._stop():
            raise Halt()

    def _nap(self, seconds: float) -> None:
        self.check()
        time.sleep(seconds)

    def private(self, w: WindowInfo, url: str = "") -> bool:
        return shut.why_not(w, self.closed) is not None or bool(url and self.closed and self.closed.is_private(w, url=url))

    def app_of(self, w: WindowInfo) -> App | None:
        return self.apps.owner(w.pid, w.bundle, w.app)

    def browses(self, w: WindowInfo) -> bool:
        a = self.app_of(w)
        return bool(a and a.is_browser)

    @staticmethod
    def _id(w: WindowInfo) -> Any:
        """The same for a window as long as it lives."""
        try:
            hash(w.handle)
            return (w.pid, w.handle) if w.handle is not None else (w.pid, w.title)
        except TypeError:
            return (w.pid, repr(w.handle))

    # -- windows --

    def stack(self) -> list[WindowInfo]:
        """All windows from the front to the back, also those nobody may look at. Never TerpPilot's own."""
        if self.comp:
            found = self.comp.windows()
        elif self._spi:
            found = [WindowInfo(0, app, title, active, "", pid, node) for node, pid, app, title, active in self._spi.windows()]
            found.sort(key=lambda w: not w.current)
        else:
            raise Trouble("I can't see the windows of this desktop. Accessibility is off, or its Python package is missing. The command terppilot doctor says what to do")
        me = os.getpid()
        out = [w for w in found if w.pid != me and not _OURS.search(w.bundle) and not _SHELL.search(w.bundle)]
        for w in out:
            if a := self.app_of(w):
                w.app = a.name                                      # "Files", not "org.gnome.Nautilus"
        return out

    def _running(self) -> list[App]:
        try:
            return [a for w in self.stack() if (a := self.app_of(w))]
        except Trouble:
            return []

    def guarded(self) -> bool:
        """Is the desktop asking for a password right now, or locked? Not every window manager lists such a window, so accessibility is asked, too."""
        try:
            if any(w.current and off_limits(w) for w in self.stack()):
                return True
        except Trouble:
            pass
        try:
            return bool(self._spi) and any(off_limits(WindowInfo(0, app, title)) for _, _, app, title, _ in self._spi.windows())
        except Exception:
            return False

    def windows(self) -> list[WindowInfo]:
        out = [w for w in self.stack() if not off_limits(w) and (w.title or w.current)]
        front = self._first(out)
        if front:
            out.sort(key=lambda w: w is not front)
        out = out[:40]
        for n, w in enumerate(out, 1):
            w.number, w.current = n, w is front
            if self.private(w):
                w.heading, w.title = w.title, shut.TITLE            # closed.py still knows it by its real one
        self._listed = out
        return list(out)

    def _first(self, stack: list[WindowInfo]) -> WindowInfo | None:
        """The window in front. While TerpPilot's own is, it is the one that was in front before."""
        here = next((w for w in stack if w.current), None)
        if here:
            self._front = self._id(here)
            return here
        up = [w for w in stack if not w.minimized]
        return next((w for w in up if self._id(w) == self._front), None) or (up[0] if up else None)

    def same(self, w: WindowInfo) -> WindowInfo | None:
        """That window as it is now."""
        want, all_ = self._id(w), self.stack()
        return next((x for x in all_ if self._id(x) == want), None)

    def current(self) -> Screen | None:
        stack = self.stack()
        if any(w.current and off_limits(w) for w in stack):         # while the desktop asks for a password there is no window, not even the one behind it
            return None
        w = self._first([w for w in stack if not off_limits(w)])
        return self.screen(w) if w else None

    def view(self, number: int) -> Screen:
        w = next((w for w in self._listed or self.windows() if w.number == number), None)
        now = self.same(w) if w else None
        if now is None or off_limits(now):
            raise Trouble(f"there is no window {number}")
        self.front(now)
        s = self.screen(self.same(now) or now)
        if not self.private(now):                                   # it may be brought up, but not read
            s.read()
        return s

    def screen(self, w: WindowInfo, patience: float = 0) -> Screen:
        """What is in that window. `patience`: how long to wait until an app that has just started tells something about itself."""
        id_ = self._id(w)
        with self._lock:
            key = self._keys.setdefault(id_, len(self._keys) + 1)
            made = self._made.get(id_)
            if len(self._made) > 200:
                alive = {self._id(x) for x in self.stack()}
                self._made = {k: v for k, v in self._made.items() if k in alive}
        if made:
            s, at = made
            if not isinstance(s, BlindScreen):
                if not getattr(s, "lost", False):
                    return s
            elif patience <= 0 and time.monotonic() - at < 3 and w.current <= s._info.current:      # asking again and again takes time, too. But one that has just come to the front can be told from its twins now
                s._info, s.title, s.frame = w, w.title, w.frame
                return s
        node, program = None, w.bundle or w.app
        end = time.monotonic() + (0 if program in self._mute else patience)
        while self._spi:
            node = self._node(w)
            if node is not None or time.monotonic() >= end:
                break
            self._nap(.04)
            getattr(self._spi, "_silent", {}).clear()               # an app that is busy starting gives no answer yet, and atspi.py would not ask it again for a while
        if node is None and patience:
            self._mute.add(program)                                 # do not wait for it a second time
        s = self._speaking(node, w, id_, key) if node is not None else BlindScreen(self, w, key)
        self._mute.discard(program) if node is not None else None
        with self._lock:
            self._made[id_] = (s, time.monotonic())
        return s

    @staticmethod
    def _talks(pid: int) -> bool:
        """Is this a program that will tell something as soon as it is ready? The libraries it has loaded say so."""
        try:
            return bool(re.search(r"libatk-bridge|libgtk-[34]|libQt\dGui|/(?:chrome|electron|chromium)\b|libreoffice|libxul", Path(f"/proc/{pid}/maps").read_text(errors="replace")))
        except FileNotFoundError:
            return False
        except OSError:
            return True

    def _node(self, w: WindowInfo) -> Any:
        if not self.comp and w.handle is not None:
            return w.handle
        try:
            node = self._spi.find(w.pid, w.title, w.app)
            stack = self.stack()
            if node is None:                                        # it has no title there, or this window manager does not tell the process: its app has to do
                mine = self.app_of(w)
                if mine and sum(self.app_of(x) is mine for x in stack) == 1:
                    fits = [n for n, pid, app, _, _ in self._spi.windows() if pid != os.getpid() and self.apps.owner(pid, app) is mine]           # TerpPilot itself runs in Python, as many small programs do
                    return fits[0] if len(fits) == 1 else None
                return None
            others = [x for x in stack if x.pid == w.pid and self._id(x) != self._id(w)]
            if others:                                              # another window of the same program must not be taken for this one
                known = self._spi.windows()
                title = next((flat(t) for n, _, _, t, _ in known if n == node), "")
                if title != flat(w.title) and title in [flat(x.title) for x in others]:
                    return None
                twins = [x for x in others if flat(x.title) == flat(w.title)]
                if twins:
                    return self._which(w, twins, node, known)
            return node
        except Exception:                                           # it hangs, or accessibility is off: then it is a window that tells nothing
            return None

    def _which(self, w: WindowInfo, twins: list[WindowInfo], node: Any, known: list) -> Any:
        """Two windows of one program with the same title, such as a dialog and its parent. None as long as nothing tells them apart: better a window that tells nothing than the wrong one."""
        with self._lock:
            taken = [getattr(self._made.get(self._id(x), (None,))[0], "tied", None) for x in twins]
        pid = next((p for n, p, _, _, _ in known if n == node), 0)
        same = [(n, active) for n, p, _, t, active in known if p == pid and flat(t) == flat(w.title)]
        fits = [f for f in same if f[0] not in taken]
        if len(same) <= len(twins) or len(fits) > 1:                # one of them is not known there yet, or both are new
            fits = [f for f in fits if f[1] == w.current]
        return fits[0][0] if len(fits) == 1 else None

    def _speaking(self, node: Any, w: WindowInfo, id_: Any, key: int) -> Screen:
        def now() -> WindowInfo:
            got = self.same(w)
            if got is None:
                raise Trouble(f"the window of {w.app} is gone")
            return got
        more: dict[str, Any] = {"hands": self.hands}
        if self.comp:
            more.update(activate=lambda: self.front(now()), act=lambda what: self.act(now(), what), move=lambda to: self.move(now(), to), frame=lambda: self.same(w))
        more["is_private"] = lambda *a, **k: shut.why_not(a[0] if a else None, self.closed) is not None
        s = _spoken(self._spi.AtspiScreen)(node, **more)
        s.key, s.stopped, s.tied = key, lambda: self._stop(), node
        if self.comp:
            s.said = lambda: getattr(self.same(w), "title", "")
            s.pid, s.bundle = w.pid or s.pid, w.bundle or s.bundle
        if a := self.app_of(w):
            s.app, s.is_browser = a.name, a.is_browser or s.is_browser
        return s

    # -- moving them --

    def front(self, w: WindowInfo) -> None:
        """Brings it up, and makes sure that it is there: keys go to whoever is in front."""
        self.check()
        if w.current and not w.minimized:
            return
        if self.comp:
            self.comp.activate(w.handle)
        else:
            self.screen(w).raise_()
        end = time.monotonic() + 1.5
        while time.monotonic() < end:
            now = self.same(w)
            if now is None:
                raise Trouble(f"the window of {w.app} is gone")
            if now.current:
                self._front = self._id(w)
                return
            self._nap(.02)
        raise Trouble(f"{w.app} did not come to the front")

    def act(self, w: WindowInfo, what: str) -> None:
        self.check()
        if self.comp:
            self.comp.act(w.handle, what)
            return
        try:
            self.screen(w).window(what)
        except Trouble:
            if what != "close" or not w.current or self.hands is None or getattr(self.hands, "name", "") == "nobody":
                raise
            self.hands.key("alt+f4")

    def move(self, w: WindowInfo, to: Rect) -> None:
        self.check()
        if not self.comp:
            raise Trouble("this desktop does not let me move windows")
        self.comp.move(w.handle, to)

    # -- apps --

    def names(self) -> list[str]:
        """Names of apps, for the ears."""
        return list(dict.fromkeys([a.name for a in self._running()] + self.apps.names()))

    def named(self, name: str) -> tuple[str, str] | None:
        """The app with exactly this name: what it is called, and its bundle."""
        try:
            a = self.apps.find(name, loose=False)
        except Trouble:
            return None
        return (a.name, a.id.lower()) if a and plain(name).replace(" ", "") in {n.replace(" ", "") for n in (*a.names, fold(a.program))} else None

    def has(self, app: str) -> bool:
        try:
            return self.apps.folder(app) is not None or self.apps.find(app, loose=False) is not None
        except Trouble:
            return True                                             # there are two of them, and opening it asks which one

    def has_numbered(self, base: str) -> bool:
        """Bare vendor words may be too vague to launch, yet identify a family of editions."""
        version = re.compile(re.escape(base) + r"(?: \d+)+")

        def matches(app: App) -> bool:
            return any(version.fullmatch(n) for n in app.names)

        return any(map(matches, self.apps.all())) or any(map(matches, self.apps.running()))

    def _of(self, name: str) -> tuple[App | None, list[WindowInfo]]:
        """An app and its windows from the front to the back. Some have a window but are not in the menus."""
        want = plain(name)
        app = self.apps.find(name)
        stack = [w for w in self.stack() if not off_limits(w)]
        mine = [w for w in stack if app and self._belongs(w, app)]
        if not mine and want:
            mine = [w for w in stack if want in (fold(w.app), fold(w.bundle), fold(w.bundle.rsplit(".", 1)[-1]))]
        return app, mine

    def _belongs(self, w: WindowInfo, app: App) -> bool:
        a = self.app_of(w)
        return a is app or bool(a and a.program and a.program == app.program and a.names == app.names)

    def is_running(self, app: str) -> bool:
        try:
            return bool(self._of(app)[1])
        except Trouble:
            return False

    @staticmethod
    def _chrome(pid: int) -> bool:
        """Only the system installation of stable Chrome. Window names and desktop IDs can be chosen by any app."""
        if not pid:
            return False
        try:
            chrome = os.stat("/opt/google/chrome/chrome")
            return chrome.st_uid == 0 and not chrome.st_mode & 0o022 and os.path.samestat(chrome, os.stat(f"/proc/{pid}/exe"))
        except OSError:
            return False

    def chrome_window(self) -> tuple[Screen, Callable[[], bool]]:
        """Never start a profile or guess between windows of different profiles."""
        self.check()
        stack = self.stack()
        choices = [w for w in stack if self._chrome(w.pid)]
        w = next((w for w in choices if w.current), None)
        if w is None:
            if len(choices) != 1:
                raise Trouble("Bring the Google Chrome window you want to the front and ask again")
            w = choices[0]
        if off_limits(w) or self.private(w):
            raise Trouble("I stay out of that window")
        s = self.screen(w)
        # The compositor and the accessibility bus must identify the very same program.
        if not s.is_browser or not getattr(s, "acc", None) or self._spi._pid(s.acc.bus) != w.pid:
            raise Trouble("I could not verify Google Chrome's controls")
        peer = s.acc
        if sum(x.pid == w.pid for x in choices) > 1:
            # Different profiles can share a process. Do not rely on fuzzy title matching across them.
            matches = [a for a, pid, _, title, _ in self._spi.windows() if pid == w.pid and title and title == w.title]
            if matches != [peer]:
                raise Trouble("I could not tell the Chrome windows apart")

        def here() -> bool:
            now = self.same(w)
            return bool(now and now.current and s.acc == peer and now.pid == w.pid and self._chrome(now.pid) and not off_limits(now) and not self.private(now)
                        and self.screen(now) is s)

        self.front(w)
        if not here():
            raise Trouble("I could not confirm the Chrome window in front")
        return s, here

    def open(self, app: str) -> Screen:
        return self._open(app)[0]

    def open_identified(self, app: str) -> tuple[Screen, str | None]:
        """Open once and identify a native app for a possible follow-up.

        The role's default may change after launch. A folder, or a window
        merely learned while waiting for startup, doesn't identify an app.
        """
        screen, target = self._open(app)
        if not target or target.is_browser or screen.is_browser or screen.app != target.name:
            return screen, None
        return screen, target.name if self.apps.unique_owner(screen.bundle) is target else None

    def foreground(self, screen: Screen) -> WindowInfo | None:
        """Require actual focus. current() may recall another workspace when no window has focus."""
        stack = self.stack()
        front = [w for w in stack if w.current]
        self.check()
        if len(front) == 1 and not getattr(screen, "lost", False):
            w = front[0]
            if (w.handle and not w.minimized and not getattr(w, "behind_terppilot", False)
                    and sum(x.handle == w.handle for x in stack) == 1
                    and self._keys.get(self._id(w)) == screen.key and (not w.pid or w.pid == screen.pid)
                    and not off_limits(w) and not self.private(w, screen.url)):
                return w
        return None

    def open_focused(self, app: str) -> Screen:
        """Open once and verify the chosen app is in front. This does not identify a window to close."""
        screen, target = self._open(app, focused=True)
        self.check()
        if (target and screen.app == target.name and self.apps.unique_owner(screen.bundle) is target
                and not getattr(screen, "lost", False) and getattr(screen, "dialog", None) is None):
            w = self.foreground(screen)
            if w and (w.app, w.bundle) == (screen.app, screen.bundle):
                return screen
        raise Trouble("I could not confirm that the requested app is in front")

    def _open(self, app: str, *, focused: bool = False) -> tuple[Screen, App | None]:
        self.check()
        if not isinstance(app, str) or "/" in app or ":" in app or not fold(app):
            raise Trouble("that is not the name of an app")
        folder = self.apps.folder(app)
        if folder:
            if focused:
                raise Trouble("that names a folder. Please say the name of the app")
            files = self.apps.role("files")
            before = self._ids()
            return self._wait(self.apps.show(folder, self._token(files)), before, fold(folder.name)), None
        found, mine = self._of(app)
        up = [w for w in mine if not w.minimized] or mine
        if up:
            w = next((w for w in up if w.current), up[0])
            if focused and (not found or self.apps.unique_owner(w.bundle) is not found):
                raise Trouble("I could not verify which app owns that window")
            try:
                self.front(w)
                return self.screen(self.same(w) or w), found
            except Trouble:
                if self.comp or not found or not found.dbus:        # without a window manager to ask, the app itself can bring its window up
                    raise
        if not found:
            raise Trouble(f"no installed app is called {quote(cut(flat(app), 60))}")
        before = self._ids()                                        # a list that could not be had must not let every window look new, so this may raise
        return self._wait(self.apps.start(found, self._token(found)), before), found

    def window_of(self, name: str) -> Screen:
        """The window of an app that is open, without bringing it up. Otherwise the app is opened."""
        w = next((w for w in self._of(name)[1] if not w.minimized), None)
        return self.screen(w) if w else self.open(name)

    def _token(self, app: App | None) -> str:
        """On Wayland a window may only come up with a permit. Not every Compositor can give one: then the window is brought up afterwards."""
        give = getattr(self.comp, "token", None)
        if not give or not app:
            return ""
        try:
            return str(give(app.id) or "")
        except Exception:
            return ""

    def _ids(self) -> set:
        return {self._id(w) for w in self.stack()}

    def _wait(self, begun: Started, before: set, title: str = "") -> Screen:
        """Until that app has a new window in front, or has brought up one that was there already."""
        app, began = begun.app, time.monotonic()
        end = began + (_SLOW if app.slow or app.is_browser else _LATE)
        strange: dict[Any, float] = {}
        last = end + _LATE
        def busy(since: float) -> None:
            """A window manager can be too busy to answer while a big app starts: KWin 5 reads the whole program first, for seconds with Chrome. That is not the app's fault, so it does not count."""
            nonlocal end
            self._nap(.2)
            end = min(last, end + time.monotonic() - since)
        while time.monotonic() < end:
            self.check()
            asked = time.monotonic()
            passed = asked - began
            try:
                stack = [w for w in self.stack() if not off_limits(w)]
            except Trouble:
                busy(asked)
                continue
            new = [w for w in stack if self._id(w) not in before]
            mine = [w for w in stack if self._belongs(w, app)]
            got = next((w for w in new if self._belongs(w, app) or begun.pid and _below(w.pid, begun.pid)), None)
            if got and not self._belongs(got, app):
                self.apps.learn(got.bundle, app)
            if not got and passed > .25:                            # one that was there took it over, such as a new tab in a browser
                got = next((w for w in mine if w.current and (not title or title in fold(w.title))), None) or (mine[0] if mine and passed > (.4 if app.is_browser else 1.2) else None)
            if not got:                                             # some call their window something else entirely
                for w in new:
                    if not self.app_of(w) and time.monotonic() - strange.setdefault(self._id(w), time.monotonic()) > (.7 if w.current else 1.5):
                        got = w
                        self.apps.learn(w.bundle, app)
                        break
            if got:
                try:
                    if not got.current:
                        try:
                            self.front(got)
                        except Trouble:
                            if self.same(got) is None:              # a picture that only shows while it starts
                                continue
                    got = self.same(got) or got
                except Trouble:
                    busy(asked)
                    continue
                return self.screen(got, 4 if self._talks(got.pid or begun.pid) else .2)
            if begun.failed and passed > .3:
                raise Trouble(f"{app.name} ended right after it was started")
            self._nap(.03 if self.comp else .1)
        if not self.comp:                                           # it may well be there
            raise Trouble(f"{app.name} was started, but I can't see its window. On this desktop I only see the apps that tell what is in their windows")
        raise Trouble(f"{app.name} was started, but no window came up")

    def quit(self, app: str) -> None:
        _, mine = self._of(app)
        if not mine:
            raise Trouble(f"{cut(flat(app), 60)} is not open")
        name, ids = mine[0].app, {self._id(w) for w in mine}
        for w in mine:
            try:
                self.act(w, "close")                                # politely: an app with unsaved work still asks
            except Trouble:
                if self.same(w):
                    raise
        end = time.monotonic() + 3
        while time.monotonic() < end:
            try:
                if not ids & self._ids():
                    return
            except Trouble:
                pass
            self._nap(.04)
        raise Trouble(f"{name} is still open. It may be asking about unsaved work")

    # -- the web --

    def go(self, url: str, source: Screen | None = None) -> Screen:
        self.check()
        good = address(url)
        if not good:
            raise Trouble("that is not a web address I can open")
        browser = None
        if source is not None and source.is_browser and not good.startswith("mailto:"):
            browser = self.apps.owner(source.pid, source.bundle, source.app)
        before = self._ids()
        s = self._wait(self.apps.browse(good, browser, self._token(browser or self.apps.browser())), before)
        if good.startswith("mailto:") or isinstance(s, BlindScreen):
            return s
        want, end = site(good), time.monotonic() + 8
        while time.monotonic() < end:                               # the address appears once the site has answered
            self.check()
            now = s
            try:
                now = self.current() or s
                now.read()
                if _related(site(now.url or now.host), want) and len(now.rows) > 3:
                    return now
            except Trouble:
                pass
            self._nap(.1)
        # A site may send its visitors elsewhere, so what the browser shows now is what counts. But only the browser: the user may be in another app by now.
        now = self.current()
        return now if now and now.pid == s.pid else s

    # -- pictures --

    def screens(self) -> list[tuple[str, Rect, float]]:
        return self.comp.screens() if self.comp else []

    def whole(self, number: int = 1) -> Screen:
        """A whole display, to use the mouse on it."""
        all_ = self.screens()
        if not all_:
            raise Trouble("this desktop does not tell me about its screens, so I can only work inside a window")
        if not 0 < number <= len(all_):
            raise Trouble(f"there is no screen {number}")
        return WholeScreen(self, number, all_[number - 1][1])

    def own_frames(self) -> list[Rect]:
        """Where TerpPilot's own windows are, as far as the desktop tells it."""
        get = getattr(self.comp, "own_frames", None)
        try:
            return get() if get else []
        except Trouble:
            return []

    def hidden(self) -> list[Rect]:
        """Where the windows are that nobody may picture."""
        return [w.frame for w in self.stack() if w.frame and not w.minimized and (off_limits(w) or self.private(w))]

    def _all(self) -> Rect | None:
        at = [r for _, r, _ in self.screens()]
        if not at:
            return None
        x, y = min(r.x for r in at), min(r.y for r in at)
        return Rect(x, y, max(r.x + r.w for r in at) - x, max(r.y + r.h for r in at) - y)

    def picture(self, screen: Screen | None = None) -> tuple[bytes, Rect]:
        """A PNG and the place it shows. Private windows are black in it."""
        self.check()
        stack, whole = [w for w in self.stack() if not w.minimized], False
        if self.guarded():
            raise Trouble("the desktop is asking for a password or a permission, so I don't look")
        if screen is not None and (isinstance(screen, WholeScreen) or getattr(screen, "whole_screen", False)):
            whole = True
        elif screen is not None:
            mine = next((w for w in stack if self._keys.get(self._id(w)) == screen.key or not self.comp and w.pid == screen.pid and w.title == screen.title), None)
            if mine and self.private(mine, screen.url):
                raise Trouble("that is private, so I stay out of it")
        area = screen.frame if screen is not None else None
        if screen is not None and self.comp and not whole:
            area = next((w.frame for w in stack if self._keys.get(self._id(w)) == screen.key), None) or area
        secret = [w for w in stack if off_limits(w) or self.private(w)]
        if any(not w.frame for w in secret) and (area is None or any(not w.frame and w.title for w in secret)):
            raise Trouble("a private window is open and I can't tell where it is, so I don't take a picture")
        order = [(w.frame, w in secret) for w in stack if w.frame]
        desk, why = None, None
        if self.comp:
            try:
                desk = self._all()
                if desk and area:
                    area = _overlap(area, desk)
                    if area is None:
                        raise Trouble("that window is not on the screen")
                png = self.comp.picture(area)
                w, h = size(png)
                return retouch(png, area or desk or Rect(0, 0, w, h), None, order)
            except Trouble as e:
                why = e
        try:
            png = self._from_portal()
        except Trouble as e:
            raise why or e from None
        w, h = size(png)
        return retouch(png, desk or Rect(0, 0, w, h), area, order)

    def _from_portal(self) -> bytes:
        if self._portal is None:
            try:
                from ..hands.portal import portal_picture
            except Exception:
                raise Trouble("this desktop gives me no picture of the screen") from None
            self._portal = portal_picture
        try:
            return self._portal()
        except Trouble as e:
            if "no portal" in str(e):
                raise Trouble("this desktop gives me no picture of the screen. The package xdg-desktop-portal and the one for this desktop may help") from e
            raise


@functools.lru_cache(4)
def _spoken(kind: type) -> type:
    """An AtspiScreen that keeps its number in its twin. Some apps, such as Qt's, give their window no name: then it has the one that the window manager shows."""
    class Spoken(kind):
        said: Callable[[], str] = staticmethod(lambda: "")
        lost = False                            # the app has made what it tells anew, so this has to be looked for again

        def _read(self, *a):
            try:
                super()._read(*a)
            except Trouble as e:
                self.lost = str(e) == "that window is gone"
                raise
            if not self.rows and self._place() is None:             # it closed while it was read: that is not an empty window
                self._gone()
                raise Trouble("that window is gone")

        @property
        def title(self) -> str:
            return super().title or self.said()

        def twin(self):
            t = super().twin()
            t.__class__ = type(self)
            for k in ("key", "said", "stopped", "pid"):
                setattr(t, k, getattr(self, k))
            return t
    Spoken.__name__ = kind.__name__
    return Spoken


def _below(pid: int, top: int) -> bool:
    """Was this process started by that one?"""
    for _ in range(12):
        if pid == top:
            return True
        if pid < 2:
            return False
        try:
            pid = int(Path(f"/proc/{pid}/stat").read_text(errors="replace").rpartition(")")[2].split()[1])
        except (OSError, IndexError, ValueError):
            return False
    return False


def site(url: str) -> str:
    try:
        h = (urlsplit(url if "//" in url else "https://" + url).hostname or "").lower()
    except ValueError:
        return ""
    return re.sub(r"^www\.", "", re.sub(r"(^|\.)twitter\.com$", r"\1x.com", h))


def _related(a: str, b: str) -> bool:
    return bool(a and b) and (a == b or a.endswith("." + b) or b.endswith("." + a))


# ---- which desktop runs ----

def _socket(path: str) -> bool:
    try:
        return stat.S_ISSOCK(os.stat(path).st_mode)
    except OSError:
        return False


_TELLING = ("WAYLAND_DISPLAY", "DISPLAY", "XAUTHORITY", "SWAYSOCK", "HYPRLAND_INSTANCE_SIGNATURE", "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE")


def session() -> dict[str, str]:
    """What a program needs to know to reach the desktop. Started by systemd or over SSH, some of it is missing, and then the sockets tell."""
    out = {k: os.environ[k] for k in _TELLING if os.environ.get(k)}
    run = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    if ("DISPLAY" not in out or "XDG_CURRENT_DESKTOP" not in out) and _socket(run + "/systemd/private"):          # the desktop tells systemd what it started with
        try:
            told = subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True, text=True, timeout=2, stdin=subprocess.DEVNULL).stdout
            for line in told.splitlines():
                k, _, v = line.partition("=")
                if k in _TELLING and v and "$" not in v:
                    out.setdefault(k, v)
        except (OSError, subprocess.SubprocessError):
            pass
    if "WAYLAND_DISPLAY" not in out and out.get("XDG_SESSION_TYPE") != "x11" and "DISPLAY" not in out:
        found = [p for p in sorted(glob.glob(run + "/wayland-*")) if _socket(p)]
        if found:
            out["WAYLAND_DISPLAY"] = os.path.basename(found[0])
    if "WAYLAND_DISPLAY" in out:
        if "SWAYSOCK" not in out and "HYPRLAND_INSTANCE_SIGNATURE" not in out:
            sway = [p for p in glob.glob(f"{run}/sway-ipc.{os.getuid()}.*.sock") if _socket(p) and os.path.exists("/proc/" + p.rsplit(".", 2)[1])]
            if len(sway) == 1 and out.get("XDG_CURRENT_DESKTOP", "sway").lower() in ("sway", "wlroots"):
                out["SWAYSOCK"] = sway[0]
            hypr = [p for p in glob.glob(run + "/hypr/*/.socket.sock") if _socket(p)]
            if len(hypr) == 1 and out.get("XDG_CURRENT_DESKTOP", "hyprland").lower() == "hyprland":
                out["HYPRLAND_INSTANCE_SIGNATURE"] = hypr[0].split("/")[-2]
    elif "DISPLAY" not in out:
        found = sorted(p for p in glob.glob("/tmp/.X11-unix/X[0-9]*") if _socket(p) and os.stat(p).st_uid in (os.getuid(), 0))
        if len(found) == 1:
            out["DISPLAY"] = ":" + found[0].rsplit("X", 1)[1]
    return out


def order(env: dict[str, str]) -> list[str]:
    """The kinds of desktop this may be, the likeliest first."""
    on = {d.lower() for d in env.get("XDG_CURRENT_DESKTOP", "").split(":")}
    if "WAYLAND_DISPLAY" not in env or env.get("XDG_SESSION_TYPE") == "x11":
        return ["x11"] if "DISPLAY" in env else []
    out = []
    if "SWAYSOCK" in env:
        out.append("sway")
    if "HYPRLAND_INSTANCE_SIGNATURE" in env:
        out.append("hyprland")
    if "kde" in on:
        out.append("kwin")
    if on & {"gnome", "ubuntu", "gnome-classic", "unity", "pop"} and "cosmic" not in on:
        out.append("gnome")
    return list(dict.fromkeys(out + ["wlr", "kwin", "gnome"]))


def _class(kind: str) -> type | None:
    try:
        module = importlib.import_module("." + kind, __package__)
    except Exception:
        return None
    return next((c for c in vars(module).values() if isinstance(c, type) and c.__module__ == module.__name__ and callable(getattr(c, "here", None)) and callable(getattr(c, "activate", None)) and callable(getattr(c, "windows", None))), None)


def compositor(env: dict[str, str] | None = None) -> Compositor | None:
    """The one that fits what runs now, or None."""
    for kind in order(session() if env is None else env):
        cls = _class(kind)
        try:
            if cls and cls.here():
                return cls()
        except Exception:                                           # one that does not answer must not take the others with it
            continue
    return None


def speak_up() -> None:
    """Asks the apps of this session to tell what is in their windows. Many keep quiet until somebody wants to know. Nothing is written to the user's settings."""
    from ..apps import _bus
    bus = _bus()
    if bus:
        try:
            from gi.repository import Gio, GLib
            bus.call("org.a11y.Bus", "/org/a11y/bus", "org.freedesktop.DBus.Properties", "Set", GLib.Variant("(ssv)", ("org.a11y.Status", "IsEnabled", GLib.Variant("b", True))), None, Gio.DBusCallFlags.NONE, 5000, None, None)
        except Exception:
            pass


def _tell_xwayland() -> None:
    """Qt 5 apps look on the X display for the address of the accessibility bus. at-spi-bus-launcher writes it there, but on Wayland it often starts before there is an X display."""
    from ..apps import _bus
    bus = _bus()
    if not bus or not os.environ.get("WAYLAND_DISPLAY") or not os.environ.get("DISPLAY"):
        return
    try:
        from gi.repository import Gio
        from Xlib import X, display
        at = bus.call_sync("org.a11y.Bus", "/org/a11y/bus", "org.a11y.Bus", "GetAddress", None, None, Gio.DBusCallFlags.NONE, 5000, None).unpack()[0]
        d = display.Display()
        try:
            name, text = d.intern_atom("AT_SPI_BUS"), d.intern_atom("STRING")
            if at and not d.screen().root.get_full_property(name, X.AnyPropertyType):
                d.screen().root.change_property(name, text, 8, at.encode())
                d.sync()
        finally:
            d.close()
    except Exception:                                               # then a few apps stay silent, and keys and mouse still work there
        pass


def pick(*, apps: Apps | None = None, hands: Hands | None = None, closed: shut.Closed | None = None) -> LinuxDesktop:
    """The desktop that runs now. What was missing in the environment is put there, because the other parts and the apps need it as well."""
    for k, v in session().items():
        os.environ.setdefault(k, v)
    speak_up()
    threading.Thread(target=_tell_xwayland, daemon=True, name="terp-a11y").start()
    comp = compositor()
    if hands is None:
        try:
            hands = importlib.import_module("..hands", __package__).pick(comp.name if comp else "plain")
        except Exception:
            hands = None
    return LinuxDesktop(comp, apps=apps, hands=hands, closed=closed or shut.Closed())
