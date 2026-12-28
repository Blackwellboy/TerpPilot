"""KDE Plasma 5.27 and 6, on Wayland and on X11.

    KWin          core.Compositor for KWin
    KdeHotkeys    keys that work in every app, with press and release, through KGlobalAccel
    desktop_entry(python, module)   the desktop file KWin asks for before it gives out pictures and takes real keys

KWin does what it is asked in a small script that runs inside it. The script is loaded once and kept: it calls us over D-Bus and gets its next
task as the answer, so a list of the windows takes a millisecond or two, and an idle script costs nothing. It is taken out again by close().
What travels is JSON, and only KWin itself may call.

KWin counts in logical pixels on Wayland, everybody else here in real ones: `Layout` in wayland.py turns one into the other.
A window's `frame` has the title bar KWin puts on top in it. The program knows nothing of that bar: places that count from the program's own corner
(AT-SPI on Wayland) begin at `surface` and grow by `scale`: real = surface.x + x * scale. Both stand on every WindowInfo from here.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable

from ..core import Rect, Trouble, Unsure, WindowInfo, flat, runtime

SCRIPT = r"""
(function () {
    var six = typeof workspace.windowList === "function", was = {}, area = KWin.MaximizeArea;
    function all() {
        var l = [], from = six ? workspace.stackingOrder : workspace.clientList();
        for (var i = 0; i < from.length; i++) if (from[i]) l.push(from[i]);
        if (!six) l.sort(function (a, b) { return a.stackingOrder - b.stackingOrder; });
        return l.reverse();
    }
    function id(w) { return String(w.internalId); }
    function find(h) {
        var l = all();
        for (var i = 0; i < l.length; i++) if (id(l[i]) === h) return l[i];
        throw "gone";
    }
    function front() { return six ? workspace.activeWindow : workspace.activeClient; }
    function rect(r) { return [r.x, r.y, r.width, r.height]; }
    function put(w, r) { w.frameGeometry = {x: r[0], y: r[1], width: r[2], height: r[3]}; }
    function here(w) {
        if (w.onAllDesktops) return true;
        if (!six) return w.desktop === workspace.currentDesktop;
        for (var i = 0; i < w.desktops.length; i++) if (w.desktops[i] === workspace.currentDesktop) return true;
        return false;
    }
    function ours(w) {
        if (w.deleted || w.specialWindow || w.popupWindow || w.outline || w.inputMethod || !w.managed) return false;
        var on = w.activities || [];
        return !on.length || on.indexOf(workspace.currentActivity) >= 0;
    }
    function full(w) {
        if (w.maximizeMode !== undefined) return w.maximizeMode === 3;
        var a = workspace.clientArea(area, w), g = w.frameGeometry;
        return Math.abs(a.x - g.x) < 2 && Math.abs(a.y - g.y) < 2 && Math.abs(a.width - g.width) < 2 && Math.abs(a.height - g.height) < 2;
    }
    function tell(w) {
        return {id: id(w), title: String(w.caption), klass: String(w.resourceClass), name: String(w.resourceName), file: String(w.desktopFileName || ""), pid: w.pid,
            frame: rect(w.frameGeometry), inner: rect(/X11|Xwayland/.test(String(w)) && w.clientGeometry ? w.clientGeometry : w.bufferGeometry), x: /X11|Xwayland/.test(String(w)), min: w.minimized, active: w === front(),
            fullscreen: w.fullScreen, max: full(w), here: here(w), skip: w.skipTaskbar, over: w.transientFor ? id(w.transientFor) : "", modal: w.modal};
    }
    function up(w) {
        if (w.minimized) w.minimized = false;
        if (!here(w)) {
            if (six) { if (w.desktops.length) workspace.currentDesktop = w.desktops[0]; }
            else workspace.currentDesktop = w.desktop;
        }
        if (six) { workspace.raiseWindow && workspace.raiseWindow(w); workspace.activeWindow = w; }
        else workspace.activeClient = w;
    }
    function keep(w) { if (!was[id(w)] && !w.fullScreen && !full(w)) was[id(w)] = rect(w.frameGeometry); }
    function loose(w) {
        if (w.minimized) w.minimized = false;
        if (w.fullScreen) w.fullScreen = false;
        if (w.tile) w.tile = null;
        w.setMaximize(false, false);
    }
    function can(ok, why) { if (!ok) throw why; }
    var act = {
        "list": function () { return all().filter(ours).map(tell); },
        "one": function (a) { return tell(find(a.id)); },
        "activate": function (a) { up(find(a.id)); },
        "minimize": function (a) { var w = find(a.id); can(w.minimizable || w.minimized, "minimize"); w.minimized = true; },
        "maximize": function (a) { var w = find(a.id); can(w.maximizable, "maximize"); keep(w); loose(w); w.setMaximize(true, true); },
        "restore": function (a) {
            var w = find(a.id), old = was[id(w)];
            if (w.minimized) { w.minimized = false; return; }
            if (w.fullScreen) { w.fullScreen = false; return; }
            loose(w);
            if (old) { put(w, old); delete was[id(w)]; }
        },
        "fullscreen": function (a) { var w = find(a.id); can(w.fullScreenable || w.fullScreen, "fullscreen"); if (w.minimized) w.minimized = false; w.fullScreen = true; },
        "leave fullscreen": function (a) { find(a.id).fullScreen = false; },
        "close": function (a) { var w = find(a.id); can(w.closeable, "close"); w.closeWindow(); },
        "half": function (a) {
            var w = find(a.id), r = workspace.clientArea(area, w), h = Math.floor(r.width / 2);
            can(w.resizeable && w.moveable, "half");
            keep(w); loose(w);
            var to = a.left ? [r.x, r.y, h, r.height] : [r.x + h, r.y, r.width - h, r.height];
            put(w, to);
            return to;
        },
        "move": function (a) { var w = find(a.id); can(w.moveable, "move"); loose(w); delete was[id(w)]; put(w, w.resizeable ? a.to : [a.to[0], a.to[1], w.frameGeometry.width, w.frameGeometry.height]); },
        "other screen": function (a) {
            var w = find(a.id), n, i, s = workspace.screens;
            if (w.minimized) w.minimized = false;
            if (six) {
                can(s.length > 1, "screens");
                for (n = 0, i = 0; i < s.length; i++) if (s[i] === w.output) n = i;
                workspace.sendClientToScreen(w, s[(n + 1) % s.length]);
            } else {
                can(workspace.numScreens > 1, "screens");
                workspace.sendClientToScreen(w, (w.screen + 1) % workspace.numScreens);
            }
            delete was[id(w)];
        },
        "screens": function () {
            var l = [], i, s, o;
            if (six) {
                o = workspace.screenOrder; s = o && o.length ? o : workspace.screens;
                for (i = 0; i < s.length; i++) l.push([s[i].name, rect(s[i].geometry), s[i].devicePixelRatio || 1]);
            } else for (i = 0; i < workspace.numScreens; i++) l.push(["", rect(workspace.clientArea(KWin.ScreenArea, i, workspace.currentDesktop)), 0]);
            return l;
        }
    };
    function next(said) {
        callDBus("@BUS@", "/org/terppilot/KWin", "org.terppilot.KWin", "Next", said, function (task) {
            var back = "";
            if (task) {
                var t = {};
                try { t = JSON.parse(task); back = {n: t.n, ok: act[t["do"]](t)}; }
                catch (e) { back = {n: t.n, no: String(e)}; }
                back = JSON.stringify(back);
            }
            next(back);
        });
    }
    next(JSON.stringify({hello: six ? 6 : 5}));
})();
"""

NODE = """<node><interface name="org.terppilot.KWin"><method name="Next"><arg name="said" type="s" direction="in"/><arg name="task" type="s" direction="out"/></method></interface></node>"""
KWIN, SHOT = "org.kde.KWin", "org.kde.KWin.ScreenShot2"
CANNOT = {
    "gone": "that window is not there any more", "minimize": "that window cannot be minimized", "maximize": "that window cannot be made larger", "fullscreen": "that window cannot fill the screen",
    "close": "that window cannot be closed", "half": "that window has a fixed size", "move": "that window cannot be moved", "screens": "there is only one screen",
}
IDLE = 15           # seconds. KWin gives up on an answer after 25, and the script would sleep forever


def _gio():
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
        return Gio, GLib
    except (ImportError, ValueError):
        raise Trouble("Python cannot talk to the desktop here: the package python3-gi is missing")


class Bus:
    """A connection of our own to the session bus, with a thread that takes what comes in. Calls can be made from any thread."""

    def __init__(self, name: str):
        self.Gio, self.GLib = Gio, GLib = _gio()
        self.context, self.trouble, up = GLib.MainContext.new(), None, threading.Event()
        self.loop, self.con = GLib.MainLoop.new(self.context, False), None

        def run() -> None:
            self.context.push_thread_default()
            try:
                address = os.environ.get("DBUS_SESSION_BUS_ADDRESS") or Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION, None)
                self.con = Gio.DBusConnection.new_for_address_sync(address, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
                self.con.set_exit_on_close(False)
            except GLib.Error as e:
                self.trouble = e.message
            up.set()
            if self.con:
                self.loop.run()
            self.context.pop_thread_default()
        self.thread = threading.Thread(target=run, name=name, daemon=True)
        self.thread.start()
        if not up.wait(5) or not self.con:
            raise Trouble("the desktop's message bus does not answer" + (f": {self.trouble}" if self.trouble else ""))
        self.name = self.con.get_unique_name()

    def inside(self, do: Callable[[], Any], wait: float = 3) -> Any:
        """Runs it in the thread: whatever is registered there is also answered there."""
        done, back = threading.Event(), []

        def go(*_: Any) -> bool:
            try:
                back.append(do())
            finally:
                done.set()
            return False
        source = self.GLib.idle_source_new()
        source.set_callback(go)
        source.attach(self.context)
        if threading.current_thread() is not self.thread:
            done.wait(wait)
        return back[0] if back else None

    def every(self, seconds: float, do: Callable[[], Any]) -> None:
        source = self.GLib.timeout_source_new(int(seconds * 1000))
        source.set_callback(lambda *_: do() or True)
        source.attach(self.context)

    def call(self, name: str, path: str, face: str, method: str, sig: str = "", *args: Any, wait: float = 2.0, fds: list[int] | None = None) -> tuple:
        v = self.GLib.Variant(f"({sig})", args) if sig else None
        flags, ms = self.Gio.DBusCallFlags.NONE, int(wait * 1000)
        if fds is None:
            return self.con.call_sync(name, path, face, method, v, None, flags, ms, None).unpack()
        send = self.Gio.UnixFDList.new()
        for fd in fds:
            send.append(fd)
        return self.con.call_with_unix_fd_list_sync(name, path, face, method, v, None, flags, ms, send, None)[0].unpack()

    def owner(self, name: str) -> str:
        try:
            return self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "GetNameOwner", "s", name)[0]
        except self.GLib.Error:
            return ""

    def close(self) -> None:
        if self.con and not self.con.is_closed():
            try:
                self.con.close_sync(None)
            except self.GLib.Error:
                pass
        self.loop.quit()
        if threading.current_thread() is not self.thread:
            self.thread.join(1)


def _why(e: Any) -> str:
    return flat(re.sub(r"^GDBus\.Error:\S+:\s*", "", getattr(e, "message", str(e))))[:200]


def running() -> bool:
    """Is KWin there? Asked without starting anything."""
    try:
        Gio, GLib = _gio()
        con = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        return con.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "NameHasOwner", GLib.Variant("(s)", (KWIN,)), None, Gio.DBusCallFlags.NONE, 1000, None).unpack()[0]
    except Exception:
        return False


class KWin:
    name = "kwin"

    @staticmethod
    def here() -> bool:
        return bool(os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")) and running()

    def __init__(self) -> None:
        self.bus = Bus("kwin")
        self.version = 0                                    # 5 or 6, as soon as the script has said hello
        self._one, self._cond = threading.Lock(), threading.Condition()
        self._parked: Any = None                            # the script, waiting for its next task
        self._peer, self._n, self._back, self._loaded = "", 0, {}, False
        self._plugin, self._file = f"terppilot-{os.getpid()}-{id(self) & 0xffffff:x}", None
        self._names: dict[str, tuple[str, float]] = {}      # screens of Plasma 5, whose scripts are not told
        self._plan: tuple[float, Any] = (0.0, None)
        self._scaled = bool(os.environ.get("WAYLAND_DISPLAY")) and os.environ.get("XDG_SESSION_TYPE") != "x11"        # X11 knows real pixels only
        self._closed = False
        try:
            Gio = self.bus.Gio
            face = Gio.DBusNodeInfo.new_for_xml(NODE).interfaces[0]
            if not self.bus.inside(lambda: self.bus.con.register_object("/org/terppilot/KWin", face, self._called, None, None)):
                raise Trouble("KWin has no way to answer")
            self.bus.inside(lambda: self.bus.con.signal_subscribe("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged", "/org/freedesktop/DBus", KWIN, Gio.DBusSignalFlags.NONE, self._moved))
            self.bus.every(IDLE, lambda: self._hand(""))
            self._sweep()
            with self._one:
                self._load()
        except BaseException:
            self.close()
            raise

    # ---- the script ----

    def _called(self, con: Any, sender: str, path: str, face: str, method: str, args: Any, inv: Any) -> None:
        if sender != self._peer:
            inv.return_dbus_error("org.freedesktop.DBus.Error.AccessDenied", "only KWin may ask here")
            return
        try:
            said = json.loads(args.unpack()[0] or "null")
        except ValueError:
            said = None
        with self._cond:
            self._parked = inv
            if isinstance(said, dict):
                if "hello" in said:
                    self.version = said["hello"]
                elif "n" in said:
                    self._back[said["n"]] = said
            self._cond.notify_all()

    def _hand(self, task: str) -> bool:
        with self._cond:
            inv, self._parked = self._parked, None
        if inv is None:
            return False
        inv.return_value(self.bus.GLib.Variant("(s)", (task,)))
        return True

    def _moved(self, *a: Any) -> None:
        """KWin has gone, or started again: the script went with it."""
        with self._cond:
            self._loaded, self._parked, self._peer = False, None, ""
            self._cond.notify_all()

    def _script(self, method: str, sig: str, *args: Any) -> Any:
        return self.bus.call(KWIN, "/Scripting", "org.kde.kwin.Scripting", method, sig, *args)

    def _sweep(self) -> None:
        """Takes out the scripts of runs that ended without close()."""
        for f in runtime().glob("kwin-*.js"):
            m = re.fullmatch(r"kwin-(terppilot-(\d+)-\w+)\.js", f.name)
            if m and not Path("/proc", m[2]).exists():
                try:
                    self._script("unloadScript", "s", m[1])
                except self.bus.GLib.Error:
                    pass
                f.unlink(missing_ok=True)

    def _load(self) -> None:
        if self._closed:
            raise Trouble("the connection to KWin is closed")
        peer = self.bus.owner(KWIN)
        if not peer:
            raise Trouble("KWin is not running")
        with self._cond:
            self._peer, self._parked, self.version = peer, None, 0
        self._file = runtime() / f"kwin-{self._plugin}.js"
        fd = os.open(self._file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(SCRIPT.replace("@BUS@", self.bus.name))
        E = self.bus.GLib.Error
        try:
            self._script("unloadScript", "s", self._plugin)
            for _ in range(20):                             # KWin takes the old one out a moment later
                n = self._script("loadScript", "ss", str(self._file), self._plugin)[0]
                if n >= 0:
                    break
                time.sleep(.02)
            else:
                raise Trouble("KWin did not load the script of TerpPilot")
            for path in (f"/Scripting/Script{n}", f"/{n}"):             # Plasma 6, Plasma 5
                try:
                    self.bus.call(KWIN, path, "org.kde.kwin.Script", "run")
                    break
                except E:
                    pass
            if not self._ready(.7):
                self._script("start", "")                   # the number can belong to another script. This runs all that do not run yet
                if not self._ready(2):
                    raise Trouble("the script of TerpPilot does not run in KWin")
        except E as e:
            busy = e.matches(self.bus.Gio.io_error_quark(), self.bus.Gio.IOErrorEnum.TIMED_OUT) or "NoReply" in str(e)
            raise Trouble("KWin does not answer" if busy else f"KWin takes no scripts: {_why(e)}") from None
        self._loaded = True

    def _ready(self, wait: float) -> bool:
        with self._cond:
            return self._cond.wait_for(lambda: self._parked is not None and self.version, wait)

    def _ask(self, do: str, wait: float = 2.0, **more: Any) -> Any:
        with self._one:
            for again in (False, True):
                if not self._loaded or not self._ready(.5):
                    self._load()
                self._n += 1
                n = self._n
                if self._hand(json.dumps({"n": n, "do": do, **more})):
                    break
                self._loaded = False
            else:
                raise Trouble("KWin does not answer")
            with self._cond:
                self._cond.wait_for(lambda: n in self._back or not self._peer, wait)
                back = self._back.pop(n, None)
                self._back.clear()
            if back is None:
                self._loaded = False
                raise (Trouble if do in ("list", "one", "screens") else Unsure)("KWin does not answer")
        if "no" in back:
            raise Trouble(CANNOT.get(back["no"], f"KWin could not do that: {flat(str(back['no']))[:120]}"))
        return back.get("ok")

    # ---- windows ----

    def windows(self) -> list[WindowInfo]:
        got = [w for w in self._ask("list") if not self._own(w) and not (w["skip"] and not w["active"] and not w["over"])]
        # the one in use, then what can be seen from front to back, then other desktops, then what is minimized. The order within each stays
        got.sort(key=lambda w: (not w["active"], w["min"], not w["here"]))
        plan, out = self._layout(), []
        for n, w in enumerate(got, 1):
            i = WindowInfo(n, _app(w), w["title"], w["active"], _bundle(w), int(w["pid"] or 0), w["id"], plan.real(*w["frame"]), w["min"])
            i.surface = plan.real(*w["inner"]) if w["inner"][2] > 0 else i.frame
            i.scale = i.surface.w / w["inner"][2] if w["inner"][2] > 0 else 1.0       # what the program counts as one, in real pixels
            i.x11 = bool(w["x"])                            # such a program knows its place on the screen itself. Plasma 5 does not tell where it starts below the title bar
            out.append(i)
        return out

    @staticmethod
    def _own(w: dict) -> bool:
        return int(w["pid"] or 0) == os.getpid() or "terppilot" in f"{w['klass']} {w['name']} {w['file']}".lower()

    def surface(self, handle: Any) -> Rect | None:
        """Where the program's own drawing is. With a title bar from KWin it starts below it; around a window that draws its own shadow it is larger
        than the frame."""
        v = self.state(handle)["inner"]
        return self._layout().real(*v) if v[2] > 0 and v[3] > 0 else None

    def state(self, handle: Any) -> dict:
        """What KWin knows about one window: frame, min, max, fullscreen, active, here (on this virtual desktop), over (the window it belongs to), modal.
        Its places are KWin's own."""
        return self._ask("one", id=str(handle))

    def _until(self, handle: Any, true: Callable[[dict], bool], wait: float = 1.0) -> dict | None:
        """A Wayland program follows when it is ready. Gives its state, or None if it did not follow in time."""
        end, nap = time.monotonic() + wait, .004
        while True:
            w = self.state(handle)
            if true(w):
                return w
            if time.monotonic() > end:
                return None
            time.sleep(nap)
            nap = min(nap * 1.6, .05)

    def activate(self, handle: Any) -> None:
        h = str(handle)
        self._ask("activate", id=h)
        if not self._until(h, lambda w: w["active"] and not w["min"]):
            over = [w for w in self._ask("list") if w["active"] and w["over"] == h]      # its dialog has the keys instead
            if not over:
                raise Trouble("that window did not come to the front")

    def act(self, handle: Any, what: str) -> None:
        h, what = str(handle), " ".join(what.lower().split())
        if what in ("left half", "right half"):
            to = _rect(self._ask("half", id=h, left=what[0] == "l"))
            # a program may be wider than half a screen, or go by whole letters like a terminal: then the place counts
            if not self._until(h, lambda w: _close(_rect(w["frame"]), to, 40)) and not self._until(h, lambda w: abs(w["frame"][0] - to.x) < 40, .1):
                raise Trouble("that window did not take that place")
            return
        before = self.state(h)
        done: dict[str, Callable[[dict], bool]] = {
            "minimize": lambda w: w["min"], "maximize": lambda w: w["max"] and not w["min"], "fullscreen": lambda w: w["fullscreen"], "leave fullscreen": lambda w: not w["fullscreen"],
            "restore": lambda w: not w["min"] if before["min"] else not w["fullscreen"] if before["fullscreen"] else not w["max"] or not before["max"], "other screen": lambda w: w["frame"][:2] != before["frame"][:2],
        }
        if what == "close":
            self._ask("close", id=h)
            end = time.monotonic() + 1.5
            while time.monotonic() < end:
                open_ = self._ask("list")
                if not any(w["id"] == h for w in open_) or any(w["over"] == h and w["id"] not in (before["id"],) for w in open_):
                    return                                  # gone, or it asks something first: whoever looks next sees the question
                time.sleep(.03)
            raise Unsure("the window was asked to close and is still there")
        if what not in done:
            raise Trouble(f"a window cannot do “{what[:40]}”")
        self._ask(what, id=h)
        if not self._until(h, done[what]):
            raise Trouble("the window did not do that")

    def move(self, handle: Any, to: Rect) -> None:
        h, to = str(handle), Rect(*(int(v) for v in to))
        if to.w < 1 or to.h < 1:
            raise Trouble("that is no size for a window")
        to = Rect(*self._layout().unreal(to))
        self._ask("move", id=h, to=list(to))
        if not self._until(h, lambda w: _close(_rect(w["frame"]), to, 40)) and not self._until(h, lambda w: abs(w["frame"][0] - to.x) < 3 and abs(w["frame"][1] - to.y) < 3, .1):
            raise Trouble("that window did not take that place")

    # ---- screens and pictures ----

    def _layout(self, fresh: bool = False) -> Any:
        """Where the screens are, in KWin's pixels and in real ones. Looked at again after two seconds."""
        from .wayland import Layout, Output, nice
        at, plan = self._plan
        if plan and not fresh and time.monotonic() - at < 2:
            return plan
        got = [(str(n), _rect(r), float(s)) for n, r, s in self._ask("screens")]
        if self.version < 6:                                # Plasma 5 tells scripts neither names nor scales. Its report about itself has both
            if any(str(r) not in self._names for _, r, _ in got):
                try:
                    self._names = reported(self.bus.call(KWIN, "/KWin", KWIN, "supportInformation", wait=4)[0])
                except self.bus.GLib.Error:
                    pass
            got = [(*self._names.setdefault(str(r), (f"Screen {n}", 1.0)), r) for n, (_, r, _) in enumerate(got, 1)]
            got = [(name, r, scale) for name, scale, r in got]
        if not got:
            raise Trouble("no screen is switched on")
        outs = []
        for n, r, k in got:
            k = nice(k) if self._scaled and k > 0 else 1.0
            outs.append(Output(n, tuple(r), (round(r.w * k), round(r.h * k)), k))
        plan = Layout(outs)
        plan.outputs = outs                                 # as KWin has them: the main one first
        self._plan = time.monotonic(), plan
        return plan

    def screens(self) -> list[tuple[str, Rect, float]]:
        return [(o.name, o.place, o.scale) for o in self._layout(True).outputs]

    def picture(self, area: Rect | None = None) -> bytes:
        """A PNG in real pixels."""
        from .wayland import Shot, meet
        plan = self._layout()
        area = Rect(*map(int, area)) if area else plan.whole
        parts = [(o, r) for o in plan.outputs if (r := meet(o.place, area))]
        if not parts:
            raise Trouble("that place is on no screen")
        try:
            if len(parts) == 1 and parts[0][1] == area:
                return self._part(*parts[0]).png()
            canvas = Shot(area.w, area.h, bytearray(area.w * area.h * 3))
            for o, r in parts:
                canvas.paste(self._part(o, r), r.x - area.x, r.y - area.y)
            return canvas.png()
        except Refused as e:
            if len({o.scale for o in plan.outputs}) > 1:
                raise                                       # Spectacle blows the smaller screens up then, and places would be wrong
            try:
                data = _spectacle()
                return data if area == plan.whole else crop(data, area, plan.whole)
            except Refused:
                raise
            except Trouble:
                raise e from None

    def _part(self, o: Any, r: Rect) -> Any:
        """A piece of one screen. Only the piece is asked for where that comes out even."""
        k = o.scale
        if r != o.place:
            x, y = o.logical[0] + (r.x - o.place.x) / k, o.logical[1] + (r.y - o.place.y) / k
            w, h = r.w / k, r.h / k
            if all(abs(v - round(v)) < .001 for v in (x, y, w, h)):
                s = self._shot("CaptureArea", "iiuu", *(round(v) for v in (x, y, w, h)))
                if (s.w, s.h) == (r.w, r.h):
                    return s
        s = self._shot("CaptureScreen", "s", o.name)
        if (s.w, s.h) != (o.place.w, o.place.h) and max(abs(s.w - o.place.w), abs(s.h - o.place.h)) > 2:
            raise Trouble("the picture has another size than the screen")
        s = s.cut(r.x - o.place.x, r.y - o.place.y, min(r.w, s.w - r.x + o.place.x), min(r.h, s.h - r.y + o.place.y))
        return s

    def window_picture(self, handle: Any) -> bytes:
        """One window alone, even where another one covers it. Only with the desktop file: raises Trouble otherwise."""
        return self._shot("CaptureWindow", "s", str(handle), more={"include-decoration": True}).png()

    def _shot(self, method: str, sig: str, *args: Any, more: dict | None = None) -> Any:
        V, E = self.bus.GLib.Variant, self.bus.GLib.Error
        options = {k: V("b", v) for k, v in {"native-resolution": True, "include-cursor": False, **(more or {})}.items()}
        r, w = os.pipe2(os.O_CLOEXEC)
        try:
            try:
                got = self.bus.call(KWIN, "/org/kde/KWin/ScreenShot2", SHOT, method, sig + "a{sv}h", *args, options, 0, wait=6, fds=[w])[0]
            except E as e:
                raise Refused("KWin does not let TerpPilot take pictures, because its desktop file is missing. Running install.sh again puts it back" if "uthori" in e.message else f"KWin took no picture: {_why(e)}") from None
            finally:
                os.close(w)
            if got.get("type") != "raw" or not 0 < int(got["stride"]) * int(got["height"]) < 1 << 30:
                raise Trouble("KWin sent a picture nobody can read")
            width, height, stride, kind = (int(got[k]) for k in ("width", "height", "stride", "format"))
            return shot(_drain(r, stride * height), width, height, stride, kind)
        finally:
            os.close(r)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            if self._file:
                self._script("unloadScript", "s", self._plugin)
        except self.bus.GLib.Error:
            pass
        if self._file:
            self._file.unlink(missing_ok=True)
        with self._cond:
            self._peer, self._parked = "", None
            self._cond.notify_all()
        self.bus.close()


class Refused(Trouble):
    """KWin gives no picture, but something else may."""


def _rect(v: Any) -> Rect:
    x, y, w, h = v
    return Rect(round(x), round(y), round(x + w) - round(x), round(y + h) - round(y))


def _close(a: Rect, b: Rect, off: int) -> bool:
    return abs(a.x - b.x) < 3 and abs(a.y - b.y) < 3 and abs(a.w - b.w) < off and abs(a.h - b.h) < off


def _bundle(w: dict) -> str:
    return (re.sub(r"\.desktop$", "", w["file"].rsplit("/", 1)[-1]) or w["klass"] or w["name"]).lower()


def _app(w: dict) -> str:
    """A name to go by. Whoever knows the installed apps has a better one."""
    n = _bundle(w).rsplit(".", 1)[-1] or w["title"].rsplit(" — ", 1)[-1]
    return n[:1].upper() + n[1:]


def reported(text: str) -> dict[str, tuple[str, float]]:
    """{place: (name, scale)} from what KWin 5 says about itself."""
    found = {}
    for block in re.split(r"\nScreen \d+:\n-+\n", text)[1:]:
        name, geo, scale = re.search(r"^Name: (.+)$", block, re.M), re.search(r"^Geometry: (-?\d+),(-?\d+),(\d+)x(\d+)", block, re.M), re.search(r"^Scale: ([\d.]+)", block, re.M)
        if name and geo:
            found[str(Rect(*map(int, geo.groups())))] = (name[1].strip(), float(scale[1]) if scale else 1.0)
    return found


# ---- pictures ----

def _drain(fd: int, size: int, wait: float = 6) -> bytes:
    import select
    out, end = bytearray(), time.monotonic() + wait
    while len(out) < size:
        left = end - time.monotonic()
        if left <= 0 or not select.select([fd], [], [], left)[0]:
            raise Trouble("the picture did not arrive")
        piece = os.read(fd, min(1 << 20, size - len(out)))
        if not piece:
            raise Trouble("the picture broke off")
        out += piece
    return bytes(out)


def shot(raw: bytes, w: int, h: int, stride: int, kind: int) -> Any:
    """From the memory of a QImage: its formats 4 to 6 are blue, green, red in memory, 16 to 18 red, green, blue."""
    from .wayland import Shot, _XB24
    if kind not in (4, 5, 6, 16, 17, 18):
        raise Trouble("KWin sent a kind of picture I do not know")
    return Shot.read(raw, 0 if kind < 7 else _XB24, w, h, stride, 0, False)


def crop(data: bytes, area: Rect, whole: Rect) -> bytes:
    """Cuts an area out of a picture of all screens."""
    try:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf, GLib
    except (ImportError, ValueError):
        raise Trouble("a picture cannot be cut here: the package gir1.2-gdkpixbuf-2.0 is missing") from None
    try:
        load = GdkPixbuf.PixbufLoader()
        load.write(data)
        load.close()
        pic = load.get_pixbuf()
        k = pic.get_width() / whole.w
        x, y = max(0, round(area.x * k)), max(0, round(area.y * k))
        w, h = min(round(area.w * k), pic.get_width() - x), min(round(area.h * k), pic.get_height() - y)
        if w < 1 or h < 1:
            raise Trouble("there is nothing to take a picture of")
        return bytes(pic.new_subpixbuf(x, y, w, h).save_to_bufferv("png", ["compression"], ["1"])[1])
    except GLib.Error as e:
        raise Trouble(f"the picture could not be cut: {_why(e)}")


def _spectacle() -> bytes:
    if not (tool := shutil.which("spectacle")):
        raise Trouble("Spectacle is not installed")
    with tempfile.TemporaryDirectory(prefix="shot-", dir=runtime()) as d:
        file = Path(d, "all.png")
        try:
            subprocess.run([tool, "--background", "--nonotify", "--fullscreen", "--output", str(file)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8)
        except (OSError, subprocess.SubprocessError):
            raise Trouble("Spectacle took no picture")
        end, size = time.monotonic() + 2, -1
        while time.monotonic() < end:                       # it can end before the file is whole
            now = file.stat().st_size if file.exists() else 0
            if now and now == size:
                return file.read_bytes()
            size = now
            time.sleep(.05)
    raise Trouble("Spectacle took no picture")


# ---- the desktop file ----

def desktop_entry(python: str, module: str = "terp") -> str:
    """The text of ~/.local/share/applications/terppilot.desktop. KWin looks up which program is asking, by its real path, and reads there what it
    may do. `python` must be an interpreter that only TerpPilot uses, a copy and no link: `python3 -m venv --copies --system-site-packages DIR`.
    With /usr/bin/python3 in it, every Python program of the user could take pictures and press keys."""
    if any(c in python for c in '"`$\\\n'):
        raise Trouble("that path cannot stand in a desktop file")
    return "\n".join(("[Desktop Entry]", "Type=Application", "Name=TerpPilot", "Comment=Voice assistant that works in your own apps", f'Exec="{python}" -m {module}', "Icon=terppilot", "Terminal=false",
                      "Categories=Utility;Accessibility;", "StartupWMClass=terppilot", f"X-KDE-DBUS-Restricted-Interfaces={SHOT}", "X-KDE-Wayland-Interfaces=org_kde_kwin_fake_input", ""))


# ---- hotkeys ----

QT_MODS = {"ctrl": 0x04000000, "shift": 0x02000000, "alt": 0x08000000, "super": 0x10000000, "altgr": 0x40000000}
QT_KEYS = {
    "escape": 0x01000000, "tab": 0x01000001, "backspace": 0x01000003, "enter": 0x01000004, "kpenter": 0x01000005, "insert": 0x01000006, "delete": 0x01000007, "pause": 0x01000008, "print": 0x01000009,
    "home": 0x01000010, "end": 0x01000011, "left": 0x01000012, "up": 0x01000013, "right": 0x01000014, "down": 0x01000015, "pageup": 0x01000016, "pagedown": 0x01000017, "capslock": 0x01000024,
    "numlock": 0x01000025, "scrolllock": 0x01000026, "menu": 0x01000055, "space": 0x20, **{f"f{n}": 0x0100002f + n for n in range(1, 25)},
    "volumedown": 0x01000070, "mute": 0x01000071, "volumeup": 0x01000072, "playpause": 0x01000080, "mediastop": 0x01000081, "previoustrack": 0x01000082, "nexttrack": 0x01000083, "micmute": 0x01000113,
}


def qt_key(combo: str) -> int:
    """"ctrl+alt+l" as Qt writes it in one number."""
    from ..hands.combo import parse
    mods, key = parse(combo)
    code = QT_KEYS.get(key) or (ord(key.upper()) if len(key) == 1 and len(key.upper()) == 1 else 0)
    if not code or not mods and not re.fullmatch(r"f\d+|pause|print|scrolllock|volume\w+|mute|micmute|media\w+|playpause|\w+track|menu|insert", key):
        raise Trouble(f"“{combo[:40]}” cannot be a key for every app")      # a letter alone would be gone from all of them
    for m in mods:
        code |= QT_MODS[m]
    return code


class KdeHotkeys:
    """`on(name, down)` comes from a thread of its own. Or a dict {name: called(down)}. The keys stand in System Settings under TerpPilot as long as it runs."""
    releases = True
    PART, FACE = "terppilot", "org.kde.KGlobalAccel"
    WHERE = ("org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel")

    @staticmethod
    def here() -> bool:
        return KWin.here()

    def __init__(self, on: Callable[[str, bool], None] | dict[str, Callable[[bool], None]]):
        self.on = (lambda name, down: on[name](down) if name in on else None) if isinstance(on, dict) else on
        self.bound: dict[str, str] = {}
        self._down: set[str] = set()
        self._sub = None
        self.bus = Bus("kde-keys")
        if not self.bus.owner(self.WHERE[0]):
            try:                                            # Plasma starts it when somebody calls
                self.bus.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "StartServiceByName", "su", self.WHERE[0], 0, wait=4)
            except self.bus.GLib.Error:
                self.bus.close()
                raise Trouble("the shortcuts of KDE do not answer")

    def _say(self, method: str, sig: str, *args: Any) -> tuple:
        try:
            return self.bus.call(*self.WHERE, method, sig, *args)
        except self.bus.GLib.Error as e:
            raise Trouble(f"the shortcuts of KDE do not answer: {_why(e)}")

    def _id(self, name: str) -> list[str]:
        return [self.PART, name, "TerpPilot", {"talk": "Talk to TerpPilot"}.get(name, name[:1].upper() + name[1:])]

    def _heard(self, con: Any, sender: str, path: str, face: str, signal: str, args: Any, *_: Any) -> None:
        part, name = args.unpack()[:2]
        if part != self.PART or name not in self.bound:
            return
        if signal == "globalShortcutPressed":
            if name in self._down:
                return                                      # a held key repeats
            self._down.add(name)
            self.on(name, True)
        elif signal == "globalShortcutReleased" and name in self._down:
            self._down.discard(name)
            self.on(name, False)

    def bind(self, name: str, combo: str) -> str:
        key, me = qt_key(combo), self._id(name)
        for other in self._say("getGlobalShortcutsByKey", "i", key)[0]:
            if other[2] != self.PART:
                raise Trouble(f"that key is used by {flat(other[3])[:40]}: {flat(other[1])[:60]}")
        self._say("doRegister", "as", me)
        got = self._say("setShortcut", "asaiu", me, [key], 2 | 4)[0]        # it is there now, and what was stored for it before does not count
        if key not in got:
            self._say("unregister", "ss", self.PART, name)
            self.bound.pop(name, None)
            raise Trouble("KDE did not take that key")
        if self._sub is None:
            path = self._say("getComponent", "s", self.PART)[0]
            Gio = self.bus.Gio
            self._sub = self.bus.inside(lambda: self.bus.con.signal_subscribe(self.WHERE[0], "org.kde.kglobalaccel.Component", None, path, None, Gio.DBusSignalFlags.NONE, self._heard))
        self.bound[name] = combo
        return combo

    def unbind(self, name: str) -> None:
        if self.bound.pop(name, None):
            self._down.discard(name)
            self._say("unregister", "ss", self.PART, name)

    def close(self) -> None:
        for name in list(self.bound):
            try:
                self.unbind(name)
            except Trouble:
                pass
        self.bus.close()
