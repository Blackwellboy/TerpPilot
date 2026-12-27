"""Windows and pages that paint themselves: Google Docs, Figma, games, remote desktops, many older tools. Windows can tell nothing about what is in them.

So their picture is read instead, without any model: Windows' own text recognition finds the words, OpenCV finds buttons, boxes and icons. Each thing gets
a number that stays with it from one look to the next. A brain that sees gets the picture as well, with the numbers beside everything that has no
words, and may also name a place in it. One that cannot see gets the words and boxes only. A press goes to the window in the background, and
the picture has to change after it: outside of what moves by itself anyway, or the step counts as failed.
"""
import base64
import contextlib
import ctypes as c
import itertools
import json
import re
import threading
import time

import cv2
import numpy as np

import native
import tk
from native import u, w

LOOSE = str.maketrans("0|!ı", "olll")
# What a thing without words may do is only known from what the brain calls it, so more ways to say it count.
RISKY = re.compile(r"\b(?:delet|remov|eras|discard|clear|empt|reset|send|submit|post|publish|share|repl(?:y|ies)|pay|buy|purchas|check ?out|order|transfer|withdraw|sell|trad|"
                   r"log ?out|sign(?:s|ing)? ?out|uninstall|install|allow|approv|accept|confirm|grant|trash|bin\b|garbage|dustbin|waste|recycl|paper ?(?:plane|airplane)|shut|restart|overwrit)", re.I)


def loose(text):
    """Words as text recognition may have got them: 0 for O, 1 for l, and spaces anywhere."""
    return re.sub(r"[\W_]+", "", str(text).casefold().translate(LOOSE).replace("1", "l"))


def capture(window):
    """The window as it looks, also behind others, as (picture, where its corner is on the screen, screen pixels to one of its own, size of the text)."""
    hwnd, k = window.at["window_id"], 1.0
    x, y = w.UINT(), w.UINT()
    c.windll.shcore.GetDpiForMonitor(w.HMONITOR(u.MonitorFromWindow(hwnd, 2)), 0, c.byref(x), c.byref(y))
    size = (x.value or 96) / 96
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
        image, box, stretch = cv2.imdecode(np.frombuffer(base64.b64decode(r["image"]), np.uint8), 1), w.RECT(), native.stretch(hwnd)
        c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(hwnd), 9, c.byref(box), c.sizeof(box))
        corner = box.left, box.top
        if stretch > 1.01:                      # an app that ignores display scaling is captured small, in the top left corner
            high, wide = (round(v / stretch) for v in image.shape[:2])
            rest = image[:, wide + 4:]
            if rest.size and (rest == rest[0, 0]).all():
                image, k, size = image[:high, :wide], stretch, 1.0
    return image, corner, k, size


def strongest(image):
    """The strongest of the three colours, pixel by pixel. numpy's own max takes ten times as long."""
    blue, green, red = cv2.split(image)
    return cv2.max(cv2.max(blue, green), red)


# ---- what is in a picture ---------------------------------------------------
def pieces(lines):
    """Lines of words, cut where a wide gap shows that they do not belong together: "File   Edit   View" is three things."""
    out = []
    for line in lines:
        now = []
        for word in line:
            if now and word[1] - now[-1][1] - now[-1][3] > 1.05 * max(word[4], now[-1][4]):
                out.append(now)
                now = []
            now.append(word)
        out.append(now)
    around = lambda ws: (min(a[1] for a in ws), min(a[2] for a in ws), max(a[1] + a[3] for a in ws), max(a[2] + a[4] for a in ws))
    return [(" ".join(a[0] for a in ws), tuple(round(v) for v in around(ws))) for ws in out if ws]


inside = lambda a, b, slack=0: a[0] >= b[0] - slack and a[1] >= b[1] - slack and a[2] <= b[2] + slack and a[3] <= b[3] + slack
cross = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
roomy = lambda b, s: (b[0] + 5 * s, b[1] + 2.5 * s, b[2] - 5 * s, b[3] - 2.5 * s)
middle = lambda b: ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
holds = lambda b, p: b[0] <= p[0] < b[2] and b[1] <= p[1] < b[3]


def things(image, words, s, sure=()):
    """What there is to press: [(role, label, value, box)], in reading order. words: pieces(). s: how large the display makes everything. sure: boxes that are known."""
    high, wide = image.shape[:2]
    edge = strongest(cv2.morphologyEx(image, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)))
    out, used, boxes, filled = [], set(), [], []
    # Boxes are flat areas with an edge all around; what is written in them is a hole.
    for shape in cv2.findContours((edge <= 14).astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, bw, bh = cv2.boundingRect(shape)
        if 9 * s <= bh <= 72 * s and 9 * s <= bw <= .92 * wide and cv2.contourArea(shape) > .74 * (bw - 1) * (bh - 1):
            b = x - 1, y - 1, x + bw + 1, y + bh + 1
            if not any(cross(t, b) and not inside(t, roomy(b, s)) for _, t in words):      # not the outline of a word itself, or of a part of one
                boxes.append(b)
    boxes += [b for b in sure if 9 * s <= b[3] - b[1] <= 48 * s]            # with letters right at the edge, no outline is found
    boxes.sort(key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
    outer = []
    for b in boxes:                             # an outline has an inside and an outside: one box
        if not any(inside(o, b, 1) and b[2] - b[0] - o[2] + o[0] < 12 * s and b[3] - b[1] - o[3] + o[1] < 12 * s for o in outer):
            outer.append(b)
    ink = (edge > 40).astype(np.uint8)
    for _, b in words:
        cv2.rectangle(ink, (b[0] - 3, b[1] - 3), (b[2] + 2, b[3] + 2), 0, -1)
    for b in outer:
        if max(b[2] - b[0], b[3] - b[1]) > 48 * s:
            cv2.rectangle(ink, b[:2], b[2:], 0, max(3, round(3 * s)))
    n, _, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(ink, np.ones((max(3, round(3 * s)),) * 2, np.uint8)))
    icons = []
    for x, y, iw, ih, area in sorted(stats[1:n].tolist(), key=lambda v: -v[2] * v[3]):
        i = x, y, x + iw, y + ih
        if 9 * s <= max(iw, ih) <= 60 * s and min(iw, ih) >= 5 * s and max(iw, ih) < 3 * min(iw, ih) and .15 * iw * ih < area and not any(inside(i, o, 2) for o in icons):
            icons.append(i)

    def beside(b, right=False):
        """The words that belong to a box without any: after a tick box, before or above a field."""
        x0, y0, x1, y1 = b
        free = [t for t in words if t not in filled]            # what he wrote in one box is not the name of the next
        level = [t for t in free if t[1][1] < y1 and t[1][3] > y0]
        near = ([(t[1][0] - x1, t[0]) for t in level if 0 <= t[1][0] - x1 < 16 * s] if right else
                [(x0 - t[1][2], t[0]) for t in level if 0 <= x0 - t[1][2] < 60 * s] or
                [(y0 - t[1][3], t[0]) for t in free if 0 <= y0 - t[1][3] < 22 * s and t[1][0] < x0 + (x1 - x0) / 2 and t[1][2] > x0])
        return min(near)[1] if near else ""

    for b in outer:
        bw, bh, had = b[2] - b[0], b[3] - b[1], [i for i, t in enumerate(words) if i not in used and inside(t[1], b, 2)]
        fill = np.median(image[b[1] + 3:b[3] - 3:3, b[0] + 3:b[2] - 3:3].reshape(-1, 3), axis=0)
        outlined = any(np.abs(fill - np.median(np.concatenate([image[max(0, b[1] - far), max(0, b[0]):b[2]], image[min(high - 1, b[3] + far - 1), max(0, b[0]):b[2]]]), axis=0)).max() < 12
                       for far in (4, round(4 + 3 * s))) or fill.min() > 247 and any(inside(b, o, 4) and inside(o, b, 4) for o in sure)      # the line is thicker around the box with the cursor
        if had and len({round(words[i][1][1] / (12 * s)) for i in had}) < 3:
            text, left = " ".join(words[i][0] for i in had), min(words[i][1][0] for i in had) - b[0]
            right = b[2] - max(words[i][1][2] for i in had)
            if outlined and left < .2 * bw and right > 2.5 * left + 10 * s:
                filled += [words[i] for i in had]
                out.append(("Edit", beside(b), text, b))        # words at the left end of an outline: a box that has something in it
            elif len(had) == 1 or bw < 260 * s:
                out.append(("Button", text, "", b))
            else:
                continue                        # a bar with several things in it
            used.update(had)
        elif had:
            continue
        elif max(bw, bh) <= 26 * s and bw < 1.4 * bh and bh < 1.4 * bw and beside(b, True):
            out.append(("CheckBox", beside(b, True), "", b))
        elif outlined and not any(inside(i, b, 2) for i in icons) and bw > 2.2 * bh and bw > 50 * s:
            out.append(("Edit", beside(b), "", b))
        else:
            continue
        icons = [i for i in icons if not inside(i, b, round(4 * s))]
    out += [("Text", t, "", b) for i, (t, b) in enumerate(words) if i not in used]
    out += [("Icon", "", "", i) for i in icons[:60]]
    out.sort(key=lambda t: middle(t[3])[1])     # row by row, and from left to right in each
    rows, last = [], None
    for t in out:
        if last is None or middle(t[3])[1] - last > 11 * s:
            rows, last = rows + [[]], middle(t[3])[1]
        rows[-1].append(t)
    return [t for r in rows for t in sorted(r, key=lambda t: t[3][0])]


def differ(a, b):
    """Where two pictures of the same place are different."""
    return strongest(cv2.absdiff(a, b)) > 24


def lines_in(image, reader, size):
    """What is written there: lines of (text, x, y, w, h). size: how much larger Windows shows everything on that screen.
    Small letters are read better in a larger picture. But at some sizes of a window Windows then loses half the page, so it reads the plain one as well, at the same time, for what is missing."""
    def get(big, how=cv2.INTER_CUBIC, edge=0):
        page = cv2.resize(image, None, fx=big, fy=big, interpolation=how) if big > 1 else image
        page = cv2.copyMakeBorder(page, edge, edge, edge, edge, cv2.BORDER_REPLICATE) if edge else page
        return [[(t, (x - edge) / big, (y - edge) / big, w / big, h / big) for t, x, y, w, h in line] for line in reader.words(cv2.imencode(".bmp", page)[1].tobytes())]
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
    had = [t for line in lines for t in line]
    same = lambda t, line: any(x - 3 < t[1] + t[3] / 2 < x + w + 3 and y - 3 < t[2] + t[4] / 2 < y + h + 3 for _, x, y, w, h in line)
    lost = [(line, left) for line in plain if (left := [t for t in line if not same(t, had)])]
    def gap(line, left):
        """How far apart the two are, in heights of their letters. Words of one label have about a third of one between them, two buttons more."""
        return min((max(a[1] - b[1] - b[3], b[1] - a[1] - a[3], 0) / min(a[4], b[4]) for a in line for b in left if min(a[2] + a[4], b[2] + b[4]) - max(a[2], b[2]) > .5 * min(a[4], b[4])), default=99)
    for line, left in lost:                     # back to the words it stood in one line with, or right beside. Without any it is a line of its own: the button next to it is another one
        if beside := [x for x in lines if any(same(t, x) for t in line)] or [x for x in lines if gap(x, left) < .6]:
            min(beside, key=lambda x: gap(x, left)).extend(left)
        else:
            lines.append(left)
    return [sorted(line, key=lambda t: t[1]) for line in lines]


class Sight:
    """What is known about one window from its pictures: the last one, what is in it, and which number each thing has."""
    windows, count = {}, itertools.count(1)     # numbers are never used twice, so an old one can only miss

    def __init__(self):
        self.image = self.read = self.given = None      # the last picture, the one that was read, and the one the brain got
        self.rows, self.words, self.lock, self.sent = {}, "", threading.RLock(), 1.0
        self.reads = 0                          # how many different pictures were read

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
        if min(image.shape[:2]) < 8 or image[::8, ::8].min() == image[::8, ::8].max():
            raise OSError("Windows gives no picture of it right now")
        self.corner = x, y
        return np.ascontiguousarray(image)

    def look(self, window, reader):
        """Read the window's picture, unless it is still the same one."""
        with self.lock:
            place = getattr(self, "corner", None)
            now = self.shot(window)
            if self.read is not None and place == self.corner and now.shape == self.read.shape and np.array_equal(now, self.read):
                self.image = now
                return self
            try:
                lines = lines_in(now, reader, self.size)
            except (ImportError, RuntimeError):         # no text recognition for his language: boxes, icons and the picture are left
                lines = []
            old, had = self.rows, self.read
            self.words = "\n".join(" ".join(t[0] for t in line) for line in lines)
            self.rows, left, near = {}, dict(old), 14 * self.size * self.k
            other = differ(had, now) if left and had is not None and had.shape == now.shape else None          # once for all things: on a wide screen it takes 14 ms
            for role, label, value, box in things(now, pieces(lines), self.size, [tuple(round((v - self.corner[i % 2]) / self.k) for i, v in enumerate(b)) for b in tk.boxes(window.at["window_id"])]):
                at = self.outer(box)
                mid = middle(at)
                same = [i for i, r in left.items() if r["role"] == role and r["label"] == label]
                close = [i for i in same if abs(middle(left[i]["at"])[0] - mid[0]) < near and abs(middle(left[i]["at"])[1] - mid[1]) < near]
                n = close[0] if close else same[0] if len(same) == 1 and label else None       # it stayed, or the only one of that name moved
                row = dict(id=n, role=role, label=label, value=value, at=at, seen=True, enabled=True, is_password=False, focused=False, selected=None, web=True, hint="", plain=False, look=0, box=box, read=self.reads + 1)
                if n is None:
                    row["id"] = n = window.number(next(self.count))
                else:
                    was = left.pop(n)
                    same = other is not None and was["box"] == box and not self.part(other, box).any()
                    row["look"] = was["look"] + (not same)
                self.rows[n] = row
            self.image, self.read, self.reads = now, now, self.reads + 1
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
    def drawn(self, rows):
        """The picture for a brain that sees, with a number beside everything that words do not tell apart. Base64."""
        self.given, (high, wide) = self.read, self.read.shape[:2]
        self.sent = f = min(1.0, 1400 / max(high, wide), (1.3e6 / (high * wide)) ** .5)
        page = cv2.resize(self.read, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f < 1 else self.read.copy()
        names = [r["label"] for r in rows.values()]
        for i, r in rows.items():
            if r["label"] and names.count(r["label"]) == 1:
                continue
            x0, y0, x1, y1 = (round(v * f) for v in r["box"])
            cv2.rectangle(page, (x0 - 1, y0 - 1), (x1, y1), (255, 0, 200), 1)
            (tw, th), _ = cv2.getTextSize(str(i), cv2.FONT_HERSHEY_SIMPLEX, .4, 1)
            tx, ty = min(max(0, x0 - 1), page.shape[1] - tw - 3), y0 - 2 if y0 > th + 5 else y1 + th + 4
            cv2.rectangle(page, (tx, ty - th - 3), (tx + tw + 2, ty + 1), (255, 0, 200), -1)
            cv2.putText(page, str(i), (tx + 1, ty - 1), cv2.FONT_HERSHEY_SIMPLEX, .4, (255, 255, 255), 1, cv2.LINE_AA)
        return base64.b64encode(cv2.imencode(".png", page)[1]).decode()

    def spot(self, step, rows, eyes=None):
        """What "point" means: a number, a place in the picture that was sent, or only words, which need the pointing model."""
        said, n, at = " ".join(str(step.get("target") or "").split()), step.get("id"), step.get("at")
        if not said:
            raise ValueError("say in words what it is that you point at")
        if n is not None:
            if n not in rows:
                raise ValueError(f"there is nothing with the number {n} in the picture any more")
            return dict(rows[n], called=said)
        if at is None and eyes is not None:
            at = eyes.find(said, self.read)     # nothing where that model is not installed
            if at is None:
                raise ValueError(f"nothing on screen matches {json.dumps(said)}; give its number, or its place in the picture")
        elif at is not None:
            if not (isinstance(at, (list, tuple)) and len(at) == 2):
                raise ValueError('the place is two numbers, "at":[x,y]')
            at, was = [float(v) / self.sent for v in at], self.given
            e = tuple(round(v + d) for d in (-8, 8) for v in at)
            if was is None:
                raise ValueError("you have no picture of that part, so give a number")
            if was.shape != self.read.shape or self.part(differ(was, self.read), e).any():
                raise ValueError("the picture has changed there since; look again")
        if at is None or not (0 <= at[0] < self.read.shape[1] and 0 <= at[1] < self.read.shape[0]):
            raise ValueError("that place is outside the picture")
        near = lambda r: max(r["box"][0] - at[0], at[0] - r["box"][2], r["box"][1] - at[1], at[1] - r["box"][3])
        hit = min((r for r in rows.values() if near(r) < 5 * self.size), key=lambda r: (r["box"][2] - r["box"][0]) * (r["box"][3] - r["box"][1]), default=None)
        if hit:                                 # a little beside a small icon still means the icon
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

    def ready(self, window, row=None):
        """Right before a step: is the thing still there, and what moves by itself? Gives the thing, and (picture, mask of what moves)."""
        now = self.shot(window)
        other = self.part(differ(self.read, now), row["box"]).mean() if row and now.shape == self.read.shape and row["read"] == self.reads else 1.0
        if row and other > .005:
            window.look()
            row = window.painted.get(row["id"])
            if row is None or not row["label"] and other > .12:     # words are read again; a thing without any has to look the same
                raise ValueError("what was there has changed since; look again")
            now = self.shot(window)
        time.sleep(.02)
        more = self.shot(window)
        if more.shape != now.shape:
            raise ValueError("the window is changing its size; look again")
        moves = differ(now, more)
        if self.image is not None and self.image.shape == now.shape:
            moves |= differ(self.image, now)
        return row, (more, self.spread(moves))

    def press(self, window, row, text=None):
        """In the background, like every other press. text: write it there afterwards."""
        start, r = time.perf_counter(), dict(ok=True, text="")
        x, y = middle(self.outer(row["box"]))
        if hasattr(window, "tap"):
            window.tap(round(x), round(y))
        else:
            corner = self.window_corner
            r = window.hands.call("click", target=dict(kind="window", **window.at), x=round(x - corner[0]), y=round(y - corner[1]))
        if r["ok"] and text is not None:
            time.sleep(.08)
            if hasattr(window, "tap"):
                window.write(str(text), False)
            else:
                r = window.hands.call("type_text", **window.at, text=str(text))
        return dict(ok=r["ok"], text=r["text"], ms=round(1000 * (time.perf_counter() - start), 1))

    def spread(self, mask):
        """A little around it as well: what moves is somewhere else a moment later."""
        return cv2.dilate(mask.astype(np.uint8), np.ones((round(24 * self.size) | 1,) * 2, np.uint8)) > 0

    def after(self, window, before, box=None, wait=1.2):
        """Wait for the picture to change because of what was just done, apart from what moves by itself: "here", "elsewhere", or nothing."""
        before, mask = before
        if mask.mean() > .5:                    # a game or a video: there is no telling
            time.sleep(.15)
            return "elsewhere"
        last, since, drift, end = before, None, None, time.perf_counter() + wait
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
            last = now
            if since is None:
                if new.sum() >= 14:
                    since, drift = t, np.zeros_like(mask)
                continue
            if moves.any():
                drift |= moves
                if t - since < .4:
                    continue
                mask = mask | self.spread(drift)        # it never came to rest, so what still moves was not the answer
                new, since = new & ~mask, None
            if new.sum() >= 14:
                return "here" if box and self.part(new, box, round(6 * self.size)).any() else "elsewhere"
            since = None
        return "elsewhere" if since else ""
