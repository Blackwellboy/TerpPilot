"""Boxes, lines and the way of an arrow around things. Boxes are (left, top, right, bottom)."""
import heapq
import math
from functools import lru_cache


def grow(b, by):
    return b[0] - by, b[1] - by, b[2] + by, b[3] + by


def middle(b):
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def inside(p, b):
    return b[0] < p[0] < b[2] and b[1] < p[1] < b[3]


def apart(a, b):
    return max(b[0] - a[2], a[0] - b[2], b[1] - a[3], a[1] - b[3])


def cover(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def hits(p, q, b):
    """Does the line from p to q go through this box?"""
    t0, t1 = 0.0, 1.0
    for i in (0, 1):
        d = q[i] - p[i]
        if abs(d) < 1e-9:
            if not b[i] < p[i] < b[i + 2]:
                return False
            continue
        a, c = sorted(((b[i] - p[i]) / d, (b[i + 2] - p[i]) / d))
        t0, t1 = max(t0, a), min(t1, c)
    return t0 < t1 - 1e-9


def cross(p, q, a, b):
    turn = lambda o, s, t: (s[0] - o[0]) * (t[1] - o[1]) - (s[1] - o[1]) * (t[0] - o[0])
    return turn(p, q, a) * turn(p, q, b) < 0 and turn(a, b, p) * turn(a, b, q) < 0


def together(p, q, a, b, near=2):
    """How long two level or upright lines run on top of each other."""
    for i in (0, 1):
        j = 1 - i
        if abs(p[j] - q[j]) < 1 and abs(a[j] - b[j]) < 1 and abs(p[j] - a[j]) < near:
            return max(0, min(max(p[i], q[i]), max(a[i], b[i])) - max(min(p[i], q[i]), min(a[i], b[i])))
    return 0


def edge_of(b, p, q, gap):
    """Where the line from p (inside) to q leaves the box, and a little further."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    t = min(abs(((b[2] if dx > 0 else b[0]) - p[0]) / dx) if dx else 9e9, abs(((b[3] if dy > 0 else b[1]) - p[1]) / dy) if dy else 9e9)
    far = math.hypot(dx, dy) or 1
    t = 0 if t > 8e9 else t
    return p[0] + dx * t + dx / far * gap, p[1] + dy * t + dy / far * gap


def soft_corners(pts, r=14):
    out, way = [pts[0]], [pts[0]]
    for p in pts[1:-1]:                         # a point given twice is one corner: on its own each half of it looks too short to be one, and both were left out
        if math.dist(p, way[-1]) >= 2:
            way.append(p)
    way.append(pts[-1])
    for a, b, c in zip(way, way[1:], way[2:]):
        s = min(r, math.dist(a, b) / 2, math.dist(b, c) / 2)
        if s < 1:
            continue
        p = tuple(b[i] + (a[i] - b[i]) / math.dist(a, b) * s for i in (0, 1))
        q = tuple(b[i] + (c[i] - b[i]) / math.dist(b, c) * s for i in (0, 1))
        out += [tuple((1 - t) ** 2 * p[i] + 2 * t * (1 - t) * b[i] + t * t * q[i] for i in (0, 1)) for t in (0, .25, .5, .75, 1)]
    return out + [pts[-1]]


def curve(pts, n=10):
    """A smooth line through all of these."""
    out, p = [], [pts[0], *pts, pts[-1]]
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        out += [tuple(.5 * (2 * b[i] + (c[i] - a[i]) * t + (2 * a[i] - 5 * b[i] + 4 * c[i] - d[i]) * t * t + (3 * b[i] - a[i] - 3 * c[i] + d[i]) * t ** 3) for i in (0, 1)) for t in (k / n for k in range(n))]
    return out + [pts[-1]]


def steady(pts, n=12):
    """A smooth line through values that go from left to right: it never swings above or below what was measured."""
    slope = [(b[1] - a[1]) / ((b[0] - a[0]) or 1e-9) for a, b in zip(pts, pts[1:])]
    lean = [slope[0], *(2 * a * b / (a + b) if a * b > 0 else 0 for a, b in zip(slope, slope[1:])), slope[-1]] if slope else []
    out = []
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        w = b[0] - a[0]
        for t in (k / n for k in range(n)):
            out.append((a[0] + w * t, (2 * t ** 3 - 3 * t * t + 1) * a[1] + (t ** 3 - 2 * t * t + t) * w * lean[i] + (3 * t * t - 2 * t ** 3) * b[1] + (t ** 3 - t * t) * w * lean[i + 1]))
    return out + [pts[-1]]


def thin(pts, off):
    """Without the points nobody would miss."""
    if len(pts) < 3:
        return pts
    keep, todo = {0, len(pts) - 1}, [(0, len(pts) - 1)]
    while todo:
        i, j = todo.pop()
        (ax, ay), (bx, by) = pts[i], pts[j]
        far = (bx - ax) ** 2 + (by - ay) ** 2

        def dist(p):                            # to the piece between the two, not to the endless line: a tip beyond its end lies on that one
            t = max(0, min(1, ((p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay)) / far)) if far > 1e-12 else 0
            return math.dist(p, (ax + t * (bx - ax), ay + t * (by - ay)))
        if j - i > 1:
            k = max(range(i + 1, j), key=lambda n: dist(pts[n]))
            if dist(pts[k]) > off:
                keep.add(k)
                todo += [(i, k), (k, j)]
    return [pts[i] for i in sorted(keep)]


def solid(lines):
    """Outlines with holes as single outlines: each hole is joined to what it is in by a cut nobody sees."""
    area = lambda r: sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1])) / 2

    def within(p, ring):
        n = False
        for a, b in zip(ring, ring[1:] + ring[:1]):
            if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
                n = not n
        return n
    out = []
    for r in sorted((r for r in lines if len(r) > 2), key=lambda r: -abs(area(r))):
        home = next((o for o in out[::-1] if within(r[0], o[0]) and not any(within(r[0], h) for h in o[1])), None)
        if home and sum(within(r[0], x) for o in out for x in (o[0], *o[1])) % 2:       # holes count too: the fourth of four nested ones is a hole again
            home[1].append(r)
        else:
            out.append((r, []))
    done = []
    for ring, holes in out:
        way, ring = area(ring), list(ring)
        for h in holes:
            h = h[::-1] if area(h) * way > 0 else h
            i, j = min(((i, j) for i in range(len(ring)) for j in range(len(h))), key=lambda t: math.dist(ring[t[0]], h[t[1]]))
            ring = ring[:i + 1] + h[j:] + h[:j + 1] + ring[i:]
        done.append(ring)
    return done


WAY = [(1, 0), (0, 1), (-1, 0), (0, -1)]


def ports(b, tips=False):
    """Where an arrow may leave a box: the middle of each side, or beside it at a price."""
    cx, cy, w, h = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2, b[2] - b[0], b[3] - b[1]
    out = []
    for f, extra in ((0, 0), (-.25, 95), (.25, 95))[:1 if tips else 3]:
        if not f or h > 70:
            out += [((b[2], cy + f * h), 0, extra), ((b[0], cy + f * h), 2, extra)]
        if not f or w > 110:
            out += [((cx + f * w, b[3]), 1, extra), ((cx + f * w, b[1]), 3, extra)]
    return out


def over(p, q, a, b):
    """Does the level or upright line p-q (left to right, or down) go over the line a-b? Meeting it exactly at the far end counts, at the near end not."""
    for i in (0, 1):
        j = 1 - i
        if abs(p[j] - q[j]) < 1 and abs(a[i] - b[i]) < 1:
            return p[i] + .5 < a[i] <= q[i] + .5 and min(a[j], b[j]) + .5 < p[j] < max(a[j], b[j]) - .5
    return False


def lead(A, B, walls, used, kin, gap=7, m=20, rims=(), tips=(False, False), zones=()):
    """The shortest way from A to B in right angles, with few bends, around the walls and apart from other arrows.
    used: lines that are taken, as (p, q, name); kin(name): may this one run along it?; rims: edges it may cross but not follow; zones: ground of others, better not walked on."""
    every = walls + [A, B]
    pa, pb = ports(A, tips[0]), ports(B, tips[1])
    dx, dy = middle(B)[0] - middle(A)[0], middle(B)[1] - middle(A)[1]
    side = [dx, dy, -dx, -dy]                   # leaving on the side that faces the other one reads best
    lean = lambda d: 0 if side[d] >= .5 * max(abs(dx), abs(dy)) else 45 if side[d] > 0 else 90
    pa, pb = [(p, d, extra + lean(d)) for p, d, extra in pa], [(p, d, extra + lean((d + 2) % 4)) for p, d, extra in pb]
    xs = {(A[2] + B[0]) / 2, (B[2] + A[0]) / 2, min(b[0] for b in every) - 50, max(b[2] for b in every) + 50} | {v for b in every for v in (b[0] - m, b[2] + m)} | {p[0] for p, d, _ in pa + pb if d in (1, 3)}
    ys = {(A[3] + B[1]) / 2, (B[3] + A[1]) / 2, min(b[1] for b in every) - 50, max(b[3] for b in every) + 50} | {v for b in every for v in (b[1] - m, b[3] + m)} | {p[1] for p, d, _ in pa + pb if d in (0, 2)}
    lines = [(a, b, kin(name)) for a, b, name in used]
    taken = lambda p: 420 * any(not own and min(math.dist(p, a), math.dist(p, b)) < 15 for a, b, own in lines)
    pa, pb = [(p, d, extra + taken(p)) for p, d, extra in pa], [(p, d, extra + taken(p)) for p, d, extra in pb]
    for a, b, own in lines:
        for i, s in ((0, xs), (1, ys)):
            if abs(a[i] - b[i]) < 1:
                s.update((a[i],) if own else (a[i] - 18, a[i] + 18))
    xs, ys = sorted(xs), sorted(ys)
    xi, yi = {v: i for i, v in enumerate(xs)}, {v: i for i, v in enumerate(ys)}
    thick = [grow(b, 12) for b in walls] + [grow(A, 6), grow(B, 6)]

    @lru_cache(None)
    def cost(a, b, c, d):
        p, q = (xs[a], ys[b]), (xs[c], ys[d])
        if any(hits(p, q, t) for t in thick):
            return None
        far = abs(p[0] - q[0]) + abs(p[1] - q[1])
        total, shared = far, False
        for s, t, own in lines:
            if own:
                shared = shared or together(p, q, s, t, 1) > 1
            else:
                total += 260 * (together(p, q, s, t, 13) > 1) + 220 * over(p, q, s, t)
        total += 200 * any(together(p, q, s, t, 11) > 1 for s, t in rims) + sum(cover((p[0], p[1], q[0] + 1, q[1] + 1), z) for z in zones)
        return total - .55 * far * shared

    goal, heap, best, n, came, end = {}, [], {}, 0, {}, None
    for (x, y), d, extra in pb:
        at = xi.get(x + WAY[d][0] * m), yi.get(y + WAY[d][1] * m), (d + 2) % 4
        if None not in at:
            goal[at] = min(goal.get(at, 1e9), extra)
    for (x, y), d, extra in pa:
        s = xi.get(x + WAY[d][0] * m), yi.get(y + WAY[d][1] * m), d
        if None not in s and not any(inside((xs[s[0]], ys[s[1]]), t) for t in thick):
            best[s] = extra
            heapq.heappush(heap, (extra, n, s, None))
            n += 1
    while heap:
        c, _, s, before = heapq.heappop(heap)
        if s in came:
            continue
        came[s] = before
        if s == "end":
            end = before
            break
        i, j, d = s
        if s in goal:
            heapq.heappush(heap, (c + goal[s], n, "end", s))
            n += 1
        for t in range(4):
            a, b = i + WAY[t][0], j + WAY[t][1]
            if t == (d + 2) % 4 or not (0 <= a < len(xs) and 0 <= b < len(ys)) or (a, b, t) in came:
                continue
            more = cost(min(i, a), min(j, b), max(i, a), max(j, b))
            if more is None:
                continue
            total = c + more + 70 * (t != d)
            if total < best.get((a, b, t), 1e18):
                best[a, b, t] = total
                heapq.heappush(heap, (total, n, (a, b, t), s))
                n += 1
    if end is None:                             # shut in: straight across is better than nothing
        a, b = middle(A), middle(B)
        return [edge_of(A, a, b, gap), edge_of(B, b, a, gap)]
    pts, last, s = [], end[2], end
    while s is not None:
        pts.append((xs[s[0]], ys[s[1]]))
        first, s = s[2], came[s]
    pts.reverse()
    a, b = pts[0], pts[-1]
    pts = [(a[0] - WAY[first][0] * (m - gap + 2), a[1] - WAY[first][1] * (m - gap + 2))] + pts + [(b[0] + WAY[last][0] * (m - gap), b[1] + WAY[last][1] * (m - gap))]
    out = [pts[0]]
    for p, q in zip(pts[1:], pts[2:]):
        if not (abs(out[-1][0] - p[0]) < .5 and abs(p[0] - q[0]) < .5 or abs(out[-1][1] - p[1]) < .5 and abs(p[1] - q[1]) < .5):
            out.append(p)
    return out + [pts[-1]]
