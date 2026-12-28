"""Scrolling by an amount, sideways, and in one part of a window: "scroll down three pages", "scroll left a bit", "scroll the sidebar down", "scroll the list down
until you see Kim". Right after it "a little more", "too far" and "back up a bit" go on from there.

A plain "scroll down" stays with reflex.py, and what goes on by itself with roll.py. The part is asked to scroll, and says where it is. One that cannot be asked gets
turns of the wheel, sent to its window only, and what stands in it tells whether it moved. Nothing is ever pressed, and no model is asked.
"""
import contextlib
import re
import time
from collections import namedtuple

import gaming
import knobs
import native
import page as pages
import reflex
import words
from native import u, w
from page import comtypes                   # through there, because it first says how this program uses threads
from pc import Trouble
from pilot import Unsure

SCREEN, LITTLE, LOT = .85, .3, 3            # how much of what shows is one page (a line or two stays, so he finds his place), "a bit" of it, and how many pages "a lot" is
FRESH, LONGEST, MOST = 60, 25, 50           # seconds "a little more" means the last scroll; seconds to look for words; pages at once
OTHER = dict(down="up", up="down", left="right", right="left")
EDGE = dict(down="the bottom", up="the top", left="the left edge", right="the right edge")
Last = namedtuple("Last", "window step when")

# ---- his words --------------------------------------------------------------
BIT = r"(?:just )?(?:(?:a|1) )?(?:(?:little|tiny|wee|small|teeny) )?(?:bit|tad|little|smidge|touch|notch|nudge)|slightly"
ON = r"(?: (?:more|further|farther))?"
NOUN = r"list|sidebar|side ?bar|side panel|side menu|side|navigation|nav|menu|pane|panel|column|table|grid|tree|chat|conversation|messages|box|section|area|half|part"
SIDE = r"left|right|top|bottom|upper|lower"
NAME = r"(?:(?!(?:of|to|in|on|and|or|then|until|till|down|up|left|right|top|bottom|upper|lower|the|a|by|for|with|from|at|that|page|all|reasons?)\b)[\w']+ ){0,3}?"
WHOLE = r"(?:page|screen|window|website|site|document|main (?:part|page|area|window|pane|panel|content|view)|middle|content)"
WAY = r"downwards?|upwards?|sideways|down|up|left|right"
PIECES = [(name, re.compile(rf"(?:{rule})(?= |$)")) for name, rule in (
    ("far", r"all the way(?: over)?|as far as (?:it|you) (?:goes|can go|can|will go)"),
    ("edge", r"(?:back )?(?:down |up )?(?:to|until|till|til) the (?:very )?(?P<edge>top|bottom|end|start|beginning)(?= of |$)"),
    ("far way", r"(?:over )?to the (?:far|very) (?P<w2>left|right)(?! (?:hand|side|pane|panel|column))"),
    ("big", r"way(?= (?:further |back )?(?:down|up|left|right)\b)"),
    ("way", rf"(?:(?:further|farther|back|over|right(?= (?:further |back )?(?:down|up)\b)) )*(?:(?:to|towards) the (?P<w1>left|right)(?! (?:hand|side|pane|panel|column|half|list|menu)\b)|(?P<w0>{WAY}))(?: (?:further|farther))?"),
    ("half", r"(?:by )?(?:(?:a|1) )?half(?: of)?(?: (?:a|the|1))? ?(?:page|screen|screenful|window)" + ON),
    ("count", r"(?:by |for )?(?:another )?(?P<n>\d{1,2}|a couple(?: of)?|a few|several|a)(?P<more> and a half| more)? (?P<unit>pages?|screens?|screenfuls?|times?|lines?|rows?)" + ON),
    ("times", r"(?P<times>once|twice|another page)" + ON),
    ("lot", r"(?:a (?:whole |good )?lot|lots|a (?:long|good) way|quite a (?:bit|lot|way)|a (?:good|fair) bit|much|far)" + ON),
    ("bit", BIT + ON),
    ("more", r"(?:some more|more|again|further|farther|once more)"),
    ("back", r"back"),
    ("part", rf"(?:(?:in|on|inside|within|of) )?(?:the|this|that|my) (?:whole |entire )?(?:(?P<all>{WHOLE})|(?P<side>{SIDE})(?: hand)?(?: (?P<of>{NOUN}))?|(?P<name>{NAME})(?P<noun>{NOUN}))(?: (?:on|at) the (?P<at>{SIDE})(?: hand)?(?: side)?)?"),
    ("him", r"(?:it|this|that|me|us)"),
    ("until", r"(?:until|till|til) (?:(?:you|we|i) (?:can )?(?:see|find|get to|reach|come to|spot)|it (?:says|shows|reads)) (?P<until>.+)"))]
VERB = re.compile(r"(?:keep scrolling|scroll|page|go) ")
# only right after a scroll, and only of that window
MORE = re.compile(rf"(?:go |keep going )?(?:(?P<bit>{BIT})|(?P<lot>a lot|much|way)|some)? ?(?:more|further|farther)|(?P<same>again|once more|1 more time|same again|do that again)")
BACK = re.compile(rf"(?:go |scroll |move )?back(?: (?P<way>up|down|left|right))?(?: (?:{BIT}))|(?:go |scroll |move )?back (?P<way2>up|down)")
NUDGE = re.compile(rf"(?:go )?(?P<way>up|down|left|right) (?:{BIT}){ON}|(?:{BIT}){ON} (?:(?:to the )?(?P<way2>left|right)|(?P<way3>up|down|higher|lower))")
PAST = re.compile(rf"(?:(?:that's|that is|that was|you went|you've gone|it went|went) )?(?:(?:{BIT}|way) )?too (?:far|much)")
OPPOSITE = re.compile(r"(?:no )?(?:(?:scroll|go) )?(?:in )?the other (?:way|direction)")


def core(text):
    """The command without the politeness around it. Unlike reflex.plain it keeps how much he wants."""
    text = reflex.START.sub("", reflex.ASKED.sub("", " ".join(words.clean(words.pluses(text)))) + " ").strip()
    while m := reflex.AGAIN.match(text):
        text = text[m.end():]
    text = re.sub(r"^scrolling\b", "scroll", reflex.eased(reflex.END.sub("", text).strip()))
    return " ".join(words.numbers(re.sub(r"\b(?:a|1|one) (page|screen) and a half\b", r"one and a half \1s", re.sub(r"\bhand side\b", "side", text))))


def asked(text):
    """What a whole command wants, or nothing if one word of it is not understood, or if a plain scroll is all of it."""
    t = core(text)
    if not (m := VERB.match(t)) or len(t) > 110:
        return None
    verb, at, got = m[0].strip(), m.end(), {}
    while at < len(t):
        m = next(((name, m) for name, rule in PIECES for m in [rule.match(t, at)] if m), None)
        if not m or m[0] in got:                # a word nobody knows, or two ways at once
            return None
        got[m[0]], at = m[1].groupdict(), m[1].end() + 1
    way = next((x for k in ("way", "far way") for x in (got.get(k) or {}).values() if x), "")
    way = dict(downward="down", downwards="down", upward="up", upwards="up", sideways="right").get(way, way)
    edge, until = (got.get("edge") or {}).get("edge"), (got.get("until") or {}).get("until")
    if until in ("the end", "the bottom", "the very end", "the very bottom", "the top"):
        edge, until = until.split()[-1], None
    if "way" in got and "far way" in got or sum(k in got for k in ("half", "count", "times", "lot", "big", "bit", "far", "edge", "far way")) - ("far" in got and ("edge" in got or "far way" in got)) > 1:
        return None
    if edge:
        there = way if way in ("left", "right") else dict(top="up", start="up", beginning="up").get(edge, "down")
        if way and way != there:
            return None
        way = there
    if "back" in got and not way and not set(got) & {"half", "count", "times", "lot", "bit"}:
        return None                             # "scroll back" alone: see on()
    n, unit = (got.get("count") or {}).get("n"), (got.get("count") or {}).get("unit") or ""
    if unit.startswith("time") and n == "a":
        return None                             # "scroll down a time"
    n = {"a": 1, "a few": 3, "several": 4}.get(n, 2 if n and n.startswith("a couple") else n)
    n = float(n) + .5 * ("half" in ((got.get("count") or {}).get("more") or "")) if n is not None else None
    much = dict(far=True) if edge or "far" in got or "far way" in got else dict(lines=int(n)) if unit[:4] in ("line", "row", "rows") else dict(pages=min(n, MOST)) if n is not None else \
        dict(pages=.5) if "half" in got else dict(pages=2) if (got.get("times") or {}).get("times") == "twice" else dict(pages=LOT) if "lot" in got or "big" in got else dict(bit=True) if "bit" in got else {}
    if n == 0 or "far" in got and not way:
        return None
    where = place(got.get("part") or {})
    if until is not None:
        until = re.sub(r"^(?:the (?:words?|part|line)(?: (?:that|which) says| where it says)? |where it says |the )", "", until)
        until = re.sub(r" (?:section|part|heading)$", "", until)
        if much or way in ("left", "right") or until.split()[0] in ("a", "an", "some", "any", "something", "where", "what", "how", "who", "when", "it", "that", "this", "him", "her", "them") or \
                until.split()[-1] in reflex.UNFINISHED | {"comments", "comment"} or len(until.split()) > 6 or reflex.JOINED.search(until):
            return None                         # "until you see a cat" takes somebody who looks at pictures
        much = dict(until=until)
    if verb == "go" and not (way in ("up", "down") and unit[:4] in ("page", "scre")) or verb == "page" and not (way in ("up", "down") and (unit.startswith("time") or "times" in got) and not where):
        return None                             # "go down three lines" is about the cursor, "go left" about anything
    if not where and way not in ("left", "right") and (not much or much.get("pages") == 1 or much.get("far")) and any(kind == "scroll" and rule.fullmatch(reflex.plain(text)) for rule, kind, _ in reflex.FIXED):
        return None                             # reflex.py does these
    return dict(do="scrolls", way=way or ("up" if "back" in got else "down"), **much, **where, **(dict(more=True) if until or not much or not way and "back" not in got else {}))          # "scroll right" may go on: "a bit", and "scroll half a page": "up"


def place(m):
    """Which part of the window: its kind, a name for it, the side it is on. Nothing for the page itself."""
    side = dict(upper="top", lower="bottom").get(m.get("side") or m.get("at"), m.get("side") or m.get("at"))
    noun, name = (m.get("noun") or m.get("of") or "").replace("side bar", "sidebar"), (m.get("name") or "").strip()
    if noun in ("side", "half", "part", "area", "section", "pane", "panel", "column", "box") and not name:
        noun = ""
    noun = "sidebar" if noun in ("navigation", "nav", "side panel", "side menu") else noun
    if m and not (m.get("all") or side or noun or name):          # "scroll the panel": which one?
        noun = "panel"
    return {k: v for k, v in dict(part=noun, name=name, side=side).items() if v}


def on(text, last):
    """What a few words mean right after a scroll."""
    t, was = core(text), last.step
    if re.match(r"\W*no more\b", text, re.I):
        return None
    way, go = was["way"], lambda way, **much: dict({k: was[k] for k in ("part", "name", "side") if k in was}, do="scrolls", way=way, **much)
    if m := MORE.fullmatch(t):
        return go(way, **({k: was[k] for k in ("pages", "lines", "bit", "until") if k in was} if m["same"] else dict(bit=True) if m["bit"] else dict(pages=LOT) if m["lot"] else {}))
    if m := BACK.fullmatch(t):
        return go(m["way"] or m["way2"] or OTHER[way], bit=True)
    if m := NUDGE.fullmatch(t):
        got = m["way"] or m["way2"] or m["way3"]
        return go(dict(higher="up", lower="down").get(got, got), bit=True)
    if PAST.fullmatch(t):
        return go(OTHER[way], bit=True)
    if OPPOSITE.fullmatch(t):
        return go(OTHER[way], **{k: was[k] for k in ("pages", "lines", "bit") if k in was})
    return None


# ---- the parts of a window ----------------------------------------------------
KINDS = dict(list={50008, 50023, 50028, 50036}, table={50028, 50036}, grid={50028, 50036}, tree={50023}, menu={50008, 50009, 50023})
TURNED = {50003, 50015, 50016}              # a turn of the wheel over one of these can change what is chosen in it


def clip(a, b):
    return max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])


def size(b):
    return max(0, b[2] - b[0]) * max(0, b[3] - b[1])


def on_side(b, whole, side):
    """Is it a part on this side, and not one that goes all across?"""
    k = side in ("top", "bottom")
    long, a, z = whole[k + 2] - whole[k] or 1, (b[k] - whole[k]), (b[k + 2] - whole[k])
    mid = (a + z) / 2 / long
    return (z - a) / long < .75 and (mid < .45 if side in ("left", "top") else mid > .55)


def beside(b, whole):
    """The look of a sidebar: narrow, tall, and at an edge."""
    wide, high = whole[2] - whole[0] or 1, whole[3] - whole[1] or 1
    return (b[2] - b[0]) / wide < .45 and (b[3] - b[1]) / high > .3 and ((b[0] - whole[0]) / wide < .15 or (whole[2] - b[2]) / wide < .12)


def choose(parts, whole, step):
    """Those that can be meant, the likeliest first. Each part has a box, a kind and what it is called."""
    noun, name, side = step.get("part"), step.get("name"), step.get("side")
    called = lambda p, what: all(any(x.rstrip("s") == y.rstrip("s") for y in words.clean(p.called)) for x in what.split())
    big = sorted(parts, key=lambda p: -size(p.box))
    if side:
        big = [p for p in big if on_side(p.box, whole, side)]
    if name:
        return sorted((p for p in big if called(p, name)), key=lambda p: (not called(p, f"{name} {noun or ''}".strip()), p.kind not in KINDS.get(noun, ()), size(p.box)))
    if noun == "sidebar":
        named = [p for p in big if re.search(r"(?i)\b(?:side ?bar|navigation|complementary|side panel)\b", p.called) and size(p.box) < .5 * size(whole)]
        return named + sorted((p for p in big if p not in named and beside(p.box, whole)), key=lambda p: p.box[0] - whole[0] > .5 * (whole[2] - whole[0]))
    if noun in KINDS:
        return [p for p in big if p.kind in KINDS[noun]] or [p for p in big if called(p, noun)] or (big[:1] if side else [])
    if noun and noun != "panel":                # chat, conversation, messages
        return [p for p in big if called(p, noun)] or [p for p in big if re.search(r"(?i)\b(?:messages?|chat|conversation|log)\b", p.called)]
    if noun:
        return [p for p in big if size(p.box) < .5 * size(whole)]
    return big


class Part:
    """One part of a window that scrolls. ask: how to ask it, or nothing if it has to be the wheel."""

    def __init__(self, box, el=None, ask=None, kind=0, called="", doc=False):
        self.box, self.el, self.ask, self.kind, self.called, self.doc = box, el, ask, kind, called, doc

    def goes(self, across):
        """Is there more of it than shows? None when it does not tell."""
        return None if not self.ask else bool(self.ask.CurrentHorizontallyScrollable if across else self.ask.CurrentVerticallyScrollable)

    def at(self, across):
        """How far along it is, and how much of it shows, both 0 to 100."""
        p = self.ask
        return (p.CurrentHorizontalScrollPercent, p.CurrentHorizontalViewSize) if across else (p.CurrentVerticalScrollPercent, p.CurrentVerticalViewSize)

    def send(self, to, across):
        """To this place. Chrome takes "leave the other way alone" for its beginning, so it is told where that stands."""
        other = self.at(not across)[0] if self.goes(not across) else -1
        other = other if 0 <= other <= 100 else -1
        self.ask.SetScrollPercent(*((to, other) if across else (other, to)))

    def ended(self, way):
        across = way in ("left", "right")
        if self.goes(across) is None:
            return False
        at = self.at(across)[0]
        return not self.goes(across) or (at > 99.5 if way in ("down", "right") else 0 <= at < .5)


def calls(a, el, box):
    """What it is called: by itself, or by the box around it that is hardly bigger."""
    said, walker = [el.CurrentName or "", el.CurrentLocalizedControlType or ""], a.ControlViewWalker
    for _ in range(3):
        el = walker.GetParentElement(el)
        if not el:
            break
        b = el.CurrentBoundingRectangle
        if size((b.left, b.top, b.right, b.bottom)) > 1.6 * size(box):
            break
        said += [el.CurrentName or "", el.CurrentLocalizedControlType or ""]
    return " ".join(x[:80] for x in said if x)


class Pane:
    """The window he means, read for what scrolls in it."""

    def __init__(self, window, check):
        self.window, self.check, self.hwnd = window, check, window.at["window_id"]
        if hasattr(window, "tap"):
            window.steady()
        self.a, self.page = pages.client(), getattr(window, "doc", None)
        self.root = self.page or self.a.ElementFromHandle(self.hwnd)
        self.modern, self.whole = pages.modern(self.hwnd), native.inside(self.hwnd)
        if self.page:
            b = self.page.CurrentBoundingRectangle
            self.whole = clip(self.whole, (b.left, b.top, b.right, b.bottom))
        self.painted = False

    def parts(self, named):
        """Everything that scrolls when asked. named: also what each is called, and lists that do not say that they scroll."""
        out = []
        found = [self.page] if self.page and self.page.GetCurrentPropertyValue(pages.SCROLLS) else []
        for rule in (self.a.scrolls, self.a.lists)[:1 + named]:
            some = self.root.FindAll(4, rule)
            found += [some.GetElement(i) for i in range(min(some.Length, 60))]
            for el in found:
                with contextlib.suppress(comtypes.COMError, ValueError):       # it went away meanwhile
                    b = el.CurrentBoundingRectangle
                    box = clip(self.whole, (b.left, b.top, b.right, b.bottom))
                    if size(box) < 1500 or any(p.box == box and p.el and self.a.CompareElements(p.el, el) for p in out):
                        continue
                    ask = knobs.pattern(el, 10004, pages.U.IUIAutomationScrollPattern)
                    out.append(Part(box, el, ask, el.CurrentControlType, "" if el is self.page or not named else calls(self.a, el, box), el is self.page))
            found = []
        return out

    def pick(self, step):
        """The part he means, or why there is none."""
        way, named = step["way"], bool(step.get("part") or step.get("name") or step.get("side"))
        across, parts = way in ("left", "right"), self.parts(named)
        fits = choose(parts, self.whole, step)
        if not named:
            fits = [p for p in fits if p.goes(across) and size(p.box) > size(self.whole) / (20 if across else 4)]
            fits.sort(key=lambda p: not p.doc)
            if fits and (len(fits) == 1 or not fits[0].ended(way) or fits[0].at(across)[1] < 70):
                return fits[0]                  # a page that as good as fits, and is at its end: what still scrolls is a list on it
            if fits:
                return next((p for p in fits if not p.ended(way)), fits[0])
            return Part(self.whole)
        if hit := next((p for p in fits if p.goes(across)), None):
            return hit
        for p in fits[:3]:                      # many lists do not scroll themselves: the box around them does
            around = [q for q in parts if q.goes(across) and (p.ask is None or not q.doc) and all(abs(x - y) < 5 for x, y in zip(clip(p.box, q.box), p.box))]
            if around:
                return min(around, key=lambda q: size(q.box))
        if hit := next((p for p in fits if p.ask is None), None):
            return hit
        if fits:
            raise Trouble(f"{self.name(step)} has nothing more to scroll that way")
        if step.get("name"):
            raise Unsure(f"no part of this window that scrolls is called {step['name']!r}")
        side = step.get("side") or ("left" if step.get("part") == "sidebar" else "")
        if not side or step.get("part") not in (None, "sidebar"):
            raise Trouble(f"I see no {step.get('part') or 'part'} here that scrolls")
        l, t, r, b = self.whole                 # nobody tells of it, so the wheel is turned over that side
        return Part(dict(left=(l, t, l + (r - l) // 5, b), right=(r - (r - l) // 5, t, r, b), top=(l, t, r, t + (b - t) // 3), bottom=(l, b - (b - t) // 3, r, b))[side])

    @staticmethod
    def name(step):
        noun = step.get("part") or "side"
        return "the " + " ".join(x for x in (step.get("side"), step.get("name"), noun) if x)

    def rows(self, part):
        """What stands in it: words, and where."""
        for left in (3, 2, 1, 0):
            try:
                found = (part.el or self.root).FindAllBuildCache(4, self.a.visible, self.a.glimpse)
                rows = [(e.CachedControlType, " ".join((e.CachedName or "").split()), (b.left, b.top, b.right, b.bottom)) for e in (found.GetElement(i) for i in range(found.Length)) for b in [e.CachedBoundingRectangle]]
                return [r for r in rows if part.box[0] <= (r[2][0] + r[2][2]) / 2 < part.box[2] and part.box[1] <= (r[2][1] + r[2][3]) / 2 < part.box[3]]
            except comtypes.COMError:           # a row went away while it was read
                if not left:
                    raise
                time.sleep(.01)

    def mark(self, part):
        """Something that is another thing once it moved, or nothing if nobody can tell."""
        if self.painted:
            return self.window.glimpse()
        return [(name, box[:2]) for _, name, box in self.rows(part)]

    def tells(self, part):
        """Can it be seen whether this part moves? Where hardly anything is told, the picture shows it, unless that moves anyway."""
        few = len(self.rows(part)) < 3
        look = getattr(self.window, "glimpse", None)
        self.painted = bool((few or getattr(self.window, "canvas", None)) and look and look() == look())
        return self.painted or not few

    def spot(self, part):
        """Where the wheel is turned: over that part, under no other window, and not over a control that the wheel would change."""
        l, t, r, b = part.box
        bad = [box for kind, _, box in self.rows(part) if kind in TURNED]
        spots = [(round(l + x * (r - l)), round(t + y * (b - t))) for x, y in ((.5, .5), (.5, .3), (.5, .8), (.25, .6), (.75, .6), (.1, .4), (.9, .4))]
        free = [p for p in spots if not any(x[0] <= p[0] <= x[2] and x[1] <= p[1] <= x[3] for x in bad)]
        u.WindowFromPoint.restype, u.GetAncestor.restype = w.HWND, w.HWND
        if not free:
            raise Trouble("I find no spot there where the wheel would change nothing else")
        return next((p for p in free if u.GetAncestor(w.HWND(u.WindowFromPoint(w.POINT(*p)) or 0), 2) == self.hwnd), free[0])

    def wheel(self, part, way, screens):
        """Turns of the wheel, sent to that window only, so his own mouse stays free."""
        across, (x, y), end = way in ("left", "right"), self.spot(part), time.perf_counter() + 2
        while (u.GetAsyncKeyState(0x11) | u.GetAsyncKeyState(0x10)) & 0x8000:
            if time.perf_counter() > end:
                raise Trouble("Ctrl or Shift is held down, and with that the wheel does something else")
            time.sleep(.02)
        k = (u.GetDpiForWindow(w.HWND(self.hwnd)) or 96) / 96
        far = screens * (part.box[2] - part.box[0] if across else part.box[3] - part.box[1]) / k
        turns, to = [round(far * 1.2)], self.hwnd                         # 120 on the wheel are 100 points on a page
        if not self.modern:                     # other programs count whole notches, about three lines each, and the innermost part has to hear of it
            turns, to = [120] * max(1, round(far / 55)), knobs.under(self.hwnd, x, y)
            while re.search(r"(?i)combo|trackbar|updown|spin|datetime", native.kind(to)) and to != self.hwnd:
                to = u.GetParent(w.HWND(to)) or self.hwnd
        for n in turns:
            n = n if way in ("up", "right") else -n
            if not u.PostMessageW(w.HWND(to), 0x20E if across else 0x20A, (n & 0xFFFF) << 16, (y & 0xFFFF) << 16 | x & 0xFFFF):
                raise Trouble("Windows does not let me scroll in this window")
            time.sleep(.008)

    def turn(self, part, way, screens, tells=True):
        """Goes on by this much of what shows. Says whether it moved."""
        across, sign = way in ("left", "right"), 1 if way in ("down", "right") else -1
        getattr(self.window, "stir", int)()
        if part.ask and part.goes(across):
            if part.ended(way):
                return False
            at, seen = part.at(across)
            to = max(0, min(100, at + sign * 100 * screens * seen / max(.5, 100 - seen)))

            def moved():
                if self.page:
                    pages.nudge(self.page)
                return abs(part.at(across)[0] - at) > .001
            with contextlib.suppress(comtypes.COMError, ValueError):       # some say where they are and cannot be sent anywhere
                part.send(to, across)
                if knobs.until(moved, 1.2):
                    return True
                step = (3 if screens >= .5 else 4) - (0 if sign > 0 else 3)        # by its own pages or lines: 0 and 1 back, 3 and 4 on, 2 not at all
                part.ask.Scroll(*((step, 2) if across else (2, step)))
                if knobs.until(moved, .6):
                    return True
        was = self.mark(part) if tells else None
        self.wheel(part, way, screens)
        return not tells or knobs.until(lambda: self.mark(part) != was, .8)

    def edge(self, part, way):
        """All the way. Says whether it moved."""
        across = way in ("left", "right")
        if part.ask and part.goes(across):
            if part.ended(way):
                return False
            with contextlib.suppress(comtypes.COMError, ValueError):
                to = 100 if way in ("down", "right") else 0
                part.send(to, across)
                if knobs.until(lambda: part.ended(way), 1.5):
                    return True
        return self.many(part, way, 40) > 0

    def grows(self, part, way):
        """At its end some lists load more."""
        end = time.perf_counter() + 1.2
        while part.ask and way == "down" and time.perf_counter() < end:
            self.check()
            if not part.ended(way):
                return True
            time.sleep(.03)
        return False

    def many(self, part, way, most):
        """Page after page, so that he can stop it. Gives how many it went: fewer when that was the end."""
        gone, tells = 0, self.tells(part) if not part.goes(way in ("left", "right")) else True
        while gone < most - .01:
            self.check()
            some = min(1, most - gone)
            if not self.turn(part, way, SCREEN * some, tells) and not (gone and self.grows(part, way) and self.turn(part, way, SCREEN * some, tells)):
                break
            gone += some
        if gone and not tells:
            raise Trouble("I turned the wheel there, but this window does not tell whether it moved")
        return gone

    def until(self, part, way, what):
        """On until these words come up. Those that stand there now are not what he waits for. Gives the row, "there" when they only stood there before, or nothing."""
        want, end = f" {' '.join(words.clean(what))} ", time.perf_counter() + LONGEST
        hits = lambda: [r for r in self.rows(part) if want in f" {' '.join(words.clean(r[1]))} "]
        if len(self.rows(part)) < 3:
            raise Trouble("I cannot read the words in this window")
        had, start, high = hits(), part.at(False)[0] if part.goes(False) else None, part.box[3] - part.box[1]
        names, stuck = [r[1] for r in had], [r[2] for r in had]         # stuck: a bar that stays where it is while the page goes on
        new = lambda r: r[2] not in stuck and (r[1] not in names or (r[2][1] > part.box[1] + .2 * high if way == "down" else r[2][3] < part.box[3] - .2 * high))       # one that stood there and only slid is in the first fifth now
        while time.perf_counter() < end:
            self.check()
            if not self.turn(part, way, SCREEN) and not self.grows(part, way):
                break
            self.settle(part)
            if hit := next(filter(new, hits()), None):
                return hit
        if start is not None:                   # back to where he was
            with contextlib.suppress(comtypes.COMError, ValueError):
                part.send(start, False)
        return "there" if had else None

    def settle(self, part):
        """Until it stands still, half a second at most: some never do."""
        was, end = None, time.perf_counter() + .5
        while (now := self.rows(part)) != was and time.perf_counter() < end:
            was = now
            time.sleep(.04)


class Scrolls:
    DO = {"scrolls"}
    PROMPT = ""             # said in a few fixed ways, and none of them needs a model
    WHOLE = True            # reflex.plain leaves out how much he wants

    def __init__(self, host):
        self.host, self.last, self.outcome = host, None, ""         # last: the scroll that "a little more" goes on from

    def quick(self, text, window):
        if window is None or len(text) > 400:           # nobody says a scroll in that many words
            return None
        if step := asked(text):
            if step.get("until") and not step.keys() & {"part", "name", "side"} and str(getattr(window, "app", "")).casefold() in reflex.BROWSERS and " until it " not in f" {core(text)}":
                return None                     # surf.py finds words on a page, also further down than it has loaded
            return step
        if (last := self.last) and time.time() - last.when < FRESH and last.window == window.at["window_id"]:
            return on(text, last)
        return None

    def told(self, step):
        """What he reads while it is done, and after it."""
        return f"Scrolling {step['way']}"

    def noted(self, goal, r):
        """A request is finished. "A little more" also goes on from a plain "scroll down", and means nothing after anything else."""
        steps = r.get("steps") or []
        if steps and steps[-1].get("do") == "scrolls":
            return
        s = steps[-1] if steps else {}
        front = getattr(self.host.desktop, "front", None)
        self.last = Last(front, dict(way=s["way"]), time.time()) if front and s.get("do") == "scroll" and s.get("way") in ("up", "down") and not s.get("id") and not s.get("to") else None

    def serve(self, step, window):
        self.outcome = ""
        if window is None:
            raise Trouble("no window is open in front")
        way, L = str(step.get("way") or "down"), self.host.terppilot
        if way not in OTHER:
            raise Trouble("scroll goes up, down, left or right")
        if shut := gaming.closed(window.at["window_id"], getattr(window, "url", None)):
            raise Trouble(shut)
        if getattr(window, "term", None):       # a program in a terminal takes the wheel for its arrow keys
            raise Unsure("a terminal")
        L.roll.stop()
        step = dict(step, way=way)
        try:
            pane = Pane(window, L.check)
            part = pane.pick(step)
            back = self.go(pane, part, step, L)
        except comtypes.COMError:
            raise Trouble("the window changed while I was scrolling it")
        self.last = Last(window.at["window_id"], {k: v for k, v in step.items() if k not in ("do", "more")}, time.time())
        return back

    def go(self, pane, part, step, L):
        way, across = step["way"], step["way"] in ("left", "right")
        where = f" in {pane.name(step)}" if step.keys() & {"part", "name", "side"} else ""
        already = f"This is already {EDGE[way]}{where}."
        if across and part.ask is None and not where and not pane.tells(part):
            raise Trouble("nothing here says that it scrolls sideways")
        if what := step.get("until"):
            hit = pane.until(part, way, what)
            if hit is None:
                return f"I scrolled {way}{where} and did not see {what!r}" + (", so I went back." if part.goes(False) else ".")
            if hit == "there":
                return f"{what!r} is only where we were. There is no other one further {way}."
            L.touch(dict(at=hit[2]))
            self.outcome = f"Found {hit[1][:80]}."
            return None
        if step.get("far"):
            if not pane.edge(part, way):
                return already
            self.outcome = f"Scrolled to {EDGE[way]}{where}."
            return None
        high = (part.box[3] - part.box[1]) / ((u.GetDpiForWindow(w.HWND(pane.hwnd)) or 96) / 96) or 1
        many = LITTLE / SCREEN if step.get("bit") else 20 * int(step["lines"]) / high / SCREEN if step.get("lines") else .5 / SCREEN if step.get("pages") == .5 else min(MOST, float(step.get("pages") or 1))
        gone = pane.many(part, way, many)
        if not gone:
            return already if part.ask else f"It does not scroll any further {way}{where}."
        if gone < many - .01:
            return f"That is {EDGE[way]}{where}, after {round(gone)} page{'s' * (round(gone) != 1)}."
        self.outcome = f"Scrolled {way}{where}."
        return None

    def close(self):
        self.last = None
