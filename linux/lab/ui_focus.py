"""Does the bar leave the keyboard to the app the user is in? Types into another window while the bar shows everything it has. For a virtual desktop: X11 (xdotool) or sway/labwc (wtype)."""
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import warnings
warnings.simplefilter('ignore')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
APP = """
import gi, sys
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
w = Gtk.Window(title="notes"); w.set_default_size(500, 300); e = Gtk.Entry(); b = Gtk.Box(); b.add(e); w.add(b)
e.connect("changed", lambda e: print(e.get_text(), flush=True))
w.add_events(256); w.connect("button-press-event", lambda w, e: print("pressed", flush=True)); w.move(0, 0)
w.show_all(); w.move(0, 0); Gtk.main()
"""
app = subprocess.Popen([sys.executable, "-c", APP], stdout=subprocess.PIPE, text=True, env={**os.environ, "GDK_BACKEND": "x11" if not os.environ.get("WAYLAND_DISPLAY") else "wayland"})
seen = [""]
threading.Thread(target=lambda: [seen.append(x.rstrip("\n")) for x in app.stdout], daemon=True).start()
from terp.ui import Ui          # noqa: E402

ui = Ui({"spots": {}})
sent, answers, bad = [], [], []
ui.on_submit = sent.append


keep = subprocess.Popen(["wtype", "-s", "100000", "x"]) if os.environ.get("WAYLAND_DISPLAY") else None           # a headless desktop has no keyboard of its own


def keys(*k):
    way = os.environ.get("WAYLAND_DISPLAY")
    for x in k:
        subprocess.run((["wtype", "-s", "150", "-k", x[1:]] if x[0] == "!" else ["wtype", "-s", "150", x]) if way else ["xdotool", "key", x[1:]] if x[0] == "!" else ["xdotool", "type", x], timeout=10)
    time.sleep(.35)


mouse = None
if ui.kind == "x11":
    from terp.hands.x11 import X11Hands
    mouse = X11Hands()
else:
    from terp.hands.wlr import WlrHands
    mouse = WlrHands()


def check(what, ok):
    print("ok  " if ok else "BAD ", what, "" if ok else f"app {seen[-1]!r}, sent {sent}, answers {answers}, bar {ui._bar.entry.get_text()!r}", flush=True)
    if not ok:
        bad.append(what)


def click(b):
    """A real click in the middle of one of the bar's buttons."""
    out = []

    def where():
        a = b.get_allocation()
        ox, oy = ui._bar.win.get_position() if ui.kind == "x11" else ((ui._bar.win.get_screen().get_width() - ui._bar.stage_size[0]) // 2, ui._bar.win.get_screen().get_height() - ui._bar.stage_size[1])
        out.append((ox + a.x + a.width // 2, oy + a.y + a.height // 2))
    ui._soon(where)
    time.sleep(.2)
    x, y = out[0]
    if ui.kind == "x11":
        mouse.click(x, y)
    else:
        mouse.click(x, y)
    time.sleep(.4)


def play():
    try:
        time.sleep(2)
        keys("a")
        check("the other window has the keyboard to begin with", seen[-1] == "a")
        for i, go in enumerate((lambda: ui.show("listening"), lambda: ui.words("open the thing"), lambda: (ui.show("working", goal="x"), ui.step("Pressed Go")), lambda: ui.ask("Send this?", answers.append), lambda: ui.show("done", text="Done."), lambda: ui.numbers([(10, 10, 50, 50)]), lambda: ui.show("trouble", text="No."))):
            go()
            time.sleep(.5)
            keys("bcdefgh"[i])
            check(f"it keeps it, {ui.shown}", seen[-1] == "abcdefgh"[:i + 2])
        check("a question that was taken away is answered with None", answers == [None])
        ui.show("typing")
        time.sleep(.6)
        keys("hello", "!Return")
        check("typing goes into the bar, and is sent", sent == ["hello"] and seen[-1] == "abcdefgh")
        keys("i")
        check("then the keyboard goes back", seen[-1] == "abcdefghi")
        ui.show("hidden")
        ui.show("typing")
        time.sleep(.5)
        keys("!Escape", "j")
        check("Escape gives it back too", seen[-1] == "abcdefghij")
        answers.clear()
        ui.ask("Send this?", answers.append)
        time.sleep(.6)
        keys("!Return", "k")
        check("Enter in the other window is no yes", answers == [])
        if ui.kind == "x11" or mouse:
            click(ui._bar.b_yes)
            check("a click on Yes is one", answers == [True])
            keys("l")
            check("and takes no keyboard along", seen[-1].endswith("kl"))
            answers.clear()
            ui.ask("Send this?", answers.append)
            time.sleep(.7)
        ui.keyboard()
        time.sleep(.5)
        keys("!Return")
        check("asked for the keyboard, Enter means no", answers == [False])
        answers.clear()
        ui.ask("Send this?", answers.append)
        ui.answered(True)
        time.sleep(.3)
        check("a spoken yes", answers == [True])
        if mouse:
            ui.clear()
            time.sleep(.6)
            keys("m")
            check("still the user's", seen[-1].endswith("m"))
        x, y = (232, 200) if ui.kind == "x11" else (640, 400)          # where its window is
        ui.numbers([(x - 2, y - 20, 60, 40)])
        ui.mark((x - 32, y - 30, 100, 60), "here")
        time.sleep(.5)
        mouse.click(x, y)
        time.sleep(.3)
        check("a click goes through a number", seen[-1] == "pressed")
        ui.clear()
        # moved by hand
        kept = {}
        ui.on_setting = kept.__setitem__
        ui.show("done", text="Drag me", stay=0)
        time.sleep(.8)
        g = ui._bar.win.get_screen()
        W, H = g.get_width(), g.get_height()
        x, y = W // 2, H - 26 - 28
        mouse.drag([(x, y), (x - 100, y - 200), (150, 120)], .8)
        time.sleep(.6)
        s = (kept.get("spots") or {}).get((kept.get("spots") or {}).get("last"), {})
        check(f"dragged to the top left, it stays there: {s}", s.get("side") == -1 and s.get("top") and abs(s["y"] - (120 - 28)) < 12)
        ui.show("hidden")
        time.sleep(.5)
        ui.show("done", text="Drag me", stay=0)
        time.sleep(.5)
        mouse.drag([(150, 120), (W // 2, H // 2), (W // 2, H - 100)], .8)
        time.sleep(.6)
        s = (kept.get("spots") or {}).get((kept.get("spots") or {}).get("last"), {})
        check(f"and back down: {s}", s.get("side") == 0 and not s.get("top") and abs(s["y"] - 72) < 12)
    finally:
        ui.quit()


threading.Thread(target=play, daemon=True).start()
ui.run()
app.kill()
if keep:
    keep.kill()
print("all well" if not bad else f"{len(bad)} went wrong")
sys.exit(bool(bad))
