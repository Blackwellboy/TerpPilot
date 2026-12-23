"""Pictures of real things: python lab/picture_test.py                       checks, no model and nothing on the screen
                            python lab/picture_test.py ask [a cat, a ship]   the model in the setup draws them, onto one sheet to look at
                            python lab/picture_test.py sheet FILE ...        the same for answers that were saved before

No check here can tell whether a mouse looks like a mouse. The sheet is for looking at.
"""
import io
import math
import re
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import scene
import strokes
from pc import Trouble

OUT = Path(__file__).resolve().parent.parent / "data/work/pictures"
SUBJECTS = "a mouse, a cat, a dog, a horse, an elephant, a bird on a branch, a fish, a butterfly, a woman waving, a pirate, a house, a tree, a flower, a car, a bicycle, a sailing ship, a guitar, a slice of pizza, a robot, a computer mouse"
MOUSE = """plan | from the side, facing right; round grey body, big round pink ear, long thin pink tail curving behind, pink nose; body around 430 460, head around 680 380
tail | curve 240 470 150 520 90 460 40 380 | pink | thick 10
body | ellipse 430 460 230 150 | grey
back leg | ellipse 330 600 50 30 | grey
front leg | ellipse 560 600 45 28 | grey
head | ellipse 680 380 150 120 | grey
ear | circle 650 270 70 | pink
eye | circle 720 355 16 | black
nose | circle 825 415 18 | pink
whisker top | curve 800 425 900 405 960 420 | black | thick 4
whisker bottom | curve 800 440 900 445 960 470 | black | thick 4
ground | curve 40 630 500 630 960 630 | green | thick 10"""
EXPECT = [((400, 460), (169, 173, 181)), ((650, 240), (247, 168, 184)), ((720, 355), (38, 38, 43)), ((825, 415), (247, 168, 184))]        # body, ear, eye, nose
SIZE = (1000, 700)


def rendered(text, size=SIZE):
    """The answer of a model as it comes out in Paint, and the lines that could not be used."""
    ink, groups, lost = scene.Scene(dict(screen=(0, 0, *size)), 1.0, dict(screen=(1000, round(1000 * size[1] / size[0])))), [], []
    for line in text.splitlines():
        got = ink.place(scene.drawn(line))
        groups += got
        if line.strip() and not got and not line.lstrip().startswith("plan"):
            lost.append(line)
    return scene.laid(scene.sheet(size), strokes.painted(groups, size))[0], lost


def sheet(answers, name="sheet.png"):
    OUT.mkdir(parents=True, exist_ok=True)
    across = min(4, len(answers))
    page = Image.new("RGB", (across * 500, math.ceil(len(answers) / across) * 380), "#ccc")
    for i, (what, text, note) in enumerate(answers):
        image, lost = rendered(text)
        x, y = i % across * 500, i // across * 380
        page.paste(image.resize((496, 347)), (x, y + 30))
        ImageDraw.Draw(page).text((x + 8, y + 6), f"{what}  {note}" + (f"  {len(lost)} lines unread" if lost else ""), fill="black", font=ImageFont.load_default(15))
        for line in lost:
            print(f"unread in {what}: {line[:150]}")
    page.save(OUT / name)
    print(OUT / name)


def ask(subjects):
    from host import Mind
    mind, answers = Mind("thinker", swift=True), []
    mind.ready()
    for what in subjects:
        got, began, first = [], time.perf_counter(), []

        def feed(more):
            got.append(more)
            if not first and len("".join(got).split("\n")) > 2:
                first.append(time.perf_counter() - began)
        mind.ask(scene.PICTURE % dict(what=f'"{what}"', W=1000, H=700), feed)
        shapes = [s for line in "".join(got).splitlines() for s in scene.drawn(line)]
        if late := scene.eyeless(shapes):
            got.append("\n")
            mind.ask(scene.EYES, feed)
        text = "".join(got)
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / (re.sub(r"\W+", "-", what) + ".txt")).write_text(text, "utf-8")
        answers.append((what, text, f"first {first[0] if first else 0:.1f} s, all {time.perf_counter() - began:.1f} s" + (", asked for eyes" if late else "")))
        print(*answers[-1][::2], sep=": ")
    mind.close()
    sheet(answers)


# ---- checks -----------------------------------------------------------------
def near(image, x, y, color, off=30):
    return max(abs(a - b) for a, b in zip(image.getpixel((round(x), round(y))), color)) < off


def a_mouse_in_colour():
    image, lost = rendered(MOUSE)
    pen = image.convert("L")
    return not lost and all(near(image, *at, color) for at, color in EXPECT) and pen.getpixel((5, 5)) == 255


def later_parts_cover_earlier():
    image, _ = rendered("back | circle 500 350 200 | red\nfront | circle 500 350 100 | white")
    return near(image, 500, 350, (255, 255, 255)) and near(image, 350, 350, (229, 72, 77))


def every_shape():
    for d in ("circle 500 350 90", "ellipse 500 350 90 60 30", "box 410 260 180 180 20", "poly 400 250 600 250 500 450", "blob 400 300 500 250 600 300 600 420 400 420", "path M400 250 L600 250 L600 450 L400 450 Z", "M400 250 C 600 200 700 500 500 450 S 380 400 400 250", "circle(500, 350, 90)", "Circle: 500,350,90"):
        image, lost = rendered(f"thing | {d} | blue")
        if lost or not near(image, 500, 340, (74, 144, 217)):
            return d
    for d in ("curve 200 350 500 350 800 350", "line 200 350 800 350", "path M200 350 L800 350"):
        if not near(rendered(f"thing | {d} | blue | thick 30")[0], 500, 350, (74, 144, 217)):
            return d
    return True


def both_sides():
    image, _ = rendered("eyes | circle 400 300 20 | black | mirror 500")
    return near(image, 400, 300, (38, 38, 43)) and near(image, 600, 300, (38, 38, 43))


def colours():
    p = scene.paint
    return (p("light grey") == p("pale gray") and p("dark blue") == p("navy") and p("#102030") == (16, 32, 48) and p("mirror 500") is None and p("charcoal") == p("dark grey"))


def garbled_lines():
    good = [("```", 0), ("plan | a cat | sitting", 0), ("Here is your cat:", 0), ("| ear | circle 1 2 3 | grey |", 1), ("- ear | circle 1 2 3 | grey", 1), ("none", 0),
            ('{"draw":[{"k":"free","points":[[1,2],[3,4]]},{"k":"path","d":[["M1 2 L3 4","red"]]}]}', 2), ('{"draw":[{"k":"free","points":[[1,2],[3,4]]},{"k":"path","d":[["M1 2 L3 4","red"]}]}', 1)]
    wrong = [line for line, n in good if len(scene.drawn(line)) != n]
    return wrong or rendered("ear | circle 1 | grey\nnose | poly | red\neye | circle 500 350 40 | black")[1] == ["ear | circle 1 | grey", "nose | poly | red"]


def eyes_are_asked_for():
    names = lambda *n: scene.eyeless([dict(part=x) for x in n])
    return names("body", "head", "tail") and names("face", "eyebrows") and not names("head", "left eye") and not names("body", "headlight") and not names("head", "sunglasses") and not names("wheels")


class Page(strokes.Strokes):
    """Paint without Paint: a white page that takes a paste, and is as slow to notice little ones as the real one."""
    def __init__(self, answers, zoom=1.0):
        self.answers, self.host, self.pages, self.zoom, self.asked, self.pastes = answers, self, [], zoom, [], []
        self.halt, self.now, self.shown = False, np.full((700, 1000, 3), 255, np.uint8), 0
        self.desktop = type("D", (), dict(open=lambda s, name: type("W", (), dict(at=dict(window_id=1)))()))()
        self.steps, self.lands = [], True           # steps: how the page looked before each one, for Paint's own undo
    def brain(self, name): return self
    def log(self, *a, **k): pass
    def going(self): pass
    def let_go(self, window): pass
    def still(self, h, page): return self.now
    def sheet(self, window): return self.now, (0, 0, 1000, 700), self.zoom
    def ask(self, text, feed):
        self.asked.append(text)
        for line in self.answers.pop(0).splitlines(True):
            feed(line)
            time.sleep(.01)
    def lay(self, h, png, before, page):
        paper = Image.fromarray(before)
        top, out = Image.open(io.BytesIO(png)), io.BytesIO()
        top.resize([round(v * self.zoom) for v in top.size]).save(out, "PNG")        # a page he has zoomed out of shows it smaller
        new, much = scene.laid(paper, out.getvalue())
        self.pastes.append(much)
        if self.lands or much > 40:
            self.steps.append(self.now)
            self.now = np.asarray(new)
        if much <= 40:
            raise Trouble("Paint did not take the drawing")
        return self.now


def small_eyes_get_there():
    """Two little dots changed too few pixels, so the paste was taken for a failure and the drawing ended there."""
    page = Page(["plan | a face\nhead | circle 500 350 200 | yellow\npupils | circle 450 300 2 | black | mirror 500 | plain\n"], .5)
    page.paint(None, "a face")
    return 0 < page.pastes[-1] <= 40 and page.pages[0][1] == len(page.pastes)


def undo_leaves_his_own_step(lands):
    """He drew a line himself, then came a drawing that ends in a tiny paste. Taking the drawing back must not take his line."""
    page = Page(["plan | a face\nhead | circle 500 350 200 | yellow\npupils | circle 450 300 2 | black | mirror 500 | plain\n"], .5)
    page.lands = lands
    page.steps, page.now = [page.now], page.now.copy()
    page.now[690:694, 10:200] = 0
    his = page.now
    page.paint(None, "a face")
    counted, landed, real = page.pages[0][1], len(page.steps) - 1, (strokes.picture, strokes.u)
    if len(page.pastes) < 2 or not 0 < page.pastes[-1] <= 40:
        return f"no tiny paste to test with: {page.pastes}"

    def back(*a):
        page.now = page.steps.pop()
    try:
        strokes.picture = lambda h: (page.now, (0, 0))
        strokes.u = type("U", (), dict(IsWindow=lambda s, h: True, PostMessageW=back))()
        again = list(page.pages)
        page.unpaint(0)
        good = page.now is his
        if good and not lands:              # and with a count that is one too high it still stops in time
            page.steps, page.now = [page.steps[0], his], again[0][4]
            page.pages = [(again[0][0], counted + 1, *again[0][2:])]
            page.unpaint(0)
            good = page.now is his
    finally:
        strokes.picture, strokes.u = real
    return good and counted == landed or f"{counted} counted, {landed} landed, his line {'kept' if good else 'lost'}"


def undo_after_a_tiny_paste_that_landed(): return undo_leaves_his_own_step(True)
def undo_after_a_tiny_paste_that_did_not(): return undo_leaves_his_own_step(False)


def eyes_that_were_forgotten():
    page = Page(["plan | a face\nhead | circle 500 350 200 | yellow", "eyes | circle 450 300 30 | black | mirror 500"])
    page.paint(None, "a face")
    dark = (page.now.max(2) < 60).sum()
    return page.asked[1:] == [scene.EYES] and dark > 1500


def parts_on_the_screen():
    """The same answer over the screen: every part in one go, not half a second apart, and the lesson ends."""
    from draw import Lesson
    put, done = [], threading.Event()
    host = type("H", (), dict(brain=lambda s, k: s, log=lambda s, *a, **k: done.set(), ask=lambda s, text, feed, picture=None: [feed(MOUSE[i:i + 7]) for i in range(0, len(MOUSE), 7)]))()
    pen = type("P", (), dict(host=host, batch=1, put=lambda s, groups, at, **k: put.extend(groups), closed=False))()
    began = time.perf_counter()
    Lesson(pen, "a mouse", None, dict(scale=1.0, w=1920, h=1080), space=(600, 200, 700, 600)).start()
    return done.wait(4) and time.perf_counter() - began < 1.5 and len(put) == len(MOUSE.splitlines()) - 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["ask"]:
        ask([s.strip() for s in (" ".join(sys.argv[2:]) or SUBJECTS).split(",")])
    elif sys.argv[1:2] == ["sheet"]:
        sheet([(Path(f).stem, Path(f).read_text("utf-8"), "") for f in sys.argv[2:]])
    else:
        bad = 0
        for test in (a_mouse_in_colour, later_parts_cover_earlier, every_shape, both_sides, colours, garbled_lines, eyes_are_asked_for, small_eyes_get_there, undo_after_a_tiny_paste_that_landed, undo_after_a_tiny_paste_that_did_not, eyes_that_were_forgotten, parts_on_the_screen):
            try:
                r = test()
            except Exception as e:
                r = repr(e)
            good = r is True or isinstance(r, np.bool_) and bool(r)
            bad += not good
            print("ok  " if good else "FAIL", test.__name__.replace("_", " "), "" if good else r)
        sys.exit(bool(bad))
