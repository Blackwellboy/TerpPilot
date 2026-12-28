"""A media player for tests that speaks MPRIS: python fake_player.py NAME IDENTITY STATE [one|hang|stuck]. Says "ready" once it is on the bus."""
import sys
import time

from gi.repository import Gio, GLib

name, identity, state, how = sys.argv[1], sys.argv[2], sys.argv[3], (sys.argv[4:] or [""])[0]
songs, at, start = ["First", "Second", "Third"], 1, time.monotonic()
XML = """<node><interface name="org.mpris.MediaPlayer2"><property name="Identity" type="s" access="read"/><property name="DesktopEntry" type="s" access="read"/></interface>
<interface name="org.mpris.MediaPlayer2.Player"><method name="Play"/><method name="Pause"/><method name="Stop"/><method name="Next"/><method name="Previous"/>
<property name="PlaybackStatus" type="s" access="read"/><property name="Metadata" type="a{sv}" access="read"/><property name="Position" type="x" access="read"/>
<property name="CanPlay" type="b" access="read"/><property name="CanPause" type="b" access="read"/><property name="CanGoNext" type="b" access="read"/><property name="CanGoPrevious" type="b" access="read"/></interface></node>"""


def call(_link, _who, _path, _iface, method, _args, back):
    global state, at, start
    if how == "stuck":
        return back.return_value(None)
    if method in ("Play", "Pause", "Stop"):
        state = {"Play": "Playing", "Pause": "Paused", "Stop": "Stopped"}[method]
    else:
        at, start = (at + (1 if method == "Next" else -1)) % 3, time.monotonic()
    back.return_value(None)


def get(_link, _who, _path, _iface, prop):
    if how == "hang":
        time.sleep(30)
    meta = {"xesam:title": GLib.Variant("s", songs[at]), "xesam:artist": GLib.Variant("as", ["The Band"]), "mpris:trackid": GLib.Variant("o", f"/t/{at}")}
    return {"Identity": GLib.Variant("s", identity), "DesktopEntry": GLib.Variant("s", name), "PlaybackStatus": GLib.Variant("s", state), "Metadata": GLib.Variant("a{sv}", meta),
            "Position": GLib.Variant("x", int((time.monotonic() - start) * 1e6))}.get(prop, GLib.Variant("b", not (prop == "CanGoNext" and how == "one")))


link = Gio.bus_get_sync(Gio.BusType.SESSION, None)
for i in Gio.DBusNodeInfo.new_for_xml(XML).interfaces:
    link.register_object("/org/mpris/MediaPlayer2", i, call, get, None)
Gio.bus_own_name_on_connection(link, "org.mpris.MediaPlayer2." + name, Gio.BusNameOwnerFlags.NONE, lambda *_: print("ready", flush=True), None)
GLib.MainLoop().run()
