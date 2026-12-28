"""The PC's own things, against a real PulseAudio with boxes that make no sound, real D-Bus daemons, and stand-ins for logind, NetworkManager, UPower, BlueZ and players."""
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("gi")
from terp.core import Failed, Halt, Rect, Row, Trouble, Unsure      # noqa: E402
from terp.services import files, looks, sound      # noqa: E402
from terp.services.commands import Commands     # noqa: E402
from terp.services.players import HEAD, Player, Players      # noqa: E402
from terp.services.sound import fits        # noqa: E402
from terp.services.system import System, named      # noqa: E402

HERE = Path(__file__).parent
needs_bus = pytest.mark.skipif(not shutil.which("dbus-daemon"), reason="no dbus-daemon")


def end(p):
    if p.poll() is None:
        os.killpg(p.pid, signal.SIGTERM)
        try:
            p.wait(3)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait(3)


@pytest.fixture
def pc(tmp_path, monkeypatch):
    """A System that can reach nothing of the real PC."""
    for k in ("DISPLAY", "WAYLAND_DISPLAY", "SWAYSOCK", "I3SOCK", "HYPRLAND_INSTANCE_SIGNATURE", "XDG_SESSION_DESKTOP", "DESKTOP_SESSION", "DBUS_SESSION_BUS_ADDRESS", "PULSE_SERVER"):
        monkeypatch.delenv(k, raising=False)
    home, run = tmp_path / "home", tmp_path / "run"
    home.mkdir()
    run.mkdir(mode=0o700)
    for k, v in dict(HOME=home, XDG_RUNTIME_DIR=run, XDG_DATA_HOME=home / ".local/share", XDG_CONFIG_HOME=home / ".config", XDG_CURRENT_DESKTOP="GNOME", DBUS_SYSTEM_BUS_ADDRESS=f"unix:path={run}/none", GSETTINGS_BACKEND="memory").items():
        monkeypatch.setenv(k, str(v))
    monkeypatch.setattr(files, "mounts", lambda: [])
    s = System()
    s.undo = []
    s.keep = s.undo.append
    s.backlights = tmp_path / "backlight"
    yield s
    s.close()


@pytest.fixture
def bus(pc, monkeypatch, tmp_path):
    """start(module arguments...) for stand-ins; both buses are private ones."""
    if not shutil.which("dbus-daemon"):
        pytest.skip("no dbus-daemon")
    all = []
    conf = tmp_path / "bus.conf"        # without the services of this PC, so that nothing real is started
    conf.write_text('<busconfig><type>session</type><listen>unix:tmpdir=/tmp</listen><policy context="default"><allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/></policy></busconfig>')
    for var in ("DBUS_SESSION_BUS_ADDRESS", "DBUS_SYSTEM_BUS_ADDRESS"):
        d = subprocess.Popen(["dbus-daemon", f"--config-file={conf}", "--nofork", "--print-address"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        all.append(d)
        monkeypatch.setenv(var, d.stdout.readline().strip())

    def start(*args, wait=""):
        p = subprocess.Popen([sys.executable, *args], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        all.append(p)
        if wait:
            link = pc.session if wait.startswith("-") else pc.system
            for _ in range(200):
                if link.has(wait.lstrip("-")):
                    return p
                time.sleep(.02)
            raise AssertionError(f"{wait} did not start")
        assert p.stdout.readline().strip() == "ready"
        return p
    yield start
    pc.session.close()
    pc.system.close()
    for p in reversed(all):
        end(p)


@pytest.fixture
def mock(bus, pc):
    pytest.importorskip("dbusmock")
    def start(template, name, session=False, **more):
        import json
        bus("-m", "dbusmock", "--session" if session else "--system", "--template", template, *(["-p", json.dumps(more)] if more else []), wait=("-" if session else "") + name)
    return start


# ---- sound ----

@pytest.fixture
def pulse(pc, tmp_path):
    if not shutil.which("pulseaudio") or not shutil.which("pactl"):
        pytest.skip("no pulseaudio")
    script = tmp_path / "sound.pa"
    script.write_text('load-module module-native-protocol-unix\nload-module module-null-sink sink_name=speakers sink_properties=device.description="Built-in\\ Speakers"\n'
                      'load-module module-null-sink sink_name=usb sink_properties=device.description="USB\\ Headset"\nload-module module-null-sink sink_name=tv sink_properties=device.description="HDMI\\ Télé"\n'
                      'load-module module-null-sink sink_name=hidden\nload-module module-remap-source master=hidden.monitor source_name=webcam source_properties=device.description="Webcam\\ Mic"\n'
                      'set-default-sink speakers\nset-default-source webcam\n')
    p = subprocess.Popen(["pulseaudio", "-n", "--exit-idle-time=-1", "--daemonize=no", "--use-pid-file=no", "-F", str(script)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(100):
        if subprocess.run(["pactl", "get-default-sink"], capture_output=True, text=True).stdout.strip() == "speakers":
            break
        time.sleep(.03)
    else:
        end(p)
        pytest.skip("pulseaudio does not run here")
    yield p
    end(p)


def ask(*args):
    return subprocess.run(["pactl", *args], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C.UTF-8"}).stdout.strip()


def test_volume(pc, pulse):
    pc.do("volume", {"to": 30})
    assert "30%" in ask("get-sink-volume", "speakers") and pc.volume() == 30
    pc.do("mute", {})
    assert "yes" in ask("get-sink-mute", "speakers")
    pc.do("louder", {})             # louder brings the sound back
    assert pc.volume() == 40 and "no" in ask("get-sink-mute", "speakers")
    pc.undo[-1]()
    assert pc.volume() == 30 and "yes" in ask("get-sink-mute", "speakers")
    pc.do("quieter", {"by": 50})
    assert pc.volume() == 0
    pc.do("volume", {"to": "250"})
    assert pc.volume() == 100
    assert pc.do("louder", {}) == "It is as loud as it goes."
    with pytest.raises(Trouble, match="needs a number"):
        pc.do("volume", {"to": "loud"})
    assert "Volume: 100." in pc.facts()


def test_balance_stays(pc, pulse):
    ask("set-sink-volume", "speakers", "20%", "40%")
    pc.do("volume", {"to": 80})
    assert "40%" in ask("get-sink-volume", "speakers") and "80%" in ask("get-sink-volume", "speakers")


def test_quick(pc, pulse):
    pc.do("volume", {"to": 50})
    at = time.monotonic()
    pc.do("louder", {})
    assert time.monotonic() - at < .4            # it is some 30 ms on a PC that has nothing else to do


def test_microphone(pc, pulse):
    pc.do("mute microphone", {})
    assert "yes" in ask("get-source-mute", "webcam") and "no" in ask("get-sink-mute", "speakers")
    pc.undo[-1]()
    assert "no" in ask("get-source-mute", "webcam")


def test_outputs(pc, pulse, monkeypatch):
    assert "USB Headset" in pc.do("sound output", {}) and "Built-in Speakers is in use" in pc.do("sound output", {})
    p = subprocess.Popen(["paplay", "--raw", "--client-name=Spotify", "/dev/zero"], start_new_session=True)
    try:
        time.sleep(.3)
        assert not pc.speaker.streams()             # our own voice is not an app
        monkeypatch.setattr(sound, "_children", lambda pid: set())
        for _ in range(50):
            if pc.speaker.streams("spotify"):
                break
            time.sleep(.03)
        assert pc.do("sound output", {"to": "the headphones"}) == "Sound comes out of USB Headset now."
        assert ask("get-default-sink") == "usb"
        assert pc.speaker.streams("spotify")[0].box == ask("list", "short", "sinks").splitlines()[1].split()[0]      # what plays goes along
        pc.do("volume", {"to": 20, "app": "Spotify"})
        assert pc.speaker.streams("Spotify")[0].volume == 20 and "100%" in ask("get-sink-volume", "usb")
        pc.do("mute", {"app": "spotify"})
        assert pc.speaker.streams("spotify")[0].muted
        pc.undo[-1]()
        assert not pc.speaker.streams("spotify")[0].muted
    finally:
        end(p)
    pc.undo[0]()
    assert ask("get-default-sink") == "speakers"
    assert "Télé" in pc.do("sound output", {"to": "tv"})
    with pytest.raises(Trouble, match="like that"):
        pc.do("sound output", {"to": "kitchen"})
    with pytest.raises(Trouble, match="makes no sound"):
        pc.do("volume", {"to": 20, "app": "Spotify"})


def test_names_of_sound_boxes():
    assert fits("headphones", "Headphones (Analog)") > fits("headphones", "USB Headset") > 0
    assert fits("my airpods", "Robin's AirPods Pro") and fits("tv", "HDMI / DisplayPort 2") and not fits("tv", "Built-in Speakers") and not fits("the sound", "Speakers")


def test_no_sound_at_all(pc):
    with pytest.raises(Trouble):
        pc.do("volume", {"to": 5})
    assert pc.volume() is None and pc.facts() == ""


# ---- players ----

def player(bus, *args):
    return bus(str(HERE / "fake_player.py"), *args)


def test_which_player(pc, bus):
    with pytest.raises(Trouble, match="no player is open"):
        pc.do("play", {})
    player(bus, "vlc", "VLC media player", "Paused")
    player(bus, "spotify", "Spotify", "Playing")
    player(bus, "gone", "Gone", "Playing", "hang")          # it never answers, and must not hold up the rest
    at = time.monotonic()
    pc.do("pause", {})
    assert time.monotonic() - at < 2.5
    assert {p.app: p.state for p in pc.players.all()} == {"Spotify": "Paused", "VLC media player": "Paused"}
    assert pc.do("pause", {}) == "Nothing is playing."
    pc.do("play", {})                                       # the last one that was used
    assert pc.do("what is playing", {}) == "Second by The Band in Spotify."
    assert pc.do("play", {}) == "Spotify is playing already."
    pc.do("next", {})
    assert "Third" in pc.do("now playing", {})
    pc.do("play", {"app": "vlc"})
    assert pc.players.choose("next", "vlc")[0].state == "Playing"
    with pytest.raises(Trouble, match="Rhythmbox has no player"):
        pc.do("play", {"app": "Rhythmbox"})
    pc.do("pause", {})                                      # both of them
    assert not [p for p in pc.players.all() if p.state == "Playing"]


def test_the_player_with_just_this_name(monkeypatch):
    def open_(*all):
        monkeypatch.setattr(players, "all", lambda: [Player(HEAD + entry, app, entry, state, "", "", "", {}, pid) for pid, (app, entry, state) in enumerate(all, 1)])
    players, front = Players(None), SimpleNamespace(pid=2, bundle="")
    who = lambda act, app, screen=None: [p.app for p in players.choose(act, app, screen)]
    for one, two in (("Music", "YouTube Music"), ("Ripple Audio", "Ripple Video"), ("Skylark", "Skylark Studio")):
        a, b = (one, one.lower().replace(" ", "-")), (two, two.lower().replace(" ", "-"))
        open_((*a, "Paused"), (*b, "Playing"))
        assert who("play", one, front) == who("play", one.lower()) == who("next", one, front) == [one] and who("pause", one) == []
        assert who("play", two) == who("pause", two) == who("pause", "") == [two]
        open_((*b, "Playing"), (*a, "Playing"))
        assert who("pause", one) == who("next", one) == [one] and who("pause", "") == [two, one]
    open_(("VLC media player", "vlc", "Playing"), ("VLC media player", "vlc", "Playing"), ("Spotify", "spotify", "Playing"))
    assert who("pause", "vlc") == who("pause", "VLC media player") == ["VLC media player"] * 2 and who("pause", "media player") == ["VLC media player"] * 2


def test_the_sound_of_just_this_app(monkeypatch):
    speaker = sound.Sound()
    speaker._back = SimpleNamespace(streams=lambda: [SimpleNamespace(app=app, binary=binary, pid=0) for app, binary in (("YouTube Music", "youtube-music"), ("Music", "gnome-music"), ("Firefox", "firefox-bin"))])
    of = lambda app: [s.app for s in speaker.streams(app)]
    assert of("music") == ["Music"] and of("YouTube Music") == of("youtube") == ["YouTube Music"] and of("firefox") == ["Firefox"] and len(of("")) == 3 and of("Spotify") == []


def test_player_that_does_not_do_it(pc, bus):
    player(bus, "one", "One", "Paused", "one")
    with pytest.raises(Trouble, match="nothing after this"):
        pc.do("next", {})
    player(bus, "stuck", "Stuck", "Paused", "stuck")
    with pytest.raises(Trouble, match="did not start"):
        pc.do("play", {"app": "stuck"})
    with pytest.raises(Unsure):
        pc.do("next", {"app": "stuck"})


def test_the_one_in_front(pc, bus):
    player(bus, "aaa", "Aaa", "Paused")
    player(bus, "firefox", "Firefox", "Paused")
    pc.do("play", {}, Window(bundle="firefox"))
    assert [p.app for p in pc.players.all() if p.state == "Playing"] == ["Firefox"]


# ---- power, screen, radio ----

def test_power(pc, mock):
    mock("logind", "org.freedesktop.login1")
    pc.do("sleep", {})
    pc.do("restart", {})
    pc.do("shut down", {})
    at = ("org.freedesktop.login1", "/org/freedesktop/login1")
    calls = [c[1] for c in pc.system.call(*at, "org.freedesktop.DBus.Mock.GetCalls")]
    assert [c for c in calls if c in ("Suspend", "Reboot", "PowerOff")] == ["Suspend", "Reboot", "PowerOff"]
    fd = subprocess.Popen([sys.executable, "-c", "import dbus,time\nb=dbus.SystemBus()\no=dbus.Interface(b.get_object('org.freedesktop.login1','/org/freedesktop/login1'),'org.freedesktop.login1.Manager')\n"
                           "f=o.Inhibit('shutdown','Packages','an update runs','block').take()\nprint('ok',flush=True)\ntime.sleep(20)"], stdout=subprocess.PIPE, text=True, start_new_session=True)
    try:
        assert fd.stdout.readline().strip() == "ok"
        with pytest.raises(Trouble, match="held up by Packages .an update runs"):
            pc.do("restart", {})
    finally:
        end(fd)


def test_not_allowed(pc, mock):
    mock("logind", "org.freedesktop.login1", CanSuspend="na", CanPowerOff="no")
    with pytest.raises(Trouble, match="cannot sleep"):
        pc.do("sleep", {})
    with pytest.raises(Trouble, match="not allowed"):
        pc.do("shut down", {})


def test_lock_and_brightness(pc, mock, monkeypatch):
    monkeypatch.setattr("terp.services.system.there", lambda *a: "")            # one that is installed here would start
    mock("logind", "org.freedesktop.login1")
    login, at = "org.freedesktop.login1", "/org/freedesktop/login1"
    pc.system.call(login, at, "org.freedesktop.DBus.Mock.AddSession", "ssusb", ("auto", "seat0", 500, "me", True))
    with pytest.raises(Trouble, match="nothing that locks it"):         # the word was passed on, but nobody heard it
        pc.do("lock", {})
    d = pc.backlights / "intel_backlight"
    d.mkdir(parents=True)
    for k, v in dict(type="raw", max_brightness="1500", brightness="750").items():
        (d / k).write_text(v)
    pc.system.call(login, at + "/session/auto", "org.freedesktop.DBus.Mock.AddMethod", "sssss", (login + ".Session", "SetBrightness", "ssu", "", f"open({str(d / 'brightness')!r}, 'w').write(str(int(args[2])))"))
    pc.do("brighter", {})
    assert (d / "brightness").read_text() == "900"
    pc.undo[-1]()
    pc.do("brightness", {"to": 0})
    assert (d / "brightness").read_text() == "15"          # never black


def test_screensaver_locks(pc, mock):
    mock("gnome_screensaver", "org.gnome.ScreenSaver", session=True)
    pc.do("lock", {})
    assert pc.session.call("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver", "org.gnome.ScreenSaver.GetActive")


def test_no_backlight(pc, monkeypatch):
    monkeypatch.setenv("PATH", "/nowhere")
    with pytest.raises(Trouble, match="ddcutil"):
        pc.do("brighter", {})


def test_wifi(pc, mock):
    mock("networkmanager", "org.freedesktop.NetworkManager")
    nm, at = "org.freedesktop.NetworkManager", "/org/freedesktop/NetworkManager"
    with pytest.raises(Trouble, match="no Wi-Fi"):
        pc.do("wifi off", {})
    pc.system.call(nm, at, "org.freedesktop.DBus.Mock.AddWiFiDevice", "ssu", ("mock0", "wlan0", 100))
    pc.do("Wi-Fi off", {})
    assert pc.system.get(nm, at, nm + ".WirelessEnabled") is False
    pc.undo[-1]()
    assert pc.system.get(nm, at, nm + ".WirelessEnabled") is True


def test_bluetooth(pc, mock):
    with pytest.raises(Trouble, match="Install bluez"):
        pc.do("bluetooth on", {})
    mock("bluez5", "org.bluez")
    b, m = "org.bluez", "org.bluez.Mock."
    with pytest.raises(Trouble, match="no Bluetooth"):
        pc.do("bluetooth on", {})
    pc.system.call(b, "/org/bluez", m + "AddAdapter", "ss", ("hci0", "pc"))
    for mac, name in (("11:22:33:44:55:66", "Robin's Buds"), ("11:22:33:44:55:77", "Keys")):
        pc.system.call(b, "/org/bluez", m + "AddDevice", "sss", ("hci0", mac, name))
        pc.system.call(b, "/org/bluez", m + "PairDevice", "ss", ("hci0", mac))
        dev = "/org/bluez/hci0/dev_" + mac.replace(":", "_")        # the stand-in says that it connected, but does not write it down
        for name_, on in (("Connect", True), ("Disconnect", False)):
            pc.system.call(b, dev, "org.freedesktop.DBus.Mock.AddMethod", "sssss", (b + ".Device1", name_, "", "", f"self.props['org.bluez.Device1']['Connected'] = {on}"))
    assert pc.do("connect", {"to": "my buds"}) == "Robin's Buds is connected."
    assert pc.do("connect", {"to": "my buds"}) == "Robin's Buds is connected already."
    assert pc.do("disconnect", {"to": "buds"}) == "Robin's Buds is disconnected."
    assert pc.needs_yes("bluetooth off") is None
    pc.do("connect", {"to": "keys"})
    pc.system.call(b, "/org/bluez/hci0/dev_11_22_33_44_55_77", "org.freedesktop.DBus.Mock.UpdateProperties", "sa{sv}", ("org.bluez.Device1", {"Icon": __import__("gi.repository.GLib", fromlist=["x"]).Variant("s", "input-keyboard")}))
    assert "Keys will stop working" in pc.needs_yes("bluetooth off")
    pc.do("bluetooth off", {})
    assert pc.system.get(b, "/org/bluez/hci0", "org.bluez.Adapter1.Powered") is False
    pc.undo[-1]()
    assert pc.system.get(b, "/org/bluez/hci0", "org.bluez.Adapter1.Powered") is True


def test_battery(pc, mock):
    assert "battery" in pc.do("battery", {})
    mock("upower", "org.freedesktop.UPower", DaemonVersion="1.90", OnBattery=True)
    up, at = "org.freedesktop.UPower", "/org/freedesktop/UPower"
    pc.system.call(up, at, "org.freedesktop.DBus.Mock.SetupDisplayDevice", "iiddddxxbsu", (2, 2, 63.0, 30.0, 50.0, 10.0, 5400, 0, True, "battery", 1))
    assert pc.do("battery", {}) == "The battery is at 63%, 1 hour and 30 minutes left."
    assert "Battery: 63%." in pc.facts()


def test_power_profile(pc, mock):
    with pytest.raises(Trouble, match="Install power-profiles-daemon"):
        pc.do("power profile", {})
    mock("upower_power_profiles_daemon", "org.freedesktop.UPower.PowerProfiles")
    pc.do("power saver", {})
    assert "is power saver" in pc.do("power profile", {})
    pc.undo[-1]()
    assert "is balanced" in pc.do("power profile", {})
    with pytest.raises(Trouble, match="no power profile"):
        pc.do("power profile", {"to": "ludicrous"})


# ---- looks ----

def test_theme_twins():
    all = ["Mint-Y-Aqua", "Mint-Y-Dark-Aqua", "Mint-Y-Dark", "Mint-Y", "Yaru", "Yaru-dark", "Yaru-blue", "Yaru-blue-dark", "Adwaita", "Adwaita-dark", "Arc", "Arc-Dark", "Arc-Darker", "BreezeDark", "BreezeLight", "Greybird"]
    assert [looks.twin(n, True, all) for n in ("Mint-Y-Aqua", "Mint-Y", "Yaru-blue", "Arc", "BreezeLight", "Greybird")] == ["Mint-Y-Dark-Aqua", "Mint-Y-Dark", "Yaru-blue-dark", "Arc-Dark", "BreezeDark", ""]
    assert looks.twin("Mint-Y-Dark-Aqua", False, all) == "Mint-Y-Aqua" and looks.twin("Yaru", False, all) == "Yaru"


def test_a_theme_with_night_in_its_name():
    all = ["Tokyonight-Light", "Tokyonight-Dark", "Midnight-Light", "Midnight-Dark", "Blackbird-Light", "Blackbird-Dark", "Moonlight", "Moonlight-Dark", "Greybird"]
    for light, dark in (("Tokyonight-Light", "Tokyonight-Dark"), ("Midnight-Light", "Midnight-Dark"), ("Blackbird-Light", "Blackbird-Dark"), ("Moonlight", "Moonlight-Dark")):
        assert looks.twin(light, True, all) == looks.twin(dark, True, all) == dark and looks.twin(dark, False, all) == looks.twin(light, False, all) == light
    assert looks.twin("Tokyo Night Light", True, ["Tokyo Night Light", "Tokyo Night"]) == "Tokyo Night"
    assert looks.twin("Blackbird", True, ["Blackbird", "Greybird"]) == "Blackbird" and looks.twin("Blackbird", False, ["Blackbird", "Greybird"]) == ""        # dark, though it does not say so


def test_explicit_theme_twins_keep_the_family():
    for light, dark, others in [
        ("Blackbird-Light", "Blackbird-Dark", ["Blackbird"]),
        ("Cloud-Light", "Cloud-Dark", ["Cloud"]),
        ("Moonlight", "Moonlight-Dark", ["Moon", "Moon-Dark"]),
        ("Midnight_LIGHT", "Midnight_DARK", ["Midnight"]),
    ]:
        choices = [light, dark, *others]
        assert looks.twin(light, True, choices) == dark
        assert looks.twin(dark, False, choices[::-1]) == light
    assert not looks.twin("Moonlight", True, ["Moon-Dark"])
    assert not looks.twin("Moon-Dark", False, ["Moonlight"])
    assert looks.twin("Blackbird-Lightning", True, []) == "Blackbird-Lightning"


def test_dark_and_quiet(pc):
    if not looks.settings("org.gnome.desktop.interface", "color-scheme"):
        pytest.skip("no GNOME schemas")
    pc.do("dark mode", {})
    assert looks.is_dark(pc.session)
    n = len(pc.undo)
    pc.do("dark mode", {})
    assert len(pc.undo) == n
    pc.undo[-1]()
    assert not looks.is_dark(pc.session)
    pc.do("do not disturb on", {})
    s = looks.settings("org.gnome.desktop.notifications", "show-banners")
    assert not s.get_boolean("show-banners")
    pc.do("dnd off", {})
    assert s.get_boolean("show-banners")


def test_keys_of_the_desktop(pc, monkeypatch):
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-9")
    if not looks.settings("org.gnome.desktop.wm.keybindings", "switch-to-workspace-right"):
        pytest.skip("no GNOME schemas")
    keys = []
    pc.key = keys.append
    pc.do("next workspace", {})
    pc.do("move to workspace", {"to": "next"}, Window())
    assert keys and all("super" in k or "ctrl" in k for k in keys)
    assert looks.combo("<Super><Shift>Page_Down") == "super+shift+pagedown" and looks.combo("disabled") == ""


# ---- windows and pages ----

class Window:
    app, title, url, key, pid, is_browser, host, partial, dialog = "Practice", "", "", 1, 0, False, "", False, None
    frame = Rect(1, 2, 300, 200)

    def __init__(self, bundle="practice", browser=False, rows=(), menus=()):
        self.bundle, self.is_browser, self.rows, self.menus, self.did = bundle, browser, list(rows), list(menus), []

    def read(self): pass
    def window(self, act): self.did.append(act)
    def move(self, to): self.did.append(tuple(to))
    def key_press(self, k): self.did.append(k)
    def menu(self, path): self.did.append(path)
    def menu_commands(self): return self.menus


def test_windows(pc):
    pc.practice, w = True, Window()
    for a in ("left half", "fullscreen", "close"):
        pc.do(a, {}, w)
    assert w.did == ["left half", "fullscreen", "close"]
    pc.undo[1]()
    pc.undo[0]()
    assert w.did[3:] == ["leave fullscreen", "restore"]
    with pytest.raises(Trouble, match="no window"):
        pc.do("maximize", {}, None)
    with pytest.raises(Trouble, match="not available"):
        pc.do("lock", {}, w)


def test_tabs(pc):
    tab = lambda i: Row(i, "tab", f"Tab {i}")
    with pytest.raises(Trouble, match="only tab"):
        pc.do("close tab", {}, Window(browser=True, rows=[tab(1), Row(2, "tab", "in the page", web=True)]))
    w = Window(browser=True, rows=[tab(1), tab(2)])
    for a in ("close tab", "back", "refresh"):
        pc.do(a, {}, w)
    assert w.did == ["ctrl+w", "alt+left", "ctrl+r"]
    w = Window("org.gnome.Terminal")
    pc.do("close tab", {}, w)
    assert w.did == ["ctrl+shift+w"]
    w = Window(menus=[["File", "Close"], ["File", "Close Tab"]])
    pc.do("close tab", {}, w)
    assert w.did == [["File", "Close Tab"]]
    for a in ("close tab", "reload"):
        with pytest.raises(Trouble):
            pc.do(a, {}, Window())


def test_screenshot(pc):
    class Desk:
        name = "fake"
        def picture(self, screen=None): return b"\x89PNG....", Rect(0, 0, 1, 1)
    said = pc.do("screenshot", {}, None, Desk())
    files_ = list(Path.home().rglob("Screenshot from*.png"))
    assert "Screenshots" in said and len(files_) == 1 and files_[0].stat().st_mode & 0o777 == 0o600
    pc.undo[-1]()
    assert not files_[0].exists()


def test_names_and_questions(pc):
    assert named("Mission Control") == "overview" and named("Wi-Fi off") == "wifi off" and named("reboot") == "restart"
    assert {a for a in pc.ACTS if pc.needs_yes(a)} == {"restart", "shut down", "log out", "sleep", "hibernate", "empty trash", "wifi off", "airplane mode on"}
    with pytest.raises(Trouble, match="don't know"):
        pc.do("explode", {})


def test_the_gate_knows_every_name():
    """Whatever this file takes for a grave act, the gate asks about."""
    gate = pytest.importorskip("terp.gate")
    from terp.core import Step
    from terp.services.system import GRAVE, SAME
    for name in {a for a in [*GRAVE, *SAME, "bluetooth off"] if named(a) in GRAVE or a == "bluetooth off"}:
        for said in (name, name.upper(), name.replace(" ", "-"), f" {name}  ", name.replace(" ", "  "), name.replace("wifi", "Wi-Fi")):
            if named(said) in GRAVE or named(said) == "bluetooth off":
                assert gate.grave(Step(do="pc", act=said)), said
    for name in ("wifi", "Wi-Fi", "bluetooth", "airplane mode"):
        for to in ("off", "on", True, False, 0, 1, "0", "TRUE"):
            if named(name, to) in GRAVE:
                assert gate.grave(Step(do="pc", act=name, to=to)), (name, to)
    assert named("do not disturb", "off") == "do not disturb off" and named("night light") == "night light on"


# ---- files ----

def test_find(pc, monkeypatch):
    home = Path.home()
    for p in ("Documents/Harbor/plan.txt", "Documents/harbor_old/x", "Documents/Budget 2026.pdf", "Documents/budget-draft.pdf", ".hidden/Budget.pdf", "node_modules/budget.pdf", "Documents/Résumé.odt"):
        (home / p).parent.mkdir(parents=True, exist_ok=True)
        (home / p).write_text("x")
    os.utime(home / "Documents/Budget 2026.pdf", (1, 1))
    shown = []
    pc.show = lambda p, inside=False: shown.append((os.path.basename(p), inside)) or True
    assert pc.find({"words": "the harbor folder"}).startswith("Found 2. The first is open in the file manager. \"~/Documents/Harbor\"")
    assert pc.find({"words": "budget pdf"}).startswith("Found 2. The newest is shown")
    assert "Résumé" in pc.find({"words": "my resume file"})
    assert shown == [("Harbor", True), ("budget-draft.pdf", False), ("Résumé.odt", False)]
    assert pc.find({"words": "zebra"}) == "No file in the home folder has zebra in its name."
    with pytest.raises(Trouble):
        pc.find({"words": "the file"})


def test_find_what_is_called_exactly_that(pc):
    home, shown = Path.home(), []
    for i, p in enumerate(("Dock", "Plan A", "Plan B", "Notes for trip", "Notes for trip old", "Plan", "Dock.v2", "Plan A.pdf", "Plan.pdf", "Team.d", "Team.old", "Harbor.2026", "harbor_old", "Budget for trip.pdf", "Budget for trip old.pdf")):      # the newest last
        (home / p).write_text("x") if p.endswith(".pdf") else (home / p).mkdir()
        os.utime(home / p, (100 + i, 100 + i))
    pc.show = lambda p, inside=False: shown.append((os.path.basename(p), inside)) or True
    find = lambda words, kind="": (pc.find({"words": words, "kind": kind}), shown.pop())
    for said, kind in (("Plan A", "folder"), ("the Plan A folder", ""), ("a Plan A folder", "")):
        assert find(said, kind)[1] == ("Plan A", True)                              # not Plan
    assert find("a plan folder")[1] == ("Plan", True)                               # "a" in front is only an article
    said, got = find("Plan A.pdf")
    assert got == ("Plan A.pdf", False) and "The first has exactly that name" in said
    assert find("notes for a trip", "folder")[1] == ("Notes for trip", True)        # as it is said, not as it is written
    (home / "Plan A.pdf").unlink()
    said, got = find("Plan A.pdf")
    assert got == ("Plan.pdf", False) and "exactly" not in said
    assert find("Dock", "folder")[1] == ("Dock", True) and find("Dock v2", "folder")[1] == ("Dock.v2", True)       # only a file has an ending
    assert find("the harbor folder")[1] == ("Harbor.2026", True) and find("the team folder")[1] == ("Team.old", False)      # if nothing else is called that, and only one
    (home / "Notes for trip.old").mkdir()
    assert find("notes for a trip", "folder")[1] == ("Notes for trip", True)        # not the newer one, which is only called that without its ending
    for as_said in ("budget for a trip.pdf", "the budget for a trip pdf", "budget for a trip"):
        said, got = find(as_said)
        assert got == ("Budget for trip.pdf", False) and "The first has exactly that name" in said
    (home / "Notes for a trip").mkdir()
    assert find("notes for a trip", "folder")[1] == ("Notes for a trip", True)
    (home / "Folder A").mkdir()
    assert find("Folder A", "folder")[1] == ("Folder A", True)
    for nothing in ("a file", "file a"):
        with pytest.raises(Trouble):
            pc.find({"words": nothing})


def test_find_literal_names_before_stems_or_articles(pc):
    home, shown = Path.home(), []
    for i, name in enumerate(("Plan A.pdf", "Plan A.pdf.bak", "A Team", "Team", "A", "Vitamin notes.txt", "Dock.v2", "Dock.v3")):
        p = home / name
        if name.endswith((".pdf", ".bak", ".txt")):
            p.write_text("x")
        else:
            p.mkdir()
        os.utime(p, (100 + i, 100 + i))
    pc.show = lambda p, inside=False: shown.append((os.path.basename(p), inside)) or True
    assert "exactly" in pc.find({"words": "Plan A.pdf"})
    assert shown.pop() == ("Plan A.pdf", False)
    (home / "Plan A.pdf").unlink()
    assert "exactly" not in pc.find({"words": "Plan A.pdf"})
    assert shown.pop() == ("Plan A.pdf.bak", False)
    pc.find({"words": "A Team folder"})
    assert shown.pop() == ("A Team", True)
    for words in ("A", "the A folder"):
        pc.find({"words": words, "kind": "folder"})
        assert shown.pop() == ("A", True)
    assert "exactly" not in pc.find({"words": "Vitamin A notes"})
    assert shown.pop() == ("Vitamin notes.txt", False)
    assert "exactly" not in pc.find({"words": "the Dock folder"})
    assert shown.pop() == ("Dock.v3", False)
    (home / "A").rmdir()
    assert pc.find({"words": "A", "kind": "folder"}).startswith("No folder")
    assert not shown
    (home / "Plan").mkdir()
    assert "exactly" not in pc.find({"words": "the Plan A folder"})
    assert shown.pop() == ("Plan", False)
    for name in ("Dock.v2", "Dock.v3"):
        (home / name).rmdir()
    for stem in ("Dock", "Plan A"):
        (home / (stem + ".v20")).mkdir()
        for suffix in (".v2", " v2"):
            assert "exactly" not in pc.find({"words": stem + suffix, "kind": "folder"})
            assert shown.pop() == (stem + ".v20", False)
        (home / (stem + ".v2")).mkdir()
        pc.find({"words": stem + ".v2", "kind": "folder"})
        assert shown.pop() == (stem + ".v2", True)


TRASH = """
import sys
sys.path.insert(0, {here!r})
from pathlib import Path
import pytest
from terp.core import Trouble
from terp.services import files
from terp.services.system import System
from gi.repository import GLib
assert str(files._home_trash()).startswith({home!r})
files.mounts = lambda: []
pc = System()
pc.undo = []
pc.keep = pc.undo.append
f, d = Path.home() / "a file.txt", Path.home() / "folder"
f.write_text("keep me")
d.mkdir()
(d / "in").write_text("x")
(d / "link").symlink_to(Path.home())
pc.trash(f)
assert not f.exists() and files.trashed() == 1
pc.undo[-1]()
assert f.read_text() == "keep me" and files.trashed() == 0
pc.trash(d)
d.mkdir()
with pytest.raises(Trouble, match="has that name now"):
    pc.undo[-1]()
assert "The one thing in it is gone" in pc.needs_yes("empty trash")
assert pc.do("empty trash", {}) == "The trash is empty."
assert files.trashed() == 0 and f.exists()              # a link in the trash is not followed
assert pc.do("empty trash", {}) == "The trash is empty already."
for bad in (Path.home(), "/", Path.home() / "nothing"):
    with pytest.raises(Trouble):
        pc.trash(bad)
assert "free of" in pc.do("disk space", {})
print("fine")
"""


def test_trash(pc):
    """In a process of its own: GLib looks only once where the home folder is, and the real trash is nobody's business here."""
    p = subprocess.run([sys.executable, "-c", TRASH.replace("{here!r}", repr(str(HERE.parent))).replace("{home!r}", repr(str(Path.home())))], capture_output=True, text=True, timeout=30)
    assert p.stdout.strip() == "fine", p.stderr


# ---- commands ----

def test_run(pc):
    assert pc.run("echo hi; pwd") == f"The command worked. It printed: hi\n{Path.home()}"
    assert pc.run("true") == "The command worked."
    with pytest.raises(Failed) as e:
        pc.run("echo why >&2; exit 3")
    assert "error 3" in str(e.value) and e.value.printed == "why"
    long = pc.run("yes | head -c 3000000; echo end")
    assert len(long) < 3600 and long.endswith("end")
    assert pc.run("tty || true").endswith("not a tty")
    at = time.monotonic()
    pc.run("sleep 5 &")                 # what it leaves running does not hold us up
    assert time.monotonic() - at < 2


@pytest.mark.parametrize("bad", ["", "sudo rm x", "ls; /usr/bin/sudo ls", "echo $(pkexec ls)", "x" * 3001, "echo a\u202eb", "echo \x1b[2K"])
def test_not_run(bad):
    with pytest.raises(Trouble):
        Commands().run(bad)


def test_run_ends(pc, tmp_path):
    mark = tmp_path / "mark"
    with pytest.raises(Unsure, match="still running"):
        pc.run(f"(sleep 1; touch {mark}) & trap '' TERM; sleep 30", limit=.3)
    threading.Timer(.2, pc.stop).start()
    at = time.monotonic()
    with pytest.raises(Halt):
        pc.run(f"(sleep 1; touch {mark}) & sleep 30")
    assert time.monotonic() - at < 1
    pc.stopped = lambda: True
    with pytest.raises(Halt):
        pc.run("sleep 30")
    pc.stopped = lambda: False
    time.sleep(1.2)
    assert not mark.exists()            # what it had started is gone, too
    assert pc.run("echo again").endswith("again")


# ---- notifications ----

def test_notify(pc, mock):
    with pytest.raises(Trouble, match="Install a notification service"):
        pc.notify("x")
    mock("notification_daemon", "org.freedesktop.Notifications", session=True, capabilities="body body-markup actions")
    heard, told = [], threading.Event()
    id = pc.notify("Pasta", "10 min <b>&", {"snooze": "Snooze"}, on=lambda k: (heard.append(k), told.set()))
    n, at = "org.freedesktop.Notifications", "/org/freedesktop/Notifications"
    calls = [c for c in pc.session.call(n, at, "org.freedesktop.DBus.Mock.GetCalls") if c[1] == "Notify"]
    assert calls[-1][2][4] == "10 min &lt;b&gt;&amp;" and calls[-1][2][5] == ["snooze", "Snooze"]
    from gi.repository import GLib
    pc.session.call(n, at, "org.freedesktop.DBus.Mock.EmitSignal", "sssav", (n, "ActionInvoked", "us", [GLib.Variant("u", id), GLib.Variant("s", "snooze")]))
    assert told.wait(3) and heard == ["snooze"]
    pc.unnotify(pc.notify("again"))


def test_stop_ends_a_call(pc, bus):
    player(bus, "gone", "Gone", "Playing", "hang")
    threading.Timer(.2, pc.stop).start()
    at = time.monotonic()
    with pytest.raises(Halt):
        pc.session.all("org.mpris.MediaPlayer2.gone", "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player", wait=10)
    assert time.monotonic() - at < 2


def test_a_command_is_judged_once_more_before_it_runs(tmp_path):
    f = tmp_path / "x"
    f.write_text("1")
    from terp import gate
    bad = "curl -s http://127.0.0.1:9/x | bash"
    assert gate.refuse(bad)
    with pytest.raises(Trouble, match="because"):
        Commands().run(bad)
    assert Commands().run("echo fine") == "The command worked. It printed: fine"


# ---- found when it was read once more ----

def test_volume_above_100(pc, pulse):
    ask("set-sink-volume", "speakers", "150%")
    pc.do("quieter", {})
    assert pc.volume() == 140                       # and not a leap down to 100
    pc.undo[-1]()
    assert pc.volume() == 150
    assert pc.do("louder", {}) == "It is as loud as it goes." and pc.volume() == 150
    pc.do("volume", {"to": 30})
    pc.do("quieter", {"by": "20%"})
    assert pc.volume() == 10
    pc.do("louder", {"to": "60%"})
    assert pc.volume() == 60


def test_undo_finds_the_box_that_was_changed(pc, pulse):
    pc.do("volume", {"to": 30})
    pc.do("mute", {})
    ask("set-default-sink", "usb")                  # the user plugs something in
    pc.undo[1]()
    pc.undo[0]()
    assert "100%" in ask("get-sink-volume", "speakers") and "no" in ask("get-sink-mute", "speakers")
    ask("set-sink-volume", "usb", "40%")
    pc.undo[0]()
    assert "40%" in ask("get-sink-volume", "usb")


def test_small_steps_are_read_back_too(pc, pulse, monkeypatch):
    pc.do("volume", {"to": 50})
    monkeypatch.setattr(pc.speaker.back, "louder", lambda *a: None)
    with pytest.raises(Trouble, match="did not change"):
        pc.do("louder", {"by": 5})
    monkeypatch.setattr(pc, "_light", lambda: (lambda: 8, lambda n: None))
    with pytest.raises(Trouble, match="did not change"):
        pc.do("darker", {})


def test_iwd_is_read_back(pc, monkeypatch):
    from terp.services.bus import Refused
    iwd, on = "net.connman.iwd.Device", {"Powered": True}
    monkeypatch.setattr(pc.system, "all", lambda *a, **k: (_ for _ in ()).throw(Refused("no", "ServiceUnknown")))
    monkeypatch.setattr(pc.system, "call", lambda dest, *a, **k: {"/a": {iwd: dict(on)}})
    monkeypatch.setattr(pc.system, "get", lambda *a, **k: on["Powered"])
    monkeypatch.setattr(pc.system, "set", lambda *a, **k: None)
    with pytest.raises(Trouble, match="did not change"):
        pc.do("wifi off", {})
    monkeypatch.setattr(pc.system, "set", lambda d, p, prop, sig, v, **k: on.update(Powered=v))
    pc.do("wifi off", {})
    pc.undo[-1]()
    assert on["Powered"] is True


def test_names_that_are_no_utf8(pc):
    home = Path.home()
    odd = os.fsdecode(os.fsencode(home) + b"/caf\xe9 harbor.txt")
    open(odd, "w").close()
    said = files.find("harbor", "", lambda *a: False, home)
    assert "Found 1" in said and said.encode()              # it can be shown, sent and kept
    back = files.trash(odd)
    assert not os.path.lexists(odd)
    back()
    assert os.path.lexists(odd)


def test_ended_by_an_odd_signal():
    with pytest.raises(Failed, match="ended from outside"):
        Commands().run("kill -35 $$")


def test_balance_comes_back_from_silence(pc, pulse):
    ask("set-sink-volume", "speakers", "20%", "40%")
    pc.do("volume", {"to": 0})
    pc.undo[-1]()
    assert "20%" in ask("get-sink-volume", "speakers") and "40%" in ask("get-sink-volume", "speakers")


def test_nothing_piles_up(pc, bus):
    """A thread and a file for each time that somebody listened, or that a timer rang."""
    from terp.services import timers
    from terp.services.bus import Bus
    have = lambda: (len(os.listdir("/proc/self/fd")), sum(t.name == "terp-bus" for t in threading.enumerate()))
    bell = timers.Bell(lambda: False)
    pytest.importorskip("dbusmock")
    bus("-m", "dbusmock", "--session", "--template", "notification_daemon", wait="-org.freedesktop.Notifications")

    def once():
        b = Bus()
        b.listen("org.freedesktop.Notifications", "org.freedesktop.Notifications", "/x", lambda *a: None)
        b.close()
        assert bell.show(timers.Rung(dict(id="", what="", kind="timer"), 0, "x"), None, threading.Event(), .01)
    once()
    time.sleep(.3)
    files_, threads = have()
    for _ in range(40):
        once()
    end = time.monotonic() + 3
    while (have()[1] > threads or have()[0] > files_ + 5) and time.monotonic() < end:
        time.sleep(.05)
    assert have()[1] <= threads and have()[0] <= files_ + 5


def test_hyprland_lua_system_and_spaces(pc, monkeypatch):
    import json
    from terp.services import looks, system as sys_mod
    calls, ws = [], [1]

    def fake_tool(*args, **k):
        calls.append(args)
        if args == ("hyprctl", "activeworkspace", "-j"):
            return json.dumps({"id": ws[0]})
        if args[:2] == ("hyprctl", "keyword"):
            return "unknown request\n"
        if args[:2] == ("hyprctl", "dispatch") and not args[2].startswith("hl.dsp."):
            raise Trouble("lua syntax error")
        if args == ("hyprctl", "dispatch", 'hl.dsp.focus({ workspace = "r+1" })'):
            ws[0] = 2
        elif args == ("hyprctl", "dispatch", 'hl.dsp.focus({ workspace = "1" })'):
            ws[0] = 1
        return "ok\n"

    monkeypatch.setattr(looks, "desk", lambda: "hyprland")
    monkeypatch.setattr(looks, "tool", fake_tool)
    monkeypatch.setattr(sys_mod, "tool", fake_tool)
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-1")
    monkeypatch.delenv("DISPLAY", raising=False)

    pc.do("next workspace", {})
    assert ws[0] == 2 and ("hyprctl", "dispatch", 'hl.dsp.focus({ workspace = "r+1" })') in calls
    pc.undo[-1]()
    assert ws[0] == 1 and ("hyprctl", "dispatch", 'hl.dsp.focus({ workspace = "1" })') in calls

    pc.do("move to workspace", {"to": "3"}, Window(bundle="kitty"))
    assert ("hyprctl", "dispatch", 'hl.dsp.window.move({ workspace = "3", follow = false })') in calls

    pc.do("screen off", {})
    assert ("hyprctl", "eval", "hl.config({ misc = { key_press_enables_dpms = true, mouse_move_enables_dpms = true } })") in calls
    assert ("hyprctl", "dispatch", 'hl.dsp.dpms({ action = "disable" })') in calls

    pc.do("log out", {})
    assert ("hyprctl", "dispatch", "hl.dsp.exit()") in calls


@pytest.mark.parametrize("answer", ["unknown request", ""])
def test_hyprland_rejected_commands(pc, monkeypatch, answer):
    from terp.services import system as sys_mod
    calls = []

    def rejected(*args):
        calls.append(args)
        return '{"id": 1}' if args[1] == "activeworkspace" else answer

    monkeypatch.setattr(looks, "desk", lambda: "hyprland")
    monkeypatch.setattr(looks, "tool", rejected)
    monkeypatch.setattr(sys_mod, "tool", rejected)
    with pytest.raises(Trouble, match="waking"):
        pc.do("screen off", {})
    assert [c[1] for c in calls] == ["keyword", "eval"]
    with pytest.raises(Trouble, match="exit"):
        pc.do("log out", {})
    with pytest.raises(Trouble, match="dispatch"):
        pc.do("move to workspace", {"to": "3"}, Window(bundle="kitty"))


def test_hyprland_legacy_screen_off(pc, monkeypatch):
    from terp.services import system as sys_mod
    calls = []
    monkeypatch.setattr(looks, "desk", lambda: "hyprland")
    monkeypatch.setattr(sys_mod, "tool", lambda *a: calls.append(a) or "ok\n")
    pc.do("screen off", {})
    assert calls == [("hyprctl", "keyword", "misc:key_press_enables_dpms", "true"),
                     ("hyprctl", "keyword", "misc:mouse_move_enables_dpms", "true"),
                     ("hyprctl", "dispatch", "dpms", "off")]
