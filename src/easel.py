"""Drawing on the page inside Paint. "Open Paint and draw a mouse" means that page, and not the screen in front of it.

Today's Paint ignores posted strokes, but it takes a picture from the clipboard in the background, and what is clear in it stays clear.
So the drawing goes in piece by piece while the model still writes it, over nothing that is there, and can be taken back.
"""
import io
import json
import math
import queue
import re
import threading
import time

import numpy as np

import scene
from brain import Refused
from native import kind, u, w
from pc import Trouble
from pilot import Stop
from scene import TONE_WORDS, arc, name_of, round_box, smooth, svg, wide
from strokes import FILL, INK, Clip, empty, picture

PAINT = "MSPaintApp"
INTO = re.compile(r"\b(?:in|on|into|onto|inside|with|using)(?: of)? (?:the |my )?(?:ms |microsoft )?paint\b(?! ?brush)", re.I)
OPEN = re.compile(r"\b(?:open|start|launch|run|pull up|bring up|get)(?: up)?(?: me)? (?:the |my )?(?:ms |microsoft )?paint\b(?! ?brush)", re.I)
OVER = re.compile(r"\b(?:on|over|across) (?:the|my) (?:screen|desktop)\b", re.I)
UNDO = 0xE12B                                                           # Edit, Undo, by Paint's own number

PICTURE = """You draw pictures as a children's book illustrator does: simple bold shapes in flat colours with a dark outline, and everyone sees at once what it is.

One part a line, from the back to the front, because a later part covers what is under it:
name | shape | colour

Shapes, in units, y runs down:
circle X Y R
ellipse X Y RX RY, and a fifth number turns it, in degrees clockwise
box X Y WIDTH HEIGHT, and a fifth number rounds its corners
poly X Y X Y X Y ...    straight sides, closed
blob X Y X Y X Y ...    a soft closed outline through 5 to 14 points, in order around it: bodies, heads, leaves, hair
curve X Y X Y X Y ...    a flowing open line through 3 to 8 points: tails, smiles, whiskers, stems
text X Y HEIGHT words    X Y is the middle of the words; only when words are asked for
Colours: black white grey brown tan pink red orange yellow green blue purple, also light or dark, such as light blue. Every closed shape is filled with its colour and gets its outline by itself.
After the colour: "thick 20" makes a curve that wide, for tails, legs, arms and stems. "mirror 500" draws the part a second time, flipped over the upright line x = 500: eyes, ears, arms, wheels. "plain" leaves the outline off: spots, cheeks, shine, and to join two parts into one.

First comes one line that starts with "plan |": the view that shows it best (animals from the side or sitting and facing you, people from the front, vehicles from the side), then the features that tell it from everything similar, and where the main parts go. Then draw every one of those features. 10 to 22 parts. Make what is typical big. Everything holds together: a tail, leg, arm, neck or handle begins inside the part it belongs to, and the head overlaps the body. A face gets eyes, each a white shape with a black pupil in it or one big black dot with a small white glint, and a nose and mouth of its kind. Fill the space, and keep every number inside it.

A penguin, in a space of 1000 by 700:
plan | from the front; black egg body, white belly, orange beak and feet, flippers out; body around 500 380, face around 500 210
feet | ellipse 430 645 70 24 | orange | mirror 500
flippers | blob 345 300 270 400 240 490 290 480 360 400 | dark grey | mirror 500
body | blob 500 60 620 110 665 260 690 430 640 590 500 645 360 590 310 430 335 260 380 110 | dark grey
belly | ellipse 500 440 130 180 | white
face | ellipse 452 210 68 74 | white | mirror 500
middle of the face | ellipse 500 235 56 40 | white | plain
eyes | circle 458 200 19 | black | mirror 500
glints | circle 464 193 6 | white | plain | mirror 500
cheeks | circle 418 252 16 | pink | plain | mirror 500
beak | poly 462 235 538 235 500 285 | orange

A pickup truck, in a space of 1000 by 700:
plan | from the side, driving right; cab with a window in the middle, open bed behind, bonnet in front, two big wheels; body from x 90 to 910, wheels on y 540
bed | box 90 330 400 190 14 | red
cab | poly 440 520 440 170 640 170 730 340 730 520 | red
bonnet | box 700 335 210 185 30 | red
window | poly 480 210 620 210 685 340 480 340 | light blue
door | box 475 355 190 150 10 | red
door handle | box 490 385 45 12 6 | black
bumper | box 880 480 50 35 10 | grey
headlight | ellipse 890 390 18 26 | yellow
tyres | circle 260 540 88 | black | mirror 505
hubs | circle 260 540 42 | light grey | mirror 505
road | curve 50 632 500 630 950 632 | grey | thick 8

Answer with such lines only, no other words, no code fence. Now draw this, in a space of %(W)d by %(H)d: %(what)s
Your reply starts right now with: plan |"""
EYES = """There is a head but there are no eyes in what you drew. If it has a face, write the lines for its eyes, in the same way and in the right place on that head, and nothing else. If it is a thing without a face, write only: none"""
PAINTS = dict(black="#26262b", white="#ffffff", grey="#a9adb5", brown="#9a6338", tan="#e3bd8b", pink="#f7a8b8", red="#e5484d", orange="#f58a2c", yellow="#ffd23f", green="#58b368", blue="#4a90d9", purple="#9068c8")
LIKE = dict(gray="grey", silver="grey", gold="yellow", golden="yellow", violet="purple", lilac="purple", lime="green", teal="green", olive="green", cyan="blue", navy="dark blue", turquoise="blue", sky="light blue", beige="tan",
            cream="light yellow", ivory="white", skin="light tan", peach="light orange", amber="orange", magenta="pink", crimson="red", maroon="dark red", chestnut="brown", charcoal="dark grey")
LINE = PAINTS["black"]
SORTS = re.compile(r"\s*(circle|ellipse|oval|box|rect|rectangle|poly|polygon|triangle|blob|curve|line|text|path|(?=[Mm]\s*[-\d]))\b[\s:(]*(.*)", re.S | re.I)
NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)"


# ---- a picture in plain lines -------------------------------------------------
def drawn(line):
    """The shapes in one line of an artist: parts of a picture as PICTURE asks for them, or JSON. What is garbled does not take the rest of the line with it."""
    fields = [f.strip(" \t`*") for f in line.strip().strip("|").split("|")]
    if "{" not in line:
        return [dict(k="art", part=fields[0], d=fields[1], look=" ".join(fields[2:]))] if len(fields) > 1 and SORTS.match(fields[1]) else []
    try:
        found = json.loads(line[line.index("{"):], strict=False)
        return found.get("draw") or []
    except ValueError:
        out, at = [], line.find('{"k"')
        while at >= 0:
            try:
                one, end = json.JSONDecoder(strict=False).raw_decode(line, at)
                out.append(one)
            except ValueError:
                end = at + 1
            at = line.find('{"k"', end)
        return out


def eyeless(shapes):
    """A picture with a head or a face whose parts have no eyes among them. Its own artist can say best whether that is right."""
    names = " , ".join(str(s.get("part") or "") for s in shapes if isinstance(s, dict)).casefold()
    return bool(re.search(r"\b(?:heads?|faces?|snout|muzzle)\b", names)) and not re.search(r"eye(?!brow|lash|lid)|pupil|glasses|goggles|visor|mask", names)


def paint(words):
    """The first colour in these words, as (r, g, b), or nothing."""
    words = str(words).casefold()
    if m := re.search(r"#([0-9a-f]{6})\b", words):
        return tuple(int(m[1][i:i + 2], 16) for i in (0, 2, 4))
    m = re.search(r"\b(?:(light|pale|dark|deep)[ -]?)?(%s)\b" % "|".join([*PAINTS, *LIKE]), words)
    if not m:
        return None
    if m[2] in LIKE:
        shade, _, name = LIKE[m[2]].rpartition(" ")
    else:
        shade, name = "", m[2]
    c = tuple(int(PAINTS[name][i:i + 2], 16) for i in (1, 3, 5))
    for how in (shade, m[1]):
        c = tuple(round(v + (255 - v) * .5) for v in c) if how in ("light", "pale") else tuple(round(v * .6) for v in c) if how in ("dark", "deep") else c
    return c


def sheet(size):
    from PIL import Image
    return Image.new("RGB", size, "white")


def laid(paper, png):
    """This sheet with the picture on it, and how many of its pixels look clearly different now."""
    import io
    from PIL import Image, ImageChops
    top, new = Image.open(io.BytesIO(png)).convert("RGBA"), paper.copy()
    new.paste(top, (0, 0), top)
    r, g, b = ImageChops.difference(paper, new).split()
    return new, sum(ImageChops.lighter(ImageChops.lighter(r, g), b).histogram()[61:])


def place_of(paper, then, page, much):
    """Where in the window these two sheets differ: the page is at this place and enlarged this much."""
    from PIL import ImageChops
    a, b, x, y = ImageChops.difference(paper, then).getbbox()
    return max(page[0], int(page[0] + a * much) - 2), max(page[1], int(page[1] + b * much) - 2), min(page[2], int(page[0] + x * much) + 3), min(page[3], int(page[1] + y * much) + 3)


def closed(points):
    """The same soft line through some points as smooth() draws, but closed: no corner where it began."""
    p = [q for q, r in zip(points, points[1:] + points[:1]) if q != r]
    n = len(p)
    if n < 3:
        return points
    whole = smooth([p[-2], p[-1]] + p + [p[0], p[1]])
    a = next(i for i, q in enumerate(whole) if math.dist(q, p[0]) < 1e-6)
    b = max(i for i, q in enumerate(whole) if math.dist(q, p[0]) < 1e-6)
    return whole[a:b] + [p[0]]


class Page(scene.Scene):
    """The shapes that go over the screen, and the parts of a picture as PICTURE asks for them."""
    def place(self, shapes, find=None, avoid=()):
        out = []
        for s in shapes if isinstance(shapes, (list, tuple)) else [shapes]:
            if not isinstance(s, dict) or s.get("k") != "art":
                out += super().place([s], find, avoid)
                continue
            try:
                out.append(dict(id=None, k="art", parts=self.do_art(s)))
            except (ArithmeticError, AttributeError, IndexError, KeyError, TypeError, ValueError):      # one part a model garbled; the others still count
                pass
        return out

    def do_art(self, s):
        """One part of a picture: a shape in plain numbers, filled with its colour so that it covers what is behind it, and outlined."""
        m, look = SORTS.match(str(s["d"])), str(s.get("look") or "")
        sort, rest = (m[1] or "path").casefold(), m[2]
        v = [float(n) for n in re.findall(NUMBER, rest)]
        _, _, _, fw, fh = self.frame(s)
        ux, uy = self.unit(name_of(s))
        k, w, color = fw / ux, max(2.2 * self.scale, .0058 * min(fw, fh)), paint(look)
        tone, hexed = next((TONE_WORDS[t] for t in re.findall(r"[a-z]+", look.casefold()) if t in TONE_WORDS), "white"), lambda c: "#%02x%02x%02x" % c
        if sort == "text":
            words = re.sub(r"^(?:\s*,?\s*%s){3}\s*" % NUMBER, "", rest).strip(" \"'")
            x, y = self.xy(s, v[0], v[1])
            size = min(v[2] * k, .96 * fw * v[2] * k / wide(words, v[2] * k, 700))
            return [dict(p, col=hexed(color) if color else LINE) for p in self.text(x, y, [words], size, tone, weight=700)]
        points = list(zip(v[::2], v[1::2]))
        if sort in ("circle", "ellipse", "oval"):
            rx, ry, turn = v[2], v[3] if sort != "circle" and len(v) > 3 else v[2], math.radians(v[4]) if sort != "circle" and len(v) > 4 else 0
            found, shut = [[(v[0] + x * math.cos(turn) - y * math.sin(turn), v[1] + x * math.sin(turn) + y * math.cos(turn)) for x, y in arc(0, 0, rx, ry)]], True
        elif sort in ("box", "rect", "rectangle"):
            found, shut = [round_box(*v[:4], v[4] if len(v) > 4 else 0)], True
        elif sort in ("poly", "polygon", "triangle"):
            found, shut = [points + points[:1]], True
        elif sort == "path":
            found = svg(rest)
            shut = all(math.dist(line[0], line[-1]) < .06 * max(b - a for a, b in ((min(q), max(q)) for q in zip(*line))) for line in found)
        else:
            shut = sort == "blob" or len(points) > 3 and points[0] == points[-1]
            found = [closed(points) if shut else points if sort == "line" else smooth(points)]
        if flip := re.search(r"mirror(?:ed)?\D{0,6}(%s)?" % NUMBER, look):
            axis = float(flip[1]) if flip[1] else ux / 2
            found = found + [[(2 * axis - x, y) for x, y in line] for line in found]
        found = [[self.xy(s, *p) for p in line] for line in found if len(line) > 1]
        thick = re.search(r"(?:thick|wide|width)\D{0,6}(%s)" % NUMBER, look)
        thick = max(w, float(thick[1]) * k) if thick else w
        pen = lambda line, c, much, **more: dict(self.ink(line, tone, ms=240, **more), w=round(much, 2), col=c, rim="#ffffff" if c == LINE else LINE)
        if not shut:                          # a wide line gets an outline too, unless it is black itself
            c = hexed(color) if color else LINE
            return ([pen(found, LINE, thick + 2 * w)] if thick > 3 * w and c != LINE else []) + [pen(found, c, thick)]
        parts = [dict(self.fill(line, tone, 1), col=hexed(color), keep=max(color) - min(color) < 12 and (color[0] < 60 or color[0] > 240)) for line in found] if color else []
        return parts if parts and re.search(r"\bplain\b", look) else parts + [pen(found, LINE, w)]


# ---- what goes onto the page --------------------------------------------------
def sheet_of(image, box):
    """The white page inside this part of the window, as (x0, y0, x1, y1). What Paint shows around it is nearly white, but not quite."""
    a, b, x, y = (max(0, round(v)) for v in box)
    white = (image[b:y, a:x] > 252).all(2)
    if not white.any():
        raise Trouble("I do not see a white page in Paint")
    rows, columns = white.mean(1), white.mean(0)
    rows, columns = np.flatnonzero(rows > .5 * rows.max()), np.flatnonzero(columns > .5 * columns.max())
    return a + int(columns[0]), b + int(rows[0]), a + int(columns[-1]) + 1, b + int(rows[-1]) + 1


def painted(groups, size):
    """Shapes that scene.py has placed, as a PNG of this size that is clear wherever nothing is drawn. White ink is meant for a dark screen, so on paper it is black."""
    from PIL import Image, ImageDraw, ImageFont
    fine = 3                                    # drawn larger and made smaller again: smooth edges
    image = Image.new("RGBA", [fine * v for v in size], (255, 255, 255, 0))
    pen = ImageDraw.Draw(image)
    for p in (p for g_ in groups for p in g_["parts"]):
        if p["k"] == "text":
            pen.text((fine * p["x"], fine * p["y"]), p["v"], fill=p.get("col") or INK[p["c"]], font=ImageFont.truetype("segoeui.ttf", fine * p["s"]), anchor=dict(start="ls", middle="ms", end="rs")[p["at"]])
        if p["k"] not in ("ink", "fill"):
            continue
        for line in p["p"]:
            points = [(fine * a, fine * b) for a, b in zip(line[::2], line[1::2])]
            if p["k"] == "fill":
                if (p.get("col") or p["c"] != "white") and len(points) > 2:
                    pen.polygon(points, fill=p.get("col") or FILL[p["c"]][1])
                continue
            thick = max(2 * fine, round(fine * p["w"]))
            ink = p.get("col") or INK[p["c"]]
            pen.line(points, fill=ink, width=thick, joint="curve")
            for a, b in points if thick > 5 * fine else (points[0], points[-1]):       # a wide line would show cracks where it bends
                pen.ellipse((a - thick / 2, b - thick / 2, a + thick / 2, b + thick / 2), fill=ink)
    out = io.BytesIO()
    image.resize(size, Image.LANCZOS).save(out, "PNG")
    return out.getvalue()


class Easel:
    def __init__(self, by):
        self.by, self.host = by, by.host        # by: strokes.py, which knows when he said stop
        self.pages = []                         # the last drawings: the window, how many pastes, where its page is, and how it looked before and after

    @staticmethod
    def meant(window, goal):
        """Does this drawing belong in Paint? When he says so, or when Paint is what he is looking at and he does not want it on the screen."""
        return bool(INTO.search(goal or "") or not OVER.search(goal or "") and OPEN.search(goal or "") or window is not None and kind(window.at["window_id"]) == PAINT and not OVER.search(goal or ""))

    @staticmethod
    def even(shapes, wide, high):
        """Numbers run from 0 to 1000 both ways, but a page is not square. What was given as wide as it is high comes out so, in the same place: a circle is round."""
        out = []
        for s in shapes if isinstance(shapes, list) else [shapes]:
            if isinstance(s, dict) and not s.get("tone"):
                s = dict(s, tone="black")       # what a pen does on paper
            if isinstance(s, dict) and isinstance(s.get("w"), (int, float)) and s["w"] == s.get("h"):
                now = dict(w=s["w"] * min(1, high / wide), h=s["h"] * min(1, wide / high))
                s = dict(s, **now, **{at: s[at] + (s[side] - now[side]) / 2 for at, side in (("x", "w"), ("y", "h")) if isinstance(s.get(at), (int, float))})
            out.append(s)
        return out

    def paint(self, window, what="", shapes=None):
        """A real thing, or plain shapes, on the page in Paint, one step after the other while the model still writes it. Today's Paint ignores posted strokes,
        but it takes a paste in the background and keeps what is clear in it clear. So nothing on the page is covered, and his mouse stays his."""
        if window is None or kind(window.at["window_id"]) != PAINT:
            window = self.host.desktop.open("Paint")
        self.by.halt = False                    # draw may have come here on its own
        self.host.shown, h = time.time() + 20, window.at["window_id"]
        image, page, much = self.look(window)
        x0, y0, x1, y1 = page
        spot = next(filter(None, (empty(image[y0:y1, x0:x1], (part * (x1 - x0), part * (y1 - y0))) for part in (.3, .2, .12))), None)       # beside a big drawing, a small one
        if not spot:
            raise Trouble("there is no room left on this page in Paint, and I draw over nothing; he can clear it or open a new one")
        x, y, wide, high = ((v + n) / much for v, n in zip(spot, (12, 12, -24, -24)))          # in the picture's own pixels: he may have zoomed
        wide, x = (1.5 * high, x + (wide - 1.5 * high) / 2) if wide > 1.5 * high else (wide, x)
        units, size = (1000, 1000 if shapes else round(1000 * high / wide)), (math.ceil(x + wide), math.ceil(y + high))
        ink, coming = Page(dict(screen=(x, y, wide, high)), 1.0, dict(screen=units)), queue.Queue()
        if shapes:
            coming.put(self.even(shapes, wide, high))
            coming.put(None)
        else:
            ask = PICTURE % dict(what=json.dumps(what, ensure_ascii=False), W=units[0], H=units[1])
            threading.Thread(target=self.write_picture, args=(ask, coming), daemon=True).start()
        first, drawn, waiting, over = image, 0, [], False
        paper = sheet(size)               # what the page should look like by now
        try:
            while True:
                try:
                    more = coming.get(timeout=.04)
                except queue.Empty:
                    self.by.going()
                    continue
                if isinstance(more, Exception):
                    self.host.log("note", text=f"the picture ended early: {more!r}"[:200])
                    if not drawn and not waiting:
                        raise Trouble(str(more) if isinstance(more, Refused) else "I could not think of a way to draw that")
                self.by.going()
                over = more is None or isinstance(more, Exception)
                waiting += [] if over else [g_ for g_ in ink.place(more) if any(p["k"] in ("ink", "fill", "text") for p in g_["parts"])]
                if not over and not coming.empty():
                    continue                    # it writes faster than Paint pastes, so what is ready goes in together
                # Small things, such as eyes, wait for something bigger: too few pixels would change to see that the paste is there.
                if waiting:
                    png = painted(waiting, size)
                    then, new = laid(paper, png)
                    enough = new * much * much > 120
                    if enough or over and new:
                        try:
                            image, there = self.lay(h, png, image, page), True
                        except Trouble:
                            if enough:
                                raise
                            now = self.still(h, page)       # undo goes by the count, so one that did not land must not be in it: his own last step would go instead
                            image, there = now, self.other(now, image, place_of(paper, then, page, much)) > 0
                        drawn, waiting, paper = drawn + there, [], then
                if over:
                    break
        finally:
            if drawn:                           # also when he said stop: what is there can still be taken back
                self.let_go(window)
                self.pages = self.pages[-9:] + [(window, drawn, page, first, self.still(h, page))]
        if not drawn:
            raise Trouble("I could not make a drawing out of that")

    @staticmethod
    def let_go(window):
        """Paint puts down what was pasted when another tool is picked. The one he had comes back; a small window shows only two of them."""
        tools = ("RadioButton", "Button")
        his = next((r["label"] for r in window.read().rows.values() if r["role"] in tools and r.get("selected") and r.get("label") and not r["label"].startswith("Color ")), "Brushes")
        for name in ("Select", "Brushes" if his == "Select" else his):
            tool = next((i for i, r in window.read().rows.items() if r["role"] in tools and r.get("label") == name), None)
            if tool is not None:
                window.hands.call("click", **window.at, element_token=f"{window.snapshot}:{tool}")
                time.sleep(.12)

    def still(self, h, page):
        """How the window looks once Paint's own sliders, which come up beside the page or over it, have stopped moving."""
        last, end, same = picture(h)[0], time.perf_counter() + 1.5, 0
        while same < 3 and time.perf_counter() < end:
            time.sleep(.06)
            now = picture(h)[0]
            last, same = now, 0 if self.other(now, last, page) else same + 1
        return last

    @staticmethod
    def other(a, b, page):
        """How many pixels of the page differ between these two looks at the window."""
        x0, y0, x1, y1 = page
        return np.count_nonzero(np.abs(a[y0:y1, x0:x1].astype(np.int16) - b[y0:y1, x0:x1]).max(2) > 60) if a.shape == b.shape else 1e9

    def unpaint(self, n):
        """Takes the last drawing off the page in Paint. Only if nothing was done there since: Paint takes its steps back in order, and his own come first."""
        window, steps, page, first, last = self.pages[n]
        h = window.at["window_id"]
        if not u.IsWindow(w.HWND(h)):
            self.pages.pop(n)
            raise Trouble("the Paint window I drew in is closed")
        if self.other(picture(h)[0], last, page) > 40:
            raise Trouble("the page in Paint has changed since I drew on it, so I left it alone; ctrl Z in Paint goes back step by step")
        for _ in range(steps):
            before = picture(h)[0]
            u.PostMessageW(w.HWND(h), 0x111, UNDO, 0)
            end = time.perf_counter() + 2
            while self.other(now := picture(h)[0], before, page) <= 40 and time.perf_counter() < end:
                time.sleep(.03)
            if self.other(now, first, page) <= 40:      # all of it is gone: what comes next is his own
                break
        self.pages.pop(n)
        if self.other(now, first, page) > 40:
            raise Trouble("Paint did not take all of my drawing back")

    def drawn_in(self, window):
        """Which of the drawings in Paint is the last one in this window, if there is one."""
        return next((n for n in range(len(self.pages) - 1, -1, -1) if window is not None and self.pages[n][0].at["window_id"] == window.at["window_id"]), None)

    @staticmethod
    def look(window):
        """How the window looks, where its page is in that, and how much it is enlarged. A Paint that has just started needs a moment."""
        end = time.perf_counter() + 5
        while True:
            try:
                window.read()
                views = [r["frame"] for r in window.rows.values() if r["role"] == "Pane" and r.get("frame") and "scroll" in (r.get("actions") or [])]
                if not views:
                    raise Trouble("I do not see the page in Paint")
                f = max(views, key=lambda f: f["w"] * f["h"])
                image, (left, top) = picture(window.at["window_id"])
                page = sheet_of(image, (f["x"] - left, f["y"] - top, f["x"] - left + f["w"], f["y"] - top + f["h"]))
                zoom = [m for r in window.rows.values() if r["role"] == "Slider" and r.get("label") == "Zoom" and (m := re.match(r"\d+", str(r.get("value") or "")))]
                return image, page, int(zoom[0][0]) / 100 if zoom else 1.0
            except (Trouble, Stop):
                if time.perf_counter() > end:
                    raise
                time.sleep(.15)

    def lay(self, h, png, before, page):
        """Pastes one picture into Paint and waits until it is there. His clipboard is only borrowed for that moment."""
        x0, y0, x1, y1 = page
        with Clip() as clip:
            clip.fill([(u.RegisterClipboardFormatW("PNG"), png)] + [(u.RegisterClipboardFormatW(n), v) for n, v in Clip.QUIET.items()])
            u.PostMessageW(w.HWND(h), 0x111, 0xE125, 0)             # Edit, Paste
            end = time.perf_counter() + 3
            while time.perf_counter() < end:
                time.sleep(.03)
                now = picture(h)[0]
                if now.shape != before.shape:
                    raise Trouble("Paint's window changed its size while I was drawing")
                if np.count_nonzero(np.abs(now[y0:y1, x0:x1].astype(np.int16) - before[y0:y1, x0:x1]).max(2) > 60) > 40:
                    return now
        raise Trouble("Paint did not take the drawing")

    def write_picture(self, ask, coming):
        """The model's lines as shapes, one step of the drawing at a time."""
        held, all_ = "", []

        def feed(more):
            nonlocal held
            if self.by.halt:
                raise InterruptedError("stopped")
            held += more
            while "\n" in held:
                line, held = held.split("\n", 1)
                if shapes := drawn(line):
                    all_.extend(shapes)
                    coming.put(shapes)
        try:
            self.host.brain("art").ask(ask, feed)
            feed("\n")
            if eyeless(all_):
                self.host.brain("art").ask(EYES, feed)
                feed("\n")
            coming.put(None)
        except Exception as e:
            coming.put(e)
