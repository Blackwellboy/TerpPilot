"""A table that is only a picture: a photo in a PDF, a remote desktop, a video that stands still. Its rows and columns are found from where the words stand and
from the lines between them, so that it can be pasted into a sheet.

    find(lines, image, s)   the tables, from top to bottom: lines of words (text, x, y, w, h) as sight.py has them, the picture they were read from, and how large everything is
    Lifted.text()           with tabs between the cells, the way a sheet takes it
    Lifted.doubts           [(row, column, why)]: cells that may have been read wrong. Nothing is put right here, he is told

No model sees any of it, and no value is changed: what text recognition read is what comes out.
"""
import re

import cv2
import numpy as np

import sight

NUMBER = re.compile(r"[-+(\u2212]?\s?(?:[A-Z]{3}\s|[$€£¥]\s?)?[-+\u2212]?\d[\d.,'\u00a0 ]*\)?\s?(?:%|[$€£¥]|[A-Z]{3})?")
MISREAD = re.compile(r"[OoQDlI|!iSsBZzGg]")                     # letters that text recognition writes for digits
KEPT = re.compile(r"\s*(?:0\d+|\D{0,3}\d{16,})\s*")              # a sheet makes 12 of 0012, and rounds what has more than 15 digits
middle = lambda w: (w[1] + w[3] / 2, w[2] + w[4] / 2)


class Lifted:
    """One table. rows: every one a list of texts, all as long. ruled: lines were drawn around its cells."""

    def __init__(self, rows, box, ruled, doubts):
        self.rows, self.box, self.ruled, self.doubts = rows, box, ruled, doubts

    wide = property(lambda self: len(self.rows[0]))

    def text(self):
        return "\r\n".join("\t".join(r) for r in self.rows)

def rules(image, s, tall):
    """The thin straight lines in a picture, those that run across and those that run down, as two masks. tall: how high letters are, so that an l is no line."""
    grey, out = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), []
    thick, long = max(5, round(5 * s) | 1), (round(max(30 * s, 2.5 * tall)), round(max(16 * s, 1.6 * tall)))
    for k in (0, 1):
        side = lambda n: (1, n) if k == 0 else (n, 1)            # cv2 has the width first
        thin = cv2.max(cv2.morphologyEx(grey, cv2.MORPH_TOPHAT, np.ones(side(thick)[::-1], np.uint8)), cv2.morphologyEx(grey, cv2.MORPH_BLACKHAT, np.ones(side(thick)[::-1], np.uint8)))
        out.append(cv2.morphologyEx((thin > 9).astype(np.uint8), cv2.MORPH_OPEN, np.ones((1, long[0]) if k == 0 else (long[1], 1), np.uint8)))
    return out


def runs(marks, near):
    """Places that are marked, as (begin, end), with what is as near as that taken together."""
    at, out = np.flatnonzero(marks), []
    for v in at.tolist():
        if out and v - out[-1][1] <= near:
            out[-1][1] = v
        else:
            out.append([v, v])
    return out


def foot(w, tall):
    """Where the line is that a word stands on. The box is only as high as its ink, and "may" goes further down than "All"."""
    up, down = re.search(r"[A-Z0-9bdfhklt()]", w[0]), re.search(r"[gjpqy()]", w[0])
    if not re.search(r"\w", w[0]):
        return w[2] + w[4] / 2 + .35 * tall
    return w[2] + w[4] * (1 if not down else .78 if up else .71)


def size(words):
    """How high a capital letter would be in these words. "cartridge" is higher than "Glue" in the same letters."""
    up, down = (lambda t: re.search(r"[A-Z0-9bdfhklt]", t)), (lambda t: re.search(r"[gjpqy]", t))
    return float(np.median([w[4] * (.78 if up(w[0]) and down(w[0]) else 1 if up(w[0]) or down(w[0]) else 1.4) for w in words]))


def stand(words):
    """Words in lines, from top to bottom, each from left to right."""
    tall, out = float(np.median([w[4] for w in words])) if words else 0, []
    for y, w in sorted(((foot(w, tall), w) for w in words), key=lambda t: t[0]):
        if not out or y - out[-1][0][0] > .4 * tall:
            out.append([])
        out[-1].append((y, w))
    return [sorted((w for _, w in line), key=lambda w: w[1]) for line in out]


def said(words):
    """The words of one cell, also when they stand in several lines."""
    return " ".join(filter(None, (sight.wording(line).strip() for line in stand(words)))) if words else ""


def grids(words, flat, down, s):
    """Tables with lines around their cells: [(rows of lists of words, boxes of the cells, box)]."""
    out, reach = [], max(3, round(3 * s))
    count, of, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(flat | down, np.ones((reach, reach), np.uint8)))
    for i in range(1, count):
        x, y, w, h, _ = stats[i].tolist()
        if w < 60 * s or h < 24 * s:
            continue
        mine = of[y:y + h, x:x + w] == i
        a, b = (flat[y:y + h, x:x + w] > 0) & mine, (down[y:y + h, x:x + w] > 0) & mine
        ys, xs = runs(a.sum(axis=1) > .2 * w, 3 * s), runs(b.sum(axis=0) > .2 * h, 3 * s)
        ys, xs = ([round(sum(r) / 2) for r in q] for q in (ys, xs))
        if len(ys) < 3 or len(xs) < 3:
            continue
        inside = [t for t in words if xs[0] < middle(t)[0] - x < xs[-1] and ys[0] < middle(t)[1] - y < ys[-1]]
        high, wide = len(ys) - 1, len(xs) - 1

        def drawn(mask, x0, x1, y0, y1, k):                     # is there a line on this side of the cell?
            part = mask[max(0, y0):y1 + 1, max(0, x0):x1 + 1]
            return part.any(axis=k).mean() > .6 if part.size else True
        r_ = reach + 1
        left = [[c == 0 or drawn(b, xs[c] - r_, xs[c] + r_, ys[r] + r_, ys[r + 1] - r_, 1) for c in range(wide)] for r in range(high)]
        top = [[r == 0 or drawn(a, xs[c] + r_, xs[c + 1] - r_, ys[r] - r_, ys[r] + r_, 0) for c in range(wide)] for r in range(high)]
        cells = [[[] for _ in range(wide)] for _ in range(high)]
        for t in inside:
            mx, my = middle(t)
            c, r = max(n for n in range(wide) if xs[n] < mx - x), max(n for n in range(high) if ys[n] < my - y)
            while not (left[r][c] and top[r][c]):               # one cell over several: its words go where it begins
                r, c = (r, c - 1) if not left[r][c] else (r - 1, c)
            cells[r][c].append(t)
        full = sum(bool(q) for row in cells for q in row)
        if full < max(3, .3 * high * wide) or sum(len(stand(q)) > 6 for row in cells for q in row) > .2 * full:
            continue                                            # panes of a window, not cells
        boxes = [[(x + xs[c], y + ys[r], x + xs[c + 1], y + ys[r + 1]) for c in range(wide)] for r in range(high)]
        joined = {(r, c) for r in range(high) for c in range(wide) if not (left[r][c] and top[r][c])}
        out.append((cells, boxes, (x + xs[0], y + ys[0], x + xs[-1], y + ys[-1]), joined))
    return out


def gutters(lines, tall, rest=()):
    """The blanks between the columns, (begin, end). A heading over two columns may cross one, but only few lines do.
    rest: where the lines with one piece begin and end."""
    spans = [[(p[0][1], max(t[1] + t[3] for t in p)) for p in line] for line in lines]
    lo, hi = min(a for q in spans for a, _ in q), max(b for q in spans for _, b in q)
    over = np.zeros(int(hi - lo) + 2, int)
    for q in spans:
        for a, b in q:
            over[int(a - lo):int(b - lo) + 1] += 1
    few = len(lines) // 9
    out = []
    for a, b in ((a + lo, b + lo) for a, b in runs(over <= few, 1) if a > 0 and b < len(over) - 2):
        for x, y in rest:                                       # the second line of a cell can be longer than anything in the first ones
            if x < b and y > a and not (x < a and y > b):
                a, b = (max(a, y), b) if x + y < a + b else (a, min(b, x))
        if b - a >= .45 * tall:
            out.append((a, b))
    return out


def cut(line):
    """One line of words in pieces, each a list of words: the same wide gaps as in sight.pieces()."""
    out = []
    for t in line:
        if out and t[1] - out[-1][-1][1] - out[-1][-1][3] <= max(sight.widest(t), sight.widest(out[-1][-1])):
            out[-1].append(t)
        else:
            out.append([t])
    return out


def loose(words, flat, s):
    """Tables without lines around every cell: words that stand in columns."""
    lines = [cut(line) for line in stand(words)]
    if not lines:
        return []
    tall = float(np.median([t[4] for t in words]))
    y = [float(np.median([foot(t, tall) for p in line for t in p])) for line in lines]
    many = [i for i, line in enumerate(lines) if len(line) > 1]
    if len(many) < 2:
        return []
    out = []
    # A table goes on as long as its lines are about as far apart as before. One line with a single piece may be the rest of a cell above.
    blocks, now, plain = [], [many[0]], size(words)
    for a, b in zip(many, many[1:]):
        pitch = [y[q] - y[p] for p, q in zip(now, now[1:])]
        most = 1.45 * float(np.median(pitch)) if len(pitch) > 1 else 5.2 * tall
        alone = [q for q in range(a + 1, b)]                    # lines between the two with only one piece
        steps = [y[q + 1] - y[q] for q in range(a, b)]
        title = any(size(lines[q][0]) > 1.2 * plain and y[q] - y[q - 1] > 2 * tall for q in alone)         # larger letters with air above: the next table begins
        if title or max(steps) > max(most, 2.6 * tall) or len(alone) > 5:
            blocks.append(now)
            now = []
        now.append(b)
    for block in [*blocks, now]:
        out += one(lines, y, block, tall, flat, s)
    return out


def one(lines, y, block, tall, flat, s, without=""):
    """The table these lines make, if they make one. without: "above" and "below", where the single piece there is known to be none of it."""
    first, last = block[0], block[-1]
    if len(block) < 2:
        return []
    near = [y[b] - y[a] for a, b in zip(block, block[1:])]
    while "below" not in without and last + 1 < len(lines) and len(lines[last + 1]) == 1 and y[last + 1] - y[last] < .8 * float(np.percentile(near, 25)):
        last += 1                                               # the last cell may be wrapped as well
    while "above" not in without and first and len(lines[first - 1]) == 1 and y[first] - y[first - 1] < .8 * float(np.percentile(near, 25)):
        first -= 1
    span = range(first, last + 1)
    gaps = gutters([lines[i] for i in block], tall, [(q[0][1], q[-1][1] + q[-1][3]) for i in span if i not in block for q in lines[i]])
    if not gaps:
        return []
    edges, wide = [(a + b) / 2 for a, b in gaps], len(gaps) + 1
    of = lambda x: sum(x > e for e in edges)
    ends = {i: [of(v) for v in (lines[i][0][0][1] + 1, lines[i][0][-1][1] + lines[i][0][-1][3] - 1)] for i in span if not block[0] <= i <= block[-1]}
    if any(i < block[0] and (a != b or a == 0) for i, (a, b) in ends.items()):         # a heading, no part of a cell
        return one(lines, y, block, tall, flat, s, without + "above")
    if any(i > block[-1] and a != b for i, (a, b) in ends.items()):                    # a sentence below
        return one(lines, y, block, tall, flat, s, without + "below")
    cells, across = {}, set()
    for i in span:
        for p in lines[i]:
            a, b = of(p[0][1] + 1), of(p[-1][1] + p[-1][3] - 1)
            home = lambda t: of(middle(t)[0])
            parted = all(any(q[1] + q[3] <= gaps[g][1] + 1 and r[1] >= gaps[g][0] - 1 for q, r in zip(p, p[1:])) for g in range(a, b))
            for t in p:
                cells.setdefault((i, home(t) if a == b or parted else a), []).append(t)
            if a != b:
                across.add((i, a))                              # it touches two columns: he should look at it
    filled = {i: {c for q, c in cells if q == i} for i in span}
    most = max(map(len, filled.values()))
    full = [i for i in span if len(filled[i]) >= max(2, .6 * most)] or list(block)
    ruled = lambda a, b: flat is not None and any(flat[v, int(x0):int(x1)].mean() > .8 for v in range(int(y[a]) + 1, int(y[b])))
    x0, x1 = min(p[0][1] for i in span for p in lines[i]), max(p[-1][1] + p[-1][3] for i in span for p in lines[i])
    bars = {i: ruled(i, i + 1) for i in span if i < last}
    between = [any(bars[q] for q in range(a, b)) for a, b in zip(full, full[1:])]
    by_lines = len(between) > 1 and sum(between) >= .8 * len(between)             # a line under every row says where the rows are
    pitch = float(np.percentile([y[b] - y[a] for a, b in zip(full, full[1:])] or [3 * tall], 25))
    rows = [[first]]
    if by_lines:
        for i in span[1:]:
            if bars[i - 1] or i in full and any(q in full for q in rows[-1]):
                rows.append([i])
            else:
                rows[-1].append(i)
    else:
        usual, rows = float(np.median([y[b] - y[a] for a, b in zip(full, full[1:])] or [3 * tall])), [[first]]
        far = [y[i + 1] - y[i] for i in span if i < last]
        breaks = {i for i, d in zip(span, far) if d >= .8 * pitch or bars[i]}
        for a, b in zip(full, full[1:]):                        # two full lines are two rows, unless the second is only the lower half of the first
            if y[b] - y[a] > .45 * usual and not any(a <= i < b for i in breaks):
                breaks.add(max(range(a, b), key=lambda i: far[i - first]))
        for i in span[1:]:
            if i - 1 in breaks:
                rows.append([i])
            else:
                rows[-1].append(i)
        whole = lambda i, c: " ".join(t[0] for t in cells[i, c])
        n = 0
        while n < len(rows):                                    # nothing in a row stands in it twice: the same number column in two of its lines means two rows
            r, cutat = rows[n], None
            for p, q in ((p, q) for p in r for q in r if p < q):
                both, steps = filled[p] & filled[q], [far[i - first] for i in range(p, q)]
                if any(NUMBER.fullmatch(whole(p, c)) and NUMBER.fullmatch(whole(q, c)) for c in both) or len(both) > 1 and max(far[i - first] for i in r[:-1]) > 1.25 * min(far[i - first] for i in r[:-1]):
                    cutat = p + steps.index(max(steps))
                    break
            if cutat is None:
                n += 1
            else:
                rows[n:n + 1] = [[i for i in r if i <= cutat], [i for i in r if i > cutat]]
    if len(rows) < 2:
        return []
    top = [min(t[2] for i in r for c in filled[i] for t in cells[i, c]) for r in rows]
    low = [max(t[2] + t[4] for i in r for c in filled[i] for t in cells[i, c]) for r in rows]
    body = [[sum((cells.get((i, c), []) for i in r), []) for c in range(wide)] for r in rows]
    if sum(bool(q) for row in body for q in row) < .45 * wide * len(rows) or np.mean([len(q) for row in body for q in row if q]) > 9:
        return []                                               # a page set in columns, or things that only happen to stand below each other
    xs = [x0 - 2 * s, *edges, x1 + 2 * s]
    boxes = [[(xs[c], top[r] - 1, xs[c + 1], low[r] + 1) for c in range(wide)] for r in range(len(rows))]
    odd = {(n, c) for n, r in enumerate(rows) for i, c in across if i in r}
    return [(body, boxes, (x0, top[0], x1, low[-1]), odd)]


def ink(image, words, box, lines, s):
    """Is something written in this cell that no word covers: a digit that was not read, a minus that was lost?"""
    x0, y0, x1, y1 = (round(v) for v in box)
    x0, y0 = max(0, x0), max(0, y0)
    part = image[y0:y1, x0:x1]
    if part.shape[0] < 4 or part.shape[1] < 4:
        return False
    ground = np.median(part.reshape(-1, 3), axis=0)
    seen = (np.abs(part.astype(np.int16) - ground.astype(np.int16)).max(axis=2) > 60).astype(np.uint8)
    seen[cv2.dilate(lines[y0:y1, x0:x1], np.ones((5, 5), np.uint8)) > 0] = 0
    more = max(2, round(2 * s))
    for _, x, y, w, h in words:
        seen[max(0, int(y - y0 - more)):max(0, int(y + h - y0 + more)), max(0, int(x - x0 - more)):max(0, int(x + w - x0 + more))] = 0
    count, _, stats, _ = cv2.connectedComponentsWithStats(seen, connectivity=8)
    high, wide = part.shape[:2]
    return any(3 * s <= w < .8 * wide and h >= 1 and area >= 3 * s * s and h <= .9 * high and x > 0 and x + w < wide for x, y, w, h, area in stats[1:].tolist())


def doubtful(rows, unread):
    """Cells that may have been read wrong, judged by what else is in their column."""
    out = {at: "something is written there that I could not read" for at in unread}
    digits = lambda t: sum(x.isdigit() for x in t)
    for c in range(len(rows[0])):
        cells = [(r, rows[r][c]) for r in range(1, len(rows)) if rows[r][c]]
        sure = [t for _, t in cells if NUMBER.fullmatch(t)]
        if not sure or len(sure) < .5 * len(cells):
            for r, t in cells:
                if re.search(r"\d", t) and re.fullmatch(r"[\d.,OolI|\s]+", t) and MISREAD.search(t):
                    out.setdefault((r, c), "it may be a number")
            continue
        tail = [m[1] if (m := re.search(r"[.,](\d+)\D*$", t)) else "" for t in sure]
        sign = [m[0][0] if (m := re.search(r"[.,]\d{1,2}(?!\d)\D*$", t)) else "" for t in sure]
        two = sum(len(q) == 2 for q in tail) >= .75 * len(sure) and len(sure) > 2
        usual = max(set(sign), key=sign.count)
        for r, t in cells:
            if not NUMBER.fullmatch(t):
                if digits(t) or MISREAD.fullmatch(t):
                    out.setdefault((r, c), "the rest of the column are plain numbers")
            elif re.search(r"\d\s*[.,]\s+\d|\d\s+[.,]|\d\s+\d{1,2}(?!\d)", t):
                out.setdefault((r, c), "there is a gap in the number")
            elif two and not re.search(r"[.,]\d\d\D*$", t):
                out.setdefault((r, c), "the others have two digits after the point")
            elif usual and (m := re.search(r"([.,])\d{1,2}\D*$", t)) and m[1] != usual:
                out.setdefault((r, c), "a comma and a point may be mixed up")
    return [(r, c, why) for (r, c), why in sorted(out.items())]


def find(lines, image=None, s=1.0):
    words = [t for line in lines for t in line if t[0].strip() and t[3] > 0 and t[4] > 0]
    if len(words) < 4:
        return []
    tall, flat, down, found = float(np.median([t[4] for t in words])), None, None, []
    if image is not None:
        flat, down = rules(image, s, tall)
        for body, boxes, box, joined in grids(words, flat, down, s):
            found.append((body, boxes, box, set(), True, joined))
        words = [t for t in words if not any(sight.holds(f[2], middle(t)) for f in found)]
    found += [(*f, False, set()) for f in loose(words, flat, s)]
    out = []
    for body, boxes, box, odd, ruled, joined in sorted(found, key=lambda f: (f[2][1], f[2][0])):
        rows = [[said(q) for q in row] for row in body]
        unread = [(r, c) for r, row in enumerate(body) for c, q in enumerate(row) if (r, c) not in joined and image is not None and ink(image, [t for line in lines for t in line], boxes[r][c], flat | down, s)]
        keep = [c for c in range(len(rows[0])) if any(r[c] for r in rows) or any(u[1] == c for u in unread)] if not ruled else range(len(rows[0]))
        doubts = {(r, c): why for r, c, why in doubtful(rows, unread)}
        for at in odd:
            doubts.setdefault(at, "it reaches over two columns")
        place = {c: n for n, c in enumerate(keep)}
        out.append(Lifted([[r[c] for c in keep] for r in rows], tuple(round(v) for v in box), ruled, [(r, place[c], why) for (r, c), why in sorted(doubts.items()) if c in place]))
    return out


def report(table):
    """What he is told once it is copied."""
    many = lambda n, what: f"{n} {what}{'s' * (n != 1)}"
    text = f"Copied {many(len(table.rows), 'row')} and {many(table.wide, 'column')}, read from the picture, so look over the numbers."
    if table.doubts:
        some = [f"row {r + 1}, column {c + 1} ({why})" for r, c, why in table.doubts[:5]]         # not what stands there, nor what the column is called: a model may read this answer later
        text += f" I am not sure of {'; '.join(some)}" + (f"; and {len(table.doubts) - 5} more" if len(table.doubts) > 5 else "") + "."
    if any(KEPT.fullmatch(t) for r in table.rows for t in r):
        text += " Some numbers begin with 0 or are very long: make those columns text before you paste, or the sheet changes them."
    return text
