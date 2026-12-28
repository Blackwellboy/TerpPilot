"""Real checks of keys, mouse, windows and pictures on a wlroots desktop. Run it through lab/desks/sway.sh or lab/desks/labwc.sh, never on your own desktop.

    lab/desks/sway.sh python3 lab/wlr_live.py [FOLDER FOR PICTURES]        OUTPUTS=2 checks two screens with other scales as well
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
if not os.environ.get("TERP_LAB"):
    sys.exit("this types and clicks for real, so it only runs inside lab/desks/sway.sh or labwc.sh")
from terp.core import Rect, Trouble                     # noqa: E402
from terp.desktops import wayland                       # noqa: E402
from terp.desktops.sway import Sway                     # noqa: E402
from terp.desktops.wlr import Wlr                       # noqa: E402
from terp.hands.wlr import WlrHands                     # noqa: E402

shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
work = Path(tempfile.mkdtemp(dir=os.environ["TERP_LAB"]))
bad, started = [], []
TEXT = "Grüße aus Köln, straße ÄÖÜ €5!\nПривет, мир: ёлка\n日本語 👋🏽🎉 “ok” ~^`\\|"
COLOURS = {"red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255), "yellow": (255, 255, 0)}


def check(name, good, *more):
    print(("ok   " if good else "FAIL ") + name, *(more if not good else ()), flush=True)
    if not good:
        bad.append(name)


def until(true, seconds=5.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            if v := true():
                return v
        except (OSError, ValueError, StopIteration, Trouble):
            pass
        time.sleep(.02)
    return None


def pixels(png):
    """(w, h, three bytes for each pixel) of a picture made here."""
    w, h = int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")
    data, at = b"", 8
    while at < len(png):
        n = int.from_bytes(png[at:at + 4], "big")
        if png[at + 4:at + 8] == b"IDAT":
            data += png[at + 8:at + 8 + n]
        at += n + 12
    raw = zlib.decompress(data)
    return w, h, b"".join(raw[y * (w * 3 + 1) + 1:(y + 1) * (w * 3 + 1)] for y in range(h))


def find(png, name):
    """The middle of the coloured square."""
    w, h, rgb = pixels(png)
    want, xs, ys = bytes(COLOURS[name]), [], []
    for y in range(h):
        row = rgb[y * w * 3:(y + 1) * w * 3]
        at = row.find(want * 6)
        while at >= 0 and at % 3:
            at = row.find(want * 6, at + 1)
        if at >= 0:
            n = 0
            while row[at + n * 3:at + n * 3 + 3] == want:
                n += 1
            xs.append(at // 3 + n // 2)
            ys.append(y)
    return (sorted(xs)[len(xs) // 2], ys[len(ys) // 2]) if xs else None


def save(name, png):
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
        (shots / f"{desk.name}-{name}.png").write_bytes(png)


def start(*command, **env):
    p = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, **env})
    started.append(p)
    return p


def window(title):
    return next((w for w in desk.windows() if w.title == title), None)


def gtk(version, title):
    state = work / f"{title}.json"
    start(sys.executable, str(HERE / "wlr_window.py"), version, str(state), title, GSK_RENDERER="cairo", GDK_BACKEND="wayland")
    w = until(lambda: (w := window(title)) and state.exists() and w, 15)
    check(f"{title} opens", w)
    time.sleep(.3)
    return w, lambda: json.loads(state.read_text())


def squares(where, read):
    """Every coloured square is found in the picture, and a click there arrives in it."""
    f = next((w.frame for w in desk.windows() if w.current), None)
    png = desk.picture(f)
    save(where, png)
    for name in COLOURS:
        at = find(png, name)
        at = at and (at[0] + (f.x if f else 0), at[1] + (f.y if f else 0))
        if not at:
            check(f"{where}: {name} is in the picture", False)
            continue
        n = len(read()["log"])
        hands.click(*at)
        got = until(lambda: next(e for e in read()["log"][n:] if e["what"] == "down"), 1)
        check(f"{where}: a click on {name} arrives there", got and got["on"] == name, at, got, f, desk.windows())


def swaymsg(*a):
    subprocess.run(["swaymsg", "--", *a], timeout=3, capture_output=True)
    time.sleep(.4)


desk = Sway() if Sway.here() else Wlr()
hands = WlrHands()
try:
    check("the desktop is known", desk.name in ("sway", "labwc") and WlrHands.here(), desk.name)

    # ---- a terminal ----
    typed = work / "typed"
    start("foot", "-T", "terminal", "sh", "-c", f"cat > {typed}")
    check("foot opens", until(lambda: window("terminal")))
    time.sleep(.4)
    t = time.monotonic()
    hands.type(TEXT + "\nplain ASCII: ~!@#$%^&*()_+ {}[]\n")
    ms = (time.monotonic() - t) * 1000
    save("foot", desk.picture())
    hands.key("ctrl+d")
    check("foot gets every character", until(lambda: typed.read_text() == TEXT + "\nplain ASCII: ~!@#$%^&*()_+ {}[]\n", 2), typed.read_text())
    print(f"     {len(TEXT) + 36} characters in {ms:.0f} ms")
    until(lambda: not window("terminal"))

    # ---- both toolkits ----
    for version in "34":
        title = f"lab {version}"
        w, read = gtk(version, title)
        hands.type(TEXT)
        check(f"GTK {version} gets every character", until(lambda: read()["text"] == TEXT, 5), read()["text"])
        hands.key("ctrl+a")
        hands.type("x" * 300)
        check(f"GTK {version}: ctrl+a, and 300 times the same", until(lambda: read()["text"] == "x" * 300, 5), len(read()["text"]))
        hands.key("ctrl+shift+f5"); hands.key("alt+j"); hands.key("ctrl+ö")
        got = until(lambda: (k := [(e["key"], e["state"]) for e in read()["log"] if e["what"] == "key"]) and k[-1][0] == "odiaeresis" and k, 1) or []
        check(f"GTK {version} knows the combos", all(c in got for c in (("F5", 5), ("j", 8), ("odiaeresis", 4))), got[-8:])
        squares(f"GTK {version}", read)
        png = desk.picture()
        red, yellow, blue = (find(png, c) for c in ("red", "yellow", "blue"))
        for how, want in (("double", (1, 2)), ("right", (3, 1)), ("middle", (2, 1))):
            n = len(read()["log"])
            hands.click(*blue, how)
            check(f"GTK {version}: {how} click", until(lambda: any((e["what"], e["on"], e.get("button"), e.get("n")) == ("down", "blue", *want) for e in read()["log"][n:]), 1), read()["log"][n:])
        n = len(read()["log"])
        hands.drag([red, yellow])
        got = until(lambda: (e := [e for e in read()["log"][n:] if e.get("button") == 1]) and e[-1]["what"] == "up" and e, 1) or [{}]
        check(f"GTK {version}: a drag from red to yellow", (got[0].get("on"), got[-1].get("on")) == ("red", "yellow"), got)
        for way, axis, sign in (("down", "dy", 1), ("up", "dy", -1), ("right", "dx", 1)):
            n = len(read()["log"])
            hands.wheel((red[0] + yellow[0]) // 2, (red[1] + yellow[1]) // 2, way, 3)
            time.sleep(.15)
            total = sum(e[axis] for e in read()["log"][n:] if e["what"] == "wheel")
            check(f"GTK {version}: the wheel turns {way}", total * sign > 1, total)

        # ---- windows ----
        h = window(title).handle
        desk.act(h, "minimize")
        check("minimize", until(lambda: window(title).minimized, 1))
        desk.activate(h)
        check("and back again", until(lambda: (w := window(title)).current and not w.minimized, 1), window(title))
        desk.act(h, "fullscreen")
        time.sleep(.3)
        squares("fullscreen", read)
        desk.act(h, "leave fullscreen")
        desk.act(h, "maximize")
        time.sleep(.3)
        squares("maximized", read)
        if desk.name == "sway":
            other = None
            if version == "4":
                other, _ = gtk("3", "beside")
            desk.act(h, "left half")
            f, full = window(title).frame, desk.screens()[0][1]
            check("left half", abs(f.x) < 6 and abs(f.w - full.w // 2) < 8 and f.h > full.h * .85, f)
            to = Rect(200, 150, 500, 420)
            desk.move(h, to)
            desk.activate(h)
            check("move", window(title).frame == to, window(title).frame)
            time.sleep(.3)
            squares("moved", read)
            if other:
                desk.act(other.handle, "close")
                check("close", until(lambda: not window("beside"), 2))
                desk.activate(h)
        else:
            try:
                desk.act(h, "left half")
                check("labwc says that it cannot", False)
            except Trouble as e:
                check("labwc says that it cannot", "move windows" in str(e))

        # ---- scales, turned screens, several screens ----
        if desk.name == "sway":
            for scale in ("1.25", "1.75", "1.5", "2"):
                swaymsg("output", "HEADLESS-1", "scale", scale)
                desk.move(h, Rect(101, 57, 800, 600))
                time.sleep(.4)
                check(f"scale {scale}: the frame", max(abs(a - b) for a, b in zip(window(title).frame, (101, 57, 800, 600))) <= 2, window(title).frame)
                squares(f"scale {scale}", read)
            swaymsg("output", "HEADLESS-1", "scale", "1")
            for turn in ("90", "270", "flipped", "flipped-90", "180", "flipped-180", "flipped-270"):
                hands.move(3, 3)
                swaymsg("output", "HEADLESS-1", "transform", turn)
                desk.act(h, "maximize")
                time.sleep(.3)
                if "flipped" not in turn:       # there the pixman renderer of wlroots 0.17 leaves the windows out
                    squares(f"turned {turn}", read)
                same = lambda: subprocess.run(["grim", "-t", "ppm", "-"], capture_output=True, timeout=5).stdout.endswith(pixels(desk.picture())[2])     # noqa: E731
                check(f"turned {turn}: as grim sees it", until(same, 4))      # the cursor in the text blinks, so not always at once
            swaymsg("output", "HEADLESS-1", "transform", "normal")
            if len(desk.screens()) > 1:
                swaymsg("output", "HEADLESS-1", "scale", "2", "pos", "0", "0")
                swaymsg("output", "HEADLESS-2", "scale", "1.5", "pos", "640", "-100")
                print("    ", desk.screens())
                desk.act(h, "other screen")
                time.sleep(.3)
                there = next(p for n, p, _ in desk.screens() if n == "HEADLESS-2")
                f = window(title).frame
                check("other screen", there.holds(*f.middle), f, there)
                squares("two screens", read)
                desk.move(h, Rect(there.x + 60, there.y + 40, 600, 500))
                time.sleep(.3)
                squares("two screens, moved", read)
                desk.act(h, "right half")
                time.sleep(.3)
                squares("two screens, right half", read)
                mine = window(title).frame
                w_, h_, _ = pixels(desk.picture(mine))
                check("a picture of the window has its size", (w_, h_) == (mine.w, mine.h), (w_, h_), mine)
                desk.act(h, "other screen")
                swaymsg("output", "*", "scale", "1")
                swaymsg("output", "HEADLESS-2", "pos", "1280", "0")
        desk.activate(h)
        desk.act(h, "close")
        check(f"GTK {version} closes", until(lambda: not window(title), 3))

    # ---- the clipboard ----
    wayland.clipboard_set("ключ ✓", stay=False)
    r = subprocess.run(["wl-paste", "-n"], capture_output=True, timeout=5)
    check("others can paste what was copied here", r.stdout.decode() == "ключ ✓", r)
    check("and so can this program", wayland.clipboard_get() == "ключ ✓")
    subprocess.run(["wl-copy", "from outside"], timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    check("what others copied is read", wayland.clipboard_get() == "from outside")
    was = wayland.clipboard_all()
    wayland.clipboard_put({"text/plain": b"for a moment"})
    wayland.clipboard_put(was)
    check("and can be put back", wayland.clipboard_get() == "from outside")
    big = "ä" * 700_000
    wayland.clipboard_set(big, stay=False)
    check("a long text too", wayland.clipboard_get() == big)

    # ---- how quick ----
    for name, f in (("windows", desk.windows), ("picture", desk.picture), ("a click", lambda: hands.click(5, 5)), ("a key", lambda: hands.key("shift"))):
        t = time.monotonic()
        for _ in range(5):
            f()
        print(f"     {name}: {(time.monotonic() - t) * 200:.1f} ms")
finally:
    hands.close()
    desk.close()
    for p in started:
        if p.poll() is None:
            p.kill()
        p.wait()
print(f"{len(bad)} failed" if bad else "all good")
sys.exit(bool(bad))
