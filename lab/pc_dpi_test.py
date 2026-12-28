"""Screens that are not like the one this was made on (one screen, 150%): scaling up to 300%, a screen with another scaling, a taskbar at the top.

    python lab/pc_dpi_test.py      with stand-ins for what Windows says about the screens. Changes nothing on this PC
"""
from here import ROOT
import base64, ctypes, os, sys, types
from ctypes import wintypes as w
import cv2, numpy as np; sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding="utf-8")
import native, page, pc, pilot, sight, system, teach
import win32gui
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class Fake:
    """Says what it is told to say. The rest is asked of the real one."""
    def __init__(self, real=None, **has): self.__dict__.update(has); self.real = real
    def __getattr__(self, name): return getattr(self.real, name)


dpi, own, real = [96], [96], ctypes.windll.shcore          # the scaling of the screen, and what Windows says about the window
def told(handle, kind, x, y): x._obj.value = y._obj.value = dpi[0]; return 0
ctypes.windll.shcore = Fake(real, GetDpiForMonitor=told)
U = Fake(native.u, GetDpiForWindow=lambda h: own[0], MonitorFromWindow=lambda h, n: 1, MonitorFromPoint=lambda p, n: 1)
native.u = pilot.native.u = sight.u = U


def at(screen, window=None): dpi[0] = round(96 * screen); own[0] = round(96 * (window or screen))


# an app that took the scaling of the moment he signed in
for screen, window, want in ((1.5, 1.5, 1), (3, 3, 1), (2, 1, 2), (2.25, 1.5, 1.5), (3, 1.5, 2), (1, 1.5, 1)):
    at(screen, window); check(f"an app at {window:.0%} on a screen at {screen:.0%} is blown up {want} times", native.stretch(5) == want, native.stretch(5))
own[0] = 0; check("a window that is gone is not", native.stretch(5) == 1)
at(2.25, 1.5); check("  and is as large as its screen shows it", native.zoom(5) == 2.25, native.zoom(5))
small = np.full((300, 450, 3), 0, np.uint8); small[:200, :300] = 240; small[50:60, 20:90] = 10          # 200 x 300 of its own pixels, in the corner of 300 x 450
r = dict(ok=True, image=base64.b64encode(cv2.imencode(".png", small)[1]).decode(), text="")
image, _, k, size = sight.capture(types.SimpleNamespace(at=dict(pid=1, window_id=5), hands=types.SimpleNamespace(call=lambda *a, **b: r)))
check("  its picture is cut to what is in it, and the places in it count in its own pixels", (image.shape[:2], k, size) == ((200, 300), 1.5, 1.5), (image.shape, k, size))
at(2, 1); small = np.zeros((400, 600, 3), np.uint8); small[:200, :300] = 240; small[50, 20:90] = 10; r["image"] = base64.b64encode(cv2.imencode(".png", small)[1]).decode()
image, _, k, size = sight.capture(types.SimpleNamespace(at=dict(pid=1, window_id=5), hands=types.SimpleNamespace(call=lambda *a, **b: r)))
check("  one that ignores scaling: as ever", (image.shape[:2], k, size) == ((200, 300), 2, 1), (image.shape, k, size))

# a message with two buttons, 400 x 280 points, of an old program. It has nothing to say but that, so its picture is not read
def paints(wide, high, screen, window):
    at(screen, window); native.inside, native.kind = lambda h: (0, 0, round(wide * screen), round(high * screen)), lambda h: "ThunderRT6FormDC"
    x = pilot.Window.__new__(pilot.Window); x.at = dict(pid=1, window_id=5); x.rows = {i: dict(role="Button", label=n, frame=dict(x=0, y=0, w=75, h=23)) for i, n in enumerate(("Yes", "No"))}
    return bool(x.paints(()))
kept = native.inside, native.kind
for screen in (1, 1.5, 2, 3): check(f"a small message of a program that ignores scaling is not taken for a painted window at {screen:.0%}", not paints(400, 280, screen, 1))
check("  and a large painted one still is, at 100% and at 300%", paints(900, 600, 1, 1) and paints(900, 600, 3, 1) and paints(900, 600, 3, 3))
native.inside, native.kind = kept

walk, page.client, clear = page.client, lambda: types.SimpleNamespace(RawViewWalker=types.SimpleNamespace(GetParentElement=lambda el: None)), page.knobs.clear_view
page.knobs.clear_view = lambda *a: False
# a list with one Delete in each row, 390 points right of the number that tells them apart
def orders(k):
    rows = []
    for n in range(3):
        y = round(k * 40 * n)
        rows += [dict(id=2 * n, role="Text", label=f"Order 104{n}", hint="", at=(0, y, round(90 * k), y + round(20 * k))), dict(id=2 * n + 1, role="Button", label="Delete", hint="", at=(round(480 * k), y, round(530 * k), y + round(20 * k)))]
    return rows, [r for r in rows if r["role"] == "Button"]
for screen in (1, 1.25, 1.5, 2, 2.5, 3):
    at(screen); rows, alike = orders(screen); got = teach.side(alike[1], rows, alike); check(f"which Delete he showed is told by its row at {screen:.0%}", got == ["Order 1041"], got)
    beside = dict(rows[2], at=(round(150 * screen), *rows[2]["at"][1:2], round(180 * screen), rows[2]["at"][3])); got = teach.near(alike[1], [alike[1], beside]); check("  and words 300 points beside it are next to it", got == ["order"], got)
at(1); rows, alike = orders(1); check("  what is further away than that at 100% counts no more than before", teach.near(alike[1], [alike[1], dict(rows[2], at=(-200, 40, -100, 60))]) == [])

# a tick box drawn by the page, 24 points, over the real one, which is 1 point large
def ticked(k, side=24):
    at(k); box = types.SimpleNamespace(left=600, top=600, right=600 + round(k), bottom=600 + round(k)); over = (600, 600, 600 + round(side * k), 600 + round(side * k))
    p = page.Page.__new__(page.Page); p.at, p.tabs, p.body, p.url, p.docs, p.hits, p.felt = dict(pid=1, window_id=5), [], [], "", [False], [], None
    p.first_line, p.point, p.loading, p.hover, p.lying, p.doc = lambda r: None, lambda r: (600, 600), lambda: 0, lambda x, y: None, lambda over: "", types.SimpleNamespace(CurrentBoundingRectangle=types.SimpleNamespace(left=0, top=0, right=3000, bottom=2000))
    p.lands = lambda box, x, y: [over]
    try: return p.reach(dict(web=True, label="Remember me", role="CheckBox", el=types.SimpleNamespace(CurrentBoundingRectangle=box)), False)
    except pilot.Stop as e: return str(e)
for screen in (1, 1.5, 2, 3): check(f"a tick box that the page draws itself can be pressed at {screen:.0%}", ticked(screen) == (600, 600), ticked(screen))
check("  something larger over it is still in the way, at 100% and at 300%", all("lies over" in str(ticked(k, 60)) for k in (1, 3)), (ticked(1, 60), ticked(3, 60)))
page.client, page.knobs.clear_view = walk, clear

# a full size window in a saved layout, with the taskbar at the top (48) or on the left (62), also on a screen left of the main one
def layout(taskbar, x0=0, tool=False):
    all_, work = w.RECT(x0, 0, x0 + 1920, 1080), w.RECT(x0 + taskbar[0], taskbar[1], x0 + 1920, 1080)
    where, saved = [x0 + 300, 200, x0 + 1100, 800], {}
    off = (0, 0) if tool else taskbar
    win32gui.GetWindowPlacement = lambda h: (0, 3, (-1, -1), (-1, -1), tuple(v - off[i % 2] for i, v in enumerate(where)))
    pc.screens, pc.screen_of = lambda: [(1, all_, work, True)], lambda h: 1
    system.u = Fake(kept[0], IsIconic=lambda h: 0, IsZoomed=lambda h: 1, GetWindowLongW=lambda h, n: 0x80 if tool else 0)
    s = system.System.__new__(system.System); s.windows, s.app, s.kept, s.save = lambda: [(7, 1, "x", "One")], lambda x: "one", dict(layouts=saved), lambda: None
    s.keep_layout(None, "work"); b = saved["work"][0]["box"]; wide, high = work.right - work.left, work.bottom - work.top
    return [work.left + round(b[0] * wide), work.top + round(b[1] * high), work.left + round(b[2] * wide), work.top + round(b[3] * high)] == where or b
kept = system.u, pc.screens, pc.screen_of, win32gui.GetWindowPlacement
for name, *a in (("at the bottom", (0, 0)), ("at the top", (0, 48)), ("on the left", (62, 0)), ("at the top of a screen left of the main one", (0, 48), -1920), ("at the top, a tool window", (0, 48), 0, True)):
    check(f"a layout knows where a full size window was before, taskbar {name}", layout(*a) is True, layout(*a))
system.u, pc.screens, pc.screen_of, win32gui.GetWindowPlacement = kept

print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(bool(bad) or not good)
