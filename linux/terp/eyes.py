"""Looks at a window as it is drawn: the picture itself, and the words in it. The words are read on this PC (ocr.py).

A picture only goes to a brain if the user allowed that. Private windows and password boxes are black in it, and so they are not read either.
"""
from __future__ import annotations

import io
import re
import threading
from collections import Counter
from dataclasses import dataclass, field, replace
from typing import Any, Callable, NamedTuple

import numpy as np

from .core import Desktop, Rect, Row, Screen, Trouble, cut, quote, word_space
from .ocr import Missing, Reader, Word, edges

SEEN = "seen"                           # the hint of a row that was only read in the picture
_FIRST = 90_001                         # ids of such rows. Those of real controls stay far below. gate.py knows both, without this file


class Line(NamedTuple):
    text: str
    at: Rect                            # in real pixels of the desktop
    words: tuple[Word, ...] = ()        # these too


def _line_text(words) -> str:
    """Join adjacent glyphs, keeping the gap between distinct labels."""
    out = [words[0].text]
    for left, right in zip(words, words[1:]):
        gap = right.x - left.x - left.w
        out.extend((" " if gap > max(left.h, right.h) / 2 else word_space(left.text, right.text), right.text))
    return "".join(out)


class Sight:
    """One look at a window, or at the whole screen. The words are read when somebody asks for them first."""

    def __init__(self, picture, frame: Rect, reader: Reader | None = None, keep: bool = False, most: int = 1280):
        """`picture`: from Pillow, in colour. `keep`: it may go to a brain."""
        self.frame, self.keep, self.most = frame, keep, most
        self.why = ""                   # why no words could be read
        self.partial: bool | None = None  # None until a reader has been asked
        self._picture, self._reader, self._lock = picture if keep else None, reader, threading.Lock()
        self.gray = np.asarray(picture.convert("L"))
        self._lines: list[Line] | None = None
        self._loose_lines: list[str] | None = None
        self._loose_text: str | None = None
        self._image: bytes | None = None

    @property
    def image(self) -> bytes | None:
        """A small JPEG for a brain that sees, or None if the user did not allow that."""
        with self._lock:
            if self._image is None and self._picture is not None:
                self._image, self._picture = _jpeg(self._picture, self.most), None
            return self._image

    @property
    def lines(self) -> list[Line]:
        with self._lock:
            if self._lines is None:
                self._lines = []
                if self._reader is not None:
                    self.partial = True
                    try:
                        found = self._reader.read(self.gray)
                        self.partial = getattr(self._reader, "partial", False)
                        self._lines = self._placed(found)
                    except Missing as e:
                        self.why = str(e)
            return self._lines

    def _placed(self, found: list[list[Word]]) -> list[Line]:
        def out(w: Word) -> Word:
            return Word(w.text, *self.real(Rect(*w[1:])))
        r = []
        for line in found:
            ws = tuple(map(out, line))
            x, y = min(w.x for w in ws), min(w.y for w in ws)
            r.append(Line(_line_text(ws), Rect(x, y, max(w.x + w.w for w in ws) - x, max(w.y + w.h for w in ws) - y), ws))
        return r

    # -- places --

    @property
    def scale(self) -> tuple[float, float]:
        """Pixels of the picture for one of the desktop."""
        return self.gray.shape[1] / max(1, self.frame.w), self.gray.shape[0] / max(1, self.frame.h)

    def real(self, r: Rect) -> Rect:
        """From the picture to the desktop."""
        a, b = self.scale
        x, y = self.frame.x + r.x / a, self.frame.y + r.y / b
        return Rect(round(x), round(y), max(1, round(r.w / a)), max(1, round(r.h / b)))

    def inside(self, r: Rect) -> tuple[int, int, int, int]:
        """From the desktop to the picture: left, top, right, bottom, never beyond its edges."""
        a, b = self.scale
        h, w = self.gray.shape
        fit = lambda v, most: max(0, min(most, round(v)))
        return fit((r.x - self.frame.x) * a, w), fit((r.y - self.frame.y) * b, h), fit((r.x + r.w - self.frame.x) * a, w), fit((r.y + r.h - self.frame.y) * b, h)

    def place(self, x: float, y: float, now: Rect | None = None) -> tuple[int, int]:
        """Places in it count from 0 to 1000, across and down, however large the window is. `now`: where the window stands by now."""
        f = now or self.frame
        if not (0 <= x <= 1000 and 0 <= y <= 1000):
            raise Trouble("places in the picture count from 0 to 1000, across and down")
        return min(f.x + f.w - 1, round(f.x + f.w * x / 1000)), min(f.y + f.h - 1, round(f.y + f.h * y / 1000))

    def spot(self, x: float, y: float) -> tuple[int, int]:
        """The other way: a pixel of the desktop as 0 to 1000."""
        return round(1000 * (x - self.frame.x) / max(1, self.frame.w)), round(1000 * (y - self.frame.y) / max(1, self.frame.h))

    # -- words --

    @property
    def text(self) -> str:
        return "\n".join(l.text for l in self.lines)

    def words_at(self, x: float, y: float, now: Rect | None = None) -> list[str]:
        """What is written at that pixel of the desktop, in a window that may have been moved to `now`."""
        f = now or self.frame
        x, y = x - f.x + self.frame.x, y - f.y + self.frame.y
        return [l.text for l in self.lines if Rect(l.at.x - 8, l.at.y - 6, l.at.w + 16, l.at.h + 12).holds(x, y)]

    def _loose(self) -> list[str]:
        if self._loose_lines is None:
            self._loose_lines = [loose(line.text) for line in self.lines]
        return self._loose_lines

    def find(self, words: str) -> list[Line]:
        """Where that is written. O and 0, l and 1, rn and m look alike, so they count as the same here."""
        want = loose(words)
        if not want:
            return []
        out = []
        for l, lt in zip(self.lines, self._loose(), strict=True):
            if lt == want:
                out.insert(0, l)
            elif want in lt:
                hit = _part(l, want)
                out.append(Line(_line_text(hit), _around(hit), tuple(hit)) if hit else l)
        return out

    def shows(self, words: str) -> bool:
        w = loose(words)
        if not w:
            return False
        if self._loose_text is None:
            self._loose_text = loose(self.text)
        return w in self._loose_text

    def told(self, most: int = 140) -> str:
        """For a brain: each line with the place of its middle."""
        if not self.lines:
            return "(no words in it)"
        out = [f"{quote(cut(l.text, 120))} at {x},{y}" for l in self.lines[:most] for x, y in [self.spot(*l.at.middle)]]
        return "\n".join(out) + (f"\n({len(self.lines) - most} more)" if len(self.lines) > most else "")

    def differs(self, other: "Sight") -> bool:
        return bool(compare(other, self))


def _meet(a: Rect, b: Rect) -> bool:
    return a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h


def _around(ws) -> Rect:
    x, y = min(w.x for w in ws), min(w.y for w in ws)
    return Rect(x, y, max(w.x + w.w for w in ws) - x, max(w.y + w.h for w in ws) - y)


def _part(l: Line, want: str) -> list[Word]:
    """The words of the line that make up what is wanted."""
    lw = [loose(w.text) for w in l.words]
    best: list[Word] = []
    for i in range(len(lw)):
        t = ""
        for k in range(i, len(lw)):
            t += lw[k]
            if want in t:
                if not best or k + 1 - i < len(best):
                    best = list(l.words[i:k + 1])
                break
    return best


_ALIKE = str.maketrans("0|!ı1i", "olllll")


def loose(text: str) -> str:
    """Words as text recognition may have got them: 0 for O, 1 for l, m for rn, and spaces anywhere."""
    return "".join(c for c in text.casefold().translate(_ALIKE) if c.isalnum()).replace("rn", "m")


# ---- what is different ----

@dataclass
class Change:
    """What changed between two looks. It is true if anything did."""
    where: list[Rect] = field(default_factory=list)         # in real pixels, the largest first
    share: float = 0.0                  # how much of the picture, 0 to 1
    new: list[str] = field(default_factory=list)            # lines that were not there before
    gone: list[str] = field(default_factory=list)

    def __bool__(self) -> bool:
        return self.share > 0

    def near(self, r: Rect, by: int = 12) -> bool:
        """Did it change there, or right beside?"""
        return any(w.x < r.x + r.w + by and r.x - by < w.x + w.w and w.y < r.y + r.h + by and r.y - by < w.y + w.h for w in self.where)


def compare(before: Sight, after: Sight, words: bool = False, block: int = 16) -> Change:
    """Whether something changed and where. A cursor that blinks is no change. `words`: also what is written there now and was not before, which takes longer."""
    a, b = before.gray, after.gray
    if a.shape != b.shape:
        c = Change([after.frame], 1.0)
    else:
        delta = np.subtract(a, b, dtype=np.int16)
        diff = np.abs(delta, out=delta) > 24
        rows, cols = np.flatnonzero(diff.any(1)), np.flatnonzero(diff.any(0))
        thin = cols.size and cols[-1] - cols[0] < 3 * max(1, round(after.scale[0])) and rows[-1] - rows[0] < 60 * after.scale[1]          # the text cursor
        if not rows.size or thin or np.count_nonzero(diff) < 6:
            c = Change()
        else:
            h, w = a.shape
            H, W = -(-h // block), -(-w // block)
            n = np.pad(diff, ((0, H * block - h), (0, W * block - w))).reshape(H, block, W, block).any((1, 3))
            from .ocr import _blobs
            found = []
            for x0, y0, x1, y1, _ in sorted(_blobs(n, 1).tolist(), key=lambda v: (v[2] - v[0]) * (v[1] - v[3])):
                part = diff[y0 * block:y1 * block, x0 * block:x1 * block]
                ys, xs = np.flatnonzero(part.any(1)), np.flatnonzero(part.any(0))
                found.append(after.real(Rect(int(x0 * block + xs[0]), int(y0 * block + ys[0]), int(xs[-1] - xs[0] + 1), int(ys[-1] - ys[0] + 1))))
            c = Change(found, float(max(n.mean(), 1e-6)))
    if words and c:
        b_loose, a_loose = before._loose(), after._loose()
        had, has = set(b_loose), set(a_loose)
        c.new = [l.text for l, lt in zip(after.lines, a_loose, strict=True) if lt not in had]
        c.gone = [l.text for l, lt in zip(before.lines, b_loose, strict=True) if lt not in has]
    return c


# ---- the eyes ----

class Eyes:
    def __init__(self, desktop: Desktop, allowed: Callable[[], bool] = lambda: False, closed: Any = None, lang: str = ""):
        """`allowed`: may pictures go to a brain? Asked each time. `closed`: what the user keeps to themselves, for desktops that do not blacken it by themselves."""
        self.desktop, self.allowed, self.closed = desktop, allowed, closed
        self.reader = Reader(lang)
        self.why = ""                   # why the last look gave nothing: a sentence for the user

    def warm(self) -> None:
        """Loads the text recognition, before anybody waits for it."""
        try:
            self.reader.warm()
        except Missing as e:
            self.why = str(e)

    def sight(self, screen: Screen | None = None, display: int | None = None, words: bool = True) -> Sight | None:
        """A look at this window, or at the whole desktop, or at one display (1 is the main one). None if there is no picture: `why` says it.
        `words`: read them right away. Otherwise that happens when somebody asks for them."""
        from PIL import Image
        self.why = ""
        try:
            want = self._display(display) if display else None
            hide = self._private(screen)
            data, frame = self.desktop.picture(screen)
            picture = Image.open(io.BytesIO(data))
            picture.load()
            if picture.mode != "RGB":
                picture = picture.convert("RGB")
            frame = Rect(*frame)
            if frame.w < 1 or frame.h < 1 or min(picture.size) < 2:
                raise Trouble("there is no picture of that window")
            self._black(picture, frame, hide, screen)
            if want:
                picture, frame = _cut_out(picture, frame, want)
        except Trouble as e:
            self.why = str(e)
            return None
        except (OSError, ValueError, Image.DecompressionBombError):
            self.why = "the picture of the window could not be read"
            return None
        s = Sight(picture, frame, self.reader, keep=bool(self.allowed()))
        if words:
            s.lines
            self.why = s.why
        return s

    def compare(self, before: Sight, after: Sight, words: bool = False) -> Change:
        return compare(before, after, words)

    def _display(self, n: int) -> Rect:
        get = getattr(self.desktop, "screens", None) or getattr(getattr(self.desktop, "comp", None), "screens", None)
        all_ = get() if get else []
        if not 0 < n <= len(all_):
            raise Trouble(f"there is no screen {n}")
        return Rect(*all_[n - 1][1])

    def _private(self, screen: Screen | None) -> list[Rect]:
        """Where the windows stand that nobody may see. The real desktop blackens them itself (it knows what lies over them); this is for one that does not say so."""
        from . import closed as shut
        if screen is not None and shut.why_not(screen, self.closed):
            raise Trouble("that is private, so I stay out of it")
        if hasattr(self.desktop, "hidden"):
            return []
        secret = [w for w in self.desktop.windows() if not w.minimized and shut.why_not(w, self.closed)]
        if any(w.frame is None for w in secret):
            raise Trouble("a private window is open and I can't tell where it is, so I don't take a picture")
        return [w.frame for w in secret]

    def _black(self, picture, frame: Rect, hide: list[Rect], screen: Screen | None) -> None:
        """Blackens private windows and password boxes. No picture at all if there is a password box and nobody knows where."""
        from PIL import ImageDraw
        boxes = list(hide)
        if screen is None:
            try:
                front = self.desktop.current()
            except Trouble:
                front = None
        else:
            front = screen
        if front is not None and not front.rows:            # nobody has looked into it yet, so nobody knows of a password box
            front.read()
        for r in list(getattr(front, "rows", None) or ()):
            if r.secret:
                if r.frame is None or r.frame.w < 1 or front.frame is None:
                    raise Trouble("there is a password box in the window and I can't tell where, so I don't take a picture")
                else:
                    boxes.append(r.frame)
        a, b = picture.width / frame.w, picture.height / frame.h
        d = ImageDraw.Draw(picture)
        for r in boxes:
            x0, y0, x1, y1 = (r.x - frame.x) * a - 2, (r.y - frame.y) * b - 2, (r.x + r.w - frame.x) * a + 2, (r.y + r.h - frame.y) * b + 2
            if x1 > 0 and y1 > 0 and x0 < picture.width and y0 < picture.height:
                d.rectangle((x0, y0, x1, y1), fill=(0, 0, 0))


def _cut_out(picture, frame: Rect, want: Rect):
    x, y, r, b = max(frame.x, want.x), max(frame.y, want.y), min(frame.x + frame.w, want.x + want.w), min(frame.y + frame.h, want.y + want.h)
    if r <= x or b <= y:
        raise Trouble("that screen is not in the picture")
    f, g = picture.width / frame.w, picture.height / frame.h
    return picture.crop((round((x - frame.x) * f), round((y - frame.y) * g), round((r - frame.x) * f), round((b - frame.y) * g))), Rect(x, y, r - x, b - y)


def _jpeg(picture, most: int) -> bytes:
    from PIL import Image
    f = min(1.0, most / max(picture.size))
    if f < 1:
        picture = picture.resize((max(1, round(picture.width * f)), max(1, round(picture.height * f))), Image.BILINEAR, reducing_gap=2.0)
    out = io.BytesIO()
    picture.save(out, "JPEG", quality=82)
    return out.getvalue()


def plain(red: float, green: float, blue: float) -> bytes:
    """One colour, to find out whether a brain can see."""
    from PIL import Image
    return _jpeg(Image.new("RGB", (128, 128), tuple(round(255 * v) for v in (red, green, blue))), 128)


# ---- controls that are only drawn ----

def rows_from_picture(sight: Sight, before: list[Row] | None = None) -> list[Row]:
    """What is written in a window that tells nothing about itself, as rows with the hint "seen". Words with a box around them are taken for a button, the rest is text: a guess.
    `before`: what this gave the last time, so that what stayed keeps its number."""
    lines = sight.lines
    if not lines:
        return []
    lie, stand = edges(sight.gray)
    prev = before or []
    left_by: dict[str, list[Row]] = {}
    for r in prev:
        left_by.setdefault(loose(r.label), []).append(r)
    line_loose = sight._loose()
    line_counts = Counter(line_loose)
    top = max((r.id for r in prev), default=_FIRST - 1)
    out = []
    for l, key in zip(lines, line_loose, strict=True):
        box = _box(lie, stand, sight.inside(l.at))
        at = sight.real(Rect(box[0], box[1], box[2] - box[0], box[3] - box[1])) if box else l.at
        kind, (x, y) = "button" if box else "text", at.middle
        candidates = left_by.get(key, [])
        old = next((r for r in candidates if r.frame and abs(r.frame.middle[0] - x) < 14 and abs(r.frame.middle[1] - y) < 14), None)
        if old is None and len(candidates) == line_counts[key] == 1:
            old = candidates[0]              # the only one of that name has moved
        if old:
            candidates.remove(old)
        else:
            top += 1
        out.append(Row(old.id if old else top, kind, l.text, hint=SEEN, frame=at))
    return out


def is_drawn(r: Row) -> bool:
    return r.hint == SEEN and r.id >= _FIRST


def _box(lie: np.ndarray, stand: np.ndarray, b: tuple[int, int, int, int]) -> tuple[int, int, int, int] | None:
    """The button around these words: an edge on all four sides, with nothing between it and them, and as much room on the left as on the right."""
    x0, y0, x1, y1 = b
    h, w, H, W = y1 - y0, x1 - x0, *lie.shape
    if h < 5 or w < 3:
        return None
    far = round(2.2 * h) + 4

    def first(lines, places, threshold):
        if not places:
            return None
        band = lines[places.start:places.stop:places.step]
        hits = np.flatnonzero(band.mean(1) > threshold)
        return places[int(hits[0])] if hits.size else None

    rows = lie[:, x0:x1]
    up = first(rows, range(y0 - 2, max(0, y0 - far), -1), .92)
    down = first(rows, range(y1 + 1, min(H, y1 + far)), .92)
    if up is None or down is None:
        return None
    a, c = up + max(2, (y0 - up) // 2), down - max(2, (down - y1) // 2)          # round corners do not reach the middle
    side = max(8 * h, 120)
    cols = stand[a:c].T
    left = first(cols, range(x0 - 2, max(0, x0 - side), -1), .85)
    right = first(cols, range(x1 + 1, min(W, x1 + side)), .85)
    if left is None or right is None:
        return None
    l, r = x0 - left, right - x1
    return (left, up, right, down) if abs(l - r) < max(6, .5 * h) or l < r < 3 * h and r - l < 1.6 * h else None         # with a little arrow or icon at one end, too


_SECRET = re.compile(r"(?i)pass ?(?:word|code|phrase|wort)|kennwort|mot de passe|contraseña|senha\b|^\W*(?:enter |your )*pin(?: code)?\W*$|\b(?:cvv|cvc)\b|one.time code|verification code")


class Painted:
    """A window with what is only drawn in it as rows as well. Everything else goes to the window itself."""

    def __init__(self, screen: Screen, eyes: Any, covered: Callable[[], list[Rect]] = list, *, expect_picture: bool = False):
        """`eyes`: whatever gives sight(screen), as Eyes does. `covered`: where TerpPilot's own windows are, whose words are not those of this window."""
        self._screen, self._eyes, self._covered, self._drawn, self._lost, self._held, self.sight = screen, eyes, covered, [], [], [], None
        self._ocr_partial: bool | None = True if expect_picture or getattr(eyes, "reader", None) is not None else None

    @property
    def bare(self) -> Screen:
        """The window itself."""
        return self._screen

    def now(self, screen: Screen) -> "Painted":
        """The desktop made this window anew. What was drawn in it keeps its numbers."""
        self._screen = screen
        return self

    def __getattr__(self, name: str) -> Any:
        return getattr(self.__dict__["_screen"], name)

    @property
    def rows(self) -> list[Row]:
        real = self._screen.rows
        return real + [d for d in self._drawn if not any(r.frame and r.name and r.frame.holds(*d.frame.middle) for r in real)]

    def read(self) -> None:
        self._screen.read()
        self._look()

    def read_all(self) -> None:
        self._screen.read_all()
        self._look()

    def _look(self) -> None:
        """Without a picture it is a window that tells nothing, as before."""
        # A hold or a lost picture isn't a successful retry. Some windows never use OCR.
        if self._ocr_partial is not None:
            self._ocr_partial = True
        s = self._eyes.sight(self._screen)
        if s is None:
            self.sight = None
            self._keep([])
            return
        # A retry can finish reading the same picture.
        if self.sight is None or self.sight.frame != s.frame or self.sight.lines != s.lines or compare(self.sight, s):
            over, known = [*self._covered(), *self._held], self._drawn + self._lost
            name = loose(self._screen.title)            # the bar on top of the window looks another way while something else has the keyboard, and the title is known anyway
            now = [r for r in rows_from_picture(s, known) if not any(_meet(r.frame, o) for o in over) and not (r.frame.y < s.frame.y + 40 and loose(r.label) == name)]
            if self._held:              # while a yes is waited for, TerpPilot's bar may grow over a part of the window. Words stay as they were, but a number has to be seen
                have = {r.id for r in now}
                now += [replace(r, enabled=False) for r in self._drawn if r.id not in have and any(_meet(r.frame, o) for o in over) and not re.search(r"[\d@:]", r.label)]
            self._keep(now)
        if getattr(s, "partial", None) is not None:
            self._ocr_partial = s.partial
        self.sight = s

    @property
    def covered(self) -> bool:
        """TerpPilot's own windows lie over a part of it, so not everything that happens there can be seen."""
        f = self._screen.frame
        return f is None or any(_meet(f, o) for o in self._covered())

    def hold(self, on: bool) -> None:
        """From the question to the yes. What TerpPilot's own windows covered at the question is not compared: nobody could see it."""
        self._held = (self._covered() or [Rect(-9, -9, 1, 1)]) if on else []
        self.sight = None

    def _keep(self, rows: list[Row]) -> None:
        """Something may lie over a button for a moment. When it is back, it is still the same one."""
        have = {r.id for r in rows}
        self._drawn, self._lost = rows, [r for r in self._drawn + self._lost if r.id not in have][:300]

    def press(self, row: Row) -> None:
        if not is_drawn(row):
            return self._screen.press(row)
        self._screen.raise_()           # or it would be a window in front of it that is seen and pressed
        self._look()                    # a picture is old at once
        now = next((r for r in self._drawn if r.id == row.id and r.label == row.label), None)
        if now is None:
            raise Trouble(f"“{cut(row.label, 40)}” is not there any more")
        x, y = now.frame.middle
        self._screen.touch({"do": "point", "x": x, "y": y})

    def focus(self, row: Row) -> None:
        if is_drawn(row):
            raise Trouble("that is only drawn there, so the cursor can't be put on it without pressing it")
        self._screen.focus(row)

    def type(self, text: str) -> None:
        """Nobody tells where the cursor is, so words about a password are enough to leave the typing to the user. In a terminal those in the last line."""
        from .gate import HIS, is_shell
        if self._ocr_partial:
            raise Trouble("I couldn't read all of this window to check for a password. Please try again")
        seen = [r.label for r in self._drawn]
        if any(_SECRET.search(t) for t in (seen[-1:] if is_shell(self._screen) else seen)):
            raise Trouble(HIS)
        self._screen.type(text)

    def set(self, row: Row, value: str, add: bool = False) -> None:
        if is_drawn(row):
            raise Trouble("that is only drawn there. Press it, then use type")
        self._screen.set(row, value, add)

    def twin(self) -> "Painted":
        return Painted(self._screen.twin(), self._eyes, self._covered)
