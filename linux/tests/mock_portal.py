"""A desktop portal that answers as the real one does (Request, Response, Session), for tests. It writes down what it was asked.

Its own interface, org.terp.Mock, sets how the "user" behaves: Set("answer", "0"|"1"|"2"|"never"), Set("version", "1"), Calls(), Fire(id), End()."""
import json
import os
import struct
import sys
import tempfile
import zlib

import dbus
import dbus.lowlevel
import dbus.mainloop.glib
import dbus.service
from gi.repository import GLib

D, P = "org.freedesktop.portal.Desktop", "org.freedesktop.portal."
RD, SC, GS, SS, REQ, SES, REG = P + "RemoteDesktop", P + "ScreenCast", P + "GlobalShortcuts", P + "Screenshot", P + "Request", P + "Session", "org.freedesktop.host.portal.Registry"
calls: list = []
how = {"answer": "0", "version": "2", "devices": "3", "streams": "1", "faces": "RemoteDesktop ScreenCast GlobalShortcuts Screenshot"}
tokens: set[str] = set()


def plain(v):
    if isinstance(v, dict):
        return {str(k): plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [plain(x) for x in v]
    return bool(v) if isinstance(v, dbus.Boolean) else int(v) if isinstance(v, int) else float(v) if isinstance(v, float) else str(v)


class Session(dbus.service.Object):
    @dbus.service.method(SES)
    def Close(self):
        calls.append(["Session.Close"])
        self.remove_from_connection()

    @dbus.service.signal(SES, signature="a{sv}")
    def Closed(self, details):
        pass


class Request(dbus.service.Object):
    @dbus.service.method(REQ)
    def Close(self):
        calls.append(["Request.Close"])
        self.remove_from_connection()

    @dbus.service.signal(REQ, signature="ua{sv}")
    def Response(self, code, results):
        pass


class Desktop(dbus.service.Object):
    def __init__(self, bus):
        super().__init__(bus, "/org/freedesktop/portal/desktop")
        self.bus, self.session, self.chosen, self.n = bus, None, {}, 0

    def answer(self, sender, options, results, asks=False):
        path = f"/org/freedesktop/portal/desktop/request/{sender[1:].replace('.', '_')}/{options['handle_token']}"
        r = Request(self.bus, path)
        code = how["answer"] if asks else "0"
        if code != "never":
            def later():
                r.Response(dbus.UInt32(int(code)), results if code == "0" else {})
                r.remove_from_connection()
            GLib.timeout_add(5, later)
        return dbus.ObjectPath(path)

    def new_session(self, sender, options):
        path = f"/org/freedesktop/portal/desktop/session/{sender[1:].replace('.', '_')}/{options['session_handle_token']}"
        self.session = Session(self.bus, path)
        self.chosen = {}
        return self.answer(sender, options, {"session_handle": path})

    @dbus.service.method(dbus.PROPERTIES_IFACE, in_signature="ss", out_signature="v")
    def Get(self, face, name):
        if face.rsplit(".", 1)[-1] not in how["faces"].split():
            raise dbus.DBusException("no such thing", name="org.freedesktop.DBus.Error.InvalidArgs")
        return dbus.UInt32({"version": int(how["version"]), "AvailableDeviceTypes": 7}.get(str(name), 0))

    @dbus.service.method(REG, in_signature="sa{sv}")
    def Register(self, app, options):
        calls.append(["Register", str(app)])

    @dbus.service.method(RD, in_signature="a{sv}", out_signature="o", sender_keyword="sender")
    def CreateSession(self, options, sender=None):
        calls.append(["CreateSession"])
        return self.new_session(sender, options)

    @dbus.service.method(RD, in_signature="oa{sv}", out_signature="o", sender_keyword="sender")
    def SelectDevices(self, session, options, sender=None):
        calls.append(["SelectDevices", plain(options)])
        self.chosen = plain(options)
        return self.answer(sender, options, {})

    @dbus.service.method(SC, in_signature="oa{sv}", out_signature="o", sender_keyword="sender")
    def SelectSources(self, session, options, sender=None):
        calls.append(["SelectSources", plain(options)])
        return self.answer(sender, options, {})

    @dbus.service.method(RD, in_signature="osa{sv}", out_signature="o", sender_keyword="sender")
    def Start(self, session, parent, options, sender=None):
        old = self.chosen.get("restore_token")
        asks = old not in tokens
        tokens.discard(old)
        calls.append(["Start", "asked" if asks else "silent"])
        self.n += 1
        out = {"devices": dbus.UInt32(int(how["devices"]))}
        if how["streams"] != "0":
            two = [(dbus.UInt32(40 + i), dbus.Dictionary({"position": dbus.Struct((1920 * i, 0), signature="ii"), "size": dbus.Struct((1920, 1080), signature="ii"), "source_type": dbus.UInt32(1)}, signature="sv")) for i in range(int(how["streams"]))]
            out["streams"] = dbus.Array(two, signature="(ua{sv})")
        if self.chosen.get("persist_mode") == 2 and (not asks or how["answer"] == "0"):
            tokens.add(f"token-{self.n}")
            out["restore_token"] = f"token-{self.n}"
        return self.answer(sender, options, out, asks)

    def note(self, name, *args):
        if self.session is None or args[0] != self.session._object_path:
            raise dbus.DBusException("Invalid session", name="org.freedesktop.DBus.Error.AccessDenied")
        calls.append([name, *plain(args[2:])])

    @dbus.service.method(RD, in_signature="oa{sv}iu")
    def NotifyKeyboardKeysym(self, session, options, a, b):
        self.note("Keysym", session, options, a, b)

    @dbus.service.method(RD, in_signature="oa{sv}iu")
    def NotifyKeyboardKeycode(self, session, options, a, b):
        self.note("Keycode", session, options, a, b)

    @dbus.service.method(RD, in_signature="oa{sv}iu")
    def NotifyPointerButton(self, session, options, a, b):
        self.note("Button", session, options, a, b)

    @dbus.service.method(RD, in_signature="oa{sv}udd")
    def NotifyPointerMotionAbsolute(self, session, options, stream, x, y):
        self.note("Motion", session, options, stream, x, y)

    @dbus.service.method(RD, in_signature="oa{sv}ui")
    def NotifyPointerAxisDiscrete(self, session, options, a, b):
        self.note("Axis", session, options, a, b)

    @dbus.service.method(GS, in_signature="a{sv}", out_signature="o", sender_keyword="sender")
    def CreateSession_(self, options, sender=None):
        return self.new_session(sender, options)

    @dbus.service.method(GS, in_signature="oa(sa{sv})sa{sv}", out_signature="o", sender_keyword="sender")
    def BindShortcuts(self, session, shortcuts, parent, options, sender=None):
        calls.append(["BindShortcuts", plain(shortcuts)])
        got = [(i, dbus.Dictionary({"description": m["description"], "trigger_description": "Press " + m.get("preferred_trigger", "?")}, signature="sv")) for i, m in shortcuts]
        return self.answer(sender, options, {"shortcuts": dbus.Array(got, signature="(sa{sv})")}, True)

    @dbus.service.signal(GS, signature="osta{sv}")
    def Activated(self, session, id, time, options):
        pass

    @dbus.service.signal(GS, signature="osta{sv}")
    def Deactivated(self, session, id, time, options):
        pass

    @dbus.service.method(SS, in_signature="sa{sv}", out_signature="o", sender_keyword="sender")
    def Screenshot(self, parent, options, sender=None):
        calls.append(["Screenshot", plain(options)])
        if how["answer"] != "0":
            return self.answer(sender, options, {}, True)
        f = tempfile.NamedTemporaryFile(prefix="terp ä ", suffix=".png", delete=False)
        chunk = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))  # noqa: E731
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"\0\0")) + chunk(b"IEND", b""))
        f.close()
        return self.answer(sender, options, {"uri": GLib.filename_to_uri(f.name)}, True)

    @dbus.service.method("org.terp.Mock", in_signature="ss")
    def Set(self, key, value):
        how[str(key)] = str(value)

    @dbus.service.method("org.terp.Mock", out_signature="s")
    def Calls(self):
        out = json.dumps(calls)
        calls.clear()
        return out

    @dbus.service.method("org.terp.Mock", in_signature="s")
    def Fire(self, id):
        for s in (self.Activated, self.Deactivated):
            s(self.session._object_path, id, dbus.UInt64(1), {})

    @dbus.service.method("org.terp.Mock")
    def End(self):
        self.session.Closed({})
        self.session.remove_from_connection()
        self.session = None


def main():
    dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()
    name = dbus.service.BusName(D, bus)
    d = Desktop(bus)
    # Two interfaces have a CreateSession, and dbus-python knows only one of each name.
    def both(connection, message):
        if message.get_member() == "CreateSession" and message.get_interface() == GS:
            r = d.new_session(message.get_sender(), message.get_args_list()[0])
            reply = dbus.lowlevel.MethodReturnMessage(message)
            reply.append(r, signature="o")
            connection.send_message(reply)
            return dbus.lowlevel.HANDLER_RESULT_HANDLED
        return dbus.lowlevel.HANDLER_RESULT_NOT_YET_HANDLED
    bus.add_message_filter(both)
    print("ready", flush=True)
    GLib.MainLoop().run()
    return name


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(__file__))
    main()
