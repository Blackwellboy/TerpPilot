"""D-Bus in few words: calls that cannot hang, and errors that are plain sentences. Needs PyGObject (python3-gi), nothing else."""
from __future__ import annotations

import os
import threading
from typing import Any, Callable

from ..core import Halt, Trouble


class Refused(Trouble):
    """A call did not work. `name` is the D-Bus error, such as org.freedesktop.DBus.Error.ServiceUnknown."""
    def __init__(self, why: str, name: str = "", detail: str = ""):
        super().__init__(why)
        self.name, self.detail = name, detail

    @property
    def absent(self) -> bool:
        """Nobody is there who knows this."""
        return self.name.rsplit(".", 1)[-1] in ("ServiceUnknown", "NameHasNoOwner", "UnknownObject", "UnknownMethod", "UnknownInterface", "UnknownProperty", "NoBus", "InvalidArgs", "ServiceNotFound", "ExecFailed", "ChildExited", "SpawnFailed")

    @property
    def forbidden(self) -> bool:
        return self.name.rsplit(".", 1)[-1] in ("AccessDenied", "AuthFailed", "InteractiveAuthorizationRequired", "NotAuthorized", "PermissionDenied")


def _why(name: str) -> str:
    end = name.rsplit(".", 1)[-1]
    if end in ("NoReply", "Timeout", "TimedOut"):
        return "it did not answer"
    if end in ("AccessDenied", "AuthFailed", "InteractiveAuthorizationRequired", "NotAuthorized", "PermissionDenied"):
        return "this PC does not let me do that"
    return "the system did not take that"


class Bus:
    """One connection, made when it is first needed and again when it broke."""
    def __init__(self, system: bool = False):
        self.system, self._link, self._lock, self._loop, self._context = system, None, threading.Lock(), None, None
        self._stop: Any = None

    def _address(self) -> str:
        if self.system:
            return os.environ.get("DBUS_SYSTEM_BUS_ADDRESS") or "unix:path=/run/dbus/system_bus_socket"
        if a := os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
            return a
        at = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}", "bus")
        return "unix:path=" + at if os.path.exists(at) else ""

    def link(self):
        with self._lock:
            if self._link is None or self._link.is_closed():
                from gi.repository import Gio, GLib
                address = self._address()
                if not address:
                    raise Refused("there is no D-Bus session here", "NoBus")
                stop = Gio.Cancellable()
                guard = threading.Timer(3, stop.cancel)        # a bus that takes the connection and then says nothing
                guard.daemon = True
                guard.start()
                try:
                    self._link = Gio.DBusConnection.new_for_address_sync(address, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, stop)
                except GLib.Error as e:
                    raise Refused("I can't reach D-Bus on this PC", "NoBus", e.message) from None
                finally:
                    guard.cancel()
                self._link.set_exit_on_close(False)
            return self._link

    def call(self, dest: str, path: str, method: str, sig: str = "", args: tuple = (), *, wait: float = 2, ask: bool = False, start: bool = True) -> Any:
        """`method` with its interface: "org.freedesktop.login1.Manager.Suspend". Gives back the value, a tuple of them if there are several, or None.
        ask: the system may ask the user for a password. start: a service that is not running may be started."""
        from gi.repository import Gio, GLib
        link = self.link()
        iface, _, name = method.rpartition(".")
        flags = (Gio.DBusCallFlags.NONE if start else Gio.DBusCallFlags.NO_AUTO_START) | (Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION if ask else Gio.DBusCallFlags.NONE)
        if self._stop is None:
            self._stop = Gio.Cancellable()
        try:
            back = link.call_sync(dest, path, iface, name, GLib.Variant(f"({sig})", tuple(args)) if sig else None, None, flags, int(wait * 1000), self._stop).unpack()
        except GLib.Error as e:
            if e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.CANCELLED):
                raise Halt() from None
            remote = Gio.DBusError.get_remote_error(e) or ("Timeout" if e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.TIMED_OUT) else "Closed")
            raise Refused(_why(remote), remote, e.message) from None
        return None if not back else back[0] if len(back) == 1 else back

    def get(self, dest: str, path: str, prop: str, wait: float = 1.5, start: bool = True) -> Any:
        """`prop` with its interface."""
        iface, _, name = prop.rpartition(".")
        return self.call(dest, path, "org.freedesktop.DBus.Properties.Get", "ss", (iface, name), wait=wait, start=start)

    def all(self, dest: str, path: str, iface: str, wait: float = 1.5, start: bool = True) -> dict:
        return self.call(dest, path, "org.freedesktop.DBus.Properties.GetAll", "s", (iface,), wait=wait, start=start) or {}

    def set(self, dest: str, path: str, prop: str, sig: str, value: Any, wait: float = 5, ask: bool = False) -> None:
        from gi.repository import GLib
        iface, _, name = prop.rpartition(".")
        self.call(dest, path, "org.freedesktop.DBus.Properties.Set", "ssv", (iface, name, GLib.Variant(sig, value)), wait=wait, ask=ask)

    def names(self) -> list[str]:
        return [n for n in self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus.ListNames") if not n.startswith(":")]

    def has(self, name: str) -> bool:
        """Is it running?"""
        try:
            return bool(self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus.NameHasOwner", "s", (name,)))
        except Refused:
            return False

    def pid(self, name: str) -> int:
        try:
            return self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus.GetConnectionUnixProcessID", "s", (name,))
        except Refused:
            return 0

    def listen(self, dest: str, iface: str, path: str, heard: Callable[[str, tuple], None]) -> None:
        """heard(signal, values), in a thread of its own."""
        from gi.repository import Gio, GLib
        link, ready = self.link(), threading.Event()

        def told(_link, _sender, _path, _iface, signal, values):
            try:
                heard(signal, values.unpack())
            except Exception:       # one bad listener does not end the others
                pass

        def turn():
            context = GLib.MainContext()
            context.push_thread_default()
            self._context, self._loop = context, GLib.MainLoop.new(context, False)
            n = link.signal_subscribe(dest, iface, None, path, None, Gio.DBusSignalFlags.NONE, told)
            ready.set()
            self._loop.run()
            link.signal_unsubscribe(n)
            while context.iteration(False):         # GLib tidies up in here. Without it the context, and a file with it, would stay for ever
                pass
            context.pop_thread_default()
        threading.Thread(target=turn, daemon=True, name="terp-bus").start()
        ready.wait(2)

    def stop(self) -> None:
        """Ends the calls that wait. They raise Halt."""
        stop, self._stop = self._stop, None
        if stop:
            stop.cancel()

    def close(self) -> None:
        self.stop()
        if self._loop:
            from gi.repository import GLib
            loop, end, self._loop = self._loop, GLib.idle_source_new(), None
            end.set_callback(lambda *_: loop.quit())            # in its own thread: a loop that has not begun yet would not hear it from here
            end.attach(self._context)
        with self._lock:
            link, self._link = self._link, None
        if link and not link.is_closed():
            link.close(None, None, None)
