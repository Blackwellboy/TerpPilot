"""Which controls get a number for "show numbers", and where the numbers stand so that none covers another."""
from __future__ import annotations

from typing import Iterable, Sequence

from .core import Rect, Row

MOST = 80


def in_order(rows: Iterable[Row]) -> list[Row]:
    """The way one reads: rows from the top, each from the left."""
    out: list[list[Row]] = []
    for r in sorted((r for r in rows if r.frame), key=lambda r: r.frame.middle[1]):
        if out and abs(out[-1][-1].frame.middle[1] - r.frame.middle[1]) < 12:
            out[-1].append(r)
        else:
            out.append([r])
    return [r for line in out for r in sorted(line, key=lambda r: r.frame.x)]


def choose(rows: Iterable[Row], window: Rect | None = None, most: int = MOST) -> list[Row]:
    """The controls that can be pressed or written in and are in sight, in the order of their numbers. What only repeats the control around it is left out: a link in a list row of the same name."""
    fit = [r for r in rows if (r.pressable or r.holds_text or r.kind == "slider") and r.enabled and r.frame and r.frame.w > 6 and r.frame.h > 4 and (window is None or window.holds(*r.frame.middle))]
    out: list[Row] = []
    seen: dict[int, list[Row]] = {}
    for r in sorted(fit, key=lambda r: r.frame.w * r.frame.h):          # the small one stays: it is what is meant when both are there
        x, y = r.frame.middle
        near = [o for i in range(-1, 2) for o in seen.get(y // 40 + i, ())]
        if any(_same(o, r) for o in near):
            continue
        seen.setdefault(y // 40, []).append(r)
        out.append(r)
    return in_order(out)[:most]


def _same(small: Row, big: Row) -> bool:
    a, b = small.frame, big.frame
    if not (a.x >= b.x - 2 and a.y >= b.y - 2 and a.x + a.w <= b.x + b.w + 2 and a.y + a.h <= b.y + b.h + 2):
        return False
    if a.w * a.h > .8 * b.w * b.h:
        return True                     # one lies exactly on the other
    return small.kind not in ("checkbox", "field", "area", "popup") and big.kind in ("row", "link", "button") and bool(small.name) and small.name == big.name


def size(n: int, scale: float = 1) -> tuple[int, int]:
    """How large the badge with this number is."""
    return round((max(22, 12 + 8 * len(str(n)))) * scale), round(20 * scale)


def place(frames: Sequence[Rect | None], area: Rect | None = None, scale: float = 1, sizes: Sequence[tuple[int, int]] | None = None) -> list[Rect | None]:
    """A place for each number, 1 for the first: on the left edge of its control, so that the name stays readable. Where another number is already, it moves to a free place beside it.
    `area`: the screen, which none may leave."""
    grid: dict[tuple[int, int], list[Rect]] = {}
    cells = lambda r: [(i, j) for i in range(r.x // 64, (r.x + r.w) // 64 + 1) for j in range(r.y // 64, (r.y + r.h) // 64 + 1)]
    def over(r: Rect) -> int:
        """How many pixels of other numbers it would cover."""
        hit = {id(o): o for c in cells(r) for o in grid.get(c, ())}.values()
        return sum(max(0, min(r.x + r.w, o.x + o.w) - max(r.x, o.x)) * max(0, min(r.y + r.h, o.y + o.h) - max(r.y, o.y)) for o in hit)
    def fit(x: float, y: float, w: int, h: int) -> Rect:
        if area:
            x, y = max(area.x, min(x, area.x + area.w - w)), max(area.y, min(y, area.y + area.h - h))
        return Rect(round(x), round(y), w, h)
    out: list[Rect | None] = []
    for n, f in enumerate(frames, 1):
        if not f:
            out.append(None)
            continue
        w, h = sizes[n - 1] if sizes else size(n, scale)
        y = f.y + 10 * scale - h / 2 if f.h > 44 * scale else f.y + (f.h - h) / 2
        out_ = w * (.85 if f.h < 24 * scale else .5)            # a frame that low is only as large as its words, so the number stands before them
        spots = [(f.x - out_, y), (f.x - w / 2, y), (f.x - w - 1, y), (f.x + f.w - w / 2, y), (f.x + f.w + 1, y), (f.x - w / 2, f.y - h - 1), (f.x - w / 2, f.y + f.h + 1), (f.x + (f.w - w) / 2, f.y - h - 1), (f.x + (f.w - w) / 2, f.y + f.h + 1)]
        best, least = None, None
        for step in range(0, 9):
            for x, v in spots if step == 0 else [(f.x - w / 2 + dx * step * (w + 1), y + dy * step * (h + 1)) for dx, dy in ((1, 0), (0, -1), (0, 1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1))]:
                r = fit(x, v, w, h)
                c = over(r)
                if least is None or c < least:
                    best, least = r, c
                if c == 0:
                    break
            if least == 0:
                break
        for c in cells(best):
            grid.setdefault(c, []).append(best)
        out.append(best)
    return out
