import json
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("gi")
pytest.importorskip("dbus")
if not shutil.which("dbus-daemon"):
    pytest.skip("no dbus-daemon", allow_module_level=True)
from terp.core import Halt, Trouble  # noqa: E402
from terp.hands import portal  # noqa: E402
from terp.hands.keymap import Keymap  # noqa: E402


class Mock:
    def __call__(self, method, *args):
        kinds = "(" + "s" * len(args) + ")"
        return portal.Bus.get().call("org.terp.Mock", method, kinds, args)

    def calls(self):
        return json.loads(self("Calls")[0])


@pytest.fixture
def mock(tmp_path, monkeypatch):
    bus = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--print-address"], stdout=subprocess.PIPE, text=True)
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", bus.stdout.readline().strip())
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path))
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.setattr(Keymap, "now", classmethod(lambda cls: Keymap.named("us")))
    monkeypatch.setattr(portal.Bus, "_one", None)
    p = subprocess.Popen([sys.executable, str(Path(__file__).with_name("mock_portal.py"))], stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "ready"
    yield Mock()
    if portal.Bus._one:
        portal.Bus._one.con.close_sync(None)
    for x in (p, bus):
        x.terminate()
        x.wait(5)


def names(calls):
    return [c[0] for c in calls]


def test_asked_once(mock):
    assert portal.PortalHands.here()
    h = portal.PortalHands()
    assert "CreateSession" not in names(mock.calls())       # nothing is asked before something is needed
    h.key("ctrl+s")
    c = mock.calls()
    assert ["Start", "asked"] in c
    assert [x[1:] for x in c if x[0] in ("Keysym", "Keycode")][2:] == [[29, 1], [0x73, 1], [0x73, 0], [29, 0]]
    assert portal.PortalHands._file().stat().st_mode & 0o777 == 0o600
    h.key("enter")
    assert names(mock.calls()) == ["Keysym", "Keysym"]
    h.close()
    assert "Session.Close" in names(mock.calls())
    h = portal.PortalHands()
    h.type("aB?")
    c = mock.calls()
    assert ["Start", "silent"] in c and [x[1] for x in c if x[0] == "Keysym" and x[2]] == [0x61, 0x42, 0x3f]
    mock("End")                                             # the desktop ends it: the next key opens a new one
    time.sleep(.1)
    h.key("a")
    assert ["Start", "silent"] in mock.calls()
    portal.PortalHands.forget()
    h.close()
    h.key("a")
    assert ["Start", "asked"] in mock.calls()
    h.close()


def test_mouse(mock):
    mock("Set", "streams", "2")
    h = portal.PortalHands()
    h.click(2000, 50)
    c = [x for x in mock.calls() if x[0] in ("Motion", "Button")]
    assert c == [["Motion", 41, 78.0, 49.0], ["Motion", 41, 80.0, 50.0], ["Button", 0x110, 1], ["Button", 0x110, 0]]
    h.click(10, 10, "double")
    assert [x[2] for x in mock.calls() if x[0] == "Button"] == [1, 0, 1, 0]
    h.wheel(5, 5, "down", 2)
    h.wheel(None, None, "left", 1)
    assert [x[1:] for x in mock.calls() if x[0] == "Axis"] == [[0, 1], [0, 1], [1, -1]]
    h.drag([(0, 0), (100, 100)], .15)
    c = mock.calls()
    assert c[0] == ["Motion", 40, 0.0, 0.0] and c[-1] == ["Button", 0x110, 0] and ["Motion", 40, 100.0, 100.0] in c
    with pytest.raises(Trouble, match="not shared"):
        h.click(9000, 10)
    h.close()


def test_lets_go_on_stop(mock):
    h = portal.PortalHands()
    h.key("a")
    mock.calls()
    end = time.monotonic() + .2

    def check():
        if time.monotonic() > end:
            raise Halt()
    h.check = check
    with pytest.raises(Halt):
        h.hold("shift + w", 5)
    down = {}
    for x in mock.calls():
        down[x[1]] = x[2]
    assert len(down) == 2 and not any(down.values())
    h.check = lambda: None
    h.close()


def test_no(mock):
    mock("Set", "answer", "1")
    h = portal.PortalHands()
    with pytest.raises(portal.Refused, match="you said no"):
        h.key("a")
    mock.calls()
    with pytest.raises(portal.Refused):                     # not a second question right behind the first
        h.key("a")
    assert mock.calls() == []
    mock("Set", "answer", "0")
    h.ask()
    h.key("a")
    h.close()


def test_stop_while_asking(mock):
    mock("Set", "answer", "never")
    h = portal.PortalHands()
    stop = threading.Event()
    threading.Timer(.4, stop.set).start()

    def check():
        if stop.is_set():
            raise Halt()
    h.check = check
    with pytest.raises(Halt):
        h.key("a")
    assert {"Request.Close", "Session.Close"} <= set(names(mock.calls()))


def test_no_screen_shared(mock):
    mock("Set", "streams", "0")
    h = portal.PortalHands()
    h.key("a")
    with pytest.raises(Trouble, match="no screen was shared"):
        h.click(1, 1)
    h.close()


def test_screen_only(mock):
    mock("Set", "devices", "0")
    with pytest.raises(Trouble, match="Allow Remote Interaction"):
        portal.PortalHands().key("a")
    assert not portal.PortalHands()._token()


def test_missing(mock):
    mock("Set", "faces", "Screenshot")
    assert not portal.PortalHands.here() and not portal.PortalShortcuts.here()
    with pytest.raises(Trouble, match="no portal"):
        portal.PortalHands().key("a")


def test_no_bus(monkeypatch):
    monkeypatch.setattr(portal.Bus, "_one", None)
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/nowhere")
    assert not portal.PortalHands.here()


def test_shortcuts(mock):
    got = []
    s = portal.PortalShortcuts({"talk": ("Talk to TerpPilot", "ctrl+alt+l", got.append), "stop": ("Stop", "super+escape", lambda down: None)})
    assert s.start() == {"talk": "Press CTRL+ALT+l", "stop": "Press LOGO+Escape"}
    mock("Fire", "talk")
    end = time.monotonic() + 2
    while len(got) < 2 and time.monotonic() < end:
        time.sleep(.01)
    assert sorted(got) == [False, True]
    s.close()
    mock("Set", "answer", "1")
    with pytest.raises(portal.Refused):
        s.start()


def test_picture(mock):
    assert portal.portal_picture().startswith(b"\x89PNG")
    mock("Set", "answer", "1")
    with pytest.raises(portal.Refused, match="picture"):
        portal.portal_picture()


def test_trigger():
    assert portal.trigger("ctrl+shift+page up") == "CTRL+SHIFT+Prior"
    assert portal.trigger("super+space") == "LOGO+space"


def test_places(monkeypatch):
    from terp.core import Rect
    monkeypatch.setattr(portal, "ask_wayland", lambda: (b"", [(Rect(0, 0, 100, 50), 1.0), (Rect(100, 0, 100, 50), 1.0)]))
    f = portal.PortalHands._places
    assert f([(1, {"size": (100, 50)}), (2, {"size": (100, 50)})]) == [(1, (0, 0, 100, 50)), (2, (100, 0, 100, 50))]
    assert f([(1, {"size": (9, 9), "position": (-9, 0)})]) == [(1, (-9, 0, 9, 9))] and f([(3, {})]) == [(3, None)]


def test_a_bus_that_says_nothing(tmp_path, monkeypatch):
    import socket
    s = socket.socket(socket.AF_UNIX)
    s.bind(str(tmp_path / "bus"))
    s.listen(5)
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", f"unix:path={tmp_path / 'bus'}")
    monkeypatch.setattr(portal.Bus, "_one", None)
    out = []

    def go():
        try:
            portal.Bus.get()
        except Trouble as e:
            out.append(str(e))
    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(8)
    s.close()
    assert out and "D-Bus" in out[0]


def test_a_new_line_ends_the_thread_of_the_old_one(mock):
    old = portal.Bus.get()
    old.con.close_sync(None)
    new = portal.Bus.get()
    assert new is not old
    end = time.monotonic() + 3
    while old.loop.is_running() and time.monotonic() < end:
        time.sleep(.02)
    assert not old.loop.is_running() and new.loop.is_running()


def test_plasma_layout_on_a_bus_that_says_nothing(tmp_path, monkeypatch):
    import socket
    from terp.hands import kwin
    s = socket.socket(socket.AF_UNIX)
    s.bind(str(tmp_path / "bus"))
    s.listen(5)
    # in a process of its own, because GLib keeps one connection for all of them
    code = "import sys; sys.path.insert(0, sys.argv[1]); from terp.hands import kwin; print(kwin._layout())"
    root = str(Path(kwin.__file__).resolve().parents[2])
    try:
        out = subprocess.run([sys.executable, "-c", code, root], capture_output=True, text=True, timeout=8, env={"PATH": "/usr/bin:/bin", "DBUS_SESSION_BUS_ADDRESS": f"unix:path={tmp_path / 'bus'}"}).stdout
    finally:
        s.close()
    assert out.strip() == "0"
