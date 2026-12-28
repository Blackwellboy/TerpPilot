"""Reads the words in a picture of a window, on this PC, with tesseract.

Tesseract is made for pages of a book. Windows are dark, light and coloured at once, with boxes around their words, so the lines of text are found here,
each is made black on white, and tesseract only gets one line at a time. Several are read at once, and a line that looks as it did before is not read again.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import hashlib
import locale
import os
import queue
import shutil
import subprocess
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from typing import NamedTuple

import numpy as np

EDGE = 26                       # how much brighter or darker the next pixel has to be to count as the edge of something


class Word(NamedTuple):
    text: str
    x: int
    y: int
    w: int
    h: int


# ---- tesseract ----

class Missing(Exception):
    """There is no text recognition on this PC."""


_NAMES = ("libtesseract.so.5", "libtesseract.so.4", "libtesseract.so.5.5", "libtesseract.so.5.4", "libtesseract.so.5.3")
_lib = None
_loading = threading.Lock()


def library():
    global _lib
    with _loading:
        if _lib is not None:
            return _lib
        for name in (*_NAMES, ctypes.util.find_library("tesseract")):
            if not name:
                continue
            try:
                lib = ctypes.CDLL(name)
            except OSError:
                continue
            p, i, s = ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p
            try:
                for f, back, takes in (("Create", p, []), ("Delete", None, [p]), ("Init2", i, [p, s, s, i]), ("SetPageSegMode", None, [p, i]), ("SetVariable", i, [p, s, s]), ("SetSourceResolution", None, [p, i]),
                                       ("SetImage", None, [p, s, i, i, i, i]), ("Recognize", i, [p, p]), ("GetIterator", p, [p]), ("Clear", None, [p])):
                    g = getattr(lib, "TessBaseAPI" + f)
                    g.restype, g.argtypes = back, takes
                for f, back, takes in (("ResultIteratorDelete", None, [p]), ("ResultIteratorNext", i, [p, i]), ("ResultIteratorGetUTF8Text", p, [p, i]), ("ResultIteratorConfidence", ctypes.c_float, [p, i]),
                                       ("ResultIteratorGetPageIterator", p, [p]), ("PageIteratorBoundingBox", i, [p, i] + [ctypes.POINTER(i)] * 4), ("DeleteText", None, [p])):
                    g = getattr(lib, "Tess" + f)
                    g.restype, g.argtypes = back, takes
            except AttributeError:
                continue
            _lib = lib
            return lib
    raise Missing("tesseract is not installed, so I can't read words in pictures")


def tongue() -> str:
    """The language to read: the user's own if it is installed, and English."""
    three = dict(de="deu", fr="fra", es="spa", it="ita", pt="por", nl="nld", pl="pol", sv="swe", da="dan", nb="nor", nn="nor", fi="fin", cs="ces", ru="rus", uk="ukr", tr="tur", el="ell", hu="hun", ro="ron", ja="jpn", ko="kor", ar="ara", he="heb", hi="hin", vi="vie", bg="bul", hr="hrv", sk="slk", sl="slv", ca="cat")
    said = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or locale.getlocale()[0] or ""
    language, *tags = said.lower().split(".")[0].split("@")[0].replace("-", "_").split("_")
    have = installed()
    if language == "zh":
        traditional = "hant" in tags or "hans" not in tags and any(t in ("tw", "hk", "mo") for t in tags)
        order = ("chi_tra", "chi_sim") if traditional else ("chi_sim", "chi_tra")
        want = next((name for name in order if name in have), None)
    else:
        want = three.get(language)
    if want in have:
        return want + "+eng" if want in ("rus", "ukr", "bul", "ell", "ara", "heb", "hin", "jpn", "kor", "chi_sim", "chi_tra") and "eng" in have else want       # those with other letters
    return "eng" if "eng" in have or not have else sorted(have)[0]


def installed() -> set[str]:
    try:
        out = subprocess.run([shutil.which("tesseract") or "tesseract", "--list-langs"], capture_output=True, text=True, timeout=5)
        return {x.strip() for x in (out.stdout + "\n" + out.stderr).splitlines()[1:] if x.strip() and " " not in x.strip()} - {"osd", "equ"}
    except (OSError, subprocess.SubprocessError):
        return set()


class Engine:
    """One reader. It reads one line at a time and belongs to one thread at a time."""

    def __init__(self, lang: str):
        self.lib = library()
        self.at = self.lib.TessBaseAPICreate()
        if self.lib.TessBaseAPIInit2(self.at, None, lang.encode(), 1):          # 1: only the newer way to read, which is all that the distributions ship
            self.lib.TessBaseAPIDelete(self.at)
            raise Missing(f"tesseract has no language data for {lang}")
        self.lib.TessBaseAPISetVariable(self.at, b"debug_file", b"/dev/null")

    def line(self, page: np.ndarray, mode: int = 7) -> list[tuple[str, float, int, int, int, int]]:
        """Black on white, one line: its words with how sure it is (0 to 100), left, top, right, bottom."""
        L, (h, w) = self.lib, page.shape
        L.TessBaseAPISetPageSegMode(self.at, mode)
        data = page.tobytes()
        L.TessBaseAPISetImage(self.at, data, w, h, 1, w)
        L.TessBaseAPISetSourceResolution(self.at, 200)
        out = []
        if L.TessBaseAPIRecognize(self.at, None) == 0 and (it := L.TessBaseAPIGetIterator(self.at)):
            inner, box = L.TessResultIteratorGetPageIterator(it), [ctypes.c_int() for _ in range(4)]
            while True:
                t = L.TessResultIteratorGetUTF8Text(it, 3)
                if t:
                    text = ctypes.string_at(t).decode("utf-8", "replace").strip()
                    L.TessDeleteText(t)
                    if text and L.TessPageIteratorBoundingBox(inner, 3, *map(ctypes.byref, box)):
                        out.append((text, L.TessResultIteratorConfidence(it, 3), *(v.value for v in box)))
                if not L.TessResultIteratorNext(it, 3):
                    break
            L.TessResultIteratorDelete(it)
        L.TessBaseAPIClear(self.at)
        return out


def _alone():
    """Tesseract splits each line over four threads, which is slower than one line on each. In this thread it may not."""
    for name in ("libgomp.so.1", "libomp.so.5", "libomp.so"):
        try:
            ctypes.CDLL(name).omp_set_max_active_levels(0)
            return
        except (OSError, AttributeError):
            continue


# ---- where the lines are ----

def _long(mask: np.ndarray, n: int, axis: int) -> np.ndarray:
    """What of the mask is part of a straight stretch of at least n."""
    m = mask if axis == 1 else mask.T
    pad = np.zeros((m.shape[0], m.shape[1] + 2), np.int8)
    pad[:, 1:-1] = m
    d = np.diff(pad, axis=1).ravel()
    start, end = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    keep = end - start >= n
    line = np.zeros(d.size, np.int8)
    line[start[keep]], line[end[keep]] = 1, -1
    out = np.cumsum(line, dtype=np.int8).view(bool).reshape(m.shape[0], -1)[:, :-1]
    return out if axis == 1 else out.T


def _blobs(mask: np.ndarray, gap: int) -> np.ndarray:
    """The connected things in it as rows of x0, y0, x1, y1, how many pixels. Along a row, gaps up to `gap` are bridged."""
    h, w = mask.shape
    pad = np.zeros((h, w + 2), np.int8)
    pad[:, 1:-1] = mask
    d = np.diff(pad, axis=1).ravel()
    a, b = np.flatnonzero(d == 1), np.flatnonzero(d == -1)          # each in one row of w + 1
    if not a.size:
        return np.zeros((0, 5), int)
    new = np.ones(a.size, bool)
    new[1:] = (a[1:] - b[:-1] > gap) | (a[1:] // (w + 1) != b[:-1] // (w + 1))
    first = np.flatnonzero(new)
    ink = np.add.reduceat(b - a, first)
    a, b = a[first], b[np.append(first[1:], new.size) - 1]
    y = a // (w + 1)
    # A run touches those of the next row that begin before its end and end after its start.
    lo, hi = np.searchsorted(b, a + w + 1, "left"), np.searchsorted(a, b + w + 1, "right")
    n = np.maximum(hi - lo, 0)
    up = np.repeat(np.arange(a.size), n)
    down = np.repeat(lo - np.append(0, np.cumsum(n)[:-1]), n) + np.arange(n.sum())
    name = np.arange(a.size)
    while up.size:                      # all of one thing get the lowest number in it
        l, r = name[up], name[down]
        far = l != r
        if not far.any():
            break
        up, down, l, r = up[far], down[far], l[far], r[far]
        np.minimum.at(name, np.maximum(l, r), np.minimum(l, r))
        while not np.array_equal(name, name[name]):
            name = name[name]
    order = np.argsort(name, kind="stable")
    cuts = np.flatnonzero(np.append(True, np.diff(name[order]) > 0))
    a, b, y, ink = (v[order] for v in (a % (w + 1), b % (w + 1), y, ink))
    return np.stack([np.minimum.reduceat(a, cuts), np.minimum.reduceat(y, cuts), np.maximum.reduceat(b, cuts), np.maximum.reduceat(y, cuts) + 1, np.add.reduceat(ink, cuts)], 1)


def edges(gray: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Where it changes going down (the lines that lie), and going across (the lines that stand)."""
    g = gray.astype(np.int16)
    lie, stand = np.zeros(gray.shape, bool), np.zeros(gray.shape, bool)
    np.greater(np.abs(g[1:] - g[:-1]), EDGE, out=lie[1:])
    np.greater(np.abs(g[:, 1:] - g[:, :-1]), EDGE, out=stand[:, 1:])
    return lie, stand


def lines_of(gray: np.ndarray, high: int = 46, *, chinese: bool = False) -> list[tuple[int, int, int, int]]:
    """Boxes around what looks like a line of text, up to `high` pixels tall. Words far apart are lines of their own."""
    lie, stand = edges(gray)
    flat, stand_ = _long(lie, high, 1), stand & ~_long(stand, high, 0)
    # The sides of a text box are lower than that, and its first letter can touch them. They go from one long line to another.
    ends = np.zeros((flat.shape[0] + 6, flat.shape[1]), bool)
    for d in range(5):
        ends[d + 1:d + 1 + flat.shape[0]] |= flat
    for x0, y0, x1, y1, _ in _blobs(_long(stand_, 12, 0), 0).tolist():
        if ends[y0 + 3, max(0, x0 - 2):x1 + 2].any() and ends[y1 + 2, max(0, x0 - 2):x1 + 2].any():
            stand_[y0:y1, x0:x1] = False
    mask = (lie & ~flat) | stand_
    b = _blobs(mask, 3)
    w, h = b[:, 2] - b[:, 0], b[:, 3] - b[:, 1]
    b = b[(h <= high * 1.3) & (h >= 2) & (w >= 2) & (b[:, 4] >= 5) & ~((h >= 15) & (h >= 6.5 * w))]           # the last one: a side of a box, thinner than any letter of that height
    def framed(x0, y0, x1, y1):             # a tick box or a tile, not a letter: a line on all four sides
        # A pair like 關閉 can have an almost continuous outline too.
        # Preserve dense strokes inside it, without keeping empty frames.
        if chinese and mask[y0 + 3:y1 - 3, x0 + 3:x1 - 3].mean() > .4:
            return False
        return (stand[y0:y1, x0:x0 + 3].any(1).mean() > .78 and stand[y0:y1, x1 - 3:x1].any(1).mean() > .78 and lie[y0:y0 + 3, x0:x1].any(0).mean() > .78 and lie[y1 - 3:y1, x0:x1].any(0).mean() > .78)
    b = b[[x1 - x0 < 11 or y1 - y0 < 11 or not framed(x0, y0, x1, y1) for x0, y0, x1, y1, _ in b.tolist()]] if len(b) else b
    big = b[:, 3] - b[:, 1] >= 6
    small, b = b[~big], b[big]                              # dots, commas and dashes go with the words beside them
    rows: list[list[int]] = []
    near: dict[int, list[int]] = {}
    for x0, y0, x1, y1, _ in b[np.argsort(b[:, 0], kind="stable")].tolist():
        best, least = None, 1e9
        for k in range(y0 // 32 - 1, y1 // 32 + 2):
            for i in near.get(k, ()):
                r = rows[i]
                hr, h = r[3] - r[1], y1 - y0
                both, apart = min(r[3], y1) - max(r[1], y0), x0 - r[2]
                if both >= .55 * min(hr, h) and h < 2.3 * r[4] and r[5] < 2.3 * h and apart <= 1.0 * max(hr, h, 9) and apart < least:
                    best, least = i, apart
        if best is None:
            best = len(rows)
            rows.append([x0, y0, x1, y1, y1 - y0, y1 - y0])        # and its lowest and its tallest letter
            near.setdefault((y0 + y1) // 64, []).append(best)
        else:
            r = rows[best]
            r[1:] = min(r[1], y0), max(r[2], x1), max(r[3], y1), min(r[4], y1 - y0), max(r[5], y1 - y0)
    if len(small) and rows:
        R = np.array(rows)[:, :4]
        O = R.copy()
        hr = O[:, 3] - O[:, 1]
        for x0, y0, x1, y1, _ in small.tolist():
            hit = np.flatnonzero((y0 >= O[:, 1] - .35 * hr) & (y1 <= O[:, 3] + .35 * hr) & (x0 <= O[:, 2] + .6 * hr) & (x1 >= O[:, 0] - .6 * hr) & (x1 - x0 < 2 * hr))
            if hit.size:
                i = hit[0]
                R[i, :2], R[i, 2:] = np.minimum(R[i, :2], (x0, y0)), np.maximum(R[i, 2:], (x1, y1))
        rows = R.tolist()
    rows = [r[:4] for r in rows]
    # Two pieces of one line that only met later.
    rows.sort(key=lambda r: (r[0], r[1]))
    out: list[list[int]] = []
    for r in rows:
        for o in out:
            if min(o[3], r[3]) - max(o[1], r[1]) > .6 * min(o[3] - o[1], r[3] - r[1]) and r[0] < o[2] and r[2] > o[0]:
                o[:] = [min(o[0], r[0]), min(o[1], r[1]), max(o[2], r[2]), max(o[3], r[3])]
                break
        else:
            out.append(r)
    return [tuple(r) for r in out if r[3] - r[1] >= 6 and r[2] - r[0] >= 3]


# ---- a line, made ready ----

def ready(gray: np.ndarray, box: tuple[int, int, int, int], tall: int = 32) -> tuple[np.ndarray, int, int, float, int] | None:
    """Black on white and as large as tesseract likes it: the picture, where its corner was, how much larger it is, and how often it is in there side by side."""
    from PIL import Image
    x0, y0, x1, y1 = box
    p = max(2, round((y1 - y0) * .16))
    a, b, c, d = max(0, y0 - p), min(gray.shape[0], y1 + p), max(0, x0 - 1), min(gray.shape[1], x1 + 1)          # a frame beside it would be read as a letter
    crop = gray[a:b, c:d]
    many = np.bincount(crop.ravel(), minlength=256)
    many = many + np.append(many[1:], 0) + np.append(0, many[:-1])
    ground = int(many.argmax())
    # Keep the stronger side of the background. The signed sum is the difference of the two totals.
    far = np.subtract(crop, ground, dtype=np.int16)
    if far.sum() <= 0:
        np.negative(far, out=far)
    np.maximum(far, 0, out=far)
    ink_values = far[far > 12]
    top = np.percentile(ink_values, 92) if ink_values.size > 4 else 0
    if top < 24:
        return None
    full = (far > .3 * top).mean(1) > .85         # the lines above and below the words in a text box
    for n in np.flatnonzero(full):
        if n < y0 - a:
            far[:n + 1] = 0
        elif n >= y1 - a:
            far[n:] = 0
    # The text cursor behind the last letter: a thin line that is higher and goes lower than all of the letters.
    dark = far[y0 - a:y1 - a] > .3 * top
    tall_ = np.flatnonzero(dark.mean(0) > .95)
    if tall_.size and dark.shape[1] - tall_[-1] < 5 and (at := next((x for x in range(int(tall_[-1]), max(-1, int(tall_[-1]) - 4), -1) if x not in tall_), -1)) > 0:
        rest = np.flatnonzero(dark[:, :at].any(1))
        if rest.size and rest[0] > 0 and rest[-1] < dark.shape[0] - 1:
            far[:, at + 1:] = 0
    ink = (255 - np.minimum(far * (255 / top), 255)).astype(np.uint8)
    f = tall / ink.shape[0]
    pic = Image.fromarray(ink)
    w = max(8, round(ink.shape[1] * f))
    pic = pic.resize((w, tall), Image.LANCZOS if f < 1 else Image.BICUBIC)
    out, m = np.asarray(pic), 12
    times = 3 if x1 - x0 < 1.35 * (y1 - y0) else 1              # a single sign is overlooked. Written three times in a row it is read: "777" is a 7
    out = np.pad(np.hstack([np.pad(out, ((0, 0), (0, 10 if i < times - 1 else 0)), constant_values=255) for i in range(times)]), ((4, 4), (m, m)), constant_values=255)
    return out, c, a, f, times


def third(t: str) -> str | None:
    """"777" and "7 7 7" are a 7. What does not repeat was read wrong, and is left out."""
    c = "".join(t.split())
    n = len(c) // 3
    return c[:n] if len(c) % 3 == 0 and 1 <= n <= 4 and c == c[:n] * 3 else None


class Reader:
    def __init__(self, lang: str = "", threads: int = 0):
        self.lang, self.threads = lang, threads or max(1, min(4, os.cpu_count() or 1))
        self.idle: queue.LifoQueue = queue.LifoQueue()
        self.pool = ThreadPoolExecutor(self.threads, "ocr", initializer=_alone)
        self.known: OrderedDict[bytes, list] = OrderedDict()
        self._last = None
        self.lock = threading.Lock()
        self._reading = threading.local()

    @property
    def partial(self) -> bool:
        """Whether this caller's last picture ran out of time. Several windows can share one reader."""
        return getattr(self._reading, "partial", False)

    def warm(self) -> None:
        """Better before anybody waits for it."""
        self.lang = self.lang or tongue()
        blank = np.full((52, 200), 255, np.uint8)
        list(self.pool.map(lambda _: self._with(lambda e: (e.line(blank), time.sleep(.01))), range(self.threads)))

    def _with(self, f):
        try:
            engine = self.idle.get_nowait()
        except queue.Empty:
            engine = Engine(self.lang)
        try:
            return f(engine)
        finally:
            self.idle.put(engine)

    def _one(self, page, mode: int = 7) -> list:
        key = hashlib.blake2b(np.ascontiguousarray(page), digest_size=16, salt=f"{page.shape[1]} {mode}".encode()).digest()
        with self.lock:
            if key in self.known:
                self.known.move_to_end(key)
                return self.known[key]
        got = self._with(lambda e: e.line(page, mode))
        with self.lock:
            self.known[key] = got
            while len(self.known) > 6000:
                self.known.popitem(last=False)
        return got

    def read(self, gray: np.ndarray, seconds: float = 6.0) -> list[list[Word]]:
        """Lines of words with their places in the picture, from the top."""
        self.lang = self.lang or tongue()
        library()
        end = time.monotonic() + seconds
        # Only the last complete reading. Keep a digest in place of the screen pixels.
        key = (self.lang, gray.shape, gray.dtype, hashlib.sha256(np.ascontiguousarray(gray)).digest())
        with self.lock:
            if self._last is not None and self._last[0] == key:
                self._reading.partial = False
                return [list(line) for line in self._last[1]]
        chinese = any(code in ("chi_tra", "chi_sim") for code in self.lang.split("+"))
        boxes = lines_of(gray, chinese=chinese)
        if max(gray.shape) > 300:                               # large letters: in a third of the picture they are as others are
            h, w = (v // 3 * 3 for v in gray.shape)
            less = gray[:h, :w].reshape(h // 3, 3, w // 3, 3).mean((1, 3), dtype=np.float32).astype(np.uint8)
            large = [tuple(3 * v for v in b) for b in lines_of(less, 60, chinese=chinese) if b[3] - b[1] >= 14]
            for l in large:
                within = [b for b in boxes if b[0] >= l[0] - 6 and b[1] >= l[1] - 6 and b[2] <= l[2] + 6 and b[3] <= l[3] + 6]
                if sum(b[2] - b[0] for b in within if b[3] - b[1] < .62 * (l[3] - l[1])) < .45 * (l[2] - l[0]):          # otherwise it is some small lines that run into each other in the small picture
                    boxes = [b for b in boxes if b not in within] + [l]

        def one(box):
            if time.monotonic() > end:
                return None
            r = ready(gray, box)
            if r is None:
                return []
            page, x, y, f, times = r
            got = self._one(page)
            # Short Chinese labels can disappear or read as Latin letters
            # at one scale. Retry only uncertain labels and keep the original
            # unless the alternative confidently identifies Chinese text.
            if (chinese and times == 1 and box[2] - box[0] <= 6 * (box[3] - box[1])
                    and max((g[1] for g in got), default=0) < 70):
                for height in (28, 36):
                    if time.monotonic() >= end:
                        break
                    alt = ready(gray, box, tall=height)
                    if alt is None:
                        continue
                    other = self._one(alt[0])
                    if other and all(g[1] >= 80 for g in other) and any(
                            "\u3400" <= c <= "\u9fff" for g in other for c in g[0]):
                        _, x, y, f, _ = alt
                        got = other
                        break
            if times == 3:
                t = third(" ".join(g[0] for g in got))
                if not t:
                    one_ = page[:, 12:12 + (page.shape[1] - 24 - 20) // 3]
                    alone = self._one(np.pad(one_, ((8, 8), (20, 20)), constant_values=255), 10)
                    t = alone[0][0] if len(alone) == 1 and alone[0][1] > 60 and len(alone[0][0]) < 3 else None
                t = {"o": "0", "O": "0", "l": "1", "I": "1", "|": "1"}.get(t, t)          # alone it is the number far more often
                return [Word(t, box[0], box[1], box[2] - box[0], box[3] - box[1])] if t and (t.isalnum() or t in "+-=?!<>×÷$€%#*/") else []
            out = []
            for t, sure, a, b, c, d in got:
                if sure < 30 or not any(ch.isalnum() for ch in t) and sure < 70:
                    continue
                wx, ww = x + (a - 12) / f, (c - a) / f
                out.append(Word(t, round(wx), box[1], max(1, round(ww)), box[3] - box[1]))
            # A frame that touches the words is read as a bracket.
            line = "".join(w.text for w in out)
            if out and out[0].text[0] in "[|{" and "]" not in line and "}" not in line:
                out[0] = out[0]._replace(text=out[0].text[1:])
            if out and out[-1].text[-1:] in ("]", "|", "}") and "[" not in line and "{" not in line:
                out[-1] = out[-1]._replace(text=out[-1].text[:-1])
            out = [w for w in out if w.text]
            return out if any(ch.isalnum() for w in out for ch in w.text) else []
        got = list(self.pool.map(one, sorted(boxes, key=lambda b: b[0] - b[2])))        # the longest first, so that all threads end together
        result = sorted((g for g in got if g), key=lambda line: (line[0].y // 8, line[0].x))
        with self.lock:
            self._reading.partial = any(g is None for g in got)
            if not self.partial:
                self._last = key, [tuple(line) for line in result]
        return result
