"""Diagrams that look drawn by somebody very good at it.

    a few plain lines (written by a model) -> script.read() -> boxes in boxes -> measured, placed, arrows led around things -> parts
    parts -> excalidraw() for his board, or screen.py for the page that draws over everything

The model decides what the picture says and which form it takes. Sizes, gaps, alignment, colours, icons and arrows are decided here,
so nothing can overlap, run out of its box or cross a word.
"""
import ast
import math
import random
import re

from geometry import apart, cover, cross, curve, edge_of, grow, hits, inside, lead, middle, soft_corners, solid, steady, thin, together
from script import BOXES, HOLDERS, Node, icon, read, stock

FONTS = dict(hand=("Excalifont", 5, 1.25), clean=("Nunito", 6, 1.35), loud=("Lilita One", 7, 1.15), code=("Comic Shanns", 8, 1.25))
TITLE, SUB, ZONE, LABEL, DETAIL, SMALL = 46, 23, 24, 22, 17.5, 17
DATES = re.compile(r"[\d'’]|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|mon|tue|wed|thu|fri|sat|sun)[a-z]*\b|(?:q|week|day|year|month|age)[ _]?\d", re.I)
SLICES = ["blue", "teal", "violet", "amber", "pink", "orange", "red", "grey"]


# ---- letters ----------------------------------------------------------------
def wide(text, size, font="hand"):
    w = stock("letters")[FONTS[font][0]]
    return sum(w.get(ch, 100 if ord(ch) > 0x2E80 else 62) for ch in text) * size / 100 * 1.015


def wrap(text, size, room, font="hand"):
    """Lines of about equal length, as few as fit."""
    words = text.split()

    def fill(limit):
        rows, now = [], ""
        for v in words:
            if now and wide(now + " " + v, size, font) > limit:
                rows.append(now)
                now = v
            else:
                now = (now + " " + v).strip()
        return rows + [now] if now else rows
    rows = fill(room)
    if len(rows) > 1:
        low, high = max(wide(v, size, font) for v in words), max(room, max(wide(v, size, font) for v in words))
        for _ in range(9):
            mid = (low + high) / 2
            low, high = (low, mid) if len(fill(mid)) <= len(rows) else (mid, high)
        rows = fill(high)
    return rows


class Words:
    """Some lines in one size: how big they are, and how they are drawn."""

    def __init__(self, text, size, room, tone="ink", font="hand", align="center"):
        self.rows = [r for t in ([text] if isinstance(text, str) else text) for r in wrap(t, size, room, font)]
        self.size, self.tone, self.font, self.align = size, tone, font, align
        self.w = max([wide(r, size, font) for r in self.rows], default=0)
        self.h = len(self.rows) * size * FONTS[font][2]

    def at(self, x, y, w=None, align=None, **more):
        align = align or self.align
        if w is not None:
            x += dict(left=0, center=(w - self.w) / 2, right=w - self.w)[align]
        return dict(k="text", x=x, y=y, w=self.w, h=self.h, rows=self.rows, size=self.size, tone=self.tone, font=self.font, align=align, **more)


def formula(text):
    """A curve such as "2x^2 - sin(x)" as something that can be asked for its height: only numbers, x and a few functions, nothing else is ever run."""
    text = re.sub(r"^\s*(?:y|[a-z]\s*\(x\))\s*=", "", text.casefold()).replace("^", "**").replace("²", "**2").replace("³", "**3").replace("−", "-").replace("·", "*").replace("×", "*").replace("π", "pi").replace("√", "sqrt").replace("log10", "lg")
    text = re.sub(r"(\d(?!e[-+]?\d)|\))\s*(?=[a-z(])", r"\1*", re.sub(r"\bx(?:\s*(?=\()|\s+(?=[a-z]))", "x*", text))          # 2x is 2*x, but 1e-3 is a number
    can = dict(lg=math.log10, sin=math.sin, cos=math.cos, tan=math.tan, sqrt=math.sqrt, exp=math.exp, log=math.log, ln=math.log, abs=abs, pi=math.pi, e=math.e)
    try:
        tree = ast.parse(text.strip(), mode="eval")
        ok = all(isinstance(q, (ast.Expression, ast.BinOp, ast.UnaryOp, ast.operator, ast.unaryop, ast.Load)) or isinstance(q, ast.Constant) and type(q.value) in (int, float) or isinstance(q, ast.Name) and (q.id == "x" or q.id in can)
                 or isinstance(q, ast.Call) and isinstance(q.func, ast.Name) and callable(can.get(q.func.id)) and not q.keywords for q in ast.walk(tree))
        for q in ast.walk(tree):
            if isinstance(q, ast.Constant):
                q.value = float(q.value)                        # 9**9**9 as whole numbers would never end
        run = compile(tree, "formula", "eval") if ok else None
    except (SyntaxError, ValueError, TypeError, RecursionError):
        return None

    def at(x):
        try:
            y = eval(run, {"__builtins__": {}}, dict(can, x=x))
            return float(y) if isinstance(y, (int, float)) and math.isfinite(y) else None
        except (ArithmeticError, ValueError, TypeError):
            return None
    return at if run else None


# ---- how big ----------------------------------------------------------------
class Sizes:
    """size_<kind>(n) gives n its natural width and height."""

    def across(self, n):
        return n.kind == "row" or n.kind == "zone" and "row" in n.flags

    def gaps(self, n, kids, flat):
        """The space between neighbours: more where arrows run, and enough for their words."""
        home, out = {d.id: i for i, k in enumerate(kids) for d in k.all()}, []
        for i in range(len(kids) - 1):
            over = [e for e in self.arrows if e["a"] in home and e["b"] in home and min(home[e["a"]], home[e["b"]]) <= i < max(home[e["a"]], home[e["b"]])]
            near = [e for e in over if abs(home[e["a"]] - home[e["b"]]) == 1] or over
            loop = max([self.label(e).w + 34 for e in self.arrows if flat and e["text"] and e["a"] in home and home[e["a"]] == home.get(e["b"]) == i + 1 and kids[i + 1].kind == "zone"
                     and not any({p.id, q.id} == {e["a"], e["b"]} for p, q in zip(kids[i + 1].kids, kids[i + 1].kids[1:]))], default=0)       # an arrow around something in the group needs room for its words beside it
            if not over and {kids[i].kind, kids[i + 1].kind} <= {"yes", "no", "item"}:
                out.append(13)
                continue
            if not over:
                held = kids[i].kind in HOLDERS or kids[i + 1].kind in HOLDERS
                out.append((38 if held else 26) + loop)
                continue
            need = max([(t.w if flat else t.h) + (32 if flat else 46) * bool(e["n"]) for e in near for t in [self.label(e)] if t.rows or e["n"]], default=0)
            fan = flat and need and len({e["b"] for e in over if not e["text"]}) > 1
            out.append(max(76 if flat else 60, need + (58 if flat else 36)) + 8 * min(3, len({e["a"] for e in over}) - 1) + 60 * bool(fan) + loop)
        return out

    def label(self, e):
        return Words(e["text"], SMALL, 150 * self.room, "mute")

    def measure(self, n):
        for k in n.kids:
            self.measure(k)
        getattr(self, "size_" + n.kind, self.size_card if n.kind in BOXES else self.size_box)(n)

    def even(self, kids, flat, loose=1.75):
        """Things of one kind side by side get one size, unless one of them is meant to stand out. Below each other all are equally wide."""
        same = [k for k in kids if k.kind in ("card", "data", "node", "who", "at") and not k.big and "plain" not in k.flags]
        for f in ("w", "h") if len(same) > 1 else ():
            most, least = max(getattr(k, f) for k in same), min(getattr(k, f) for k in same)
            if most < loose * least or f == ("h" if flat else "w"):
                for k in same:
                    setattr(k, f, most)
        stack = [k for k in kids if k.kind in ("card", "data") and "plain" not in k.flags] if not flat else []
        for k in stack:
            k.w = max(o.w for o in stack)

    def size_box(self, n):
        kids, pad = n.kids, 26 if n.kind == "zone" else 0
        n.head = Words(n.title, ZONE, 520, self.tone(n), align="left") if n.kind == "zone" and n.title else None
        n.note = Words(n.lines, SMALL, 420, "mute", align="left") if n.kind == "zone" and n.lines else None
        n.pad, n.under = pad, pad + (n.head.h + 14 if n.head else 0) + (n.note.h + 4 if n.note else 0)
        flat = self.across(n)
        self.even(kids, flat)
        for k in kids:
            if k.kind == "art" and flat:
                self.size_art(k, max([340] + [o.h for o in kids if o is not k]))
        n.gap = self.gaps(n, kids, flat)
        w = sum(k.w for k in kids) + sum(n.gap) if flat else max([k.w for k in kids], default=120)
        h = max([k.h for k in kids], default=30) if flat else sum(k.h for k in kids) + sum(n.gap)
        n.w, n.h = max(w, n.head.w + (42 if n.icon else 0) if n.head else 0, n.note.w if n.note else 0) + 2 * pad, h + n.under + pad

    def size_grid(self, n):
        n.many = int(n.words[0]) if n.words and re.fullmatch(r"[1-9]", n.words[0]) else 2 if len(n.kids) <= 4 else 3
        self.even(n.kids, True)
        rows = [n.kids[i:i + n.many] for i in range(0, len(n.kids), n.many)]
        n.cw, n.ch = max([k.w for k in n.kids], default=100), [max(k.h for k in r) for r in rows]
        n.w, n.h = n.many * n.cw + (n.many - 1) * 26, sum(n.ch) + 26 * (len(rows) - 1)

    def size_layers(self, n):
        for z in n.kids:
            if not z.kids:
                z.kids = [Node("card", f"{z.id}_{i}", t) for i, t in enumerate(z.lines)]
                z.lines = []
            z.kind, z.flags = "zone", z.flags | {"row", "band"}
            for k in z.kids:
                k.up, k.shade = False, z.tone
                self.measure(k)
            self.even(z.kids, True)
            z.head = Words(z.title, ZONE, 190, self.tone(z), align="left")
            z.note = Words(z.lines, SMALL, 190, "mute", align="left") if z.lines else None
            z.gap = self.gaps(z, z.kids, True)
        n.side = max([max(z.head.w + (44 if z.icon else 0), z.note.w if z.note else 0) for z in n.kids], default=0) + 50
        inner = max([sum(k.w for k in z.kids) + sum(z.gap) for z in n.kids], default=0)
        for z in n.kids:
            z.w, z.h = n.side + inner + 52, max([k.h for k in z.kids] + [z.head.h + (z.note.h + 4 if z.note else 0)]) + 36
        n.gap = [g if g > 45 else 16 for g in self.gaps(n, n.kids, False)]
        n.w, n.h = max([z.w for z in n.kids], default=0), sum(z.h for z in n.kids) + sum(n.gap)

    def size_versus(self, n):
        for k in n.kids:
            if k.kind != "zone":
                k.kind = "zone"
                k.kids = k.kids or [Node("item", title=t) for t in k.lines]
                k.lines = []
                self.measure(k)
        for row in zip(*(k.kids for k in n.kids)):              # what is compared stands at the same height
            if len({k.kind for k in row} - {"yes", "no", "item"}) <= 1 and row[0].kind not in HOLDERS:
                most = max(k.h for k in row)
                for k, z in zip(row, n.kids):
                    z.h, k.h = z.h + most - k.h, most
        w, h = max([k.w for k in n.kids], default=100), max([k.h for k in n.kids], default=100)
        for k in n.kids:
            k.w, k.h = w, h
        n.gap = [88] * max(0, len(n.kids) - 1)
        n.w, n.h = w * len(n.kids) + sum(n.gap), h

    def size_steps(self, n):
        many = len(n.kids)
        n.many = 1 if self.other and n is not self.top else max(1, many if many <= 5 else math.ceil(many / 2) if many <= 10 else 5)
        self.even(n.kids, True, 2.6)
        n.cw, n.ch = max([k.w for k in n.kids], default=100), max([k.h for k in n.kids], default=60)
        n.step = max([66] + [self.label(e).w + 48 for e in self.arrows if e["text"] and any(k.id == e["a"] for k in n.kids)])
        rows = math.ceil(many / n.many)
        n.w, n.h = min(many, n.many) * n.cw + max(0, min(many, n.many) - 1) * n.step, rows * n.ch + max(0, rows - 1) * 66

    def size_yes(self, n):
        n.text = Words(n.title, 20, 300 * self.room, "ink", align="left")
        n.w, n.h = n.text.w + 36, max(n.text.h, 26)
    size_no = size_item = size_yes

    def size_text(self, n):
        n.text = Words([n.title] + n.lines, 30 if n.big else 20, 420 * self.room, self.tone(n), align="center" if n.up else "left")
        n.w, n.h = n.text.w, n.text.h

    def size_stat(self, n):
        n.num = Words(" ".join(n.words) or n.title, 72 if n.big else 52, 600, self.tone(n, "blue"))
        n.text = Words(([n.title] if n.words else []) + n.lines, 18, 210 * self.room, "mute")
        n.w, n.h = max(n.num.w, n.text.w) + 12, n.num.h * .92 + n.text.h

    def size_code(self, n):
        n.text = Words("", 17, 900, "ink", "code", "left")
        n.text.rows = [r for r in [n.title] + n.lines if r]
        n.text.w, n.text.h = max([wide(r, 17, "code") for r in n.text.rows], default=60), len(n.text.rows) * 17 * 1.25
        n.w, n.h = n.text.w + 40, n.text.h + 32

    def size_note(self, n):
        n.text = Words([n.title] + n.lines, 20, 200 * self.room)
        n.w, n.h = max(120, n.text.w + 40), max(84, n.text.h + 36)

    def size_say(self, n):
        n.text = Words([n.title] + n.lines, 22 if n.big else 20, 260 * self.room)
        n.w, n.h = max(90, n.text.w + 44), n.text.h + 48

    def size_ask(self, n):
        n.text = Words([n.title] + n.lines, LABEL, 150 * self.room)
        n.w, n.h = n.text.w * 1.5 + 56, n.text.h * 1.55 + 48

    def size_list(self, n):
        n.head = Words(n.title, LABEL, 320, self.tone(n), align="left")
        n.kids = [k for k in n.kids if k.kind in ("yes", "no", "item")] + [Node("item", title=t) for t in n.lines]
        n.lines = []
        for k in n.kids:
            k.over = n
            self.size_yes(k)
        n.w = max([n.head.w] + [k.w for k in n.kids]) + 44
        n.h = 36 + n.head.h + sum(k.h + 8 for k in n.kids)

    def size_icon(self, n):
        n.mark = 84 if n.big else 58
        n.text = Words(n.title, LABEL + 4 * n.big, 190 * self.room)
        n.more = Words(n.lines, DETAIL, 200 * self.room, "mute")
        n.w, n.h = max(n.mark, n.text.w, n.more.w) + 8, n.mark + 8 + n.text.h + n.more.h

    def size_card(self, n):
        big, room = n.big, (250 if n.big else 190 if n.up else 230) * self.room
        n.icon = n.icon if n.icon and icon(n.icon) else None
        n.mark = 0 if not n.icon else (62 if big else 42) if n.up else 50 if big else 36
        left = not n.up and n.icon
        n.text = Words(n.title, 30 if big else LABEL, room, align="left" if left else "center")
        n.more = Words(n.lines, 20 if big else DETAIL, room * 1.08, "mute", align=n.text.align)
        px, py = (30, 24) if big else (20, 16)
        words, high = max(n.text.w, n.more.w), n.text.h + (n.more.h + 3 if n.more.rows else 0)
        if n.up:
            n.w, n.h = max(words, n.mark) + 2 * px, high + (n.mark + 8 if n.mark else 0) + 2 * py
        else:
            n.w, n.h = words + (n.mark + 16 if n.mark else 0) + 2 * px, max(high, n.mark) + 2 * py
        n.w, n.h = max(n.w, 104), max(n.h, 58) + (26 if n.kind == "data" else 0)
    size_node = size_card

    def size_who(self, n):
        n.up = True
        self.size_card(n)

    def size_at(self, n):
        n.when = Words(" ".join(n.words), 25, 400, self.tone(n, "blue"))
        self.size_card(n)

    def size_art(self, n, high=340):
        v = [float(t) for t in n.words if re.fullmatch(r"[\d.]+", t)]
        from scene import svg
        pts = [p for k in n.kids if k.kind == "path" for line in svg(k.title) for p in line]
        n.ox, n.oy = (min(a for a, _ in pts), min(b for _, b in pts)) if pts else (0, 0)
        n.aw, n.ah = (max(a for a, _ in pts) - n.ox, max(b for _, b in pts) - n.oy) if pts else (v + [320, 240])[:2] if len(v) >= 2 else (320, 240)
        n.k = max(.4, min(2.2, high / (n.ah or 1), 620 / (n.aw or 1)))          # it is made of lines, so it can be any size
        n.aw, n.ah, n.lead = n.aw * n.k, n.ah * n.k, [0, 0, 0, 0]
        for t in n.kids:
            if t.kind == "tag":
                t.side = next((f for f in ("in", "left", "right", "above", "below") if f in t.flags), None)
                align = dict(left="right", right="left").get(t.side, "center") if t.side else None
                t.text, t.more = Words(t.title, 24 if t.side == "in" else 20, 180, self.tone(t), align=align or "left"), Words(t.lines, 16.5, 180, "mute", align=align or "left")
                p = [float(v) for v in t.words if re.fullmatch(r"-?[\d.]+", v)]
                t.px, t.py = ((p[0] - n.ox) * n.k, (p[1] - n.oy) * n.k) if len(p) > 1 else (n.aw / 2, n.ah / 2)
                if not t.side:
                    t.side = "right" if t.px >= n.aw / 2 else "left"
                    t.text.align = t.more.align = "left" if t.side == "right" else "right"
                t.w, t.h = max(t.text.w, t.more.w), t.text.h + t.more.h
                if t.side != "in":
                    i = ("left", "right", "above", "below").index(t.side)
                    n.lead[i] = max(n.lead[i], (t.w if i < 2 else t.h) + 46)
        n.w, n.h = n.aw + n.lead[0] + n.lead[1], n.ah + n.lead[2] + n.lead[3] + (34 if n.title else 0)

    # forms
    def spread(self, n, core, near, gap, flat):
        """Things around a middle, on the smallest ring where nothing comes too close."""
        kids, many, r, boxes = n.kids, max(1, len(n.kids)), 80, []
        while r < 1200:
            n.rx, n.ry = r * flat, r
            boxes = [(x - k.w / 2, y - k.h / 2, x + k.w / 2, y + k.h / 2) for (x, y), k in zip(self.ring(n), kids)]
            if all(apart(a, b) >= near for i, a in enumerate(boxes) for b in boxes[:i]) and all(apart(a, core) >= gap for a in boxes):
                break
            r += 8
        all_ = boxes + [core]
        n.off = min(b[0] for b in all_), min(b[1] for b in all_)
        n.w, n.h = max(b[2] for b in all_) - n.off[0], max(b[3] for b in all_) - n.off[1]

    @staticmethod
    def ring(n):
        many = max(1, len(n.kids))
        return [(n.rx * math.cos(math.radians(n.start + 360 * i / many)), n.ry * math.sin(math.radians(n.start + 360 * i / many))) for i in range(many)]

    def size_cycle(self, n):
        self.even(n.kids, True, 2.6)
        n.text, n.more, n.start = Words(n.title, 32, 250), Words(n.lines, 19, 250, "mute"), -90
        n.mark = 76 if n.icon and icon(n.icon) else 0
        w, h = max(n.text.w, n.more.w, n.mark), n.text.h + n.more.h + n.mark
        self.spread(n, (-w / 2, -h / 2, w / 2, h / 2), 56, 44, 1.5)

    def size_hub(self, n):
        many = len(n.kids)
        n.core = Node("card", n.id + "_core", n.title, n.lines, n.icon, n.tone or "lime", {"big"})
        self.size_card(n.core)
        self.even(n.kids, True, 2.6)
        n.start = -45 if many == 4 else -90 if many % 2 else -90 + 180 / max(1, many)
        c = n.core
        self.spread(n, (-c.w / 2, -c.h / 2, c.w / 2, c.h / 2), 26, 62, 1.65)

    def size_timeline(self, n):
        for k in n.kids:
            if not hasattr(k, "when"):          # "2019: Founded" without its "at", or a card: it stands on the line all the same
                k.when = Words(next((v for v in k.words[:1] if re.search(r"\d", v)), ""), 25, 400, self.tone(k, "blue"))
        n.two = len(n.kids) > 4
        self.even(n.kids, True, 2.6)
        slot = max([max(k.w, k.when.w) for k in n.kids], default=100)
        n.slot = max((slot + 28) * (.62 if n.two else 1), max([k.when.w for k in n.kids], default=0) + 26)
        high = max([k.h for i, k in enumerate(n.kids) if n.two and i % 2 == 0], default=0)
        low = max([k.h for i, k in enumerate(n.kids) if not n.two or i % 2], default=0)
        n.edge, n.above = slot / 2 + 10, high + 52 if n.two else 46
        n.w, n.h = n.slot * max(0, len(n.kids) - 1) + slot + 70, n.above + low + 52

    def size_tree(self, n):
        n.root = Node("node", n.id + "_root", n.title, n.lines, n.icon, n.tone or "lime", {"big"})
        n.root.kids, n.rows = n.kids, {}
        leaves = lambda k: sum(leaves(c) for c in k.kids) if k.kids else 1
        depth = lambda k: 1 + max([depth(c) for c in k.kids], default=0)
        n.flat = (leaves(n.root) > 7 or depth(n.root) > 3) != self.other

        def level(k, d):
            k.up = not n.flat
            self.size_card(k)
            n.rows.setdefault(d, []).append(k)
            for c in k.kids:
                level(c, d + 1)
        level(n.root, 0)
        i, j = ("h", "w") if n.flat else ("w", "h")
        for r in n.rows.values():
            for f in ("w", "h"):
                most = max(getattr(k, f) for k in r)
                if f == j or most < 1.9 * min(getattr(k, f) for k in r):
                    for k in r:
                        setattr(k, f, most)
        n.apart = 18 if n.flat else 28

        def span(k):
            k.span = max(getattr(k, i), sum(span(c) for c in k.kids) + n.apart * (len(k.kids) - 1) if k.kids else 0)
            return k.span
        span(n.root)
        far = sum(max(getattr(k, j) for k in r) for r in n.rows.values()) + 64 * (len(n.rows) - 1)
        n.w, n.h = (far, n.root.span) if n.flat else (n.root.span, far)

    def size_sequence(self, n):
        n.cast, n.sends = [k for k in n.kids if k.kind != "send"], [k for k in n.kids if k.kind == "send"]
        for k in n.cast:
            k.kind = "who"
            self.size_who(k)
        for k in n.cast:
            k.w, k.h = max(c.w for c in n.cast), max(c.h for c in n.cast)
        names = {k.id: i for i, k in enumerate(n.cast)}
        n.sends = [s for s in n.sends if all(self.who(v) in names for v in s.words)]
        for s in n.sends:
            s.a, s.b = (names[self.who(v)] for v in s.words)
            s.text = Words(s.title, 19.5, 250)
        n.between, y, n.ys = [], (n.cast[0].h if n.cast else 0) + 34, []
        for i in range(max(0, len(n.cast) - 1)):
            need = max([s.text.w + 78 for s in n.sends if {s.a, s.b} == {i, i + 1}] + [s.text.w + 60 for s in n.sends if s.a == s.b == i], default=0)
            n.between.append(max(110, need - n.cast[0].w))
        for s in n.sends:
            y += s.text.h + 16 + 14 * (s.a == s.b)
            n.ys.append(y)
            y += 14
        n.w, n.h = sum(k.w for k in n.cast) + sum(n.between), y + 22
        if n.between and len(self.top.kids) == 1 and n.w < 1.45 * n.h:          # alone on the board it takes the room there is
            more = min(1.45 * n.h - n.w, .7 * n.w) / len(n.between)
            n.between, n.w = [g + more for g in n.between], n.w + more * len(n.between)

    def size_funnel(self, n):
        for k in n.kids:
            k.text, k.more = Words(k.title, 24, 260), Words(k.lines, 19, 260, "mute", align="left")
        n.most = max([k.text.w for k in n.kids], default=100) + 330
        side = max([k.more.w for k in n.kids], default=0)
        n.one = max([64] + [k.text.h + 34 for k in n.kids])
        n.w, n.h = n.most + (side + 70 if side else 0), (n.one + 8) * len(n.kids)
    size_pyramid = size_funnel

    def size_matrix(self, n):
        ends = [[t.strip() for t in re.split(r"\s*(?:>|→| to )\s*", t)] for t in [n.title] + n.lines]
        n.axis = [(e + ["", ""])[:2] for e in ends[:2] + [["", ""], ["", ""]]][:2]
        n.names = [Words(t, 25, 330, f) for t, f in zip(n.lines[1:5], ("blue", "lime", "grey", "amber"))]
        n.w, n.h = 900, 540

    def size_chart(self, n):
        n.head = Words(n.title, LABEL, 420, align="left") if n.title else None
        n.vals = [k for k in n.kids if k.kind == "value"]
        when, top = n.vals and all(DATES.match(v.title) for v in n.vals), n.head.h + 14 if n.head else 0
        long = len(n.vals) > 5 or any(wide(v.title, 17) > 110 for v in n.vals)
        n.way = next((f for f in ("pie", "line") if f in n.flags), "along" if long and not when else "up")       # names that are long or many are read better below each other
        n.names = [Words(v.title, 18.5 if n.way != "up" else 17, 170) for v in n.vals]
        side = max([t.w for t in n.names], default=60)
        if n.way == "pie":
            n.r = 165
            n.head, n.w, n.h = Words(n.title, LABEL, 150) if n.title else None, 2 * n.r + 2 * (max(side, 80) + 60), 2 * n.r + 60
        elif n.way == "along":
            n.w, n.h = side + 14 + 400 + 90, sum(max(44, t.h + 14) for t in n.names) + top
        else:
            slot = min(140, max([78] + [wide(v.title, 17) + 14 for v in n.vals]))
            n.w, n.h = 540 if n.way == "line" else max(320, slot * len(n.vals)), 280 + top

    def size_graph(self, n):
        n.head = Words(n.title, LABEL, 480, align="left") if n.title else None
        n.w, n.h = 560, 420 + (n.head.h + 10 if n.head else 0)


# ---- where ------------------------------------------------------------------
class Places:
    """place(n, x, y, w, h) puts n into this rectangle, and its things inside it."""

    def place(self, n, x, y, w, h):
        n.x, n.y, n.w, n.h = x, y, w, h
        put = getattr(self, "place_" + n.kind, None)
        if "band" in n.flags:
            self.place_band(n)
        elif put:
            put(n)
        elif n.kids and hasattr(n, "gap"):
            self.place_box(n)

    def place_box(self, n):
        flat, pad = self.across(n), n.pad
        x, y, w, h = n.x + pad, n.y + n.under, n.w - 2 * pad, n.h - n.under - pad
        wide_ = lambda k: k.kind in ("zone", "layers")
        extra = max(0, (w if flat else h) - sum(k.w if flat else k.h for k in n.kids) - sum(n.gap))
        more = extra / sum(map(wide_, n.kids)) if flat and any(map(wide_, n.kids)) else 0
        at, lists = (x if flat else y) + (0 if more else extra / 2), {"yes", "no", "item"} & {k.kind for k in n.kids}
        if n.kind == "zone" and n.head and not flat:
            loose = 0 if lists or len(n.kids) < 2 else min(46, extra / (len(n.kids) - 1))
            n.gap, at = [g + loose for g in n.gap], y + (0 if lists else (extra - loose * (len(n.kids) - 1)) / 2)
        tall, fills = max([k.h for k in n.kids if k.kind == "zone"], default=0), max([k.w for k in n.kids if k.kind in ("card", "data") and "plain" not in k.flags], default=0) if n.kind == "zone" and not flat else 0
        for k, g in zip(n.kids, n.gap + [0]):
            if flat:
                high = tall if k.kind == "zone" and k.h > .6 * tall else max(k.h, min(h, .85 * k.w)) if k.kind in ("chart", "graph") and "pie" not in k.flags else k.h
                self.place(k, at, y + (h - high) / 2, k.w + more * wide_(k), high)
                at += k.w + g
            else:
                each = w if wide_(k) or k.w == fills > w / 1.7 else k.w
                self.place(k, x + (0 if k.kind in ("yes", "no", "item") else (w - each) / 2), at, each, k.h)
                at += k.h + g
        i, home = 1 if flat else 0, {q.id: k for k in n.kids for q in k.all() if q.id}       # what is tied to something in a group stands level with it, and what is tied to that as well
        free = [k for k in n.kids if k.kind in BOXES or k.kind == ("col" if flat else "row")]
        fixed = [k for k in n.kids if k not in free and k.kids]
        for _ in range(2):
            new = []
            for k in free:
                ties = [(self.by[e[s]], self.by[e[t]]) for e in self.arrows for s, t in (("a", "b"), ("b", "a")) if home.get(e[s]) is k and home.get(e[t]) in fixed]
                if ties:
                    mine, theirs = ((min(q.box[i] for q in some) + max(q.box[i + 2] for q in some)) / 2 for some in zip(*ties))
                    at, low, high = k.box[i] + theirs - mine, (x, y)[i], (x + w - k.w, y + h - k.h)[i]
                    self.place(k, *((min(max(low, at), high) if j == i else k.box[j]) for j in (0, 1)), k.w, k.h)
                    new.append(k)
            fixed, free = fixed + new, [k for k in free if k not in new]

    def place_band(self, n):
        space = n.w - n.over.side - 52
        total = sum(k.w for k in n.kids) + sum(n.gap)
        more = min(60, max(0, space - total) / max(1, len(n.kids))) if all(k.kind == "card" for k in n.kids) else 0
        at = n.x + n.over.side + 26 + (space - total - more * len(n.kids)) / 2
        for k, g in zip(n.kids, n.gap + [0]):
            high = n.h - 36 if k.kind == "card" else k.h
            self.place(k, at, n.y + (n.h - high) / 2, k.w + more, high)
            at += k.w + g

    def place_layers(self, n):
        y = n.y
        for z, g in zip(n.kids, n.gap + [0]):
            self.place(z, n.x, y, n.w, z.h)
            y += z.h + g

    def place_versus(self, n):
        x = n.x
        for k, g in zip(n.kids, n.gap + [0]):
            self.place(k, x, n.y, k.w, n.h)
            x += k.w + g

    def place_grid(self, n):
        for i, k in enumerate(n.kids):
            r, col = divmod(i, n.many)
            w, h = (n.cw, n.ch[r]) if k.kind in ("card", "zone") else (k.w, k.h)
            self.place(k, n.x + col * (n.cw + 26) + (n.cw - w) / 2, n.y + sum(n.ch[:r]) + 26 * r + (n.ch[r] - h) / 2, w, h)

    def place_steps(self, n):
        for i, k in enumerate(n.kids):
            r, col = divmod(i, n.many)
            col = col if r % 2 == 0 else n.many - 1 - col           # there and back, so that no arrow has far to go
            self.place(k, n.x + col * (n.cw + n.step) + (n.cw - k.w) / 2, n.y + r * (n.ch + 66) + (n.ch - k.h) / 2, k.w, k.h)

    def place_cycle(self, n):
        n.cx, n.cy = n.x - n.off[0], n.y - n.off[1]
        for (a, b), k in zip(self.ring(n), n.kids):
            self.place(k, n.cx + a - k.w / 2, n.cy + b - k.h / 2, k.w, k.h)

    def place_hub(self, n):
        self.place_cycle(n)
        self.place(n.core, n.cx - n.core.w / 2, n.cy - n.core.h / 2, n.core.w, n.core.h)

    def place_timeline(self, n):
        n.axis = n.y + n.above
        for i, k in enumerate(n.kids):
            k.mid, k.top = n.x + n.edge + i * n.slot, n.two and i % 2 == 0
            self.place(k, k.mid - k.w / 2, n.axis - 52 - k.h if k.top else n.axis + 52, k.w, k.h)

    def place_tree(self, n):
        far = {d: max(k.w if n.flat else k.h for k in r) for d, r in n.rows.items()}

        def put(k, a, d, along):
            b = a + (k.span - (k.h if n.flat else k.w)) / 2
            k.x, k.y = (n.x + along, n.y + b) if n.flat else (n.x + b, n.y + along)
            a += (k.span - sum(c.span for c in k.kids) - n.apart * (len(k.kids) - 1)) / 2 if k.kids else 0
            for q in k.kids:
                put(q, a, d + 1, along + far[d] + 64)
                a += q.span + n.apart
        put(n.root, 0, 0, 0)

    def place_sequence(self, n):
        x = n.x
        for k, g in zip(n.cast, n.between + [0]):
            k.x, k.y = x, n.y
            x += k.w + g


# ---- drawing ----------------------------------------------------------------
class Pens:
    """draw_<kind>(n) adds the parts of n to the picture."""

    def add(self, **p):
        p.setdefault("stage", self.stage)
        p.setdefault("group", self.group)
        self.parts.append(p)
        if p["k"] == "text":
            self.words.append((p["x"], p["y"], p["x"] + p["w"], p["y"] + p["h"]))
        return p

    def rect(self, x, y, w, h, **more):
        return self.add(k="rect", x=x, y=y, w=w, h=h, **dict(dict(stroke=("ink", 4), fill=None, sw=2, soft=True), **more))

    def line(self, points, **more):
        return self.add(k="line", points=points, **dict(dict(stroke=("ink", 4), sw=2), **more))

    def arrow(self, points, **more):
        return self.add(k="arrow", points=points, **dict(dict(a=None, b=None, head=True, stroke=("ink", 4), sw=2.5, group=None), **more))

    def round(self, x, y, r, **more):
        return self.add(k="ellipse", x=x - r, y=y - r, w=2 * r, h=2 * r, **more)

    def mark(self, name, x, y, size, tone, shade=4, inner=None, **more):
        """An icon, its strokes as thick as they are on the sheet it was drawn on."""
        from scene import svg
        got, k, strokes = icon(name), size / 24, []
        for d in got[1] if got else ():
            lines = [thin([(x + a * k, y + b * k) for a, b in line], .3) for line in svg(d)]
            if got[0] == "logo":
                for ring in solid(lines):
                    self.line(ring, stroke=None, fill=(tone, shade), rough=0, closed=True, **more)
            else:
                strokes += lines
        size_ = lambda r: abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1])) / 2) if len(r) > 3 and math.dist(r[0], r[-1]) < 1.2 * k else 0
        for line in sorted(strokes, key=lambda r: -size_(r)):
            fill = inner if size_(line) > 9 * k * k else None
            self.line(line, stroke=(tone, shade), fill=fill, closed=bool(fill), sw=max(1.6, 1.65 * k), rough=0, **more)

    def own(self):
        """What follows is one thing: picked up as one on the board."""
        self.serial += 1
        self.group = f"g{self.serial}"

    def hold(self, n, box=None, frame=True):
        """n takes this place: arrows go around it and can be tied to it."""
        self.anchors[n.id] = box or n.box
        self.solid.append(n.box)
        if frame:
            x0, y0, x1, y1 = self.anchors[n.id]
            self.rect(x0, y0, x1 - x0, y1 - y0, id=n.id, stroke=None)

    def draw(self, n):
        self.stage += n.kind not in ("row", "col", "grid", "yes", "no", "item")
        was = self.group
        if n.kind in BOXES or n.kind in ("yes", "no", "item", "who"):
            self.own()
        (getattr(self, "draw_" + n.kind, None) or (self.draw_box if n.kind in HOLDERS or n.kind not in BOXES else self.draw_card))(n)
        self.group = was
        if n.kind not in ("list", "art", "matrix", "chart", "funnel", "pyramid", "tree", "sequence", "graph"):
            for k in n.kids[::-1] if "back" in n.flags else n.kids:            # in the order they were written
                self.draw(k)

    def draw_box(self, n):
        if n.kind != "zone":
            return
        tone, band = self.tone(n), "band" in n.flags
        self.group = f"z{n.id}"
        self.rect(n.x, n.y, n.w, n.h, id=n.id, stroke=(tone, 2), fill=(tone, 0), sw=1.5, dash="dash" in n.flags, zone=True)
        self.anchors[n.id] = n.box
        if n.head:
            high = n.head.h + (n.note.h + 4 if n.note else 0)
            x, y = n.x + 26, n.y + ((n.h - high) / 2 if band else 20)
            if n.icon and icon(n.icon):
                self.mark(n.icon, x, y + (min(n.head.h, 30) - 30) / 2, 30, tone)
                x += 42
            self.add(**n.head.at(x, y))
            if n.note:
                self.add(**n.note.at(x if band else n.x + 26, y + n.head.h + 4))
            self.solid.append((n.x + 26, y, x + n.head.w, y + n.head.h))
        self.group = None

    def draw_versus(self, n):
        for a, b in zip(n.kids, n.kids[1:]):
            x, y, t = (a.x + a.w + b.x) / 2, n.y + n.h / 2, Words("vs", 25, 100)
            self.round(x, y, 32, stroke=("ink", 4), fill=("amber", 1), sw=2.5, group="vs")
            self.add(**t.at(x - 32, y - t.h / 2, 64, group="vs"))

    def skin(self, n):
        """Its colours: quiet, unless it was given one or stands out."""
        own, tone = n.tone if n.tone != "ink" else None, self.tone(n)
        if n.big:
            tone = tone if tone != "ink" else "lime"
            return dict(stroke=(tone, 4), fill=(tone, 1), sw=3.5)
        if own:
            held = n.over and n.over.kind == "zone"
            return dict(stroke=(own, 4), fill=(own, 1 if held and n.over.tone != own else 0) if not (held and n.over.tone == own) else ("paper", 0), sw=2)
        return dict(stroke=(tone, 4), fill=("paper", 0), sw=2)

    def draw_card(self, n):
        x, y, w, h, look, top = n.x, n.y, n.w, n.h, self.skin(n), 0
        tone = look["stroke"][0]
        inner = ("paper", 0) if look["fill"][1] == 1 else (tone, 1)
        self.hold(n, frame="plain" in n.flags or n.kind == "data")
        if n.kind == "data":
            top = 26
            self.barrel(n, look)
        elif "plain" not in n.flags:
            self.rect(x, y, w, h, id=n.id, dash="dash" in n.flags, **look)
        words = n.text.h + (n.more.h + 3 if n.more.rows else 0)
        if n.up:
            at, left, room = y + top + (h - top - words - (n.mark + 8 if n.mark else 0)) / 2, x, w
            if n.mark:
                self.mark(n.icon, x + (w - n.mark) / 2, at, n.mark, tone, inner=inner)
                at += n.mark + 8
        else:
            pad = 30 if n.big else 20
            at, left, room = y + top + (h - top - words) / 2, x + pad, w - 2 * pad
            if n.mark:
                self.mark(n.icon, left, y + top + (h - top - n.mark) / 2, n.mark, tone, inner=inner)
                left, room = left + n.mark + 16, room - n.mark - 16
        self.add(**n.text.at(left, at, room))
        if n.more.rows:
            self.add(**n.more.at(left, at + n.text.h + 3, room))
        if n.number is not None:
            self.badge(n.number, x + 2, y + 2, tone)
    draw_node = draw_who = draw_data = draw_at = draw_card

    def badge(self, number, x, y, tone, r=17):
        t = Words(str(number), 21, 90, "paper")
        self.solid.append((x - r, y - r, x + r, y + r))
        self.round(x, y, r, stroke=(tone, 4), fill=(tone, 4), sw=2)
        self.add(**t.at(x - r, y - t.h / 2, 2 * r))

    def barrel(self, n, look):
        x, y, w, h, lid = n.x, n.y, n.w, n.h, 26
        half = lambda cy: [(x + w / 2 + w / 2 * math.cos(math.radians(t)), cy + lid / 2 * math.sin(math.radians(t))) for t in range(0, 181, 12)]
        self.line([(x + w, y + lid / 2), *half(y + h - lid / 2), (x, y + lid / 2)] + half(y + lid / 2)[::-1], closed=True, **look)
        self.add(k="ellipse", x=x, y=y, w=w, h=lid, **look)

    def draw_icon(self, n):
        self.hold(n)
        self.mark(n.icon or n.id, n.x + (n.w - n.mark) / 2, n.y, n.mark, self.tone(n), inner=(self.tone(n), 1))
        self.add(**n.text.at(n.x, n.y + n.mark + 8, n.w))
        if n.more.rows:
            self.add(**n.more.at(n.x, n.y + n.mark + 8 + n.text.h, n.w))

    def draw_text(self, n):
        self.hold(n, frame=self.tied(n))
        self.add(**n.text.at(n.x, n.y, n.w))

    def tied(self, n):
        return any(n.id in (e["a"], e["b"]) for e in self.arrows)

    def draw_stat(self, n):
        self.hold(n)
        self.add(**n.num.at(n.x, n.y, n.w))
        if n.text.rows:
            self.add(**n.text.at(n.x, n.y + n.num.h * .92, n.w))

    def draw_code(self, n):
        self.hold(n, frame=False)
        self.rect(n.x, n.y, n.w, n.h, id=n.id, stroke=("grey", 3), fill=("grey", 1), sw=1.5, rough=0)
        self.add(**n.text.at(n.x + 20, n.y + 16))

    def draw_note(self, n):
        turn, tone = random.Random(n.id).choice([-.022, .018, .026]), n.tone if n.tone and n.tone != "ink" else "amber"
        self.hold(n, frame=False)
        self.rect(n.x, n.y, n.w, n.h, id=n.id, stroke=(tone, 4), fill=(tone, 1), sw=1.5, soft=False, turn=turn)
        self.add(**n.text.at(n.x, n.y + (n.h - n.text.h) / 2, n.w, turn=turn))

    def draw_say(self, n):
        x, y, w, h, r, tone = n.x, n.y, n.w, n.h - 18, 18, self.tone(n)
        self.hold(n, (x, y, x + w, y + h))
        turn = lambda cx, cy, a: [(cx + r * math.cos(math.radians(t)), cy + r * math.sin(math.radians(t))) for t in range(a, a + 91, 15)]
        tail = x + min(w * .28, 60)
        self.line([*turn(x + r, y + r, 180), *turn(x + w - r, y + r, 270), *turn(x + w - r, y + h - r, 0), (tail + 20, y + h), (tail - 8, y + h + 20), (tail, y + h), *turn(x + r, y + h - r, 90)],
                  closed=True, stroke=(tone, 4), fill=(tone if tone != "ink" else "paper", 0))
        self.add(**n.text.at(x, y + (h - n.text.h) / 2, w))

    def draw_ask(self, n):
        tone = self.tone(n) if self.tone(n) != "ink" else "amber"
        self.hold(n, frame=False)
        self.add(k="diamond", x=n.x, y=n.y, w=n.w, h=n.h, id=n.id, stroke=(tone, 4), fill=(tone, 1), sw=2)
        self.add(**n.text.at(n.x, n.y + (n.h - n.text.h) / 2, n.w))

    def draw_list(self, n):
        self.hold(n, frame=False)
        self.rect(n.x, n.y, n.w, n.h, id=n.id, **self.skin(n))
        self.add(**n.head.at(n.x + 22, n.y + 16))
        y = n.y + 16 + n.head.h + 8
        for k in n.kids:
            k.x, k.y = n.x + 22, y
            self.draw_yes(k)
            y += k.h + 8

    def draw_yes(self, n):
        x, y, look = n.x, n.y + 3, dict(sw=3.5, rough=1)
        if n.kind == "yes":
            self.line([(x + 2, y + 11), (x + 8, y + 18), (x + 22, y + 1)], stroke=("lime", 4), **look)
        elif n.kind == "no":
            self.line([(x + 3, y + 2), (x + 19, y + 18)], stroke=("red", 4), **look)
            self.line([(x + 19, y + 2), (x + 3, y + 18)], stroke=("red", 4), **look)
        else:
            self.round(x + 11, y + 10, 4.5, stroke=(self.tone(n), 4), fill=(self.tone(n), 4), sw=1, rough=0)
        self.add(**n.text.at(x + 34, n.y))
        self.solid.append(n.box)
    draw_no = draw_item = draw_yes

    # forms
    def draw_cycle(self, n):
        kids, many = n.kids, len(n.kids)
        point = lambda a: (n.cx + n.rx * math.cos(math.radians(a)), n.cy + n.ry * math.sin(math.radians(a)))
        at = n.cy - (n.mark + n.text.h + n.more.h) / 2
        if n.mark:
            self.mark(n.icon, n.cx - n.mark / 2, at - 4, n.mark, self.tone(n) if self.tone(n) != "ink" else "lime")
        for t in (n.text, n.more):
            if t.rows:
                self.add(**t.at(n.cx - t.w / 2, at + n.mark + (n.text.h if t is n.more else 0)))
        self.solid.append((n.cx - .7 * n.rx, n.cy - .55 * n.ry, n.cx + .7 * n.rx, n.cy + .55 * n.ry))         # the middle belongs to what goes round: remarks stay outside
        for i, k in enumerate(kids if many > 1 else ()):
            to, step = kids[(i + 1) % many], 360 / many
            way = [point(-90 + step * (i + t / 60)) for t in range(61)]
            out = [p for p in way if not inside(p, grow(k.box, 9)) and not inside(p, grow(to.box, 11))]
            if len(out) > 5:
                self.arrow([out[round(j * (len(out) - 1) / 4)] for j in range(5)], a=k.id, b=to.id, curve=True, stroke=(self.tone(k), 4), sw=3, stage=90 + i)

    def draw_hub(self, n):
        a, c = middle(n.core.box), n.core
        for i, k in enumerate(n.kids):
            b = middle(k.box)
            p, q = edge_of(c.box, a, b, 8), edge_of(k.box, b, a, 10)
            far = max(1, math.dist(p, q))
            bow = .07 * far * (1 if (b[0] - a[0]) * (b[1] - a[1]) > 0 else -1)
            pts = [p, ((p[0] + q[0]) / 2 + (q[1] - p[1]) / far * bow, (p[1] + q[1]) / 2 - (q[0] - p[0]) / far * bow), q]
            into = "in" in k.flags
            self.arrow(pts[::-1] if into else pts, a=k.id if into else c.id, b=c.id if into else k.id, curve=True, both="both" in k.flags, stroke=(self.tone(k), 4), stage=90 + i)
        self.own()
        self.draw_card(c)
        self.anchors[n.id] = c.box

    def draw_timeline(self, n):
        y = n.axis
        self.arrow([(n.x, y), (n.x + n.w, y)], stroke=("ink", 3), sw=3.5)
        for k in n.kids:
            tone = self.tone(k) if self.tone(k) != "ink" else "blue"
            self.line([(k.mid, y - 10), (k.mid, k.y + k.h)] if k.top else [(k.mid, y + 10), (k.mid, k.y)], stroke=(tone, 3), sw=2, dash=True)
            self.round(k.mid, y, 10, stroke=(tone, 4), fill=(tone, 3), sw=2)
            self.add(**k.when.at(k.mid - k.when.w / 2, y + 16 if k.top else y - 16 - k.when.h))

    def draw_tree(self, n):
        def link(k):
            for c in k.kids:
                if n.flat:
                    a, b, m = (k.x + k.w, k.y + k.h / 2), (c.x, c.y + c.h / 2), k.x + k.w + 32
                    pts = [a, (m, a[1]), (m, b[1]), b]
                else:
                    a, b, m = (k.x + k.w / 2, k.y + k.h), (c.x + c.w / 2, c.y), k.y + k.h + 32
                    pts = [a, (a[0], m), (b[0], m), b]
                self.line(soft_corners(pts), stroke=(self.tone(c), 4 if self.tone(c) != "ink" else 3), sw=2.5, group=None, link=True)
                link(c)
        link(n.root)
        for row in n.rows.values():
            self.stage += 1
            for k in row:
                self.own()
                self.draw_card(k)
        self.anchors[n.id] = n.root.box

    def draw_sequence(self, n):
        for k in n.cast:
            x = k.x + k.w / 2
            self.line([(x, k.y + k.h), (x, n.y + n.h)], stroke=(self.tone(k), 2), sw=2, dash=True, rough=0, group=None)
            self.own()
            self.draw_card(k)
        for i, (s, y) in enumerate(zip(n.sends, n.ys)):
            a, b, y = n.cast[s.a], n.cast[s.b], n.y + y
            x0, x1, tone = a.x + a.w / 2, b.x + b.w / 2, self.tone(a)
            self.stage += 1
            self.group = f"m{self.serial}-{i}"
            if s.a == s.b:
                self.arrow(soft_corners([(x0, y - 12), (x0 + 40, y - 12), (x0 + 40, y + 10), (x0 + 6, y + 10)], 8), stroke=(tone, 4))
                self.add(**s.text.at(x0 + 52, y - s.text.h / 2, align="left"))
                continue
            side = 1 if x1 > x0 else -1
            self.arrow([(x0 + 4 * side, y), (x1 - 5 * side, y)], dash="dash" in s.flags, stroke=(tone, 4))
            self.badge(s.number or i + 1, x0, y, tone, 14)
            stops = sorted([x0, x1] + [c.x + c.w / 2 for c in n.cast if min(x0, x1) < c.x + c.w / 2 < max(x0, x1)], reverse=x1 < x0)
            a, b = next(((p, q) for p, q in zip(stops, stops[1:]) if abs(q - p) > s.text.w + 40), (x0, x1))
            self.add(**s.text.at(min(a, b) + 16 * (x1 > x0) * (a == x0), y - s.text.h - 5, abs(b - a) - 16 * (a == x0)))

    def draw_funnel(self, n, up=False):
        many, cx = max(1, len(n.kids)), n.x + n.most / 2
        order = ["blue", "teal", "lime", "amber", "orange", "red", "violet"]
        size = lambda t: n.most * (.34 + .66 * (t if up else 1 - t))
        for i, k in enumerate(n.kids):
            y, tone = n.y + i * (n.one + 8), k.tone or n.tone or ("lime" if k.big else order[i % len(order)] if up else "lime" if i == many - 1 and not any(o.big for o in n.kids) else "blue")
            a, b = 24 if up and i == 0 else size(i / many), size((i + 1) / many)
            self.stage += 1
            self.own()
            k.x, k.y, k.w, k.h = cx - max(a, b) / 2, y, max(a, b), n.one
            self.hold(k, (cx - (a + b) / 4, y, cx + (a + b) / 4, y + n.one))
            self.line([(cx - a / 2, y), (cx + a / 2, y), (cx + b / 2, y + n.one), (cx - b / 2, y + n.one)], closed=True, stroke=(tone, 4), fill=(tone, 1 if up or k.big or tone != "blue" else 0), sw=3.5 if k.big else 2)
            self.add(**k.text.at(cx - k.text.w / 2, y + (n.one - k.text.h) / 2 + 8 * (up and i == 0)))
            if k.more.rows:
                x = n.x + n.most + 56
                self.line([(cx + (a + b) / 4 + 10, y + n.one / 2), (x - 14, y + n.one / 2)], stroke=(tone, 3), sw=1.5, dash=True)
                self.add(**k.more.at(x, y + (n.one - k.more.h) / 2))

    def draw_pyramid(self, n):
        self.draw_funnel(n, True)

    def draw_matrix(self, n):
        x, y, w, h = n.x + 40, n.y, n.w - 40, n.h - 40
        self.group = f"mx{n.id}"
        for a, b, tone in ((0, 0, "blue"), (1, 0, "lime"), (0, 1, "grey"), (1, 1, "amber")):
            self.rect(x + a * w / 2 + 3, y + b * h / 2 + 3, w / 2 - 6, h / 2 - 6, stroke=None, fill=(tone, 0))
        spot = lambda k: ([float(t.rstrip("%")) for t in k.words if re.fullmatch(r"-?[\d.]+%?", t)] + [50, 50])[:2]
        taken = [grow((x + a / 100 * w, y + h - b / 100 * h) * 2, 24) for k in n.kids if k.kind == "dot" for a, b in [spot(k)]]
        for i, t in enumerate(n.names):          # the name of each part, in its outer corner or in the one where nothing is
            b, ends = y + (16 if i < 2 else h - 16 - t.h), [x + 22, x + w / 2 - 22 - t.w] if i % 2 == 0 else [x + w - 22 - t.w, x + w / 2 + 22]
            self.add(**t.at(min(ends, key=lambda a: sum(cover((a, b, a + t.w, b + t.h), o) for o in taken)), b))
        self.arrow([(x, y + h), (x + w, y + h)], group=self.group)
        self.arrow([(x, y + h), (x, y)], group=self.group)
        (l, r), (d, u) = n.axis
        for t, side in ((l, 0), (r, 1)):
            q = Words(t, 19, 300, "mute")
            self.add(**q.at(x + w - 6 - q.w if side else x + 6, y + h + 10)) if t else None
        for t, side in ((d, 0), (u, 1)):
            q = Words(t, 19, 300, "mute")
            self.add(**q.at(x - 22 - q.w / 2, (y + 6 + q.w / 2 if side else y + h - 6 - q.w / 2) - q.h / 2, turn=-math.pi / 2)) if t else None
        for k in n.kids:
            if k.kind != "dot":
                continue
            v = spot(k)
            px, py, tone = x + v[0] / 100 * w, y + h - v[1] / 100 * h, k.tone or ("lime" if k.big else "blue")
            t, s = Words([k.title] + k.lines, 27 if k.big else 20, 210), 17 if k.icon else 13 if k.big else 9
            self.stage += 1
            self.own()
            if k.icon:
                self.mark(k.icon, px - s, py - s, 2 * s, tone)
            else:
                self.round(px, py, s, stroke=(tone, 4), fill=(tone, 3), sw=2)
            spots = [(px + s + 8, py - t.h / 2), (px - s - 8 - t.w, py - t.h / 2), (px - t.w / 2, py + s + 4), (px - t.w / 2, py - s - 4 - t.h)]
            out = lambda a, b: a < x or b < y or a + t.w > x + w or b + t.h > y + h
            cut = lambda a, b: a < x + w / 2 < a + t.w or b < y + h / 2 < b + t.h
            a, b = min(spots, key=lambda p: sum(cover((*p, p[0] + t.w, p[1] + t.h), o) for o in self.words) + 9e3 * out(*p) + 900 * cut(*p))
            self.add(**t.at(a, b))
            self.anchors[k.id] = min(px - s, a), min(py - s, b), max(px + s, a + t.w), max(py + s, b + t.h)
            self.solid.append(self.anchors[k.id])

    def draw_chart(self, n):
        x, y, w, h = n.x, n.y, n.w, n.h
        self.group = f"ch{n.id}"
        self.hold(n, frame=self.tied(n))
        if n.head and n.way == "pie":
            self.add(**n.head.at(x + w / 2 - n.head.w / 2, y + h / 2 - n.head.h / 2))
        elif n.head:
            self.add(**n.head.at(x, y))
            y, h = y + n.head.h + 14, h - n.head.h - 14
        if n.vals:
            star = any("star" in v.flags for v in n.vals)
            for i, v in enumerate(n.vals):
                v.hot, v.say = "star" in v.flags or not star and (n.way != "line" or i == len(n.vals) - 1), f"{v.words[2]}{v.words[0]:,.10g}{v.words[1]}"
            getattr(self, "chart_" + n.way)(n, x, y, w, h, self.tone(n) if self.tone(n) != "ink" else "blue")

    def bar(self, x, y, w, h, tone, hot):
        self.stage += .01                       # one bar after the other
        self.rect(x, y, w, h, stroke=(tone, 4 if hot else 3), fill=(tone, 1), soft=False, rough=1 if min(w, h) > 12 else 0)

    def chart_up(self, n, x, y, w, h, tone):
        deep = max(t.h for t in n.names) + 8
        floor, low = y + h - deep, min(0, min(v.words[0] for v in n.vals))
        span, tall, slot = (max(0, max(v.words[0] for v in n.vals)) - low) or 1, h - deep - 32, w / len(n.vals)
        zero = floor + low / span * tall        # a loss hangs down from here
        self.line([(x, zero), (x + w, zero)], stroke=("ink", 3), sw=2)
        for i, (v, name) in enumerate(zip(n.vals, n.names)):
            high, each, c, mid = max(4, abs(v.words[0]) / span * tall), min(76, slot * .62), v.tone or (tone if v.hot else "grey"), x + slot * (i + .5)
            top = zero - high if v.words[0] >= 0 else zero
            self.bar(mid - each / 2, top, each, high, c, v.hot)
            t = Words(v.say, 23 if v.hot else 18, 120, c if v.hot else "mute")
            self.add(**t.at(mid - t.w / 2, top - t.h - 3))
            self.add(**name.at(mid - name.w / 2, floor + 7))

    def chart_along(self, n, x, y, w, h, tone):
        side, low, each = max(t.w for t in n.names) + 14, min(0, min(v.words[0] for v in n.vals)), h / len(n.vals)
        span = (max(0, max(v.words[0] for v in n.vals)) - low) or 1
        zero = x + side - low / span * (w - side - 96)          # a loss goes to the left from here
        for i, (v, name) in enumerate(zip(n.vals, n.names)):
            c, mid, thick = v.tone or (tone if v.hot else "grey"), y + each * (i + .5), min(38, .62 * each)
            long = max(5, abs(v.words[0]) / span * (w - side - 96))
            self.add(**name.at(x + side - 14 - name.w, mid - name.h / 2, align="right"))
            self.bar(zero if v.words[0] >= 0 else zero - long, mid - thick / 2, long, thick, c, v.hot)
            t = Words(v.say, 23 if v.hot else 18, 160, c if v.hot else "mute")
            self.add(**t.at(zero + (long if v.words[0] >= 0 else 0) + 10, mid - t.h / 2))
        self.line([(zero, y), (zero, y + h)], stroke=("ink", 3), sw=2)

    def chart_line(self, n, x, y, w, h, tone):
        vals, floor = n.vals, y + h - 30
        least, most = min(v.words[0] for v in vals), max(v.words[0] for v in vals)
        low = least - .4 * (most - least) if least > .3 * most else min(0, least)
        span, tall = (most - low) or 1, h - 72
        when = [float(v.title.replace(",", "")) for v in vals] if all(re.fullmatch(r"\d[\d,]*(?:\.\d+)?", v.title) for v in vals) else []
        if len(when) < 2 or when != sorted(set(when)):
            when = list(range(len(vals)))                       # years and other numbers stand as far apart as they are, or the line would lie
        far = (when[-1] - when[0]) or 1
        pts = [(x + 26 + (w - 52) * (t - when[0]) / far, floor - 10 - (v.words[0] - low) / span * (tall - 10)) for t, v in zip(when, vals)]
        self.line([(x, floor), (x + w, floor)], stroke=("ink", 3), sw=2)
        if len(pts) > 1:
            self.line([(pts[0][0], floor), *steady(pts), (pts[-1][0], floor)], closed=True, stroke=None, fill=(tone, 0), rough=0)
            self.line(steady(pts), stroke=(tone, 4), sw=3.5, rough=0)
        taken = []

        def write(t, a, b):
            """Only where no other number stands already."""
            box = (a - t.w / 2, b, a + t.w / 2, b + t.h)
            if not any(cover(grow(box, 4), o) for o in taken):
                taken.append(box)
                self.add(**t.at(box[0], b))
        for p, v, name in sorted(zip(pts, vals, n.names), key=lambda t: (not t[1].hot, t[1] is not vals[0], -t[0][0])):      # what matters first
            self.round(*p, 9 if v.hot else 6, stroke=(tone, 4), fill=(tone, 3) if v.hot else ("paper", 0), sw=2)
            t = Words(v.say, 25 if v.hot else 17, 200, tone if v.hot else "mute")
            write(name, p[0], floor + 7)
            write(t, p[0] - (0 if v.hot else min(12, p[0] - x)), p[1] - t.h - 12)

    def chart_pie(self, n, x, y, w, h, tone):
        whole, at, r, last = sum(abs(v.words[0]) for v in n.vals) or 1, -90, n.r, {}
        cx, cy, spare = x + w / 2, y + h / 2, iter([t for t in SLICES if t not in {v.tone for v in n.vals}] + SLICES * 9)
        for v, name in zip(n.vals, n.names):
            part = abs(v.words[0]) / whole
            c, turn, mid = v.tone or next(spare), 360 * part, math.radians(at + 180 * part)
            out = 12 if "star" in v.flags else 0        # the one that matters is pulled out a little
            ox, oy = cx + out * math.cos(mid), cy + out * math.sin(mid)
            way = [math.radians(at + turn * k / max(3, round(turn / 5))) for k in range(max(3, round(turn / 5)) + 1)]
            self.stage += .01
            self.line([(ox + r * math.cos(a), oy + r * math.sin(a)) for a in way] + [(ox + .55 * r * math.cos(a), oy + .55 * r * math.sin(a)) for a in way[::-1]], closed=True, stroke=(c, 4), fill=(c, 1), sw=2.5, rough=.5)
            t = Words(f"{v.say}" if v.words[1] == "%" else f"{v.say}%" if abs(whole - 100) < 1.5 else f"{v.say} · {100 * part:.0f}%", 17, 170, "mute")
            wide_, high, right = max(name.w, t.w), name.h + t.h, math.cos(mid) > 0
            px, py = cx + (r + out + 16) * math.cos(mid) - (0 if right else wide_), cy + (r + out + 16) * math.sin(mid) + (math.sin(mid) - 1) / 2 * high
            if right in last:                   # down on the right side, up on the left
                py = max(py, last[right] + 8) if right else min(py, last[right] - high - 8)
            last[right], tip = py + (high if right else 0), (px - 6 if right else px + wide_ + 6, py + high / 2)
            edge = (ox + (r + 5) * math.cos(mid), oy + (r + 5) * math.sin(mid))
            if math.dist(edge, tip) > 34:       # it had to move away: a thin line says whose it is
                self.line([edge, tip], stroke=(c, 3), sw=1.5, rough=0)
            name.tone = c
            self.add(**name.at(px, py, wide_))
            self.add(**t.at(px, py + name.h, wide_))
            at += turn

    def draw_graph(self, n):
        """Curves of formulas, exactly where they run."""
        num = [float(t) for t in n.words if re.fullmatch(r"-?\d+(?:\.\d+)?", t)]
        x0, x1 = num[:2] if len(num) > 1 and num[1] > num[0] else (-5, 5)
        runs = [(k, [(a, f(a)) for a in (x0 + (x1 - x0) * i / 240 for i in range(241))]) for k in n.kids if k.kind == "fn" for f in [formula(k.title)] if f]
        runs = [(k, run) for k, run in runs if sum(b is not None for _, b in run) > 1]          # sqrt(x-4) has a curve only beyond 4
        dots = [(k, *[float(v) for v in k.words if re.fullmatch(r"-?\d+(?:\.\d+)?", v)][:2]) for k in n.kids if k.kind == "dot"]
        dots = [d for d in dots if len(d) == 3]
        seen = sorted([b for _, run in runs for _, b in run if b is not None] + [0.0]) + [d[2] for d in dots]
        y0, y1 = num[2:4] if len(num) > 3 and num[3] > num[2] else (min(seen), max(seen))
        if len(num) < 4 and (y1 - y0) > 12 * (seen[int(.9 * len(seen)) - 1] - seen[int(.1 * len(seen))] or 1):       # 1/x runs away: show where it lives
            y0, y1 = seen[int(.08 * len(seen))], seen[int(.92 * len(seen)) - 1]
        y0, y1 = (y0, y1) if y1 > y0 else (y0 - 1, y1 + 1)
        if len(num) < 4:
            y0, y1 = y0 - .06 * (y1 - y0) * (y0 < 0), y1 + .08 * (y1 - y0)
        top, w, h = n.head.h + 10 if n.head else 0, n.w, n.h
        self.group = f"gr{n.id}"
        self.hold(n, frame=self.tied(n))
        if n.head:
            self.add(**n.head.at(n.x, n.y))
        say, marks = lambda v: next((f"{v / m:.4g}{u}" for m, u in ((1e12, "T"), (1e9, "B"), (1e6, "M")) if m <= abs(v) < 1e15), f"{v:.10g}" if abs(v) < 1e4 else f"{v:,.0f}" if abs(v) < 1e6 else f"{v:.0e}"), []
        for a, b in ((x0, x1), (y0, y1)):                               # round numbers, at most eight of them however large they are
            interval = (b - a) / 7 or b - a                         # a subnormal span may be too small even to divide
            ten = 10.0 ** math.floor(math.log10(interval)) or math.ulp(0.)
            step = next(s * ten for s in (1, 2, 5, 10, 20) if (b - a) / (s * ten) <= 7)
            marks.append([k * step for k in range(math.ceil(a / step - 1e-9), math.floor(b / step + 1e-9) + 1)])
        side = max([wide(say(v), 15) for v in marks[1]], default=0) + 14 if x0 >= 0 else 0              # with nothing left of zero the numbers stand beside the curves
        left, right, up, down = n.x + max(34, side), n.x + w - 30, n.y + top + 26, n.y + h - 34
        put = lambda a, b: (left + (a - x0) / (x1 - x0) * (right - left), down - (b - y0) / (y1 - y0) * (down - up))
        ox, oy = put(min(max(0, x0), x1), min(max(0, y0), y1))
        for i, some in enumerate(marks):                                # quiet lines there
            for v in some:
                p = put(v, y0) if i == 0 else put(x0, v)
                self.line([(p[0], up), (p[0], down)] if i == 0 else [(left, p[1]), (right, p[1])], stroke=("ink", 1), sw=1, rough=0)
                t = Words(say(v), 15, 90, "mute")
                if v:
                    self.add(**(t.at(p[0] - t.w / 2, min(oy + 5, down + 4)) if i == 0 else t.at(max(ox - 7 - t.w, n.x - 6), p[1] - t.h / 2)))
        self.arrow([(left - 6, oy), (right + 22, oy)], stroke=("ink", 3), group=self.group)
        self.arrow([(ox, down + 6), (ox, up - 22)], stroke=("ink", 3), group=self.group)
        names = [Words(t, 17, 200, "mute") for t in (n.lines + ["x", "y"][len(n.lines):])[:2]]
        self.add(**names[0].at(right + 22 - names[0].w, oy - names[0].h - 6))
        self.add(**names[1].at(ox + 12, up - 26))
        tones, lines = iter(["blue", "lime", "red", "violet", "amber", "teal"] * 3), []

        def label(texts, near, tone, size=21):
            """Beside one of these places, where it is on no curve and on no other words."""
            t, more = Words(texts[0], size, 230, tone, align="left"), Words(texts[1:], 16.5, 230, "mute", align="left")
            wd, hd = max(t.w, more.w), t.h + more.h
            best = None
            for order, (px, py) in enumerate(near):
                for a, b in ((14, -hd - 6), (-wd - 14, -hd - 6), (14, 6), (-wd - 14, 6), (18, -hd / 2), (-wd - 18, -hd / 2), (-wd / 2, -hd - 16), (-wd / 2, 16), (-wd / 2, -hd - 46), (-wd / 2, 46)):
                    box = (px + a, py + b, px + a + wd, py + b + hd)
                    bad = order * 6 + (30 if abs(b + hd / 2) > hd / 2 + 40 else 0) + sum(cover(grow(box, 4), o) for o in self.words) + 260 * sum(hits(p, q, grow(box, 3)) for p, q in lines) + 9e3 * (box[0] < left or box[2] > right + 26 or box[1] < up - 30 or box[3] > down)
                    if best is None or bad < best[0]:
                        best = bad, box
            self.add(**t.at(*best[1][:2]))
            if more.rows:
                self.add(**more.at(best[1][0], best[1][1] + t.h))
        drawn = []
        for k, run in runs:
            k.tone, parts = k.tone or next(tones), [[]]
            for a, b in run:
                if b is None or not y0 - .02 * (y1 - y0) <= b <= y1 + .02 * (y1 - y0):
                    parts += [[]] if parts[-1] else []
                else:
                    parts[-1].append(put(a, b))
            drawn.append((k, [q for part in parts if len(part) > 1 for q in part]))
            for part in (p for p in parts if len(p) > 1):
                self.stage += .1
                if "fill" in k.flags:
                    self.line([(part[0][0], oy), *part, (part[-1][0], oy)], closed=True, stroke=None, fill=(k.tone, 0), rough=0)
                part = thin(part, .25)
                self.line(part, stroke=(k.tone, 4), sw=4 if k.big else 3, dash="dash" in k.flags, rough=0)
                lines += list(zip(part, part[1:]))
        for k, a, b in dots:
            p, tone = put(a, b), k.tone or "red"
            self.stage += .1
            self.round(*p, 9, stroke=(tone, 4), fill=(tone, 3), sw=2)
            self.anchors[k.id] = grow((*p, *p), 9)
            self.words.append(grow((*p, *p), 9))
            label([k.title, *k.lines], [p], tone)
        for k, pts in drawn:
            if k.lines and pts:
                label(k.lines[:2], [pts[round((len(pts) - 1) * f)] for f in (.97, .85, .75, .03, .15, .6)], k.tone)

    def draw_art(self, n):
        from scene import svg
        x, y = n.x + n.lead[0], n.y + n.lead[2]
        if n.title:
            t = Words(n.title, LABEL, 400)
            self.add(**t.at(x + (n.aw - t.w) / 2, y))
            y += 34
        self.hold(n, (x, y, x + n.aw, y + n.ah), frame=self.tied(n))
        for k in n.kids:
            if k.kind == "path":
                for line in svg(k.title):
                    fill = "fill" in k.flags
                    self.line(thin([(x + (a - n.ox) * n.k, y + (b - n.oy) * n.k) for a, b in line], .4), closed=fill, stroke=(k.tone or "ink", 4), fill=(k.tone or "ink", 1) if fill else None, sw=4 if k.big else 2.5, dash="dash" in k.flags, rough=0)
        last = {}
        for k in sorted((k for k in n.kids if k.kind == "tag"), key=lambda k: k.py):
            p, t, left = (x + k.px, y + k.py), k, k.side == "left"
            if k.side == "in":                  # written on the thing itself
                self.add(**k.text.at(p[0] - k.text.w / 2, p[1] - t.h / 2))
                if k.more.rows:
                    self.add(**k.more.at(p[0] - k.more.w / 2, p[1] - t.h / 2 + k.text.h))
                continue
            if k.side in ("left", "right"):
                at = last[k.side] = max(p[1] - t.h / 2, last.get(k.side, -1e9))
                last[k.side] += t.h + 12
                tx = x - 36 - t.w if left else x + n.aw + 36
                end = (tx + t.w + 6 if left else tx - 6, at + t.h / 2)
            else:
                tx, at = p[0] - t.w / 2, y - 36 - t.h if k.side == "above" else y + n.ah + 36
                end = (p[0], at + t.h + 4 if k.side == "above" else at - 4)
            self.add(**k.text.at(tx, at, t.w))
            if k.more.rows:
                self.add(**k.more.at(tx, at + k.text.h, t.w))
            self.arrow([end, ((end[0] + p[0]) / 2, (end[1] + p[1]) / 2 - .06 * abs(end[0] - p[0])), p], curve=True, stroke=(self.tone(k), 4), sw=1.8, group=self.group)


# ---- the picture ------------------------------------------------------------
class Picture(Sizes, Places, Pens):
    def __init__(self, script, room=1.0, fold=False, turn=False, other=False):
        self.top, self.arrows, self.extra = read(script)
        kids = self.top.kids
        self.long = self.top.kind == "row" and len(kids) > 3
        if fold and self.long:                  # there and back again, instead of one long line
            half, rows = (len(kids) + 1) // 2, [Node("row", "row_1"), Node("row", "row_2", flags=["back"])]
            rows[0].kids, rows[1].kids = kids[:half], kids[half:][::-1]
            self.top = Node("col", "all")
            self.top.kids = rows
        self.trees = any(n.kind == "tree" or n.kind == "steps" and n is not self.top for n in self.top.all())
        self.turns = self.top.kind in ("row", "col") and len(kids) > 1
        if turn and self.turns:                 # the same thing on its side
            for n in [self.top] + [k for k in self.top.all() if k.kind in ("row", "col")][1:]:
                n.kind = "col" if n.kind == "row" else "row"
            for n in self.top.kids:
                n.flags -= {"row"}
        self.other, self.room, self.parts, self.stage, self.group, self.serial = other, room, [], 0, None, 0
        self.solid, self.words, self.anchors = [], [], {}               # what arrows go around; where words are; what arrows are tied to
        for n in self.top.all():                # a yes, a no or an item has no name of its own, but the arrows from step to step need one
            for i, k in enumerate(n.kids if n.kind == "steps" else ()):
                k.id = k.id or f"{n.id} {i + 1}"
        self.by = {n.id: n for n in self.top.all() if n.id}
        self.arrows = [e for e in (dict(e, a=self.who(e["a"]), b=self.who(e["b"])) for e in self.arrows) if e["a"] and e["b"] and e["a"] != e["b"]]
        self.settle(self.top)
        for n in self.top.all():
            if n.kind == "steps":
                for i, (a, b) in enumerate(zip(n.kids, n.kids[1:] + [None])):
                    a.number = a.number or i + 1
                    if b and not any({e["a"], e["b"]} == {a.id, b.id} for e in self.arrows):
                        self.arrows.append(dict(a=a.id, b=b.id, text="", n=None, dash=False, fat=False, both=False, head=True))
        self.measure(self.top)

    def finish(self):
        self.place(self.top, 0, 0, self.top.w, self.top.h)
        self.draw(self.top)
        self.group = None
        self.connect()
        self.around()
        return self

    def who(self, name):
        """The thing a name in an arrow means."""
        if name in self.by:
            return name
        low = lambda s: re.sub(r"\W+", "", s.casefold())
        return next((i for i, n in self.by.items() if low(name) and low(name) in (low(i), low(n.title), low(" ".join(n.words)) if n.kind == "at" else "")), None)

    def settle(self, n):
        """What a thing takes over from what it stands in."""
        for k in n.kids:
            k.over, k.shade = n, n.tone if n.tone and (n.kind in HOLDERS - {"hub", "tree"} or n.kind == "node") else n.shade
            k.up = not (n.kind == "steps" and self.other and n is not self.top) and n.kind not in ("col", "zone", "list") or n.kind == "zone" and "row" in n.flags
            self.settle(k)

    def tone(self, n, other="ink"):
        return n.tone or n.shade or other

    # ---- arrows
    def spot(self, name):
        return self.anchors.get(name) or self.by[name].box

    def connect(self):
        used, self.rims = [], []
        for x0, y0, x1, y1 in (n.box for n in self.top.all() if n.kind == "zone"):
            self.rims += [((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))]
        for e in sorted(self.arrows, key=lambda e: (not e["fat"], math.dist(middle(self.spot(e["a"])), middle(self.spot(e["b"]))))):
            e["path"] = self.route(e, used)
            used += [(p, q, (e["a"], e["b"], e["dash"], e["fat"])) for p, q in zip(e["path"], e["path"][1:])]
        for e in sorted(self.arrows, key=lambda e: e["fat"]):   # a second look, now that all of them are there: whoever is in the way of another tries again
            mine, rest = list(zip(e["path"], e["path"][1:])), [u for u in used if u[2][:2] != (e["a"], e["b"])]
            if any(not self.kin(e, name) and (together(p, q, a, b, 9) > 4 or cross(p, q, a, b)) for p, q in mine for a, b, name in rest) or any(not self.kin(e, name) and min(math.dist(t, a), math.dist(t, b)) < 15 for t in (e["path"][0], e["path"][-1]) for a, b, name in rest):
                e["path"] = self.route(e, rest)
                used = rest + [(p, q, (e["a"], e["b"], e["dash"], e["fat"])) for p, q in zip(e["path"], e["path"][1:])]
        for i, e in enumerate(self.arrows):
            e["i"], e["tone"] = 90 + i, self.arrow_tone(e)
            self.arrow(e["path"], a=e["a"], b=e["b"], head=e["head"], both=e["both"], dash=e["dash"], stroke=e["tone"], sw=4 if e["fat"] else 2.5, stage=e["i"], elbow=len(e["path"]) > 2)
        lines = [(p, q, e) for e in self.arrows for p, q in zip(e["path"], e["path"][1:])]
        for e in self.arrows:
            if e["text"] or e["n"]:
                self.name(e, lines)

    def arrow_tone(self, e):
        a, b = self.by[e["a"]], self.by[e["b"]]
        return (next((t for t in (a.tone, b.tone, a.shade) if t and t != "ink"), "lime"), 4) if e["fat"] else ("ink", 3)

    def kin(self, e, name):
        """May this arrow run along that one? Only when both look the same and leave or reach the same thing."""
        return name[2:] == (e["dash"], e["fat"]) and (name[0] == e["a"] and self.by[name[0]].kind != "ask" or name[1] == e["b"])

    def route(self, e, used):
        A, B, gap = self.spot(e["a"]), self.spot(e["b"]), 7
        twin = any(o["a"] == e["b"] and o["b"] == e["a"] for o in self.arrows)
        apart_ = 21 if e["n"] else 13
        within = lambda b: any(self.by[e[s]].kids and inside(middle(b), o) for s, o in (("a", A), ("b", B)))
        walls = [b for b in self.solid if b not in (A, B) and not within(b) and not (cover(b, A) > 0 and self.by[e["a"]].kind in ("icon", "say", "art")) and not (cover(b, B) > 0 and self.by[e["b"]].kind in ("icon", "say", "art"))]
        kin = lambda name: self.kin(e, name)
        for i in (0, 1):                        # straight, when they face each other and nothing is in between
            j = 1 - i
            if A[i + 2] + 12 >= B[i] and B[i + 2] + 12 >= A[i]:
                continue
            low, high = max(A[j], B[j]) + 12, min(A[j + 2], B[j + 2]) - 12
            for box in sorted((A, B), key=lambda b: b[j + 2] - b[j]):
                at = (box[j] + box[j + 2]) / 2 + (0 if not twin else apart_ if e["a"] < e["b"] else -apart_)
                p, q = [at, at], [at, at]
                p[i], q[i] = (A[i + 2] + gap - 2, B[i] - gap) if A[i + 2] < B[i] else (A[i] - gap + 2, B[i + 2] + gap)
                way, slack = 1 if A[i + 2] < B[i] else -1, 0
                for b, side in ((A, "a"), (B, "b")):    # a question is only as wide as its box in the middle
                    if self.by[e[side]].kind == "ask":
                        off = abs(at - (b[j] + b[j + 2]) / 2) / ((b[j + 2] - b[j]) / 2)
                        slack = max(slack, off)
                        (p if side == "a" else q)[i] += (-way if side == "a" else way) * off * (b[i + 2] - b[i]) / 2
                if low <= at <= high and slack < .45 and not any(hits(p, q, grow(b, 5)) for b in walls) and not any(together(p, q, a, b, 9) > 4 for a, b, name in used if not kin(name)):
                    return [tuple(p), tuple(q)]
        return lead(A, B, walls, used, kin, gap, rims=self.rims, tips=[self.by[e[s]].kind == "ask" for s in "ab"], zones=[n.box for n in self.top.all() if n.kind == "zone" and not {e["a"], e["b"]} & {k.id for k in n.all()}])

    def name(self, e, lines):
        """The words of an arrow beside its line, where they are on nothing else; its number on the line."""
        r, best, sizes, aside = 15, None, [self.label(e)], 2 if e["n"] else 7         # beside an upright arrow the words keep clear of its head
        if len(sizes[0].rows) == 1 and sizes[0].w > 70 and " " in e["text"]:
            sizes.append(Words(e["text"], SMALL, sizes[0].w * .62, "mute"))
        mine, others = [(p, q) for p, q, o in lines if o is e], [(p, q) for p, q, o in lines if o is not e]
        for t, (p, q) in ((t, s) for t in sizes for s in mine):
            far, flat = math.dist(p, q), abs(p[1] - q[1]) < 1
            if far < 26 and len(mine) > 1:
                continue
            own = 90 * any(together(p, q, a, b) > 8 for a, b in others)
            for f in (.5, .38, .62, .25, .75):
                x, y, off = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f, r + 5 if e["n"] else 7
                for side in (0, 1):
                    a, b = (x - t.w / 2, y + off if side else y - t.h - off) if flat else (x - off - aside - t.w if side else x + off + aside, y - t.h / 2)
                    box = (a, b, a + t.w, b + t.h)
                    bad = sum(cover(grow(box, 3), o) for o in self.solid + self.words) * .5 + 400 * sum(hits(*s, grow(box, 1)) for s in others + mine) + 170 * sum(hits(*s, grow(box, 2)) for s in self.rims)
                    bad += abs(f - .5) * 40 + side * 6 + own + 25 * (t is not sizes[0]) + (max(0, t.w + 16 - far) * .8 if flat else 8) - min(far, 200) * .05
                    if best is None or bad < best[0]:
                        best = bad, box, (x, y), t
        if best and best[3].rows:
            self.add(**best[3].at(*best[1][:2], stage=e["i"], group=None))
        if best and e["n"]:
            was, self.stage, self.group = self.stage, e["i"], f"n{e['i']}"
            self.badge(e["n"], *best[2], e["tone"][0] if e["fat"] else "blue", r)
            self.stage, self.group = was, None

    # ---- what stands around it
    def size(self):
        boxes = [reach(p) for p in self.parts]
        return min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)

    def callout(self, c):
        """A remark in handwriting beside a thing, with a small bent arrow to it."""
        name = self.who(" ".join(c.words)) or next((self.who(v) for v in c.words if self.who(v)), None)
        if not name:
            return
        self.stage += 1
        A, t = self.spot(name), Words([c.title] + c.lines, 21, 230, c.tone or "red")
        lines = [(p, q) for part in self.parts if part["k"] == "arrow" or part.get("link") for p, q in zip(part["points"], part["points"][1:])]
        zones = [n.box for n in self.top.all() if n.kind == "zone"]
        whole, mid, best = self.size(), middle(A), None
        full = self.solid + self.words + [n.box for n in self.top.all() if n.kind in ("matrix", "graph", "chart") and not inside(mid, n.box)]       # their empty parts mean something too
        for far in (56, 76, 100, 140, 190):
            for a in range(0, 360, 15):
                dx, dy = math.cos(math.radians(a)), math.sin(math.radians(a))
                p = edge_of(A, mid, (mid[0] + dx * 999, mid[1] + dy * 999), 0)
                cx, cy = p[0] + dx * far + t.w / 2 * dx, p[1] + dy * far + t.h / 2 * dy
                box = (cx - t.w / 2, cy - t.h / 2, cx + t.w / 2, cy + t.h / 2)
                end = edge_of(A, mid, (cx, cy), 0)
                i = 0 if abs(abs(end[0] - mid[0]) - (A[2] - A[0]) / 2) < .5 else 1
                end = [min(max(end[j], A[j] + .2 * (A[j + 2] - A[j])), A[j + 2] - .2 * (A[j + 2] - A[j])) if j != i else end[j] + (9 if end[j] > mid[j] else -9) for j in (0, 1)]
                start = edge_of(box, (cx, cy), end, 7)
                bad = sum(cover(grow(box, 8), o) for o in full) + 700 * sum(hits(*s, grow(box, 6)) for s in lines) + 200 * sum(cross(start, end, *s) for s in lines)
                bad += 260 * sum(min(math.dist(end, s[0]), math.dist(end, s[1])) < 26 for s in lines)
                bad += 500 * sum(hits(start, end, o) for o in self.solid if o != A and not inside(mid, o)) + 300 * sum(hits(start, end, o) for o in self.words) + far * 1.2
                bad += 900 * sum(cover(grow(box, 14), z) > 0 and not (z[0] + 8 <= box[0] and z[1] + 8 <= box[1] and box[2] + 8 <= z[2] and box[3] + 8 <= z[3]) for z in zones)
                bad += 2.2 * (max(0, whole[0] - box[0]) + max(0, box[2] - whole[2]) + max(0, whole[1] - box[1]) + max(0, box[3] - whole[3]))
                if best is None or bad < best[0]:
                    best = bad, box, start, end
        _, box, p, q = best
        side = .2 if (q[0] - p[0]) * (p[1] - q[1]) > 0 else -.2
        self.add(**t.at(*box[:2], group=None))
        self.solid.append(box)
        self.arrow([p, ((p[0] + q[0]) / 2 + side * (q[1] - p[1]), (p[1] + q[1]) / 2 - side * (q[0] - p[0])), q], b=name, curve=True, stroke=(c.tone or "red", 4), sw=2.2)

    def around(self):
        if not self.parts and not self.extra["title"]:
            return
        self.stage = 200
        for c in self.extra["callouts"]:
            self.callout(c)
        x0, y0, x1, y1 = self.size() if self.parts else (0, 0, 1280, 0)
        w, mid = x1 - x0, (x0 + x1) / 2
        if self.extra["key"]:
            self.stage, self.group = 300, "key"
            t = Words(self.extra["key"], 27, max(700, min(w * .9, 1000)), "key")
            for i, row in enumerate(t.rows):    # a felt pen went over it
                ww, y = wide(row, 27), y1 + 44 + i * 27 * 1.25
                a = mid - ww / 2 - 12
                self.line([(a, y + 1), (a + ww * .5, y - 2), (a + ww + 24, y), (a + ww + 20, y + 33), (a + ww * .45, y + 36), (a + 5, y + 34)], closed=True, stroke=None, fill=("pen", 1), rough=1.5)
            self.add(**t.at(mid - t.w / 2, y1 + 44))
        if self.extra["title"]:
            self.stage, self.group = -2, "title"
            t, s = Words(self.extra["title"], TITLE, 1240), Words(self.extra["sub"], SUB, 1100, "mute")
            y = y0 - t.h - (s.h + 8 if s.rows else 0) - 46
            self.add(**t.at(mid - t.w / 2, y))
            under, ww = y + t.h + 1, wide(t.rows[-1], TITLE)
            a = mid - ww / 2
            self.line(curve([(a + 4, under + 3), (a + ww * .3, under), (a + ww * .7, under + 3.5), (a + ww - 6, under - 1)]), stroke=("lime", 3), sw=4)
            if s.rows:
                self.stage = -1
                self.add(**s.at(mid - s.w / 2, under + 13))


def reach(p):
    if "points" in p:
        return min(a for a, _ in p["points"]), min(b for _, b in p["points"]), max(a for a, _ in p["points"]), max(b for _, b in p["points"])
    return p["x"], p["y"], p["x"] + p["w"], p["y"] + p["h"]


def make(script, shape=1.72):
    """The picture in the best of a few shapes: the one with the largest letters on a board as wide as a screen. Only the winner is drawn."""
    best, tries, extra = None, [(1.0,), (.82,), (1.25,)], None
    for how in tries:
        p = Picture(script, *how)
        extra = extra or 60 + 60 * bool(p.extra["title"]) + 34 * bool(p.extra["sub"]) + 40 * bool(p.extra["key"])       # what stands above and below
        w, h = max(1, p.top.w, wide(p.extra["title"], TITLE) if p.extra["title"] else 0), p.top.h + extra         # a cycle or a row with nothing in it has no width
        room, fold, turn, other = (how + (False,) * 3)[:4]
        bad = max(0, math.log(1.3 * max(w / 1505, h / 860))) + .25 * abs(math.log(w / h / shape)) + .06 * (room != 1) + .15 * fold + .1 * turn + .08 * other
        if len(how) == 1 and room == 1:
            tries += [(1.0, True), (1.25, True)] if p.long and w / h > 2.2 else []
            tries += [(1.0, False, True), (.82, False, True)] if p.turns and p.top.kind == "col" and w / h < 1.15 else []
            tries += [(1.0, False, False, True)] if p.trees else []
        if best is None or bad < best[0]:
            best = bad, p
    return best[1].finish()


# ---- Excalidraw -------------------------------------------------------------
SHADES = dict(red=("#fff5f5", "#ffc9c9", "#ff8787", "#fa5252", "#e03131"), pink=("#fff0f6", "#fcc2d7", "#f783ac", "#e64980", "#c2255c"), violet=("#f3f0ff", "#d0bfff", "#9775fa", "#7950f2", "#6741d9"),
              blue=("#e7f5ff", "#a5d8ff", "#4dabf7", "#228be6", "#1971c2"), teal=("#e6fcf5", "#96f2d7", "#38d9a9", "#12b886", "#099268"), lime=("#f4fce3", "#d8f5a2", "#a9e34b", "#82c91e", "#5c940d"),
              amber=("#fff9db", "#ffec99", "#ffd43b", "#fab005", "#f08c00"), orange=("#fff4e6", "#ffd8a8", "#ffa94d", "#fd7e14", "#e8590c"), grey=("#f8f9fa", "#e9ecef", "#ced4da", "#868e96", "#343a40"),
              pen=("#fff3bf", "#ffec99", "#ffd43b", "#fab005", "#f08c00"), ink=("#f8f9fa", "#e9ecef", "#ced4da", "#495057", "#1e1e1e"), paper=("#ffffff",) * 5, key=("#1e1e1e",) * 5)


DARK = dict(pen=("#2d4b00",) * 5, key=("#ffffff",) * 5, lime=("#eefbd3", "#c5ee86", "#5c940d", "#3f7d00", "#2a6a00"), amber=("#fff9db", "#ffec99", "#e67700", "#c96a00", "#b35c00"), teal=("#e6fcf5", "#96f2d7", "#12b886", "#0a8a68", "#067356"))     # its dark mode turns every colour around: these come out bright there


def steps(elements):
    """What a hand would draw at one go, in order: the headline, then thing after thing, the arrows, the remarks and the line under it."""
    at = {}
    for e in elements:
        s = e["stage"]
        at.setdefault(s if s < 1 or s >= 200 else ("things", s) if s < 90 else ("arrows", s), []).append(e)
    head, tail = [at[s] for s in sorted(s for s in at if not isinstance(s, tuple) and s < 1)], [at[s] for s in sorted(s for s in at if not isinstance(s, tuple) and s >= 200)]
    out = []
    for kind, most in (("things", 9), ("arrows", 3)):
        rows = [at[s] for s in sorted(s for s in at if isinstance(s, tuple) and s[0] == kind)]
        n = min(most, len(rows))
        out += [sum(rows[len(rows) * i // n:len(rows) * (i + 1) // n], []) for i in range(n)]
    return head + out + tail


def excalidraw(picture, tag="t", dark=False):
    """The parts as Excalidraw's own elements, in the order they are to appear, each with its stage."""
    out, tied, rnd = [], {}, random.Random(7)
    shades = {**SHADES, **DARK} if dark else SHADES
    hue = lambda c: shades[c[0]][c[1]] if c else "transparent"
    names = {p["id"]: f"{tag}-{i}" for i, p in enumerate(picture.parts) if p.get("id")}
    for i, p in enumerate(sorted(picture.parts, key=lambda p: (p["stage"], not p.get("zone")))):
        e = dict(id=names.get(p.get("id"), f"{tag}x{i}"), angle=p.get("turn", 0), strokeColor=hue(p.get("stroke")), backgroundColor=hue(p.get("fill")), fillStyle="solid", strokeWidth=p.get("sw", 2), strokeStyle="dashed" if p.get("dash") else "solid",
                 roughness=p.get("rough", 1), opacity=100, groupIds=[f"{tag}{p['group']}"] if p.get("group") else [], frameId=None, roundness=None, seed=rnd.randrange(1, 2 ** 31), version=1, versionNonce=rnd.randrange(1, 2 ** 31), isDeleted=False,
                 boundElements=[], updated=1, link=None, locked=False)
        if p["k"] == "text":
            text, tone = "\n".join(p["rows"]), p["tone"]
            e.update(type="text", x=p["x"], y=p["y"], width=p["w"], height=p["h"], text=text, originalText=text, fontSize=p["size"], fontFamily=FONTS[p["font"]][1], lineHeight=FONTS[p["font"]][2], textAlign=p["align"], verticalAlign="top", containerId=None,
                     autoResize=True, strokeColor="#495057" if tone == "mute" else shades[tone][4], strokeWidth=1)
        elif p["k"] in ("line", "arrow"):
            pts = list(p["points"])
            if p.get("elbow") and len(pts) == 3:
                p, pts = dict(p, elbow=False), soft_corners(pts, 16)
            if p.get("closed") and pts[0] != pts[-1]:
                pts.append(pts[0])
            x, y = pts[0]
            rel = [[round(a - x, 2), round(b - y, 2)] for a, b in pts]
            e.update(type=p["k"], x=x, y=y, points=rel, width=max(a for a, _ in rel) - min(a for a, _ in rel), height=max(b for _, b in rel) - min(b for _, b in rel), lastCommittedPoint=None, startBinding=None, endBinding=None, startArrowhead=None, endArrowhead=None)
            if p["k"] == "line":
                e["polygon"] = bool(p.get("closed"))
            else:
                e.update(endArrowhead="arrow" if p["head"] else None, startArrowhead="arrow" if p.get("both") else None, elbowed=bool(p.get("elbow")), roundness=dict(type=2) if p.get("curve") else None)
                if p.get("elbow"):
                    e.update(fixedSegments=[dict(index=k, start=rel[k - 1], end=rel[k]) for k in range(2, len(rel) - 1)] or None, startIsSpecial=False, endIsSpecial=False)
                for side, who, at in (("startBinding", p["a"], pts[0]), ("endBinding", p["b"], pts[-1])):
                    if who in names:
                        b = picture.spot(who) if who in picture.by else picture.anchors[who]
                        e[side] = dict(elementId=names[who], focus=0, gap=6, fixedPoint=[round((at[k] - b[k]) / ((b[k + 2] - b[k]) or 1), 4) for k in (0, 1)], mode="orbit")
                        tied.setdefault(names[who], []).append(dict(id=e["id"], type="arrow"))
        else:
            e.update(type=dict(rect="rectangle", ellipse="ellipse", diamond="diamond")[p["k"]], x=p["x"], y=p["y"], width=p["w"], height=p["h"], roundness=dict(type=3) if p.get("soft") else dict(type=2) if p["k"] == "diamond" else None)
        e["stage"] = p["stage"]
        out.append(e)
    for e in out:
        e["boundElements"] = tied.get(e["id"], [])
    return out
