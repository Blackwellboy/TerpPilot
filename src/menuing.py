"""Menus, lists and trees by voice, without a model: "open the File menu", "what's in this menu", "the third one", "close the menu", "right click on Budget",
"expand Documents", "next item", "select the first three", "add the fifth to the selection", "open it".

Most menus of normal programs never come up on the screen for this: knobs.py reads what is in them and gives the command directly. So "open" here means that they are read out,
and that what he says next is looked for in them. On a page the menu really opens. That lasts for a while and ends when he goes somewhere else. What was read out is only a list of names:
the choice goes through TerpPilot.act with the whole name, which looks it up again and asks him about Delete, also when all he said was "the third one".
"""
import json
import re
import time
import types

import chords
import gaming
import knobs
import native
import words
from native import u
from page import comtypes
from pilot import CAPTION, His, No, Stop, Unsure, runs
from pc import Trouble

LASTS = 40              # seconds in which "the third one" still means what was read out
SOME = 10               # so many names are read out at once
ROWS = {"ListItem", "DataItem", "TreeItem"}
OPENERS = {"Button", "SplitButton", "Hyperlink", "MenuItem"}
ORD = {x: i for i, x in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split(), 1)}
ORD |= {f"{i}{'th' if 10 < i < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(i % 10, 'th')}": i for i in range(1, 100)} | {"last": -1, "bottom": -1, "top": 1}
NTH = "(?:" + "|".join(sorted(ORD, key=len, reverse=True)) + ")"
COUNT = r"(?:\d{1,2}|" + "|".join(x for x, n in words.DIGITS.items() if n != "0") + ")"
THING = r"(?:one|item|entry|option|choice|command|row|line in the list|file|folder|message|mail|email|picture|photo|song)"
THINGS = r"(?:items|entries|options|rows|ones|files|folders|messages|mails|emails|pictures|photos|songs)"
NUMBERED = r"(?:item|entry|option|row|number)"
THIS = r"(?:it|that|this|that one|this one|the (?:selected|marked|current) (?:one|item|entry|file|folder|row))"

MENU = re.compile(r"(?:(?:open|show me|show|pull down|bring up|read me|read out|read|go to|what's in|what is in|whats in)(?: up)? )?(?:the |its )?(?P<name>.+?) menu")
MAIN = re.compile(r"open (?:up )?(?:the|its|this page's) (?:main |page )?menu")
WHAT = re.compile(r"(?:what's|what is|whats|what do we have|what else is) (?:in|on) (?:this|that|the|it|there)(?: open)?(?: menu)?|what does (?:this|that|the|it)(?: menu)? (?:offer|say|have)|(?:read|read out|read me|repeat|say)(?: me)? (?:this|that|the) menu(?: again| out)*|(?:what are|read)(?: me)?(?: out)? (?:the|my) (?:options|entries|choices)(?: again)?|menu options")
MORE = re.compile(r"(?:read |say |tell me |give me |show me )?(?:the )?(?:more|rest)(?: of (?:it|them|the menu|the list))?|(?:read|go) on|keep reading|what else(?: is (?:there|in it|in there))?|and then")
SHUT = re.compile(r"(?:close|leave|dismiss|exit|cancel|hide|get out of|go out of|get rid of)(?: out of)?(?: the| this| that)?(?: open)?(?: right[ -]?click| (?!start )\w+)? menus?")
RIGHT = re.compile(r"(?:right[ -]?click|right[ -]?tap)(?: on)? (?P<what>.+)|(?:open|show|show me|bring up|read)? ?(?:the )?(?:context|right[ -]?click) menu (?:of|for|on|from) (?P<of>.+)|(?P<bare>(?:open|show|show me|bring up) (?:the |its |this |that )?(?:context|right[ -]?click) menu)")
FOLD = re.compile(r"(?P<way>expand|unfold|collapse|fold up|fold)(?: up)? (?P<what>.+?)|(?P<under>what's|what is|whats|what do i have|show me what's|show me what is) under (?P<of>.+)")
STEP = re.compile(rf"(?:(?:go to |select |take me to )?(?:the )?)(?P<way>next|previous|prev|following)(?: (?P<said>{THING}))?|(?:go |move )?(?P<by>down|up|back) (?:one|an) (?P<one>item|entry|row|option)|(?:go to |select )?(?:the )?(?P<end>first|last) (?:item|entry|row|option)(?: (?:in|of) the (?:list|menu))?")
SHOWN = re.compile(r"(?:read|read out|read me|what's in|what is in|whats in|what is on|what's on)(?: me)?(?: out)? (?:the|this|that) list(?: again)?|what (?:items|entries|options) (?:are there|are in (?:the|this) list|does (?:the|this) list have)")
NTH_ONE = re.compile(rf"(?:(?P<verb>open|select|choose|pick|take|click|press|go to|highlight|mark)(?: on)? )?(?:the )?(?:(?P<nth>{NTH})(?: {THING})?|{NUMBERED} (?P<n>{COUNT}))(?: (?:in|on|from|of) (?:the|this|that) (?:menu|list))?")
ENDS = re.compile(r"(?:go to )?(?:the )?(?:top|bottom)")          # that is about scrolling
FIRSTS = re.compile(rf"(?:select|mark|highlight|pick)(?: just| only)?(?: the)? (?P<end>first|top|last|bottom) (?P<n>{COUNT})(?: {THINGS})?(?: (?:in|on|of) (?:the|this) list)?")
RANGE = re.compile(rf"(?:select|mark|highlight|pick) (?:{THINGS}|numbers) (?:from )?(?P<a>{COUNT}) (?:to|through|till|until) (?P<b>{COUNT})|(?:select|mark|highlight|pick) (?:from )?the (?P<c>{NTH})(?: {THING})? (?:to|through|till|until) the (?P<d>{NTH})(?: {THING})?")
ADD = re.compile(r"(?:add|also select|also add|select also|also pick) (?P<what>.+?)(?P<to> to (?:the|my) selection| too| as well)?|select (?P<too>.+?) (?:too|as well)")
DROP = re.compile(r"(?:remove|take|drop|leave) (?P<what>.+?) (?:from|out of|off) (?:the|my) selection|(?:unselect|deselect|unmark) (?P<un>.+)")
OPEN = re.compile(rf"(?P<verb>open|choose|pick|take|select|click|press)(?: on)? {THIS}|(?:yes )?(?:that|this) one")
CHOOSE = re.compile(r"(?:(?P<loose>choose|pick|select|click|press|tap|hit)|open|take|go to|go into)(?: on)?(?: the)? (?P<what>.+?)(?: (?:in|from) (?:the|this|that) menu)?")
KIND = re.compile(r" (?:folder|file|icon|button|item|row|link|entry|section|branch|group|option|command)$")
MEANT = re.compile(THIS + r"|the selection|them|these|those")
ELSEWHERE = re.compile(r".*\b(?:file|folder|message|mail|email|picture|photo|song)(?: (?:in|on|from|of) .+)?")          # no entry of a menu is called that: "open the last email" is about something else
SONG = re.compile(r".*\bsong")            # the next one is the player's
LEAVE = {"close", "exit", "quit", "stop", "back", "cancel", "yes", "no", "ok", "okay"}         # these alone mean something without any menu


def number(text):
    x = words.numbers(text or "")
    return int(x[0]) if len(x) == 1 and x[0].isdigit() else None


def bare(text):
    """A name as it is said: small letters, and nothing but words."""
    return " ".join(words.clean(str(text or "").replace("_", " ")))


def tidy(name):
    """A menu entry without its underlined letter and its three dots."""
    return re.sub(r"(?:\.{3}|\u2026)$", "", re.sub(r"&(&?)", r"\1", str(name or "").partition("\t")[0]).strip()).strip()


def said(name):
    """And without the shortcut that some programs write into it."""
    short = knobs.bare(name.casefold())
    return name[:len(short)].strip() if short and name.casefold().startswith(short) else name


def fits(want, names):
    """Which of these he means: the whole name first, then the only ones that begin with his words, then those that have all of them. More than one is no answer."""
    want, have = bare(want), [bare(said(n)) for n in names]
    for test in (lambda n: n == want, lambda n: n.startswith(want + " "), lambda n: f" {want} " in f" {n} "):
        if hits := [i for i, n in enumerate(have) if want and test(n)]:
            return hits
    return []


def heard(want, now):
    """The names of what was read out, as he can say them. In a menu "&" marks the underlined letter, and "Pr&int" is print. Some programs leave the marks out, and there it is a part of the name, "R&D", as it is on a page."""
    if getattr(now, "kind", "") not in ("menu", "popup"):
        return now.names
    query = f" {bare(want)} "

    def label(name):
        # Keep an ampersand when both sides were spoken, even for a prefix
        # like "R&D" in "R&D settings". "end copy" never spans "S&end".
        if "&" in name and " " in query.strip():
            name = re.sub(r"\w+(?:&\w+)+", lambda m: m[0].replace("&", "&&") if f" {bare(m[0])} " in query else m[0], name)
        return tidy(name)
    return [label(n) for n in now.names]


def listed(names, most=SOME):
    return ", ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def on_page(window):
    return hasattr(window, "tap")


def grey(hwnd):
    """Is a dialog open over it, which has to be answered first?"""
    return bool(u.IsWindow(hwnd) and not u.IsWindowEnabled(hwnd))


class Offer:
    """What was read out last, in which window, and where he is in it."""
    old = False                             # something else was done since: he can still have it closed, and "the third one" is not of it

    def __init__(self, window, kind, names, title="", path=(), row=None, ids=(), on=()):
        """kind: "menu" of a normal program, "page" for one that stands open on a page, "browser" for the browser's own over a page, "popup" for one that somebody else opened, "rows" for a list or tree.
        path: the menus on the way there. row: what was right-clicked, as (number, role, name). ids: the numbers of the entries, where they have some. on: which have a tick."""
        self.hwnd, self.kind, self.names, self.title, self.path = window.at["window_id"], kind, list(names), title, list(path)
        self.row, self.ids, self.on, self.at, self.told, self.time = row, list(ids), set(on), None, 0, time.time()
        self.heard = []                     # what was read out to him of a list, which can change afterwards
        self.word = "selected" if kind == "rows" else "on"
        self.place = place(window, kind)

    def holds(self, window):
        """Does "the third one" still mean what was read out?"""
        return time.time() - self.time < LASTS and self.there(window)

    def there(self, window):
        """Is he still where it was read out? A menu on a page can stand open much longer than its numbers count."""
        return bool(window is not None and window.at["window_id"] == self.hwnd and place(window, self.kind) in (self.place, "") and not grey(self.hwnd))


def place(window, kind):
    """What has to stay the same: the page, or for a list the title of its window, which says which folder is open."""
    return (getattr(window, "url", "") or "").split("#")[0] if on_page(window) else native.title(window.at["window_id"]) or "" if kind == "rows" else ""


KEEP = ("menuing", "narrate", "keyboard", "key", "scroll", "scrolls", "pointer", "field", "listen")        # after these he can still go on in the menu


class Menuing:
    DO = {"menuing"}
    PROMPT = ""             # said in a few fixed ways, and none of them needs a model

    def __init__(self, host):
        self.host, self.now, self.outcome, self.mine = host, None, "", False

    # ---- his words --------------------------------------------------------
    def quick(self, text, window):
        if window is None:
            return None
        asked = getattr(getattr(self.host, "terppilot", None), "open", False)          # "Which Kim?" was asked since, and "the second one" is his answer to that
        now = self.now if self.now and not asked and not self.now.old and self.now.holds(window) else None
        if not now and self.now and self.now.kind != "rows" and SHUT.fullmatch(text) and (self.now.holds(window) or self.now.kind in ("page", "browser") and self.now.there(window) and self.stands(window, self.now)):       # it can still stand open
            return dict(do="menuing", act="close")
        step = self.in_menu(text, now) if now and now.kind != "rows" else self.in_rows(text, now) if now else None
        return step or self.anywhere(text, window, now)

    def in_menu(self, t, now):
        """While a menu is read out or open."""
        do = lambda act, **k: dict(do="menuing", act=act, **k)
        if WHAT.fullmatch(t):
            return do("read")
        if MORE.fullmatch(t):
            return do("more") if now.told < len(now.names) else None
        if SHUT.fullmatch(t):
            return do("close")
        names = heard(t, now)
        if (hits := fits(t, names)) and bare(said(names[hits[0]])) == bare(t) and t not in LEAVE:       # "save as", and nothing else
            return do("choose", name=t)
        if ELSEWHERE.fullmatch(t) and (STEP.fullmatch(t) or NTH_ONE.fullmatch(t)):
            return None
        if (m := NTH_ONE.fullmatch(t)) and not ENDS.fullmatch(t):
            return do("step" if m["verb"] in ("go to", "highlight", "mark") else "choose", n=ORD[m["nth"]] if m["nth"] else number(m["n"]))
        if (m := STEP.fullmatch(t)) and m["said"] != "song":           # that one is the player's, whatever is read out
            return do("step", way=self.way(m))
        if OPEN.fullmatch(t):
            return do("choose") if now.at is not None else None
        if (m := CHOOSE.fullmatch(t)) and (hits := fits(m["what"], names := heard(m["what"], now))) and (m["loose"] or bare(said(names[hits[0]])) == bare(m["what"])):       # "open notes" can be the app, unless an entry is called just that
            return do("choose", name=m["what"], more=True)
        return None

    def in_rows(self, t, now):
        """While he goes through a list or tree."""
        do = lambda act, **k: dict(do="menuing", act=act, **k)
        if MORE.fullmatch(t):
            return do("more") if now.told < len(now.names) else None
        if (m := STEP.fullmatch(t)) and not SONG.fullmatch(t) and m["said"] != "song":
            return do("step", way=self.way(m))
        if m := OPEN.fullmatch(t):
            return do("open" if m["verb"] == "open" else "select") if now.at is not None else None
        if (m := NTH_ONE.fullmatch(t)) and not ENDS.fullmatch(t):
            return do("open" if m["verb"] == "open" else "select", n=ORD[m["nth"]] if m["nth"] else number(m["n"]))
        if m := ADD.fullmatch(t):
            if at := self.whose(m["what"] or m["too"]):
                return do("add", **at)
        return None

    @staticmethod
    def way(m):
        return m["end"] or ("next" if (m["way"] or m["by"]) in ("next", "following", "down") else "previous")

    @staticmethod
    def whose(what):
        """"The fifth one", "item five": which that is, or nothing if it is something else."""
        m = NTH_ONE.fullmatch(what or "")
        return dict(n=ORD[m["nth"]] if m["nth"] else number(m["n"])) if m and not m["verb"] else None

    def anywhere(self, t, window, now):
        """What is clear without anything before it. A name counts only if it stands in this window."""
        do = lambda act, **k: dict(do="menuing", act=act, **k)
        if t.endswith("menu") and MAIN.fullmatch(t):
            return do("open", name="menu") if on_page(window) and self.top(window, "menu") else None
        if m := RIGHT.fullmatch(t):
            what = "that" if m["bare"] else (m["what"] or m["of"]).strip()
            if MEANT.fullmatch(what):
                return do("right") if self.meant(window, now) else None
            return do("right", name=what, more=not m["of"]) if self.find(window, what) else None
        if SHUT.fullmatch(t):
            return do("close") if self.popup(window) else None
        if WHAT.fullmatch(t):
            return do("read") if ("menu" in t or "option" in t) and self.popup(window) else None
        if (m := MENU.fullmatch(t)) and self.top(window, m["name"]):
            return do("open", name=m["name"])
        if m := FOLD.fullmatch(t):
            what, way = m["what"] or m["of"], "read" if m["under"] else "open" if m["way"] in ("expand", "unfold") else "closed"
            if MEANT.fullmatch(what):
                return do("fold", way=way) if self.meant(window, now, {"TreeItem"}) else None
            return do("fold", name=what, way=way, more=True) if self.find(window, what, self.folds(window)) else None
        rows = lambda: [r for r in self.rows(window).values() if self.picks(window, r)]
        if SHOWN.fullmatch(t):
            return do("list") if rows() else None
        if (m := STEP.fullmatch(t)) and (m["said"] or m["one"] or m["end"]) and m["said"] not in ("one", "song", "message", "mail", "email", "picture", "photo", "choice", "command", "option"):      # the next song is the player's
            return do("step", way=self.way(m)) if rows() else None
        if m := FIRSTS.fullmatch(t):
            n = number(m["n"])
            return do("some", **(dict(a=1, b=n) if m["end"] in ("first", "top") else dict(a=-n, b=-1)), more=not re.search(THINGS, t)) if n and rows() else None        # "the first three words" is something else
        if m := RANGE.fullmatch(t):
            return do("some", a=number(m["a"]) if m["a"] else ORD[m["c"]], b=number(m["b"]) if m["b"] else ORD[m["d"]]) if rows() else None
        for rule, act in ((ADD, "add"), (DROP, "drop")):
            if (m := rule.fullmatch(t)) and (act == "drop" or m["to"] == " to the selection" or m["to"] == " to my selection" or m["too"] or t.startswith(("also select", "select also"))) and rows():
                what = m["what"] or m["too" if act == "add" else "un"]
                if at := self.whose(what):
                    return do(act, **at)
                return do(act, name=what) if self.find(window, what, lambda r: self.picks(window, r)) else None
        return None

    # ---- what is in the window --------------------------------------------
    @staticmethod
    def rows(window):
        """As it was read last. Only a window that nobody has read yet is read here, and never while he is still talking."""
        if not window.rows and not getattr(window, "hasty", False):
            getattr(window, "recent", window.read)()
        return window.rows

    @staticmethod
    def picks(window, r):
        """An entry of a list or tree that can be selected. On a page many lines are called list items that nobody can pick."""
        return r["role"] in ROWS and bool(r.get("label")) and r.get("enabled") is not False and (not on_page(window) or r.get("selected") is not None)

    @staticmethod
    def folds(window):
        """A test for what can be opened and closed: what is in a tree, and buttons that say so."""
        def test(r):
            if r["role"] == "TreeItem":
                return True
            if r["role"] not in OPENERS or not r.get("web") or not r.get("el") or getattr(window, "hasty", False):
                return False
            try:
                return bool(knobs.opener(r["el"]))
            except comtypes.COMError:
                return False
        return test

    def find(self, window, name, test=lambda r: True):
        """The controls with this name: [(number, row)]. "Budget" is also Budget.xlsx, if nothing is called just that."""
        name = re.sub(r"^(?:the|my|this|that) (?=.)", "", bare(name))
        for want in dict.fromkeys((name, KIND.sub("", name))):
            rows = [(i, r) for i, r in self.rows(window).items() if r["role"] != "Text" and r.get("label") and r["label"] not in CAPTION and not r.get("is_password")]
            if hits := [rows[i] for i in fits(want, [r["label"] for _, r in rows])]:
                whole = [x for x in hits if bare(x[1]["label"]) == want]
                close = whole or [x for x in hits if x[1]["role"] in ROWS and bare(x[1]["label"]).startswith(want + " ")]       # of a button he says the whole name
                if close := [x for x in close if test(x[1])]:
                    return close
        return []

    def one(self, window, name, test=lambda r: True):
        hits = self.find(window, name, test)
        if not hits:
            raise Unsure(f"I do not see {name[:60]!r} here")
        if len(hits) > 1:
            names = list(dict.fromkeys(r["label"][:60] for _, r in hits))
            raise Trouble(f"{len(hits)} things here are called {names[0]}" if len(names) == 1 else f"More than one fits: {listed(names, 5)}. Say the whole name")
        return hits[0]

    def meant(self, window, now, roles=ROWS):
        """What "that" is: where he is in the list, or what is selected there. (number, row) or nothing."""
        rows = self.rows(window)
        if now and now.kind == "rows" and now.at is not None and (hit := self.same(window, now, now.at)) and hit[1]["role"] in roles:
            return hit
        some = [(i, r) for i, r in rows.items() if r.get("selected") and r["role"] in roles and r.get("label")]
        some = [x for x in some if x[1]["role"] != "TreeItem"] or some          # in a folder window the folder at the left is selected as well
        return next((x for x in some if x[1].get("focused")), some[0] if some else None)

    def same(self, window, now, k):
        """That entry of the list as it is now. The numbers of a normal window move, the name does not."""
        name, rows = now.names[k], self.rows(window)
        if (r := rows.get(now.ids[k])) and r.get("label") == name:
            return now.ids[k], r
        hits = [(i, r) for i, r in rows.items() if r["role"] in ROWS and r.get("label") == name]
        return hits[0] if len(hits) == 1 else None

    def top(self, window, name):
        """The menu with this name: (what it is called, its number if it is a button), or nothing."""
        name, rows = bare(re.sub(r"^(?:the|its|this|that) ", "", name)), self.rows(window)
        if not name or name in ("start", "context", "right click", "this", "that", "the", "a", "my"):
            return None
        page, called = on_page(window), {name, f"{name} menu"} | ({"main menu", "open menu", "open main menu", "navigation menu"} if name == "menu" else set())
        behind = lambda r: r["role"] == "MenuItem" or r["role"] in ("Button", "SplitButton") and (page or "expand" in (r.get("actions") or []))
        hits = [(i, r) for i, r in rows.items() if behind(r) and bare(said(tidy(r.get("label")))) in called]
        hits = [x for x in hits if x[1]["role"] == "MenuItem"] or hits
        if not page and not (hits and hits[0][1]["role"] != "MenuItem"):
            if gaming.closed(window.at["window_id"]):
                return None
            hwnd = window.at["window_id"]                   # while he is still talking only the names on the bar are read, and never a Java program: that takes long
            own = ([x[0] for x in knobs.entries(u.GetMenu(hwnd))] if getattr(window, "hasty", False) else [p[0] for p in knobs.commands(hwnd)]) + [r["label"] for _, r in hits]
            return next(((tidy(x), None) for x in own if bare(tidy(x)) == name), None)
        return (tidy(hits[0][1]["label"]), hits[0][0]) if len(hits) == 1 else None

    @staticmethod
    def popup(window):
        """A menu of Windows' own kind that is open right now, whoever opened it: (its windows, its menu, what is in it), or nothing. The last one that came up is on top."""
        if not (pid := window.at.get("pid")) or gaming.closed(window.at["window_id"]):
            return None
        try:
            open_ = [h for h in knobs.tops(pid) if native.kind(h) == knobs.POPUP]
            menu = knobs.send(open_[0], 0x1E1) if open_ else 0
            names = [x[0] for x in knobs.entries(menu)] if menu else []
        except ValueError:                      # it does not answer
            return None
        return (open_, menu, names) if any(names) else None

    @staticmethod
    def path_to(hwnd, menu):
        """Which menu of the window's own menu bar that is, as the names on the way there."""
        def walk(at, path, depth):
            for name, _, deep, _ in knobs.entries(at) if at else ():
                if deep and name:
                    if deep == menu:
                        return path + [tidy(name)]
                    if depth and (hit := walk(deep, path + [tidy(name)], depth - 1)):
                        return hit
        return walk(u.GetMenu(hwnd), [], 3)

    def group(self, window, now=None):
        """The list he means, in its order: [(number, row)]. The one he was in, else the one with the cursor or a selection in it."""
        rows, some = window.rows, {}
        for i, r in rows.items():
            if self.picks(window, r):
                some.setdefault(self.nest(window, r), []).append((i, r))
        if now and now.kind == "rows":
            for x in some.values():
                if len({r["label"] for _, r in x} & set(now.names)) > min(len(x), len(now.names)) / 2:          # what is under one folder is a part of its tree
                    return x
        if not some:
            raise Unsure("there is no list here that I can read")
        rank = lambda x: (any(r.get("focused") for _, r in x), x[0][1]["role"] != "TreeItem", any(r.get("selected") for _, r in x))
        best = sorted(some.values(), key=rank, reverse=True)
        if len(best) > 1 and rank(best[0]) == rank(best[1]):
            raise Trouble("There is more than one list here. Select something in the right one by its name first")
        return best[0]

    @staticmethod
    def nest(window, r):
        """Which list it is in. The groups of a folder window are all one list, and so are all branches of a tree."""
        if r["role"] == "TreeItem":
            return "tree"
        if on_page(window):
            try:
                p = knobs.pattern(r["el"], 10010, knobs.uia()[1].IUIAutomationSelectionItemPattern)
                return tuple(p.CurrentSelectionContainer.GetRuntimeId())
            except (AttributeError, KeyError, TypeError, ValueError, comtypes.COMError):       # it does not say
                return r["role"]
        up = r.get("parent_index")
        while (window.rows.get(up) or {}).get("role") == "Group":
            up = window.rows[up].get("parent_index")
        return r["role"], up

    # ---- what he asked for ------------------------------------------------
    def serve(self, step, window):
        self.outcome, act, self.mine = "", step["act"], True
        if window is None:
            raise Trouble("no window is open in front")
        if self.now and (self.now.old and act != "close" or act != "right" and not (self.now.there if act == "close" else self.now.holds)(window)):
            self.now = None
        try:
            if act != "close":
                window.read()
            return getattr(self, "do_" + act)(step, window)
        except PermissionError as e:
            self.now = None
            raise No(str(e))
        except His as e:                        # the long way tells him what to do, and waits for him
            raise Unsure(str(e))
        except comtypes.COMError:
            self.now = None
            raise Trouble("the window changed while I was doing that")

    def noted(self, goal, r):
        """Something else was done since, so "the second one" is not of this menu any more. Hearing it again, a key, the mouse and the like are nothing else."""
        if not self.mine and not all(s.get("do") in KEEP for s in r.get("steps") or [{}]) and self.now:
            self.now.old = True
        self.mine = False

    def told(self, step):
        return dict(close="The menu is closed").get(step.get("act"), "Done")

    def act(self, step, window):
        """Through the same hands as everything, with the same questions. Gives the names if it only led to a menu."""
        L = self.host.terppilot
        L.offers, n = [], len(L.told)
        try:
            L.act(step, window)
        finally:
            del L.told[n:]                      # it is said here, in a way to listen to
        return [x[-1] for x in L.offers if x and x[-1]]

    # ---- reading out
    def offer(self, now, more=False):
        """Keeps it as what he means from now on, and says what is in it."""
        self.now, now.time, now.heard, start = now, time.time(), now.names, now.told if more else 0
        some, now.told = now.names[start:start + SOME], min(len(now.names), start + SOME)
        names = ", ".join(said(tidy(x)) + f" ({now.word})" * (x in now.on) for x in some)
        rest = len(now.names) - now.told
        return (f"{now.title}, {len(now.names)} {'entry' if len(now.names) == 1 else 'entries'}: " if not more else "") + names + (f". Say more for the other {rest}" if rest else "") + "."

    def do_read(self, step, window):
        if self.now and self.now.kind != "rows":
            return self.offer(self.now)
        if not (up := self.popup(window)):
            raise Trouble("no menu is open")
        path = self.path_to(window.at["window_id"], up[1])
        names, on = [x for x in up[2] if x], [x for i, x in enumerate(up[2]) if x and knobs.ticked(up[1], i)]
        return self.offer(Offer(window, "menu" if path else "popup", names, f"The {path[-1]} menu" if path else "This menu", path or (), on=on))

    def do_more(self, step, window):
        if not self.now or self.now.told >= len(self.now.names):
            raise Trouble("that was all of it")
        return self.offer(self.now, True)

    def do_open(self, step, window):
        if "name" not in step:
            return self.enter(step, window)
        hit = self.top(window, step["name"])
        if not hit:
            raise Unsure(f"I see no menu called {step['name'][:60]!r} here")
        name, id = hit
        title = name if re.search(r"(?i)menu$", name) else f"The {name} menu"
        self.put_away(window)
        if on_page(window):
            return self.unfolds(window, id, name, title)
        names = self.act(dict(do="menu", id=id, path=[]) if id is not None else dict(do="menu", path=[name]), window)
        if not names:
            self.now = None
            return f"I opened {title[0].lower() + title[1:]}, but it does not say what is in it."
        return self.offer(Offer(window, "menu", names, title, [] if id is not None else [name], self.key(window, id), on=getattr(window, "ticks", ())))

    @staticmethod
    def key(window, id):
        return None if id is None else (id, window.rows[id]["role"], window.rows[id].get("label")) if id in window.rows else None

    def unfolds(self, window, id, name, title):
        """Presses something on a page that brings a menu up, or makes a choice in one."""
        had, was = {r["id"] for r in window.body if r["role"] in knobs.PICK}, self.state(window)
        self.now = None
        self.act(dict(do="click", id=id), window)
        end, new, last = time.perf_counter() + 1.5, [], None
        while time.perf_counter() < end:
            self.host.terppilot.check()
            try:
                rows = [r for r in window.steady().body if r["id"] not in had and r["role"] in knobs.PICK and r["label"]]
            except Stop:                        # it leads to another page
                break
            new = [r for r in rows if r["role"] == "MenuItem"]
            if new and [r["id"] for r in new] == last:
                return self.offer(Offer(window, "page", [r["label"] for r in new], title, ids=[r["id"] for r in new], on=[r["label"] for r in new if r.get("selected")]))
            if not new and title != name and rows and [r["id"] for r in rows] == last:          # a menu that is made of links or list items
                return self.offer(Offer(window, "page", [r["label"] for r in rows], title, ids=[r["id"] for r in rows]))
            if not new and title == name and self.state(window) != was:                         # a choice, and it did something
                break
            last = [r["id"] for r in new or rows]
            time.sleep(.04)
        return self.after(window, said(name), was, 0) if title == name else f"I pressed {said(name)}, but no menu came up that I can read."

    def do_right(self, step, window):
        """The right-click menu of something. In a normal program it is read and closed again; on a page it stays open."""
        id, row = self.one(window, step["name"]) if "name" in step else self.meant(window, self.now if self.now and self.now.holds(window) else None) or (None, None)
        if id is None:
            raise Unsure("nothing is selected here")
        if runs(window, row):
            raise Trouble("In a terminal a right click can paste, and what is pasted there can run. Say paste instead")
        self.put_away(window)
        name, had = row["label"][:60], {r["id"] for r in window.body} if on_page(window) else set()
        names = self.act(dict(do="menu", id=id, path=[]), window)
        if not names:
            raise Trouble(f"no menu came up for {name}")
        title, kind, ids = f"The menu of {name}", "menu", []
        if on_page(window):                     # is it one of the page, or the browser's own?
            rows = [r for r in window.steady().body if r["id"] not in had and r["role"] in knobs.PICK and r["label"] in names]
            rows = [r for r in rows if r["role"] == "MenuItem"] or rows
            kind = "page" if rows else "browser"
            names, ids = ([r["label"] for r in rows], [r["id"] for r in rows]) if rows else (names, [])
        return self.offer(Offer(window, kind, names, title, row=(id, row["role"], row["label"]), ids=ids, on=getattr(window, "ticks", ())))

    # ---- choosing from it
    def entry(self, step, now):
        """Which of the names he means."""
        if step.get("name"):
            hits = fits(step["name"], heard(step["name"], now))
            if len(hits) != 1:
                raise Trouble(f"More than one fits: {listed([said(tidy(now.names[i])) for i in hits], 5)}. Say the whole name" if hits else f"{step['name'][:60]} is not in it")
            return hits[0]
        n = step.get("n") if step.get("n") is not None else None if now.at is None else now.at + 1
        if not n:
            raise Trouble("Say which one")
        if abs(n) > len(now.names):
            raise Trouble(f"there {'is' if len(now.names) == 1 else 'are'} only {len(now.names)}")
        return n - 1 if n > 0 else len(now.names) + n

    def do_choose(self, step, window):
        now = self.now
        if not now or now.kind == "rows":
            raise Trouble("no menu is open any more. Open it again first")
        k = self.entry(step, now)
        name = now.names[k]
        shown, path = tidy(name), now.path + [tidy(name)]
        if now.kind == "page":
            id = now.ids[k]
            if (window.rows.get(id) or {}).get("label") != name:
                self.now = None
                raise Trouble("that menu is not open any more. Open it again first")
            return self.unfolds(window, id, name, name)
        if now.kind == "popup":
            hits = [i for i, r in window.rows.items() if r["role"] == "MenuItem" and tidy(r.get("label")) == shown]
            if len(hits) != 1:
                raise Trouble("I can read that menu, but not press in it. Close it, and say right click with the name of the thing")
            step = dict(do="click", id=hits[0])
        else:
            self.put_away(window)
            step = dict(do="menu", path=path)
            if now.row:
                step["id"] = self.again(window, now.row)
        was, had = self.state(window), self.tops(window)
        self.now = None
        if names := self.act(step, window):
            return self.offer(Offer(window, now.kind, names, f"The {said(shown)} menu", path, now.row, on=getattr(window, "ticks", ())))
        return self.after(window, said(shown), was, 1.5, had)

    @staticmethod
    def again(window, key):
        """What was right-clicked, by the number it has now."""
        id, role, name = key
        same = [i for i, r in window.rows.items() if (r["role"], r.get("label")) == (role, name)]
        if len(same) != 1 and (not on_page(window) or id not in same):          # a page never gives a number twice
            raise Trouble(f"{name[:60]} is not there any more" if not same else f"{len(same)} things here are called {name[:60]}, so I am not sure which one it was")
        return same[0] if len(same) == 1 else id

    @staticmethod
    def tops(window):
        return set(knobs.tops(window.at["pid"])) if window.at.get("pid") else set()

    @staticmethod
    def state(window):
        """What a choice can change that is seen from outside."""
        rows = [(r.get("label"), r.get("value"), r.get("selected"), r.get("open")) for r in list(window.rows.values())[:300]]
        return (getattr(window, "url", ""), window.title, len(window.rows), rows) if on_page(window) else (chords.looks(window.at["window_id"]), len(window.rows), rows)

    def after(self, window, name, was, wait=1.5, had=None):
        """What came of it. Only what is seen counts."""
        L, end, seen, self.outcome = self.host.terppilot, time.perf_counter() + wait, None, f"Chose {name}."
        while True:
            L.check()
            try:
                window.steady() if on_page(window) else window.read()
                changed = self.state(window) != was
            except Exception:                   # it closed, or another page is coming
                changed = True
                if not u.IsWindow(window.at["window_id"]):
                    return None
            new = [native.title(h) for h in knobs.tops(window.at["pid"]) if h not in had and h != window.at["window_id"]] if had is not None and window.at.get("pid") else []
            if new := [x for x in new if x]:
                return f"Chose {name}. {new[0][:80]} is open."
            seen = seen or changed and time.perf_counter()
            if seen and (had is None or time.perf_counter() - seen > .3):       # a dialog can come a moment later
                break
            if not seen and time.perf_counter() >= end:
                return L.honest() or f"I chose {name}, but nothing in the window changed that I can see."
            time.sleep(.05)
        try:
            return L.honest() if L.pressed and L.pressed.complaint(window, "few") else None
        except Stop:                            # it closed meanwhile
            return None

    # ---- closing it
    def put_away(self, window):
        """A menu that stands open on the screen, before another one is opened."""
        now, self.now = self.now, None
        if up := self.popup(window):
            self.escape(up[0])
        elif now and now.kind in ("page", "browser") and now.there(window) and self.stands(window, now):
            self.act(dict(do="key", keys="escape"), window)
            knobs.until(lambda: not self.stands(window, now), .6)
            window.steady()

    @staticmethod
    def stands(window, now):
        """Is it still open? If not, Escape would close something else."""
        if now.kind == "page":
            there = window.steady().rows
            return any((there.get(i) or {}).get("label") == n for i, n in zip(now.ids, now.names))
        try:
            for h in knobs.tops(window.at["pid"]):
                if h != now.hwnd and u.GetParent(h) == now.hwnd and knobs.elements(knobs.uia()[0].ElementFromHandle(h), knobs.MENUITEM):
                    return True
        except comtypes.COMError:               # it is just closing
            pass
        return False

    @staticmethod
    def escape(open_):
        """The same way in which knobs.py closes the menus that it opened."""
        for h in open_:
            for _ in range(20):
                if not u.IsWindowVisible(h):
                    break
                u.PostMessageW(h, 0x100, knobs.ESCAPE, 1)
                time.sleep(.02)

    def do_close(self, step, window):
        now = self.now
        if not now and not self.popup(window):
            raise Trouble("no menu is open")
        self.put_away(window)
        if self.popup(window) or now and now.kind in ("page", "browser") and self.stands(window, now):
            raise Trouble("the menu is still open")
        self.outcome = "The menu is closed."

    # ---- trees
    def do_fold(self, step, window):
        id, row = self.one(window, step["name"], self.folds(window)) if "name" in step else self.meant(window, self.now, {"TreeItem"}) or (None, None)
        if id is None:
            raise Unsure("nothing in a tree is selected here")
        return self.fold(window, id, row, step["way"] != "closed")

    @staticmethod
    def is_open(window, r):
        """Yes, no, or None for what has nothing under it."""
        if not on_page(window):
            return r.get("open")
        p = knobs.opener(r["el"])
        return None if not p or p.CurrentExpandCollapseState == 3 else bool(p.CurrentExpandCollapseState)

    def fold(self, window, id, row, want):
        name, open_ = row["label"][:60], lambda r: self.is_open(window, r)
        is_, before = open_(row), [r["label"] for r in window.rows.values() if r["role"] == "TreeItem" and r.get("label")]
        if is_ is None:
            raise Trouble(f"there is nothing to open under {name}")
        if is_ != want:
            self.act(dict(do="set", id=id, value="open" if want else "closed") if row["role"] == "TreeItem" else dict(do="click", id=id), window)
            end = time.perf_counter() + 1
            while time.perf_counter() < end:        # what is in it can take a moment
                self.host.terppilot.check()
                window.steady() if on_page(window) else window.read()
                now = self.fresh(window, id, row)
                if now and open_(now[1]) == want:
                    id, row = now
                    if not want or self.under(window, id, before):
                        break
                time.sleep(.05)
            if not self.fresh(window, id, row) or open_(row) != want:
                raise Trouble(f"{name} did not {'open' if want else 'close'}")
        if not want:
            self.outcome = f"{name} is closed{'' if is_ else ' already'}."
            return None
        some = self.under(window, id, before if not is_ else ()) if row["role"] == "TreeItem" else []
        if not some:
            self.outcome = f"{name} is open{' already' if is_ else ''}."
            return None
        return self.offer(Offer(window, "rows", [r["label"] for _, r in some], f"{name} is open", ids=[i for i, _ in some]))

    @staticmethod
    def fresh(window, id, row):
        """The same line, by the number it has now."""
        r = window.rows.get(id)
        if r and (r["role"], r.get("label")) == (row["role"], row.get("label")):
            return id, r
        hits = [(i, r) for i, r in window.rows.items() if (r["role"], r.get("label")) == (row["role"], row.get("label"))]
        return hits[0] if len(hits) == 1 else None

    @staticmethod
    def under(window, id, before=()):
        """What stands under it: by what the program says, else by how far it stands in, else what is new."""
        tree = [(i, r) for i, r in window.rows.items() if r["role"] == "TreeItem" and r.get("label")]
        if kids := [x for x in tree if x[1].get("parent_index") == id is not None]:
            return kids
        k, left = next((k for k, (i, _) in enumerate(tree) if i == id), None), lambda r: r["at"][0] if r.get("at") else (r.get("frame") or {}).get("x", 0)
        if k is None:
            return []
        out = []
        for x in tree[k + 1:]:
            if left(x[1]) <= left(tree[k][1]):
                break
            out.append(x)
        if out:
            first = left(out[0][1])
            return [x for x in out if left(x[1]) == first]
        return tree[k + 1:k + 1 + len(tree) - len(before)] if before and len(tree) > len(before) else []

    # ---- lists
    def rows_now(self, window, keep=None):
        """The list he is in as an Offer, with its place in it."""
        some, old = self.group(window, self.now), self.now if self.now and self.now.kind == "rows" else None
        now = Offer(window, "rows", [r["label"] for _, r in some], "The list" if some[0][1]["role"] != "TreeItem" else "The tree", ids=[i for i, _ in some])
        on = [k for k, (_, r) in enumerate(some) if r.get("selected")]
        now.at = on[0] if on else now.names.index(old.names[old.at]) if old and old.at is not None and now.names.count(old.names[old.at]) == 1 else None
        now.told, now.heard = old.told if old and old.names == now.names else 0, old.heard if old else []
        return now, some, on

    def do_list(self, step, window):
        now, _, on = self.rows_now(window)
        now.on = {now.names[k] for k in on}
        return self.offer(now)

    def do_step(self, step, window):
        """In a menu only his place moves. In a list the next one is selected."""
        way = step.get("way")
        move = lambda at, many, last: 0 if way == "first" else many - 1 if way == "last" else (0 if at is None else at + 1) if way == "next" else many - 1 if at is None else (at if last is None else last) - 1
        if self.now and self.now.kind != "rows":
            now = self.now
            k = self.entry(step, now) if "n" in step else self.edge(move(now.at, len(now.names), None), now)
            now.at, now.time = k, time.time()
            return f"{said(tidy(now.names[k]))}{' (on)' * (now.names[k] in now.on)}, {k + 1} of {len(now.names)}."
        if not way:
            raise Trouble("no menu is open any more. Open it again first")
        now, some, on = self.rows_now(window)
        at = on[-1] if on and way == "next" else now.at
        return self.press(window, now, some, self.edge(move(at, len(some), on[0] if on else None), now))

    @staticmethod
    def edge(k, now):
        if not 0 <= k < len(now.names):
            raise Trouble(f"{said(tidy(now.names[-1 if k > 0 else 0]))[:60]} is the {'last' if k > 0 else 'first'} one" + (" that shows. Scroll for more" if now.kind == "rows" else ""))
        return k

    def press(self, window, now, some, k):
        """Selects one line, and looks whether it is."""
        id, row = some[k]
        self.act(dict(do="click", id=id), window)
        end, hit = time.perf_counter() + .8, None
        now.at, self.now, now.time = k, now, time.time()
        while time.perf_counter() < end:
            self.host.terppilot.check()
            window.steady() if on_page(window) else window.read()
            if (hit := self.fresh(window, id, row)) and hit[1].get("selected"):
                now.ids[k] = hit[0]
                return f"{row['label'][:80]}, {k + 1} of {len(some)}."
            time.sleep(.05)
        return f"I pressed {row['label'][:60]}, but the window does not say that it is selected."

    def which(self, step, now):
        """Which line he means. "The third one" is the third of what was read out to him, also when a line has come or gone since, or when only a part of a tree was read."""
        old = self.now
        if step.get("n") is None or not old or old.kind != "rows" or not old.heard or old.heard == now.names:
            return self.entry(step, now)
        name = old.heard[self.entry(step, types.SimpleNamespace(names=old.heard))]
        if now.names.count(name) != 1:
            self.now = None
            raise Trouble(f"The list has changed, and I am not sure which one is {name[:60]} now. Say read the list")
        return now.names.index(name)

    def do_select(self, step, window):
        now, some, on = self.rows_now(window)
        k = self.which(step, now)
        if on == [k]:
            self.now, now.at = now, k
            return f"{now.names[k][:80]} is selected."
        return self.press(window, now, some, k)

    def do_some(self, step, window):
        """Several at once, the way a hand does it."""
        now, some, _ = self.rows_now(window)
        a, b = sorted(self.which(dict(n=x), now) for x in (step["a"], step["b"]))
        if b - a >= 60:
            raise Trouble("I can select up to 60 at once. Say select all for everything")
        return self.pick(window, now, some, range(a, b + 1), "")

    def do_add(self, step, window, want=True):
        now, some, on = self.rows_now(window)
        if step.get("name"):
            id, _ = self.one(window, step["name"], lambda r: self.picks(window, r))
            k = next((k for k, (i, _) in enumerate(some) if i == id), None)
            if k is None:
                raise Trouble("that is in another list")
        else:
            k = self.which(step, now)
        if (k in on) == want:
            self.now = now
            return f"{now.names[k][:80]} {'is selected already' if want else 'was not selected'}."
        return self.pick(window, now, some, [k], "ctrl")

    def do_drop(self, step, window):
        return self.do_add(step, window, False)

    def pick(self, window, now, some, which, hold):
        back = self.hand().serve(dict(do="drag", act="pick", rows=[some[k][0] for k in which], **(dict(hold=hold) if hold else {})), window)
        self.now, now.at = now, which[-1]
        if back:
            return "I pressed them, but this window does not say which ones are selected."
        names = [r["label"] for _, r in some if r.get("label")]
        on = [r["label"] for r in window.rows.values() if self.picks(window, r) and r.get("selected") and r["label"] in names]
        return f"{len(on)} selected: {listed([x[:60] for x in on], 5)}." if on else "Nothing is selected any more."

    def hand(self):
        """The one that presses with ctrl held and twice in a row, and asks before a program is started."""
        if not (hand := getattr(self.host, "strokes", None)):
            raise Trouble("the part that does this is switched off. In the settings it is called Drag and draw in apps")
        return hand

    def enter(self, step, window):
        """Opens the line he is on, or the third one."""
        now, some, _ = self.rows_now(window)
        k = self.which(step, now)
        id, row = some[k]
        name, was, had = row["label"][:60], self.state(window), self.tops(window)
        if row["role"] == "TreeItem" and self.is_open(window, row) is not None:
            self.now = now
            return self.fold(window, id, row, True)
        self.now = None                         # what comes up now is another list
        if on_page(window):
            self.act(dict(do="click", id=id), window)
            back = self.after(window, name, was, 1.5, had)
            self.outcome = f"Opened {name}."
            return back
        back = self.hand().serve(dict(do="drag", act="double", at=id), window)
        self.outcome = f"Opened {name}."
        return back

    # ---- the end ----------------------------------------------------------
    def around(self):
        """For the model, when it comes to that: what he heard last."""
        now = self.now
        if not now or time.time() - now.time > LASTS:
            return ""
        return f"Just read out to him: {json.dumps(now.title, ensure_ascii=False)}, with " + json.dumps([said(tidy(x))[:40] for x in now.names[:15]], ensure_ascii=False)

    def stop(self):
        self.now = None

    def close(self):
        self.now = None
