"""Tells when nobody is at the PC: the screen is locked, or it goes to sleep. The desktops say so on D-Bus, each a little differently. The lockers of small window managers
(swaylock, i3lock) say nothing at all: they are seen because they run."""
from __future__ import annotations

import os
import threading
import time
from typing import Any, Callable

LOCKS = ("org.freedesktop.ScreenSaver", "org.gnome.ScreenSaver", "org.cinnamon.ScreenSaver", "org.mate.ScreenSaver", "org.xfce.ScreenSaver", "org.kde.screensaver")
LOCKERS = {"swaylock", "hyprlock", "gtklock", "waylock", "i3lock", "slock", "xsecurelock", "xtrlock", "physlock", "xlock", "kscreenlocker_greet", "xscreensaver-auth", "xscreensaver-gfx"}
SHORT = {n[:15] for n in LOCKERS}               # the kernel keeps no more of a name
LOGIN = "org.freedesktop.login1"
WORD = 6                                        # seconds in which something has to lock the screen after logind asked for it


def locker() -> bool:
    """Does a program run that locks the screen as long as it lives? A few milliseconds."""
    me = os.getuid()
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                with open(f"/proc/{p}/comm") as f:
                    if f.read().strip() in SHORT and os.stat(f"/proc/{p}").st_uid == me:
                        return True
            except OSError:
                pass
    return False


class Away:
    """tell(True) when the screen is locked or the PC falls asleep, tell(False) when the user is back. It only listens, on a thread of its own."""

    def __init__(self, tell: Callable[[bool], None]):
        self.tell, self.gone, self.loop, self.kept = tell, False, None, []
        self.why: dict[str, bool] = {}          # who says so. Waking up does not unlock the screen, so each counts by itself
        self.asked = 0.0
        self.ready = threading.Event()
        threading.Thread(target=self._run, name="away", daemon=True).start()

    def now(self) -> bool:
        """Asked right before something is done, because a locker may have come a moment ago."""
        return self.gone or locker()

    def says(self, who: str, gone: bool) -> None:
        self.why[who] = gone
        if who == "asked":
            self.asked = time.monotonic()
        elif not gone and who != "sleep":
            self.why["asked"] = False           # unlocked, however it was locked
        gone = any(self.why.values())
        if gone != self.gone:
            self.gone = gone
            self.tell(gone)

    def look(self) -> None:
        """What no signal tells."""
        self.says("locker", True) if locker() else self.why.get("locker") and self.says("locker", False)
        if self.why.get("asked") and time.monotonic() - self.asked > WORD:      # nothing here locks when logind asks for it
            self.says("asked", False)

    def _run(self) -> None:
        try:
            from gi.repository import Gio, GLib
        except ImportError:
            self.ready.set()
            return
        about = GLib.MainContext.new()
        about.push_thread_default()

        def bus(kind: Any) -> Any:
            try:
                b = Gio.bus_get_sync(kind, None)
                b.set_exit_on_close(False)
                return b
            except GLib.Error:
                return None

        def ask(b: Any, name: str, path: str, method: str, *more: str) -> Any:
            iface, _, what = method.rpartition(".")
            return b.call_sync(name, path, iface, what, GLib.Variant(f"({'s' * len(more)})", more) if more else None, None, Gio.DBusCallFlags.NO_AUTO_START, 1000, None).unpack()[0]

        def savers() -> None:
            """Asks them. One that is gone locks nothing any more."""
            for name in LOCKS if session else ():
                for path in ("/" + name.replace(".", "/"), "/ScreenSaver"):
                    try:
                        self.says(name, bool(ask(session, name, path, name + ".GetActive")))
                        break
                    except GLib.Error as e:
                        if (Gio.DBusError.get_remote_error(e) or "").endswith(("ServiceUnknown", "NameHasNoOwner")):
                            if self.why.get(name):
                                self.says(name, False)
                            break

        def heard(_b: Any, _s: str, path: str, iface: str, name: str, args: Any) -> None:
            v = args.unpack()
            if name == "ActiveChanged":
                self.says(iface, bool(v[0]))
            elif name == "PrepareForSleep":
                if not v[0]:
                    self.look()                 # it may have been locked on the way to sleep
                    savers()
                self.says("sleep", bool(v[0]))
            elif path == mine:
                if name in ("Lock", "Unlock"):
                    self.says("asked", name == "Lock")
                elif name == "PropertiesChanged":
                    if "LockedHint" in v[1]:
                        self.says("hint", bool(v[1]["LockedHint"]))
                    if "Active" in v[1]:        # somebody else's session is on the screen, or the sign-in page
                        self.says("seat", not v[1]["Active"])
        session, system, mine, turn = bus(Gio.BusType.SESSION), bus(Gio.BusType.SYSTEM), "", [0]
        none = Gio.DBusSignalFlags.NONE
        if system:
            get = "org.freedesktop.DBus.Properties.Get"
            try:                                # without knowing which session is ours, another user's lock would count
                me = os.environ.get("XDG_SESSION_ID") or ask(system, LOGIN, "/org/freedesktop/login1/session/auto", get, LOGIN + ".Session", "Id")
                mine = ask(system, LOGIN, "/org/freedesktop/login1", LOGIN + ".Manager.GetSession", me)
            except GLib.Error:
                pass
            system.signal_subscribe(LOGIN, LOGIN + ".Manager", "PrepareForSleep", None, None, none, heard)
            if mine:
                system.signal_subscribe(LOGIN, LOGIN + ".Session", None, mine, None, none, heard)
                system.signal_subscribe(LOGIN, "org.freedesktop.DBus.Properties", "PropertiesChanged", mine, None, none, heard)
                try:
                    self.says("hint", bool(ask(system, LOGIN, mine, get, LOGIN + ".Session", "LockedHint")))
                except GLib.Error:
                    pass
        for name in LOCKS if session else ():
            session.signal_subscribe(None, name, "ActiveChanged", None, None, none, heard)
        savers()                                # it may be locked already
        self.look()

        def tick(*_: Any) -> bool:
            self.look()
            turn[0] += 1
            if turn[0] % 5 == 0 and any(self.why.get(n) for n in LOCKS):
                savers()                        # one that died while it was locked never says that it is over
            return True
        clock = GLib.timeout_source_new(2000)
        clock.set_callback(tick)
        clock.attach(about)
        self.kept = [session, system, clock]
        self.loop = GLib.MainLoop.new(about, False)
        self.ready.set()
        self.loop.run()

    def close(self) -> None:
        if self.loop:
            self.loop.quit()
