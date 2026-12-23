"""Drawings, from a model's rough idea to exact ink. Shared by draw.py, strokes.py and guide.py.

    s = Scene(dict(screen=(0, 0, 1920, 1080)), scale=1.0)      frames in physical pixels, counted from the monitor's corner
    groups = s.place(shapes, find=find)                        one group per shape: {"id", "k", "parts", "box"}
    lines(groups)                                              the bare pen strokes and words, for drawing them somewhere else

Only arithmetic: no windows, no models. A model's small mistakes are repaired and what cannot be read is skipped, never raised.
Every shape becomes a few kinds of parts that ui/overlay.html draws: ink (pen lines), fill, text, pane (a dark plate) and spot.
"""
import json
import math
import re
from functools import lru_cache

FONTS = {"ui": ("SegUIVar.ttf", 0), "math": ("cambria.ttc", 1), "it": ("cambriai.ttf", 0)}
TONES = {"lime", "white", "amber", "red", "blue", "violet", "grey"}
TONE_WORDS = dict({t: t for t in TONES}, green="lime", yellow="amber", orange="amber", gold="amber", purple="violet", pink="violet", gray="grey", black="white",
                  cyan="blue", silver="grey", crimson="red", teal="lime")
KINDS = dict(rect="box", rectangle="box", square="box", node="box", circle="ellipse", oval="ellipse", database="cylinder", db="cylinder", sticky="note",
             label="text", title="text", connector="arrow", curve="free", freehand="free", polyline="free", pen="free", svg="path", picture="path", formula="math",
             equation="math", latex="math", circled="ring", highlight="mark", highlighter="mark", strike="cross", x="cross", check="tick", number="badge",
             spotlight="spot", focus="spot", pointer="point", graph="chart", rhombus="diamond", process="flow", diagram="flow")
AROUND = {"ring", "underline", "mark", "cross", "tick", "point", "badge", "spot"}        # drawn on something that is already there
NODES = {"box", "ellipse", "diamond", "cylinder", "cloud", "note"}
SIZES = dict(xs=17, s=21, m=25, l=36, xl=54, xxl=120, small=21, medium=25, large=36, big=54, huge=120)          # meant to be read in a stream or a short clip too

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


# ---- words ----------------------------------------------------------------
@lru_cache(8)
def font(name, weight):
    from PIL import ImageFont
    file, index = FONTS[name]
    f = ImageFont.truetype("C:/Windows/Fonts/" + file, 200, index=index)
    if name == "ui":
        f.set_variation_by_axes([weight, 36])
    return f


@lru_cache(4096)
def letter(ch, name, weight):
    try:
        return font(name, weight).getlength(ch) / 200
    except (OSError, ValueError):
        return .56


def wide(text, size, weight=600, name="ui"):
    return size * sum(letter(ch, name, weight) for ch in text)


def wrap(text, size, room, weight=600):
    out = []
    for piece in str(text).split("\n"):
        line = ""
        for word in piece.split():
            if line and wide(line + " " + word, size, weight) > room:
                out.append(line)
                line = word
            else:
                line = (line + " " + word).strip()
        out.append(line)
    return out or [""]


def parted(words, n):
    """The words in n lines of about the same length."""
    if n < 2 or len(words) < 2:
        return [" ".join(words)]
    ways = [(max(len(" ".join(words[:i])), len(max(parted(words[i:], n - 1), key=len))), i) for i in range(1, len(words) - n + 2)]
    i = min(ways)[1]
    return [" ".join(words[:i])] + parted(words[i:], n - 1)


def fit(text, size, room, high, weight=600):
    """The biggest size at which the words go into this space, and its lines. Never much smaller than asked: the space grows instead."""
    for k in (1, .92, .85):
        rows = wrap(text, size * k, room, weight)
        if len(rows) * size * k * 1.24 <= high and max(wide(r, size * k, weight) for r in rows) <= room:
            break
    return size * k, rows


# ---- lines ----------------------------------------------------------------
def even(points, step):
    """The same line with a point every few pixels. Its corners stay where they are."""
    out, left = [points[0]], step
    for n, ((x0, y0), (x1, y1)) in enumerate(zip(points, points[1:])):
        d = math.hypot(x1 - x0, y1 - y0)
        while left < d:
            out.append((x0 + (x1 - x0) * left / d, y0 + (y1 - y0) * left / d))
            left += step
        left -= d
        if n + 2 < len(points):
            x2, y2 = points[n + 2]
            ahead = math.hypot(x2 - x1, y2 - y1)
            if d and ahead and ((x1 - x0) * (x2 - x1) + (y1 - y0) * (y2 - y1)) / d / ahead < .85:
                out.append((x1, y1))
                left = step
    if math.dist(out[-1], points[-1]) > .3 * step or len(out) < 2:
        out.append(points[-1])
    return out


def hand(points, much, seed=0):
    """A steady hand is still a hand: the line drifts a little, slowly, and never shakes."""
    at, out, last = 0, [], points[0]
    for p in points:
        at += math.dist(p, last)
        last = p
        out.append((p[0] + much * (.6 * math.sin(at / 97 + seed) + .4 * math.sin(at / 41 + 2.1 * seed)),
                    p[1] + much * (.6 * math.sin(at / 83 + 1.7 * seed + 1) + .4 * math.sin(at / 47 + seed + 4))))
    return out


def smooth(points):
    """A few points someone jotted down become one flowing line (Catmull-Rom)."""
    if len(points) < 3:
        return list(points)
    p, out = [points[0]] + list(points) + [points[-1]], []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        n = max(2, min(24, int(math.dist(b, c) / 6)))
        for t in (i / n for i in range(n)):
            out.append(tuple(.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)))
    return out + [points[-1]]


def bezier(a, b, c, d=None, n=20):
    if d is None:
        b, c, d = tuple(a[k] + 2 / 3 * (b[k] - a[k]) for k in (0, 1)), tuple(c[k] + 2 / 3 * (b[k] - c[k]) for k in (0, 1)), c
    return [tuple((1 - t) ** 3 * a[k] + 3 * (1 - t) ** 2 * t * b[k] + 3 * (1 - t) * t * t * c[k] + t ** 3 * d[k] for k in (0, 1)) for t in (i / n for i in range(n + 1))]


def arc(cx, cy, rx, ry, start=0, sweep=360, n=None):
    n = n or max(8, int(abs(sweep) / 6))
    return [(cx + rx * math.cos(math.radians(start + sweep * i / n)), cy + ry * math.sin(math.radians(start + sweep * i / n))) for i in range(n + 1)]


def round_box(x, y, w, h, r, over=0):
    """One stroke around, starting on the top edge, and a little past where it began."""
    r = max(0, min(r, w / 2, h / 2))
    x0 = x + min(w * .28, r + 30)
    out = [(x0, y)] + arc(x + w - r, y + r, r, r, -90, 90, 8) + arc(x + w - r, y + h - r, r, r, 0, 90, 8) + arc(x + r, y + h - r, r, r, 90, 90, 8) + arc(x + r, y + r, r, r, 180, 90, 8) + [(x0, y)]
    return out + ([(x0 + over, y - over * .1)] if over else [])


def svg(d):
    """An SVG outline as plain lines. Every command, in either case; stops at the first thing that makes no sense."""
    num = r"\s*,?\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)"
    arc = num * 3 + r"\s*,?\s*([01])\s*,?\s*([01])" + num * 2         # the two switches of an arc may stick to what follows
    d = re.sub(r"([Aa])([^A-Za-z]+)", lambda m: m[1] + " " + re.sub(arc, r"\1 \2 \3 \4 \5 \6 \7 ", m[2]), str(d))
    tokens = re.findall(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", str(d))
    out, now, first, cmd, last, i = [], (0, 0), (0, 0), None, None, 0
    need = dict(M=2, L=2, H=1, V=1, C=6, S=4, Q=4, T=2, A=7, Z=0)
    while i < len(tokens):
        if tokens[i].isalpha():
            cmd, i = tokens[i], i + 1
        if cmd is None:
            break
        up, rel = cmd.upper(), cmd.islower()
        try:
            v = [float(t) for t in tokens[i:i + need[up]]]
        except ValueError:
            break
        if len(v) < need[up]:
            break
        i += need[up]
        at = lambda k: (v[k] + now[0] * rel, v[k + 1] + now[1] * rel)
        if up == "Z":
            if out and len(out[-1]) > 1:
                out[-1].append(first)
            now, last, cmd = first, None, None
            continue
        if up == "M":
            now = first = at(0)
            out.append([now])
            cmd, last = "l" if rel else "L", None
            continue
        if not out or out[-1][-1] != now:
            out.append([now])
        if up in "LHV":
            to, last = at(0) if up == "L" else (v[0] + now[0] * rel, now[1]) if up == "H" else (now[0], v[0] + now[1] * rel), None
            out[-1].append(to)
        elif up in "CS":
            c1 = at(0) if up == "C" else (2 * now[0] - last[1][0], 2 * now[1] - last[1][1]) if last and last[0] == "C" else now
            c2, to = (at(2), at(4)) if up == "C" else (at(0), at(2))
            out[-1] += bezier(now, c1, c2, to, 48)[1:]
            last = ("C", c2)
        elif up in "QT":
            c1 = at(0) if up == "Q" else (2 * now[0] - last[1][0], 2 * now[1] - last[1][1]) if last and last[0] == "Q" else now
            to = at(2) if up == "Q" else at(0)
            out[-1] += bezier(now, c1, to, n=40)[1:]
            last = ("Q", c1)
        else:
            to, last = at(5), None
            out[-1] += round_arc(now, to, v)[1:]
        now = to
    return [line for line in out if len(line) > 1]


def ringed(points):
    """The same soft line through some points as smooth() draws, but closed: no corner where it began."""
    p = [q for q, r in zip(points, points[1:] + points[:1]) if q != r]
    n = len(p)
    if n < 3:
        return points
    whole = smooth([p[-2], p[-1]] + p + [p[0], p[1]])
    a = next(i for i, q in enumerate(whole) if math.dist(q, p[0]) < 1e-6)
    b = max(i for i, q in enumerate(whole) if math.dist(q, p[0]) < 1e-6)
    return whole[a:b] + [p[0]]


def round_arc(a, b, v):
    rx, ry, turn, large, sweep = abs(v[0]), abs(v[1]), math.radians(v[2]), v[3] != 0, v[4] != 0
    if not rx or not ry or a == b:
        return [a, b]
    co, si = math.cos(turn), math.sin(turn)
    dx, dy = (a[0] - b[0]) / 2, (a[1] - b[1]) / 2
    x, y = co * dx + si * dy, -si * dx + co * dy
    big = max(1, math.sqrt((x / rx) ** 2 + (y / ry) ** 2))
    rx, ry = rx * big, ry * big
    k = math.sqrt(max(0, (rx * ry) ** 2 / ((rx * y) ** 2 + (ry * x) ** 2) - 1)) * (-1 if large == sweep else 1)
    cx, cy = k * rx * y / ry, -k * ry * x / rx
    mx, my = co * cx - si * cy + (a[0] + b[0]) / 2, si * cx + co * cy + (a[1] + b[1]) / 2
    t0, t1 = math.atan2((y - cy) / ry, (x - cx) / rx), math.atan2((-y - cy) / ry, (-x - cx) / rx)
    by = t1 - t0 + (2 * math.pi if sweep and t1 < t0 else -2 * math.pi if not sweep and t1 > t0 else 0)
    n = max(6, int(abs(by) / .05))
    return [(mx + rx * math.cos(t) * co - ry * math.sin(t) * si, my + rx * math.cos(t) * si + ry * math.sin(t) * co) for t in (t0 + by * i / n for i in range(n + 1))]


def bounds(points):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def overlap(a, b, gap=0):
    return max(0, min(a[2], b[2] + gap) - max(a[0], b[0] - gap)) * max(0, min(a[3], b[3] + gap) - max(a[1], b[1] - gap))


# ---- formulas ----------------------------------------------------------------
SIGNS = dict(zip("alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi rho sigma tau upsilon phi varphi chi psi omega".split(), "αβγδεεζηθϑικλμνξπρστυφφχψω"))
CAPS = dict(zip("Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega infty partial nabla forall exists emptyset ell hbar prime angle degree circ cdots ldots dots vdots ddots langle rangle Re Im aleph".split(),
                "ΓΔΘΛΞΠΣΥΦΨΩ∞∂∇∀∃∅ℓℏ′∠°∘⋯…⋯⋮⋱⟨⟩ℜℑℵ"))
SPACED = dict(zip("times cdot div pm mp ast star leq le geq ge neq ne approx equiv sim simeq cong propto to rightarrow leftarrow Rightarrow Leftarrow leftrightarrow Leftrightarrow implies iff mapsto in notin subset subseteq supset cup cap land lor wedge vee oplus otimes mid parallel perp ll gg".split(),
                  "×·÷±∓∗⋆≤≤≥≥≠≠≈≡∼≃≅∝→→←⇒⇐↔⇔⇒⇔↦∈∉⊂⊆⊃∪∩∧∨∧∨⊕⊗∣∥⊥≪≫"))
TALL = dict(sum="∑", prod="∏", int="∫", oint="∮", iint="∬", bigcup="⋃", bigcap="⋂")
SPACE = {"\\,": .17, "\\:": .22, "\\;": .28, "\\ ": .3, "\\quad": 1, "\\qquad": 2, "\\!": -.1, "~": .3}


def formula(tex, size):
    """Common TeX as placed glyphs and strokes: (width, height above the line, depth below it, bits)."""
    toks = re.findall(r"\\(?:text|mathrm|operatorname|textbf|mathbf|mathit|mathcal|mathbb)\s*\{[^{}]*\}|\\[A-Za-z]+|\\.|[^\s$]", str(tex))
    toks.reverse()

    def glyph(v, s, f="math"):
        return wide(v, s, 400, f), .72 * s, .2 * s, [dict(v=v, x=0, y=0, s=s, f=f, w=wide(v, s, 400, f))]

    def moved(bits, dx, dy):
        return [dict(b, x=b["x"] + dx, y=b["y"] + dy) if "v" in b else dict(b, x=b["x"] + dx, p=[(x + dx, y + dy) for x, y in b["p"]]) for b in bits]

    def beside(boxes):
        x, bits = 0, []
        for b in boxes:
            bits += moved(b[3], x, 0)
            x += b[0]
        return x, max([b[1] for b in boxes] + [0]), max([b[2] for b in boxes] + [0]), bits

    def stroke(points, s):
        return dict(x=min(p[0] for p in points), p=points, s=s)

    def fence(ch, up, down, s):
        """A bracket as tall as what it holds."""
        h, w, y0, y1 = up + down, .3 * s, -up, down
        if ch in ".":
            return 0, 0, 0, []
        flip = lambda pts: [(w - x, y) for x, y in pts]
        pts = {"(": bezier((w * .85, y0), (w * .1, y0 + .3 * h), (w * .1, y1 - .3 * h), (w * .85, y1)), "[": [(w * .8, y0), (w * .3, y0), (w * .3, y1), (w * .8, y1)],
               "{": bezier((w * .9, y0), (w * .35, y0), (w * .6, y0 + h * .44), (w * .12, y0 + h / 2)) + bezier((w * .12, y0 + h / 2), (w * .6, y0 + h * .56), (w * .35, y1), (w * .9, y1)), "|": [(w / 2, y0), (w / 2, y1)]}
        side = {")": "(", "]": "[", "}": "{"}.get(ch)
        return w, up, down, [stroke(flip(pts[side]) if side else pts.get(ch, pts["|"]), s)]

    def arg(s):
        if toks and toks[-1] == "{":
            toks.pop()
            r = row(s, "}")
            if toks:
                toks.pop()
            return r
        return atom(s)[0] if toks else (0, 0, 0, [])

    def grid(kind, s):
        rows = [[]]
        while toks:
            rows[-1].append(row(s * .92, ("&", "\\\\", "\\end")))
            t = toks.pop() if toks else "\\end"
            if t == "\\\\":
                rows.append([])
            elif t == "\\end":
                while toks and toks.pop() != "}":
                    pass
                break
        rows = [r for r in rows if any(c[3] for c in r)] or [[(0, 0, 0, [])]]
        cols = [max((r[n][0] for r in rows if n < len(r)), default=0) for n in range(max(map(len, rows)))]
        ups, downs, gap = [max([c[1] for c in r] + [.7 * s]) for r in rows], [max([c[2] for c in r] + [.2 * s]) for r in rows], .3 * s
        total, y, bits = sum(ups) + sum(downs) + gap * (len(rows) - 1), 0, []
        top = total / 2 + .27 * s
        for r, u_, d_ in zip(rows, ups, downs):
            x, y = 0, y + u_
            for n, c in enumerate(r):
                bits += moved(c[3], x + (0 if kind == "cases" else (cols[n] - c[0]) / 2), y - top)
                x += cols[n] + .75 * s
            y += d_ + gap
        body = (sum(cols) + .75 * s * (len(cols) - 1), top, total - top, bits)
        ends = dict(pmatrix="()", bmatrix="[]", vmatrix="||", Bmatrix="{}", cases="{.").get(kind)
        gap = (.1 * s, 0, 0, [])
        return beside([fence(ends[0], *body[1:3], s), gap, body, gap, fence(ends[1], *body[1:3], s)]) if ends else body

    def atom(s, first=False):
        """One thing, and how scripts sit on it: "" beside, "tall" under and over. first: nothing stands before it, so a minus is its own."""
        t = toks.pop()
        name = t[1:] if t[0] == "\\" and len(t) > 1 else None
        if t == "{":
            r = row(s, "}")
            if toks:
                toks.pop()
            return r, ""
        words = re.match(r"\\(\w+)\s*\{(.*)\}$", t, re.S)
        if words:
            return glyph(words[2], s, "it" if words[1] == "mathit" else "math"), "tall" if "arg" in words[2] else ""
        if name in ("frac", "dfrac", "tfrac"):
            a, b = arg(s * .84), arg(s * .84)
            w, mid, g = max(a[0], b[0]) + .24 * s, -.27 * s, .14 * s
            return (w + .12 * s, a[1] + a[2] + g - mid, b[1] + b[2] + g + mid, moved(a[3], .06 * s + (w - a[0]) / 2, mid - g - a[2]) + moved(b[3], .06 * s + (w - b[0]) / 2, mid + g + b[1]) +
                    [stroke([(.06 * s, mid), (.06 * s + w, mid)], s)]), ""
        if name == "sqrt":
            if toks and toks[-1] == "[":
                while toks and toks.pop() != "]":
                    pass
            a = arg(s)
            top, w = -a[1] - .14 * s, .5 * s
            return (w + a[0] + .12 * s, -top, a[2], moved(a[3], w, 0) + [stroke([(0, -.22 * s), (.12 * s, -.3 * s), (.26 * s, a[2] * .8), (w - .08 * s, top), (w + a[0] + .06 * s, top)], s)]), ""
        if name in ("hat", "bar", "vec", "dot", "tilde", "overline"):
            a, y = arg(s), 0
            y, w, h = -min(a[1], .78 * s) - .02 * s, a[0], .13 * s
            mark = dict(hat=[(w * .2, y), (w * .55, y - h), (w * .9, y)], vec=[(w * .1, y - h / 2), (w, y - h / 2), (w - h, y - h * 1.1), (w, y - h / 2), (w - h, y + h * .1)], dot=[(w * .5, y - h), (w * .5 + 1, y - h + 1)],
                        tilde=bezier((w * .15, y), (w * .4, y - 2 * h), (w * .6, y + h), (w * .95, y - h))).get(name, [(w * .1, y - h / 2), (w * .98, y - h / 2)])
            return (a[0], a[1] + .16 * s, a[2], a[3] + [stroke(mark, s)]), ""
        if name == "left":
            a = toks.pop() if toks else "("
            body = row(s, ("\\right",))
            b = (toks.pop() and toks.pop()) if len(toks) > 1 else ")"
            u_, d_ = max(body[1], .74 * s), max(body[2], .24 * s)
            return beside([fence(a[-1], u_, d_, s), body, fence(b[-1], u_, d_, s)]), ""
        if name == "begin":
            kind = ""
            while toks and (c := toks.pop()) != "}":
                kind += c.strip("{")
            return grid(kind, s), ""
        if t in SPACE:
            return (SPACE[t] * s, 0, 0, []), ""
        if name in TALL:
            big = 1.45 * s
            g = glyph(TALL[name], big)
            return (g[0] + .06 * s, .95 * s, .42 * s, moved(g[3], 0, .1 * s)), "" if "int" in name else "tall"
        if name in ("displaystyle", "limits", "nolimits", "big", "Big", "bigg", "Bigg", "right"):
            return (0, 0, 0, []), ""
        sign = SPACED.get(name) or (dict(zip("+-=<>*:", "+−=<>∗:")).get(t))
        if sign:
            g, room = glyph(sign, s), .03 * s if first and sign in "+−±∓" else .23 * s if s > .8 * size else .1 * s
            return (g[0] + 2 * room, g[1], g[2], moved(g[3], room, 0)), "sign"
        if name in SIGNS or name in CAPS:
            return glyph(SIGNS.get(name) or CAPS[name], s), ""
        if name and name.isalpha():                                # sin, log, lim and anything unknown: as a word
            g = glyph(name, s)
            return (g[0] + .14 * s, *g[1:]), "tall" if name in ("lim", "max", "min", "sup", "inf") else ""
        if name:
            return glyph(name, s), ""
        g = glyph("′" if t == "'" else t, s, "it" if t.isalpha() and t.isascii() else "math")
        return (g[0] + (.2 * s if t == "," else .03 * s), *g[1:]), "sign" if t in "([,|" else ""

    def row(s, stop=()):
        out, how = [], "sign"
        while toks and toks[-1] not in stop:
            if toks[-1] in ("}", "&", "\\\\", "\\end", "\\right"):          # one too many
                toks.pop()
                continue
            base, how = ((0, .5 * s, 0, []), "") if toks[-1] in "^_" else atom(s, how == "sign" or toks[-1] in "+-" and how == "open")
            sub = sup = None
            while toks and toks[-1] in ("^", "_"):
                if toks.pop() == "^":
                    sup = arg(s * .66)
                else:
                    sub = arg(s * .66)
            w, up, down, bits = base
            if how == "tall" and (sub or sup):
                full = max(w, sub[0] if sub else 0, sup[0] if sup else 0)
                bits = moved(bits, (full - w) / 2, 0)
                if sup:
                    bits, up = bits + moved(sup[3], (full - sup[0]) / 2, -up - .1 * s - sup[2]), up + .1 * s + sup[1] + sup[2]
                if sub:
                    bits, down = bits + moved(sub[3], (full - sub[0]) / 2, down + .06 * s + sub[1]), down + .06 * s + sub[1] + sub[2]
                w = full + .12 * s
            elif sub or sup:
                rise, drop = max(.4 * s, up - .34 * s), max(.2 * s, down - .02 * s)
                if sup:
                    bits, up = bits + moved(sup[3], w + .04 * s, -rise), max(up, rise + sup[1])
                if sub:
                    bits, down = bits + moved(sub[3], w + .02 * s, drop), max(down, drop + sub[2])
                w += max(sup[0] if sup else 0, sub[0] if sub else 0) + .08 * s
            out.append((w, up, down, bits))
        return beside(out)
    return row(size)


# ---- reading what a model wrote ---------------------------------------------
def num(v, other=None):
    try:
        f = float(str(v).rstrip("%px ")) * (10 if str(v).endswith("%") else 1)
        return f if math.isfinite(f) else other
    except (TypeError, ValueError):
        return other


def pair(v):
    if isinstance(v, dict):
        v = [v.get("x"), v.get("y")]
    if isinstance(v, (list, tuple)) and len(v) >= 2 and num(v[0]) is not None and num(v[1]) is not None:
        return num(v[0]), num(v[1])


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


def name_of(s):
    """The frame its numbers belong to: the window when it is about something there, else the screen."""
    return str(s.get("in") or ("window" if isinstance(s.get("on"), (str, int)) else "screen"))


def clean(shape):
    """One shape the way the rest of this file expects it, or nothing."""
    if not isinstance(shape, dict):
        return None
    s = {str(k).strip().casefold(): v for k, v in shape.items() if v is not None}
    for old, new in dict(kind="k", shape="k", width="w", height="h", color="tone", colour="tone", start="from", end="to", source="from", target="to", label="text",
                         content="text", latex="tex", formula="tex", path="d", number="n", curve="bend", dashed="dash", pts="points", direction="way").items():
        if old in s and new not in s:
            s[new] = s[old]
    k = str(s.get("k") or s.get("type") or "").strip().casefold()
    k = KINDS.get(k, k)
    if k in ("bar", "line", "pie", "candle", "candles") and "data" in s:
        s["type"], k = k, "chart"
    if k not in NODES | AROUND | {"arrow", "line", "free", "path", "text", "art", "flow", "chart", "math", "erase", "clear", "board"}:
        k = next((v for x, v in (("tex", "math"), ("nodes", "flow"), ("data", "chart"), ("d", "path"), ("points", "free"), ("on", "ring"), ("from", "arrow")) if x in s),
                 "box" if num(s.get("w")) and num(s.get("h")) else "text" if s.get("text") else None)
    if k is None:
        return None
    s["k"], s["tone"] = k, TONE_WORDS.get(str(s.get("tone") or "").strip().casefold())
    if num(s.get("r")) and "w" not in s and num(s.get("cx", s.get("x"))) is not None:
        r = num(s["r"])
        s.update(x=num(s.get("cx", s.get("x"))) - r, y=num(s.get("cy", s.get("y")), 0) - r, w=2 * r, h=2 * r)
    if "x1" in s and "from" not in s:
        s.update({"from": [s.get("x1"), s.get("y1")], "to": [s.get("x2"), s.get("y2")]})
    for key in ("x", "y", "w", "h", "bend", "n"):
        if key in s:
            s[key] = num(s[key])
            if s[key] is None:
                del s[key]
    if "text" in s:
        s["text"] = str(s["text"]).strip()
    if s.get("id") is not None:
        s["id"] = str(s["id"])
    return s


class Scene:
    """One drawing in the making: knows what is where, so that arrows find their boxes and words stay off each other."""

    def __init__(self, frames, scale=1.0, units=None, board=False):
        self.frames, self.scale, self.units, self.board = frames, scale, units or {}, board      # board: there is a dark plate behind it
        w, h = frames["screen"][2] / scale, frames["screen"][3] / scale
        self.e = scale * (max(1, min(1.7, h / 760, w / 1140)) if board else max(1, min(1.25, h / 1080)))      # one unit of pen and type
        self.thick, self.notes, self.noting = 1, set(), False           # thick: how much more pen than usual; notes: labels that name something, which get more air
        self.at, self.words, self.dots, self.own, self.views, self.round, self.n = {}, [], [], {}, {}, {}, 0      # dots: points along every line drawn, which words keep off; own: the same for each shape

    # ---- numbers to pixels
    def frame(self, s):
        name = name_of(s)
        name = name if name in self.frames else "screen"
        return (name, *self.frames[name])

    def unit(self, name):
        return self.units.get(name) or (1000, 1000)

    def xy(self, s, x, y):
        if s.get("px"):
            return x, y
        name, fx, fy, fw, fh = self.frame(s)
        ux, uy = self.unit(name)
        return fx + x * fw / ux, fy + y * fh / uy

    def rect(self, s, w=180, h=90):
        """x, y, w, h in pixels, moved so that it is inside its frame."""
        name, fx, fy, fw, fh = self.frame(s)
        ux, uy = self.unit(name)
        w, h = min(fw, max(1, (s.get("w") or w) * fw / ux)), min(fh, max(1, (s.get("h") or h) * fh / uy))
        x, y = fx + s["x"] * fw / ux if "x" in s else fx + (fw - w) / 2, fy + s["y"] * fh / uy if "y" in s else fy + (fh - h) / 2
        return max(fx, min(fx + fw - w, x)), max(fy, min(fy + fh - h, y)), w, h

    def spot(self, s, v):
        """Where an arrow starts or ends: the id of something, a point, or a point inside a picture."""
        if isinstance(v, (list, tuple)) and len(v) == 3 and str(v[0]) in self.views and pair(v[1:]):
            vx, vy, k, px, py = self.views[str(v[0])]
            a, b = pair(v[1:])
            return (px + (a - vx) * k, py + (b - vy) * k), None
        p = pair(v)
        if p:
            return self.xy(s, *p), None
        box = self.at.get(str(v if not isinstance(v, (list, tuple)) else v[0] if v else ""))
        return (((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), box) if box else (None, None)

    # ---- parts
    def ink(self, strokes, tone, w=3.0, ms=300, t=0, still=False, **more):
        step, out = 5 * self.scale, []
        strokes = [line for line in strokes if len(line) > 1]
        seed = sum(strokes[0][0]) % 6.28 if strokes else 0
        for n, line in enumerate(strokes):
            line = even(line, step)
            out.append([round(v, 1) for p in (line if still else hand(line, .9 * self.e, seed + n)) for v in p])
        return dict(k="ink", p=out, c=tone, w=round(w * self.e * (1 if more.get("thin") else self.thick * (1.18 if self.board else 1)), 2), ms=round(ms), t=round(t), **more)

    def fill(self, points, tone, a=.13, ms=240, t=0, **more):
        return dict(k="fill", p=[[round(v, 1) for p in points for v in p]], c=tone, a=a, ms=ms, t=round(t), **more)

    def text(self, x, y, rows, size, tone="white", at="middle", t=120, weight=600, name="ui"):
        """Lines of words around (x, y): the middle of the block, or its left or right end."""
        high = size * 1.24
        return [dict(k="text", v=r, x=round(x, 1), y=round(y + (n - (len(rows) - 1) / 2) * high + size * .355, 1), s=round(size, 1), c=tone, at=at, b=weight, f=name,
                     w=round(wide(r, size, weight, name), 1), t=round(t + 40 * n), ms=min(260, 110 + 6 * len(r))) for n, r in enumerate(rows) if r]

    def chip(self, x, y, wd, hd, t=60):
        return dict(k="pane", x=round(x - wd, 1), y=round(y - hd, 1), w=round(2 * wd, 1), h=round(2 * hd, 1), r=round(min(11 * self.e, hd), 1), kind="chip", t=t, ms=160)

    def plate(self, x, y, w, h):
        return dict(k="pane", x=round(x), y=round(y), w=round(w), h=round(h), r=round(20 * self.scale), kind="board", t=0, ms=180)

    def cost(self, b, solid=None):
        """How badly words in this place would get in the way."""
        fx, fy, fw, fh = self.frames["screen"]
        out = max(0, fx - b[0]) + max(0, fy - b[1]) + max(0, b[2] - fx - fw) + max(0, b[3] - fy - fh)
        across = [o for o in self.at.values() if overlap(b, o) and not (b[0] >= o[0] and b[1] >= o[1] and b[2] <= o[2] and b[3] <= o[3])]     # wholly inside a box is fine, across its edge is not
        e = self.e
        air = sum(max(0, min(b[2], o[2] + g) - max(b[0], o[0] - g)) * max(0, min(b[3], o[3] + h) - max(b[1], o[1] - h)) for o in (self.words if solid is None else solid) for g, h in [(24 * e, 15 * e) if self.noting or o in self.notes else (3 * e, 3 * e)])
        return air + 400 * out + sum(.35 * overlap(b, o) for o in across) + 260 * self.e ** 2 * self.crossed(b)

    def clear_of(self, box, tries, solid=None):
        """The first of these moves that keeps the box off other words and lines, and inside its frame; else the least bad."""
        best = None
        for dx, dy in [(0, 0)] + tries:
            bad = self.cost((box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy), solid)
            if best is None or bad < best[0] - 1:
                best = (bad, dx, dy)
            if bad < 1:
                break
        return best[1], best[2]

    def crossed(self, b):
        g = 4 * self.e
        return sum(b[0] - g < x < b[2] + g and b[1] - g < y < b[3] + g for x, y in self.dots)

    def near(self, far=5):
        e = 14 * self.e
        return [(dx * e * d, dy * e * d) for d in range(1, far * 2) for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, 1), (1, -1), (-1, -1))]

    # ---- shapes
    def place(self, shapes, find=None, avoid=()):
        """Everything that can be read, in order. find(on) gives the rectangles in pixels of a control, or of words on the page."""
        out = []
        for raw in shapes if isinstance(shapes, (list, tuple)) else [shapes]:
            try:
                s = clean(raw)
                if s is None:
                    continue
                self.n += 1
                if s["k"] in ("erase", "clear"):
                    out.append(dict(id=None, k="erase", erase="*" if s["k"] == "clear" else str(s.get("id") or s.get("on")), parts=[]))
                    continue
                name = s.get("id") or f"_{self.n}"
                self.thick = dict(bold=2, big=2, thick=2, heavy=3.1, huge=3.1).get(str(s.get("weight")).casefold(), 1)
                if not self.board and s["k"] not in AROUND:                 # straight on the screen it has to stand up to a whole page: 7 px on a screen of 1080
                    self.thick *= (2.2 if s["k"] in ("arrow", "line", "free") else 1.35) * self.frames["screen"][3] / 1080 / self.e if name_of(s) == "screen" else 1
                parts = self.around(s, find, avoid) if s["k"] in AROUND else getattr(self, "do_" + s["k"], self.node)(s)
                if not parts:
                    continue
                if s["k"] not in AROUND:
                    new = [box_of(p) for p in parts if p["k"] == "text"]
                    self.words += new
                    if s.get("by") is not None:
                        self.notes.update(new)
                    self.own[name] = [q for p in parts if p["k"] == "ink" and not p.get("a") for line in p["p"] for q in list(zip(line[::2], line[1::2]))[::3]]
                    self.dots += self.own[name]
                    self.at[name] = parts[0].pop("rect", None) or box_of_all(parts)
                    if s["k"] in ("ellipse", "cloud", "diamond"):
                        self.round[name] = s["k"]
                out.append(dict(id=name, k=s["k"], parts=parts, box=box_of_all(parts)))
            except (ArithmeticError, AttributeError, IndexError, KeyError, TypeError, ValueError):      # one shape a model garbled; the others still count
                continue
        return out

    def node(self, s):
        k, tone, e = s["k"], s["tone"] or ("amber" if s["k"] == "note" else "white"), self.e
        size, text = SIZES.get(str(s.get("size") or "m").casefold(), 25) * e, s.get("text")
        x, y, w, h = self.rect(s)
        big = k in ("box", "note") and h > 190 * e and w > 260 * e       # a frame around other things: its words go on top
        slim, rows = dict(diamond=.62, ellipse=.74, cloud=.72).get(k, 1), None
        if text:
            size, rows = fit(text, size, w * slim - 22 * e, h * slim - 12 * e)
            w2, h2 = max(w, (max(wide(r, size) for r in rows) + 26 * e) / slim), max(h, (len(rows) * size * 1.24 + 14 * e) / slim)       # better a bigger box than words that stick out
            x, y, w, h = x - (w2 - w) / 2, y - (h2 - h) / 2, w2, h2
        cx, cy = x + w / 2, y + h / 2
        if k == "ellipse":
            line, area = [arc(cx, cy, w / 2, h / 2, -115, 372)], arc(cx, cy, w / 2, h / 2)
        elif k == "diamond":
            area = [(cx, y), (x + w, cy), (cx, y + h), (x, cy), (cx, y)]
            line = [area + [(cx + 7 * e, y + 7 * e * h / w)]]
        elif k == "cylinder":
            ry = min(h * .14, 16 * e)
            line = [arc(cx, y + ry, w / 2, ry, 180, 360), [(x, y + ry), (x, y + h - ry)] + arc(cx, y + h - ry, w / 2, ry, 180, -180) + [(x + w, y + ry)]]
            area = arc(cx, y + ry, w / 2, ry, 180, 180) + arc(cx, y + h - ry, w / 2, ry, 0, 180)
            cy += ry * .7
        elif k == "cloud":
            bumps, area = max(7, min(12, int((w + h) / (70 * e)))), []
            for i in range(bumps):
                a0, a1 = (math.radians(-160 + 360 * j / bumps) for j in (i, i + 1))
                p, q = ((cx + .43 * w * math.cos(a), cy + .4 * h * math.sin(a)) for a in (a0, a1))
                m, r = (a0 + a1) / 2, math.dist(p, q) * .62
                area += bezier(p, (p[0] + r * math.cos(m), p[1] + r * math.sin(m)), (q[0] + r * math.cos(m), q[1] + r * math.sin(m)), q, 12)
            line = [area]
        elif k == "note":
            c = min(w, h) * .2
            area = [(x, y), (x + w - c, y), (x + w, y + c), (x + w, y + h), (x, y + h), (x, y)]
            line = [area, [(x + w - c, y), (x + w - c, y + c), (x + w, y + c)]]
        else:
            r = min(13 * e, h * .3)
            line, area = [round_box(x, y, w, h, r, 12 * e)], round_box(x, y, w, h, r)
        parts = [self.fill(area, tone, .07 if tone == "white" else .16, t=90)] if s.get("fill") is not False else []
        parts.append(self.ink(line, tone, 2.7 if tone == "white" else 3.2, 320, dash=bool(s.get("dash"))))
        if rows:
            parts += self.text(cx, y + 14 * e + len(rows) * size * .62 if big else cy, rows, size, t=130)
        parts[0]["rect"] = (x, y, x + w, y + h)
        return parts

    def edge(self, box, toward, name, gap):
        """Where a line from the middle of this box towards a point leaves it."""
        x0, y0, x1, y1 = box
        cx, cy, a, b = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 or 1, (y1 - y0) / 2 or 1
        dx, dy = toward[0] - cx, toward[1] - cy
        kind = self.round.get(str(name))
        k = 1 / (math.hypot(dx / a, dy / b) or 1) if kind in ("ellipse", "cloud") else 1 / ((abs(dx) / a + abs(dy) / b) or 1) if kind == "diamond" else min(a / (abs(dx) or 1e-9), b / (abs(dy) or 1e-9))
        k += gap * self.e / (math.hypot(dx, dy) or 1)
        return cx + dx * k, cy + dy * k

    def do_arrow(self, s, head=True):
        e, tone = self.e, s["tone"] or "lime"
        if "points" in s and "from" not in s:
            pts = [self.xy(s, *p) for p in map(pair, s["points"]) if p]
            b, line = pts[-1], smooth(pts)
        else:
            (a, box_a), (b, box_b) = self.spot(s, s.get("from")), self.spot(s, s.get("to"))
            if not a or not b:
                return None
            if box_a and box_b and box_a is not box_b and not (str(s.get("from")) in self.round or str(s.get("to")) in self.round):
                for i in (0, 1):                # straight across when the two face each other
                    lo, hi = max(box_a[i], box_b[i]), min(box_a[i + 2], box_b[i + 2])
                    if hi - lo > 24 * e and not (box_a[1 - i] < box_b[3 - i] and box_b[1 - i] < box_a[3 - i]):
                        mid, ahead = (lo + hi) / 2, box_b[1 - i] > box_a[1 - i]
                        p, q = (box_a[3 - i] + 6 * e, box_b[1 - i] - 8 * e) if ahead else (box_a[1 - i] - 6 * e, box_b[3 - i] + 8 * e)
                        a, b, box_a, box_b = ((mid, p), (mid, q), None, None) if i == 0 else ((p, mid), (q, mid), None, None)
                        break
            long = math.dist(a, b) or 1
            if s.get("side"):
                a, b = ((p[0] - s["side"] * (b[1] - a[1]) / long, p[1] + s["side"] * (b[0] - a[0]) / long) for p in (a, b))
            unit = 1 if s.get("px") else self.frame(s)[3] / self.unit(self.frame(s)[0])[0]
            bend = 2 * (s["bend"] * unit if "bend" in s else min(12 * e, .04 * long))
            m = (a[0] + b[0]) / 2 - bend * (b[1] - a[1]) / long, (a[1] + b[1]) / 2 + bend * (b[0] - a[0]) / long
            a, b = self.edge(box_a, m, s.get("from"), 5) if box_a else a, self.edge(box_b, m, s.get("to"), 8) if box_b else b
            line = bezier(a, m, b, n=max(10, int(long / 9)))
        long = sum(math.dist(p, q) for p, q in zip(line, line[1:]))
        ms = 190 + min(150, long / e / 4)
        parts = [self.ink([line], tone, 3.2, ms, dash=bool(s.get("dash")))]
        if head and s["k"] == "arrow" or s.get("head"):
            size = min(max(17 * e, 3.2 * e * self.thick * 4.4), max(9 * e, .3 * long))        # the head grows with the pen
            back = next((p for p in reversed(line) if math.dist(p, b) > min(.7 * size, long * .4)), line[0])
            turn = math.atan2(b[1] - back[1], b[0] - back[0])
            wing = lambda k: (b[0] - size * math.cos(turn + k), b[1] - size * math.sin(turn + k))
            parts.append(self.ink([[wing(.5), b, wing(-.46)]], tone, 3.1, 110, ms - 30, True))
        if s.get("text"):
            size = SIZES.get(str(s.get("size") or "s"), 21) * e
            rows = wrap(s["text"], size, max(150 * e, min(280 * e, long * .8)))
            wd, hd = max(wide(r, size) for r in rows) / 2 + 8 * e, len(rows) * size * .62 + 4 * e
            turn = math.atan2(line[-1][1] - line[0][1], line[-1][0] - line[0][0])
            off = abs(wd * math.sin(turn)) + abs(hd * math.cos(turn)) + 5 * e
            if s.get("side"):                   # away from the arrow that runs beside it
                off = -off
            elif math.cos(turn) < 0:
                off = -off
            spots = [(p[0] + k * math.sin(turn), p[1] - k * math.cos(turn)) for k in (off, -off) for p in (line[int(f * (len(line) - 1))] for f in (.5, .42, .58, .34, .66))]
            x, y = spots[0]
            solid = self.words + [o for o in self.at.values() if o[2] - o[0] < 420 * e]
            dx, dy = self.clear_of((x - wd, y - hd, x + wd, y + hd), [(p - x, q - y) for p, q in spots[1:]] + self.near(3), solid)
            parts += ([] if self.board else [self.chip(x + dx, y + dy, wd + 3 * e, hd + 2 * e, 90)]) + self.text(x + dx, y + dy, rows, size, t=140)
        parts[0]["rect"] = bounds(line)
        return parts

    def do_line(self, s):
        return self.do_arrow(s, False)

    def do_free(self, s):
        pts = [self.xy(s, *p) for p in map(pair, s["points"]) if p]
        return [self.ink([smooth(pts)], s["tone"] or "lime", 3.4, 400, dash=bool(s.get("dash")))] if len(pts) > 1 else None

    def do_path(self, s):
        """Real things. "d" is one outline, or a list of [outline, tone, "fill"]. "view" says which numbers it is drawn in; without it and without w and h they are the frame's own."""
        d = s["d"] if isinstance(s["d"], list) else [[s["d"], s["tone"], "fill" if s.get("fill") else ""]]
        items = []
        for one in d:
            one = [one] if isinstance(one, str) else [one.get("d"), one.get("tone"), "fill" if one.get("fill") else ""] if isinstance(one, dict) else list(one)
            words = [str(v).casefold() for v in one[1:] if v]
            found = svg(one[0])
            if found:
                items.append((found, next((TONE_WORDS[v] for v in words if v in TONE_WORDS), s["tone"] or "white"), any(v.startswith("fill") for v in words), "dash" in words))
        if not items:
            return None
        x0, y0, x1, y1 = bounds([p for i in items for line in i[0] for p in line])
        view, name = s.get("view"), str(s.get("id"))
        if isinstance(view, (list, tuple)) and len(view) == 4 and all(num(v) is not None for v in view) and num(view[2]) and num(view[3]):
            vx, vy, vw, vh = map(num, view)
        else:
            vx, vy, vw, vh = x0, y0, x1 - x0 or 1, y1 - y0 or 1
        if view or s.get("w") or s.get("h"):
            x, y, w, h = self.rect(s, 400, 400)
            k = min(w / vw, h / vh)
            self.views[name] = (vx, vy, k, x + (w - vw * k) / 2, y + (h - vh * k) / 2)
        else:
            f, fx, fy, fw, fh = self.frame(s)
            self.views[name] = (-s.get("x", 0), -s.get("y", 0), fw / self.unit(f)[0], fx, fy)
        vx, vy, k, px, py = self.views[name]
        put = lambda p: (px + (p[0] - vx) * k, py + (p[1] - vy) * k)
        parts, each = [], min(130, 420 / len(items))
        for n, (found, tone, full, dash) in enumerate(items):
            found = [[put(p) for p in line] for line in found]
            if full:
                parts += [self.fill(line, tone, .24, t=each * n + 120) for line in found if len(line) > 2]
            parts.append(self.ink(found, tone, num(s.get("ink"), 3.2), 380, each * n, dash=dash or bool(s.get("dash"))))
        x0, y0, x1, y1 = (*put((x0, y0)), *put((x1, y1)))
        if s.get("text"):
            size, rows = fit(s["text"], 23 * self.e, max(180 * self.e, x1 - x0), 60 * self.e)
            parts += self.text((x0 + x1) / 2, y1 + 14 * self.e + len(rows) * size * .62, rows, size, t=260)
        parts[0]["rect"] = (x0, y0, x1, y1)
        return parts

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
            found, closed = [[(v[0] + x * math.cos(turn) - y * math.sin(turn), v[1] + x * math.sin(turn) + y * math.cos(turn)) for x, y in arc(0, 0, rx, ry)]], True
        elif sort in ("box", "rect", "rectangle"):
            found, closed = [round_box(*v[:4], v[4] if len(v) > 4 else 0)], True
        elif sort in ("poly", "polygon", "triangle"):
            found, closed = [points + points[:1]], True
        elif sort == "path":
            found = svg(rest)
            closed = all(math.dist(line[0], line[-1]) < .06 * max(b - a for a, b in ((min(q), max(q)) for q in zip(*line))) for line in found)
        else:
            closed = sort == "blob" or len(points) > 3 and points[0] == points[-1]
            found = [ringed(points) if closed else points if sort == "line" else smooth(points)]
        if flip := re.search(r"mirror(?:ed)?\D{0,6}(%s)?" % NUMBER, look):
            axis = float(flip[1]) if flip[1] else ux / 2
            found = found + [[(2 * axis - x, y) for x, y in line] for line in found]
        found = [[self.xy(s, *p) for p in line] for line in found if len(line) > 1]
        thick = re.search(r"(?:thick|wide|width)\D{0,6}(%s)" % NUMBER, look)
        thick = max(w, float(thick[1]) * k) if thick else w
        pen = lambda line, c, much, **more: dict(self.ink(line, tone, ms=240, **more), w=round(much, 2), col=c, rim="#ffffff" if c == LINE else LINE)
        if not closed:                          # a wide line gets an outline too, unless it is black itself
            c = hexed(color) if color else LINE
            return ([pen(found, LINE, thick + 2 * w)] if thick > 3 * w and c != LINE else []) + [pen(found, c, thick)]
        parts = [dict(self.fill(line, tone, 1), col=hexed(color), keep=max(color) - min(color) < 12 and (color[0] < 60 or color[0] > 240)) for line in found] if color else []
        return parts if parts and re.search(r"\bplain\b", look) else parts + [pen(found, LINE, w)]

    def do_text(self, s):
        e = self.e
        size = (SIZES.get(str(s.get("size") or "m").casefold()) or num(s.get("size"), 25)) * e
        name, fx, fy, fw, fh = self.frame(s)
        x, y = self.xy(s, s.get("x", 0), s.get("y", 0))
        at = {"center": "middle", "centre": "middle", "middle": "middle", "right": "end", "end": "end"}.get(str(s.get("align", "left")).casefold(), "start")
        bare = not self.board and name == "screen" and s.get("by") is None
        if bare and not s.get("align"):         # straight on the screen x and y are the middle of the words, and without them it is the middle of the screen
            at, x, y = "middle", x if "x" in s else fx + fw / 2, y if "y" in s else fy + .46 * fh
        if str(s.get("size")).casefold() in ("fill", "full", "huge", "big") and not self.board:        # right across: as big as goes into 80% of the width and half the height
            at, x, bare = "middle", fx + fw / 2, True
            words, best = s["text"].split(), (0, [s["text"]])
            for n in range(1, min(3, len(words)) + 1):
                rows = parted(words, n)
                best = max(best, (min(.8 * fw / wide("".join(max(rows, key=len)), 100, 700) * 100, .5 * fh / n / 1.24), rows), key=lambda b: b[0] * (1 - .12 * (len(b[1]) - 1)))
            size = best[0]
            size *= min(1, .8 * fw / max(wide(r, size, 700) for r in best[1]))
            s = dict(s, w=self.unit(name)[0], text="\n".join(best[1]))
        room = s["w"] * fw / self.unit(name)[0] if s.get("w") else fx + fw - x if at == "start" else x - fx if at == "end" else 2 * min(x - fx, fx + fw - x)
        weight = 700 if size >= 28 * e else 600 if size >= 20 * e else 500
        rows = wrap(s["text"], size, max(room, 90 * e), weight)
        wd, hd = max(wide(r, size, weight) for r in rows), len(rows) * size * 1.24
        if bare and not s.get("align"):
            y -= hd / 2
        left = x if at == "start" else x - wd if at == "end" else x - wd / 2
        lead = None
        if s.get("by") is not None:             # next to what it names
            p, box = self.spot(s, s["by"])
            self.noting = True
            if p:
                x0, y0, x1, y1 = box or (*p, *p)
                g = 12 * e if box else 34 * e
                put = dict(right=(x1 + g, (y0 + y1 - hd) / 2), left=(x0 - g - wd, (y0 + y1 - hd) / 2), below=((x0 + x1 - wd) / 2, y1 + g * .7), above=((x0 + x1 - wd) / 2, y0 - g * .7 - hd))
                first = put.get(str(s.get("side")).casefold()) or min(put.values(), key=lambda q: self.cost((q[0], q[1], q[0] + wd, q[1] + hd)))
                left, y, at = *first, "start"
                lead = p if not box else self.own.get(str(s["by"])) or p
        elif self.board and self.dots and size < 34 * e and not s.get("w"):         # a label that floats far from everything comes closer to what is nearest
            cx, cy = left + wd / 2, y + hd / 2
            away = lambda q: math.hypot(max(0, abs(q[0] - cx) - wd / 2), max(0, abs(q[1] - cy) - hd / 2))
            q = min(self.dots, key=away)
            if (d := away(q)) > 80 * e:
                k = (d - 26 * e) / math.dist(q, (cx, cy))
                left, y = left + (q[0] - cx) * k, y + (q[1] - cy) * k
        x = left if at == "start" else left + wd if at == "end" else left + wd / 2
        dx, dy = self.clear_of((left, y, left + wd, y + hd), self.near())
        self.noting = False
        parts = [] if self.board or size >= 28 * e else [self.chip(left + dx + wd / 2, y + dy + hd / 2, wd / 2 + 11 * e, hd / 2 + 7 * e)]
        if lead:                                # a thin line from the words to the spot
            b = (left + dx, y + dy, left + dx + wd, y + dy + hd)
            if isinstance(lead, list):
                lead = min(lead, key=lambda q: math.dist(q, (max(b[0], min(b[2], q[0])), max(b[1], min(b[3], q[1])))))
                far = 34 * e                    # words right next to their thing need no line
            else:
                far = 14 * e
            a = (max(b[0] - 6 * e, min(b[2] + 6 * e, lead[0])), max(b[1], min(b[3], lead[1])))
            if math.dist(a, lead) > far:
                parts.append(self.ink([[a, lead]], "grey", 1.8, 160, 60, thin=True))
        return parts + self.text(x + dx, y + dy + hd / 2, rows, size, s["tone"] or "white", at, t=40, weight=weight)

    def do_board(self, s):
        return [self.plate(*self.rect(s, 1000, 1000))]

    # ---- laid out by the program
    def area(self, s, w, h):
        """The space for a flow or chart: what was asked for, or most of the frame."""
        ux, uy = self.unit(self.frame(s)[0])
        return self.rect(dict(dict(w=ux * w, h=uy * h), **s))

    def do_flow(self, s):
        e, (X, Y, W, H), nodes, edges = self.e, self.area(s, .86, .8), {}, []
        for n in s.get("nodes") or []:
            v = (n.get("id") or n.get("text"), n.get("text") or n.get("label"), n.get("tone")) if isinstance(n, dict) else tuple(n) if isinstance(n, (list, tuple)) else (n, n)
            nodes[str(v[0])] = (str(v[1] if len(v) > 1 and v[1] else v[0]), next((TONE_WORDS[str(t)] for t in v[2:] if str(t) in TONE_WORDS), None))
        for d in s.get("edges") or []:
            v = (d.get("from"), d.get("to"), d.get("text") or d.get("label") or "") if isinstance(d, dict) else tuple(d) if isinstance(d, (list, tuple)) else ()
            if len(v) >= 2 and str(v[0]) in nodes and str(v[1]) in nodes and v[0] != v[1]:
                edges.append((str(v[0]), str(v[1]), str(v[2] or "") if len(v) > 2 else ""))
        ids = list(nodes)
        if not ids:
            return None
        edges = edges or [(a, b, "") for a, b in zip(ids, ids[1:])]
        rank, order, busy, back = {}, [], set(), set()

        def visit(a):                       # an edge back to something still open is a loop, and does not push anything down
            busy.add(a)
            for p, q, _ in edges:
                if p == a and q in busy:
                    back.add((p, q))
                elif p == a and q not in rank:
                    visit(q)
            busy.discard(a)
            rank[a] = 0
            order.insert(0, a)
        for a in ids:
            if a not in rank:
                visit(a)
        for a in order:
            for p, q, _ in edges:
                if p == a and (p, q) not in back:
                    rank[q] = max(rank[q], rank[a] + 1)
        layers = [[a for a in ids if rank[a] == r] for r in range(max(rank.values()) + 1)]
        for _ in range(3):                  # keep connected things in line with each other
            for r, layer in enumerate(layers):
                spot = {a: i / (len(x) - 1) if len(x) > 1 else .5 for x in layers for i, a in enumerate(x)}
                tied = {a: [spot[p] for p, q, _ in edges if q == a and rank[p] < r] or [spot[a]] for a in layer}
                layer.sort(key=lambda a: sum(tied[a]) / len(tied[a]))
        down = str(s.get("way") or ("down" if len(layers) > 5 and W < 2 * H or W < H else "right")).casefold().startswith("d")
        across, along, most = (W, H, max(map(len, layers))) if down else (H, W, max(map(len, layers)))
        room = max([min(wide(t, 21 * e), 170 * e) + 26 * e for *_, t in edges if t] + [0])
        for k in (1.15, 1, .9, .8, .7, .6):
            size = 25 * e * k
            cap = min(300 * e * k, (across - 26 * e * (most - 1)) / most) if down else min(240 * e * k, (along - max(room * k, 46 * e) * (len(layers) - 1)) / len(layers))
            rows = {a: wrap(nodes[a][0], size, max(40 * e, cap - 34 * e * k)) for a in ids}
            dims = {a: (max(wide(r, size) for r in rows[a]) + 36 * e * k, max(62 * e * k, len(rows[a]) * size * 1.24 + 26 * e * k)) for a in ids}
            most_w = max(d[0] for d in dims.values())
            dims = {a: (max(d[0], .82 * most_w), d[1]) for a, d in dims.items()}
            deep = [max(dims[a][1 if down else 0] for a in x) for x in layers]
            tall = max(sum(dims[a][0 if down else 1] for a in x) + 26 * e * (len(x) - 1) for x in layers)
            gap = (along - sum(deep)) / max(1, len(layers) - 1)
            if gap >= (46 * e * k if down or not room else room * k) and tall <= across:
                break
        gap = max(18 * e, min(gap, 84 * e if down else max(92 * e, room * 1.2)))
        at, sub = (Y if down else X) + (along - sum(deep) - gap * (len(layers) - 1)) / 2, Scene(self.frames, self.scale, None, self.board)
        sub.e, sub.words, parts = e * max(k, .75), self.words, []
        for x_, d in zip(layers, deep):
            free = across - sum(dims[a][0 if down else 1] for a in x_)
            space = min(free / (len(x_) + 1), (140 if room and len(x_) > 1 else 90) * e)
            side = (X if down else Y) + (free - space * (len(x_) - 1)) / 2
            for a in x_:
                w, h = dims[a]
                x, y = (side, at + (d - h) / 2) if down else (at + (d - w) / 2, side)
                side += (w if down else h) + space
                sub.at[a] = self.at[a] = (x, y, x + w, y + h)
            at += d + gap
        for n, a in enumerate(order):
            x0, y0, x1, y1 = sub.at[a]
            tone, t = nodes[a][1] or ("lime" if rank[a] == 0 and len(layers) > 1 else "white"), 130 * rank[a] + 30 * layers[rank[a]].index(a)
            line = round_box(x0, y0, x1 - x0, y1 - y0, 13 * e, 12 * e)
            text = self.text((x0 + x1) / 2, (y0 + y1) / 2, rows[a], size, t=t + 110)
            sub.words += [box_of(p) for p in text]
            parts += [self.fill(line, tone, .07 if tone == "white" else .16, t=t + 70), self.ink([line], tone, 2.6, 260, t)] + text
        for p, q, text in edges:
            a, b, some = sub.at[p], sub.at[q], {"k": "arrow", "tone": "lime", "text": text, "from": p, "to": q}
            if (q, p) in [(x, y) for x, y, _ in edges] and abs(rank[p] - rank[q]) == 1:      # there and back again: two arrows side by side
                some["side"] = 11 * sub.e
            elif rank[q] <= rank[p]:        # a loop goes around the outside
                (px, py, qx, qy) = (a[2] + 7 * e, (a[1] + a[3]) / 2, b[2] + 9 * e, (b[1] + b[3]) / 2) if down else ((a[0] + a[2]) / 2, a[3] + 7 * e, (b[0] + b[2]) / 2, b[3] + 9 * e)
                some.update(px=True, bend=min(90 * e, 34 * e + 14 * e * abs(rank[p] - rank[q])) * (1 if down else -1), **{"from": (px, py), "to": (qx, qy)})
            made = sub.do_arrow(some) or []
            for part in made:
                part["t"] += 130 * rank[p] + 190
                part.pop("rect", None)
            parts += made
            sub.words += [box_of(x) for x in made if x["k"] == "text"]
        parts[0]["rect"] = (X, Y, X + W, Y + H)
        return parts

    def do_chart(self, s):
        e, (X, Y, W, H), kind, parts = self.e, self.area(s, .8, .74), str(s.get("type") or "bar").casefold(), []
        data = s.get("data")
        data = list(data.items()) if isinstance(data, dict) else [d if isinstance(d, (list, tuple)) else (d.get("label", d.get("name", "")), d.get("value", d.get("y"))) if isinstance(d, dict) else ("", d) for d in data]
        data = [(str(d[0]), [num(v, 0) for v in d[1:]], next((TONE_WORDS[str(t)] for t in d[2:] if str(t) in TONE_WORDS), None)) for d in data if len(d) > 1 and num(d[1]) is not None][:40]
        if not data:
            return None
        if s.get("title") or s.get("text"):
            size, rows = fit(s.get("title") or s["text"], 30 * e, W, 70 * e, 700)
            parts += self.text(X, Y + len(rows) * size * .62, rows, size, at="start", t=0, weight=700)
            Y, H = Y + len(rows) * size * 1.24 + 16 * e, H - len(rows) * size * 1.24 - 16 * e
        show = lambda v: f"{v:,.0f}" if abs(v) >= 1000 or v == int(v) else f"{v:.3g}"
        if kind == "pie":
            total, r, turn = sum(max(0, d[1][0]) for d in data) or 1, min(H * .44, W * .26), -90
            cx, cy, tones = X + W * .32, Y + H / 2, ["lime", "white", "blue", "amber", "violet", "red", "grey"]
            for n, (name, v, tone) in enumerate(data):
                part, tone, t, y = 360 * max(0, v[0]) / total, tone or tones[n % 7], 70 * n, Y + H / 2 + (n - (len(data) - 1) / 2) * 36 * e
                wedge = [(cx, cy)] + arc(cx, cy, r, r, turn, part) + [(cx, cy)]
                parts += [self.fill(wedge, tone, .3, t=t + 60), self.ink([wedge], tone, 2.6, 260, t), self.fill(arc(X + W * .66, y, 6 * e, 6 * e), tone, 1, t=t + 100)]
                parts += self.text(X + W * .66 + 18 * e, y, [f"{name}  {100 * max(0, v[0]) / total:.0f}%"], 20 * e, at="start", t=t + 120)
                turn += part
        else:
            every = [v for d in data for v in (d[1][:4] if kind.startswith("candle") else d[1][:1])]
            low, high = min(every), max(every)
            low = min(0, low) if kind == "bar" else low - .12 * ((high - low) or 1)
            high += .06 * ((high - low) or 1)
            step, foot, small = W / len(data), Y + H - 34 * e, 20 * e
            yy = lambda v: foot - (v - low) / ((high - low) or 1) * (foot - Y - 20 * e)
            base, xs, top = yy(0) if kind == "bar" else foot, [X + step * (n + .5) for n in range(len(data))], max(d[1][0] for d in data)
            crowd = math.ceil(max(wide(d[0], small, 500) + 10 * e for d in data) / step)
            parts += [self.ink([[(X, y), (X + W, y)]], "grey", 1, 200, 0, True, a=.3, thin=True) for y in (foot - f * (foot - Y - 20 * e) for f in (.25, .5, .75, 1))]
            parts.append(self.ink([[(X - 4 * e, base), (X + W + 4 * e, base)]], "white", 2.4, 240))
            for n, (name, v, tone) in enumerate(data):
                x, t = xs[n], 80 + min(60, 420 / len(data)) * n
                if kind == "bar":
                    bw, y1, tone = min(step * .58, 96 * e), yy(v[0]), tone or ("lime" if v[0] == top else "white")
                    r, d = min(7 * e, bw / 3, abs(base - y1)), 1 if y1 <= base else -1
                    bar = [(x - bw / 2, base), (x - bw / 2, y1 + r * d), (x - bw / 2 + r * .3, y1 + r * .3 * d), (x - bw / 2 + r, y1), (x + bw / 2 - r, y1), (x + bw / 2 - r * .3, y1 + r * .3 * d), (x + bw / 2, y1 + r * d), (x + bw / 2, base)]
                    parts += [self.fill(bar, tone, .9 if tone == "lime" else .2, 300, t, grow=round(base, 1)), self.ink([bar], tone, 2.4, 280, t)]
                    parts += self.text(x, y1 - 16 * e * d, [show(v[0])], (24 if bw > 40 * e else 18) * e, t=t + 190) if len(data) < 16 else []
                elif kind.startswith("candle") and len(v) > 3:
                    o, hi, lo, c = v[:4]
                    tone, bw, y0 = "lime" if c >= o else "red", min(step * .5, 46 * e), yy(max(o, c))
                    y1 = max(yy(min(o, c)), y0 + 3 * e)
                    body = [(x - bw / 2, y0), (x + bw / 2, y0), (x + bw / 2, y1), (x - bw / 2, y1), (x - bw / 2, y0)]
                    parts += [self.ink([[(x, yy(hi)), (x, y0)], [(x, y1), (x, yy(lo))]], tone, 2.4, 160, t, True), self.fill(body, tone, .5, 200, t + 60), self.ink([body], tone, 2.4, 220, t + 50)]
                if name and n % crowd == 0:
                    parts += self.text(x, foot + 19 * e, [name], small, "grey", t=t + 60, weight=500)
            if kind == "line":
                dots = [(x, yy(d[1][0])) for x, d in zip(xs, data)]
                parts += [self.fill([(dots[0][0], foot)] + dots + [(dots[-1][0], foot)], "lime", .12, 420, 200), self.ink([dots], "lime", 3.4, 450, 90, True)]
                if len(dots) < 16:
                    parts += [self.fill(arc(x, y, 5 * e, 5 * e), "lime", 1, 120, 120 + 420 * n / len(dots)) for n, (x, y) in enumerate(dots)]
                    for n in sorted({0, len(dots) - 1, max(range(len(data)), key=lambda i: data[i][1][0])}):
                        parts += self.text(dots[n][0], dots[n][1] - 19 * e, [show(data[n][1][0])], 22 * e, t=430)
        parts[0]["rect"] = (X, Y, X + W, Y + H)
        return parts

    def do_math(self, s):
        e, tex = self.e, str(s.get("tex") or s.get("text"))
        size = (SIZES.get(str(s.get("size") or "xl").casefold()) or num(s.get("size"), 44)) * e
        w, up, down, bits = formula(tex, size)
        name, fx, fy, fw, fh = self.frame(s)
        ux, uy = self.unit(name)
        X, Y = fx + s["x"] * fw / ux if "x" in s else fx + (fw - w) / 2, fy + s["y"] * fh / uy if "y" in s else fy + (fh - up - down) / 2
        W, H = s["w"] * fw / ux if "w" in s else 0, s["h"] * fh / uy if "h" in s else 0
        k = min(1, (W or fx + fw - X) / (w or 1), H / (up + down) if H else 1)
        if k < 1:
            w, up, down, bits = formula(tex, size * k)
        X, Y = X + max(0, (W - w) / 2), Y + max(0, (H - up - down) / 2)
        dx, dy = self.clear_of((X, Y, X + w, Y + up + down), self.near())
        X, Y, tone, parts = X + dx, Y + dy + up, s["tone"] or "white", []
        for b in bits:
            t = round(330 * b["x"] / (w or 1))
            if "v" in b:
                parts.append(dict(k="text", v=b["v"], x=round(X + b["x"], 1), y=round(Y + b["y"], 1), s=round(b["s"], 1), c=tone, at="start", b=400, f=b["f"], w=round(b["w"], 1), t=t, ms=110))
            else:
                parts.append(self.ink([[(X + p[0], Y + p[1]) for p in b["p"]]], tone, max(1.6, b["s"] / self.e / 19), 160, t, True, thin=True))
        parts[0]["rect"] = (X, Y - up, X + w, Y + down)
        return parts

    # ---- on top of what he is looking at
    def around(self, s, find, avoid):
        on, e, k, rects = s.get("on", s.get("to")), self.e, s["k"], None
        fx, fy, fw, fh = self.frames["screen"]
        if isinstance(on, (list, tuple)) and len(on) in (2, 4) and all(num(v) is not None for v in on):
            v = [num(x) for x in on] + [0, 0]
            rects = [(*self.xy(s, v[0], v[1]), *self.xy(s, v[0] + v[2], v[1] + v[3]))]
        elif isinstance(on, (list, tuple)) and len(on) == 3 and self.spot(s, on)[0]:
            rects = [self.spot(s, on)[0] * 2]
        elif on is not None:
            rects = [self.at[str(on)]] if str(on) in self.at else find(on) if find else None
        elif "x" in s and "y" in s:
            rects = [(*self.xy(s, s["x"], s["y"]), *self.xy(s, s["x"] + s.get("w", 0), s["y"] + s.get("h", 0)))]
        if not rects:
            return None
        x0, y0, x1, y1 = box = min(r[0] for r in rects), min(r[1] for r in rects), max(r[2] for r in rects), max(r[3] for r in rects)
        w, h, cx, cy = x1 - x0, y1 - y0, (x0 + x1) / 2, (y0 + y1) / 2
        dot, tone, text, parts = w < 4 and h < 4, s["tone"] or "lime", s.get("text"), []          # dot: a place, not a thing
        if k == "ring":
            if dot:
                w = h = 56 * e
            a, b = w / 2 + 13 * e + min(w * .035, 14 * e), h / 2 + 10 * e + min(h * .06, 10 * e)
            power, line = 2.2 if w < 1.6 * h else 3 if w < 4 * h else 4, []       # around something wide a real oval would be huge
            for i in range(121):                                  # once around and a bit past, drifting outwards like a hand does
                t, r = math.radians(-128 + 388 * i / 120), .985 + .055 * (i / 120) ** 2
                line.append((cx + a * r * math.copysign(abs(math.cos(t)) ** (2 / power), math.cos(t)), cy + b * r * math.copysign(abs(math.sin(t)) ** (2 / power), math.sin(t))))
            parts, box = [self.ink([line], tone, 4.2, 430)], bounds(line)
        elif k in ("underline", "mark"):
            for n, r in enumerate(rects[:12]):
                hi, t = r[3] - r[1], 130 * n
                if k == "mark":
                    parts.append(self.fill([(r[0] - 4 * e, r[1] + hi * .02), (r[2] + 5 * e, r[1] - hi * .03), (r[2] + 3 * e, r[3] + hi * .03), (r[0] - 5 * e, r[3])], tone, .36, 240, t, sweep=True))
                else:
                    y = r[3] + max(1.5 * e, min(5 * e, hi * .06))
                    parts.append(self.ink([bezier((r[0] - 3 * e, y + 1.5 * e), ((r[0] + r[2]) / 2, y - 2.5 * e), (r[2] + 5 * e, y + .5 * e), n=max(8, int((r[2] - r[0]) / 16)))], tone, 4, 260 if len(rects) < 3 else 180, t))
            box = (x0 - 4 * e, y0, x1 + 4 * e, y1 + 9 * e)
        elif k == "cross":
            d, tone = 22 * e if dot else 6 * e, s["tone"] or "red"
            a, b = w / 2 + d, min(h / 2 + d, w / 2 + d)
            parts = [self.ink([bezier((cx - a, cy - b), (cx + 4 * e, cy - 3 * e), (cx + a, cy + b))], tone, 4.6, 170), self.ink([bezier((cx + a, cy - b), (cx - 3 * e, cy - 4 * e), (cx - a, cy + b))], tone, 4.6, 170, 150)]
            box = (cx - a, cy - b, cx + a, cy + b)
        elif k == "tick":
            z, (tx, ty) = 17 * e, (cx, cy) if dot else (x1 + 28 * e if x1 + 50 * e < fx + fw else x0 - 30 * e, cy)
            parts = [self.ink([[(tx - z, ty + z * .05), (tx - z * .3, ty + z * .72)] + bezier((tx - z * .3, ty + z * .72), (tx + z * .15, ty - z * .3), (tx + z * 1.15, ty - z))[1:]], tone, 4.8, 300)]
            box = (min(x0, tx - z), min(y0, ty - z), max(x1, tx + z), max(y1, ty + z))
        elif k == "badge":
            r = 17 * e
            bx, by = (cx, cy) if dot else (max(fx + r + 2 * e, x0 - r * .55), max(fy + r + 2 * e, y0 - r * .35))
            parts = [self.fill(arc(bx, by, r, r), tone, 1, 180, solid=True)] + self.text(bx, by, [str(int(s.get("n") or 1))], 19 * e, "ink", t=70, weight=700)
            box = (min(x0, bx - r), min(y0, by - r), max(x1, bx + r), max(y1, by + r))
        elif k == "spot":
            p = 90 * e if dot else 12 * e
            box = (max(fx, x0 - p), max(fy, y0 - p), min(fx + fw, x1 + p), min(fy + fh, y1 + p))
            parts = [dict(k="spot", x=round(box[0], 1), y=round(box[1], 1), w=round(box[2] - box[0], 1), h=round(box[3] - box[1], 1), r=round(min(14 * e, (box[3] - box[1]) / 2), 1), t=0, ms=220)]
        else:                                                   # point: an arrow that flies in from the side with room
            far, best = 128 * e, None
            tw, th = (max(wide(r, 20 * e) for r in wrap(text, 20 * e, 420 * e)) + 28 * e, len(wrap(text, 20 * e, 420 * e)) * 25 * e + 18 * e) if text else (30 * e, 30 * e)
            for right in (cx < fx + fw * .62, cx >= fx + fw * .62):
                for below in (cy < fy + fh * .7, cy >= fy + fh * .7):
                    tip = (cx, cy) if dot else ((x1 + 9 * e) if right else (x0 - 9 * e), cy) if w < 420 * e else (cx, y1 + 9 * e if below else y0 - 9 * e)
                    tail = (tip[0] + (far if right else -far), tip[1] + (far * .62 if below else -far * .62))
                    mx, my = tail[0] + (.27 if right else -.27) * tw, tail[1] + (th / 2 + 6 * e if below else -th / 2 - 6 * e)
                    b = (mx - tw / 2, my - th / 2, mx + tw / 2, my + th / 2)
                    bad = sum(overlap(b, o) for o in list(avoid) + self.words) / (tw * th) + (max(0, fx - b[0]) + max(0, b[2] - fx - fw) + max(0, fy - b[1]) + max(0, b[3] - fy - fh)) / (20 * e)
                    if best is None or bad < best[0] - .15:
                        best = (bad, right, below, tip, tail)
            _, right, below, tip, tail = best
            self.e = e * 1.35                                   # a bolder pen than inside a diagram
            parts = self.do_arrow({"k": "arrow", "tone": tone, "px": True, "from": tail, "to": tip, "bend": (18 if right == below else -18) * e})
            self.e = e
            box = bounds([tail, tip])
        if text:
            size = 20 * e
            rows = wrap(text, size, min(420 * e, fw * .5))
            wd, hd, g = max(wide(r, size) for r in rows) / 2 + 14 * e, len(rows) * size * .62 + 9 * e, 12 * e
            left, right_, mx = box[0] + wd, box[2] - wd, (box[0] + box[2]) / 2
            spots = [(box[2] + g + wd, (box[1] + box[3]) / 2), (left, box[3] + g + hd), (left, box[1] - g - hd), (box[0] - g - wd, (box[1] + box[3]) / 2), (mx, box[3] + g + hd), (mx, box[1] - g - hd),
                     (right_, box[3] + g + hd), (left, box[3] + g + 3.4 * hd), (left, box[1] - g - 3.4 * hd)][w > .5 * fw:]
            if k == "point":
                spots = [(tail[0] + (wd * .55 if right else -wd * .55), tail[1] + (hd + 6 * e if below else -hd - 6 * e))]
            off = lambda p: max(0, fx + 6 * e - p[0] + wd) + max(0, p[0] + wd - fx - fw + 6 * e) + max(0, fy + 6 * e - p[1] + hd) + max(0, p[1] + hd - fy - fh + 6 * e)
            cost = lambda p: 1e4 * off(p) + sum(overlap((p[0] - wd, p[1] - hd, p[0] + wd, p[1] + hd), o) for o in list(avoid) + self.words)
            x, y = min(spots, key=lambda p: (round(cost(p) / (wd * hd * .4)), spots.index(p)))
            x, y = max(fx + wd + 6 * e, min(fx + fw - wd - 6 * e, x)), max(fy + hd + 6 * e, min(fy + fh - hd - 6 * e, y))
            self.words.append((x - wd, y - hd, x + wd, y + hd))
            parts += [self.chip(x, y, wd, hd, 170)] + self.text(x, y, rows, size, t=220)
        return parts


# ---- what came out ----------------------------------------------------------
def box_of(p):
    if p["k"] in ("pane", "spot"):
        return p["x"], p["y"], p["x"] + p["w"], p["y"] + p["h"]
    if p["k"] == "text":
        x = p["x"] - dict(start=0, middle=.5, end=1)[p["at"]] * p["w"]
        return x, p["y"] - .8 * p["s"], x + p["w"], p["y"] + .24 * p["s"]
    flat = [v for line in p["p"] or [p["area"]] for v in line]
    return min(flat[::2]), min(flat[1::2]), max(flat[::2]), max(flat[1::2])


def box_of_all(parts):
    return around_all([box_of(p) for p in parts])


def around_all(b):
    return min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b)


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


def lines(groups):
    """The pen strokes and words of a drawing, in order, for drawing it in another app: ("ink", points, tone) and ("text", x, y of the middle, words, size, tone)."""
    out = []
    for g in groups:
        for p in g["parts"]:
            if p["k"] == "ink":
                out += [("ink", list(zip(line[::2], line[1::2])), p["c"]) for line in p["p"]]
            elif p["k"] == "text":
                x0, y0, x1, y1 = box_of(p)
                out.append(("text", (x0 + x1) / 2, (y0 + y1) / 2, p["v"], p["s"], p["c"]))
    return out


def wants_board(shapes):
    """Does this need a quiet plate behind it? Marks on a page and a single doodle do not."""
    kinds = [s["k"] for s in map(clean, shapes if isinstance(shapes, (list, tuple)) else [shapes]) if s]
    return any(k in ("flow", "chart", "math") for k in kinds) or sum(k in NODES or k == "text" for k in kinds) > 1
