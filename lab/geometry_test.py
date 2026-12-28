"""Boxes, lines, arrows and screens: the arithmetic under the drawings and under "put it on the other screen", held against plain counting.

    python lab/geometry_test.py                                  no model, no window, no real screen

Each rule is tried on many made-up cases, always the same ones. Screens lie left of and above the main one (below zero), stand upright, and have
different scales. Overlaps are counted pixel by pixel, lines are walked step by step, and everything must come out the same wherever on the desk it lies.
monitors_test.py has the ordinary screens and sentences; here are the edges, and what must be true of all of them.
"""
from here import LAB, ROOT, SCRATCH
import itertools, math, random, sys
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import geometry as G, monitors as M
bad, R = [], random.Random(20)


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else more, flush=True)
    ok or bad.append(what)


def every(what, cases, rule):
    """The rule holds for every case: it returns nothing, or what is wrong."""
    wrong, n = [], 0
    for c in cases:
        n += 1
        try: r = rule(*c)
        except Exception as e: r = repr(e)
        if r is not None and r is not True: wrong.append((c, r))
    check(f"{what} ({n})", n and not wrong, f"{len(wrong)} wrong, such as {str(wrong[:2])[:500]}")


def says(f, *a):
    try: return f(*a)
    except ValueError as e: return str(e)


def some(low, high, n=2): return tuple(R.randint(low, high) for _ in range(n))
def a_box(low=-12, high=12, most=10): x, y = some(low, high); return x, y, x + R.randint(1, most), y + R.randint(1, most)
def pixels(b): return {(x, y) for x in range(b[0], b[2]) for y in range(b[1], b[3])}
def close(a, b, by=1e-6): return len(a) == len(b) and all(math.dist(p, q) < by for p, q in zip(a, b))
def shift(b, x, y): return tuple(v + (x, y)[i % 2] for i, v in enumerate(b))
def area(r): return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1])) / 2
def to_line(p, a, b):
    """How far a point is from a piece of a line."""
    d = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2; t = max(0, min(1, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / d)) if d else 0
    return math.dist(p, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
def to_way(p, way): return min(to_line(p, a, b) for a, b in zip(way, way[1:] or way))


def boxes():
    print("--- boxes")
    pairs = [(a_box(), a_box()) for _ in range(500)]
    every("two boxes share as much as one counts, for drawings and for screens", pairs, lambda a, b: G.cover(a, b) == G.cover(b, a) == M.shared(a, b) == M.shared(b, a) == len(pixels(a) & pixels(b)))
    every("apart is below zero exactly when they overlap", pairs, lambda a, b: (G.apart(a, b) < 0) == bool(pixels(a) & pixels(b)) and G.apart(a, b) == G.apart(b, a))
    every("grown until it is no longer apart, it touches and does not overlap", [p for p in pairs if G.apart(*p) >= 0], lambda a, b: G.apart(G.grow(a, G.apart(a, b)), b) == 0 and not G.cover(G.grow(a, G.apart(a, b)), b))
    every("grow, and back; the middle stays", [(a, k) for a, _ in pairs for k in (0, 3, 50)], lambda a, k: G.grow(G.grow(a, k), -k) == a and G.middle(G.grow(a, k)) == G.middle(a) and G.inside(G.middle(a), a))
    b = (-1920, -300, -840, 1620)
    check("a point on an edge or a corner is not inside, a hair further in it is", not any(G.inside(p, b) for p in ((-1920, 0), (-840, 0), (-1000, -300), (-1000, 1620), (-1920, -300), (-840, 1620))) and all(G.inside(p, b) for p in ((-1919.9, 0), (-840.1, 0), (-1000, -299.9), (-1000, 1619.9))))
    check("two that touch: nothing in common, nothing between; the gap between two is counted", G.apart((0, 0, 9, 9), (9, 0, 18, 9)) == 0 == G.cover((0, 0, 9, 9), (9, 0, 18, 9)) and G.apart((0, 0, 9, 9), (14, 0, 18, 9)) == 5 and G.apart((0, 0, 9, 9), (14, -80, 18, -70)) == 70)


def lines():
    print("--- lines")
    def hits(p, q, b):
        """Walked in small steps. Nothing is said when it only grazes the box, for steps can miss that."""
        deep = max(min(x - b[0], b[2] - x, y - b[1], b[3] - y) for x, y in ((p[0] + (q[0] - p[0]) * k / 400, p[1] + (q[1] - p[1]) * k / 400) for k in range(401)))
        return None if abs(deep) < .1 else (deep > 0) == G.hits(p, q, b) == G.hits(q, p, b)
    every("a line goes through a box, or it does not", [(some(-15, 25), some(-15, 25), a_box()) for _ in range(400)], hits)
    b = (-10, -10, 10, 10)
    check("along an edge, up to an edge or over a corner is not through it", not any(G.hits(p, q, b) for p, q in (((-20, 10), (20, 10)), ((-10, -20), (-10, 20)), ((-20, 0), (-10, 0)), ((0, 20), (20, 0)), ((11, 0), (30, 0)))))
    check("just within an edge is, and so is a line that is wholly in it", G.hits((-20, 9.9), (20, 9.9), b) and G.hits((-20, 0), (-9.9, 0), b) and G.hits((-2, 1), (3, 4), b) and G.hits((0, 0), (0, 5), b))

    def crosses(p, q, a, b):
        d = (q[0] - p[0]) * (b[1] - a[1]) - (q[1] - p[1]) * (b[0] - a[0])
        t, s = (((a[0] - p[0]) * (v[1]) - (a[1] - p[1]) * (v[0])) / d for v in ((b[0] - a[0], b[1] - a[1]), (q[0] - p[0], q[1] - p[1]))) if d else (-1, -1)
        return (1e-9 < t < 1 - 1e-9 and 1e-9 < s < 1 - 1e-9) == G.cross(p, q, a, b) == G.cross(a, b, q, p)
    every("two lines cross, or they do not; touching is not crossing", [tuple(some(-9, 9) for _ in range(4)) for _ in range(600)], crosses)

    def along(x, y, u, v, off, up):
        t = lambda *p: p[::-1] if up else p
        got = G.together(t(x, 5), t(y, 5), t(u, 5 + off), t(v, 5 + off), 3); return got == (len(set(range(*sorted((x, y)))) & set(range(*sorted((u, v))))) if off < 3 else 0) or got
    every("how long two arrows run on top of each other, level and upright, either way round", [(*some(-20, 20, 4), off, up) for _ in range(80) for off in (0, 2, 3) for up in (0, 1)], along)
    check("a level and an upright one never do, nor a slanting one", G.together((0, 0), (9, 0), (0, 0), (0, 9)) == 0 == G.together((0, 0), (9, 0), (0, 0), (9, 5)))
    for up in (0, 1):
        t = lambda *p: p[::-1] if up else p; o = lambda x, y, near=0, far=100: G.over(t(near, y), t(far, y), t(x, -10), t(x, 10))
        check(f"{'an upright' if up else 'a level'} arrow goes over another: in its way and at its far end, not at the near end, past it, or at the other's own ends", o(50, 0) and o(100, 0) and o(-50, 3, -90, -10) and not any((o(0, 0), o(120, 0), o(-5, 0), o(50, 10), o(50, -10), o(50, 40))))

    def edge(b, k, q, gap):
        p = tuple(b[i] + (b[i + 2] - b[i]) * k[i] for i in (0, 1)); far = math.dist(p, q)
        if G.inside(q, b) or far < 1: return None
        at, on = G.edge_of(b, p, q, gap), G.edge_of(b, p, q, 0)
        return (abs(max(b[0] - on[0], on[0] - b[2], b[1] - on[1], on[1] - b[3])) < 1e-6 and to_line(on, p, q) < 1e-6 and abs(math.dist(at, on) - gap) < 1e-6 and abs(math.dist(at, p) - math.dist(on, p) - gap) < 1e-6) or (at, on)
    every("where a line leaves a box: on its edge, on the line, and as much further as asked", [(a_box(-300, 100, 90), (R.uniform(.1, .9), R.uniform(.1, .9)), some(-400, 400), R.choice((0, 7, 20))) for _ in range(400)], edge)
    check("from a point to itself it stays there", G.edge_of(b, (3, 4), (3, 4), 7) == (3, 4))


def shapes():
    print("--- shapes")
    ways = [[(sum(R.randint(20, 90) for _ in range(i)) - 500, R.randint(-300, 300)) for i in range(1, n)] for n in (3, 4, 5, 9) for _ in range(40)]; ways = [sorted(w) for w in ways]
    every("a soft corner begins and ends where the line did, cuts no more than it may, and leaves the straight parts straight", [(w, r) for w in ways for r in (8, 14)], lambda w, r: (s := G.soft_corners(w, r)) and s[0] == w[0] and s[-1] == w[-1] and all(to_way(p, w) <= r / 2 + 1e-6 for p in s) and all(min(math.dist(c, p) for p in s) <= r / 2 + 1e-6 for c in w))
    every("  and no corner of it is as sharp as before", [(w,) for w in ways if len(w) > 2], lambda w: len(s := G.soft_corners(w)) == 2 + 5 * (len(w) - 2) and all(c not in s for c in w[1:-1]))
    check("a straight line of two points stays as it is", G.soft_corners([(-5, 0), (9, 9)]) == [(-5, 0), (9, 9)])
    every("  a corner point given twice, or a hair further on, is that same corner", [(w, i, d) for w in ways if len(w) > 2 for i in (1, len(w) - 2) for d in (0, .5)], lambda w, i, d: close(G.soft_corners(w[:i + 1] + [(w[i][0] + d, w[i][1])] + w[i + 1:]), G.soft_corners(w)))
    check("  so is the first or the last point given twice", G.soft_corners([(0, 0), (0, 0), (90, 0), (90, 90), (90, 90)]) == G.soft_corners([(0, 0), (90, 0), (90, 90)]))
    every("a curve goes through each of its points, in their order", [(w, n) for w in ways for n in (4, 10)], lambda w, n: len(c := G.curve(w, n)) == n * (len(w) - 1) + 1 and close(c[::n], w))
    every("  and through points on a straight line it is that line", [(some(-90, 90), some(1, 9)) for _ in range(40)], lambda a, d: all(to_line(p, a, (a[0] + 5 * d[0], a[1] + 5 * d[1])) < 1e-6 for p in G.curve([(a[0] + i * d[0], a[1] + i * d[1]) for i in range(6)])))

    def steady(w, n=12):
        s = G.steady(w, n)
        if not close(s[::n], w): return "not through its points"
        return all(min(a[1], b[1]) - 1e-6 <= y <= max(a[1], b[1]) + 1e-6 for i, (a, b) in enumerate(zip(w, w[1:])) for _, y in s[i * n:i * n + n + 1]) and all(p[0] < q[0] for p, q in zip(s, s[1:])) or "it swings out, or goes back"
    uneven = [sorted({x: (x, R.choice((0, 0, 5, -80, R.randint(-999, 999)))) for x in some(-400, 400, n)}.values()) for n in (2, 3, 5, 12) for _ in range(60)]
    every("a line through measured values never goes above or below two neighbours, however uneven they lie", [(w,) for w in uneven], steady)
    check("one value is one point, and level values are a level line", G.steady([(3, 4)]) == [(3, 4)] and {y for _, y in G.steady([(0, 7), (1, 7), (9, 7)])} == {7})

    def thin(w, off):
        t = G.thin(w, off); left = iter(w)
        return t[0] == w[0] and t[-1] == w[-1] and all(p in left for p in t) and all(to_way(p, t) <= off + 1e-6 for p in w) or t
    wavy = [[(x * 3 - 400, 60 * math.sin(x / R.uniform(6, 30)) + R.uniform(-1, 1)) for x in range(n)] for n in (1, 2, 3, 40, 200) for _ in range(8)]
    every("thinned out, no point that is gone is further off than allowed", [(w, off) for w in wavy for off in (0, .3, 2, 25)], thin)
    line = [(-i, i * 2) for i in range(500)]; ring = [(50 * math.cos(i / 32 * math.pi), 50 * math.sin(i / 32 * math.pi)) for i in range(64)]; ring.append(ring[0])
    check("of a straight line two points are left, of a closed ring enough to see a ring", G.thin(line, .3) == [line[0], line[-1]] and 8 < len(t := G.thin(ring, .5)) < 40 and t[0] == t[-1] and area(t) > .95 * area(ring), G.thin(ring, .5))

    check("a line that doubles back keeps its tip, at either end", all(G.thin(w, 2) == w for w in ([(0, 0), (100, 0), (50, 0)], [(50, 0), (0, 0), (100, 0)], [(0, 0), (60, 80), (30, 40)])), G.thin([(0, 0), (100, 0), (50, 0)], 2))
    every("  wherever it turns", [([(x, 0) for x in some(-90, 90, 9)], off) for _ in range(60) for off in (0, 2, 25)], thin)

    sq = lambda x, y, s, turn=False: [(x - s, y - s), (x + s, y - s), (x + s, y + s), (x - s, y + s)][::-1 if turn else 1]
    for name, rings, sizes in (("one hole", [(0, 0, 50), (5, 5, 10)], [9600]), ("two holes", [(0, 0, 50), (-20, 0, 10), (20, 0, 5)], [9500]), ("an island in the hole", [(0, 0, 50), (0, 0, 30), (0, 0, 10)], [400, 6400]),
                               ("four in each other", [(0, 0, 50), (0, 0, 40), (0, 0, 30), (0, 0, 10)], [3200, 3600]), ("five in each other", [(0, 0, 50), (0, 0, 40), (0, 0, 30), (0, 0, 20), (0, 0, 10)], [400, 2000, 3600]),
                               ("two beside each other", [(0, 0, 10), (90, 0, 20)], [400, 1600]), ("two with a hole each", [(0, 0, 20), (0, 0, 5), (90, 0, 20), (90, 0, 10)], [1200, 1500])):
        wrong = []
        for order in itertools.permutations(range(len(rings))):
            for turns in itertools.product((False, True), repeat=len(rings)):
                given = [sq(*rings[i], turns[i]) for i in order]; got = G.solid([shiftd(r) for r in given])
                if sorted(round(abs(area(r))) for r in got) != sizes or {p for r in got for p in r} != {p for r in given for p in shiftd(r)}: wrong.append((order, turns, got))
        check(f"outlines with holes, {name}: the right ground is left, in any order and turned either way", not wrong, str(wrong[:1])[:400])
    check("what is no outline is left out", G.solid([[], [(0, 0)], [(0, 0), (5, 5)]]) == [] and len(G.solid([[(0, 0), (5, 5)], sq(0, 0, 9)])) == 1)


def shiftd(r): return [(x - 700, y - 400) for x, y in r]


def arrows():
    print("--- the way of an arrow")
    def ports(b, tips):
        got = G.ports(b, tips); x, y = G.middle(b); w, h = b[2] - b[0], b[3] - b[1]
        on = all(p[0] == (b[2] if d == 0 else b[0]) and b[1] < p[1] < b[3] if d in (0, 2) else p[1] == (b[3] if d == 1 else b[1]) and b[0] < p[0] < b[2] for p, d, _ in got)
        free = sorted(d for p, d, extra in got if not extra and p in ((x, b[1]), (x, b[3]), (b[0], y), (b[2], y)))
        return on and free == [0, 1, 2, 3] and len(got) == 4 + (0 if tips else 4 * (h > 70) + 4 * (w > 110)) or got
    every("an arrow leaves on an edge, free of charge only in the middle, and only at the tips of a diamond", [(a_box(-900, 300, m), t) for _ in range(60) for m in (60, 300) for t in (False, True)] + [((0, 0, 110, 70), False), ((0, 0, 111, 71), False)], ports)

    def desk(n):
        x, y = R.randint(-5000, 0), R.randint(-3000, 0); at = R.sample([(i, j) for i in range(5) for j in range(4)], n)
        return [(x + i * 240, y + j * 180, x + i * 240 + R.randint(60, 160), y + j * 180 + R.randint(40, 110)) for i, j in at]
    never = lambda name: False
    desks = [desk(R.randint(2, 9)) for _ in range(120)]
    off = lambda p, b: G.apart((*p, *p), b)

    def way(A, B, *walls):
        w = G.lead(A, B, list(walls), [], never)
        if not all(min(abs(p[0] - q[0]), abs(p[1] - q[1])) < .5 for p, q in zip(w, w[1:])): return "slanting", w
        if any(G.hits(p, q, b) for p, q in zip(w, w[1:]) for b in (A, B, *walls)): return "through a box", w
        if any(G.hits(p, q, G.grow(b, 11)) for p, q in zip(w, w[1:]) for b in walls): return "too near to a box", w
        if any(abs(p[0] - r[0]) < .4 or abs(p[1] - r[1]) < .4 for p, q, r in zip(w, w[1:], w[2:])): return "a point that is no corner", w
        return abs(off(w[0], A) - 5) < 1e-6 and abs(off(w[-1], B) - 7) < 1e-6 or ("does not reach", w)
    every("around the boxes: right angles, through none, every bend a real one, from one box right up to the other", desks, way)
    every("  the same way wherever on the desk it lies", [(d,) for d in desks], lambda d: close(G.lead(*[d[0], d[1], d[2:]], [], never), [(x - 4096, y + 2048) for x, y in G.lead(*[shift(d[0], 4096, -2048), shift(d[1], 4096, -2048), [shift(b, 4096, -2048) for b in d[2:]]], [], never)]))
    A, B = (-1900, -200, -1800, -150), (-1500, -200, -1400, -150)
    check("two on one level: one straight line; one below the other: the same downwards", G.lead(A, B, [], [], never) == [(-1795, -175), (-1507, -175)] and G.lead(A, (-1900, 100, -1800, 150), [], [], never) == [(-1850, -145), (-1850, 93)], G.lead(A, B, [], [], never))
    wall = (-1700, -260, -1600, -100); w = G.lead(A, B, [wall], [], never)
    check("a wall in between: around it, on the shorter side", max(y for _, y in w) > -100 and min(y for _, y in w) > -260 and not any(G.hits(p, q, wall) for p, q in zip(w, w[1:])), w)
    beam = (-1700, -167, -1600, 100); w = G.lead(A, B, [beam], [], never)
    check("eight pixels beside a box is too near: it keeps away", min(G.apart(beam, (min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1]))) for p, q in zip(w, w[1:])) >= 12, w)
    used = [((-1795, -175), (-1507, -175), "a")]; apart_ = G.lead(A, B, [], used, never); joined = G.lead(A, B, [], used, lambda name: name == "a")
    check("another arrow is there: it takes a way of its own", sum(G.together(p, q, *used[0][:2], 13) for p, q in zip(apart_, apart_[1:])) < 30, apart_)
    check("one of its own kin: it may share the way", joined == [(-1795, -175), (-1507, -175)], joined)
    far, zone = (-500, -200, -400, -150), (-1700, -300, -600, -120); ground = G.lead(A, far, [], [], never, zones=[zone])
    check("ground of others is walked around when it is wide, and crossed when it is narrow", len(G.lead(A, far, [], [], never)) == 2 and not any(G.hits(p, q, zone) for p, q in zip(ground, ground[1:])) and len(G.lead(A, far, [], [], never, zones=[(-1300, -300, -1280, -120)])) == 2, ground)
    low = (-1500, 200, -1400, 250); plain = G.lead(A, low, [], [], never); legs = [(p, q) for p, q in zip(plain, plain[1:])]; edge = G.lead(A, low, [], [], never, rims=legs[-1:])
    check("an edge may be crossed but not followed", G.together(*legs[-1], *legs[-1]) > 100 and not any(G.together(p, q, *legs[-1], 11) > 60 for p, q in zip(edge, edge[1:])) and G.lead(A, low, [], [], never, rims=[((-3000, 0), (3000, 0))]) == plain, (plain, edge))
    aside = G.lead(A, low, [], [((legs[-1][0][0], -100), (legs[-1][0][0], 100), "a")], never)
    check("nor does it run along another arrow half way", sum(G.together(p, q, *legs[-1], 13) for p, q in zip(aside, aside[1:])) < 30, aside)
    shut = [(-1960, -260, -1740, -220), (-1960, -130, -1740, -90), (-1960, -260, -1920, -90), (-1780, -260, -1740, -90)]
    check("shut in on all sides: a straight line, better than none", close(G.lead(A, B, shut, [], never), [(-1793, -175), (-1507, -175)]), G.lead(A, B, shut, [], never))


# ---- screens: left of the main one, above it, upright, and with another scale ------------------------------------------
KINDS = [(1920, 1080, 1.0), (2560, 1440, 1.25), (3840, 2160, 1.5), (1080, 1920, 1.0), (1440, 2560, 1.25), (2880, 1800, 2.0), (1366, 768, 1.0), (3440, 1440, 1.0)]


def desks_of_screens():
    """Two to four screens that touch and never overlap. The first is the main one, at 0, 0."""
    out = []
    while len(out) < 250:
        w, h, k = R.choice(KINDS); all_ = [((0, 0, w, h), k)]
        for _ in range(R.randint(1, 3)):
            (a, _), (w, h, k) = R.choice(all_), R.choice(KINDS); side, off = R.randrange(4), R.randint(-300, 300)
            x, y = ((a[0] - w, a[1] + off), (a[2], a[1] + off), (a[0] + off, a[1] - h), (a[0] + off, a[3]))[side]
            if not any(M.shared((x, y, x + w, y + h), b) for b, _ in all_): all_.append(((x, y, x + w, y + h), k))
        if len(all_) > 1: out.append(all_)
    return out


def work(b, k, bar): n = round(48 * k); return (b[0], b[1] + n * (bar == 1), b[2] - n * (bar == 2), b[3] - n * (bar == 0))      # the taskbar: at the bottom, at the top, at the right


def screens():
    print("--- screens")
    desks = desks_of_screens(); only = [[b for b, _ in d] for d in desks]
    check("the made-up desks have screens below zero both ways, and upright ones", all(any(f(b) for d in only for b in d) for f in (lambda b: b[0] < 0, lambda b: b[1] < 0, lambda b: b[2] - b[0] < b[3] - b[1])))
    corner = lambda b: [(b[0], b[1]), (b[2] - 1, b[1]), (b[0], b[3] - 1), (b[2] - 1, b[3] - 1)]
    every("every corner pixel of a screen is on that screen, also where two meet", [(d, i, p) for d in only for i in range(len(d)) for p in corner(d[i])], lambda d, i, p: M.on(d, (*p, *p)) == i)

    def on(d, w):
        x, y = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2; got = M.on(d, w); held = [i for i, b in enumerate(d) if b[0] <= x < b[2] and b[1] <= y < b[3]]
        if held: return got == held[0]
        most = max(M.shared(b, w) for b in d); return M.shared(d[got], w) == most
    every("a window is on the screen that has its middle, else on the one with most of it", [(d, (x, y, x + R.randint(100, 3000), y + R.randint(100, 2000))) for d in only for x, y in [some(-5000, 5000) for _ in range(4)]], on)
    two = [(0, 0, 1920, 1080), (-1080, -400, 0, 1520)]
    check("far away from all of them it is on the nearest", M.on(two, (-30000, -20000, -29000, -19000)) == 1 and M.on(two, (9000, 100, 9100, 200)) == 0 and M.on(two, (-500, 5000, -400, 5100)) == 1 and M.on(two, (1800, -3000, 1900, -2900)) == 0)

    def turns(d, now):
        n = len(d); a = [now]; [a.append(M.which(d, 0, a[-1], "next")) for _ in range(n)]
        return a[-1] == now and len(set(a)) == n and all(M.which(d, 0, M.which(d, 0, i, x), y) == i for i in range(n) for x, y in (("next", "previous"), ("previous", "next"))) or a
    every("next goes to each screen once and comes back; previous undoes it", [(d, i) for d in only for i in range(len(d))], turns)
    every("main and here are what they say, over goes to the main one or away from it", [(d, i) for d in only for i in range(len(d))], lambda d, i: M.which(d, 0, i, "main") == 0 and M.which(d, 0, i, "here") == i and (M.which(d, 0, i, "over") == 0) == (i != 0))
    def numbered(d):
        got = [says(M.which, d, 0, 0, x) for x in ("first", "second", "third", "fourth")]; n = len(d); x = [d[i][0] + d[i][2] for i in got[1:n]]
        return sorted(got[:n]) == list(range(n)) and got[0] == 0 and x == sorted(x) and all(g == f"there are only {n} screens" for g in got[n:]) or got
    every("each number is another screen, from left to right after the main one, and one too many is said", [(d,) for d in only], numbered)

    turn = {"left": "right", "right": "left", "top": "bottom", "bottom": "top"}
    def side(d, now, name):
        got, i, last = says(M.which, d, 0, now, name), name in ("top", "bottom"), name in ("right", "bottom"); far = lambda a, b: b[i + 2] <= a[i] + M.NEAR if last else a[i + 2] <= b[i] + M.NEAR
        beside = [k for k, a in enumerate(d) if any(far(a, b) for b in d if b is not a)]
        return (got in beside if beside else isinstance(got, str) and "none of your screens" in got) or (got, beside)
    every("the left one, the top one and so on lies wholly beside another one, or he hears that there is none", [(d, i, x) for d in only for i in range(len(d)) for x in turn], side)
    def mirror(d, now, name):
        k = name in ("top", "bottom"); m = [tuple(-b[(j + 2) % 4] if j % 2 == k else b[j] for j in range(4)) for b in d]; a, b = says(M.which, d, 0, now, name), says(M.which, m, 0, now, turn[name])
        return (a == b if isinstance(a, int) else isinstance(b, str)) or (a, b)
    every("in a mirror the left one is the right one, and the top one the bottom one", [(d, i, x) for d in only if len(d) == 2 for i in (0, 1) for x in turn], mirror)
    every("it is the same screen when all of them lie somewhere else", [(d, i, x) for d in only[:80] for i in range(len(d)) for x in (*turn, "middle", "other", "second")], lambda d, i, x: says(M.which, d, 0, i, x) == says(M.which, [shift(b, -7000, 3333) for b in d], 0, i, x))
    row = [(0, 0, 100, 100), (-100, 0, 0, 100), (100, 0, 200, 100), (200, 0, 300, 100)]
    check("the middle one of three, but not of two or four", M.which(row[:3], 0, 1, "middle") == 0 and all("no screen in the middle" in str(says(M.which, row[:n], 0, 0, "centre")) for n in (2, 4)))
    lap = [(0, 0, 100, 100), (100 - M.NEAR, 0, 200, 100)]; check("screens that overlap by a hair are still beside each other, by more they are not", says(M.which, lap, 0, 0, "right") == 1 and "right of" in str(says(M.which, [lap[0], (99 - M.NEAR, 0, 200, 100)], 0, 0, "right")))

    print("--- windows on their way")
    trips = []
    for d in desks:
        (a, ka), (b, kb) = R.sample(d, 2); trips.append((work(a, ka, R.randrange(3)), work(b, kb, R.randrange(3)), kb / ka))
    size = lambda b: (b[2] - b[0], b[3] - b[1]); within = lambda b, a: a[0] <= b[0] and a[1] <= b[1] and b[2] <= a[2] and b[3] <= a[3]
    part = lambda a, f: tuple(round(a[i % 2] + size(a)[i % 2] * v) for i, v in enumerate(f)); near = lambda a, b, by=2: all(abs(x - y) <= by for x, y in zip(a, b))
    TILES = [(0, 0, 1, 1), (0, 0, .5, 1), (.5, 0, 1, 1), (0, 0, 1, .5), (0, .5, 1, 1), (0, 0, .5, .5), (.5, .5, 1, 1), (2 / 3, 0, 1, 1), (.75, 0, 1, 1)]
    every("a half, a quarter or a third is the same part of the other screen, and exactly its edges", [(a, b, k, f) for a, b, k in trips for f in TILES], lambda a, b, k, f: (r := M.land(part(a, f), a, b, k)) and near(r, part(b, f)) and all(r[i] == b[i] for i, v in enumerate(f) if v == (i > 1)) or (r, part(b, f)))
    every("  and comes back to where it was", [(a, b, k, f) for a, b, k in trips for f in TILES], lambda a, b, k, f: near(M.land(M.land(part(a, f), a, b, k), b, a, 1 / k), part(a, f), 3))
    def wild(a): x, y = R.randint(a[0] - 900, a[2] + 500), R.randint(a[1] - 500, a[3] + 500); return x, y, x + R.randint(1, 5000), y + R.randint(1, 4000)
    lots = [(wild(a), a, b, k) for a, b, k in trips for _ in range(6)]
    every("however it lay, it fits on the other screen", lots, lambda w, a, b, k: within(r := M.land(w, a, b, k), b) and min(size(r)) >= 0 or r)
    every("one of fixed size keeps it, and begins on the screen", lots, lambda w, a, b, k: size(r := M.land(w, a, b, k, True)) == tuple(round(v * k) for v in size(w)) and r[0] >= b[0] and r[1] >= b[1] and all(r[i + 2] <= b[i + 2] or size(r)[i] > size(b)[i] for i in (0, 1)) or r)

    def free(a, b, k, f, g):
        w = tuple(round(a[i] + 40 + (size(a)[i] - 80 - f[i] * size(a)[i]) * g[i]) for i in (0, 1)); w += tuple(w[i] + round(f[i] * size(a)[i]) for i in (0, 1)); r = M.land(w, a, b, k)
        if any(size(r)[i] != min(round(size(w)[i] * k), size(b)[i]) for i in (0, 1)): return "size", r
        share = lambda w, a, i: (w[i] - a[i]) / (size(a)[i] - size(w)[i])
        return all(size(b)[i] - size(r)[i] < 50 or abs(share(w, a, i) - share(r, b, i)) < .03 for i in (0, 1)) or ("place", w, r)
    every("one that lies free keeps its size at the new scale, and its place between the edges", [(a, b, k, (R.uniform(.1, .6), R.uniform(.1, .6)), (R.random(), R.random())) for a, b, k in trips for _ in range(3)], free)
    a, b = (-1080, -400, 0, 1480), (0, 0, 1920, 1032)
    check("a small one in a corner is not blown up, and stays in its corner", M.land((-200, 1380, 0, 1480), a, b) == (1720, 932, 1920, 1032) and M.land((-1080, -400, -900, -300), a, b) == (0, 0, 180, 100))
    check("one that hung over the side comes in at that side", M.land((-1380, 0, -780, 500), a, b)[0] == 0 and M.land((-300, 0, 300, 500), a, b)[2] == 1920, M.land((-1380, 0, -780, 500), a, b))
    n = M.NEAR; full = lambda g: M.land((a[0] + g, a[1] + g, a[2] - g, a[3] - g), a, b); check("a little off the edges is full size still, a pixel more is not", full(n) == b == full(-n) and full(n + 1) != b, (full(n), full(n + 1)))

    every("moved into a room: it lies in there, as large as it can stay", [(w, b) for w, _, b, _ in lots], lambda w, b: within(r := M.inside(w, b), b) and size(r) == tuple(map(min, size(w), size(b))) and M.inside(r, b) == r)
    every("  and no further than it must", [(w, b) for w, _, b, _ in lots], lambda w, b: all((r := M.inside(w, b))[i] in (w[i], b[i], b[i + 2] - size(r)[i]) for i in (0, 1)) and (not within(w, b) or r == w))
    see = lambda *w: M.seen(w, two); at = (100, 100, 900, 700)
    check("he can get hold of it: its upper edge is on a screen, also on one below zero", see(*at) and see(-1000, -390, -200, 300) and see(-1700, 200, -960, 700) and see(1800, 200, 2600, 900))
    check("he cannot: above every screen, under all, or only a strip at the side", not any((see(100, -100, 900, 700), see(100, 1061, 900, 1700), see(1801, 200, 2600, 900), see(-1700, 200, -961, 700), see(5000, 5000, 5800, 5600))))
    check("exactly enough of it is enough", see(100, -20, 900, 700) and not see(100, -21, 900, 700) and see(100, 1060, 900, 1700) and see(1860, 100, 1920, 300) and not see(1861, 100, 1921, 300))


def later():
    print("--- when screens come and go")
    row = lambda b, n, main=False: dict(screen=list(b), n=n, main=main); main, left, right, tall = (0, 0, 1920, 1080), (-1920, 0, 0, 1080), (1920, 0, 4480, 1440), (-1080, -400, 0, 1520)
    now = [left, main, right]
    check("a saved window: its own screen, wherever in the list", all(M.again(row(b, n), now, 1) == i for i, b in enumerate(now) for n in range(4)))
    check("its screen lies elsewhere now: one as large, not the main one", M.again(row((1920, 300, 4480, 1740), 0), now, 1) == 2 and M.again(row((1920, 0, 3840, 1080), 2), now, 1) == 0)
    check("none is as large: the one with its number, or another one when that is the main one", M.again(row(tall, 0), now, 1) == 0 and M.again(row(tall, 2), now, 1) == 2 and M.again(row(tall, 1), now, 1) == 0)
    check("what was on the main screen stays on it, and a number that is gone means the main one", M.again(row((0, 0, 2560, 1440), 0, True), now, 1) == 1 and M.again(row(tall, 3), now, 1) == 1 and M.again(row(left, 1), [main], 0) == 0)
    s = lambda b, name="": dict(x=b[0], y=b[1], w=b[2] - b[0], h=b[3] - b[1], name=name)
    old = [s(main, "A"), s(left, "B"), s(right, "C")]
    every("the same screens in any order, wherever they lie now: known by their names", [(p, dx) for p in itertools.permutations(range(3)) for dx in (0, 1920)], lambda p, dx: M.same(old, [dict(old[i], x=old[i]["x"] - dx) for i in p]) == {i: p.index(i) for i in range(3)})
    check("without names: by where they lie, and one that was moved is a new one", M.same([s(main), s(left)], [s(left), s(main)]) == {0: 1, 1: 0} and M.same([s(main), s(left)], [s(main), s(tall)]) == {0: 0})
    check("another name in the same place is another screen; one that is gone has none", M.same([s(main, "A")], [s(main, "Z")]) == {} and M.same(old, [old[2]]) == {2: 0} and M.same(old, []) == {} == M.same([], old))
    check("two that look alike are not taken for one", M.same([s(main), s(main)], [s(main), s(main)]) == {0: 0, 1: 1} and M.same([s(main), s(main)], [s(main)]) == {0: 0})


def names():
    print("--- his words")
    say = {"left": "left", "right": "right", "upper": "top", "lower": "bottom", "center": "middle", "primary": "main", "secondary": "second", "third": "third", "fourth": "fourth", "other": "other", "previous": "previous"}
    every("a name in capitals, with my or the, and with any word for a screen", [(f(w, x), want) for w, want in say.items() for x in ("screen", "monitor", "display") for f in ("{} {}".format, "the {} {}".format, "my {} {}!".format, lambda *a: "  THE {}   {} ".format(*a).upper())], lambda t, want: M.word(t) == want or M.word(t))
    every("a number, in figures and in words; none beyond six", [(f"{x} {n}", want) for x in ("screen", "monitor number", "Display") for n, want in ((1, "first"), (2, "second"), (3, "third"), (4, "fourth"), ("one", "first"), ("two", "second"), ("four", "fourth"), (0, None), (5, "fifth"), (6, "sixth"), (7, None), (12, None), (22, None))], lambda t, want: M.word(t) == want or M.word(t))
    every("words that mean no screen mean none", [(t,) for t in ("the laptop", "???", "экран", "leftover", "bright", "someone", "phone", "²", "🖥️")], lambda t: M.word(t) is None or M.word(t))
    every("a sentence with one screen as the place", [(f"{a} {on} {b}", want) for a in ("Draw a cat", "show me the plan, please,") for on in ("on", "onto") for b, want in (("my left screen", "left"), ("the display on the right", "right"), ("the monitor below", "bottom"), ("MONITOR 3", "third"), ("the second monitor.", "second"), ("the right one", "right"))], lambda t, want: M.said(t) == want or M.said(t))
    check("the same screen twice is one, two different ones are none", M.said("draw it on the left screen, yes, on the left monitor") == "left" and M.said("a cat on the left screen and a dog on the right screen") is None)
    every("a sentence without a place for it", [(t,) for t in ("", None, 7, "draw on", "draw the left screen", "upon the left", "write about the screen", "the lesson left monitor", "on the next one", "on the main one")], lambda t: M.said(t) is None or M.said(t))


if __name__ == "__main__":
    boxes(); lines(); shapes(); arrows(); screens(); later(); names()
    print("all good" if not bad else f"{len(bad)} failed: {bad}"); sys.exit(bool(bad))
