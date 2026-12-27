"""Windows and pages that paint themselves: Google Docs, Figma, games, remote desktops, many older tools. Windows can tell nothing about what is in them.

So their picture is read instead, without any model: Windows' own text recognition finds the words, OpenCV finds buttons, boxes and icons. Each thing gets
a number that stays with it from one look to the next. A brain that sees gets the picture as well, with the numbers beside everything that has no
words, and may also name a place in it. One that cannot see gets the words and boxes only. A press goes to the window in the background, and
the picture has to change after it: outside of what moves by itself anyway, or the step counts as failed.
"""
import base64
import bisect
import contextlib
import ctypes as c
import functools
import itertools
import json
import re
import threading
import time
from collections import Counter

import cv2
import numpy as np

import effects
import glyphs
import native
import terminal
import tk
import tongue
from native import u, w

LOOSE = str.maketrans("0|!ı", "olll")
UNSPACED = r"[\u2e80-\u30ff\u31f0-\u31ff\u3400-\u9fff\uf900-\ufaff\uff01-\uff9f\U00020000-\U0003ffff]"      # Chinese and Japanese. Korean has spaces
LEFTWARD = re.compile(r"[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]")          # Arabic and Hebrew
# What a thing without words may do is only known from what the brain calls it, so more ways to say it count.
RISKY = re.compile(r"\b(?:delet|remov|eras|discard|clear|empt|reset|send|submit|post|publish|share|repl(?:y|ies)|pay|buy|purchas|check ?out|order|transfer|withdraw|sell|trad|"
                   r"log ?out|sign(?:s|ing)? ?out|uninstall|install|allow|approv|accept|confirm|grant|trash|bin\b|garbage|dustbin|waste|recycl|paper ?(?:plane|airplane)|shut|restart|overwrit)", re.I)


def loose(text):
    """Words as text recognition may have got them: 0 for O, 1 for l, and spaces anywhere."""
    return re.sub(r"[\W_]+", "", str(text).casefold().translate(LOOSE).replace("1", "l"))


SPACELESS = re.compile("[\u0e00-\u0eff\u3040-\u30ff\u3400-\u9fff]")


def stands_in(text, read):
    """Does the picture say this? Spaces may have been lost or have come in, but "the others" does not say "Theo", and a number has to be the whole number: loosely, "10" is also in "Reload", and "1" in every l.
    Japanese, Chinese and Thai have no spaces to begin with."""
    want = loose(text)
    ends = [x for x in str(text).casefold() if x.isalnum()]
    if want and ends and (ends[0].isdigit() or ends[-1].isdigit()):
        begin, end = (r"(?:(?<![^\W_])|(?<=[^\W\d_])(?=\d))", r"(?:(?![^\W_])|(?<=\d)(?=[^\W\d_]))")          # "Page10" has lost its space
        body = r"[\W_]*".join({"o": "[o0]", "l": "[l1|!ı]"}.get(x, re.escape(x)) for x in want)
        return bool(re.search((begin if ends[0].isdigit() else "") + body + (end if ends[-1].isdigit() else ""), str(read).casefold()))
    words, at = [x for t in str(read).split() if (x := loose(t))], [0]
    for x in words:
        at.append(at[-1] + len(x))
    whole, most, n = "".join(words), len([t for t in str(text).split() if loose(t)]), -1
    while want and (n := whole.find(want, n + 1)) >= 0:
        first, last = bisect.bisect_right(at, n) - 1, bisect.bisect_left(at, n + len(want))
        if last - first <= most or SPACELESS.search(want) or at[first] == n and at[last] == n + len(want):
            return True
    return False


def capture(window):
    """The window as it looks, also behind others, as (picture, where its corner is on the screen, screen pixels to one of its own, size of the text)."""
    hwnd, k = window.at["window_id"], 1.0
    size, stretch, lost = native.zoom(hwnd), native.stretch(hwnd), (0, 0)
    if hasattr(window, "tap"):
        from strokes import Trouble, picture
        try:
            image, corner = picture(hwnd)
        except (Trouble, ValueError) as e:      # it closed a moment ago
            raise OSError(str(e))
    else:                                       # the driver's own picture: its presses are counted in the pixels of that
        r = window.hands.call("get_window_state", **window.at, include_accessibility_tree=False, max_image_dimension=0)
        if not r["ok"] or not r["image"]:
            raise OSError(r["text"][:200])
        image, box = cv2.imdecode(np.frombuffer(base64.b64decode(r["image"]), np.uint8), 1), w.RECT()
        c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(hwnd), 9, c.byref(box), c.sizeof(box))
        corner = box.left, box.top
        if stretch > 1.01:
            lost = native.missing(hwnd, stretch)
    if stretch > 1.01:                          # an app that ignores display scaling can be captured small, in the top left corner
        if small := native.corner_of(*image.shape[:2], stretch, lambda b: not image[b[1]:b[3], b[0]:b[2]].any()):
            (high, wide), (x, y) = small, lost
            image = cv2.copyMakeBorder(image[:high - y, :wide - x], y, 0, x, 0, cv2.BORDER_CONSTANT)
            k, size = stretch, size / stretch
    return image, corner, k, size


def strongest(image):
    """The strongest of the three colours, pixel by pixel. numpy's own max takes ten times as long."""
    blue, green, red = cv2.split(image)
    return cv2.max(cv2.max(blue, green), red)


# ---- what is in a picture ---------------------------------------------------
def wording(line):
    """Words that stand from left to right, as one text the way it is read. Of Chinese and Japanese every character comes as a word of its own, and "删 除" is not known as Delete.
    Arabic begins at the right, and what is Latin in it goes from left to right again."""
    said = [t[0] for t in line]
    way = "".join("r" if LEFTWARD.search(t) else "l" if re.search(r"[^\W\d_]", t) else "n" for t in said)
    if "r" in way:
        back = way.count("r") >= way.count("l")
        for m in re.finditer("l[ln]*" if back else "r(?:n*r)*", way):
            said[m.start():m.end()] = said[m.start():m.end()][::-1]
        said = said[::-1] if back else said
    return re.sub(f"(?<={UNSPACED}) (?={UNSPACED})", "", " ".join(said))


def widest(word):
    """How wide a gap beside it can be and still be a space. The box of "Reply" is higher than that of "Save" in the same letters, because it goes further down."""
    up, down = re.search(r"[A-Z0-9bdfhkl()]", word[0]), re.search(r"[gjpqy()]", word[0])
    return word[4] * (.75 if up and down else .96 if up or down else 1.05)


def drawn_lines(lines):
    """The words that are no words: the edge of a button or the line between two of them, read as | or [. That is higher than a | of the letters beside it could be."""
    size = lambda ws: [widest(t) if re.search(r"[A-Z0-9bdfhklgjpqy]", t[0]) else 1.35 * t[4] for t in ws if t[4] and re.search(r"[^\W_]", t[0])]        # as high as a capital
    usual, out = np.median(size(t for line in lines for t in line) or [np.inf]), set()
    for line in lines:
        most = max(size(line), default=usual)
        out.update(t for t in line if re.fullmatch(r"[|\[\]()_¦]+", t[0]) and t[3] < .5 * t[4] and t[4] > 1.8 * most)
    return out


def pieces(lines):
    """Lines of words, cut where a wide gap shows that they do not belong together: "File   Edit   View" is three things. So are "Back | Next" when the | is the edge of a button."""
    out, drawn = [], drawn_lines(lines)
    for line in lines:
        now = []
        for word in sorted(line, key=lambda t: t[1]):
            if word in drawn:
                out.append(now)
                now = []
                continue
            if now and word[1] - now[-1][1] - now[-1][3] > max(widest(word), widest(now[-1])):
                out.append(now)
                now = []
            now.append(word)
        out.append(now)
    around = lambda ws: (min(a[1] for a in ws), min(a[2] for a in ws), max(a[1] + a[3] for a in ws), max(a[2] + a[4] for a in ws))
    return [(wording(ws), tuple(round(v) for v in around(ws))) for ws in out if ws]


def level(lines, at=None):
    """All words of one height as one line, from left to right: in a terminal a wide gap does not begin something new, and text recognition gives what is behind it later.
    at: the cursor's place there. All lines are as high as it is."""
    out = []
    if at:
        rows = {}
        for word in (word for line in lines for word in line):
            rows.setdefault((word[2] + word[4] / 2 - at[1]) // at[3], []).append(word)
        return [sorted(rows[n], key=lambda t: t[1]) for n in sorted(rows)]
    for word in sorted((word for line in lines for word in line), key=lambda t: t[2] + t[4] / 2):
        if not out or word[2] + word[4] / 2 - out[-1][0][2] - out[-1][0][4] / 2 > .5 * max(word[4], out[-1][0][4]):
            out.append([])
        out[-1].append(word)
    return [sorted(line, key=lambda t: t[1]) for line in out]


inside = lambda a, b, slack=0: a[0] >= b[0] - slack and a[1] >= b[1] - slack and a[2] <= b[2] + slack and a[3] <= b[3] + slack
cross = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
roomy = lambda b, s: (b[0] + 5 * s, b[1] + 2.5 * s, b[2] - 5 * s, b[3] - 2.5 * s)
middle = lambda b: ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
holds = lambda b, p: b[0] <= p[0] < b[2] and b[1] <= p[1] < b[3]


def acts(text):
    """Do these painted words delete, send, buy or the like?"""
    return bool(RISKY.search(text) or effects.effect(text) or effects.unasked(text, "") or re.search(r"(?i)\b(?:subscribe|donate|agree|deploy|merge|push|authorize|repost|tweet)\b", text))


def ticked(part, s):
    """Is what is in this small box a tick, the dot of a radio button, or nothing at all? A minus, a cross or a bin on a coloured shape is a button that does something to what stands beside it."""
    coloured = np.ptp(part, axis=2) > 60
    if coloured.mean() < .2:
        return max(part.shape[:2]) <= 24 * s
    hue = np.abs(part.astype(np.int16) - np.median(part[coloured], axis=0)).max(axis=2) < 70
    across, down = (np.logical_or.accumulate(hue, axis=a) & np.logical_or.accumulate(hue[::-1, ::-1], axis=a)[::-1, ::-1] for a in (0, 1))
    mark = across & down & ~hue                 # what the colour goes around
    ys, xs = np.nonzero(mark)
    if len(xs) < 4 * s * s:
        return True
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    wide, high = x1 - x0, y1 - y0
    mark, my, mx = mark[y0:y1, x0:x1], high // 2, wide // 2
    if .75 < wide / high < 1.34 and not mark[[0, 0, -1, -1], [0, -1, 0, -1]].any() and mark[[0, -1, my, my], [mx, mx, 0, -1]].all() and (len(xs) > .62 * wide * high or not mark[my, mx]):
        return True                             # a dot, or a dot with a ring around it
    end = max(1, high // 5)
    low, top = xs[ys >= y1 - end].mean() - x0, xs[ys < y0 + end].mean() - x0          # a tick comes down on the left and goes up to the right end
    return .15 * wide < low < .62 * wide and top > .68 * wide and .5 < high / wide < 1.2 and len(xs) < .62 * wide * high


def things(image, words, s, sure=()):
    """What there is to press: [(role, label, value, box)], in reading order. words: pieces(). s: how large the display makes everything. sure: boxes that are known."""
    high, wide = image.shape[:2]
    edge = strongest(cv2.morphologyEx(image, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)))
    out, used, boxes, snug, large = [], set(), [], set(), set()
    at = np.array([b for _, b in words], np.float64).reshape(-1, 4)
    # Boxes are flat areas with an edge all around; what is written in them is a hole. Some are only a shade lighter or darker than what they lie on.
    for faint in (14, 5):
        flat = cv2.threshold(edge, faint, 1, cv2.THRESH_BINARY_INV)[1]
        for _, b in words:                      # without the hundreds of shapes in the letters
            cv2.rectangle(flat, b[:2], (b[2] - 1, b[3] - 1), 1, -1)
        for shape in cv2.findContours(flat, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]:
            x, y, bw, bh = cv2.boundingRect(shape)
            if 9 * s <= bh <= (110 if bw < 180 * s else 170) * s and 9 * s <= bw and (bw <= .92 * wide or x < 2 and x + bw > wide - 2) and cv2.contourArea(shape) > (.74 if max(bw, bh) > 26 * s else .69) * (bw - 1) * (bh - 1):         # a small round one has fewer pixels than a circle should
                b = x - 1, y - 1, x + bw + 1, y + bh + 1
                r, touch = roomy(b, s), (at[:, 0] < b[2]) & (b[0] < at[:, 2]) & (at[:, 1] < b[3]) & (b[1] < at[:, 3])
                tight = touch & ((at[:, 0] < r[0]) | (at[:, 1] < r[1]) | (at[:, 2] > r[2]) | (at[:, 3] > r[3]))
                if tight.any():                 # words close to one end of a small slot, with much room at the other, are in it
                    t = at[tight]
                    tight = (t[:, 0] < b[0] + 3 * s) | (t[:, 1] < b[1] + 2 * s) | (t[:, 2] > b[2] - 20 * s) | (t[:, 3] > b[3] - 2 * s)
                    if not tight.any() and bw > 36 * s:
                        snug.add(b)
                    continue
                if bh > 72 * s and bw < 180 * s:
                    large.add(b)
                else:
                    boxes.append(b)
    tiles = {}                                  # the large buttons of a till: at least four of one size, and in the middle of each a line of words or two
    for b in large:
        t = at[(at[:, 0] > b[0]) & (at[:, 1] > b[1]) & (at[:, 2] < b[2]) & (at[:, 3] < b[3])]
        if 0 < len(t) < 4 and (np.abs(t[:, 0] + t[:, 2] - b[0] - b[2]) < 10 * s).all():
            tiles.setdefault((round((b[2] - b[0]) / (4 * s)), round((b[3] - b[1]) / (4 * s))), []).append(b)
    large = {b for same in tiles.values() if len(same) > 3 for b in same}
    boxes += large
    sure = [(max(0, b[0]), max(0, b[1]), min(wide, b[2]), min(high, b[3])) for b in sure]           # one can lie half outside of the window
    boxes += [b for b in sure if 9 * s <= b[3] - b[1] <= 48 * s and b[2] - b[0] >= 9 * s]           # with letters right at the edge, no outline is found
    known = np.array(boxes, np.float64).reshape(-1, 4)
    twin = lambda b: ((known[:, 0] <= b[0] + 1) & (known[:, 1] <= b[1] + 1) & (known[:, 2] >= b[2] - 1) & (known[:, 3] >= b[3] - 1) & (known[:, 3] - known[:, 1] - b[3] + b[1] < 12 * s)).any()
    snug = {b for b in snug if not twin(b)}     # the outside of the same outline is known better
    boxes = sorted(snug.union(boxes), key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
    outer, all_ = [], np.zeros((len(boxes), 4))
    for b in boxes:                             # an outline has an inside and an outside: one box
        o, n = all_[:len(outer)], len(outer)
        if not ((o[:, 0] >= b[0] - 1) & (o[:, 1] >= b[1] - 1) & (o[:, 2] <= b[2] + 1) & (o[:, 3] <= b[3] + 1) & (b[2] - b[0] - o[:, 2] + o[:, 0] < 12 * s) & (b[3] - b[1] - o[:, 3] + o[:, 1] < 12 * s)).any():
            all_[n] = b
            outer.append(b)
    all_ = all_[:len(outer)]
    lies = (at[:, None, 0] >= all_[None, :, 0] - 2) & (at[:, None, 1] >= all_[None, :, 1] - 2) & (at[:, None, 2] <= all_[None, :, 2] + 2) & (at[:, None, 3] <= all_[None, :, 3] + 2)       # which words are in which box
    boxed = lies.any(axis=1)
    ink = cv2.threshold(edge, 40, 1, cv2.THRESH_BINARY)[1]
    for _, b in words:
        cv2.rectangle(ink, (b[0] - 3, b[1] - 3), (b[2] + 2, b[3] + 2), 0, -1)
    bare = ink.copy()                           # without the words, also not the thin ends of their letters, and still with all outlines
    for _, b in words:
        cv2.rectangle(bare, (b[0] - 5, b[1] - 5), (b[2] + 4, b[3] + 4), 0, -1)
    for b in outer:
        if max(b[2] - b[0], b[3] - b[1]) > 48 * s:
            cv2.rectangle(ink, b[:2], b[2:], 0, max(3, round(3 * s)))
    ink = cv2.dilate(ink, np.ones((max(3, round(3 * s)),) * 2, np.uint8))
    shapes, tree = cv2.findContours(ink, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)         # a tenth of the time that connectedComponentsWithStats takes
    icons = []
    for x, y, iw, ih in sorted((cv2.boundingRect(shape) for shape, (*_, parent) in zip(shapes, tree[0] if shapes else ()) if parent < 0), key=lambda v: -v[2] * v[3]):
        i = x, y, x + iw, y + ih
        if 9 * s <= max(iw, ih) <= 60 * s and min(iw, ih) >= 5 * s and max(iw, ih) < 3 * min(iw, ih) and .15 * iw * ih < cv2.countNonZero(ink[y:y + ih, x:x + iw]) and not any(inside(i, o, 2) for o in icons):
            icons.append(i)

    def beside(b, right=False):
        """The words that belong to a box without any: after a tick box, before or above a field. What stands in another box is not its name."""
        x0, y0, x1, y1 = b
        around = (all_[:, 0] <= x0) & (all_[:, 1] <= y0) & (all_[:, 2] >= x1) & (all_[:, 3] >= y1)
        free = [words[i] for i in np.flatnonzero(~(lies & ~around).any(axis=1))]
        level = [t for t in free if t[1][1] < y1 and t[1][3] > y0]
        near = ([(t[1][0] - x1, t[0]) for t in level if 0 <= t[1][0] - x1 < 16 * s] if right else
                [(x0 - t[1][2], t[0]) for t in level if 0 <= x0 - t[1][2] < 60 * s] or
                [(y0 - t[1][3], t[0]) for t in free if 0 <= y0 - t[1][3] < 22 * s and t[1][0] < x0 + (x1 - x0) / 2 and t[1][2] > x0] or
                [(x0 - t[1][2], t[0]) for t in level if 0 <= x0 - t[1][2] < 180 * s and not ((all_[:, 0] >= t[1][2]) & (all_[:, 2] <= x0) & (all_[:, 1] < y1) & (all_[:, 3] > y0)).any()])        # a column of names with the boxes in a second one
        return min(near)[1] if near else ""

    far = round(6 * s) + 1

    def goes_on(b):
        """Do its left and right sides go on above or below it, or are they the end of the window? Then it is a row or a cell of a table, not a box of its own."""
        def side(x, end):
            strip = edge[:, max(0, x - 1):x + 2]
            return end or any(len(v) == far and (v.max(axis=1) <= 5).sum() <= (s > 1.4) for v in (strip[max(0, b[1] - far):max(0, b[1])], strip[b[3]:b[3] + far]))
        return side(b[0], b[0] < 5 * s) and side(b[2] - 1, b[2] > wide - 2)

    def apart(had):
        """Each of them can be pressed by itself. One that deletes or sends stays a button, because Enter asks for those."""
        for i in had:
            if i not in used and acts(words[i][0]):
                used.add(i)
                out.append(("Button", words[i][0], "", words[i][1]))

    look, cells = [], {}
    for n, b in enumerate(outer):               # first how each of them looks, because a cell is told by those above and below it
        had, row = np.flatnonzero(lies[:, n]).tolist(), b[3] - b[1] > 14 * s and goes_on(b)
        left, right = (at[had, 0].min() - b[0], b[2] - at[had, 2].max()) if had else (0, 0)
        look.append((had, row, left, right, abs(left - right) < 6 * s))
        if row:
            cells.setdefault((round(b[0] / (4 * s)), round(b[2] / (4 * s))), []).append(n)
    grid = sum(row and not had for had, row, *_ in look) > 8         # the empty cells of a spreadsheet are no fields to fill in

    for n, b in enumerate(outer):
        (had, row, left, right, centred), bw, bh = look[n], b[2] - b[0], b[3] - b[1]
        if not had and (row and grid or b[1] < 1 or b[3] > high - 1 or b[0] < 1 and b[2] > wide - 1):       # the room between two lines across the window is no box either
            continue
        single = bh <= 72 * s and had and len({round(words[i][1][1] / (12 * s)) for i in had}) < 3         # one line or two
        if single:
            parts = 1 + max(sum(at[j, 0] > at[i, 2] and min(at[i, 3], at[j, 3]) - max(at[i, 1], at[j, 1]) > .5 * (at[i, 3] - at[i, 1]) for j in had) for i in had)
            if row and parts == 1 and centred and all(look[m][4] or len(look[m][0]) != 1 for m in cells[round(b[0] / (4 * s)), round(b[2] / (4 * s))]):
                row = False                     # buttons that share their edges have their words in the middle, all of them
            if row or lies[had, :n].any():      # also a card with a button in it: that one has its own words
                apart(had)
                continue
        fill = np.median(image[b[1] + 3:b[3] - 3:3, b[0] + 3:b[2] - 3:3].reshape(-1, 3), axis=0)
        near = [np.median(np.concatenate([image[max(0, b[1] - far), max(0, b[0]):b[2]], image[min(high - 1, b[3] + far - 1), max(0, b[0]):b[2]]]), axis=0) for far in (4, round(4 + 3 * s))]
        outlined = any(np.abs(fill - x).max() < 12 for x in near) or fill.min() > 247 and any(inside(b, o, 4) and inside(o, b, 4) for o in sure)      # the line is thicker around the box with the cursor
        bordered = all(((line < np.minimum(fill, near[1]) - 8) | (line > np.maximum(fill, near[1]) + 8)).any() for x in (b[0] + 1, b[2] - 1) if len(line := image[(b[1] + b[3]) // 2, max(0, x - 2):x + 2].astype(np.float64)))         # a line of its own, and not only another shade
        field = outlined or np.ptp(fill) <= 24 and (fill.min() > 235 or np.abs(fill - near[1]).max() <= 60)      # a grey box is one as well, a blue one is a button
        inset = round(max(4 * s, .22 * bh))
        rest = bare[b[1] + inset:b[3] - inset, b[0] + round(4 * s):b[2] - round(4 * s)]            # what is drawn in it besides words, without its round corners
        marks = np.flatnonzero(rest.any(axis=0)) if rest.size else np.zeros(0, int)
        arrow = False
        if len(marks) and (end := marks[marks > marks[-1] - 16 * s])[0] > rest.shape[1] - 26 * s and (not had or end[0] + b[0] + 4 * s >= at[had, 2].max() - 2):
            ys = np.flatnonzero(rest[:, end[0]:].any(axis=1))
            arrow = 6 * s <= end[-1] - end[0] + 1 <= 16 * s and 1.2 < (end[-1] - end[0] - 1) / max(1, ys[-1] - ys[0] - 1) < 3.4 and abs(ys[0] + ys[-1] + 1 - rest.shape[0]) < 8 * s         # wide and low, in the middle of the right end: it opens a list
        if b in large:
            cell = ((np.abs(all_[:, [0, 0]] - [b[0], b[2]]) < 4 * s) & (np.abs(all_[:, [1, 1]] - b[1]) < 3) | (np.abs(all_[:, [1, 1]] - [b[1], b[3]]) < 4 * s) & (np.abs(all_[:, [0, 0]] - b[0]) < 3)).sum()
            if had and not lies[had, :n].any() and not (row and cell > 2):          # the cells of a table touch each other
                out.append(("Button", " ".join(words[i][0] for i in sorted(had, key=lambda i: at[i, 1])), "", b))
                used.update(had)
                icons = [i for i in icons if not inside(i, b, round(4 * s))]
            continue
        if bh > 72 * s:                         # room for several lines: one to write in is empty, or has a few words at its top. Anything else is a part of the window
            if field and not row and bw > 1.6 * bh and not len(marks) and not ((all_[:, 0] > b[0]) & (all_[:, 1] > b[1]) & (all_[:, 2] < b[2]) & (all_[:, 3] < b[3])).any() and \
                    (len(had) == 1 and left < 24 * s and at[had[0], 3] < b[1] + min(.45 * bh, 40 * s) and len(words[had[0]][0].split()) < 6 or not had and beside(b)):
                out.append(("Edit", beside(b), words[had[0]][0] if had else "", b))
                used.update(had)
            continue
        if single:
            text, first = " ".join(words[i][0] for i in had), min(had, key=lambda i: at[i, 0])
            pitch = np.abs(at[:, 1] + at[:, 3] - at[first, 1] - at[first, 3]) / 2
            tiled = (np.abs(all_[:, 1] - b[1]) < 3) & (np.abs(all_[:, 3] - b[3]) < 3) & ((np.abs(all_[:, 0] - b[2]) < 3) | (np.abs(all_[:, 2] - b[0]) < 3))         # the cells of one coloured row, with a thin seam between them
            listed = not bordered and (not centred or parts > 1) and (tiled.any() and not arrow or (~boxed & (np.abs(at[:, 0] - at[first, 0]) < 2.5 * s) & (pitch > bh - 5 * s) & (pitch < bh + 5 * s)).any())        # the row that is selected, or every second one
            if listed or parts > 2 or parts == 2 and bw >= 260 * s and not (field and at[first, 2] < b[0] + .6 * bw and right < 40 * s):
                apart(had)
                continue
            if b in snug and ((np.abs(all_[:, 1] - b[1]) < 3) & (np.abs(all_[:, 3] - b[3]) < 3) & ((np.abs(all_[:, 0] - b[2]) < 6 * s) | (np.abs(all_[:, 2] - b[0]) < 6 * s))).any() or \
                    bh > 44 * s and (sum(inside(i, b) for i in icons) > 2 or ((all_[:n, 0] > b[0]) & (all_[:n, 1] > b[1]) & (all_[:n, 2] < b[2]) & (all_[:n, 3] < b[3])).sum() > 2):
                apart(had)                      # a part of a ruler or of the bar at the bottom, or a group of icons with its name
                continue
            had = [i for i in had if i not in used]
            if not had:
                continue
            if parts == 2 and bw >= 260 * s:
                right = b[2] - at[first, 2]
            roomier = right > 2.5 * left + 10 * s or not len(marks) and left < 16 * s and right > left + 10 * s
            certain = outlined and left < .2 * bw and right > 2.5 * left + 10 * s
            if b not in snug and field and not arrow and left < max(.2 * bw, 38 * s) and roomier and (certain or not acts(text) and len(text.split()) < 6):
                out.append(("Edit", beside(b), text, b))        # words at the left end: a box that has something in it. In doubt a button, because that asks before it deletes
            elif parts == 1 or bw < 260 * s:
                out.append(("Button", text, "", b))
            else:
                continue                        # a bar with several things in it
            used.update(had)
        elif had:
            continue
        elif max(bw, bh) <= 26 * s and bw < 1.4 * bh and bh < 1.4 * bw and beside(b, True):
            whole = next((i for i in icons if inside(b, i) and max(i[2] - i[0], i[3] - i[1]) <= 30 * s), b)        # the box can be a part of it: the lid of a bin, the dot of a radio button
            if whole[2] - whole[0] - bw > (14 if max(abs(p - q) for p, q in zip(middle(b), middle(whole))) < 1.6 * s else 9) * s or not ticked(image[max(0, whole[1]):whole[3], max(0, whole[0]):whole[2]], s):
                continue                        # stays an icon, and has to be named before it is pressed
            out.append(("CheckBox", beside(b, True), "", b))
            icons = [i for i in icons if i != whole]
        elif arrow and field and len(marks) and marks[0] > rest.shape[1] - 26 * s and bw > 36 * s:
            out.append(("Button", beside(b), "", b))
        elif field and bh >= 15 * s and bw > 1.7 * bh and bw > 36 * s and (outlined or bordered or bh >= 20 * s):
            drawn = [i for i in icons if inside(i, b, 2)]
            if drawn and len(marks):                           # an empty box with a magnifier at one end is one to write in, and the magnifier can be pressed as well
                if bw > 110 * s and len(drawn) == 1 and (drawn[0][2] < b[0] + 40 * s and marks[-1] < 40 * s or drawn[0][0] > b[2] - 40 * s and marks[0] > rest.shape[1] - 40 * s):
                    out.append(("Edit", beside(b), "", b))
                continue
            if len(marks) > 3 * s:              # something is written in it that could not be read. At its left end it can be what he wrote, in the middle it is a button, and nobody knows what that does
                if outlined:
                    end = rest.shape[1] - marks[-1] + 3 * s > 2.5 * (marks[0] + 4 * s) + 10 * s
                    out.append(("Edit", beside(b), "", b) if end else ("Icon", "", "", b))
                    icons = [i for i in icons if not inside(i, b, round(4 * s))]
                continue
            out.append(("Edit", beside(b), "", b))
        else:
            continue
        if not (single and bw > 240 * s and sum(inside(i, b) for i in icons) > 2):         # a wide bar with several icons in it: each of them can be pressed
            icons = [i for i in icons if not inside(i, b, round(4 * s))]
    out += [("Text", t, "", b) for i, (t, b) in enumerate(words) if i not in used]
    out += [("Icon", "", "", i) for i in icons[:240]]        # a mixer has 91, in a line of ten letters each
    out.sort(key=lambda t: middle(t[3])[1])     # row by row, and from left to right in each
    rows, last = [], None
    for t in out:
        if last is None or middle(t[3])[1] - last > 11 * s:
            rows, last = rows + [[]], middle(t[3])[1]
        rows[-1].append(t)
    return [t for r in rows for t in sorted(r, key=lambda t: t[3][0])]


NUMBER_COLOURS = (255, 0, 200), (0, 0, 205), (0, 120, 0), (190, 80, 0), (0, 85, 165)        # neighbours get different ones, and white can be read on each


def put_numbers(page, boxes, keep):
    """Draws a frame around each of the boxes {number: box}, and its number close by: over no other number, over nothing in keep, and over as little else as possible. In a full toolbar that place is a little away.
    Then a line leads to it, across nothing. Where there is no such place the frame stays alone: a number that hides an icon, or could belong to two, is worse than none. Gives the numbers that are there."""
    (high, wide), marks, taken = page.shape[:2], [], np.zeros((0, 4), int)
    edges = cv2.integral((strongest(cv2.morphologyEx(page, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))) > 40).astype(np.uint8))
    full = np.zeros((high, wide), np.uint8)
    for x0, y0, x1, y1 in keep:
        full[max(0, y0):y1, max(0, x0):x1] = 1
    full, some, sizes = cv2.integral(full), [], []
    for (i, (x0, y0, x1, y1)), colour in zip(boxes.items(), itertools.cycle(NUMBER_COLOURS)):
        cv2.rectangle(page, (x0 - 1, y0 - 1), (x1, y1), colour, 1)
        (tw, th), _ = cv2.getTextSize(str(i), cv2.FONT_HERSHEY_SIMPLEX, .4, 1)
        if tw + 3 <= wide and th + 5 <= high:
            some.append((i, colour))
            sizes.append((x0, y0, x1, y1, tw + 3, th + 5))
    if not some:
        return []
    # Every place for every number at once: one number after the other takes three times as long. Only which places are taken goes by the numbers before.
    x0, y0, x1, y1, tw, th = np.array(sizes).T[:, :, None]
    x = np.hstack([x0 - 1, (x0 + x1 - tw) // 2, x1 + 1 - tw, (x0 + x1) // 2, (x0 + x1) // 2 - tw] * 10 +        # the last two: the line to it goes past a number that hangs over from the next icon
                  [v for n in range(3) for v in (x1 + 1 + n * (tw + 1), x0 - 1 - tw - n * (tw + 1))])
    y = np.hstack([v for n in range(5) for v in (y0 - 1 - th - n * (th + 1), y1 + 1 + n * (th + 1)) for _ in range(5)] + [(y0 + y1 - th) // 2] * 6)
    x, y = np.minimum(np.maximum(x, 0), wide - tw), np.minimum(np.maximum(y, 0), high - th)
    spots = np.stack([x, y, x + tw, y + th])
    # The line between the two, one pixel wide: straight down or across, because they always share some of their height or width.
    level = (y < y1) & (y + th > y0)
    mx, my = ((np.maximum(x, x0) + np.minimum(x + tw, x1)) // 2).clip(0, wide - 1), ((np.maximum(y, y0) + np.minimum(y + th, y1)) // 2).clip(0, high - 1)
    line = np.where(level, [np.minimum(x + tw, x1), my, np.maximum(x, x0), my + 1], [mx, np.minimum(y + th, y1), mx + 1, np.maximum(y, y0)])
    away = np.where(level, line[2] - line[0], line[3] - line[1]).clip(0)
    line[2:] = np.maximum(line[2:], line[:2])
    line = line.clip(0, np.array([wide, high] * 2)[:, None, None])
    under = lambda what, b: what[b[3], b[2]] - what[b[1], b[2]] - what[b[3], b[0]] + what[b[1], b[0]]
    hides = under(full, spots) + 10 * under(full, line)
    costs = 10 * under(edges, spots) + 40 * under(edges, line) + 4 * away
    both = np.concatenate([spots, line], axis=2)            # first all places of a number, then the line to each
    low, top = both[:2].min(axis=2).T.tolist(), both[2:].max(axis=2).T.tolist()
    for n, (i, colour) in enumerate(some):
        lost = hides[n]
        near = taken[(taken[:, 0] < top[n][0]) & (taken[:, 2] > low[n][0]) & (taken[:, 1] < top[n][1]) & (taken[:, 3] > low[n][1])]
        if len(near):
            l, t, r, o = both[:, n, :, None]
            over = (np.maximum(np.minimum(r, near[:, 2]) - np.maximum(l, near[:, 0]), 0) * np.maximum(np.minimum(o, near[:, 3]) - np.maximum(t, near[:, 1]), 0)).sum(axis=1)
            lost = lost + 50 * (over[:len(over) // 2] + over[len(over) // 2:])
        best = np.argmin(20 * lost + costs[n])
        if lost[best] > 48:                     # an eighth of a small icon does no harm
            continue
        spot, way = spots[:, n, best], line[:, n, best]
        taken = np.vstack([taken, spot, way])
        marks.append((i, spot.tolist(), way.tolist() if away[n, best] > 3 else None, colour))
    for i, (l, t, r, b), line, colour in marks:             # on top of all frames
        if line:
            cv2.rectangle(page, line[:2], (line[2] - 1, line[3] - 1), colour, -1)
        cv2.rectangle(page, (l, t), (r - 1, b - 1), colour, -1)
        cv2.putText(page, str(i), (l + 2, b - 3), cv2.FONT_HERSHEY_SIMPLEX, .4, (255, 255, 255), 1, cv2.LINE_AA)
    return [m[0] for m in marks]


def differ(a, b):
    """Where two pictures of the same place are different."""
    return strongest(cv2.absdiff(a, b)) > 24


def lines_in(image, reader, size):
    """What is written there: lines of (text, x, y, w, h). size: how much larger Windows shows everything on that screen.
    Small letters are read better in a larger picture. But at some sizes of a window Windows then loses half the page, so it reads the plain one as well, at the same time, for what is missing."""
    high, wide = image.shape[:2]

    def within(t, x, y, w, h):
        """Only what is in the picture: the last letters at an edge are smeared into the border around it, and a press in the middle of that would land beside the window."""
        x0, y0, x1, y1 = max(0, x), max(0, y), min(wide, x + w), min(high, y + h)
        return [(t, x0, y0, x1 - x0, y1 - y0)] if x1 - x0 > .5 * w and y1 - y0 > .5 * h else []

    def get(big, how=cv2.INTER_CUBIC, edge=0):
        page = cv2.resize(image, None, fx=big, fy=big, interpolation=how) if big > 1 else image
        page = cv2.copyMakeBorder(page, edge, edge, edge, edge, cv2.BORDER_REPLICATE) if edge else page
        return [found for line in reader.words(cv2.imencode(".bmp", page)[1].tobytes())
                if (found := [t for t, x, y, w, h in line for t in within(t, (x - edge) / big, (y - edge) / big, w / big, h / big)])]
    if size >= 1.3 or max(image.shape) > 2700:
        return get(1)
    plain = []

    def again():
        with contextlib.suppress(ImportError, OSError, RuntimeError):         # the other reading says it
            plain.extend(get(1))
    other = threading.Thread(target=again, daemon=True)
    other.start()
    try:
        lines = get(2, cv2.INTER_LANCZOS4, 40) if size < 1.2 and max(image.shape) < 1700 else get(1.5)          # twice as large reads the smallest ones best, and in a wide window it takes too long
    finally:
        other.join()
    same = lambda t, line: any(x - 3 < t[1] + t[3] / 2 < x + w + 3 and y - 3 < t[2] + t[4] / 2 < y + h + 3 for _, x, y, w, h in line)

    def gap(line, left):
        """How far apart the two are, in heights of their letters. Words of one label have about a third of one between them, two buttons more."""
        return min((max(a[1] - b[1] - b[3], b[1] - a[1] - a[3], 0) / min(a[4], b[4]) for a in line for b in left if min(a[2] + a[4], b[2] + b[4]) - max(a[2], b[2]) > .5 * min(a[4], b[4])), default=99)
    last = None                                 # the line that was read before this one
    for line in plain:
        left, top, foot = [], min((t[2] for t in line), default=0) - 4, max((t[2] + t[4] for t in line), default=0) + 4
        level = [x for x in lines if any(t[2] < foot and t[2] + t[4] > top for t in x)]          # the others are too far up or down to compare
        for t in line:
            if any(same(t, x) for x in level):
                continue
            torn = [(x, p) for x in level for p in x if 0 < p[1] + p[3] / 2 - t[1] < t[3] and 0 < p[2] + p[4] / 2 - t[2] < t[4] < 2 * p[4]]
            if not torn:
                left.append(t)
            elif sum(p[3] for _, p in torn) < .7 * t[3]:            # "Set" of "Settings": the whole word takes its place
                torn[0][0].append(t)
                for x, p in torn:
                    x.remove(p)
        with_it, alone, runs = [x for x in level if any(same(t, x) for t in line)], [], []
        for t in left:
            if runs and gap(runs[-1], [t]) < .6:
                runs[-1].append(t)
            else:
                runs.append([t])
        for run in runs:                        # back to the words it stood in one line with, or right beside. Without any it is a line of its own: the button next to it is another one
            if beside := with_it + [x for x in level if gap(x, run) < .6]:
                min(beside, key=lambda x: gap(x, run)).extend(run)
            else:
                alone += run
        if alone:
            lines.insert(next((i + 1 for i, x in enumerate(lines) if x is last), 0), alone)
            last = alone
        elif with_it:
            last = with_it[-1]
    return [sorted(line, key=lambda t: t[1]) for line in lines if line]


def follow(old, new, had, now, s, scale=1.0):
    """Which thing of the last picture each new one is: {place in new: place in old}. Both are lists of (role, label, box), had and now the pictures, s: how large the display makes everything, scale: how much larger than in the last picture.
    A name that is there once is followed wherever it goes. "Edit" on every line is told apart by its line: by what stands beside it, and by where that went.
    Where this does not fit together nothing is given. The thing then gets a new number, and a step for the old one misses instead of pressing the next line."""
    near, same_size, sides = 14 * s, had.shape == now.shape, []
    for page, all_ in ((had, old), (now, new)):
        names, where = [(r, t, b"" if t else (b[2] - b[0], b[3] - b[1], Sight.part(page, b).tobytes())) for r, t, b in all_], {}        # what has no words is called by its looks
        for i, name in enumerate(names):
            where.setdefault(name, []).append(i)
        sides.append((names, where, np.array([b for *_, b in all_], float).reshape(-1, 4)))
    (names, first, a), (called, then, b) = sides
    mid, to = (a[:, :2] + a[:, 2:]) / 2, (b[:, :2] + b[:, 2:]) / 2
    mids, ends = mid.tolist(), to.tolist()      # numpy is slow for one number at a time
    lone = {v[0]: then[n][0] for n, v in first.items() if len(v) == 1 == len(then.get(n, ()))}
    went = np.full((len(old), 2), np.nan)       # how far everything went whose name is there only once
    for i, j in lone.items():
        went[i] = to[j] - mid[i]
    l, t, r, o = a.T.copy()
    across = mid[:, 1].copy()
    level = lambda i: (across > t[i] - 6 * s) & (across < o[i] + 6 * s) | (t < across[i]) & (o > across[i])
    ways = {}

    def along(i):
        """What went the same way, itself too. Nothing is close to nan. In a list that was scrolled it is the same for nearly all."""
        x, y = way = tuple(went[i].tolist())
        if way not in ways:
            ways[way] = np.flatnonzero((np.abs(went[:, 0] - x) < 3 * s) & (np.abs(went[:, 1] - y) < 3 * s))
        return ways[way]
    stirs = [i for i in lone if np.abs(went[i]).max() > 3 * s]
    calm = same_size and not any(len(along(i)) > 1 for i in stirs)         # nothing was scrolled or pushed aside. One thing alone may move by itself
    out, take = {}, {}

    @functools.cache
    def common(q):
        """"Open" and "active" stand on every line, below each other, so they do not tell one line from another."""
        return any(k != q and abs(old[k][2][0] - old[q][2][0]) < near for k in first[names[q]])

    def beside(i):
        """What stands in one line with it, the nearest first, and what is right above or below: [(distance, which, is it in the line)]."""
        row, close = level(i), np.maximum(np.maximum(np.maximum(l - r[i], l[i] - r), np.maximum(t - o[i], t[i] - o)), 0)
        found = [(close[q], q, True) for q in np.flatnonzero(row).tolist() if q != i and old[q][:2] != old[i][:2] and (old[q][1] or len(first[names[q]]) == 1)]
        others = [(close[q], q, False) for q in np.flatnonzero(~row & (close < 60 * s)).tolist() if old[q][1] and not common(q)]
        return sorted(found + ([min(others)] if others else []))

    @functools.cache
    def there(q, right, down):
        """Is the same thing in the new picture, so far from where it was?"""
        x, y = mids[q][0] + right, mids[q][1] + down
        return any(abs(ends[j][0] - x) < near and abs(ends[j][1] - y) < near for j in then.get(names[q], ()))
    @functools.cache
    def stayed(q):
        """Does it stand in a column beside the list, of which nothing moved or went away?"""
        return all(k in lone and abs(went[k][1]) < 3 * s for k in np.flatnonzero(np.abs(a[:, 0] - a[q][0]) < near).tolist())
    for i, j in lone.items():
        if calm and np.abs(went[i]).max() < near or len(along(i)) > 1:
            out[j] = i
            continue
        mates = [q for _, q, row in beside(i) if row and q in lone]
        if np.abs(went[i]).max() < near:
            if old[i][1] or not mates or abs(went[mates[0]][1]) < near:    # an icon that looks the same, beside other words than before, is the one of another line
                out[j] = i
        elif not same_size or not any(abs(went[q][1] - went[i][1]) > near for q in mates):         # it went away from its line all alone: that is the "Delete" of another one
            out[j] = i
    rest, kinds, plain = [i for i in range(len(old)) if i not in lone and scale == 1], {}, lambda t: re.sub(r"[\W\d]+", "", t)
    for i in rest:
        around = beside(i)
        tell = [q for _, q, _ in around if not common(q)]
        gone = [q for q in tell if not there(q, 0, 0)]
        if calm and not any(q in lone for q in gone):
            number = lambda q: any(plain(new[j][1]) == plain(old[q][1]) for j in np.flatnonzero(np.abs(to - mid[q]).max(axis=1) < near))       # only its digits are others: a counter
            if all(number(q) for q in gone):
                kinds.setdefault(old[i][:2], []).append((i, bool(gone) and len(gone) == len(tell)))
            continue
        known = [(q, row) for _, q, row in around if q in lone]
        lines = [q for q, row in known if row]
        if any(abs(went[q][1] - went[lines[0]][1]) > 3 * s for q in lines):         # a list beside a fixed column. It is told by what moved, if other things moved with it: a mark that went to another line did so alone
            lines = [q for q in lines if abs(went[q][1]) > 3 * s and len(along(q)) > 1]
            if not lines or any(abs(went[q][1] - went[lines[0]][1]) > 3 * s for q in lines):
                continue
        lead = lines[:1] or [q for q, _ in known]
        if not lead or any(not row and abs(went[q] - went[lead[0]]).max() > near for q, row in known):
            continue                            # nothing tells where it went, or two things tell it differently
        by = went[lead[0]].tolist()
        # what stood in its line went with it, or stands beside the list. "Flo" in another line than "Edit" and "Rome": then this is the line of somebody else
        if all(there(q, *by) or q in lone and (not row or stayed(q)) for _, q, row in around):
            take[i] = by
    for all_ in kinds.values():                 # one counter ran on, but where the numbers are others on several lines, it is the next page of a list
        many = sum(other for _, other in all_) > 1
        take.update({i: np.zeros(2) for i, other in all_ if not (other and many)})
    wanted = {}
    for i, by in take.items():
        free = [j for j in np.flatnonzero(np.abs(to[:, 1] - mid[i][1] - by[1]) < near).tolist() if j not in out and new[j][:2] == old[i][:2]]
        off = sorted((float(np.abs(to[j] - mid[i] - by).max()), j) for j in free)
        if off and off[0][0] < near and (len(off) < 2 or off[1][0] > 2 * off[0][0] + 2):
            wanted.setdefault(off[0][1], []).append(i)
        elif len(free) == 1 and not calm and sum(old[q][:2] == old[i][:2] for q in np.flatnonzero(level(i))) == 1:
            wanted.setdefault(free[0], []).append(i)        # the only one in its line, further left or right in a window of another size
    out.update({j: v[0] for j, v in wanted.items() if len(v) == 1})
    return out


class Sight:
    """What is known about one window from its pictures: the last one, what is in it, and which number each thing has."""
    windows, count = {}, itertools.count(1)     # numbers are never used twice, so an old one can only miss
    window_corner = 0, 0

    def __init__(self):
        self.image = self.read = self.given = None      # the last picture, the one that was read, and the one the brain got
        self.rows, self.words, self.lock, self.sent = {}, "", threading.RLock(), 1.0
        self.lines = []                         # the words as they were read, with their places, for tablepic.py
        self.meant, self.stood = {}, {}         # what was in the picture that the brain got: how each number looked there, and where it was
        self.reads = 0                          # how many different pictures were read
        self.cursor = None                      # where it stood in the picture of a Git Bash that was read
        self.place = None                       # where the picture that was read is on the screen, and how large everything is
        self.language = None                    # the same picture can say more with another recognition language
        self.late = self.once = None            # after a press: what moves by itself, and what changed once since then, with the picture before that

    @classmethod
    def of(cls, window):
        id = window.at["window_id"]
        cls.windows[id] = sight = cls.windows.pop(id, None) or cls()
        for old in list(cls.windows)[:-3]:      # pictures are large
            del cls.windows[old]
        return sight

    def shot(self, window):
        """The part of the window that paints itself."""
        image, (x, y), self.k, self.size = capture(window)
        self.window_corner, part = (x, y), window.canvas or native.inside(window.at["window_id"])
        l, t, r, b = (max(0, round((v - (x, y)[i % 2]) / self.k)) for i, v in enumerate(part))
        image, x, y = image[t:b, l:r], x + l * self.k, y + t * self.k
        sample = image[::8, ::8]
        if min(image.shape[:2]) < 8 or sample.min() == sample.max() and image.min() == image.max():
            raise OSError(native.dark() or "Windows gives no picture of it right now")
        self.corner = x, y
        return np.ascontiguousarray(image)

    def bash(self, window):
        """The picture of a Git Bash, the place of its cursor, and the picture without it: it would be read as one more letter."""
        for more in (2, 1, 0):
            now, at = self.shot(window), terminal.caret(window.at["window_id"])
            if not at or self.k != 1:
                return now, at, now
            x, y, wide, high = at
            here = (slice(max(0, y), y + high), slice(max(0, x), x + wide + 1))
            page = now.copy()
            page[here] = np.median(now.reshape(-1, 3)[::97], axis=0)
            if not more or not np.array_equal(page, now):
                return now, at, page
            time.sleep(.03)                     # no cursor there: the picture and its place are not from the same moment, or it is hidden

    def look(self, window, reader):
        """Read the window's picture, unless it is still the same one."""
        with self.lock:
            shell = native.kind(window.at["window_id"]) == terminal.MINTTY
            now, cursor, page = self.bash(window) if shell else (now := self.shot(window), None, now)
            language = tongue.code
            if self.read is not None and self.language == language and self.cursor == cursor and self.place == (self.corner, self.k, self.size) and now.shape == self.read.shape and np.array_equal(now, self.read):
                self.image, self.late = now, None
                return self
            try:
                lines = lines_in(page, reader, self.size)
            except (ImportError, RuntimeError):         # no text recognition for his language: boxes, icons and the picture are left
                lines, language = [], None             # retry on the next look, even if the picture hasn't changed
            old, had, was_at = self.rows, self.read, self.place
            self.lines = lines
            self.words = "\n".join(wording(line) for line in (level(lines, cursor) if shell else lines))
            found = things(now, pieces(lines), self.size, [tuple(round((v - self.corner[i % 2]) / self.k) for i, v in enumerate(b)) for b in tk.boxes(window.at["window_id"])])
            other = differ(had, now) if old and had is not None and had.shape == now.shape else None          # once for all things: on a wide screen it takes 14 ms
            left = list(old)
            same = follow([(r["role"], r["label"], r["box"]) for r in old.values()], [(role, label, box) for role, label, _, box in found], had, now, self.size, self.size / was_at[2]) if old and found else {}
            self.rows = {}
            for i, (role, label, value, box) in enumerate(found):
                n = left[same[i]] if i in same else window.number(next(self.count))
                row = dict(id=n, role=role, label=label, value=value, at=self.outer(box), seen=True, enabled=True, is_password=False, focused=False, selected=None, web=True, hint="", plain=False, look=0, box=box, read=self.reads + 1, guess="")
                if i in same:
                    was = old[n]
                    still = other is not None and was["box"] == box and not self.part(other, box).any()
                    row["look"] = was["look"] + (not still)
                if role == "Icon":              # what it may show, by its shape. Half a millisecond each, so not again for one that looks the same, with what is right beside it
                    rim = round(.22 * max(box[2] - box[0], box[3] - box[1])) + 6
                    row["guess"] = was["guess"] if i in same and np.array_equal(self.part(had, was["box"], rim), self.part(now, box, rim)) else glyphs.named(now, box)
                self.rows[n] = row
            self.place, self.late = (self.corner, self.k, self.size), None
            self.language = language
            self.image, self.read, self.cursor, self.reads = now, now, cursor, self.reads + 1
            return self

    def outer(self, b):
        """From the picture to the screen."""
        return tuple(round(v * self.k + self.corner[i % 2]) for i, v in enumerate(b))

    @staticmethod
    def part(image, box, more=0):
        return image[max(0, box[1] - more):max(0, box[3] + more), max(0, box[0] - more):max(0, box[2] + more)]

    def free(self, taken):
        """The things that no readable control covers: a page can have real buttons over what it paints."""
        return {i: r for i, r in self.rows.items() if not any(holds(t, middle(r["at"])) for t in taken)}

    # ---- for the brain ----------------------------------------------------
    def told(self, rows):
        """A brain without eyes got these: a number has to look as it did then, or what was said about it is about another icon."""
        self.meant = {i: self.part(self.read, r["box"]) for i, r in rows.items()}

    def whole(self, rows):
        """A place is about to be named in the picture as it is, by somebody who sees the screen itself: all of it stands where it stands now."""
        self.told(rows)
        self.given, self.sent, self.stood = self.read, 1.0, {i: r["box"] for i, r in rows.items()}

    def drawn(self, rows):
        """The picture for a brain that sees, with a number beside everything that words do not tell apart. Base64."""
        self.given = given = self.read
        high, wide = given.shape[:2]
        self.sent = f = min(1.0, 1400 / max(high, wide), (1.3e6 / (high * wide)) ** .5)
        self.meant, self.stood = {i: self.part(given, r["box"]) for i, r in rows.items()}, {i: r["box"] for i, r in rows.items()}
        page = cv2.resize(given, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f < 1 else given.copy()
        names = Counter(r["label"] for r in rows.values())
        small = {i: tuple(round(v * f) for v in r["box"]) for i, r in rows.items()}
        put_numbers(page, {i: small[i] for i, r in rows.items() if not r["label"] or names[r["label"]] > 1},
                    [b for i, r in rows.items() if (b := small[i]) and (b[2] - b[0]) * (b[3] - b[1]) < 4000 and (r["label"] or r["value"] or r["role"] in ("Icon", "CheckBox"))])         # of something large, only what is written in it counts
        return base64.b64encode(cv2.imencode(".png", page)[1]).decode()

    def still(self, row):
        """Is it what the brain saw under this number? One with words has lost its number if it says something else now. An icon keeps it by its place alone, so it has to look the same."""
        if row["id"] not in self.meant or row["label"]:
            return row["id"] in self.meant
        was, now = self.meant[row["id"]], self.part(self.read, row["box"])
        high, wide = (min(a, b) for a, b in zip(was.shape[:2], now.shape[:2]))
        return max(abs(a - b) for a, b in zip(was.shape, now.shape)) <= 3 and differ(was[:high, :wide], now[:high, :wide]).mean() <= .12

    def spot(self, step, rows, eyes=None):
        """What "point" means: a number, a place in the picture that was sent, or only words, which need the pointing model."""
        said, n, at, told = " ".join(str(step.get("target") or "").split()), step.get("id"), step.get("at"), False
        if not said:
            raise ValueError("say in words what it is that you point at")
        if n is not None:
            if n not in rows:
                raise ValueError(f"there is nothing with the number {n} in the picture any more")
            if n in self.meant and not self.still(rows[n]):
                raise ValueError(f"number {n} looks different by now; look again")
            return dict(rows[n], called=said)
        if at is None and eyes is not None:
            at = eyes.find(said, self.read)     # nothing where that model is not installed
            if at is None:
                fits = [r for r in rows.values() if loose(said) and loose(r["label"]) == loose(said)]
                if len(fits) == 1:              # these very words stand there, once
                    return dict(fits[0], called=said)
                raise ValueError(f"nothing on screen matches {json.dumps(said)}; give its number, or its place in the picture")
        elif at is not None:
            told = True
            if not (isinstance(at, (list, tuple)) and len(at) == 2):
                raise ValueError('the place is two numbers, "at":[x,y]')
            at, was = [float(v) / self.sent for v in at], self.given
            if not np.isfinite(at).all():
                raise ValueError("that place is outside the picture")
            e = tuple(round(v + d) for d in (-8, 8) for v in at)
            if was is None:
                raise ValueError("you have no picture of that part, so give a number")
            if was.shape != self.read.shape or self.part(differ(was, self.read), e).any():
                raise ValueError("the picture has changed there since; look again")
        if at is None or not (0 <= at[0] < self.read.shape[1] and 0 <= at[1] < self.read.shape[0]):
            raise ValueError("that place is outside the picture")
        far = lambda r: max(r["box"][0] - at[0], at[0] - r["box"][2], r["box"][1] - at[1], at[1] - r["box"][3], 0)
        room = lambda r: (r["box"][2] - r["box"][0]) * (r["box"][3] - r["box"][1])
        hit = min((r for r in rows.values() if not far(r)), key=room, default=None)
        # A little beside a small icon still means the icon, but not from inside another thing, only from inside one that it lies in.
        near = sorted((r for r in rows.values() if 0 < far(r) < 5 * self.size and (hit is None or inside(r["box"], hit["box"]))), key=far)
        if len(near) > 1 and far(near[1]) - far(near[0]) < 1.5 * max(self.size, 1 / self.sent):
            raise ValueError(f"that place is between {near[0]['id']} and {near[1]['id']}; give the number of the one you mean, or a place in the middle of it")
        hit = near[0] if near else hit
        if hit:
            # In a list that moved by a line, another "Edit" stands at that place and looks the same. Its number says that it came from elsewhere
            if told and (not self.still(hit) or max(abs(a - b) for a, b in zip(middle(hit["box"]), middle(self.stood[hit["id"]]))) > 5 * self.size):
                raise ValueError("the picture has changed there since; look again")
            return dict(hit, called=said)
        e = 12 * self.size
        box = tuple(round(v) for v in (at[0] - e, at[1] - e, at[0] + e, at[1] + e))
        return dict(id=None, role="Place", label="", value="", at=self.outer(box), seen=True, enabled=True, box=box, look=0, read=self.reads, called=said)

    # ---- hands ------------------------------------------------------------
    def scene(self, step, window):
        """What a yes covers: the thing itself, how it looks, and all the words around it. Numbers may run on."""
        row = window.painted.get(step.get("id"))
        if row is None and step.get("id") is not None:
            raise ValueError("what was there has changed since; look again")
        spot = [row["role"], row["label"], row["look"]] if row else self.part(self.read, self.spot(step, window.painted)["box"]).tobytes()
        return spot, getattr(window, "url", ""), [(r["label"], r["value"]) for r in getattr(window, "body", ()) if r["role"] == "Edit"], self.around(window)

    @staticmethod
    def around(window):
        """All the painted words, without what is likely to run on by itself."""
        return sorted(x for r in window.painted.values() if len(x := re.sub(r"[\W\d]+", "", r["label"] + r["value"])) > 2)

    def about(self, row):
        """The boxes that tell which one it is, if there are more like it: its line, and what is right above and below. "Edit" looks the same when a list has moved by a line."""
        role, label, b, e = row["role"], row["label"], row["box"], round(40 * self.size)
        if row["id"] is None or not any(r["id"] != row["id"] and (r["role"], r["label"]) == (role, label) and (label or np.array_equal(self.part(self.read, r["box"]), self.part(self.read, b))) for r in self.rows.values()):
            return []
        return [(b[0] - e, b[1] - e, b[2] + e, b[3] + e)] + [r["box"] for r in self.rows.values() if b[1] - 6 * self.size < middle(r["box"])[1] < b[3] + 6 * self.size]

    def unchanged(self, window):
        """Without a labeled row, recheck the entire frame and its geometry after highlighting."""
        with self.lock:
            try:
                now = self.shot(window)
            except OSError:
                return False
            return (self.place == (self.corner, self.k, self.size)
                    and self.given is self.read and np.array_equal(now, self.read))

    def ready(self, window, row=None):
        """Right before a step: is the thing still there, and what moves by itself? Gives the thing, and (picture, mask of what moves)."""
        now = self.shot(window)
        new = differ(self.read, now) if row and now.shape == self.read.shape and row["read"] == self.reads else None
        other = 1.0 if new is None else self.part(new, row["box"]).mean()
        if row and (other > .005 or any(self.part(new, b).any() for b in self.about(row))):
            was = self.part(self.read, row["box"])
            window.look()
            row = window.painted.get(row["id"])
            if row and not row["label"]:        # words are read again; a thing without any has to look the same, also where it is now
                here = self.part(self.read, row["box"])
                other = differ(was, here).mean() if was.shape == here.shape else other
            if row is None or not row["label"] and other > .12:
                raise ValueError("what was there has changed since; look again")
            now = self.shot(window)
        time.sleep(.02)
        more = self.shot(window)
        if more.shape != now.shape:
            raise ValueError("the window is changing its size; look again")
        mask, self.once = self.spread(differ(now, more)), None
        if self.image is not None and self.image.shape == now.shape:
            new = differ(self.image, now)
            since, (known, at) = self.spread(new), self.late or (None, 0)
            if known is not None and known.shape == mask.shape and time.perf_counter() - at < 3:
                # The last press was a moment ago. What came of it late does not move by itself, and may well change again now. What moved before is somewhere near
                mask = mask | known
                _, parts = cv2.connectedComponents(since.astype(np.uint8))
                mask |= since & np.isin(parts, np.unique(parts[mask]))
                self.once = new & ~mask, self.image
            elif (mask | since).mean() <= .5 or mask.mean() > .5:       # else nearly all of it is new, and it rests: that was one change
                mask = mask | since
        return row, (more, mask)

    def press(self, window, row, text=None, send=None):
        """In the background, like every other press. text: write it there afterwards. send: by which way, see deaf.py."""
        send = send or (lambda window, tool, **args: window.hands.call(tool, **args))
        start, r = time.perf_counter(), dict(ok=True, text="")
        x, y = middle(self.outer(row["box"]))
        still = text is not None and getattr(window, "fox", False) and window.near((x, y, x, y))
        if hasattr(window, "tap"):
            window.tap(round(x), round(y))
        else:
            corner = self.window_corner
            r = send(window, "click", target=dict(kind="window", **window.at), x=round(x - corner[0]), y=round(y - corner[1]))
        if r["ok"] and text is not None:
            time.sleep(.08)
            if still and not still():               # the press can be lost, and it would go into what he is writing
                r = dict(ok=False, text="that did not take the cursor, so nothing was typed")
            elif hasattr(window, "tap"):
                window.write(str(text), False, **dict(still=still) if still else {})
            else:
                r = send(window, "type_text", **window.at, text=str(text))
        return dict(ok=r["ok"], text=r["text"], ms=round(1000 * (time.perf_counter() - start), 1))

    def spread(self, mask):
        """A little around it as well: what moves is somewhere else a moment later."""
        return cv2.dilate(mask.astype(np.uint8), np.ones((round(24 * self.size) | 1,) * 2, np.uint8)) > 0

    def after(self, window, before, box=None, wait=1.2):
        """Wait for the picture to change because of what was just done, apart from what moves by itself: "here", "elsewhere", or nothing."""
        before, mask = before
        if mask.mean() > .5:                    # a game or a video: there is no telling
            time.sleep(.15)
            self.late = None
            return "elsewhere"
        last, since, drift, end, still, self.late = before, None, None, time.perf_counter() + wait, not mask.any(), (mask, time.perf_counter())
        once, was = self.once or (None, None)
        while time.perf_counter() < end + bool(since):
            time.sleep(.03)
            try:
                now = self.shot(window)
            except OSError:
                hwnd = w.HWND(window.at["window_id"])
                if not u.IsWindow(hwnd) or not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
                    return "elsewhere"          # it closed, or put itself away
                continue
            self.image = now
            if now.shape != before.shape:
                return "elsewhere"
            new, moves, t = differ(before, now) & ~mask, differ(last, now) & ~mask, time.perf_counter()
            if once is not None and once.shape == mask.shape:
                new &= ~once | differ(was, now)         # back to how it was: a cursor that blinks
            last = now
            if since is None:
                if new.sum() >= 14:
                    since, drift = t, np.zeros_like(mask)
                continue
            if moves.any():
                drift |= moves
                if t - since < .4:
                    continue
                if still:                       # nothing moved before, and this goes on and on: it waits for something, or plays
                    return "here" if box and self.part(drift, box, round(6 * self.size)).any() else "elsewhere"
                mask = mask | self.spread(drift)
                self.late = mask, time.perf_counter()        # it never came to rest, so what still moves was not the answer
                new, since = new & ~mask, None
            if new.sum() >= 14:
                return "here" if box and self.part(new, box, round(6 * self.size)).any() else "elsewhere"
            since = None
        return "elsewhere" if since else ""
