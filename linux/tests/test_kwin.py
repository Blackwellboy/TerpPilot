"""KWin without KWin: a script that answers from memory stands in for it. The real one: lab/kwin_live.py."""
from __future__ import annotations

import json
import shutil
import struct
import subprocess
import threading

import pytest

from terp.core import Rect, Trouble, Unsure
from terp.desktops import kwin
from terp.desktops.kwin import KWin, desktop_entry, qt_key, reported, shot


def window(id: str, **more) -> dict:
    return {"id": id, "title": id, "klass": id, "name": id, "file": "", "pid": 7, "frame": [0, 0, 100, 80], "inner": [0, 20, 100, 60], "min": False, "active": False, "fullscreen": False, "max": False, "here": True, "skip": False,
            "over": "", "modal": False, "x": False, **more}


def make(windows: list[dict], screens=(("A", [0, 0, 1000, 800], 1.0),), scaled=True) -> KWin:
    k = object.__new__(KWin)
    k.version, k._names, k._plan, k._scaled, k.asked = 6, {}, (0.0, None), scaled, []

    def ask(do, wait=2.0, **more):
        k.asked.append((do, more))
        if do == "list":
            return [dict(w) for w in windows]
        if do == "screens":
            return [list(s) for s in screens]
        w = next((w for w in windows if w["id"] == more["id"]), None)
        if w is None:
            raise Trouble(kwin.CANNOT["gone"])
        if do == "one":
            return dict(w)
        if do == "close":
            windows.remove(w)
        elif do == "move":
            w["frame"] = more["to"]
        elif do == "minimize":
            w["min"] = True
        return None
    k._ask = ask
    return k


def test_order_and_own_windows():
    k = make([window("top"), window("small", min=True), window("elsewhere", here=False), window("TerpPilot"), window("hidden", skip=True), window("busy", active=True), window("low")])
    assert [(w.number, w.title, w.current) for w in k.windows()] == [(1, "busy", True), (2, "top", False), (3, "low", False), (4, "elsewhere", False), (5, "small", False)]


def test_names():
    w = make([window("Kate — notes.txt", file="org.kde.kate.desktop", klass="kate")]).windows()[0]
    assert (w.bundle, w.app) == ("org.kde.kate", "Kate")
    assert make([window("x", klass="Navigator Firefox", file="/usr/share/applications/firefox.desktop")]).windows()[0].bundle == "firefox"


def test_real_pixels():
    k = make([window("a", frame=[100, 50, 200, 100], inner=[100, 70, 200, 80])], screens=[("A", [0, 0, 1000, 800], 1.5)])
    w = k.windows()[0]
    assert w.frame == Rect(150, 75, 300, 150) and w.surface == Rect(150, 105, 300, 120) and w.scale == 1.5
    assert k.screens() == [("A", Rect(0, 0, 1500, 1200), 1.5)]
    k.move("a", Rect(300, 150, 600, 300))
    assert ("move", {"id": "a", "to": [200, 100, 400, 200]}) in k.asked
    assert make([], screens=[("A", [0, 0, 1000, 800], 1.5)], scaled=False).screens()[0][1:] == (Rect(0, 0, 1000, 800), 1.0)       # X11


def test_acts():
    k = make([window("a"), window("stuck")])
    k.act("a", "Minimize")
    k.act("a", "close")
    with pytest.raises(Trouble, match="not there any more"):
        k.act("a", "maximize")
    with pytest.raises(Trouble, match="cannot"):
        k.act("stuck", "constructor")
    with pytest.raises(Trouble):
        k.move("stuck", Rect(0, 0, 0, 10))


def test_close_that_does_nothing(monkeypatch):
    k = make([window("a")])
    ask = k._ask
    k._ask = lambda do, **m: None if do == "close" else ask(do, **m)
    clock = iter(range(1000))
    monkeypatch.setattr(kwin.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(kwin.time, "sleep", lambda s: None)
    with pytest.raises(Unsure):
        k.act("a", "close")


def test_picture_of_two_scales():
    k = make([], screens=[("A", [0, 0, 4, 2], 1.0), ("B", [4, 0, 4, 2], 2.0)])
    from terp.desktops.wayland import Shot

    def take(method, sig, *args, more=None):
        assert method == "CaptureScreen"
        return Shot(4, 2, bytes([10]) * 24) if args[0] == "A" else Shot(8, 4, bytes([20]) * 96)
    k._shot = take
    png = k.picture()
    whole = k._layout().whole
    assert struct.unpack(">II", png[16:24]) == (whole.w, whole.h) == (16, 4)
    with pytest.raises(Trouble):
        k.picture(Rect(500, 0, 5, 5))


def test_colours():
    blue_first = bytes([1, 2, 3, 255, 4, 5, 6, 255, 0, 0, 0, 0])            # two pixels and four bytes of nothing
    assert bytes(shot(blue_first, 2, 1, 12, 6).rgb) == bytes([3, 2, 1, 6, 5, 4])
    assert bytes(shot(blue_first, 2, 1, 12, 17).rgb) == bytes([1, 2, 3, 4, 5, 6])
    with pytest.raises(Trouble):
        shot(blue_first, 2, 1, 12, 3)


def test_report_of_plasma_5():
    text = "Screens\n=======\nNumber of Screens: 2\n\nScreen 0:\n---------\nName: eDP-1\nEnabled: 1\nGeometry: 0,0,1280x800\nScale: 1.5\nRefresh Rate: 60000\n\nScreen 1:\n---------\nName: DP-2\nGeometry: -1920,0,1920x1080\nScale: 1\n\nCompositing\n"
    assert reported(text) == {str(Rect(0, 0, 1280, 800)): ("eDP-1", 1.5), str(Rect(-1920, 0, 1920, 1080)): ("DP-2", 1.0)}
    assert reported("") == {}


def test_qt_keys():
    assert qt_key("ctrl+alt+l") == 0x0C00004C
    assert qt_key("super+alt+space") == 0x18000020
    assert qt_key("f9") == 0x01000038
    assert qt_key("ctrl+shift+f9") == 0x07000038
    for no in ("a", "enter", "escape"):
        with pytest.raises(Trouble):
            qt_key(no)


def test_desktop_entry():
    t = desktop_entry("/home" "/a b/venv/bin/python")
    assert 'Exec="/home' '/a b/venv/bin/python" -m terp\n' in t and "X-KDE-DBUS-Restricted-Interfaces=org.kde.KWin.ScreenShot2\n" in t and "X-KDE-Wayland-Interfaces=org_kde_kwin_fake_input\n" in t
    for no in ('/x"y', "/x\ny", "/$x"):
        with pytest.raises(Trouble):
            desktop_entry(no)


NODE = shutil.which("node")


@pytest.mark.skipif(not NODE, reason="node is not here")
@pytest.mark.parametrize("six", [False, True])
def test_script(six):
    """The script itself, in both kinds of KWin, with everything around it made up."""
    fake = """
    const six = %s, sent = []; let answer;
    const mk = (n, more) => Object.assign({internalId: "{" + n + "}", caption: n, resourceClass: n, resourceName: n, desktopFileName: n, pid: 1, frameGeometry: {x: 10, y: 10, width: 50, height: 40}, bufferGeometry: {x: 10, y: 15, width: 50, height: 35},
        minimized: false, fullScreen: false, managed: true, activities: [], onAllDesktops: true, minimizable: true, maximizable: true, closeable: true, resizeable: true, moveable: true, fullScreenable: true, transientFor: null,
        setMaximize(v, h) { if (v) this.frameGeometry = {x: 0, y: 0, width: 200, height: 100}; }, closeWindow() { this.deleted = true; }}, more);
    const l = [mk("low", {stackingOrder: 1}), mk("panel", {stackingOrder: 3, specialWindow: true}), mk("top", {stackingOrder: 2})];
    const KWin = {MaximizeArea: 2, ScreenArea: 7};
    const workspace = {currentActivity: "", currentDesktop: 1, clientArea: () => ({x: 0, y: 0, width: 200, height: 100}), numScreens: 1};
    if (six) Object.assign(workspace, {windowList: () => l, stackingOrder: l, activeWindow: l[2], screens: [{name: "A", geometry: {x: 0, y: 0, width: 200, height: 100}, devicePixelRatio: 2}]});
    else Object.assign(workspace, {clientList: () => [l[2], l[0], l[1]], activeClient: l[2]});
    if (six) l.splice(1, 2, l[2], l[1]);
    function callDBus(bus, path, face, method, said, back) { sent.push(said); answer = back; }
    """ % json.dumps(six)
    tasks = [{"n": 1, "do": "list"}, {"n": 2, "do": "half", "id": "{low}", "left": True}, {"n": 3, "do": "one", "id": "{low}"}, {"n": 4, "do": "restore", "id": "{low}"}, {"n": 5, "do": "one", "id": "{low}"},
             {"n": 6, "do": "activate", "id": "{low}"}, {"n": 7, "do": "one", "id": "{low}"}, {"n": 8, "do": "one", "id": "{nobody}"}, {"n": 9, "do": "nonsense"}, {"n": 10, "do": "screens"}, {"n": 11, "do": "maximize", "id": "{top}"}, {"n": 12, "do": "one", "id": "{top}"}]
    end = "".join(f"answer({json.dumps(json.dumps(t))});" for t in tasks) + 'answer(""); console.log(JSON.stringify(sent));'
    out = subprocess.run([NODE, "-"], input=fake + kwin.SCRIPT.strip() + "\n" + end, capture_output=True, text=True, timeout=20)
    hello, *got, idle = [json.loads(x) if x else x for x in json.loads(out.stdout or out.stderr)]
    r = {g["n"]: g for g in got}
    assert hello == {"hello": 6 if six else 5} and idle == ""
    assert [w["title"] for w in r[1]["ok"]] == ["top", "low"] and r[1]["ok"][0]["active"]
    assert r[2]["ok"] == r[3]["ok"]["frame"] == [0, 0, 100, 100]
    assert r[5]["ok"]["frame"] == [10, 10, 50, 40] and r[7]["ok"]["active"]
    assert r[8]["no"] == "gone" and "no" in r[9]
    assert r[10]["ok"] == ([["A", [0, 0, 200, 100], 2]] if six else [["", [0, 0, 200, 100], 0]])
    assert r[12]["ok"]["max"]


def test_hotkeys_repeat_and_strangers():
    heard = []
    k = object.__new__(kwin.KdeHotkeys)
    k.on, k.bound, k._down = lambda n, d: heard.append((n, d)), {"talk": "ctrl+alt+l"}, set()

    class Args(tuple):
        def unpack(self):
            return self
    for part, name, what in (("kwin", "talk", "Pressed"), ("terppilot", "other", "Pressed"), ("terppilot", "talk", "Pressed"), ("terppilot", "talk", "Pressed"), ("terppilot", "talk", "Released"), ("terppilot", "talk", "Released")):
        k._heard(None, "", "", "", "globalShortcut" + what, Args((part, name, 1)))
    assert heard == [("talk", True), ("talk", False)]
    assert threading.active_count() < 50
