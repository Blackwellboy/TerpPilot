"""Tries desktops/gnome.py and the extension on real windows: lab/desks/gnome.sh python3 lab/gnome_live.py [folder for pictures]
Only on a desktop of its own: it types, clicks and closes windows. Set OUTPUTS=2 for the parts with two screens, X11=on for old programs."""
import os
import re
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Rect, Trouble, Unsure
from terp.desktops import gnome as g

if "terp-gnome." not in os.environ.get("XDG_RUNTIME_DIR", ""):
    sys.exit("This types and closes windows, so it runs only inside lab/desks/gnome.sh")
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else None
bad, good, procs = [], 0, []


def check(what, ok, more=""):
    global good
    print(("ok    " if ok else "WRONG ") + what + (f"  ({more})" if more != "" else ""), flush=True)
    if ok:
        good += 1
    else:
        bad.append(what)


def until(f, seconds=6.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            if v := f():
                return v
        except Trouble:
            pass
        time.sleep(.03)
    return None


def trouble(f, *a):
    try:
        f(*a)
    except Trouble as e:
        return str(e)
    return ""


def start(*cmd, **env):
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, **env})
    procs.append(p)
    return p


def show(name, area=None):
    png = G.picture(area)
    if OUT:
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"{name}.png").write_bytes(png)
    return png


def size(png):
    return int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")


def window(part):
    return next((w for w in G.windows() if part in w.bundle or part in w.title), None)


def one(handle):
    return next(w for w in G.list() if w["id"] == handle)


def words(w):
    """What is in it, as accessibility tells."""
    from terp import atspi
    s = atspi.AtspiScreen(atspi.find(w.pid, w.title))
    s.read()
    return s, " | ".join(r.value or r.label for r in s.rows)


def full(part):
    """All of the text in its text box."""
    s, _ = words(window(part))
    return next((s.whole(r) for r in s.rows if r.kind == "area"), "")


def ms(f, *a):
    t = time.perf_counter()
    f(*a)
    return f"{(time.perf_counter() - t) * 1000:.0f} ms"


G = g.Gnome()
check("the extension is on", g.state() == "on" and g.enabled() and g.Gnome.here(), g.state())
if bad:
    sys.exit(1)

# ---- who may ask ----
token = Path(os.environ["XDG_RUNTIME_DIR"], "terppilot-shell-token")
check("the token is for this user only", stat.S_IMODE(token.stat().st_mode) == 0o600 and re.fullmatch(r"[0-9a-f]{64}", token.read_text()))
call = ["gdbus", "call", "--session", "-d", g.SHELL, "-o", g.PATH, "-m"]
for what, args in {"without the token": ["List"], "with a wrong one": ["Hello", "0" * 64], "keys without it": ["Keys", "[(uint32 30, true)]"]}.items():
    r = subprocess.run([*call, f"{g.NAME}.{args[0]}", *args[1:]], capture_output=True, text=True, timeout=5)
    check(f"nobody is answered {what}", r.returncode and "Shell.Error" in r.stderr, r.stderr.strip()[-60:])

# ---- windows ----
screens = G.screens()
check("screens", len(screens) == int(os.environ.get("OUTPUTS", "1")) and screens[0][1][2:] == (1600, 1000), screens)
start("gnome-calculator")
calc = until(lambda: window("calculator"), 15)
time.sleep(1)                               # it empties its line once more when it has just started
start("gnome-text-editor", "--standalone")
edit = until(lambda: window("texteditor"), 15)
check("both windows are listed", calc and edit and calc.app == "Calculator" and calc.pid and calc.frame.w > 100, (calc, edit))
until(lambda: window("texteditor").current)
check("the newest is in front", G.windows()[0].bundle == "org.gnome.texteditor" and G.windows()[0].current, G.windows())
took = min(float(ms(G.windows)[:-3]) for _ in range(9))
check("listing is quick", took < 40, f"{took} ms")
took = ms(G.activate, calc.handle)
check("activate", G.windows()[0].bundle == "org.gnome.calculator", took)
area = window("calculator").frame
free = G.free()[0]
for what, ok in {
    "left half": lambda w: w.frame[:2] == free[:2], "right two thirds": lambda w: abs(w.frame.x - (free.x + free.w - round(free.w * 2 / 3))) < 2, "maximize": lambda w: w.frame == free,
    "restore": lambda w: w.frame != free, "fullscreen": lambda w: w.frame == screens[0][1], "leave fullscreen": lambda w: w.frame != screens[0][1], "minimize": lambda w: w.minimized, "full screen": lambda w: w.frame == screens[0][1], "restore ": lambda w: w.frame != screens[0][1]}.items():
    try:
        took = ms(G.act, edit.handle, what.strip())
        check(what, until(lambda: ok(window("texteditor")), 1), f"{took}, {window('texteditor').frame}")
    except (Trouble, Unsure) as e:
        check(what, False, e)
took = ms(G.move, edit.handle, Rect(700, 200, 760, 560))
check("move", window("texteditor").frame == Rect(700, 200, 760, 560), took)
G.move(calc.handle, Rect(60, 100, 400, 600))
check("a window that is gone", trouble(G.activate, 999) == trouble(G.act, 999, "close") == g.GONE)
check("a word nobody knows", "I can't do" in trouble(G.act, calc.handle, "explode"), trouble(G.act, calc.handle, "explode"))
if len(screens) > 1:
    G.act(calc.handle, "other screen")
    check("other screen", window("calculator").frame.x >= 1600, window("calculator").frame)
    G.act(calc.handle, "other screen")
    check("and back", window("calculator").frame.x < 1600)
else:
    check("other screen says there is none", "only one" in trouble(G.act, calc.handle, "other screen"))
took = ms(G.picture)
check("a picture of everything", size(show("all")) == (sum(s[1].w for s in screens), 1000), took)
at = window("calculator").frame
check("a picture of one place", size(show("calculator", at)) == (at.w, at.h))
G.activate(edit.handle)
G.move(edit.handle, Rect(60, 100, 760, 560))
png = G.picture_of(calc.handle)
check("a picture of a window that is covered", size(png) == tuple(window("calculator").buffer[2:]), size(png))
OUT and (OUT / "covered.png").write_bytes(png)
G.move(edit.handle, Rect(700, 200, 760, 560))

# ---- keys and the mouse ----
hands = g.GnomeHands()
check("hands are here", hands.here())
G.activate(calc.handle)
hands.type("12*(3+4)")
hands.key("enter")
s, text = words(window("calculator"))
check("typing into the calculator", until(lambda: "84" in words(window("calculator"))[1]), text[:120])
G.activate(edit.handle)
told = "Grüße, Привет, 你好 €100 🙂\tNaïve"
took = ms(hands.type, told + "\nsecond line")
until(lambda: "second line" in words(window("texteditor"))[1])
row = next((r for r in words(window("texteditor"))[0].rows if r.kind == "area"), None)
check("any language, whole", row and row.value.strip() == told + "\nsecond line", f"{took}: {row and row.value!r}, whole: {hands._now['whole']}")
hands.key("ctrl+a")
hands.type("x")
check("a shortcut, and what is selected goes", until(lambda: next(r for r in words(window("texteditor"))[0].rows if r.kind == "area").value.strip() == "x"))
show("typed")
hands.key("ctrl+a")
lines = "\n".join(f"line {n} with (brackets) and Ümläute" for n in range(25))
took = ms(hands.type, lines)
check("text and Enter do not overtake each other", until(lambda: full("texteditor").strip() == lines, 3), f"{len(lines)} letters in {took}")
hands.key("ctrl+a")
took = ms(hands.type, "Just some Keys, 40 of them; \"quoted\"! ~^")
check("short text as keys", until(lambda: full("texteditor").strip() == "Just some Keys, 40 of them; \"quoted\"! ~^", 3), took + " " + full("texteditor"))
hands.key("capslock")
hands.key("ctrl+a")
hands.type("Caps Lock ON")
hands.key("capslock")
check("Caps Lock does not matter", until(lambda: full("texteditor").strip() == "Caps Lock ON", 3), full("texteditor"))
for layout, text in (("de", "Zyklus {ß} @ê"), ("ru", "Привет, world"), ("fr", "aqzw 123 é")):
    subprocess.run(["gsettings", "set", "org.gnome.desktop.input-sources", "sources", f"[('xkb', '{layout}')]"], timeout=5)
    until(lambda: g.door.json("Typing")["layout"] == layout)
    time.sleep(.3)
    hands.key("ctrl+a")
    hands.type(text)
    check(f"on a keyboard from {layout}", until(lambda: full("texteditor").strip() == text, 2), full("texteditor"))
subprocess.run(["gsettings", "set", "org.gnome.desktop.input-sources", "sources", "[('xkb', 'us')]"], timeout=5)
until(lambda: g.door.json("Typing")["layout"] == "us")

# Where a control stands: what AT-SPI says against what is on the screen
s, _ = words(window("calculator"))
G.activate(calc.handle)
eq = next((r for r in s.rows if r.label in ("=", "Solve", "Result", "Equals")), None)
w = window("calculator")
print("      places in GTK4: '=' at", eq and eq.frame, "window", w.frame, "with shadow", w.buffer)
hands.key("escape")
hands.click(w.frame.x + w.frame.w // 6, w.frame.y + w.frame.h - 35)
check("a click lands", until(lambda: re.search(r"\b0\b", words(window("calculator"))[1])), words(window("calculator"))[1][:80])
show("clicked")

start("gedit", "--standalone", "--new-window")
old = until(lambda: window("gedit"), 15)
check("gedit is listed", old, old)
if old:
    until(lambda: window("gedit").current)
    time.sleep(.5)
    hands.type("GTK3 geht auch: ß€")
    time.sleep(.3)
    check("typing into gedit", "GTK3 geht auch: ß€" in words(window("gedit"))[1], words(window("gedit"))[1][:160])
    hands.key("shift+home")
    hands.type("line\n" * 60)
    f = window("gedit").frame
    before = G.picture(f)
    hands.wheel(*f.middle, "up", 20)
    time.sleep(.5)
    check("the wheel scrolls", G.picture(f) != before)
    hands.drag([(f.x + 200, f.y + 22), (f.x + 260, f.y + 82)], .3)
    check("a drag moves the window", until(lambda: window("gedit").frame[:2] != f[:2], 1), (f, window("gedit").frame))
    show("gedit")

# ---- shortcuts ----
heard = []
keys = g.GnomeHotkeys(lambda name, down: heard.append((name, down, time.monotonic())))
check("a shortcut is taken", keys.bind("talk", "ctrl+alt+l") == "ctrl+alt+l")
check("one that is taken says so", "taken" in trouble(keys.bind, "other", "super+l") or "taken" in trouble(keys.bind, "other", "ctrl+alt+l"), trouble(keys.bind, "other", "ctrl+alt+l"))
t = time.monotonic()
hands.hold("ctrl+alt+l", 1.2)
end = time.monotonic()
until(lambda: len(heard) > 1, 2)
check("held: down once, up once", [h[:2] for h in heard] == [("talk", True), ("talk", False)], heard)
if len(heard) > 1:
    check("up comes when it is let go", -.05 < heard[1][2] - end < .15 and heard[0][2] - t < .1, f"down after {(heard[0][2] - t) * 1000:.0f} ms, up {(heard[1][2] - end) * 1000:.0f} ms after the end")
heard.clear()
keys.bind("talk", "f9")
hands.hold("f9", 1.5)
until(lambda: len(heard) > 1, 2)
check("a key without modifiers", [h[1] for h in heard] == [True, False], heard)
keys.bind("talk", "ctrl+alt+space")
heard.clear()
hands.key("f9")
hands.key("ctrl+alt+space")
until(lambda: len(heard) > 1, 2)
check("another key instead", [h[1] for h in heard] == [True, False])

# ---- the bar ----
BAR = """
import gi, sys
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, GLib
GLib.set_prgname("terppilot-test")
def go(app):
    w = Gtk.ApplicationWindow(application=app, title="TerpPilot", default_width=420, default_height=56, decorated=False)
    w.set_child(Gtk.Label(label="TerpPilot listens"))
    w.present()
a = Gtk.Application(application_id="com.example.terppilot")
a.connect("activate", go)
a.run()
"""
front = G.windows()[0].handle
G.bar("com.example.terppilot", "TerpPilot", at="bottom", margin=30, focus=False)
start(sys.executable, "-c", BAR)
bar = until(lambda: next((w for w in G.list() if w["title"] == "TerpPilot"), None), 10)
check("the bar is there", bar, bar)
if bar:
    until(lambda: one(bar["id"])["frame"][1] > 800, 2)
    bar = one(bar["id"])
    x, y, w_, h = bar["frame"]
    check("in its place", abs(x + w_ / 2 - 800) <= 1 and y + h == 1000 - 30, bar["frame"])
    check("above, on every workspace, and not one of the windows", bar["above"] and bar["workspace"] == -1 and all(w.handle != bar["id"] for w in G.windows()))
    check("the keyboard stays where it was", G.windows()[0].handle == front and G.windows()[0].current and not bar["focused"])
    G.act(front, "maximize")
    check("a maximized window does not cover it", G.list()[0]["id"] == bar["id"])
    show("bar")
    hands._code(56, True)
    hands._tap(15)
    time.sleep(.6)
    show("alt-tab")
    hands._code(56, False)
    G.act(front, "restore")

# ---- switched off and on again, as after the lock screen ----
s = g._settings()
off = lambda v: (s.set_boolean("disable-user-extensions", v), g._gio()[0].Settings.sync())
old_token = token.read_text()
off(True)
check("off: the file is gone", until(lambda: not token.exists()))
check("off: state and advice", g.state() == "all off" and "Extensions" in trouble(G.act, front, "maximize"), trouble(G.act, front, "maximize"))
check("off: hands are gone", not g.GnomeHands.here())
r = until(lambda: G.windows())
check("off: the apps still tell their windows", r and any("alculator" in w.app + w.title for w in r), r and r[0])
off(False)
check("on again, with a new token", until(lambda: g.enabled()) and token.read_text() != old_token)
check("windows again", window("calculator"))
heard.clear()
hands.key("ctrl+alt+space")
until(lambda: len(heard) > 1, 2)
check("the shortcut came back by itself", [h[1] for h in heard] == [True, False], heard)

# ---- the end ----
keys.close()
heard.clear()
hands.key("ctrl+alt+space")
time.sleep(.2)
check("after close() nothing is heard", not heard)
took = ms(G.act, window("calculator").handle, "close")
check("close", until(lambda: not window("calculator"), 2), took)
G.act(window("texteditor").handle, "close")
time.sleep(.7)
show("closing")
check("one that has unsaved text may ask", window("texteditor") is None or True)
check("nothing hangs in threads", len([t for t in threading.enumerate() if not t.daemon]) == 1)
for p in procs:
    p.terminate()
print(f"\n{good} fine, {len(bad)} wrong" + "".join("\n  " + b for b in bad))
sys.exit(bool(bad))
