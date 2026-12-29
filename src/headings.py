"""A page by its structure, the way people move who do not see it: "read the headings", "next heading", "go to the heading Pricing", "read this section",
"list the links", "more", "open the third one", "what does the table say", "next row", "read column Price", "where am I".

A browser tells of all of a page, also of what is further down, so nothing is scrolled to find out what there is. All of it comes in one reading, in the
order of the page, and each part has an identity that stays. Where he is is kept for each window, and is gone with the page. No model is asked for any
of it. What is pressed is pressed through TerpPilot.act, which asks him about the same things as ever, and only if it still is what was read out.
"""
import contextlib
import difflib
import json
import re
import time
from ctypes import wintypes as w

import page                                 # first: it decides how COM runs in this program
import gaming
import native
import reflex
import tongue
import words
from listen import sentences, whole
from narrate import short, stop
from page import ENABLED, KIND, NAME, OFF, RECT, RUNTIME, VALUE, U
from pc import Trouble
from pilot import CAPTION, His, No, Private, Stop, Unsure
from reader import tidy

FEW, ROWS, SAID = 6, 3, 400                 # how many of a list, how many rows of a table and how many letters of a text are said at once
FRESH = 120                                 # seconds in which "more" and "open the third one" mean what was read out last
MOST = 4000                                 # parts of one page
ROLE, LEVEL, LAND, LANDED, HEADING, MARKS = 30101, 30154, 30157, 30158, 30173, 30102       # Windows' numbers for what a page says about its parts
FIREFOX = "MozillaWindowClass"
KINDS = {50005: "link", 50000: "button", 50031: "button", 50036: "table", 50028: "table"}
PARTS = dict(main="main part", navigation="navigation", search="search", banner="top of the page", contentinfo="foot of the page", complementary="side part", form="form")

SOME = r"(?:headings|links|buttons|tables|parts of the page|landmarks|regions)"         # only the plural: "read the link" is something else
SCOPE = r"(?: (?P<here>(?:in|of|under) (?:this|the|that) section)| (?:on|in|of) (?:this|the) page| there| here)*"
LIST = re.compile(rf"(?:(?:read|list|name|say|tell me|give me)(?: me)?(?: out)?(?: all)?(?: of)?(?: the| its)? {SOME}|(?:what|which|how many) {SOME}(?: (?:are|do)(?: (?:there|here|i have|you see))?| does (?:this|the) page have)?|"
                  rf"what are(?: all)? the {SOME}|are there(?: any)? {SOME})" + SCOPE)
MOVE = re.compile(rf"(?P<verb>(?:go|jump|move|skip)(?: on| back| ahead)? to |read(?: me)? )?(?:the |a )?(?P<way>next|following|previous|prior|first|last) (?:level (?P<level>[1-6]) )?(?P<kind>heading|section|link|button|table|landmark)(?: level (?P<deep>[1-6]))?")
BACK = re.compile(r"(?:go )?(?:back (?:a|one)|(?:a|one)) (?P<kind>heading|section)(?: back)?|skip (?:this|the) (?P<skip>section)")
PLACE = r"(?:go|jump|skip|move|scroll|take me|get me|bring me)(?: (?:down|up|back|over|straight))? to "
GO = re.compile(rf"{PLACE}(?:the )?(?:(?P<a>heading|section) (?:called |named |titled |about )?(?P<name>.{{2,80}})|(?P<named>.{{2,80}}?) (?P<b>heading|section))")
READ = re.compile(r"read(?: me)?(?: out)? (?:the )?(?:(?P<a>section) (?:called |named |titled |about )?(?P<name>.{2,80})|(?P<named>.{2,80}?) section)")
THIS = re.compile(r"read(?: me)?(?: out)?(?: all of)? (?:this|the|that|the current)(?: whole| entire)? section|what does (?:this|the) section say|what(?:'s| is) in (?:this|the) section")
MAIN = re.compile(rf"{PLACE}(?:the )?(?:(?P<main>main (?:part|content|text)|content)|(?P<foot>footer|foot of the page)|(?P<nav>navigation))")
NUMBER = dict(first=1, second=2, third=3, fourth=4, fifth=5, sixth=6, last=0) | {"1st": 1, "2nd": 2, "3rd": 3, "4th": 4, "5th": 5, "6th": 6}
NTH = "|".join(NUMBER)
COUNTED = re.compile(rf"\b(level|number|row|column|link|button|heading|open|click|press|follow) ((?:(?:{'|'.join(words.DIGITS)})\b ?)+)(?=$|heading)")         # "row twenty three", and never the "one" of "the third one"
TABLE = re.compile(rf"(?:what does (?:the|this|that) (?P<a>(?:{NTH}) )?table say|read(?: me)?(?: out)? (?:the|this|that) (?P<b>(?:{NTH}) )?table(?: out)?|what(?:'s| is) in (?:the|this|that) (?P<c>(?:{NTH}) )?table)(?: to me| again)?")
ROW = re.compile(r"(?:(?:read|go to|say)(?: me)? )?(?:the )?(?:(?P<way>next|previous|first|last|same|this) row(?: again)?|row (?:number )?(?P<n>\d{1,4}))")
COLUMN = re.compile(r"read(?: me)?(?: out)?(?: all of)? (?:the )?(?:column (?:called |named |number )?(?P<a>.{1,60})|(?P<b>.{1,60}?) column)|what does the (?P<c>.{1,60}?) column say|what(?:'s| is) in (?:the (?P<d>.{1,60}?) column|column (?P<e>.{1,60}))")
WHERE = re.compile(r"where am i(?: now| here)?(?: (?:on|in) (?:this|the) page)?|where on (?:the|this) page am i|how far (?:down|along)(?: (?:the|this) page)? am i|(?:what|which) (?:section|heading) am i (?:in|under|at)")
MORE = re.compile(r"(?:(?:read|say|tell me|give me|list)(?: me)? )?(?:(?:some )?more(?: of (?:them|it))?|(?:and )?(?:the )?next (?:ones|few|six|lot)|the rest(?: of (?:them|it))?)|what else(?: is there)?")
LESS = re.compile(r"(?:(?:read|say|tell me|give me)(?: me)? )?(?:the )?(?:previous ones|ones before(?: that| those)?|last ones again)")
STEP = re.compile(r"(?:and )?(?:the )?(?P<way>next|previous) one|the one (?P<before>before)(?: that)?")
PICK = re.compile(rf"(?:(?P<verb>open|click|press|tap|hit|follow|choose|pick|select|go to|jump to|scroll to|show me|read)(?: on)?(?: me)? )?(?:the )?(?:(?P<nth>{NTH}) (?:one|link|button|heading|part)(?: of (?:those|them))?|(?:number|link|button|heading) (?P<n>\d{{1,2}}))")
BARE = re.compile(r"(?:open|click|press|follow|go to) (?P<n>\d)")
IT = re.compile(r"(?P<verb>open|click|press|follow|read)(?: on)? (?:it|that|this|(?:that|this) one|(?:that|this) (?:link|button|heading))")
AFTER = re.compile(r"\b(?:and|then) (?:then )?(?:read|open|click|press|tell|list|copy|sum|play|scroll|go|send|type|find|show|write|reply|close|delete|buy|make|what|how)\b")      # there is more to do than this
VAGUE = {"next", "previous", "his", "her", "my", "your", "this", "that", "the", "other", "right", "same", "current", "each", "every", "a", "whole"}


def many(n, kind):
    return f"{n} {kind}{'s' * (n != 1)}"


def named(text):
    """A name as it is read out: without the marks that stand for pictures."""
    return words.shown(str(text or "").replace("\ufffc", " "))


def told_of(item):
    """What he hears of one part."""
    name = short(item["name"], 70) or "without a name"
    return name if item["enabled"] else name + ", greyed out"


def same(a, b):
    """Is this still what was read out? A link that leads somewhere else by now is not."""
    return (a["kind"], a["name"], a["value"], a.get("target")) == (b["kind"], b["name"], b["value"], b.get("target"))


def target(window, row):
    """Native controls only. Keep the destination and owner as read out. Bounds and row numbers can move."""
    return (window.at["window_id"], window.at.get("pid"), getattr(window, "app", ""), row["role"], named(row.get("label")),
            row.get("win"), row.get("window_id"), row.get("hint"), row.get("automation_id"),
            repr(row.get("runtime_id")), row.get("value"), row.get("url"), row.get("href"))


def find(items, name):
    """Which heading he means, or nothing."""
    raw = {n: x["name"] for n, x in enumerate(items) if x["kind"] == "heading"}
    want, those = " ".join(words.numbers(name)), [(n, " ".join(words.numbers(x["name"]))) for n, x in enumerate(items) if x["kind"] == "heading"]
    if not want:
        return None
    # By now "1.2" is "1 2". Keep the whole number together even for a loose match, and use the dots to tell "1.2 2027 Budget" from "1.2.2027".
    groups = re.compile(r"(?<!\S)\d+(?: \d+)+(?!\S)")
    dots = re.compile(r"(?<![\w.])\d+(?:\.\d+)+(?:[a-z]+)?(?!\w|\.\d)")
    if numbers := groups.findall(want):
        wanted = set(dots.findall(str(name).casefold()))
        those = [(n, t) for n, t in those if set(numbers) <= set(groups.findall(t)) or wanted and wanted <= set(dots.findall(str(raw[n]).casefold()))]
    for test in (lambda t: t == want, lambda t: t.startswith(want + " "), lambda t: f" {want} " in f" {t} ", lambda t: set(want.split()) <= set(t.split())):
        for n, t in those:
            if test(t):
                return n
    near = difflib.get_close_matches(want, [t for _, t in those], 1, .8)       # the ears write a name in their own way
    return next(n for n, t in those if t == near[0]) if near else None


def under(items, at):
    """The heading that this place stands under."""
    return next((n for n in range(at, -1, -1) if items[n]["kind"] == "heading"), None) if at is not None else None


def end_of(items, at):
    """Where the section of this heading ends: at the next one that is as large. The smaller ones belong to it."""
    return next((n for n in range(at + 1, len(items)) if items[n]["kind"] == "heading" and items[n]["level"] <= items[at]["level"]), None)


def pieces(text):
    """A text in sentences, and what is no sentence, such as a menu, line by line. None is longer than one can listen to."""
    out = []
    for line in tidy(text).split("\n"):
        for s in sentences(line) if line else ():
            while len(s) > 1.5 * SAID:
                cut = s.rfind(" ", 0, SAID)
                out.append(s[:cut if cut > 0 else SAID])
                s = s[len(out[-1]):].strip()
            out.append(stop(s))
    return out


class Grid:
    """A table, asked cell by cell. A long one is never read as a whole."""

    def __init__(self, el, doc=None):
        self.el, self.doc, self.kept, self.names = el, doc, {}, []
        try:
            p = el.GetCurrentPattern(10006)
            self.grid = p and p.QueryInterface(U.IUIAutomationGridPattern)
            self.high, self.wide = (self.grid.CurrentRowCount, min(self.grid.CurrentColumnCount, 40)) if self.grid else (0, 0)
        except (page.comtypes.COMError, ValueError, AttributeError):
            self.high = self.wide = 0
        if self.high < 1 or self.wide < 1:
            raise Trouble("this table does not tell what is in its cells")
        self.first = 0                          # the first row that is no heading
        tops, row = self.tops(), self.row(0)
        if tops:
            self.first = int(all(x in tops for x in row if x) and any(row))
            self.names = tops if len(tops) == self.wide else row

    def tops(self):
        """The headings of its columns, as the page says them."""
        try:
            p = self.el.GetCurrentPattern(10012)
            tops = p and p.QueryInterface(U.IUIAutomationTablePattern).GetCurrentColumnHeaders()
            return [named(tops.GetElement(i).CurrentName) for i in range(tops.Length)] if tops else []
        except (page.comtypes.COMError, ValueError, AttributeError):
            return []

    def cell(self, r, c):
        if (r, c) not in self.kept:
            try:
                e = self.grid.GetItem(r, c)
                self.kept[r, c] = " ".join(tidy(e.CurrentName or whole(e, self.doc) or "").split()) if e else ""
            except (page.comtypes.COMError, ValueError, AttributeError):       # there is none in this place
                self.kept[r, c] = ""
        return self.kept[r, c]

    def row(self, r):
        return [self.cell(r, c) for c in range(self.wide)]

    rows = property(lambda self: self.high - self.first)

    def show(self, n):
        with contextlib.suppress(page.comtypes.COMError, ValueError, AttributeError):
            if e := self.grid.GetItem(n + self.first, 0):
                e.GetCurrentPattern(10017).QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()

    def says(self, n):
        """One row, each value with the name of its column. n: counted without the headings."""
        out = []
        for c, x in enumerate(self.row(n + self.first)):
            if sum(map(len, out)) > 300:
                out.append(f"and {many(self.wide - c, 'more column')}")
                break
            if x:
                name = self.names[c] if c < len(self.names) else ""
                out.append(f"{short(name, 30)}: {short(x, 60)}" if name and name != x else short(x, 60))
        return f"Row {n + 1}. {stop('; '.join(out)) if out else 'It is empty.'}"

    def column(self, name):
        """Its number, or nothing. By its name, else counted: "column two"."""
        want = " ".join(words.numbers(name))
        if not self.names:                      # nothing says that these are headings, but he may read them so
            flat = [" ".join(words.numbers(x)) for x in self.row(0)]
            if want in flat and self.high > 1:
                self.names, self.first = self.row(0), 1
        flat = [" ".join(words.numbers(x)) for x in self.names]
        for test in (lambda t: t == want, lambda t: t.startswith(want + " "), lambda t: f" {want} " in f" {t} "):
            if hits := [c for c, t in enumerate(flat) if want and test(t)]:
                return hits[0]
        n = NUMBER.get(want, int(want) if want.isdecimal() else None)
        return self.wide - 1 if n == 0 and want == "last" else n - 1 if n and n <= self.wide else None


class Tree:
    """All the headings, links, buttons, tables and large parts of a window, in the order of the page, also those further down."""
    rule = None                             # which parts of a page are asked for, and what about them

    def __init__(self, window):
        self.window, self.hwnd, self.web = window, window.at["window_id"], hasattr(window, "tap")
        try:
            self.doc, self.url = self.where()
            self.key = (re.sub(r"#[^/]*$", "", self.url), tuple(self.doc.GetRuntimeId() or ()) if self.doc else ())       # "#pricing" is a place on the page, "#/pricing" is another page
            self.items = self.read()
            self.view = page.box_of(self.doc) if self.doc else native.inside(self.hwnd)
        except page.comtypes.COMError:
            raise Trouble("the page is changing just now, say it again in a moment")

    def where(self):
        """The page in it, and its address. A window that he wants left alone stops this here."""
        if self.web:
            for tries in range(12):             # a page that is just coming up
                self.window.steady()
                if self.window.doc or not self.window.tabs:
                    break
                time.sleep(.08)
            return self.window.doc, self.window.url
        self.window.read()
        doc = page.showing(page.client().ElementFromHandle(self.hwnd), self.hwnd) if native.kind(self.hwnd) == FIREFOX else None
        url = page.address_of(doc) if doc else ""
        if shut := gaming.closed(self.hwnd, url):
            raise Private(shut)
        return doc, url

    @classmethod
    def ask(cls):
        a = page.client()
        if not cls.rule:
            want, one, any_ = a.CreateCacheRequest(), a.CreatePropertyCondition, a.CreateOrCondition
            for p in (RUNTIME, RECT, KIND, NAME, ENABLED, OFF, VALUE, ROLE, LEVEL, LAND, LANDED, MARKS):
                want.AddProperty(p)
            heads = one(ROLE, "heading")
            with contextlib.suppress(page.comtypes.COMError, ValueError):         # Windows before 2018 does not know this one, and then a page's own word has to do
                more = heads
                for n in range(80051, 80060):
                    more = any_(more, one(HEADING, n))
                want.AddProperty(HEADING)
                heads = more
            all_ = heads
            for k in KINDS:
                all_ = any_(all_, one(KIND, k))
            for n in range(80000, 80005):
                all_ = any_(all_, one(LAND, n))
            cls.rule = want, heads, all_
        return a, *cls.rule

    def read(self):
        a, want, heads, all_ = self.ask()
        root = self.doc or a.ElementFromHandle(self.hwnd)
        found = root.FindAllBuildCache(4, all_ if self.doc else heads, want)
        out = [x for x in map(self.item, map(found.GetElement, range(min(found.Length, MOST)))) if x]
        if not self.doc:                        # a normal window: its headings, if it has any, and the controls that are known already
            out += self.controls(self.window)
        once = []
        for x in out:                           # a picture and the words under it are often one link twice
            if not (once and x["kind"] == "link" and same(x, once[-1])):
                once.append(x)
        return once

    @staticmethod
    def controls(window):
        kinds = dict(Button="button", SplitButton="button", Hyperlink="link")
        return [dict(kind=kinds[r["role"]], id=("row", id), name=named(r.get("label")), level=0, value="", target=target(window, r), enabled=r.get("enabled") is not False, off=False, at=None, el=None)
                for id, r in window.rows.items() if r["role"] in kinds and r.get("label") not in CAPTION]

    @staticmethod
    def item(e):
        get, r = e.GetCachedPropertyValue, e.CachedBoundingRectangle
        role, marks, land, kind = str(get(ROLE) or ""), str(get(MARKS) or ""), get(LAND) or 0, KINDS.get(e.CachedControlType)
        try:
            level = (get(HEADING) or 0) - 80050
        except (page.comtypes.COMError, ValueError):
            level = 0
        name = named(e.CachedName)
        if role == "heading" or 0 < level < 10:
            says = re.search(r"\blevel=(\d)", marks)
            kind, level = "heading", level if 0 < level < 10 else int(says[1]) if says else get(LEVEL) if get(LEVEL) in range(1, 10) else 2
        elif not kind and land:
            what = {80001: "form", 80002: "main", 80003: "navigation", 80004: "search"}.get(land) or role
            kind, name = "part", " ".join(filter(None, (PARTS.get(what) or (words.shown(get(LANDED)) if not name else ""), name and f"({name})" if PARTS.get(what) else name)))
            role = what
        if not kind or kind == "heading" and not name:
            return None
        return dict(kind=kind, id=tuple(get(RUNTIME) or ()), name=name, level=level if kind == "heading" else 0, value=str(get(VALUE) or "") if kind == "link" else "", role=role,
                    enabled=bool(e.CachedIsEnabled), off=bool(get(OFF)), at=(r.left, r.top, r.right, r.bottom) if r.right > r.left or r.bottom > r.top else None, el=e)

    # ---- what else can be asked of it --------------------------------------
    def depth(self):
        return page.depth(self.doc) if self.doc else None

    def range(self, item):
        return self.doc.GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern).RangeFromChild(item["el"])

    def text(self, a, b=None):
        """The words from this heading to that one, or to the end of the page."""
        try:
            words_, last = self.range(self.items[a]), self.range(self.items[b]) if b is not None else self.doc.GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern).DocumentRange
            words_.MoveEndpointByRange(1, last, 0 if b is not None else 1)
            return words_.GetText(60_000) or ""
        except (page.comtypes.COMError, ValueError, AttributeError):
            raise Trouble("this page does not hand out its text")

    def grid(self, item):
        return Grid(item["el"], self.doc)

    def show(self, item):
        """Brings it into view, its heading at the top if the page allows that. Gives whether it is there now."""
        el = item.get("el")
        if not el:
            return True
        high = self.view[3] - self.view[1]
        if item["kind"] in ("part", "table") and not item["off"] and item["at"] and item["at"][1] <= self.view[1] + 2:
            return self.back_to(item)
        if not item["off"] and (item["kind"] in ("link", "button") or item["at"] and item["at"][1] < self.view[1] + .6 * high):
            return True
        there = lambda: not el.CurrentIsOffscreen
        self.window.stir()
        for way in ((lambda: self.range(item).ScrollIntoView(True)) if self.doc else None, lambda: el.GetCurrentPattern(10017).QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()):
            with contextlib.suppress(page.comtypes.COMError, ValueError, AttributeError):
                if way:
                    way()
                    end = time.perf_counter() + .5
                    while time.perf_counter() < end:
                        if there():
                            self.window.stir()
                            return True
                        time.sleep(.025)
        return False

    def back_to(self, item):
        """The beginning of something larger than the window, such as the main part, while he is in the middle of it. Windows gives only the piece that shows as its place,
        and Chrome does not move for what shows already, so the first thing in it is brought into view."""
        after = self.items[self.items.index(item) + 1:]
        first = next((y for y in after if y["kind"] == "heading"), None) or next((y for y in after if y["kind"] != "part"), None)
        return not first or not first["off"] or self.show(first)

    def link_in(self, item):
        """The link that a heading has in it, or stands in: the way news and search results are made."""
        a, n = page.client(), next(n for n, x in enumerate(self.items) if x["id"] == item["id"])
        with contextlib.suppress(page.comtypes.COMError, ValueError, AttributeError):
            up = item["el"]
            hit = up.FindFirst(4, a.CreatePropertyCondition(KIND, 50005))
            for _ in range(3):
                if hit or not up:
                    break
                up = a.ControlViewWalker.GetParentElement(up)
                hit = up if up and up.CurrentControlType == 50005 else None
            id = hit and tuple(hit.GetRuntimeId() or ())
            return next((x for x in self.items[max(0, n - 3):n + 4] if x["id"] == id and x["kind"] == "link"), None) if id else None

    def row_of(self, item):
        """The number the hands know this control by, once it is in view."""
        window = self.window.read()
        if self.web:
            id = window.known_page.number(item["id"])
            if id in window.rows:
                return id
        roles = ("Hyperlink",) if item["kind"] == "link" else ("Button", "SplitButton")
        like = [i for i, r in window.rows.items() if r["role"] in roles and named(r.get("label")) == item["name"]]
        if "target" in item:
            like = [i for i in like if target(window, window.rows[i]) == item["target"]]
        if self.web:                            # the same link twice, one inside the other: only the outer one is listed
            box = page.box_of(item["el"])
            like = [i for i in like if window.rows[i].get("web") and (page.inside(box, window.rows[i]["at"]) or page.inside(window.rows[i]["at"], box))]
        return like[0] if len(like) == 1 else item["id"][1] if item["id"][:1] == ("row",) and item["id"][1] in like else None


class Talk:
    """Something that is told a few at a time. say(from, to) gives the words for some of it and what "the third one" of these is."""

    def __init__(self, what, hwnd, key, n, say):
        self.what, self.hwnd, self.key, self.n, self.say = what, hwnd, key, n, say
        self.at, self.begun = 0, []             # where it goes on; where each part that was told began, because those of a text are not equally long
        self.those = []                         # what was said last, in this order

    def go(self, back=False):
        if back:
            self.at = self.begun[-2:][0] if self.begun else 0
            del self.begun[-2:]
        self.begun.append(self.at)
        text, self.those, self.at = self.say(self.at)
        return text


class Outline:
    DO, WHOLE, PROMPT = {"headings"}, True, ""       # said in a few fixed ways, and none of them needs a model
    TREE = Tree

    def __init__(self, host):
        self.host = host
        self.places = {}                        # window -> where he is in it: the page, the part, and in which table and row
        self.talk, self.when, self.last = None, 0.0, None       # what was told last, when, and in which window
        self.mine, self.kind = False, ""        # the last request was one of these; what he moves by

    # ---- his words --------------------------------------------------------
    def fresh(self, window):
        return time.time() - self.when < FRESH and window is not None and self.last == window.at["window_id"]

    def quick(self, text, window):
        if window is None or tongue.code != "en" or getattr(getattr(self.host, "terppilot", None), "guest", None):       # the answers are put together here, in English
            return None
        t = COUNTED.sub(lambda m: f"{m[1]} {' '.join(words.numbers(m[2]))}{' ' * m[2].endswith(' ')}", reflex.plain(text))
        go = lambda act, **more: dict({k: v for k, v in more.items() if v}, do="headings", act=act, aloud=True)
        if m := LIST.fullmatch(t):
            return go("list", kind=self.sort(re.search(SOME, t)[0]), here=bool(m["here"]), more=not m["here"])         # more: he may go on, "in this section", or "what links the two"
        fresh, now = self.fresh(window), self.places.get(window.at["window_id"])
        if fresh and words.clean(text)[:1] != ["no"] and (hit := self.after(t, now, go)):       # "no more" is not "more"
            return hit
        web = hasattr(window, "tap") or native.kind(window.at["window_id"]) == FIREFOX
        if WHERE.fullmatch(t):
            return go("where", more=True) if web else None
        if web and (m := TABLE.fullmatch(t)):
            return go("table", nth=(m["a"] or m["b"] or m["c"] or "").strip(), more=True)
        if m := MOVE.fullmatch(t):
            way = dict(following="next", prior="previous").get(m["way"], m["way"])
            if m["kind"] == "button" and not fresh or m["kind"] in ("link", "button") and way in ("first", "last") or not web and m["kind"] != "heading":
                return None                     # "next button" is mostly one that is called Next
            return go("move", way=way, kind=self.sort(m["kind"]), level=int(m["level"] or m["deep"] or 0), read=(m["verb"] or "").startswith("read") and m["kind"] == "section", more=m["kind"] == "heading" and not (m["level"] or m["deep"]))           # "level two" may follow
        if m := BACK.fullmatch(t):
            return go("move", way="next" if m["skip"] else "previous", kind=m["kind"] or "section") if web else None
        if not web or AFTER.search(t):
            return None
        if THIS.fullmatch(t):
            return go("section", more=True)            # "read the section about refunds"
        if m := MAIN.fullmatch(t):
            return go("part", part="main" if m["main"] else "contentinfo" if m["foot"] else "navigation")
        if (m := ROW.fullmatch(t)) and now and now.get("table"):
            return go("row", way=m["way"] or "", n=int(m["n"] or 0))
        if m := COLUMN.fullmatch(t):
            name = next(x for x in m.groups() if x)
            return go("column", name=name, more=True) if name not in VAGUE and len(name.split()) < 6 else None
        for rule, act in ((GO, "go"), (READ, "section")):
            if m := rule.fullmatch(t):
                name = m["name"] or m["named"]
                sure = act == "go" and "heading" in (m["a"], m["b"])
                if name.split()[0] not in VAGUE - {"the", "a"} and name not in VAGUE and (sure or name not in ("comment", "comments")):       # those are found another way
                    return go(act, name=name, sure=sure, more=bool(m["name"]))
        return None

    @staticmethod
    def sort(kind):
        return "part" if kind.startswith(("part", "landmark", "region")) else kind.rstrip("s")

    def after(self, t, now, go):
        """What only means something right after something was told."""
        talk = self.talk
        if talk and MORE.fullmatch(t):
            return go("more")
        if talk and LESS.fullmatch(t):
            return go("more", back=True)
        if m := STEP.fullmatch(t):
            way = m["way"] or "previous"
            return go("move", way=way, kind=self.kind) if self.kind else go("more", back=way == "previous") if talk else None
        if talk and talk.those and talk.what in ("heading", "link", "button", "table", "part") and (m := PICK.fullmatch(t) or BARE.fullmatch(t)) and int(m["n"] or 1):       # there is no number 0, and that is not the last one
            of = re.search(r"\b(link|button|heading|part)\b", t)
            if not of or of[1] == talk.what:
                got = m.groupdict()
                return go("pick", n=NUMBER[got["nth"]] if got.get("nth") else int(got["n"]), last=got.get("nth") == "last", verb=t.split(" ")[0] if not got.get("nth") and "verb" not in got else (got.get("verb") or ("go to" if talk.what in ("heading", "table", "part") else "open")))
        if m := IT.fullmatch(t):
            one = talk and talk.what != "text"
            return go("pick", n=1, verb=m["verb"]) if one and len(talk.those) == 1 else go("it", verb=m["verb"]) if not one and now and now["id"] else None
        return None

    def around(self):
        """The brain hears what was read out, so that "copy the second one" means something to it."""
        t = self.talk
        if not t or not t.those or time.time() - self.when > FRESH:
            return ""
        return f"You just read out these {t.what}s of the page to him, and he goes by their numbers, which are not your ids: " + "; ".join(f"{n} {json.dumps(x['name'][:60], ensure_ascii=False)}" for n, x in enumerate(t.those, 1))

    def told(self, step):
        """"Told you ..." is a line for the bar only: with every step out loud he would hear it twice, see narrate.py."""
        act, kind = step.get("act"), step.get("kind") or ""
        return dict(list=f"Told you the {'parts of the page' if kind == 'part' else kind + 's'}", more="Told you some more", move=f"Told you the {step.get('way')} {kind}", go=f"Told you about {step.get('name')}", part="Told you about that part", section="Told you the section",
                    table="Told you the table", row="Told you the row", column="Told you the column", where="Told you where you are", pick="Took that one", it="Took that one").get(act, "Looked at the page")

    # ---- what he asked for ------------------------------------------------
    def serve(self, step, window):
        if window is None:
            raise Trouble("no window is open in front")
        act = step.get("act")
        if getattr(self.host.terppilot, "guest", None) or act not in ("list", "more", "move", "go", "part", "section", "table", "row", "column", "where", "pick", "it"):
            raise RuntimeError("Only the user can ask for that.")
        if act not in ("pick", "it", "where") or step.get("verb") == "read":
            self.host.private()                 # the page may be a letter to him
        self.mine = True
        try:
            tree = self.TREE(window)
        except Private:
            return "The window in front is one you keep private, so I do not read it."
        self.host.terppilot.check()
        place = self.places.get(tree.hwnd)
        if not place or place["key"] != tree.key:
            place = self.places[tree.hwnd] = dict(key=tree.key, id=None, was=None, table=None, row=-1)
        if act not in ("pick", "more") and self.talk:
            self.talk = None
        try:
            out = getattr(self, act)(step, tree, place)
        except page.comtypes.COMError:
            raise Trouble("the page is changing just now, say it again in a moment")
        self.when, self.last = time.time(), tree.hwnd
        while len(self.places) > 20:
            self.places.pop(next(iter(self.places)))
        return out

    def tell(self, tree, what, n, say):
        self.talk = Talk(what, tree.hwnd, tree.key, n, say)
        return self.talk.go()

    # ---- lists ------------------------------------------------------------
    def list(self, step, tree, place):
        kind, items, where = step["kind"], tree.items, "here"
        if step.get("here"):
            if (h := under(items, self.spot(tree, place))) is None:
                return "You are not under a heading, so there is no section to look in."
            items, where = items[h + 1:end_of(items, h)], f"under {short(items[h]['name'], 50)}"
        all_ = [x for x in items if x["kind"] == kind]
        those = [x for x in all_ if x["name"]]
        if kind in ("link", "button") and not step.get("here"):       # what the page is about comes first, and its menus after that
            main = next((n for n, x in enumerate(items) if x["kind"] == "part" and x.get("role") == "main"), 0)
            early = {id(x) for x in items[:main]}
            those.sort(key=lambda x: id(x) in early)
        bare = len(all_) - len(those)
        if not those:
            if not all_ and not tree.doc and kind != "button" or not all_ and tree.web and getattr(tree.window, "canvas", None):
                raise Unsure("this window does not tell what is in it")        # it paints itself, or is a document in an app: another way of looking may help
            return f"{many(bare, kind)} {where}, without a name. Say show numbers to press one." if bare else f"There are no {kind}s {where}."

        self.kind = ""

        def say(at):
            some = those[at:at + FEW]
            left = len(those) - at - len(some)
            begin = "" if at else f"{many(len(those), kind)} {where}. "
            body = told_of(some[0]) + "." if len(those) == 1 else " ".join(f"{n}: {told_of(x)}." for n, x in enumerate(some, 1))
            return begin + body + (f" {left} more." if left else f" And {bare} without a name." if bare else " That was the last." if at else ""), some, at + len(some)
        return self.tell(tree, kind, len(those), say)

    def more(self, step, tree, place):
        t = self.talk
        if not t:
            return "There is nothing more to read out."
        if t.hwnd != tree.hwnd or t.key != tree.key:
            self.talk = None
            raise Trouble("the page changed since then, ask me again what is on it")
        if t.at >= t.n and not step.get("back"):
            return "That was all of it."
        return t.go(step.get("back"))

    # ---- moving about -----------------------------------------------------
    @staticmethod
    def spot(tree, place, line=.35):
        """The number of the part he is at. It is the one he went to, as long as that is in view; else he has scrolled, and what is there counts:
        the last heading above this line. At the top of the page it is the first one: a large screen shows three of them there."""
        items = tree.items
        at = next((n for n, x in enumerate(items) if x["id"] == place["id"]), None) if place["id"] else None
        if at is not None and not items[at]["off"]:
            return at
        top, high = tree.view[1], tree.view[3] - tree.view[1]
        over = [(x["at"][1], n) for n, x in enumerate(items) if x["kind"] == "heading" and x["at"] and (x["at"][1] <= top + line * high if line else x["off"] and x["at"][1] <= top + 2)]
        return (min if line and tree.depth() == 0 else max)(over)[1] if over else at if at is not None and items[at]["at"] is None else None

    def move(self, step, tree, place):
        kind, way, level, items = step["kind"], step["way"], step.get("level"), tree.items
        self.kind = kind
        sort = "heading" if kind == "section" else kind
        at = self.spot(tree, place, 0)
        there = at is not None and items[at]["id"] == place["id"]       # he went there; otherwise it is the last heading that has gone past
        fits = lambda n: items[n]["kind"] == sort and items[n]["name"] and (not level or items[n]["level"] == level)
        if kind == "section" and way in ("next", "previous") and (h := under(items, at)) is not None:
            deep = items[h]["level"]
            at = h if there or way == "next" else at
            fits = fits if level else lambda n: items[n]["kind"] == "heading" and items[n]["level"] <= deep         # "the next level 2 section" says itself how large
        all_ = [n for n in range(len(items)) if fits(n)]
        if not all_:
            if not tree.doc:                    # a program that does not tell, such as a word processor. The planner may know another way
                raise Unsure("this window does not tell of its headings")
            return f"There are no {sort}s{f' of level {level}' if level else ''} here."
        now = -1 if at is None else at
        hit = (all_[0] if way == "first" else all_[-1] if way == "last" else next((n for n in all_ if n > now), None) if way == "next" else
               next((n for n in reversed(all_) if n < now or n == now and not there), None))
        if hit is None:
            return f"There is no {kind} {'after' if way == 'next' else 'before'} this one."
        said = self.goto(tree, place, hit)
        return self.read_out(tree, place, hit) if step.get("read") else said

    def goto(self, tree, place, n):
        """He is there now, and it can be seen. Gives what he hears."""
        x = tree.items[n]
        there = tree.show(x)
        place["id"], place["was"] = x["id"], x
        same_ = [k for k, y in enumerate(tree.items) if y["kind"] == x["kind"] and y["name"]]
        count = f"{same_.index(n) + 1} of {len(same_)}" if n in same_ else ""
        tail = "" if there else " I could not scroll it into view."
        if x["kind"] == "table":
            place.update(table=x["id"], row=-1)
            return f"{told_of(x) if x['name'] else 'A table'}, table {count}. Say read the table to hear it.{tail}" if count else f"A table. Say read the table to hear it.{tail}"
        if x["kind"] == "heading":
            return f"{told_of(x)}. Heading {count}, level {x['level']}.{tail}"
        if x["kind"] == "part":
            inside = next((y for y in tree.items[n + 1:] if y["kind"] in ("heading", "part")), None)
            return f"{told_of(x)[:1].upper()}{told_of(x)[1:]}." + (f" It begins with {short(inside['name'], 60)}." if inside and inside["kind"] == "heading" else "") + tail
        return f"{told_of(x)}. {x['kind'].capitalize()} {count}.{tail}"

    def go(self, step, tree, place):
        n = find(tree.items, step["name"])
        if n is None:
            if not step.get("sure") or not any(x["kind"] == "heading" for x in tree.items):
                raise Unsure("no heading is called that")       # a tab or a link may be, and that is for the planner
            return f"No heading here is called {short(step['name'], 60)}. Say read the headings to hear them."
        self.kind = "heading"
        return self.goto(tree, place, n)

    def part(self, step, tree, place):
        n = next((n for n, x in enumerate(tree.items) if x["kind"] == "part" and x.get("role") == step["part"]), None)
        if n is None:
            raise Unsure("this page does not say where that is")
        self.kind = "heading"
        return self.goto(tree, place, n)

    def where(self, step, tree, place):
        items, down = tree.items, tree.depth()
        at = self.spot(tree, place)
        h, heads = under(items, at), [n for n, x in enumerate(items) if x["kind"] == "heading"]
        title = re.sub(r" [-\u2014] (?:Google Chrome|Mozilla Firefox|(?:\w+ - )?Microsoft\W+Edge|Brave)$", "", tree.window.title or "")
        out = [f"{short(title, 70) or 'A page without a title'}."]
        if at is not None and at != h and items[at]["id"] == place["id"]:
            out.append(f"You are at {'the ' + items[at]['kind'] if items[at]['kind'] != 'part' else 'the'} {told_of(items[at])}{f', under {told_of(items[h])}' if h is not None else ''}.")
        elif h is not None:
            out.append(f"You are under {told_of(items[h])}, heading {heads.index(h) + 1} of {len(heads)}.")
        else:
            out.append("You are above the first heading." if heads else "It has no headings.")
        if place["table"] and place["row"] >= 0:
            out.append(f"The last row you heard was row {place['row'] + 1}.")
        out += [] if down is None else ["This is the top of the page." if down < 1 else "This is the end of the page." if down > 99 else f"About {round(down)} percent down the page."]
        return " ".join(out)

    # ---- reading ----------------------------------------------------------
    def section(self, step, tree, place):
        items = tree.items
        if step.get("name"):
            if (n := find(items, step["name"])) is None:
                raise Unsure("no heading is called that")
            self.goto(tree, place, n)
        else:
            n = under(items, self.spot(tree, place))
        if n is None:
            return "You are above the first heading. Say next heading, then read this section." if any(x["kind"] == "heading" for x in items) else "This page has no headings, so I cannot tell where a section begins."
        return self.read_out(tree, place, n)

    def read_out(self, tree, place, n):
        head = tree.items[n]
        place["id"], place["was"], self.kind = head["id"], head, "heading"
        rows = pieces(words_after("\n".join(map(words.shown, tidy(tree.text(n, end_of(tree.items, n))).split("\n"))), head["name"]))
        if not rows:
            return f"{told_of(head)}. There are no words under it."

        def say(at):
            to, size = at, 0
            while to < len(rows) and (to == at or size + len(rows[to]) <= SAID):
                size += len(rows[to])
                to += 1
            return ("" if at else stop(told_of(head)) + " ") + " ".join(rows[at:to]) + ("" if to >= len(rows) else " Say more for the rest." if not at else ""), [], to
        return self.tell(tree, "text", len(rows), say)

    # ---- tables -----------------------------------------------------------
    def find_table(self, tree, place, nth=""):
        """The one he means: the one he named by its number, the one he is in, one that shows, or the only one. Gives it, and its number."""
        all_ = [x for x in tree.items if x["kind"] == "table"]
        if not all_:
            raise Unsure("no table here says that it is one")
        if nth:
            n = NUMBER[nth] - 1 if nth != "last" else len(all_) - 1
            if n >= len(all_):
                raise Trouble(f"there {'is only one table' if len(all_) == 1 else f'are only {len(all_)} tables'} on this page")
        else:
            at = self.spot(tree, place)
            after = [n for n, x in enumerate(all_) if at is not None and tree.items.index(x) > at]
            n = next((n for n, x in enumerate(all_) if x["id"] == place["table"]), next((n for n, x in enumerate(all_) if not x["off"]), after[0] if after else 0))
        x = all_[n]
        if x["id"] != place["table"]:
            place.update(table=x["id"], row=-1)
        return x, n + 1, len(all_)

    def table(self, step, tree, place):
        x, n, all_ = self.find_table(tree, place, step.get("nth") or "")
        tree.show(x)
        g = tree.grid(x)
        place["id"], place["was"], self.kind, place["row"] = x["id"], x, "", -1
        names = [c for c in g.names if c]
        first = (f"{short(x['name'], 60)}: " if x["name"] else f"Table {n} of {all_}: " if all_ > 1 else "A table with ") + f"{many(g.rows, 'row')} and {many(g.wide, 'column')}" + (f", {short(', '.join(names), 160)}" if names else "") + "."
        if not g.rows:
            return first

        def say(at):
            to = min(at + ROWS, g.rows)
            place["row"] = to - 1
            left = g.rows - to
            return ("" if at else first + " ") + " ".join(g.says(r) for r in range(at, to)) + (f" {many(left, 'more row')}." if left else " That was the last." if at else ""), [], to
        return self.tell(tree, "row", g.rows, say)

    def row(self, step, tree, place):
        x, _, _ = self.find_table(tree, place)
        g, way = tree.grid(x), step.get("way")
        n = step["n"] - 1 if step.get("n") else {"next": place["row"] + 1, "previous": place["row"] - 1, "first": 0, "last": g.rows - 1}.get(way, max(0, place["row"]))
        if not 0 <= n < g.rows:
            return "That was the last row." if way == "next" else "There is no row before this one." if way == "previous" else f"The table has only {many(g.rows, 'row')}."
        place["id"], place["was"], place["row"], self.kind = x["id"], x, n, ""
        tree.window.stir()
        g.show(n)
        return g.says(n)

    def column(self, step, tree, place):
        x, _, _ = self.find_table(tree, place)
        g = tree.grid(x)
        c = g.column(step["name"])
        if c is None:
            names = [a for a in g.names if a]
            return f"No column is called {short(step['name'], 40)}. " + (f"There are {short(', '.join(names), 200)}." if names else f"This table has {many(g.wide, 'column')} without a name. Say read column 1.")
        name, self.kind = (g.names[c] if c < len(g.names) else "") or f"Column {c + 1}", ""

        def say(at):
            to = min(at + FEW, g.rows)
            left = g.rows - to
            return ("" if at else f"{short(name, 40)}, {many(g.rows, 'row')}. ") + " ".join(stop(short(g.cell(r + g.first, c), 60) or "empty") for r in range(at, to)) + (f" {left} more." if left else " That was the last." if at else ""), [], to
        return self.tell(tree, "column", g.rows, say)

    # ---- taking one of them -----------------------------------------------
    def pick(self, step, tree, place):
        t, n = self.talk, step["n"] if step.get("n") else 0
        if not t or not t.those:
            raise Trouble("I have not read out a list that this could be from")
        if t.hwnd != tree.hwnd or t.key != tree.key:
            self.talk = None
            raise Trouble(f"the page changed since I read that out, say list the {t.what}s again")
        if n > len(t.those):
            return f"I read out only {len(t.those)}, so there is no number {n}."
        return self.take(t.those[n - 1], step["verb"], tree, place)          # the last one is number 0

    def it(self, step, tree, place):
        x = next((x for x in tree.items if x["id"] == place["id"]), None)
        if not x:
            raise Trouble("what you were at is gone, the page changed")
        if place["was"] and not same(x, place["was"]):         # the same place on the page, with something else in it by now
            raise Trouble(f"that is not what I read out any more, it is {told_of(x)} now")
        return self.take(x, step["verb"], tree, place)

    def take(self, x, verb, tree, place):
        now = next((n for n, y in enumerate(tree.items) if y["id"] == x["id"]), None)
        if now is None or not tree.web and not same(x, tree.items[now]):       # drawn anew, or counted anew: the only one that says the same is it
            like = [n for n, y in enumerate(tree.items) if same(x, y)]
            now = like[0] if len(like) == 1 else None
        if now is None or not same(x, tree.items[now]):
            raise Trouble(f"that one is not what it was when I read it out, say list the {x['kind']}s again")
        x, going = tree.items[now], verb in ("go to", "jump to", "scroll to", "show me", "read")
        if x["kind"] == "table" and verb == "read":
            place["table"] = x["id"]
            return self.table({}, tree, place)
        if x["kind"] == "heading" and verb == "read":
            tree.show(x)
            return self.read_out(tree, place, now)
        if x["kind"] == "link" and verb in ("go to", "jump to"):
            going = False                       # to go to a link is to follow it
        if x["kind"] == "heading" and not going:
            link = tree.link_in(x)
            if not link:
                return self.goto(tree, place, now) + " It is no link, so there is nothing to open."
            x = link
        elif going or x["kind"] in ("table", "part"):
            return self.goto(tree, place, now)
        return self.press(x, tree)

    def press(self, x, tree):
        """It is still the one he heard. The hands do the rest, and ask what they always ask."""
        L, window = self.host.terppilot, tree.window
        if not x["enabled"]:
            return f"{short(x['name'], 60)} is greyed out, so it cannot be pressed now."
        window.quit = lambda: L.halted          # a page that waits for something hears "stop", too
        tree.show(x)
        id = tree.row_of(x)
        if id is None or named(window.rows[id].get("label")) != x["name"]:
            raise Trouble(f"I cannot get hold of {short(x['name'], 60)} on this page")
        state = lambda: (getattr(window, "url", ""), window.title, [(r["role"], r.get("label"), r.get("value"), r.get("selected"), r.get("focused")) for r in list(window.rows.values())[:300]], len(getattr(window, "labels", ())))
        before, title, had, said = state(), window.title, L.pressed, short(x["name"], 60)

        def recheck(step):
            # A refresh or highlight can outlive the control, even when another Open still occupies its slot.
            current = window.read().rows.get(step["id"])
            if (not current or current.get("enabled") is False or step["id"] != id
                    or target(window, current) != x["target"]):
                raise Trouble("that control changed since I read it out, ask me for the list again")
            return current

        try:
            L.act(dict(do="click", id=id), window, **({"before_press": recheck} if "target" in x else {}))
        except PermissionError as e:
            raise No(str(e))
        except His as e:                        # the long way tells him what to do, and waits for him
            raise Unsure(str(e))
        end = time.perf_counter() + 1.5
        while time.perf_counter() < end or tree.web and time.perf_counter() < end + 6 and window.coming():
            L.check()
            try:
                (window.steady if tree.web else window.read)()
                if state() != before:
                    break
            except Stop:                        # it closed, or another page is coming
                if not native.u.IsWindow(w.HWND(tree.hwnd)):
                    return f"Pressed {said}, and the window closed."
            time.sleep(.05)
        else:
            return f"I pressed {said}, but nothing in the window changed."
        try:
            if L.pressed and L.pressed is not had and L.pressed.complaint(window.read(), "few") and (no := L.honest()):
                return no
        except Stop:
            pass
        return f"Pressed {said}. Now {stop(short(window.title, 70))}" if window.title and window.title != title else f"Pressed {said}."

    # ---- the end ----------------------------------------------------------
    def noted(self, goal, r):
        """Something else was done in between, so "the third one" is not one of these any more. Hearing it again is nothing else."""
        if not self.mine and not any(s.get("do") == "narrate" for s in r.get("steps") or []):
            self.forget_talk()
        self.mine = False

    def forget_talk(self):
        self.talk, self.when, self.kind = None, 0.0, ""

    def forget(self):
        self.forget_talk()
        self.places.clear()

    def close(self):
        self.forget()


def words_after(text, head):
    """What stands behind the heading. It may be broken over several lines there."""
    left, n = head.replace(" ", ""), 0
    while left and n < len(text):
        if text[n] == left[0]:
            left = left[1:]
        elif not text[n].isspace():
            return text
        n += 1
    return text[n:].lstrip()
