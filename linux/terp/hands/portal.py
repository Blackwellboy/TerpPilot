"""Through the desktop portals, the way every desktop on Wayland allows: the user is asked by the desktop itself, once.

    PortalHands()                       real keys and the mouse. The question comes at the first key or click, never before
    PortalHands().ask()                 the question now, for a settings page or the first start
    PortalShortcuts({id: (words, "ctrl+alt+l", called)}).start()        keys that work everywhere: GNOME 48, KDE and Hyprland
    portal_picture()                    a PNG of the whole desktop

Needs PyGObject (gi) for D-Bus. libei is used when it is there: it is quicker, and the only way on some desktops.
"""
from __future__ import annotations

import ctypes as C
import json
import mmap
import os
import secrets
import select
import threading
import time
from pathlib import Path
from typing import Any, Callable
from urllib.parse import unquote, urlparse

from .. import core
from ..core import Rect, Trouble
from . import combo
from .base import KeyHands
from .keymap import Keymap, ask_wayland

NAME, PATH = "org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop"
P = "org.freedesktop.portal."
APP_ID = "org.onlyterp.TerpPilot"          # the name of the .desktop file. Without it a portal cannot say who is asking
WAIT = 120                                  # how long the user has for an answer


class Refused(Trouble):
    """The user said no, or closed the question."""


class Bus:
    """One connection to the portals with a thread of its own, so that signals arrive whatever the rest does."""
    _one: "Bus | None" = None
    _lock = threading.Lock()

    @classmethod
    def get(cls) -> "Bus":
        with cls._lock:
            if cls._one is None or cls._one.con.is_closed():
                if cls._one:
                    cls._one.loop.quit()
                    cls._one = None
                cls._one = cls()
            return cls._one

    def __init__(self):
        try:
            import gi
            gi.require_version("Gio", "2.0")
            from gi.repository import Gio, GLib
        except (ImportError, ValueError):
            raise Trouble("the desktop can't be asked, because PyGObject (python3-gi) is not installed") from None
        self.Gio, self.GLib = Gio, GLib
        self.cx = GLib.MainContext.new()
        stop = Gio.Cancellable()
        guard = threading.Timer(3, stop.cancel)         # a bus that takes the connection and then says nothing
        guard.daemon = True
        guard.start()
        try:
            address = Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION, stop)
            flags = Gio.DBusConnectionFlags
            self.con = Gio.DBusConnection.new_for_address_sync(address, flags.AUTHENTICATION_CLIENT | flags.MESSAGE_BUS_CONNECTION, None, stop)
        except GLib.Error:
            raise Trouble("this session has no D-Bus, so the desktop can't be asked") from None
        finally:
            guard.cancel()
        self.con.set_exit_on_close(False)
        self.loop = GLib.MainLoop.new(self.cx, False)
        threading.Thread(target=self._turn, daemon=True, name="portal").start()
        self._calls = threading.local()
        try:                                # says who is asking. Older portals don't know this, and it may only be done once
            self.call("org.freedesktop.host.portal.Registry", "Register", "(sa{sv})", (APP_ID, {}), timeout=2)
        except Trouble:
            pass

    def _turn(self) -> None:
        self.cx.push_thread_default()
        self.loop.run()

    def later(self, do: Callable[[], Any]) -> Any:
        """Runs it on the thread of this connection, where signals have to be asked for."""
        done, out = threading.Event(), []

        def run(*_):
            try:
                out.append(do())
            finally:
                done.set()
            return False
        source = self.GLib.idle_source_new()
        source.set_callback(run)
        source.attach(self.cx)
        if not done.wait(5):
            raise Trouble("the desktop portal does not answer")
        return out[0] if out else None

    def call(self, face: str, method: str, kinds: str, args: tuple, timeout: float = 5, path: str = PATH, fds: bool = False, name: str = NAME) -> Any:
        try:
            v = self.GLib.Variant(kinds, args)
            if fds:
                out, got = self.con.call_with_unix_fd_list_sync(name, path, face, method, v, None, self.Gio.DBusCallFlags.NONE, int(timeout * 1000), None, None)
                return got.get(out.unpack()[0])
            return self.con.call_sync(name, path, face, method, v, None, self.Gio.DBusCallFlags.NONE, int(timeout * 1000), None).unpack()
        except self.GLib.Error as e:
            err = self.Gio.dbus_error_get_remote_error(e) or ""
            if err.rsplit(".", 1)[-1] in ("UnknownMethod", "UnknownInterface", "ServiceUnknown", "UnknownObject", "NameHasNoOwner", "UnknownProperty", "InvalidArgs") and method in ("Get", "CreateSession", "Screenshot", "Register"):
                raise Trouble("this desktop has no portal for that") from None
            self.Gio.dbus_error_strip_remote_error(e)
            t = Trouble("the desktop portal does not answer" if e.matches(self.Gio.io_error_quark(), self.Gio.IOErrorEnum.TIMED_OUT) or err.endswith("NoReply") else f"the desktop portal said no: {core.cut(core.flat(e.message), 160)}")
            t.dbus = err
            raise t from None

    def get_property(self, face: str, name: str, timeout: float = 3) -> Any:
        return self.call("org.freedesktop.DBus.Properties", "Get", "(ss)", (face, name), timeout)[0]

    def signal(self, face: str, member: str, path: str | None, do: Callable[[tuple], None]) -> Callable[[], None]:
        """Gives the way to end it."""
        n = self.later(lambda: self.con.signal_subscribe(NAME, face, member, path, None, self.Gio.DBusSignalFlags.NONE, lambda c, s, p, i, m, v: do(v.unpack())))
        return lambda: self.con.signal_unsubscribe(n)

    def request(self, face: str, method: str, kinds: str, args: tuple, options: dict | None = None, wait: float = 10, check: Callable[[], None] = lambda: None) -> dict:
        """The way portals answer: the call gives a Request, and that one sends a Response later. `args` without the options, which always come last."""
        token = "terp" + secrets.token_hex(8)
        path = f"{PATH}/request/{self.con.get_unique_name()[1:].replace('.', '_')}/{token}"
        got: list[tuple[int, dict]] = []
        there = threading.Event()

        def answer(v):
            got.append(v)
            there.set()
        ends = [self.signal(P + "Request", "Response", path, answer)]       # before the call, or the answer could be missed
        try:
            real = self.call(face, method, kinds, (*args, dict(options or {}, handle_token=self.GLib.Variant("s", token))), timeout=min(wait, 15))[0]
            if real != path:                # portals from before 0.9 chose the path themselves
                path = real
                ends.append(self.signal(P + "Request", "Response", real, answer))
            end = time.monotonic() + wait
            while not there.wait(.03):
                check()
                if time.monotonic() > end:
                    raise Trouble("nobody answered the question of the desktop" if wait > 30 else "the desktop portal does not answer")
            code, results = got[0]
            if code == 1:
                raise Refused("you said no when the desktop asked")
            if code:
                raise Trouble("the desktop closed the question without an answer")
            return results
        except BaseException:
            if not there.is_set():
                try:
                    self.call(P + "Request", "Close", "()", (), timeout=1, path=path)
                except Trouble:
                    pass
            raise
        finally:
            for e in ends:
                e()

    def session(self, face: str, check: Callable[[], None] = lambda: None) -> str:
        return self.request(face, "CreateSession", "(a{sv})", (), {"session_handle_token": self.GLib.Variant("s", "terp" + secrets.token_hex(8))}, check=check)["session_handle"]


def has(portal: str) -> int:
    """The version of that portal, or 0 when nobody here has it. Asks nobody anything."""
    try:
        v = Bus.get().get_property(P + portal, "version")
        return int(v)
    except (Trouble, TypeError, ValueError):
        return 0


# ---- libei ----

CAPS = dict(pointer=1, absolute=2, keyboard=4, scroll=16, button=32)


def _ei():
    try:
        l = C.CDLL("libei.so.1")
    except OSError:
        return None
    p, u, i, d, b = C.c_void_p, C.c_uint32, C.c_int, C.c_double, C.c_bool
    for name, gives, takes in (("ei_new_sender", p, [p]), ("ei_unref", p, [p]), ("ei_configure_name", None, [p, C.c_char_p]), ("ei_setup_backend_fd", i, [p, i]), ("ei_get_fd", i, [p]), ("ei_dispatch", None, [p]), ("ei_get_event", p, [p]), ("ei_event_unref", p, [p]),
                               ("ei_event_get_type", i, [p]), ("ei_event_get_seat", p, [p]), ("ei_event_get_device", p, [p]), ("ei_now", C.c_uint64, [p]), ("ei_device_ref", p, [p]), ("ei_device_unref", p, [p]), ("ei_device_has_capability", b, [p, i]),
                               ("ei_device_get_region", p, [p, C.c_size_t]), ("ei_region_get_x", u, [p]), ("ei_region_get_y", u, [p]), ("ei_region_get_width", u, [p]), ("ei_region_get_height", u, [p]),
                               ("ei_device_keyboard_get_keymap", p, [p]), ("ei_keymap_get_size", C.c_size_t, [p]), ("ei_keymap_get_fd", i, [p]), ("ei_keymap_get_type", i, [p]), ("ei_event_keyboard_get_xkb_group", u, [p]), ("ei_device_start_emulating", None, [p, u]), ("ei_device_stop_emulating", None, [p]),
                               ("ei_device_frame", None, [p, C.c_uint64]), ("ei_device_pointer_motion_absolute", None, [p, d, d]), ("ei_device_button_button", None, [p, u, b]), ("ei_device_scroll_discrete", None, [p, C.c_int32, C.c_int32]), ("ei_device_keyboard_key", None, [p, u, b])):
        f = getattr(l, name)
        f.restype, f.argtypes = gives, takes
    return l                                # ei_seat_bind_capabilities takes any number of things: see below


class Ei:
    """Sends events to the desktop through libei. `fd` comes from a portal, and belongs to this from here on."""

    def __init__(self, fd: int, need: tuple[str, ...] = ("keyboard", "absolute"), wait: float = 3):
        self.l = l = _ei()
        if not l:
            os.close(fd)
            raise Trouble("libei is not installed")
        self.gone, self.group, self.seq = False, None, 0        # group: the layout that is on, if the desktop says so
        self.devices: dict[int, dict] = {}
        self.lock = threading.RLock()
        self.ei = l.ei_new_sender(None)
        l.ei_configure_name(self.ei, b"TerpPilot")
        if l.ei_setup_backend_fd(self.ei, fd):
            self.close()
            raise Trouble("the desktop's input connection did not open")
        end = time.monotonic() + wait
        while not self.gone and time.monotonic() < end and not all(self.device(n) for n in need):
            select.select([l.ei_get_fd(self.ei)], [], [], .05)
            self.turn()
        settle = time.monotonic() + .05     # a second screen or the state of the keyboard may follow right behind
        while not self.gone and (left := settle - time.monotonic()) > 0:
            select.select([l.ei_get_fd(self.ei)], [], [], left)
            self.turn()
        if self.gone or not self.devices:
            self.close()
            raise Trouble("the desktop closed its input connection")

    def turn(self) -> None:
        l = self.l
        with self.lock:
            if not self.ei:
                return
            l.ei_dispatch(self.ei)
            while e := l.ei_get_event(self.ei):
                kind = l.ei_event_get_type(e)
                if kind == 2:                                   # disconnect
                    self.gone = True
                elif kind == 3:                                 # a seat
                    # Variadic, and it ends with a null pointer.
                    l.ei_seat_bind_capabilities(C.c_void_p(l.ei_event_get_seat(e)), *[C.c_int(c) for c in CAPS.values()], C.c_void_p(None))
                elif kind in (5, 6, 7, 8):                      # a device came, went, stopped, goes on
                    dev = l.ei_event_get_device(e)
                    if kind == 5:
                        self.devices[dev] = dict(at=l.ei_device_ref(dev), on=False, started=False, caps={n for n, c in CAPS.items() if l.ei_device_has_capability(dev, c)}, regions=self._regions(dev), keymap=self._keymap(dev))
                    elif dev in self.devices:
                        if kind == 6:
                            l.ei_device_unref(self.devices.pop(dev)["at"])
                        else:
                            self.devices[dev].update(on=kind == 8, started=False)
                elif kind == 9:                                 # the state of the keyboard
                    self.group = l.ei_event_keyboard_get_xkb_group(e)
                l.ei_event_unref(e)

    def _regions(self, dev: int) -> list[Rect]:
        out, l = [], self.l
        while r := l.ei_device_get_region(dev, len(out)):
            out.append(Rect(l.ei_region_get_x(r), l.ei_region_get_y(r), l.ei_region_get_width(r), l.ei_region_get_height(r)))
        return out

    def _keymap(self, dev: int) -> bytes:
        k = self.l.ei_device_keyboard_get_keymap(dev) if self.l.ei_device_has_capability(dev, CAPS["keyboard"]) else None
        if not k or self.l.ei_keymap_get_type(k) != 1:
            return b""
        with mmap.mmap(self.l.ei_keymap_get_fd(k), self.l.ei_keymap_get_size(k), mmap.MAP_PRIVATE, mmap.PROT_READ) as m:
            return m[:].rstrip(b"\0")

    def device(self, cap: str, at: tuple[float, float] | None = None) -> dict | None:
        for d in self.devices.values():
            if d["on"] and cap in d["caps"] and (at is None or not d["regions"] or any(r.holds(*at) for r in d["regions"])):
                return d
        return None

    @property
    def keymap(self) -> bytes:
        return next((d["keymap"] for d in self.devices.values() if d["keymap"]), b"")

    def send(self, cap: str, what: str, *args, at: tuple[float, float] | None = None) -> None:
        with self.lock:
            self.turn()
            if not self.gone and not self.device(cap):          # it is only paused for a moment, when screens or the layout change
                end = time.monotonic() + .5
                while not self.gone and time.monotonic() < end and not self.device(cap):
                    select.select([self.l.ei_get_fd(self.ei)], [], [], .05)
                    self.turn()
            if self.gone:
                raise Gone("the desktop closed its input connection")
            d = self.device(cap, at)
            if not d:
                raise Trouble("that place is on a screen that was not shared with me" if at and self.device(cap) else "the desktop does not let me use the " + ("keyboard" if cap == "keyboard" else "mouse"))
            if not d["started"]:
                self.seq += 1
                self.l.ei_device_start_emulating(d["at"], self.seq)
                d["started"] = True
            getattr(self.l, what)(d["at"], *args)
            self.l.ei_device_frame(d["at"], self.l.ei_now(self.ei))
            self.l.ei_dispatch(self.ei)

    def close(self) -> None:
        with self.lock:
            if self.ei:
                for d in self.devices.values():
                    if d["started"] and not self.gone:
                        self.l.ei_device_stop_emulating(d["at"])
                    self.l.ei_device_unref(d["at"])
                self.devices.clear()
                self.l.ei_unref(self.ei)
                self.ei, self.gone = None, True


class Gone(Trouble):
    """The session ended. Another try opens a new one."""


# ---- hands ----

KEYBOARD, POINTER = 1, 2


class PortalHands(KeyHands):
    name = "portal"
    IDLE = 600                              # the desktop shows a sign as long as a session is open. After ten quiet minutes it is closed, and comes back without a question

    def __init__(self, ei: bool = True):
        super().__init__()
        self.with_ei = ei
        self.bus: Bus | None = None
        self.session = ""
        self.devices = 0
        self.streams: list[tuple[int, Rect | None]] = []
        self.ei: Ei | None = None
        self._ends: list[Callable[[], None]] = []
        self._no = 0.0                      # when the user said no
        self._used = 0.0
        self._timer: threading.Timer | None = None

    @staticmethod
    def here() -> bool:
        """Is there such a portal? Opens no question."""
        try:
            return bool(Bus.get().get_property(P + "RemoteDesktop", "AvailableDeviceTypes") & KEYBOARD)
        except (Trouble, TypeError):
            return False

    # ---- the session ----
    @staticmethod
    def _file() -> Path:
        return core.folder("data") / "portal.json"

    def _token(self) -> str:
        try:
            return str(json.loads(self._file().read_text("utf-8")).get("token") or "")
        except (OSError, ValueError, AttributeError):
            return ""

    def _keep(self, token: str) -> None:
        """It works once, and each start gives the next one."""
        f = self._file()
        new = f.with_suffix(".new")
        try:
            with os.fdopen(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as o:
                json.dump({"token": token}, o)
            os.replace(new, f)
        except OSError:
            pass

    @classmethod
    def forget(cls) -> None:
        """The next time the user is asked again."""
        cls._file().unlink(missing_ok=True)

    def ask(self) -> None:
        """Opens the session now. The user sees a question unless they have said yes before."""
        with self._lock:
            self._no = 0.0
            self._open()

    def _open(self) -> None:
        self._used = time.monotonic()
        if self.session and not (self.ei and self.ei.gone):
            if self.ei:                     # the layout may have been switched
                self.ei.turn()
                if self._map and self.ei.group is not None and self.ei.group != self._map.group:
                    self._map.use(self.ei.group)
            return
        self._shut()
        if self._no and time.monotonic() - self._no < 60:
            raise Refused("you said no when the desktop asked whether I may use the mouse and the keyboard")
        self.bus = bus = Bus.get()
        try:
            self._start(bus)
        except Refused:
            self._no = time.monotonic()
            self._shut()
            raise Refused("you said no when the desktop asked whether I may use the mouse and the keyboard") from None
        except BaseException:
            self._shut()
            raise
        self._watch()

    def _start(self, bus: Bus) -> None:
        V, face = bus.GLib.Variant, P + "RemoteDesktop"
        version = has("RemoteDesktop")
        if not version:
            raise Trouble("this desktop has no portal for the mouse and the keyboard")
        self.session = s = bus.session(face, self.check)
        self._ends.append(bus.signal(P + "Session", "Closed", s, lambda v: self._closed(s)))
        want = (bus.get_property(face, "AvailableDeviceTypes") or 3) & (KEYBOARD | POINTER)
        options = {"types": V("u", want)}
        if version >= 2:
            options["persist_mode"] = V("u", 2)
            if token := self._token():
                options["restore_token"] = V("s", token)
        bus.request(face, "SelectDevices", "(oa{sv})", (s,), options, check=self.check)
        if has("ScreenCast"):               # only a shared screen makes exact places possible
            bus.request(P + "ScreenCast", "SelectSources", "(oa{sv})", (s,), {"types": V("u", 1), "multiple": V("b", True)}, check=self.check)
        got = bus.request(face, "Start", "(osa{sv})", (s, ""), wait=WAIT, check=self.check)
        self.devices = got.get("devices", 0)
        if (token := got.get("restore_token")) and self.devices & KEYBOARD:
            self._keep(token)
        self.streams = self._places(got.get("streams", []))
        if not self.devices & KEYBOARD:     # GNOME has a switch for it in its question, and it is off at first
            raise Trouble("the desktop shares the screen with me, but not the mouse and the keyboard. Switch on Allow Remote Interaction when it asks")
        self._map = None
        if self.with_ei and version >= 2 and _ei():
            fd = None
            try:
                fd = bus.call(face, "ConnectToEIS", "(oa{sv})", (s, {}), fds=True)
            except Trouble:
                pass                        # it has the older way still
            if fd is not None:              # from here on the older way is closed
                self.ei = Ei(fd, ("keyboard",) + (("absolute",) if self.streams and self.devices & POINTER else ()))
                if text := self.ei.keymap:
                    try:
                        self._map = Keymap(text, group=self.ei.group or 0)
                        if self.ei.group is None:           # GNOME does not
                            self._map.watch()
                    except Trouble:
                        pass
        if not self.ei:                     # the first key of a new keyboard only makes programs notice it: that should not be the user's
            for down in (1, 0):
                self._notify("KeyboardKeycode", "iu", combo.keycode("shift"), down)
            self._rest(.08)

    @staticmethod
    def _places(streams: list[tuple[int, dict]]) -> list[tuple[int, Rect | None]]:
        """Which part of the desktop each stream shows."""
        out, free = [], None
        for node, more in streams:
            size, at = more.get("size"), more.get("position")
            if size and at is None and len(streams) > 1:    # Plasma 5 leaves the place out: it is the next screen of that size
                free = [r for r, _ in ask_wayland()[1]] if free is None else free
                if hit := next((r for r in free if (r.w, r.h) == tuple(size)), None):
                    free.remove(hit)
                    at = hit.x, hit.y
            out.append((node, Rect(*(at or (0, 0)), *size) if size else None))
        return out

    def _closed(self, session: str) -> None:
        if session == self.session:
            self.session = ""

    def _watch(self) -> None:
        def look():
            with self._lock:
                quiet = time.monotonic() - self._used
                if self.session and quiet >= self.IDLE:
                    self._shut()
                elif self.session:
                    self._timer = t = threading.Timer(self.IDLE - quiet + 1, look)
                    t.daemon = True
                    t.start()
        if self._timer:
            self._timer.cancel()
        self._timer = threading.Timer(self.IDLE + 1, look)
        self._timer.daemon = True
        self._timer.start()

    def _shut(self) -> None:
        for end in self._ends:
            end()
        self._ends.clear()
        if self.ei:
            self.ei.close()
        if self.session and self.bus:
            try:
                self.bus.call(P + "Session", "Close", "()", (), timeout=1, path=self.session)
            except Trouble:
                pass
        self.session, self.ei, self.streams, self.devices = "", None, [], 0

    def close(self) -> None:
        if self._timer:
            self._timer.cancel()
        super().close()
        with self._lock:
            self._shut()

    # ---- one event ----
    def _notify(self, what: str, kinds: str, *args) -> None:
        if not self.session:
            raise Gone("the desktop ended the session for the mouse and the keyboard")
        self.bus.call(P + "RemoteDesktop", "Notify" + what, f"(oa{{sv}}{kinds})", (self.session, {}, *args), timeout=2)

    def _code(self, code: int, down: bool) -> None:
        if self.ei:
            self.ei.send("keyboard", "ei_device_keyboard_key", code, down)
        else:
            self._notify("KeyboardKeycode", "iu", code, int(down))

    def _press(self, code: int, sym: int, down: bool) -> None:
        """By what it stands for where that is possible: then the desktop finds the key, whatever layout is on."""
        if self.ei or not sym or sym in (0xffe1, 0xffe3, 0xffe9, 0xffeb, 0xfe03) or self._map and not self._map.find(sym):
            self._code(code, down)
        else:
            self._notify("KeyboardKeysym", "iu", sym, int(down))

    def _char(self, way, c: str) -> None:
        if self.ei or len(way) != 1:
            return super()._char(way, c)
        self._tap(way[0][0], (), combo.keysym_of_char(c))       # the desktop adds shift by itself

    def _button(self, code: int, down: bool) -> None:
        if self.ei:
            self.ei.send("button", "ei_device_button_button", code, down)
        else:
            self._notify("PointerButton", "iu", code, int(down))

    def _wheel(self, dx: int, dy: int) -> None:
        if self.ei:
            self.ei.send("scroll", "ei_device_scroll_discrete", dx * 120, dy * 120)
        elif dy:
            self._notify("PointerAxisDiscrete", "ui", 0, dy)
        else:
            self._notify("PointerAxisDiscrete", "ui", 1, dx)

    def _move(self, x: float, y: float) -> None:
        if not self.devices & POINTER:
            raise Trouble("the desktop lets me use the keyboard, but not the mouse")
        if self.ei:
            if any("absolute" in d["caps"] for d in self.ei.devices.values()):
                return self.ei.send("absolute", "ei_device_pointer_motion_absolute", x, y, at=(x, y))
            raise Trouble("no screen was shared with me, so I can't point at places. Share the whole screen when the desktop asks")
        if not self.streams:
            raise Trouble("no screen was shared with me, so I can't point at places. Share the whole screen when the desktop asks")
        for node, at in self.streams:
            if at is None or at.holds(x, y):
                return self._notify("PointerMotionAbsolute", "udd", node, float(x - at.x if at else x), float(y - at.y if at else y))
        raise Trouble("that place is on a screen that was not shared with me")


# ---- keys that work everywhere ----

def trigger(text: str) -> str:
    """ "ctrl+alt+l" as portals write it: "CTRL+ALT+l"."""
    mods, key = combo.parse(text)
    l = combo._xkb()
    name = C.create_string_buffer(64)
    if l:
        l.xkb_keysym_get_name.argtypes = [C.c_uint32, C.c_char_p, C.c_size_t]
        l.xkb_keysym_get_name(combo.keysym(key), name, 64)
    look = dict(ctrl="CTRL", alt="ALT", shift="SHIFT", super="LOGO", altgr="MOD5")
    return "+".join([look[m] for m in mods] + [name.value.decode() or key])


class PortalShortcuts:
    """`shortcuts`: {id: (what it does, the keys wished for, called(pressed))}. The user decides about the keys in the end, so show what `start` gives back.
    `called` runs on another thread, with True when the keys go down and False when they come up again."""

    def __init__(self, shortcuts: dict[str, tuple[str, str, Callable[[bool], None]]]):
        self.shortcuts = shortcuts
        self.keys: dict[str, str] = {}      # id: the keys in words, as the desktop says them. "" when it says nothing
        self.on_change: Callable[[dict[str, str]], None] = lambda keys: None
        self.on_end: Callable[[], None] = lambda: None          # the desktop ended it, for example because it was restarted: start again
        self.bus: Bus | None = None
        self.session = ""
        self._ends: list[Callable[[], None]] = []

    @staticmethod
    def here() -> bool:
        return has("GlobalShortcuts") > 0

    def start(self, wait: float = WAIT, check: Callable[[], None] = lambda: None) -> dict[str, str]:
        """May open a question of the desktop, the first time. It waits for the answer, so this belongs on a thread of its own. Gives id: keys in words, for those that were allowed."""
        self.close()
        if not self.here():
            raise Trouble("this desktop has no portal for keys that work everywhere")
        self.bus = bus = Bus.get()
        V, face = bus.GLib.Variant, P + "GlobalShortcuts"
        wish = [(i, {"description": V("s", words), **({"preferred_trigger": V("s", trigger(keys))} if keys else {})}) for i, (words, keys, _) in self.shortcuts.items()]
        self.session = s = bus.session(face, check)
        try:
            for member, down in (("Activated", True), ("Deactivated", False)):
                self._ends.append(bus.signal(face, member, PATH, lambda v, down=down: self._call(v, down)))
            self._ends.append(bus.signal(face, "ShortcutsChanged", PATH, lambda v: v[0] == self.session and self._changed(v[1])))
            self._ends.append(bus.signal(P + "Session", "Closed", s, lambda v: self._ended(s)))
            got = bus.request(face, "BindShortcuts", "(oa(sa{sv})sa{sv})", (s, wish, ""), wait=wait, check=check)
        except BaseException:
            self.close()
            raise
        self._changed(got.get("shortcuts", []), tell=False)
        if not self.keys:
            self.close()
            raise Refused("the desktop did not give me the keys")      # so does Plasma 5 always: its portal wants them in a way that the common part no longer passes on
        return dict(self.keys)

    def _changed(self, all_: list, tell: bool = True) -> None:
        self.keys = {i: str(more.get("trigger_description", "")) for i, more in all_ if i in self.shortcuts}
        if tell:
            self.on_change(dict(self.keys))

    def _call(self, v: tuple, down: bool) -> None:
        if v[0] == self.session and v[1] in self.shortcuts:
            threading.Thread(target=self.shortcuts[v[1]][2], args=(down,), daemon=True, name="shortcut").start()

    def _ended(self, session: str) -> None:
        if session == self.session:
            self.session = ""
            self.on_end()

    def close(self) -> None:
        for end in self._ends:
            end()
        self._ends.clear()
        if self.session and self.bus:
            s, self.session = self.session, ""
            try:
                self.bus.call(P + "Session", "Close", "()", (), timeout=1, path=s)
            except Trouble:
                pass


# ---- a picture ----

def portal_picture(check: Callable[[], None] = lambda: None) -> bytes:
    """A PNG of the whole desktop. The desktop may ask the user the first time."""
    bus = Bus.get()
    V = bus.GLib.Variant
    try:
        got = bus.request(P + "Screenshot", "Screenshot", "(sa{sv})", ("",), {"interactive": V("b", False), "modal": V("b", False)}, wait=60, check=check)
    except Refused:
        raise Refused("you said no when the desktop asked whether I may take a picture of the screen") from None
    at = urlparse(str(got.get("uri", "")))
    if at.scheme != "file":
        raise Trouble("the desktop gave no picture")
    file = Path(unquote(at.path))
    try:
        data = file.read_bytes()
    except OSError:
        raise Trouble("the picture of the screen could not be read") from None
    try:
        file.unlink()                       # it was made for this one look, and would pile up among the user's pictures
    except OSError:
        pass
    if not data.startswith(b"\x89PNG"):
        raise Trouble("the picture of the screen is of a kind I can't read")
    return data
