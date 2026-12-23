"""Drawing in Paint: when it is meant, what goes onto the page, and taking it back. The Paint here is a pretend one: nothing opens, and the clipboard is left alone.

    python lab/easel_test.py
"""
import io
import json
import sys
from types import SimpleNamespace as Fake

from here import ROOT
sys.path[:0] = [ROOT]

import page                                                             # noqa: E402, F401  before comtypes
import numpy as np                                                      # noqa: E402
from PIL import Image                                                   # noqa: E402
import draw                                                             # noqa: E402
import easel                                                            # noqa: E402
import scene                                                            # noqa: E402
import strokes                                                          # noqa: E402
import undo                                                             # noqa: E402
from pc import Trouble                                                  # noqa: E402

good = bad = 0


def check(name, ok, more=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else more, flush=True)


CAT = """plan | sitting, facing you; face around 500 250
tail | curve 640 560 760 500 740 380 | orange | thick 34
body | blob 500 330 610 420 640 600 500 660 360 600 390 420 | orange
head | circle 500 250 130 | orange
ears | poly 400 180 410 70 480 135 | orange | mirror 500
garbled | circle 3 | red
eyes | circle 455 240 16 | black | mirror 500
"""


class Paint:
    """A window with a white page in it. It takes pictures from the pretend clipboard, and one step back at a time."""
    hwnd, at, title = 77, dict(window_id=77), "Untitled - Paint"

    def __init__(self, deaf=False):
        self.image, self.back, self.deaf, self.clip = np.full((700, 1000, 3), 240, np.uint8), [], deaf, None
        self.image[100:650, 50:950] = 255
        self.rows = {0: dict(role="Pane", frame=dict(x=40, y=90, w=920, h=570), actions=["scroll"])}

    def read(self):
        return self

    def post(self, hwnd, message, what, _):
        if what == 0xE125 and not self.deaf:
            self.back.append(self.image.copy())
            top = np.asarray(Image.open(io.BytesIO(self.clip)).convert("RGBA")).astype(float)
            h, w = min(top.shape[0], 550), min(top.shape[1], 900)
            part, a = self.image[100:100 + h, 50:50 + w], top[:h, :w, 3:] / 255
            self.image = self.image.copy()
            self.image[100:100 + h, 50:50 + w] = part * (1 - a) + top[:h, :w, 2::-1] * a
        if what == easel.UNDO and self.back:
            self.image = self.back.pop()


class Clip:
    QUIET = {}
    __enter__ = lambda me: me
    __exit__ = lambda me, *_: None

    def fill(self, things):
        now.clip = things[0][1]


def host(goal, answer=CAT):
    asked = []

    def ask(what, feed, picture=None):
        asked.append(what)
        feed(answer if len(asked) == 1 else "none\n")
    h = Fake(goal=goal, said=goal, shown=0, asked=asked, log=lambda *a, **k: None, push=lambda **k: None, brain=lambda name: Fake(ask=ask, warm=int), desktop=Fake(open=lambda name: opened.append(name) or now), terppilot=Fake())
    h.strokes = strokes.Strokes(h)
    return h


def meant():
    win = lambda k: Fake(at=dict(window_id=k))
    yes = [("draw me a picture of a mouse On paint.", "Chrome_WidgetWin_1"), ("Open Paint and draw me a mouse", "MSPaintApp"), ("draw a cat", "MSPaintApp"), ("draw a cat in MS Paint", None)]
    no = [("draw a cat", "Chrome_WidgetWin_1"), ("draw a cat on my screen", "MSPaintApp"), ("draw a cat", None), ("draw a man with paint brushes", "Notepad")]
    for t, k in yes + no:
        check(f"{t!r} with {k} in front", easel.Easel.meant(k and win(k), t) == ((t, k) in yes))
    for t in ("now draw a tree in Paint", "draw me a tree with apples", "draw a tree on a hill", "draw a flowchart of a build in Paint"):
        check(f"no diagram over the screen: {t!r}", not strokes.asked(t))
    check("but these are", strokes.asked("draw a tree of the cat family") == "the cat family (as a tree)" and strokes.asked("draw me a diagram of how DNS works") == "how DNS works")


def shapes():
    wide, high = 1200, 800
    given = easel.Easel.even([dict(k="ellipse", x=300, y=300, w=400, h=400, tone="red", fill=False), dict(k="line", **{"from": [0, 950], "to": [1000, 950]})], wide, high)
    ink = easel.Page(dict(screen=(0, 0, wide, high)), 1.0, dict(screen=(1000, 1000)))
    im = np.asarray(Image.open(io.BytesIO(easel.painted(ink.place(given), (wide, high)))).convert("RGBA")).astype(int)
    red, black = (im[..., 3] > 128) & (im[..., 0] - im[..., 2] > 90), (im[..., 3] > 128) & (im[..., :3].max(2) < 90)
    ys, xs = np.nonzero(red)
    check("a circle is round and where it belongs", abs(np.ptp(xs) - np.ptp(ys)) < 12 and abs(xs.mean() - 600) < 20 and abs(ys.mean() - 400) < 20)
    check("what has no colour is black on paper, and the rest is clear", black.sum() > 1000 and (im[..., 3] == 0).mean() > .9)
    parts = [s for line in CAT.splitlines() for s in easel.drawn(line)]
    check("a picture in plain lines, without its plan", [p["part"] for p in parts] == ["tail", "body", "head", "ears", "garbled", "eyes"], parts)
    check("a garbled part does not take the others with it", len(easel.Page(dict(screen=(0, 0, 900, 600)), 1.0, dict(screen=(1000, 700))).place(parts)) == 5)
    check("a head without eyes is noticed", easel.eyeless(parts[:4]) and not easel.eyeless(parts))


def drawing():
    global now
    for what, goal, window, step in (("Paint in front", "draw a cat", True, dict(do="sketch", picture="a cat")), ("named, another window in front", "draw a cat in Paint", False, dict(do="sketch", picture="a cat")),
                                     ("the planner chose draw", "draw a cat in Paint", True, dict(do="draw", picture="a cat")), ("plain shapes", "draw a red circle in Paint", True, dict(do="sketch", scene=[dict(k="ellipse", x=300, y=300, w=400, h=400, tone="red")])),
                                     ("plain shapes, the planner chose draw", "draw a red circle", True, dict(do="draw", shapes=[dict(k="ellipse", x=300, y=300, w=400, h=400, tone="red")]))):
        now, h = Paint(), host(goal)
        opened.clear()
        clean, front = now.image.copy(), now if window else None
        if step["do"] == "draw":
            d = draw.Draw.__new__(draw.Draw)
            d.host = h
            d.serve(step, front)
            told = d.told(step)
        else:
            h.strokes.serve(step, front)
            told = h.strokes.told(step)
        changed = (np.abs(now.image.astype(int) - clean).max(2) > 60)
        check(f"{what}: it is on the page", changed[100:650, 50:950].sum() > 1000 and not changed[:100].any() and "in Paint" in told and opened == ([] if window else ["Paint"]), (changed.sum(), told, opened))
        kept = []
        undo.by_addon(Fake(past=Fake(add=lambda kind, say, back, **k: kept.append(back)), serve=lambda s, w: h.strokes.serve(s, w)), step, front, step["do"], "")
        kept[0]()
        check(f"{what}: and off it again, all of it", (now.image == clean).all() and not now.back, len(now.back))
    now, h = Paint(), host("draw a cat")
    now.image[120:640:24, 60:940] = now.image[120:640, 60:940:24] = 0
    clean = now.image.copy()
    for name, prepare in (("a full page is not drawn over", lambda: None), ("a Paint that takes nothing is no drawing", lambda: setattr(now, "deaf", True))):
        if "takes" in name:
            now = Paint()
            clean = now.image.copy()
        prepare()
        try:
            h.strokes.serve(dict(do="sketch", picture="a cat"), now)
            said = "done"
        except Trouble as e:
            said = str(e)
        check(name, said != "done" and (now.image == clean).all() and not h.strokes.easel.pages, said)
    now, h = Paint(), host("draw a cat")
    h.strokes.serve(dict(do="sketch", picture="a cat"), now)
    now.image = now.image.copy()
    now.image[600:640, 60:120] = 0
    his = now.image.copy()
    try:
        h.strokes.serve(dict(do="drag", act="undo", mine=True), now)
        said = "done"
    except Trouble as e:
        said = str(e)
    check("what he drew since is not taken back", "has changed since" in said and (now.image == his).all(), said)
    check("undo that means the drawing", h.strokes.quick("undo that", now) == dict(do="drag", act="undo", mine=True))
    try:
        host("draw a cat").strokes.serve(dict(do="sketch", picture="a cat"), Fake(at=dict(window_id=5), title="x", rows={}))
        said = "done"
    except Trouble as e:
        said = str(e)
    check("not asked for in Paint: over the screen", "use draw" in said, said)
    try:
        h.strokes.serve({"do": "drag", "points": [[1, 1], [9, 9]]}, now)
        said = "done"
    except Trouble as e:
        said = str(e)
    check("a stroke that Paint would ignore is not tried", "takes no strokes" in said, said)


if __name__ == "__main__":
    opened, now = [], None
    easel.kind = strokes.kind = lambda h: "MSPaintApp" if h == 77 else h
    easel.picture, easel.Clip = lambda h: (now.image, (0, 0)), Clip
    easel.u = Fake(PostMessageW=lambda *a: now.post(*a), IsWindow=lambda h: True, RegisterClipboardFormatW=lambda n: 1)
    strokes.gaming.closed = lambda h: None
    strokes.Strokes.warm = lambda me: None
    for f in (meant, shapes, drawing):
        f()
    print(f"{good} good, {bad} bad")
    sys.exit(bool(bad))
