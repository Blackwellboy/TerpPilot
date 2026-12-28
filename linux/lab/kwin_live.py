"""KWin for real, on a screen in memory: windows, pictures, keys and hotkeys, with KCalc, Kate, a GTK window and an X11 program.

    /usr/bin/python3.12 linux/lab/kwin_live.py [part ...]        parts: windows, scaled, strict, x11. Without one: all of them
    LAB_OUT=folder keeps the pictures. Needs kwin-wayland, kcalc, kate; kwin-x11 and xvfb for x11. Touches nothing of the real desktop.
"""
from __future__ import annotations

import os
import shutil
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent.parent))
OUT = Path(os.environ.get("LAB_OUT") or os.environ.get("TERPPILOT_HOME") or "/tmp")
GTK = """
import gi, sys
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk
w = Gtk.Window(title=sys.argv[1]); w.set_default_size(420, 260)
v = Gtk.TextView(); w.add(v)
v.get_buffer().connect("changed", lambda b: open(sys.argv[2], "w").write(b.get_text(*b.get_bounds(), True)))
v.connect("button-press-event", lambda _, e: open(sys.argv[2] + ".click", "a").write(f"{e.button} {e.type.value_nick} {int(e.x_root)} {int(e.y_root)}\\n") and False)
v.connect("scroll-event", lambda _, e: open(sys.argv[2] + ".wheel", "a").write("x") and False)
if len(sys.argv) > 3: w.connect("delete-event", lambda *_: (Gtk.MessageDialog(transient_for=w, modal=True, text="Save it?", buttons=Gtk.ButtonsType.YES_NO).show(), True)[1])
w.connect("destroy", Gtk.main_quit); w.show_all(); Gtk.main()
"""
bad, started = [], []


def check(name: str, ok: object, more: object = "") -> None:
    print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if more != "" else ""), flush=True)
    if not ok:
        bad.append(name)


def fails(do, *a) -> str:
    from terp.core import Trouble, Unsure
    try:
        do(*a)
    except (Trouble, Unsure) as e:
        return str(e)
    return ""


def start(*cmd: str, **env: str) -> subprocess.Popen:
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, **env})
    started.append(p)
    return p


def gtk(title: str, file: Path, *more: str, **env: str) -> subprocess.Popen:
    return start(sys.executable, "-c", GTK, title, str(file), *more, **env)


def until(true, wait: float = 12):
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if v := true():
            return v
        time.sleep(.05)
    return None


def named(k, title: str):
    return next((w for w in k.windows() if title.lower() in w.title.lower()), None)


def read(p: Path) -> str:
    return p.read_text() if p.exists() else ""


def ms(do, times: int = 50) -> tuple[float, float]:
    took = []
    for _ in range(times):
        t = time.perf_counter()
        do()
        took.append((time.perf_counter() - t) * 1000)
    took.sort()
    return round(took[len(took) // 2], 2), round(took[-1], 2)


def pictures(k, frame, g, h, size) -> None:
    from terp.core import Rect
    t = time.perf_counter()
    all_png = k.picture()
    check("picture of everything", size(all_png) == (2560, 800), f"{(time.perf_counter() - t) * 1000:.0f} ms")
    (OUT / "kwin-all.png").write_bytes(all_png)
    t = time.perf_counter()
    one = k.picture(frame())
    check("picture of one place", size(one) == (500, 400), f"{(time.perf_counter() - t) * 1000:.0f} ms")
    check("picture over both screens", size(k.picture(Rect(1200, 0, 200, 100))) == (200, 100))
    check("picture of nothing", fails(k.picture, Rect(9000, 0, 10, 10)))
    k.activate(h)
    alone = k.window_picture(g)
    check("one window alone", size(alone)[0] >= 500, size(alone))
    (OUT / "kwin-window.png").write_bytes(alone)


def snap(name: str, k, area=None) -> None:
    try:
        (OUT / name).write_bytes(k.picture(area))
    except Exception as e:
        print("      no picture:", e)


def windows() -> None:
    from terp.core import Rect
    from terp.desktops.kwin import KWin, KdeHotkeys
    from terp.hands.kwin import FakeInputHands
    home = Path(os.environ["HOME"])
    check("here", KWin.here())
    t = time.perf_counter()
    k = KWin()
    check("starts quickly", time.perf_counter() - t < 1, f"{(time.perf_counter() - t) * 1000:.0f} ms, Plasma {k.version}")
    check("no windows yet", k.windows() == [])
    text = home / "gtk.txt"
    start("kcalc")
    until(lambda: named(k, "kcalc"))
    start("kate", "-n")
    until(lambda: named(k, "kate"))
    gtk("Terp GTK", text)
    until(lambda: named(k, "terp gtk"))
    gtk("Terp X", home / "x.txt", GDK_BACKEND="x11")
    until(lambda: named(k, "terp x"))
    time.sleep(1)
    all_ = k.windows()
    for w in all_:
        print("     ", w, w.surface)
    check("four windows, numbered, one in front", len(all_) == 4 and [w.number for w in all_] == [1, 2, 3, 4] and [w.current for w in all_] == [True, False, False, False])
    check("pids", {p.pid for p in started if p.args[0] != "kate"} <= {w.pid for w in all_})       # Kate goes on in a process of its own
    check("which are X11 programs", [w.title for w in all_ if w.x11 and "Terp" in w.title] == ["Terp X"])
    check("a listing under 30 ms", (m := ms(k.windows))[0] < 30, f"median {m[0]} ms, longest {m[1]} ms")
    h = named(k, "kcalc").handle
    k.activate(h)
    check("activate", k.windows()[0].handle == h)
    check("activate, how fast", (m := ms(lambda: (k.activate(all_[0].handle), k.activate(h)), 10))[0] < 400, f"two take {m[0]} ms")
    g = named(k, "terp gtk").handle
    was = named(k, "terp gtk").frame
    s1, s2 = (r for _, r, _ in k.screens())
    check("screens", k.screens() == [("Virtual-0", Rect(0, 0, 1280, 800), 1.0), ("Virtual-1", Rect(1280, 0, 1280, 800), 1.0)], k.screens())

    def frame(x=g):
        return next(w for w in k.windows() if w.handle == x).frame
    k.act(g, "maximize")
    check("maximize", frame() == s1, frame())
    k.act(g, "restore")
    check("restore", until(lambda: frame() == was, 1), frame())
    k.act(g, "left half")
    check("left half", frame() == Rect(0, 0, 640, 800), frame())
    k.act(g, "right half")
    check("right half", frame() == Rect(640, 0, 640, 800), frame())
    k.act(g, "restore")
    check("restore after halves", until(lambda: frame() == was, 1), frame())
    k.act(g, "minimize")
    w = named(k, "terp gtk")
    check("minimize", w.minimized and w.number == 4)
    k.act(g, "restore")
    check("and back", not named(k, "terp gtk").minimized)
    k.act(g, "fullscreen")
    check("fullscreen", k.state(g)["fullscreen"] and frame() == s1)
    k.act(g, "leave fullscreen")
    check("leave fullscreen", until(lambda: frame() == was, 1), frame())
    k.act(g, "other screen")
    check("other screen", frame().x >= 1280, frame())
    k.act(g, "other screen")
    check("and back again", frame().x < 1280, frame())
    k.move(g, Rect(100, 90, 500, 400))
    check("move", frame() == Rect(100, 90, 500, 400), frame())
    x = named(k, "terp x").handle
    k.move(x, Rect(1400, 60, 520, 420))
    check("move an X11 window", frame(x) == Rect(1400, 60, 520, 420), frame(x))
    k.act(x, "maximize")
    check("maximize it on its screen", frame(x) == s2, frame(x))
    k.act(x, "restore")
    check("words nobody knows", "cannot" in fails(k.act, g, "explode"))
    check("KCalc has a fixed size or takes the half", fails(k.act, h, "left half") or frame(h).x == 0)
    check("a window that is gone", "not there any more" in fails(k.activate, "{00000000-0000-0000-0000-000000000000}"))
    check("a name with quotes in it is only a name", "not there any more" in fails(k.activate, '"); workspace.x("'))

    # pictures
    size = lambda p: struct.unpack(">II", p[16:24])
    no = fails(k.picture)
    if "cancelled" in no and not Path("/dev/dri").exists():
        print("skip  pictures: KWin 6 needs a graphics device for them   " + no)
    else:
        pictures(k, frame, g, h, size)

    # hands
    hand = FakeInputHands()
    check("hands here", FakeInputHands.here())
    k.activate(g)
    place = named(k, "terp gtk").surface
    hand.click(*place.middle)
    until(lambda: read(Path(str(text) + ".click")), 2)
    got = read(Path(str(text) + ".click")).split()
    check("the click landed", got[:2] == ["1", "button-press"], got)
    words = "Hello, World! 1+1=2 äöü € ñ (x) [y] {z} @home\nzweite Zeile"
    t = time.perf_counter()
    hand.type(words)
    took = time.perf_counter() - t
    check("typed text arrives as it is", until(lambda: read(text) == words, 3), f"{took * 1000:.0f} ms, {read(text)!r}")
    hand.key("ctrl+a")
    hand.type("日本語 😀")
    check("text no key stands for", until(lambda: read(text) == "日本語 😀", 3), repr(read(text)))
    snap("kwin-typed.png", k, frame())
    hand.wheel(*place.middle, "down", 3)
    check("wheel", until(lambda: len(read(Path(str(text) + ".wheel"))) >= 3, 2), read(Path(str(text) + ".wheel")))
    a = frame()
    bar = (a.x + a.w // 2, a.y + 12)
    hand.drag([bar, (bar[0] + 150, bar[1] + 100)])
    check("a drag moves the window", until(lambda: abs(frame().x - a.x - 150) < 4 and abs(frame().y - a.y - 100) < 4, 2), (a, frame()))
    k.activate(h)
    hand.key("escape")
    hand.type("12*12=")
    time.sleep(.3)
    snap("kwin-kcalc.png", k, frame(h))

    # hotkeys
    heard: list = []
    keys = KdeHotkeys(lambda name, down: heard.append((name, down, time.perf_counter())))
    check("bind", keys.bind("talk", "ctrl+alt+l") == "ctrl+alt+l")
    t = time.perf_counter()
    hand.hold("ctrl+alt+l", .7)
    until(lambda: len(heard) >= 2, 2)
    check("pressed once and let go once", [(n, d) for n, d, _ in heard] == [("talk", True), ("talk", False)], heard)
    if len(heard) == 2:
        check("the time between is the time it was held", .5 < heard[1][2] - heard[0][2] < 1.1, f"{heard[1][2] - heard[0][2]:.2f} s, first heard after {(heard[0][2] - t) * 1000:.0f} ms")
    keys.bind("talk", "super+alt+space")
    heard.clear()
    hand.key("ctrl+alt+l")
    time.sleep(.3)
    check("the old key is free", not heard, heard)
    hand.key("super+alt+space")
    check("the new one works", until(lambda: len(heard) == 2, 2), heard)
    check("a letter alone is refused", fails(keys.bind, "x", "a"))
    other = KdeHotkeys({"other": lambda down: heard.append(down)})
    other.PART = "somebodyelse"
    other.bind("other", "ctrl+alt+j")
    check("a key of another program is refused", "used by" in (why := fails(keys.bind, "talk", "ctrl+alt+j")), why)
    other.close()
    keys.close()
    heard.clear()
    hand.key("super+alt+space")
    time.sleep(.3)
    check("nothing after close", not heard)

    # closing
    k.act(g, "close")
    check("close", named(k, "terp gtk") is None)
    gtk("Terp Asks", home / "asks.txt", "ask")
    w = until(lambda: named(k, "terp asks"))
    k.act(w.handle, "close")
    asks = k.windows()
    check("close, and it asks first", any(k.state(v.handle)["over"] == w.handle for v in asks), [v.title for v in asks])
    k.activate(w.handle)

    # who may ask, several at once, and an end without close()
    try:
        k2 = KWin()
        k.bus.call(k2.bus.name, "/org/terppilot/KWin", "org.terppilot.KWin", "Next", "s", '{"n": 1, "ok": []}')
        check("only KWin may answer", False)
    except k.bus.GLib.Error as e:
        check("only KWin may answer", "only KWin" in e.message)
    wrong: list = []
    crowd = [threading.Thread(target=lambda q=q: [wrong.append(1) for _ in range(40) if len(q.windows()) < 3]) for q in (k, k2, k, k2)]
    [c.start() for c in crowd]
    [c.join(10) for c in crowd]
    check("two at a time, four threads", not wrong and not any(c.is_alive() for c in crowd))
    k2.close()
    dead = subprocess.run([sys.executable, "-c", f"import sys, os; sys.path.insert(0, {str(HERE.parent.parent)!r})\nfrom terp.desktops.kwin import KWin\nk = KWin(); print(k._plugin, flush=True); os._exit(9)"], capture_output=True, text=True, timeout=20).stdout.strip()
    loaded = lambda name: k.bus.call("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", "isScriptLoaded", "s", name)[0]
    check("the script of a run that crashed is left", loaded(dead))
    k3 = KWin()
    check("the next run takes it out", until(lambda: not loaded(dead), 2))
    k3.close()
    before = threading.active_count()
    mine = k._plugin
    k.bus.call("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", "unloadScript", "s", mine)
    k._hand("")
    time.sleep(.3)
    t = time.perf_counter()
    check("comes back when somebody takes the script out", len(k.windows()) >= 3, f"{(time.perf_counter() - t) * 1000:.0f} ms")
    k._parked = None
    t = time.perf_counter()
    check("and when it has fallen asleep", len(k.windows()) >= 3, f"{(time.perf_counter() - t) * 1000:.0f} ms")
    if "--long" in sys.argv:
        time.sleep(40)
        check("still quick after 40 seconds", (m := ms(k.windows, 1))[0] < 30, f"{m[0]} ms")
    hand.close()
    k.close()
    k.close()
    check("closed", "closed" in fails(k.windows), threading.active_count() - before)


def scaled() -> None:
    from terp.desktops.kwin import KWin
    from terp.hands.kwin import FakeInputHands
    k, hand, text = KWin(), FakeInputHands(), Path(os.environ["HOME"], "gtk.txt")
    check("screens with their scale", [(r.w, r.h, s) for _, r, s in k.screens()] == [(1920, 1200, 1.5)] * 2, k.screens())
    gtk("Terp GTK", text)
    w = until(lambda: named(k, "terp gtk"))
    time.sleep(1)
    w = named(k, "terp gtk")
    check("the window in real pixels", 630 <= w.frame.w <= 660, w.frame)              # 420 wide, and in some themes a border around it
    place = (w.surface.x + 300, w.surface.y + 150)
    hand.click(*place)
    until(lambda: read(Path(str(text) + ".click")), 2)
    hand.type("scaled")
    check("click and type", until(lambda: read(text) == "scaled", 2), read(Path(str(text) + ".click")))
    k.act(w.handle, "right half")
    f = named(k, "terp gtk").frame
    check("right half", (f.x, f.y, f.w, f.h) == (960, 0, 960, 1200), f)
    from terp.core import Rect
    k.move(w.handle, Rect(300, 150, 900, 600))
    check("move", named(k, "terp gtk").frame == Rect(300, 150, 900, 600), named(k, "terp gtk").frame)
    if "cancelled" in fails(k.picture) and not Path("/dev/dri").exists():
        print("skip  pictures: KWin 6 needs a graphics device for them")
        return
    for area in (Rect(300, 150, 900, 600), Rect(301, 151, 333, 77), None):
        p = k.picture(area)
        check(f"picture {area}", struct.unpack(">II", p[16:24]) == ((area.w, area.h) if area else (3840, 1200)))
    (OUT / "kwin-scaled.png").write_bytes(k.picture(Rect(300, 150, 900, 600)))
    hand.close()
    k.close()


STRICT = """
import sys
sys.path.insert(0, sys.argv[1])
from terp.desktops.kwin import KWin
from terp.hands.kwin import FakeInputHands
k = KWin()
try: n = len(k._shot("CaptureWorkspace", "").rgb)
except Exception as e: n = "refused" if "desktop file" in str(e) else "allowed" if "cancelled" in str(e) else str(e)
print(n, FakeInputHands.here(), len(k.picture()) if len(sys.argv) > 2 else "")
k.close()
"""


def strict() -> None:
    """With the rules of a real session: what the desktop file is good for."""
    from terp.desktops.kwin import desktop_entry
    home = Path(os.environ["HOME"])
    venv, apps = home / ".local/share/terppilot/venv", home / ".local/share/applications"
    subprocess.run([sys.executable, "-m", "venv", "--copies", "--system-site-packages", "--without-pip", str(venv)], check=True, timeout=60)
    run = lambda py, *a: (lambda p: p.stdout.strip() or p.stderr[-600:])(subprocess.run([py, "-c", STRICT, str(HERE.parent.parent), *a], capture_output=True, text=True, timeout=40))
    own = str(venv / "bin/python")
    check("without the file: no pictures from KWin, no keys", (got := run(own)).split() == ["refused", "False"], got)
    if shutil.which("spectacle") and (Path("/dev/dri").exists() or os.environ.get("KDE_SESSION_VERSION") == "5"):
        got = run(own, "picture")
        check("Spectacle takes the picture then", got.split()[-1].isdigit(), got)
    apps.mkdir(parents=True)
    (apps / "terppilot.desktop").write_text(desktop_entry(own))
    t = time.monotonic()
    ok = until(lambda: run(own).split() in ([str(1280 * 800 * 3), "True"], ["allowed", "True"]), 20)
    check("with it: both", ok, f"after {time.monotonic() - t:.1f} s, " + run(own))
    check("and another Python still gets nothing", (got := run(sys.executable)).split() == ["refused", "False"], got)


def x11() -> None:
    """kwin_x11 on Xvfb: the same class, without Wayland."""
    from terp.desktops.kwin import KWin
    from terp.core import Rect
    start("kwin_x11")
    check("here", until(KWin.here))
    k = until(lambda: _try(KWin), 10)
    start("kcalc")
    gtk("Terp GTK", Path(os.environ["HOME"], "gtk.txt"))
    until(lambda: named(k, "terp gtk") and named(k, "kcalc"))
    time.sleep(.5)
    for w in k.windows():
        print("     ", w, w.surface)
    check("screens", len(k.screens()) == 1 and k.screens()[0][1] == Rect(0, 0, 1280, 800), k.screens())
    g = named(k, "terp gtk").handle
    k.activate(g)
    check("activate", k.windows()[0].handle == g)
    k.act(g, "left half")
    check("left half", named(k, "terp gtk").frame == Rect(0, 0, 640, 800), named(k, "terp gtk").frame)
    k.act(g, "minimize")
    k.act(g, "restore")
    k.act(g, "close")
    check("close", named(k, "terp gtk") is None)
    print("      picture:", fails(k.picture) or "taken")
    k.close()


def _try(make):
    try:
        return make()
    except Exception:
        return None


def main() -> int:
    parts = dict(windows=windows, scaled=scaled, strict=strict, x11=x11)
    if os.environ.get("KWIN_LAB"):
        try:
            parts[sys.argv[1]]()
        finally:
            for p in started:
                p.kill()
        print(f"{len(bad)} failed" if bad else "all good")
        return bool(bad)
    code, desk = 0, str(HERE.parent / "desks/kwin.sh")
    ways = dict(windows=[desk, "-n", "2", "-t", "170"], scaled=[desk, "-n", "2", "-s", "1.5"], strict=[desk, "-k"], x11=["xvfb-run", "-a", "-s", "-screen 0 1280x800x24", "dbus-run-session", "--"])
    more = [a for a in sys.argv[1:] if a.startswith("--")]
    import tempfile
    for part in [a for a in sys.argv[1:] if a in ways] or list(ways):
        print(f"\n== {part}", flush=True)
        with tempfile.TemporaryDirectory(prefix="terp-kwin-lab-") as d:
            env = {**os.environ, "KWIN_LAB": "1", "LAB_OUT": str(OUT)}
            if part == "x11":
                env = {k: v for k, v in env.items() if k not in ("WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS")}
                env.update(HOME=d, XDG_RUNTIME_DIR=d, XDG_SESSION_TYPE="x11", XDG_CURRENT_DESKTOP="KDE", TERPPILOT_HOME=d)
            code |= subprocess.run([*ways[part], sys.executable, str(HERE), part, *more], env=env, timeout=200, stderr=None if "--loud" in more else subprocess.DEVNULL).returncode
    return code


if __name__ == "__main__":
    sys.exit(main())
