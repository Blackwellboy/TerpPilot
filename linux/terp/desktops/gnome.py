"""GNOME on Wayland. Only the shell itself can list, raise and move windows there, press keys and hear a global shortcut, so a small extension does it
(gnome-extension/). This is the other end of it.

    Gnome()                 core.Compositor. A handle is the shell's number of a window
    GnomeHands()            core.Hands, without any question from the desktop
    GnomeHotkeys(on)        bind("talk", "ctrl+alt+l"); on("talk", True) when it goes down, on("talk", False) when it is let go
    state()                 "on", "off", "missing", "new" (there, but GNOME reads it only at the next sign-in), "broken", "locked", "all off" or "no gnome"
    installed(), enabled(), install(), enable()

Without the extension Gnome() does what is left: AT-SPI lists the windows, an app that is started again usually comes up, and the rest raises Trouble with what to do about it.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
from pathlib import Path
from typing import Any, Callable

from ..core import Rect, Trouble, Unsure, WindowInfo, flat
from ..hands import combo
from ..hands.base import KeyHands
from ..hands.keymap import Keymap

UUID = "terppilot@onlyterp.github.io"
SHELL, PATH, NAME = "org.gnome.Shell", "/org/onlyterp/TerpPilot/Shell", "org.onlyterp.TerpPilot.Shell"
SOURCE = Path(__file__).resolve().parents[2] / "gnome-extension"
GONE = "that window is gone"
_OWN = re.compile(r"(?i)(?:^|[./_-])terp-?pilot(?:$|[-_.])")
_NOBODY = re.compile(r"UnknownMethod|UnknownObject|UnknownInterface|ServiceUnknown|NameHasNoOwner")


# ---- the bus ----

def _gio():
    from gi.repository import Gio, GLib
    return Gio, GLib


_bus: dict[str, Any] = {}
_lock = threading.RLock()


def bus() -> Any:
    """A connection of our own: when the shared one ends, Gio ends the whole program with it."""
    Gio, GLib = _gio()
    try:
        at = os.environ.get("DBUS_SESSION_BUS_ADDRESS") or Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION, None)
        with _lock:
            c = _bus.get(at)
            if c is None or c.is_closed():
                kind = Gio.DBusConnectionFlags
                c = _bus[at] = Gio.DBusConnection.new_for_address_sync(at, kind.AUTHENTICATION_CLIENT | kind.MESSAGE_BUS_CONNECTION, None, None)
            return c
    except GLib.Error:
        raise Trouble("the desktop's message bus cannot be reached") from None


class Refused(Exception):
    """What came back instead of an answer: the name of the error and its words."""
    def __init__(self, name: str, words: str):
        super().__init__(words)
        self.name, self.words = name, words


def _ask(path: str, face: str, method: str, sig: str = "()", args: tuple = (), dest: str = SHELL, wait: float = 2.0) -> Any:
    Gio, GLib = _gio()
    try:
        return bus().call_sync(dest, path, face, method, GLib.Variant(sig, args), None, Gio.DBusCallFlags.NO_AUTO_START, int(wait * 1000), None)
    except GLib.Error as e:
        name = Gio.DBusError.get_remote_error(e) or ("Timeout" if e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.TIMED_OUT) else "")
        raise Refused(name, re.sub(r"^GDBus\.Error:[\w.]+: ", "", e.message)) from None


class Door:
    """The extension. It answers those who show the token from a file that only this user can read. See the comment there."""
    def __init__(self):
        self._known: Any = None                 # the connection that has said Hello

    def _hello(self) -> None:
        at = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}") / "terppilot-shell-token"
        try:
            token = at.read_text("ascii").strip()
        except (OSError, ValueError):
            raise Refused("UnknownMethod", "no token") from None
        _ask(PATH, NAME, "Hello", "(s)", (token,))
        self._known = bus()

    def _raw(self, method: str, sig: str, args: tuple, wait: float) -> Any:
        if self._known is None or self._known.is_closed() or self._known is not bus():
            self._hello()
        try:
            return _ask(PATH, NAME, method, sig, args, wait=wait)
        except Refused as e:
            if not e.words.startswith("say Hello first"):
                raise
            self._hello()                       # it was switched off and on again, or the screen was locked. It did nothing yet
            return _ask(PATH, NAME, method, sig, args, wait=wait)

    def call(self, method: str, sig: str = "()", *args: Any, acts: bool = False, wait: float = 2.0) -> Any:
        """`acts`: it does something, so nobody knows whether it did when no answer comes."""
        try:
            return self._raw(method, sig, args, wait)
        except Refused as e:
            if e.name.startswith(NAME):
                raise Trouble(e.words) from None
            if _NOBODY.search(e.name):
                raise Trouble(advice()) from None
            if e.name == "Timeout" or e.name.endswith("NoReply"):
                raise (Unsure if acts else Trouble)("GNOME did not answer in time") from None
            raise Trouble(f"GNOME did not do that: {flat(e.words)[:200]}") from None

    def json(self, method: str, sig: str = "()", *args: Any, **more: Any) -> Any:
        text = self.call(method, sig, *args, **more).unpack()[0]
        return json.loads(text) if text else None

    def there(self) -> bool:
        try:
            self._raw("Typing", "()", (), 1.0)
            return True
        except (Refused, Trouble):
            return False


door = Door()


# ---- the extension: is it there, and is it on? ----

def on_gnome() -> bool:
    """A GNOME Shell on Wayland."""
    if not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("XDG_SESSION_TYPE") == "wayland"):
        return False
    try:
        return _ask("/org/freedesktop/DBus", "org.freedesktop.DBus", "NameHasOwner", "(s)", (SHELL,), "org.freedesktop.DBus", 1.0).unpack()[0]
    except (Refused, Trouble):
        return False


def locked() -> bool:
    try:
        return _ask("/org/gnome/ScreenSaver", "org.gnome.ScreenSaver", "GetActive", dest="org.gnome.ScreenSaver", wait=1.0).unpack()[0]
    except (Refused, Trouble):
        return False


def _version() -> int:
    """45 for GNOME 45.3, or 0."""
    try:
        v = _ask("/org/gnome/Shell", "org.freedesktop.DBus.Properties", "Get", "(ss)", (SHELL, "ShellVersion"), wait=1.0).unpack()[0]
    except (Refused, Trouble):
        from subprocess import SubprocessError, run
        try:
            v = run(["gnome-shell", "--version"], capture_output=True, text=True, timeout=5).stdout
        except (OSError, SubprocessError):
            return 0
    m = re.search(r"\d+", str(v))
    return int(m[0]) if m else 0


def _folders() -> list[Path]:
    home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    return [home / "gnome-shell/extensions" / UUID] + [Path(d) / "gnome-shell/extensions" / UUID for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") if d]


def installed() -> bool:
    return any((f / "metadata.json").is_file() for f in _folders())


def _settings() -> Any:
    """GNOME Shell's own settings, or None where they are not installed: asking for them would end the program."""
    Gio, _ = _gio()
    source = Gio.SettingsSchemaSource.get_default()
    return Gio.Settings.new("org.gnome.shell") if source and source.lookup("org.gnome.shell", True) else None


def state() -> str:
    if not on_gnome():
        return "no gnome"
    if door.there():
        return "on"
    if locked():
        return "locked"
    if not installed():
        return "missing"
    s = _settings()
    if s and s.get_boolean("disable-user-extensions"):
        return "all off"
    try:
        about = _ask("/org/gnome/Shell", "org.gnome.Shell.Extensions", "GetExtensionInfo", "(s)", (UUID,), wait=2.0).unpack()[0]
    except (Refused, Trouble):
        about = {}
    if not about:
        return "new"
    return "broken" if int(about.get("state", 0)) in (3, 4) else "off"


def enabled() -> bool:
    """Is it running and answering?"""
    return on_gnome() and door.there()


_ADVICE = {
    "off": "GNOME lets nobody see or move windows without TerpPilot's extension, and that is switched off. Open the app Extensions and switch on TerpPilot",
    "new": "GNOME lets nobody see or move windows without TerpPilot's extension. It is installed, and works after you sign out and in again",
    "missing": "GNOME lets nobody see or move windows without TerpPilot's extension, and that is not installed. Run install.sh again, then sign out and in",
    "all off": "extensions are switched off in GNOME. Open the app Extensions, switch them on at the top, and TerpPilot below",
    "broken": "TerpPilot's extension does not work with this version of GNOME. An update of TerpPilot may help",
    "locked": "the screen is locked",
    "no gnome": "GNOME does not answer",
}


def advice() -> str:
    """Why the extension does not answer, and what the user can do about it. A plain sentence."""
    s = state()
    return _ADVICE.get(s, "GNOME did not answer. Try it again")


def source(version: int | None = None) -> Path:
    """The folder that fits this GNOME: before 45 extensions were written in another way."""
    v = _version() if version is None else version
    return SOURCE / (f"old/{UUID}" if 0 < v < 45 else UUID)


def install() -> Path:
    """Copies it to where GNOME looks for the user's own extensions. GNOME finds a new one only at the next sign-in."""
    at, to = source(), _folders()[0]
    if not (at / "metadata.json").is_file():
        raise Trouble("the files of the extension are missing")
    to.parent.mkdir(parents=True, exist_ok=True)
    fresh = to.with_name(f".{UUID}.new")
    shutil.rmtree(fresh, ignore_errors=True)
    shutil.copytree(at, fresh)
    shutil.rmtree(to, ignore_errors=True)
    fresh.rename(to)
    return to


def enable() -> str:
    """Puts it on the list of what is on. Only for a user who said yes. Gives state(): "on", or "new" when it works after the next sign-in.
    Where the user has switched all extensions off, that stays as it is."""
    if not installed():
        raise Trouble(_ADVICE["missing"])
    s = _settings()
    if s is None:
        raise Trouble("this is not a GNOME desktop")
    Gio, _ = _gio()
    for key, want in (("disabled-extensions", False), ("enabled-extensions", True)):
        now = list(s.get_strv(key))
        if (UUID in now) != want and not s.set_strv(key, now + [UUID] if want else [u for u in now if u != UUID]):
            raise Trouble("the list of extensions cannot be changed on this PC")
    Gio.Settings.sync()
    end = time.monotonic() + 2
    while (was := state()) == "off" and time.monotonic() < end:
        time.sleep(.05)
    return was


# ---- windows ----

class Gnome:
    name = "gnome"

    @staticmethod
    def here() -> bool:
        return on_gnome()

    def list(self) -> list[dict]:
        """All windows as the extension tells them, TerpPilot's own too, front to back."""
        return door.json("List")

    def windows(self) -> list[WindowInfo]:
        """Front to back: this workspace first, then the others, then what is minimized."""
        try:
            all_ = self.list()
        except Trouble:
            if locked():
                raise Trouble("the screen is locked") from None
            return self._told()
        found, own = [], False
        for w in all_:
            names = (w["app_id"], w["gtk_id"], w["wm_class"])
            if w["pid"] == os.getpid() or any(_OWN.search(n) for n in names):
                own = own or w["focused"]
                continue
            bundle = next((n for n in names if n), "").lower()
            i = WindowInfo(0, w["app"] or w["wm_class"] or bundle or "an app", flat(w["title"]), w["focused"], bundle, w["pid"], w["id"], Rect(*w["frame"]), w["minimized"])
            i.buffer = Rect(*w["buffer"])       # an extra: with its shadow. Some toolkits count places in the window from there
            i.x11 = w["x11"]
            found.append((3 if w["minimized"] else 0 if w["focused"] else 1 if w["here"] else 2, i))
        found.sort(key=lambda f: f[0])
        out = [i for _, i in found]
        if own and found and found[0][0] == 1:
            out[0].current = True               # TerpPilot's own window has the keyboard: the one behind it is meant
            out[0].behind_terppilot = True
        for n, i in enumerate(out, 1):
            i.number = n
        return out

    def _told(self) -> list[WindowInfo]:
        """Without the extension: what the apps say about themselves."""
        try:
            from .. import atspi
            found = atspi.windows()
        except Exception:
            raise Trouble(advice()) from None
        out = []
        for w in found:                         # (accessible, pid, app, title, active)
            i = w if isinstance(w, WindowInfo) else WindowInfo(0, w[2], w[3], w[4], w[2].lower(), w[1], w[0])
            if i.pid != os.getpid() and not _OWN.search(i.bundle) and i.bundle not in ("gnome-shell", "org.gnome.shell"):
                out.append(i)
        out.sort(key=lambda w: not w.current)
        for n, i in enumerate(out, 1):
            i.number = n
        return out

    def _one(self, handle: Any) -> dict:
        w = next((w for w in self.list() if w["id"] == handle), None)
        if w is None:
            raise Trouble(GONE)
        return w

    def _until(self, handle: int, ok: Callable[[dict], bool], seconds: float = .8) -> dict | None:
        end = time.monotonic() + seconds
        while True:
            w = self._one(handle)
            if ok(w):
                return w
            if time.monotonic() > end:
                return None
            time.sleep(.008)

    def activate(self, handle: Any) -> None:
        if not isinstance(handle, int):
            return self._again(handle)
        door.call("Activate", "(t)", handle, acts=True)
        if not self._until(handle, lambda w: w["focused"]):
            raise Trouble("that window did not come to the front")

    def _again(self, handle: Any) -> None:
        """Without the extension: the app is started once more. Most have one instance, and that comes up. GNOME may only say "is ready"."""
        w = next((w for w in self._told() if w.handle == handle or w.handle is handle), None)
        if w is None:
            raise Trouble(GONE)
        if not reopen(w.bundle):
            raise Trouble(advice())

    def act(self, handle: Any, what: str) -> None:
        what = {"full screen": "fullscreen", "leave full screen": "leave fullscreen"}.get(what, what)
        if not isinstance(handle, int):
            raise Trouble(advice())
        place = door.json("Act", "(ts)", handle, what, acts=True)
        if place:
            return self._stands(handle, place, lambda: door.json("Act", "(ts)", handle, what, acts=True))
        if what == "close":                     # it may ask first whether to save. So nobody waits long, and it is no mistake
            try:
                self._until(handle, lambda w: False, .25)
            except Trouble as e:
                if str(e) != GONE:
                    raise
            return
        ok = {"minimize": lambda w: w["minimized"], "maximize": lambda w: w["maximized"], "fullscreen": lambda w: w["fullscreen"], "leave fullscreen": lambda w: not w["fullscreen"]}.get(what)
        if ok and not self._until(handle, ok):
            raise Trouble(f"that window did not {what}" if what != "fullscreen" else "that window did not go full screen")

    def _stands(self, handle: int, place: list[int], again: Callable[[], Any]) -> None:
        """Many windows have a smallest size, but they have to end up in that place. One that has only just opened may still put itself elsewhere, so it is told twice."""
        near = lambda w: abs(w["frame"][0] - place[0]) <= 40 and abs(w["frame"][1] - place[1]) <= 40
        if self._until(handle, lambda w: near(w) and all(abs(a - b) <= 4 for a, b in zip(w["frame"], place)), .35) or near(self._one(handle)):
            return
        again()
        if not self._until(handle, near):
            raise Trouble("that window does not let itself be moved")

    def move(self, handle: Any, to: Rect) -> None:
        if not isinstance(handle, int):
            raise Trouble(advice())
        door.call("Move", "(tiiii)", handle, *to, acts=True)
        self._stands(handle, list(to), lambda: door.call("Move", "(tiiii)", handle, *to, acts=True))

    def screens(self) -> list[tuple[str, Rect, float]]:
        """In the units in which GNOME places windows, which are larger than a pixel on a scaled screen. picture() has the real pixels of the same place."""
        try:
            serial, monitors, logical, _ = _ask("/org/gnome/Mutter/DisplayConfig", "org.gnome.Mutter.DisplayConfig", "GetCurrentState", dest="org.gnome.Mutter.DisplayConfig").unpack()
        except Refused:
            raise Trouble("GNOME does not say which screens there are") from None
        sizes = {m[0][0]: next(((k[1], k[2]) for k in m[1] if k[6].get("is-current")), None) for m in monitors}
        out = []
        for x, y, scale, turn, main, names, _ in logical:
            w, h = sizes.get(names[0][0]) or (0, 0)
            if turn % 2:
                w, h = h, w
            out.append((not main, (names[0][0], Rect(x, y, round(w / scale), round(h / scale)), float(scale))))
        return [s for _, s in sorted(out, key=lambda s: s[0])]

    def free(self) -> list[Rect]:
        """The part of each screen that is not the bar at the top or a dock, in the order of screens()."""
        return [Rect(*s["free"]) for s in door.json("Screens")]

    def picture(self, area: Rect | None = None) -> bytes:
        return bytes(door.call("Picture", "(iiii)", *(area or (0, 0, 0, 0)), wait=5.0).get_child_value(0).get_data_as_bytes().get_data())

    def picture_of(self, handle: int) -> bytes:
        """An extra: one window with its shadow, also when others lie over it."""
        return bytes(door.call("PictureOf", "(t)", handle, wait=5.0).get_child_value(0).get_data_as_bytes().get_data())

    def bar(self, id: str = "", title: str = "", at: str = "bottom", margin: int = 24, focus: bool = True, **place: int) -> None:
        """An extra, for a bar that is a normal Wayland window: it stays above the others, in its place, on every workspace and out of alt-tab.
        `id`: its app id. "" ends it. `place`: x and y, with at="". focus=False gives the keyboard back when it appears."""
        door.call("Bar", "(s)", json.dumps(dict(id=id, title=title, at=at, margin=margin, focus=focus, **place)), acts=True)


def reopen(bundle: str) -> bool:
    """Starts an app once more, which brings up the one that runs. `bundle`: its desktop file or its program. False: there is no such app."""
    Gio, GLib = _gio()
    want = bundle.lower().removesuffix(".desktop")
    all_ = [i for i in Gio.AppInfo.get_all() if i.get_id()] if want else []
    info = next((i for i in all_ if i.get_id().lower().removesuffix(".desktop") == want), None) or next((i for i in all_ if i.should_show() and os.path.basename(i.get_executable() or "").lower() == want), None)
    if info is None:
        return False
    try:
        return bool(info.launch([], None))
    except GLib.Error:
        return False


# ---- keys and the mouse ----

class GnomeHands(KeyHands):
    """A second keyboard and a second mouse inside the shell. Text goes over whole where the app takes it like that, as from an input method."""
    name = "gnome"
    _CLUTTER = {0x110: 1, 0x112: 2, 0x111: 3}

    def __init__(self):
        super().__init__()
        self._layout: tuple | None = None
        self._now: dict = {}

    @staticmethod
    def here() -> bool:
        return enabled()

    def _open(self) -> None:
        """Before each of them. Keys mix with what the user holds down, so that comes up first: it may be the shortcut that started this.
        And a window that has just come up may still move its cursor about."""
        end = time.monotonic() + 2
        while True:
            self._now = door.json("Typing")
            if self._down or not self._now["held"]:
                if not self._down:
                    self._rest(.15 if self._now["fresh"] else max(0, .08 - self._now["focused"] / 1000))
                return
            if time.monotonic() > end:
                raise Trouble("somebody holds a key down, so I don't type")
            self._rest(.02)

    def _keys(self) -> Keymap | None:
        layout, _, variant = self._now.get("layout", "us").partition("+")
        s = self._options()
        if self._layout != (layout, variant, s):
            try:
                self._map, self._layout = Keymap.named(layout, variant, options=s), (layout, variant, s)
            except Trouble:
                self._map, self._layout = None, None
        return self._map

    @staticmethod
    def _options() -> str:
        Gio, _ = _gio()
        source = Gio.SettingsSchemaSource.get_default()
        if not (source and source.lookup("org.gnome.desktop.input-sources", True)):
            return ""
        return ",".join(Gio.Settings.new("org.gnome.desktop.input-sources").get_strv("xkb-options"))

    def _code(self, code: int, down: bool) -> None:
        door.call("Keys", "(a(ub))", [(code, down)], acts=True)

    def _tap(self, code: int, mods: tuple[int, ...] = (), sym: int = 0) -> None:
        """All of it in one message."""
        keys = [*mods, code]
        door.call("Keys", "(a(ub))", [(k, True) for k in keys] + [(k, False) for k in reversed(keys)], acts=True)

    def _move(self, x: float, y: float) -> None:
        door.call("Point", "(dd)", float(x), float(y), acts=True)

    def _button(self, code: int, down: bool) -> None:
        door.call("Button", "(ub)", self._CLUTTER[code], down, acts=True)

    def _wheel(self, dx: int, dy: int) -> None:
        door.call("Wheel", "(su)", "down" if dy > 0 else "up" if dy < 0 else "right" if dx > 0 else "left", 1, acts=True)

    def type(self, text: str) -> None:
        """Short text as keys, because some apps listen to those. Long text, letters that this keyboard has not, and any text while an input method is on go over whole."""
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        with self._lock:
            self._open()
            if self._now["whole"] and (len(text) > 40 or self._now["kind"] != "xkb" or not all(c in "\n\t" or self._way(self._keys(), c) for c in text)):
                return self._whole(text)
            caps = self._now["caps"]
            if caps:
                self._tap(58)                   # Caps Lock would turn it around
            try:
                super().type(text)
            finally:
                if caps:
                    self._tap(58)

    def _whole(self, text: str) -> None:
        for part in re.findall(r"[\n\t]|[^\n\t]+", text):
            self.check()
            if part in "\n\t":
                self.key("enter" if part == "\n" else "tab")
            elif part := "".join(c for c in part if c >= " " and c != "\x7f"):
                if not door.call("Commit", "(s)", part, acts=True).unpack()[0]:
                    super().type(part)          # the last Tab went to something that takes only keys


# ---- shortcuts ----

def accelerator(text: str) -> str:
    """"ctrl+alt+l" -> "<Control><Alt>l"."""
    c = combo.parse(text)
    names = {"ctrl": "<Control>", "alt": "<Alt>", "shift": "<Shift>", "super": "<Super>"}
    if "altgr" in c.mods or c.key in combo.MODS:
        raise Trouble("GNOME takes no such shortcut")
    return "".join(names[m] for m in c.mods) + _keysym_name(c.key)


def _keysym_name(key: str) -> str:
    import ctypes
    if re.fullmatch(r"[a-z0-9]|f\d+", key):
        return key.upper() if key[0] == "f" and len(key) > 1 else key
    try:
        lib, out = ctypes.CDLL("libxkbcommon.so.0"), ctypes.create_string_buffer(64)
        lib.xkb_keysym_get_name.argtypes = [ctypes.c_uint32, ctypes.c_char_p, ctypes.c_size_t]
        lib.xkb_keysym_get_name(combo.keysym(key), out, 64)
        return out.value.decode()
    except OSError:
        return key


class GnomeHotkeys:
    """`on(name, down)` comes from a thread of its own. The shortcuts stay with this object also after the screen was locked."""
    releases = True

    def __init__(self, on: Callable[[str, bool], None]):
        Gio, GLib = _gio()
        self._on = on
        self._keys: dict[str, tuple[str, int]] = {}         # name: how it is written, the shell's number for it
        self._mutex = threading.RLock()
        self._cx = GLib.MainContext()
        self._loop = GLib.MainLoop.new(self._cx, False)
        ready = threading.Event()

        def run():
            self._cx.push_thread_default()
            c = bus()
            subs = [c.signal_subscribe(SHELL, NAME, s, PATH, None, Gio.DBusSignalFlags.NONE, f) for s, f in (("Key", self._heard), ("Ready", self._ready))]
            ready.set()
            self._loop.run()
            for s in subs:
                c.signal_unsubscribe(s)
            self._cx.pop_thread_default()
        self._thread = threading.Thread(target=run, name="gnome hotkeys", daemon=True)
        self._thread.start()
        ready.wait(3)

    @staticmethod
    def here() -> bool:
        return enabled()

    def _heard(self, _c, _who, _path, _face, _signal, args) -> None:
        number, down = args.unpack()
        with self._mutex:
            name = next((n for n, (_, k) in self._keys.items() if k == number), None)
        if name:
            self._on(name, down)

    def _ready(self, *_) -> None:
        with self._mutex:
            for name, (text, _) in list(self._keys.items()):
                try:
                    self._keys[name] = (text, door.call("AddKey", "(s)", accelerator(text)).unpack()[0])
                except (Trouble, Unsure):
                    self._keys[name] = (text, 0)            # something else has it now

    def bind(self, name: str, text: str) -> str:
        """Raises Trouble when it is taken. The one that `name` had before is then still there."""
        with self._mutex:
            old = self._keys.get(name)
            if old and old[1] and old[0] == text:
                return text
            number = door.call("AddKey", "(s)", accelerator(text)).unpack()[0]
            self._keys[name] = (text, number)
            if old and old[1]:
                door.call("RemoveKey", "(u)", old[1])
        return text

    def unbind(self, name: str) -> None:
        with self._mutex:
            old = self._keys.pop(name, None)
        if old and old[1]:
            door.call("RemoveKey", "(u)", old[1])

    def close(self) -> None:
        for name in list(self._keys):
            try:
                self.unbind(name)
            except (Trouble, Unsure):
                pass
        self._loop.quit()
        if threading.current_thread() is not self._thread:
            self._thread.join(2)
