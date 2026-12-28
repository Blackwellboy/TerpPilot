"""Small numbers on everything that can be pressed or filled in, for whatever has no name or one that is hard to say: "show numbers", "click 14",
"type hello into 7", "right click 14", "drag 5 to 12". A window that paints itself has nothing to count, so there a grid goes over it: "grid", "4", "2", "click",
or "drag from here", then to another square and "drop it here". "Keep the numbers on" brings them back in every window, until "hide the numbers".

A number belongs to a control, not to a place: Windows gives each control an identity that stays while it moves, and a number is never given out twice
while the numbers are up. What says something else than a moment ago, or is gone, is not pressed. No model is asked for any of it, and everything
is pressed through TerpPilot.act, or dragged and double-clicked through strokes.py, which ask him about the same things as ever.
"""
import json
import re
import threading
import time
from ctypes import wintypes as w

import gaming
import handover
import access
import native
import overlay
import page
import reflex
import tongue
import words
from draw import frame, u
from fresh import changes
from guide import Sight
from pilot import BOXES, CAPTION, FIRST, His, No, STRONG, Stop, Unsure, called
from pc import Trouble

FILL = {"Edit", "ComboBox", "Spinner", "Slider"}
SWITCH = {"CheckBox", "RadioButton", "TabItem"}
ROWS = {"ListItem", "DataItem", "TreeItem"}
COUNT = FILL | SWITCH | ROWS | {"Button", "SplitButton", "Hyperlink", "MenuItem"}
SMALL = 9                # points: a square with less has no room for a number
STALE = "The numbers changed, say show numbers again"
KEEN = 1.5              # seconds: a control that said something else so short ago is not the one he read the number on
AFTER = 30              # seconds in which "click 14" still means the numbers that have just gone
NEW = 3                 # seconds after numbers came up by themselves: until then he may still have read the ones before
KEPT = 300              # seconds a marked spot waits for "drop it here"
SIZES = (.8, 1, 1.3, 1.7, 2.2)
KINDS = dict(links={"Hyperlink"}, buttons={"Button", "SplitButton", "MenuItem", "TabItem"}, boxes=FILL | {"CheckBox", "RadioButton"})
HEARD = {"for": 4, "fore": 4, "to": 2, "too": 2, "ate": 8, "won": 1, "tree": 3}        # what "click four" is written down as

N = r"(?:number |box |button |link |field )*(\d{1,4}|(?<=number )(?:to|too|for)\b|(?:(?:a|and|hundred|oh|o|teen|for(?=[ -]teen)|" + "|".join(words.DIGITS) + r")\b[ -]?)+)"
SHOW = re.compile(r"(?!show me the numbers$)(?:show|put|turn on|display|give me)(?: me)?(?: the)? numbers(?: (?:on|for|over) (?:everything|the (?:screen|page|window|buttons)))?(?: again| here)?|(?:(?:turn|switch|put) (?:the )?)?numbers on|number everything")        # "the numbers" can be those of his business
GRID = re.compile(r"(?:(?:show|put|open|turn on|give me)(?: me)? )?(?:the |a )?(?:mouse )?grid(?: on| again)?|(?:turn|switch|put) (?:the )?(?:mouse )?grid on")
HIDE = re.compile(r"(?:hide|remove|clear|turn off|get rid of|take away|switch off|close)(?: all)?(?: the| these| those)? (?:numbers|grid)|(?:turn|switch|take) (?:the |these |those )?(?:numbers|grid) (?:off|away)|(?:numbers|grid) off|no more numbers|(?:stop (?:showing|keeping)|(?:don't|do not) keep)(?: me)?(?: the| these)? numbers(?: (?:on|up))?")
KEEP = re.compile(r"(?:keep|leave)(?: the| these| those)? numbers (?:on|up|showing|visible|on (?:the |my )?screen)(?: (?:all the time|always|for good|from now on|everywhere|in every window))?|(?:always|keep) (?:show|showing)(?: me)?(?: the)? numbers|(?:show|put)(?: me)?(?: the)? numbers (?:all the time|always|from now on|in every window)|numbers always on")
KIND = r"(?:the |all the )?(links|buttons|(?:text |input |check ?)?boxes|(?:text |input )?fields)"
ONLY = re.compile(rf"(?:(?:show|put|turn on|display|give me)(?: me)? )?(?:the )?numbers (?:only |just )?(?:on|for|over) (?:only |just )?{KIND}(?: only| alone)?|(?:only |just )(?:show |put )?(?:the )?numbers (?:on|for|over) {KIND}")
JUST = re.compile(rf"(?:only|just)(?: number)? {KIND}|{KIND} only|number (?:only |just )?{KIND}(?: only)?")          # said while numbers are up, else it can be anything
SIZE = re.compile(r"(?:(?:make|show|give me|use|i want|i need)(?: me)? )?(?:the |these |those )?(?P<a>bigger|larger|smaller|tinier) numbers|(?:make |i want |i need )?(?:the |these |those )?numbers (?:a (?:bit|little|lot) |much |even )?(?P<b>bigger|larger|smaller|tinier)|(?:the |these |those )?numbers are (?:much |a (?:bit|little) |way )?too (?P<c>small|tiny|big|large)")
HOW = r"(?P<how>right|left|double|middle)[ -]?(?:click|press|tap)|(?P<over>hover(?: the (?:mouse|pointer))?|point(?= (?:at|to) )|(?:put|move|bring) (?:the|my) (?:mouse|pointer|cursor))"
POKE = re.compile(rf"(?:{HOW})(?: (?:on|over|above|at|to|onto|on top of))*(?: the)? (?P<n>.+?)(?: (?:and |then )+(?:choose|pick|select|click|press) (?P<pick>.+))?")
MIS = re.compile(r"(?:click|tap|press)(?: on)?(?: number)? (" + "|".join(HEARD) + ")")
DRAG = re.compile(r"(drag|pull|drop) (.+)")
PRESS = re.compile(r"(click|press|tap|hit|push|open|select|choose|pick|go to|check|tick|untick|uncheck)(?: on)?(?: the)? " + N)
FILLS = re.compile(r"(?:type|write|enter|put|choose|pick|select|set|change|fill)\b")
TYPE = re.compile(r"(?i)\b(?:type|write|enter|put|choose|pick|select)\s+(.+?)\s+(?:in|into|from)\s+(?:the )?" + N + r"\W*(?:please\W*)?$")
LATER = re.compile(rf"(?i)\b(?:is|are|was|be|back|there|here|you|home|ready|done|over|finished|born|starts?|ends?|leav(?:e|ing)|again|call you|meet)\s+in\s+(?!(?:the )?(?:number|box|button|link|field)\b){N}\W*(?:please\W*)?$")       # "type I'll be back in five"
SET = re.compile(r"(?i)\b(?:set|change|fill|fill in)\s+(?:the )?" + N + r"\s*(?:to|with)\s+(.+?)[\s.,;:!?\u2026\u2014\"\u201c\u201d]*$")        # "50%" and "C++" keep what is behind them
IN = re.compile(r"(?:(?:number|square) )?((?:[1-9] ?)+)")
TEEN = re.compile(r"\b(for|four|six|seven|eight|nine)[ -]teen\b")
NAMED = re.compile(r"(?<= number )(for|to|won|ate)$")            # after "number" it can only be one, whatever it was written as
MAYBE = re.compile(r"(?:click|press|tap|hit|push|select|choose|pick)(?: on)? (for|to|too|won|ate)")
HERE = re.compile(r"(?:click|press|tap)(?: (?:it|here|there|that|on it))?(?: (?:(?:number|square) )?((?:[1-9] ?)+))?")
AIM = r"(?: (?:in |on |at |to )?(?:(?:number|square) )?(?P<way>(?:[1-9] ?)+))?"
THERE = re.compile(rf"(?:{HOW})(?: (?:it|here|there|that|on it|over it))?{AIM}")
MARK = re.compile(rf"(?:mark(?: (?:it|this|that|here|this (?:spot|place|one)))?|(?:start (?:to )?(?:drag|dragging)|drag|pick (?:it |this |that )?up|grab)(?: (?:it|this|that))?(?: from)?(?: here| this| there)|drag from|grab (?:it|this)){AIM}")
DROP = re.compile(rf"(?:(?:drop|release|put)(?: (?:it|that|this))? (?:here|there|down here)|drop(?: (?:it|that|this))?|(?:drag|move)(?: (?:it|that|this))? to (?:here|there)){AIM}")
BACK = re.compile(r"back|(?:go )?(?:back )?(?:one|a) step(?: back)?|zoom out|bigger")


def number(text):
    """"14", "fourteen", "one hundred and twelve", "one twelve", "one oh four", and "for teen"."""
    text = {"to": "two", "too": "two", "for": "four"}.get(text, text)          # only heard behind "number"
    text = TEEN.sub(lambda m: words.SOUNDS.get(m[1], m[1]).removesuffix("t") + "teen", text)
    x = words.numbers(text.replace("-", " "))
    if x[-3:-1] == ["hundred", "and"]:        # "one hundred and twelve" is 112, "one and twelve" is not
        del x[-2]
    x = ["1"] + x[1:] if x[:2] == ["a", "hundred"] else ["1"] + x if x[:1] == ["hundred"] and len(x) > 1 else x
    if len(x) == 3 and x[1] in ("oh", "o", "0") and re.fullmatch("[1-9]", x[0]) and re.fullmatch("[1-9]", x[2]):
        return int(x[0] + "0" + x[2])
    if len(x) in (2, 3) and x[1] == "hundred" and x[0].isdigit():
        x = [str(int(x[0]) * 100 + int(x[2] if len(x) == 3 and x[2].isdigit() else 0))] if len(x) == 2 or x[2].isdigit() else x
    elif len(x) == 2 and all(t.isdigit() for t in x) and len(x[0]) == 1 and len(x[1]) == 2:
        x = [x[0] + x[1]]
    elif len(x) == 3 and x[1] in ("0", "oh", "o") and all(re.fullmatch("[1-9]", t) for t in x[::2]):
        x = [x[0] + "0" + x[2]]
    return int(x[0]) if len(x) == 1 and x[0].isdigit() else None


def mandarin_number(text):
    """A whole number label, never the start of a name like 十四号线."""
    m = re.fullmatch(r"(?:编号|編號)?\s*(\d{1,4}|[一二三四五六七八九十百两兩俩](?:\s*[一二三四五六七八九十百]){0,2})\s*[号號]?", text)
    if not m:
        return None
    if m[1].isdecimal():
        return int(m[1])
    names = tongue.known("zh").numbers
    said = tongue.plain(m[1])
    if pair := re.fullmatch(r"([二三四五六七八九]) 十 ([一二三四五六七八九])", said):
        return 10 * names[pair[1]] + names[pair[2]]
    return names.get(said)


def wraps(outer, group, order):
    """A web link around a same-name button (or a tab around a link) is one control. The inner one stays."""
    if not outer.get("web") or not outer["label"] or outer["role"] not in ("Hyperlink", "Button", "TabItem", "MenuItem"):
        return False
    return any(outer["label"] == r["label"] and r["role"] in ("Hyperlink", "Button") and r["role"] != outer["role"]
               and order.get(outer["id"], 0) < order.get(r["id"], 0)
               and (page.inside(r["at"], outer["at"]) or page.inside(outer["at"], r["at"])) for r in group)


class NumberPress(dict):
    """Keep the elements that proved a wrapper with this call, out of the step's recorded fields."""


def number_providers(s, n, sight):
    """None if another control could be meant. Only a proven parent can share the button's name."""
    target = s.marks.get(n)
    identity = target.get("id") if target else None
    order, providers = None, {}
    for rows in (s.marks, getattr(sight, "rows", {})):
        for row in rows.values():
            if not row or row is target or identity is not None and row.get("id") == identity:
                continue
            if mandarin_number((row.get("label") or "").strip()) != n:
                continue
            if rows is not s.marks and target and row.get("at") and target.get("at"):
                if order is None:
                    order = {r["id"]: i for i, r in enumerate(getattr(sight, "body", ()))}
                if row.get("id") in order and wraps(row, (target,), order):
                    # The layout also hides overlapping siblings. Only the accessibility tree can tell.
                    inner, outer = target.get("el"), row.get("el")
                    current = sight.rows.get(identity, {}).get("el")
                    if not inner or not outer or not current:
                        return None
                    try:
                        a = page.client()
                        if not a.CompareElements(inner, current) or a.CompareElements(inner, outer):
                            return None
                        if page.Page.part_of(a.RawViewWalker.GetParentElement(inner), row):
                            providers[identity], providers[row["id"]] = inner, outer
                            continue
                    except (page.comtypes.COMError, OSError, AttributeError, ValueError):
                        return None
            return None
    return providers


def same_providers(before, after):
    if before is None or after is None or before.keys() != after.keys():
        return False
    try:
        return all(page.client().CompareElements(el, after[i]) for i, el in before.items())
    except (page.comtypes.COMError, OSError, AttributeError, ValueError):
        return False


def plain_number(text):
    # A name in quotes, a question, a signed value or 14½ can all have become "click 14".
    clause = getattr(text, "original", text).rstrip(" \t\r\n.,;!，。；！…")
    said, where = tongue.flat(clause)
    core, start = tongue.known("zh").peel(said)
    if not core:
        return False
    # Allow a pause after 请 or before 谢谢, never inside the command. Keep any quotes and signs at the edges.
    end = start + len(core)
    left, right = where[start] if start else 0, where[end - 1] + 1 if end < len(said) else len(clause)
    return all(c.isalpha() or c.isdecimal() or c.isspace() or c in ",，" and not left <= i < right for i, c in enumerate(clause))


class Seen(Sight):
    """The window with a browser's own buttons in it. What others keep of a page lacks those, so they are read on their own."""
    since, at_ = None, 0.0       # since: which changes the window had announced when it was read

    def once(self):
        self.since, self.at_ = changes.mark(self.at["window_id"]), time.perf_counter()
        return super().once()

    def first(self):
        """The page has often been read while he was still talking."""
        if page.modern(self.at["window_id"]):
            since, at = changes.mark(self.at["window_id"]), time.perf_counter()       # before it is taken over: what changes from here on counts
            if self.still(4) and self.rows:
                self.since, self.at_ = since, at
                return self.frame()
        return self.steady()

    def recent(self, old=2):
        """The same, while the window announces no change. What only slides is announced by nobody, so ask Shown.spots about that."""
        return self if self.since and time.perf_counter() - self.at_ < old and changes.mark(self.at["window_id"]) == self.since else self.steady()


class Shown:
    """What is up now: numbers, or a grid."""

    only, auto, born, old = None, False, 0.0, ()         # which kind alone; came up by themselves; when; what the numbers before these were on

    def __init__(self, window, front):
        self.hwnd, self.app, self.front, self.grid = window.at["window_id"], getattr(window, "app", "") or "", front, None         # grid: the squares he went into, the whole window first
        self.frame = frame(self.hwnd)
        self.numbers, self.marks, self.place = {}, {}, None         # control -> number; number -> what it is on, as last seen; the page
        self.last = {}                      # number -> what it was on whenever it was last seen, also if it was away in between
        self.sight, self.at, self.laid, self.busy = None, [], None, False       # the last reading; where some of them were; what the numbers were put by; something is being pressed
        self.pressed, self.read = (0, 0.0), 0.0        # what was pressed last, and when; when it was read

    def his(self, n):
        """He had it pressed just now, and that is why Play says Pause."""
        return self.pressed[0] == n and time.time() - self.pressed[1] < 3

    def spots(self):
        """Where a few of them are right now. That something slides is announced by nobody."""
        out, some = [], list(self.marks.values())
        for m in some[::max(1, len(some) // 5)]:
            try:
                b = m["el"].CurrentBoundingRectangle
                out.append((b.left, b.top, b.right, b.bottom))
            except page.comtypes.COMError:
                out.append(None)
        return out


def says(row):
    return row["role"], row["label"]


def beside(row, line):
    """The words in its line, with how much higher or lower each stands: of ten buttons that all say Edit, they tell which is which. Without clocks and counters."""
    top = row["at"][1]
    return {(r["label"], round((r["at"][1] - top) / 3)) for r in line if r["label"] != row["label"] and r["at"][1] < row["at"][3] and r["at"][3] > top}


def alike(a, b):
    """The same words, or a button beside it that he has just pressed: "Like Maya's post" is "Liked Maya's post" now."""
    if a == b:
        return True
    (x, _, more), (y, _, rest) = a.partition(" "), b.partition(" ")
    x, y = sorted((x, y), key=len)
    return more == rest and len(x) > 2 and x.isalpha() and y.isalpha() and y.startswith(x) and len(y) - len(x) < 4


def swapped(was, now):
    """Is it in another line of the list now? Then most words beside it are others. What slides past at its side stands at another height, and does not count."""
    now = {x for x in now if any(abs(x[1] - y[1]) < 2 for y in was)}
    return bool(now) and 2 * sum(any(alike(a, b) and abs(h - k) < 2 for b, k in now) for a, h in was) < len(was)


def title(row):
    """Its name, or what the page's own code calls it, if that is a word: "trash-button" is one, "i7" is none."""
    return called(row) if row["label"] or re.search(r"[A-Za-z]{3}", row.get("hint") or "") else ""


def nameless(row):
    """Nobody has told what this does, not he and not the window."""
    return not title(row) and row["role"] not in FILL | SWITCH


def middle(b):
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def cell(b, k):
    """One of the nine squares, counted like a phone's keys."""
    x, y = (k - 1) % 3, (k - 1) // 3
    wide, high = (b[2] - b[0]) / 3, (b[3] - b[1]) / 3
    return b[0] + x * wide, b[1] + y * high, b[0] + (x + 1) * wide, b[1] + (y + 1) * high


def lay(marks, texts, box, k, big=1):
    """Where each number stands: in front of its control if that is free, else over it, else under a row of small icons, else on its corner. [(number, x, baseline)]"""
    step, taken, out, high, put = 4 * k, {}, [], 12 * k * big, {}

    def lines(a, b, x, y):                      # which squares of a fine raster it covers: a row of bits for each line
        if a > box[2]:
            return []
        left, x = max(0, int((a - box[0]) / step)), min(x, box[2])         # some pages have a line of text millions of pixels wide
        bits = (1 << max(1, int((x - box[0]) / step) + 1 - left)) - 1 << left
        return [(j, bits) for j in range(int(b / step), int(y / step) + 1)]

    def take(*rect):
        for j, bits in lines(*rect):
            taken[j] = taken.get(j, 0) | bits

    def within(x, y, wide):
        return min(max(x, box[0] + k), box[2] - wide - k), min(max(y, box[1] + k), box[3] - high - k)

    def held(x, y, wide):                       # put: the numbers that stand already, by where. How much of them it would cover: the digits are 9 high
        i, j = int(x // (40 * k)), int(y // high)
        return sum(max(0, min(x + wide, a + z) - max(x, a)) * max(0, 9 * k - abs(y - b)) for p in (i - 1, i, i + 1) for q in (j - 1, j, j + 1) for a, b, z in put.get((p, q), ()))

    def free(x, y, wide):
        return box[0] <= x and x + wide <= box[2] and box[1] <= y and not any(taken.get(j, 0) & bits for j, bits in lines(x, y, x + wide, y + high))
    for b in texts + [m["at"] for m in marks.values()]:
        if b[3] - b[1] < 70 * k:
            take(b[0] + 1, b[1] + 1, b[2] - 1, b[3] - 1)
    under = below(marks, free, box[3], high, k)
    for n, m in marks.items():
        l, t, r, b = m["at"]
        wide, large = 7.6 * k * big * len(str(n)), b - t >= 70 * k
        corner = (l + 3 * k, t + 2 * k) if large else (l - 3 * k, t - 5 * k)
        spots = [corner] if large else [] if m.get("tight") else [(l - wide - 3 * k, (t + b - high) / 2), (l, t - high - k)]
        place = next((q for q in spots if free(*q, wide)), None) or (under[n] if n in under and free(under[n][0], under[n][1] + 2 * k, wide) else None)
        if place:
            x, y = place
        else:                                   # nothing is free: the next corner. Always on its own control, and never on its lower edge, where it would look like the next line's
            low, end = b - 11 * k, r - wide - 3 * k if large else r - wide + 3 * k
            spots = [corner, *([(corner[0], corner[1] + high)] if large else []), (corner[0], low), (end, corner[1]), (end, low), ((l + r - wide) / 2, (t + b - high) / 2)]
            spots = [within(*q, wide) for q in spots]
            x, y = next((q for q in spots if not held(*q, wide)), None) or min(spots, key=lambda q: held(*q, wide))
        x, y = within(x, y, wide)
        put.setdefault((int(x // (40 * k)), int(y // high)), []).append((x, y, wide))
        take(x, y, x + wide, y + high)
        out.append((n, x, y + .84 * high))
    return out


def below(marks, free, floor, high, k):
    """The places under a toolbar's small icons, which a number on the corner would cover. The whole row or none of it, and only where nobody could take
    the numbers for those of something underneath: not in a table or a list, and with nothing else to press close below."""
    rows, out, small = {}, {}, [m["at"] for m in marks.values() if m["at"][3] - m["at"][1] < 70 * k]
    for n, m in marks.items():
        if m["at"][3] - m["at"][1] <= 26 * k:
            rows.setdefault((m["at"][1], m["at"][3]), []).append(n)
    for (t, b), row in rows.items():
        at = {n: marks[n]["at"] for n in row}
        left, right, sides = min(q[0] for q in at.values()), max(q[2] for q in at.values()), {(q[0], q[2]) for q in at.values()}
        if len(row) < 3 or b + 3 * k + high > floor or any(b <= q[1] < b + 3 * high and q[0] < right and left < q[2] or q[3] <= t and (q[0], q[2]) in sides for q in small):
            continue
        spots = sorted(((q[0] + q[2] - .63 * high * len(str(n))) / 2, .63 * high * len(str(n)), n) for n, q in at.items())
        if all(free(x, b + 4 * k, wide) for x, wide, _ in spots) and all(p[0] + p[1] + 2 * k <= q[0] for p, q in zip(spots, spots[1:])):
            out.update({n: (x, b + 2 * k) for x, _, n in spots})
    return out


class Digits:
    DO, PAGE = {"numbers"}, ("draw ready", "digits done")
    PROMPT = ""             # said in a few fixed ways, and none of them needs a model
    WHOLE = True            # what is typed is typed as he said it

    def __init__(self, host):
        self.host, self.lock, self.shown, self.gone = host, threading.RLock(), None, 0.0
        self.sent, self.seq, self.acks, self.outcome = {}, 0, {}, ""        # sent: what is on each monitor
        self.old = ()                           # what the numbers that have just gone were on
        self.big, self.keep, self.mark, self.acting = 1, None, None, False        # which of SIZES; {only, live} while they come back by themselves; where a drag begins; one of his orders is being carried out

    # ---- his words --------------------------------------------------------
    def quick(self, text, window):
        t, s = reflex.plain(text), self.shown
        for act, rule in (("show", SHOW), ("grid", GRID), ("hide", HIDE), ("keep", KEEP)):
            if rule.fullmatch(t):
                return dict(do="numbers", act=act, **(dict(grid=True) if act == "hide" and "grid" in t else {}))
        if m := ONLY.fullmatch(t) or s and JUST.fullmatch(t):
            kind = next(x for x in m.groups() if x)
            return dict(do="numbers", act="show", only=kind if kind in KINDS else "boxes")
        if (s or self.keep) and (m := SIZE.fullmatch(t)):
            return dict(do="numbers", act="size", way="bigger" if (m["a"] or m["b"] or m["c"]) in ("bigger", "larger", "small", "tiny") else "smaller")
        if not s and time.time() - self.gone > AFTER:
            return None
        if s and s.grid:
            if m := IN.fullmatch(" ".join(words.numbers(" ".join(words.SOUNDS.get(x, x) for x in t.split())))):      # into a square and back costs nothing, so "for" is four
                return dict(do="numbers", act="in", way=m[1].replace(" ", ""), more=True)
            if m := HERE.fullmatch(" ".join(words.numbers(t))):
                return dict(do="numbers", act="press", way=(m[1] or "").replace(" ", ""), more=True)
            for act, rule in (("press", THERE), ("mark", MARK), ("drop", DROP)):
                if m := rule.fullmatch(" ".join(words.numbers(t))):
                    return dict(do="numbers", act=act, way=(m["way"] or "").replace(" ", ""), **(self.how(m) if act == "press" else {}), more=True)
            return dict(do="numbers", act="back") if BACK.fullmatch(t) else None
        if re.fullmatch(r"(?:pick|choose) one", t):
            return None                             # "pick one for me" is no number
        far = lambda n: n is None or n > 999 and not (s and n in s.marks)       # "open 2024" is a folder, unless there is such a number
        asked = getattr(getattr(self.host, "terppilot", None), "open", False) or (self.keep or getattr(s, "auto", False)) and words.offers(getattr(getattr(self.host, "s", None), "saying", "") or "")      # numbers that are always there: "how many people?" was not about them
        if s and tongue.code == "zh":
            # The translator keeps the name after 点击 intact. Only the overlay knows it can be a number.
            right = t.startswith("right click ")
            click = right or t.startswith("click ")
            n = mandarin_number(t.removeprefix("right click " if right else "click "))
            if not far(n) and (click or not asked and n in s.marks):
                if not plain_number(text) or (providers := number_providers(s, n, getattr(s, "sight", None))) is None:
                    return dict(do="numbers", act="unclear", more=True)   # no fall-through to a button named 十四号
                step = NumberPress(do="numbers", act="press", n=n, overlay=getattr(s, "born", 0) if n in s.marks else None,
                                   more=True, **(dict(how="right") if right else dict(verb="click")))
                step.providers = providers
                return step
        loose = NAMED.search(t)
        if (m := PRESS.fullmatch(NAMED.sub(lambda m: words.SOUNDS[m[1]], t))) and not far(n := number(m[2])):
            return dict(do="numbers", act="press", n=n, verb=m[1], **(dict(more=True) if loose else self.more(n)))
        if s and not asked and (n := self.meant(t)) in s.marks:         # after a question of ours it is his answer
            return dict(do="numbers", act="press", n=n, more=True)
        if not MAYBE.fullmatch(t) and (m := MIS.fullmatch(t)) and (n := self.meant(m[1], True)):
            return dict(do="numbers", act="press", n=n, more=True)
        if (m := POKE.fullmatch(t)) and not far(n := self.meant(m["n"], True)):
            return dict(do="numbers", act="press", n=n, **self.how(m), **(dict(pick=m["pick"], more=True) if m["pick"] else {} if m["n"] in HEARD else self.more(n))) if not m["pick"] or m["how"] == "right" else None
        if (m := DRAG.fullmatch(t)) and (two := self.two(m[2], m[1] == "drop")):
            return dict(do="numbers", act="drag", n=two[0], to=two[1], **self.more(two[1]))
        if not FILLS.match(t):
            return None
        if LATER.search(text):
            return None                             # is it a box, or are these his words?
        if (m := TYPE.search(text)) and not far(n := number(m[2])):
            return dict(do="numbers", act="fill", n=n, value=m[1].strip(' "\u201c\u201d'), **self.more(n))
        if (m := SET.search(text)) and not far(n := number(m[1])):
            return dict(do="numbers", act="fill", n=n, value=m[2].strip(' "\u201c\u201d'), more=True)
        return None

    @staticmethod
    def how(m):
        return dict(how="hover") if m["over"] else dict(how=m["how"]) if m["how"] != "left" else {}

    def meant(self, text, heard=False):
        """The number these words are, and nothing else. heard: also what sounds like one, if there is such a number and nothing here is called that."""
        if m := re.fullmatch(N, text):
            return number(m[1])
        s, n = self.shown, HEARD.get(text) if heard else None
        return n if s and n in s.marks and not any((m["label"] or "").strip().casefold() == text for m in s.marks.values() if m) else None

    def two(self, text, dropped=False):
        """"5 to 12", "five onto twelve", also "for to ate" and "5 2 12"."""
        x, plain = text.split(), ("on", "onto", "into", "in") if dropped else ("to", "onto", "on", "into", "over")
        for i in sorted(range(1, len(x) - 1), key=lambda i: x[i] not in plain):          # "thirty two to seven": the two is no "to" where there is one
            if x[i] not in plain and (dropped or x[i] not in ("too", "two", "2")):
                continue
            rest = re.sub(r"^(?:top of |to )?(?:the )?", "", " ".join(x[i + 1:])) or x[-1]
            a, b = self.meant(" ".join(x[:i]), True), self.meant(rest, True)
            if a is not None and b is not None and (x[i] not in ("too", "two", "2") or self.shown and a in self.shown.marks and b in self.shown.marks):
                return a, b
        return None

    def more(self, n):
        """"Click twenty" may go on as "twenty three", if there is a 23: then he gets the time to say it."""
        s = self.shown
        far = 100 if n and n % 100 == 0 else 10 if n >= 20 and n % 10 == 0 else 0
        return dict(more=True) if s and any(m != n and (str(m).startswith(str(n)) or 0 < m - n < far) for m in s.marks) else {}

    def around(self):
        s, text = self.shown, getattr(self.host, "said", "") or ""
        said = words.numbers(text)
        if not s or s.grid:
            return ""
        if m := MAYBE.fullmatch(" ".join(words.clean(text))):         # it may also be the beginning of a sentence, so this is nothing to press at once
            said.append(words.DIGITS[words.SOUNDS[m[1]]])
        lines = [f'{n} is {m["role"].lower()} {json.dumps(title(m)[:60], ensure_ascii=False)}' for n, m in list(s.marks.items()) if str(n) in said]
        return "Small numbers lie over the controls of this window, and he goes by them. They are not your ids: " + "; ".join(lines) if lines else ""

    # ---- what he asked for ------------------------------------------------
    def serve(self, step, window):
        self.outcome, self.acting = "", True
        try:
            return self.order(step, window, step.get("act") or "press")
        finally:
            self.acting = False

    def order(self, step, window, act):
        if act == "unclear":
            raise Trouble("That number is unclear. Hide numbers and say the control's name.")
        if act == "hide":
            if not self.shown and not self.keep:
                raise Trouble("no numbers are showing")
            self.keep, self.mark = self.keep if step.get("grid") else None, None
            return self.hide()
        if act == "size":
            return self.resize(step.get("way") == "bigger")
        if window is None:
            raise Trouble("no window is open in front")
        if act in ("show", "grid"):
            if self.keep and act == "show":
                self.keep["only"] = step.get("only")
            return self.show(window, act == "grid", step.get("only"))
        if act == "keep":
            return self.stay(window)
        s = self.shown
        if "overlay" in step and (not step["overlay"] or not s or s.grid or s.born != step["overlay"]):
            raise Trouble(STALE)
        if not s or window.at["window_id"] != s.hwnd or frame(s.hwnd) != s.frame and s.grid:
            self.hide(True)
            raise Trouble(STALE)
        try:
            return self.on_grid(s, act, str(step.get("way") or ""), window, step.get("how")) if s.grid else self.on_number(s, int(step["n"]), step, window)
        except PermissionError as e:
            raise No(str(e))
        except His as e:                        # the long way tells him what to do, and waits for him
            raise Unsure(str(e))

    def told(self, step):
        return dict(show="Numbers are on", grid="Grid is on", hide="Took the numbers away", keep="Numbers stay on", size="Changed the size of the numbers").get(step.get("act"), "Done")

    def show(self, window, grid=False, only=None, auto=None):
        """auto: the "keep" that this is for. Then nobody said anything, and a window without controls simply has none."""
        with self.lock:
            if auto and (self.keep is not auto or self.shown):
                return False
            self.hide()
            s = Shown(window, getattr(self.host.desktop, "front", None))
            s.only, s.auto = only, bool(auto)
            sight = self.sight(s, True)
            if s.only and not grid:
                if not self.take(s, sight):
                    if auto:
                        return False
                    raise Trouble(f"there are no {s.only} here to put a number on")
            elif grid or not self.take(s, sight) or sight.canvas and not any(m["web"] for m in s.marks.values()):     # a page that paints itself: the browser's own buttons are not what he wants
                if auto:
                    return False
                s.grid, s.marks = [sight.canvas or native.inside(s.hwnd)], {}
            s.old = self.old if auto else ()
            self.shown = s
            try:
                if not auto:
                    self.host.terppilot.check()        # "stop" while the window was being read: then nothing comes up any more
                there = self.paint(s, sight, wait=True)
            except BaseException:
                self.hide()
                raise
            if not there:
                self.hide()
                raise Trouble("the drawing window did not answer")
            s.born = time.time()
        threading.Thread(target=self.watch, args=(s,), daemon=True).start()
        if not auto:                            # else it would be said about something he asked for meanwhile
            self.outcome = "Grid is on." if s.grid else f"{len(s.marks)} numbers are on{f' the {s.only}' if s.only else ''}."
        return None

    def hide(self, late=False):
        """late: not because he said so, so "click 14" is still answered for a while."""
        with self.lock:
            if s := self.shown:                 # one that was up for a moment only: he may still go by those before it
                self.old = (s.marks, *(s.old if time.time() - s.born < NEW else ())) if late else ()
            self.gone = time.time() if late and (self.shown or time.time() - self.gone < AFTER) else 0.0
            self.shown = None
            self.push({}, [])

    def resize(self, up):
        at = self.big + (1 if up else -1)
        if not 0 <= at < len(SIZES):
            return f"They do not get any {'bigger' if up else 'smaller'}."
        with self.lock:
            self.big = at
            if s := self.shown:
                s.laid = None
                self.paint(s, s.sight)
        self.outcome = f"The numbers are {'bigger' if up else 'smaller'} now."

    # ---- kept on ----------------------------------------------------------
    def stay(self, window):
        """From now on they come back by themselves. Those he sees now stay as they are."""
        s = self.shown
        if not s or s.grid or window.at["window_id"] != s.hwnd:
            self.show(window)
            s = self.shown
        if not self.keep:
            self.keep = dict(only=s and s.only, live=bool(self.host.live))         # live: they go when he hangs up, and come back with the next call
            threading.Thread(target=self.again, args=(self.keep,), daemon=True).start()
        self.outcome = "Numbers stay on until you say hide the numbers."

    def rests(self, mine):
        return mine["live"] and not self.host.live

    def again(self, mine):
        """Brings them back: in the next window, on the next page, after a press. A window that has none is asked less and less often."""
        page.client()
        last, due, wait = None, 0.0, 1
        while self.keep is mine:
            time.sleep(.15)
            front, now = getattr(self.host.desktop, "front", None), time.perf_counter()
            if front != last:
                last, due, wait = front, 0.0, 1
            if self.shown or self.acting or not front or now < due or self.rests(mine):
                continue
            try:
                if self.host.desktop.private(front) or gaming.closed(front):
                    there = False
                else:
                    window = self.host.desktop.current()
                    there = bool(window) and window.at["window_id"] == front and self.show(window, only=mine["only"], auto=mine) is None
            except Exception as e:              # it is closing, or still coming up
                self.host.log("numbers", trouble=repr(e)[:200])
                there = False
            due, wait = (0.0, 1) if there else (time.perf_counter() + wait, min(15, 2 * wait))

    # ---- numbers ----------------------------------------------------------
    def sight(self, s, first=False):
        s.frame, sight = frame(s.hwnd), Seen(self.host.hands, s.hwnd, s.app)
        sight = sight.first() if first else sight.steady()
        s.sight = sight.read() if page.modern(s.hwnd) and not sight.rows else sight         # a page that is just coming up
        return s.sight

    def scale(self, s):
        x, y = middle(s.frame)
        return next((z["scale"] for z in self.host.screens() if z["x"] <= x < z["x"] + z["w"] and z["y"] <= y < z["y"] + z["h"]), 1.0)

    def take(self, s, sight):
        """The controls as they are now. Each keeps its number, a new one gets a new number. Nothing if there are none."""
        now, box, k, combos = time.time(), s.frame, self.scale(s), [r["at"] for r in sight.rows.values() if r["role"] in ("ComboBox", "Spinner")]

        def counts(r):
            x, y = middle(r["at"])              # a window's own Close stands at its top, that of a dialog further down
            if r["role"] not in (KINDS[s.only] if s.only else COUNT) or not r["enabled"] or sight.his(r) or not r["web"] and r["label"] in CAPTION and y < box[1] + 48 * k or r["web"] and r["role"] in ROWS and r["selected"] is None:
                return False
            if r["at"][2] - r["at"][0] < 5 or r["at"][3] - r["at"][1] < 5 or not (box[0] <= x < box[2] and box[1] <= y < box[3]):
                return False
            if r["role"] in ("Edit", "Button") and any(page.inside(r["at"], b) for b in combos):
                return False                    # the parts of a drop-down
            top = u.WindowFromPoint(w.POINT(int(x), int(y)))        # another window may lie over it
            return not top or u.GetAncestor(top, 2) == s.hwnd or u.GetWindow(w.HWND(u.GetAncestor(top, 2)), 4) == s.hwnd
        rows = sorted((r for r in sight.rows.values() if "at" in r and counts(r)), key=lambda r: (bool(sight.doc) and not r["web"], round(middle(r["at"])[1] / (14 * k)), r["at"][0]))
        same, lines = {}, {}
        for r in rows:
            same.setdefault(r["label"], []).append(r)
        order = {r["id"]: i for i, r in enumerate(sight.body)}         # a page lists what holds something before what is in it
        double = {o["id"] for group in same.values() if len(group) > 1 for o in group if wraps(o, group, order)}
        rows, high = [r for r in rows if r["id"] not in double], 40 * k
        for r in sight.body:
            if "at" in r and re.search(r"[^\W\d_]{3}", r["label"]) and r["at"][3] - r["at"][1] < high:
                for j in range(int(r["at"][1] // high), int(r["at"][3] // high) + 1):
                    lines.setdefault(j, []).append(r)
        marks = {}
        for r in rows:                          # what the page says first, then the browser's own
            n = s.numbers.setdefault(r["id"], len(s.numbers) + 1)
            was = s.last.get(n)
            near = beside(r, [t for j in range(int(r["at"][1] // high), int(r["at"][3] // high) + 1) for t in lines.get(j, ())]) if len(same[r["label"]]) > 1 and r["at"][3] - r["at"][1] < high else set()
            changed = was["changed"] if was else 0.0
            if was and (says(was) != says(r) and not s.his(n) or says(was) == says(r) and swapped(was["near"], near)):       # lists hand their buttons on to the next row
                changed = now
            s.last[n] = marks[n] = dict(r, near=near, changed=changed, tight=bool(sight.doc) and not r["web"])         # in a browser's own bar "in front" is on top of the next button
        s.marks, s.place = dict(sorted(marks.items())), (sight.url.split("#")[0], next((t["id"] for t in sight.tabs if t["selected"]), None))
        s.at, s.read = s.spots(), sight.at_
        return s.marks

    def look(self, s):
        """Reads the window again. Nothing if it is another page by now."""
        place, sight = s.place, self.sight(s)
        if not self.take(s, sight) or s.place != place:
            return None
        self.paint(s, sight)
        return sight

    def on_number(self, s, n, step, window):
        to = step.get("to") if step.get("act") == "drag" else None
        if n == to:
            raise Trouble("that is the same number twice")
        with self.lock:
            sight, rows = self.sure(s, [n] if to is None else [n, int(to)])
            if "overlay" in step and (s is not self.shown or not same_providers(getattr(step, "providers", None), number_providers(s, n, sight))):
                raise Trouble(STALE)
            s.busy = True                       # nobody else reads the window meanwhile
        try:
            return self.do(s, rows[0], sight, step, window, n) if to is None else self.drag(s, rows, sight, window, (n, int(to)))
        except Stop as e:                       # the hands look at it once more, and it says something else
            raise Trouble(STALE) if str(e).startswith("that control ") else e
        finally:
            s.busy, s.read = False, 0.0         # what came of it is on the glass soon

    def sure(self, s, ns):
        """What these numbers are on, read again. Raises if one of them is not what he read it on."""
        was, sight = [s.marks.get(n) for n in ns], None
        if missing := [n for n in ns if n and n not in s.numbers.values()]:
            raise Trouble(f"there is no number {missing[0]} here")
        if all(ns):
            old = s.sight
            sight = old if old.recent() is old and old.at_ == s.read and s.spots() == s.at else self.look(s)
            if not sight:
                self.hide(True)
        rows = [s.marks.get(n) for n in ns]
        for n, then, now in zip(ns, was, rows):
            if not then or not sight or not now or says(then) != says(now) and not s.his(n) or time.time() - now["changed"] < KEEN:
                raise Trouble(STALE)
            if s.auto and time.time() - s.born < NEW and any(n in x and says(x[n]) != says(now) for x in s.old):
                raise Trouble("New numbers have just come up, so look again")
        return sight, rows

    def do(self, s, row, sight, step, window, n=0):
        """The control is found and is the one he meant. The hands do the rest, and ask what they always ask."""
        verb, on, L, name = step.get("verb"), row["selected"], self.host.terppilot, f"number {n}" if n else "that spot"
        sight.quit = lambda: L.halted           # a page that waits for something hears "stop", too
        window, id = (sight, row["id"]) if hasattr(window, "tap") else (window, self.classic(row, window))
        said = title(row)[:60] or name
        if step.get("how"):
            return self.poke(s, step["how"], row, sight, window, id, (n, name, said), step.get("pick"))
        if step.get("act") == "fill":
            old = str(row["value"] or "")
            L.act(dict(do="set", id=id, value=step["value"], **(dict(add=True) if row["role"] == "Edit" and len(old) > 60 else {})), window)     # more than a few words are his, and stay
            s.pressed, self.outcome = (n, time.time()), f"Filled in {said}."
            return None
        if row["role"] == "ComboBox":
            names = sight.options.get(row["id"]) or []
            return f"That is a list{': ' + ', '.join(names[:8]) + (' and more' if len(names) > 8 else '') if names else ''}. Say: set {n} to one of them." if n else "That is a list. Say what to choose in it."
        if on is not None and verb in ("check", "tick", "untick", "uncheck") and bool(on) == (verb in ("check", "tick")):
            self.outcome = f"{said} was {'on' if on else 'off'} already."
            return None
        go = dict(do="click", id=id)
        if nameless(row):
            go["careful"] = f"Press {name}, a {row['role'].lower()} without a name"
        before, had, s.pressed = self.state(sight), L.pressed, (n, time.time())
        L.act(go, window)
        s.pressed, end, self.outcome = (n, time.time()), time.perf_counter() + 1.5, f"Pressed {said}."
        while time.perf_counter() < end:
            L.check()
            try:
                sight.steady()
                if self.state(sight) != before:
                    break
            except Exception:                   # it closed, or another page is coming
                return None
            time.sleep(.05)
        else:
            return f"I pressed {said}, but nothing in the window changed."
        try:
            return L.honest() if L.pressed and L.pressed is not had and L.pressed.complaint(window if window is sight else window.read(), "few") else None
        except Stop:                            # it closed meanwhile
            return None

    @staticmethod
    def state(sight):
        return sight.url, sight.title, [(r["id"], r["label"], r["value"], r["selected"], r["focused"]) for r in sight.body[:300]], len(sight.rows)

    @staticmethod
    def guard(window, rows=None):
        """What TerpPilot.act looks at before every press, and a drag does not."""
        if handover.above(window.at.get("pid")):
            raise His("admin")
        if hasattr(window, "tap"):
            if (rows is None or any(r["web"] for r in rows)) and overlay.puzzle(window.body):
                raise His("human")
            if any(window.his(r) for r in rows or ()):
                raise His()

    def poke(self, s, how, row, sight, window, id, names, pick=None):
        """Presses that are more than a click. strokes.py does them, and asks as before a click."""
        L, (n, name, said) = self.host.terppilot, names
        self.guard(window, [row])
        if how == "right" and (pick or not hasattr(window, "tap")):      # a classic window's menu closes again once it is read, so he hears what is in it
            L.act(dict(do="menu", id=id, path=[pick] if pick else []), window)
            self.outcome = f"Chose {pick} for {said}." if pick else f"Right clicked {said}."
            return None
        go, before = dict(do="drag", act=how, at=id), self.state(sight)
        if nameless(row) and how in ("double", "middle"):
            go["careful"] = f"{how.capitalize()} click {name}, a {row['role'].lower()} without a name"
        s.pressed = (n, time.time()) if how == "double" else s.pressed
        L.serve(go, window)
        self.outcome = f"The pointer is on {said}." if how == "hover" else f"{how.capitalize()} clicked {said}."
        end = time.perf_counter() + .8
        while how == "right":
            L.check()
            try:
                sight.steady()
                if self.state(sight) != before:
                    break
            except Exception:                   # another page is coming
                break
            if time.perf_counter() > end:
                return f"I right clicked {said}, but I see no menu."
            time.sleep(.05)
        return None

    def drag(self, s, rows, sight, window, ns):
        """One onto the other. strokes.py asks when what lies there deletes, sends or buys, and looks whether anything came of it."""
        names = [title(r)[:60] or f"number {n}" for r, n in zip(rows, ns)]
        if hasattr(window, "tap"):
            sight.quit, window, ids = lambda: self.host.terppilot.halted, sight, [r["id"] for r in rows]
        else:
            ids = [self.classic(r, window) for r in rows]
            if self.classic(rows[0], window) != ids[0]:         # a line came in between, and all numbers moved
                raise Trouble(STALE)
        self.guard(window, rows)
        go = {"do": "drag", "from": ids[0], "to": ids[1]}
        if nameless(rows[1]):
            go["careful"] = f"Drop that on number {ns[1]}, a {rows[1]['role'].lower()} without a name"
        self.host.terppilot.serve(go, window)
        self.outcome = f"Dragged {names[0]} to {names[1]}."

    @staticmethod
    def classic(row, window):
        """The number the hands know this control by. They count the controls of a classic app in their own way."""
        near = lambda f: all(abs(a - b) < 5 for a, b in zip(middle(row["at"]), (f["x"] + f["w"] / 2, f["y"] + f["h"] / 2)))
        same = [i for i, r in window.read().rows.items() if r.get("frame") and near(r["frame"]) and (r["role"], (r.get("label") or "").strip()) == (row["role"], row["label"])]
        if len(same) != 1:
            raise Trouble(f"I cannot get hold of {row['label'][:60] or 'that one'} in this window")
        return same[0]

    # ---- the grid ---------------------------------------------------------
    def on_grid(self, s, act, way, window, how=None):
        if act == "back":
            s.grid = s.grid[:-1] or s.grid
            self.outcome = "One step back."
            return self.paint(s) and None
        at = s.grid[-1]
        for k in way:
            at = cell(at, int(k))
        if act == "in":
            if min(at[2] - at[0], at[3] - at[1]) < SMALL * self.scale(s):
                return "It does not get any smaller. Say click."
            s.grid, self.outcome = s.grid + [at], "Went into that square."
            return self.paint(s) and None
        x, y = middle(at)
        if act == "mark":
            self.mark = dict(hwnd=s.hwnd, frame=s.frame, at=(x, y), on=self.lies(self.sight(s), window, x, y), when=time.time())
            s.grid, self.outcome = s.grid[:1], "Marked. Now go to where it belongs and say drop it here."
            return self.paint(s) and None
        if act == "drop":
            return self.drop(s, x, y, window)
        sight = self.sight(s)
        hits = [r for r in sight.rows.values() if "at" in r and r["role"] in COUNT and r["enabled"] and r["at"][0] <= x < r["at"][2] and r["at"][1] <= y < r["at"][3]]
        row = min(hits, key=lambda r: (r["at"][2] - r["at"][0]) * (r["at"][3] - r["at"][1]), default=None)
        if row:
            back = self.do(s, row, sight, dict(verb="click", how=how), window)
        elif how:
            self.guard(window)
            go = dict(do="drag", act=how, at=self.part(s, x, y))
            if how != "hover" and self.wordless(window, x, y):
                go["careful"] = f"{how.capitalize()} click that spot, which has no words on it"
            elif how in ("double", "middle") and (what := self.plain(sight, window, x, y, how)):
                go["careful"] = what
            back, self.outcome = self.host.terppilot.serve(go, window), "The pointer is there." if how == "hover" else f"{how.capitalize()} clicked there."
        else:
            back = self.painted(window, x, y)
        self.hide()                             # it has done its work, and what came of it lies under it
        return back

    @staticmethod
    def part(s, x, y):
        """A place as strokes.py takes it: in thousandths of the window."""
        l, t, r, b = s.frame
        return [1000 * (x - l) / (r - l), 1000 * (y - t) / (b - t)]

    @staticmethod
    def lies(sight, window, x, y):
        """What is there, the smallest first: its kind and its words."""
        rows = [r for r in (*sight.rows.values(), *(getattr(window.look(), "painted", None) or {}).values()) if "at" in r and r["at"][0] <= x < r["at"][2] and r["at"][1] <= y < r["at"][3]]
        return [says(r) for r in sorted(rows, key=lambda r: (r["at"][2] - r["at"][0]) * (r["at"][3] - r["at"][1]))[:3]]

    @staticmethod
    def wordless(window, x, y):
        """A spot in a picture that nothing is written on. Nobody can tell what lies there, so he is asked."""
        rows = getattr(window.look(), "painted", None)
        return bool(window.blind or rows) and not any(r["label"] and r["at"][0] <= x < r["at"][2] and r["at"][1] <= y < r["at"][3] for r in window.rows.values() if "at" in r)

    def plain(self, sight, window, x, y, how):
        """What to ask before such a press where no control is. Many a page makes its buttons of plain text, so the words there are weighed like a button's."""
        there = sorted((r for r in [*sight.body, *sight.rows.values()] if "at" in r and r["at"][0] <= x < r["at"][2] and r["at"][1] <= y < r["at"][3]), key=lambda r: (r["at"][2] - r["at"][0]) * (r["at"][3] - r["at"][1]))
        if not hasattr(window, "tap") and any(r["role"] == "Document" for r in there):          # the paper of a text program: there it marks a word
            return None
        text = next((" ".join(r["label"].split())[:120] for r in there if (r["label"] or "").strip() and r["role"] not in BOXES), "")
        if not text:
            return f"{how.capitalize()} click that spot, which has no words on it"
        what = self.host.terppilot.risk(dict(do="point", target=text), window) if len(text.split()) <= 8 or STRONG.match(text) or FIRST.search(text) else None
        return what and f"{how.capitalize()} click {what}"

    def drop(self, s, x, y, window):
        """The second half of a drag: from the marked spot to this one. What he marked has to be there still."""
        m = self.mark
        if not m or m["hwnd"] != s.hwnd or m["frame"] != s.frame or time.time() - m["when"] > KEPT:
            self.mark = None
            raise Trouble("Nothing is marked in this window, so go to what you want to move and say drag from here")
        if self.lies(self.sight(s), window, *m["at"]) != m["on"]:
            self.mark = None
            raise Trouble("What you marked has changed, so nothing was moved. Mark it again")
        self.guard(window)
        go = {"do": "drag", "from": self.part(s, *m["at"]), "to": self.part(s, x, y)}
        if self.wordless(window, x, y):
            go["careful"] = "Drop that on a spot with no words on it"
        back = self.host.terppilot.serve(go, window)
        self.mark, self.outcome = None, "Dropped it there."
        self.hide()
        return back

    def painted(self, window, x, y):
        """A spot in a picture. With words on it these are weighed like a button's, without any he is asked."""
        window.look()
        look = window.sight if window.painted else None
        if not look:
            raise Trouble("there is nothing there that I can press")
        look.whole(window.painted)
        step = dict(do="point", target="that spot", at=[(x - look.corner[0]) / look.k, (y - look.corner[1]) / look.k])
        try:
            row = look.spot(step, window.painted)
        except ValueError as e:
            raise Trouble(str(e))
        said = row["label"] or row["value"]
        step.update(target=said[:80]) if said else step.update(careful="Press that spot, which has no words on it")
        self.host.terppilot.act(step, window)
        self.outcome = f"Pressed {step['target']}."

    # ---- on the glass -----------------------------------------------------
    def paint(self, s, sight=None, wait=False):
        """One small number for each control, or the lines of the grid, on the monitors they are on."""
        big, screens = SIZES[self.big] * access.large(), self.host.screens()
        marks, lines, size = {}, [], 12 * big
        at = lambda x, y: next((z for z in screens if z["x"] <= x < z["x"] + z["w"] and z["y"] <= y < z["y"] + z["h"]), None)
        if s.grid:
            l, t, r, b = s.grid[-1]
            n = 3 if min(r - l, b - t) / 3 >= SMALL * self.scale(s) else 1        # the last square has only its middle marked, where the press goes
            lines = [[l + i * (r - l) / n, t, l + i * (r - l) / n, b] for i in range(n + 1)] + [[l, t + i * (b - t) / n, r, t + i * (b - t) / n] for i in range(n + 1)]
            size = min(17 * big, .85 * min(r - l, b - t) / n / self.scale(s))
            for k in range(1, 10) if n == 3 else "+":
                x, y = middle(cell(s.grid[-1], k) if n == 3 else s.grid[-1])
                if z := at(x, y):
                    marks.setdefault(z["id"], []).append((k, x - .3 * size * z["scale"], y + .36 * size * z["scale"]))
            if (m := self.mark) and m["hwnd"] == s.hwnd and m["frame"] == s.frame and (z := at(*m["at"])):         # where the drag begins
                marks.setdefault(z["id"], []).append(("+", m["at"][0] - .3 * size * z["scale"], m["at"][1] + .36 * size * z["scale"]))
        else:
            by = {n: m["at"] for n, m in s.marks.items()}, [r["at"] for r in sight.body if r["role"] == "Text"], s.frame
            if by == s.laid and self.sent and not wait:
                return True                     # nothing has moved
            s.laid = by
            for n, x, y in lay(s.marks, by[1], s.frame, self.scale(s), big):
                if z := at(x, y):
                    marks.setdefault(z["id"], []).append((n, x, y))
        return self.push(marks, lines, screens, wait, size)

    def push(self, marks, lines, screens=(), wait=False, size=12):
        """Each monitor gets all of its own at once, in its own pixels. wait: until the numbers are really there."""
        now = {}
        for z in screens:
            if mine := marks.get(z["id"]):
                now[z["id"]] = dict(size=round(size, 1), marks=[[n, round(x - z["x"], 1), round(y - z["y"], 1)] for n, x, y in mine],
                                    lines=[[round(v - z["xy"[i % 2]], 1) for i, v in enumerate(q)] for q in lines])
        self.acks, waits = {}, []
        for id in {*now, *self.sent}:
            m = now.get(id)
            if m == self.sent.get(id) and not wait:
                continue
            self.seq += 1
            if m:
                self.host.shell("show-overlay", screen=id)
                waits.append(self.acks.setdefault(self.seq, threading.Event()))
            self.host.push(t="draw", op="digits", screen=id, seq=self.seq, **(m or dict(marks=[], lines=[])))
        self.sent = now
        return not wait or bool(waits) and all(x.wait(2) for x in waits)

    def clicked(self, d):
        """Word from a drawing page."""
        if d["t"] == "digits done":
            if d.get("seq") in self.acks:
                self.acks[d["seq"]].set()
        elif self.sent.get(d.get("screen")):    # it was opened again
            self.host.push(t="draw", op="digits", screen=d["screen"], seq=0, **self.sent[d["screen"]])

    # ---- as long as they are up -------------------------------------------
    def watch(self, s):
        """The numbers go with their controls, and go away with the window. While something slides they are off."""
        page.client()
        due, took, hwnd = 0.0, 0.0, w.HWND(s.hwnd)
        while self.shown is s:
            time.sleep(.1)
            there = u.IsWindow(hwnd) and u.IsWindowVisible(hwnd) and not u.IsIconic(hwnd) and getattr(self.host.desktop, "front", None) == s.front
            mark = changes.mark(s.hwnd) if there else None          # not under the lock: a window that hangs answers late
            with self.lock:
                if self.shown is not s:
                    return
                if not there or s.grid and frame(s.hwnd) != s.frame or self.keep and self.rests(self.keep):
                    return self.hide(True)
                if s.grid or s.busy:
                    continue
                if (spots := s.spots()) != s.at:
                    s.at, due = spots, 0.0
                    self.push({}, [])
                    continue
                now = time.perf_counter()
                if now < due or self.sent and mark and mark == s.sight.since and now - s.read < max(2, 20 * took):
                    continue
                try:
                    if not self.look(s):
                        return self.hide(True)
                except Exception as e:              # it is closing, or in the middle of something: look again
                    self.host.log("numbers", trouble=repr(e)[:200])
                took = time.perf_counter() - now
                due = now + max(.4, 6 * took)       # a page that never rests is read a sixth of the time at most

    # ---- the end ----------------------------------------------------------
    def busy(self):
        return bool(self.shown) and not (self.keep and not self.shown.grid)        # what he wants to keep is nothing that "stop" ends

    def stop(self):
        """At once: somebody may be reading a slow window under the lock, and everything else that has to stop comes after this. Numbers that he keeps on stay."""
        self.mark = None
        if self.shown and not (self.keep and not self.shown.grid):
            self.shown, self.gone = None, 0.0
            threading.Thread(target=self.wipe, daemon=True).start()

    def wipe(self):
        with self.lock:
            if not self.shown:                  # he may have asked for new ones meanwhile
                self.push({}, [])

    def close(self):
        self.shown = self.keep = None
