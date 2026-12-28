"""Pressing at the right moment: "press Claim the moment it appears", "click it when it turns green", "hit the target every time it shows up, for thirty seconds", "press the green ones, not the red ones", "press the odd numbers", "play this 2048".

Asking a model at that moment would take a second or more. So his words become one exact condition first, and from then on this program watches the page and presses by itself.
- It runs as an ordinary request: stop, Escape twice or anything else he asks for ends it, and so does the time he gave. Never longer than ten minutes.
- What needs his yes anywhere else needs it here too: then he is asked at that moment, by the same card as always.
- Before every press the name is read once more, and the page is asked whether the press arrives there. What moved, changed its words or has something lying over it is not pressed.
- On web pages, and in normal windows whose buttons are controls. Never in a game with other people in it, and never in a program that is a game.
"""
import functools
import re
import time
from collections import Counter
from urllib.parse import urlsplit

import gaming
import handover
import held
import native
import overlay
import page as pages
import reflex
import tongue
import words
from fresh import changes
from pilot import CAPTION, FRAME, REFUSES, RISK, His, No, Stop, risky, whole
from page import comtypes
from pc import Trouble

ONCE, EACH, LONGEST, COVERED = 300, 60, 600, 3          # seconds: how long one press is waited for, "every time" without a time, what nothing goes beyond, and how long something may lie over it
QUIET, ANSWER = 6, .016         # seconds: "press the green ones" is over when nothing has come for so long; and how long a page needs to tell what really lies at a spot
PAUSE = .002                    # seconds between the pointer, the button down and the button up
PRESS = r"(?:press|click|hit|tap|push(?=.* button)|smash|whack)(?: on)?"          # "push my changes when it's live" is about something else
NOW = r"(?:the (?:very |exact )?(?:moment|second|instant)(?: that)?|(?:right |immediately |exactly )?(?:when|once)|as soon as)"
EVERY = r"(?:whenever|every time(?: that)?|each time(?: that)?|any time|as often as)"
THERE = (r"(?:appears?|shows? up|pops? up|comes? (?:up|back)|(?:is|are|'s|gets|becomes|goes)(?: (?:there|here|visible|enabled|active|available|ready|live|open|clickable|unlocked|on the (?:page|screen)))|lights? up|unlocks|"
         r"can be (?:pressed|clicked)|(?:lets|let) (?:me|you|us) (?:press|click)(?: it)?|moves|jumps(?: (?:around|somewhere else))?)")
COLOURS = dict(red=((0, 8), (172, 180)), orange=((9, 21),), yellow=((22, 34),), green=((35, 88),), blue=((89, 128),), purple=((129, 160),))      # where they lie on OpenCV's wheel of 180
TURNS = rf"(?:turns|goes|gets|becomes|changes to|is|'s|lights up) (?P<colour>{'|'.join(COLOURS)})"
SAYS = r"(?:says|reads|shows|changes to|turns into|switches to) (?P<says>(?!up\b)[^ ]+(?: [^ ]+){0,3}?)"
IT = r"(?:it|that|this|they|one|the (?:page|screen|button|light|box|square|circle|thing|text|sign|word)|there)"
SPAN = rf"(?: (?:for|during) (?:the next |about |up to )?(?P<span>{reflex.SPAN})| until i (?:say|tell you to) stop)?"
RULES = [re.compile(x) for x in (
    rf"(?:{PRESS}) (?P<name>.+?) (?:(?P<once>{NOW})|(?P<each>{EVERY})) {IT}(?: |(?='s))(?:{TURNS}|{SAYS}|(?P<there>{THERE})){SPAN}",
    rf"(?:(?P<once>{NOW})|(?P<each>{EVERY})) {IT}(?: |(?='s))(?:{TURNS}|{SAYS}) (?:then )?{PRESS} (?P<name>.+?){SPAN}",
    rf"(?:(?P<once>{NOW})|(?P<each>{EVERY})) (?P<name>.+?)(?: |(?='s))(?P<there>{THERE}) (?:then )?{PRESS} (?:it|that|them){SPAN}")]
PICK, SOME = rf"(?:(?:only|just) )?{PRESS} (?:(?:only|just) )?(?:(?:all|every|each)(?: of)? )?(?:(?:the|these|those) )?", r"(?:ones|targets?|dots?|circles?|balls?|bubbles?|balloons?|squares?|buttons?|lights?)"
WHEN = rf"(?: (?P<each>{EVERY}|when|as soon as) (?:they|one|it) {THERE})?"
BUT = r"(?: (?:and |but )?(?:not|never|leave|avoid|skip|ignore|(?:do not|don't|dont) (?:press|click|hit|tap|touch))(?: on)?(?: (?:the|any))? "
GROUPS = [re.compile(x) for x in (              # several of a kind, and what is left alone
    rf"{PICK}(?P<colour>{'|'.join(COLOURS)}) {SOME}{WHEN}{BUT}(?P<but>{'|'.join(COLOURS)})(?: {SOME})?)?{SPAN}",
    rf"{PICK}(?P<numbers>odd|even) (?:numbers?|ones){WHEN}{BUT}(?:odd|even)(?: (?:numbers?|ones))?)?{SPAN}",
    rf"{PICK}(?:(?P<many>\d+|[a-z]+(?: [a-z]+)?) )?(?P<name>target|dot|circle|ball|bubble|balloon|mole)s(?P<fast> (?:as (?:fast|quickly|quick) as (?:you can|possible)|one after (?:the other|another)))?{SPAN}")]
PLAY = re.compile(rf"(?:play|solve|beat|win|finish)(?: (?P<what>this|it|2048|the game|this game|(?:this |the |a |a game of |a round of |some )2048)(?: (?:game|page))?)?(?: (?:until|till|up to|to)(?: (?:you (?:get|reach|have|hit)|i have|we have))?(?: (?:the|a))? (?P<goal>\d+)(?: tile)?)?{SPAN}")
GAME = re.compile(r"(?<!\d)2048(?!\d)")
PRESSED = {12, 30, 31, 37, 43, 44, 45, 46, 56, 57, 58, 62}         # what a click does something to, by the numbers Windows gives them: menu entry, link, tabs, button, box to tick, choice, list, and buttons that open one
ASKS = re.compile(r"\b(?:moment|instant|second|as soon as|whenever|(?:every|each) time|when (?:it|the|that)|once (?:it|the|that)|2048|reaction)\b", re.I)
POINTS = {"it", "that", "this", "there", "here", "the screen", "screen", "anywhere", "the page", "them", "one"}
KEYS = re.compile(r"(?:me|him|her|us)\b.*|(?:the )?(?:enter|return|space(?: ?bar)?|esc(?:ape)?|tab|backspace|f\d+|(?:ctrl|control|alt|shift|windows?)\b.*|(?:(?:up|down|left|right) )?arrow)(?: key)?|(?:first|last|other|\w+ one)\b.*")      # "hit me up when it's ready", "press enter when ...": no name of a button
VIDEO = re.compile(r"(?:^|\.)(?:youtube\.com|youtu\.be|twitch\.tv|vimeo\.com|netflix\.com)$")
MOVING = re.compile(r"\b(?:targets?|dots?|circles?|balls?|bubbles?|balloons?|moles?|squares?)$")
MORE = {"later", "all", "over", "not", "no", "without", "off", "again", "back", "out", "never", "none", "nothing"}        # "Claim now" is Claim, "Claim later" is not
STAKES = re.compile(r"(?i)\b(?:bets?|wager|stake|gamble|bid|trade|deposit|tickets?|reserve|swap)\b")                    # money or a place that somebody else then does not get
SHARED = re.compile(r"(?i)(?:^|\.)(?:lichess\.org|chess\.com|typeracer\.com|nitrotype\.com|kahoot\.it|boardgamearena\.com|jklm\.fun|1v1\.lol|roblox\.com|crazygames\.com/game/.*-io|(?:agar|slither|diep|krunker|skribbl|gartic|paper|shellshock|surviv|zombsroyale|hole|wormate|bonk|venge|smashkarts|evowars)\.io)$")
OTHERS = ("players online", "opponent", "multiplayer", "matchmaking", "find match", "find a match", "other players", "players joined", "waiting for players")
TOGETHER = "there are other people in this game, so I don't press anything in it"
LOST = comtypes.COMError, ValueError            # the page is being loaded anew, or gone
# The same control must own the point in both UI Automation and MSAA.
SPOT_ROLES = {"MenuItem": 12, "Hyperlink": 30, "ListItem": 34, "TabItem": 37,
              "Button": 43, "CheckBox": 44, "RadioButton": 45, "SplitButton": 62}


def site(url):
    return urlsplit(url or "").netloc.casefold().removeprefix("www.")


def signs(text):
    """The words alone would take "-1" for "+1"."""
    return re.sub("[−–]", "-", "".join(re.findall(r"(?<!\w)[+−–-](?=\d)", text)))


def called(want, label):
    """Is this what he named? One more word behind it is fine, because he names a button he cannot see yet: "Claim" for "Claim reward"."""
    a, b = words.clean(want), words.clean(label)
    return bool(a) and signs(want) == signs(label) and (a == b or b[:-1] == a and b[-1] not in MORE)


def has(text, label):
    """Does it say that? A long text in which the words turn up as well does not."""
    a, b = words.clean(text), words.clean(label)
    return bool(a) and len(b) < len(a) + 8 and any(b[i:i + len(a)] == a for i in range(len(b) - len(a) + 1))


def several(text):
    """"Press the green ones, not the red ones", "press the odd numbers", "hit all thirty targets" as a step, or nothing. "Press the green buttons" alone may be about two that are there: that is not for here."""
    m = next((m for rule in GROUPS for m in [rule.fullmatch(text)] if m), None)
    if not m:
        return None
    g = {k: v for k, v in m.groupdict().items() if v}
    span, many = reflex.seconds(g["span"]) if "span" in g else None, reflex.number(g["many"]) if "many" in g else None
    if "span" in g and not span or "many" in g and not many or g.get("but", 0) == g.get("colour", 1):
        return None
    if "colour" in g and not ("but" in g or "each" in g or re.search(r"\b(?:only|just)\b", text)) or "name" in g and not (g["name"] == "target" or many or "fast" in g):
        return None
    if not ({"span", "fast", "each", "but"} & g.keys() or "until i" in text) and (g.get("name") == "dot" and many and many < 10 or "colour" in g and not re.search(rf"\b{g['colour']} (?!buttons\b)\w+s\b", text)):
        return None                             # "the three dots" and "the nine dots" are a menu, and "only click the green button", or "buttons", is about what is there
    step = dict(do="react", **({"press": g["name"], "each": "moves"} if "name" in g else {"each": True}), **{k: g[k] for k in ("colour", "but", "numbers") if k in g}, **({"times": many} if many else {}), **({"new": True} if {"each", "colour"} <= g.keys() else {}))
    return dict(step, all=True, **({"for": LONGEST} if "until i" in text else {"for": span} if span else {"more": True}))


def meant(text):
    """"Press claim the moment it appears" as a step, or nothing. text: his words, small and without punctuation."""
    if step := several(text):
        return step
    m = next((m for rule in RULES for m in [rule.fullmatch(text)] if m), None)
    if not m:
        return None
    g = {k: v for k, v in m.groupdict().items() if v}
    name = re.sub(r"^(?:on )?(?:(?:the|a|an|my|every|each|any) )?(?!$)", "", g["name"]) if g["name"] not in POINTS else ""
    name = re.sub(r"(?<=\w) (?:button|link)$", "", name)
    if name in POINTS or name in ("button", "link") or name in COLOURS and "colour" in g:
        name = ""
    if len(name.split()) > 5 or name in ("nothing", "neither", "anything", "something", "everything", "whatever") or KEYS.fullmatch(name) or reflex.JOINED.search(m[0]) or "says" in g and g["says"].split()[-1] in reflex.UNFINISHED | {"something", "anything", "that"} or not name and "there" in g:
        return None                             # "press it when it appears": what?
    span = reflex.seconds(g["span"]) if "span" in g else None
    if "span" in g and not span:
        return None
    step = dict(do="react", **({"press": name} if name else {}), **{k: g[k] for k in ("says", "colour") if k in g})
    if "each" in g:
        step["each"] = "moves" if MOVING.search(name) or re.search(r"\b(?:moves|jumps)", g.get("there", "")) else True
        if not span and "until i" not in text:
            step["more"] = True                 # "... for thirty seconds" may still come
    return dict(step, **({"for": span} if span else {}), **({"for": LONGEST} if "until i" in text else {}))


# ---- 2048 -----------------------------------------------------------------------
@functools.lru_cache(None)
def slid(row):
    """One row pushed to its beginning."""
    out, last = [], 0
    for x in row:
        if x and x == last:
            out[-1], last = 2 * x, 0
        elif x:
            out.append(x)
            last = x
    return tuple(out) + (0,) * (len(row) - len(out))


@functools.lru_cache(None)
def worth(row):
    """How good one row or column is: room, neighbours that can still join, and numbers that only go one way."""
    n = [x.bit_length() - 1 if x else 0 for x in row]
    up, down = sum(max(0, a ** 3 - b ** 3) for a, b in zip(n, n[1:])), sum(max(0, b ** 3 - a ** 3) for a, b in zip(n, n[1:]))
    return 270 * row.count(0) + 600 * sum(a == b != 0 for a, b in zip(n, n[1:])) - 2 * min(up, down) - 8 * sum(abs(a - b) ** 2 for a, b in zip(n, n[1:]) if a and b)


flip = lambda grid: tuple(zip(*grid))
back = lambda grid: tuple(r[::-1] for r in grid)
WAYS = dict(left=lambda g: tuple(map(slid, g)), right=lambda g: back(map(slid, back(g))), up=lambda g: flip(map(slid, flip(g))), down=lambda g: flip(back(map(slid, back(flip(g))))))


def moves(grid):
    return {way: new for way, go in WAYS.items() if (new := go(grid)) != grid}


def hope(grid, deep):
    """What this position is worth when the next number may come up anywhere."""
    free = [(y, x) for y, r in enumerate(grid) for x, v in enumerate(r) if not v]
    if not deep or not free:
        return sum(map(worth, grid)) + sum(map(worth, flip(grid)))
    total = 0
    for y, x in free:
        for n, share in ((2, .9), (4, .1)):
            new = tuple(r if i != y else r[:x] + (n,) + r[x + 1:] for i, r in enumerate(grid))
            total += share * max((hope(g, deep - 1) for g in moves(new).values()), default=-50_000)
    return total / len(free)


def best(grid):
    """Which way to push, or nothing when the game is over."""
    can = moves(grid)
    deep = 2 if sum(r.count(0) for r in grid) < 4 else 1
    return max(can, key=lambda way: hope(can[way], deep), default=None)


def lattice(seen):
    """Where the four by four fields are, from the places numbers were seen in: (left, top, step). The score is a number as well, but does not stand on it."""
    spots, top = sorted({(round(x / 3) * 3, round(y / 3) * 3) for shot in seen for x, y, _ in shot}), (0, None)
    for step in {round((b - a) / k) for a in {s[0] for s in spots} for b in {s[0] for s in spots} for k in (1, 2, 3) if b - a > 30}:
        for x0 in {s[0] for s in spots}:
            for y0 in {s[1] for s in spots}:
                at = [((x - x0) / step, (y - y0) / step) for x, y in spots]
                on = {(round(a), round(b)) for a, b in at if -.4 < a < 3.4 and -.4 < b < 3.4 and abs(a - round(a)) < .12 and abs(b - round(b)) < .12}
                if len({a for a, _ in on}) == len({b for _, b in on}) == 4:
                    off = sum(-.4 < a < 3.4 and -.4 < b < 3.4 and (abs(a - round(a)) >= .12 or abs(b - round(b)) >= .12) for a, b in at)
                    top = max(top, (len(on) - 2 * off, (x0, y0, step)))
    return top[1]


class Some:
    """A few of the things that were found, for rows_of."""
    def __init__(self, things):
        self.things, self.Length = things, len(things)

    def GetElement(self, i):
        return self.things[i]


class Pane(pages.Page):
    """A normal window, as if it were a page. Only what is a control of its own can be found and pressed in it: a game paints what one has to hit, and has none."""
    url, tabs = "window", ()

    def __init__(self, window):
        super().__init__(window.hands, window.at["pid"], window.at["window_id"])
        self.app, self.real = window.app, window

    def once(self):
        a, hwnd, known = pages.client(), self.at["window_id"], self.known_page
        self.begun = self.now()
        try:
            self.allow(hwnd, "")
            self.doc = a.ElementFromHandle(hwnd)
            self.title, body = self.doc.CurrentName or "", pages.rows_of(self.doc.FindAllBuildCache(4, a.showing, a.wanted), known, False)
        except comtypes.COMError as e:
            raise Stop(f"cannot read the window ({e.hresult & 0xFFFFFFFF:#x})")
        self.url, self.tabs, self.body = "window", (), pages.tidy(body)
        self.rows, self.options = {r["id"]: r for r in self.body if r["role"] != "Text"}, {}
        self.labels = [r["label"] for r in self.body if r["role"] == "Text"]
        self.text = "\n".join([self.title] + [r["label"] + "\n" + str(r["value"]) for r in self.body])
        self.snapshot, self.blind = True, not any(r["role"] not in FRAME and r["label"] not in CAPTION for r in self.rows.values())
        return self

    def around(self, id):
        return "\n".join([self.title] + self.labels), True

    def whose(self, id, alone=True):
        return self.around(id)[0]

    def guess(self, x, y):
        return None

    def lands(self, box, x, y):
        """Which control lies there is known at once, also behind other windows."""
        top = self.at["window_id"]
        while child := native.u.ChildWindowFromPointEx(pages.w.HWND(top), self.inner(top, x, y), 1):           # 1: not those that are hidden
            if child == top:
                break
            top = child
        r = pages.w.RECT()
        native.u.GetWindowRect(pages.w.HWND(top), pages.c.byref(r))
        got = r.left, r.top, r.right, r.bottom
        return True if pages.inside(got, box) or top == self.at["window_id"] else [got]

    @staticmethod
    def inner(hwnd, x, y):
        p = pages.w.POINT(x, y)
        pages.u.ScreenToClient(pages.w.HWND(hwnd), pages.c.byref(p))
        return p

    def push(self, row, box):
        """The button is told so itself, which works behind other windows and without his mouse. False for another kind of control."""
        return native.press(self.at["window_id"], dict(row, frame=dict(x=box[0], y=box[1], w=box[2] - box[0], h=box[3] - box[1])), wait=False)

    def twin(self, row):
        """The same control as the planner knows it."""
        same = [i for i, r in self.real.read().rows.items() if r["role"] == row["role"] and (r.get("label") or "") == row["label"]]
        if len(same) != 1:
            raise Trouble(f"I cannot tell for certain which {words.shown(row['label'])[:60]!r} that is in this window, so I did not press it")
        return dict(do="click", id=same[0])


native.u.ChildWindowFromPointEx.argtypes, native.u.ChildWindowFromPointEx.restype = [pages.w.HWND, pages.w.POINT, pages.w.UINT], pages.w.HWND


class React:
    DO, PROMPT, WHOLE = {"react"}, "", True         # WHOLE: quick() gets his words as they came, because "the second it's there" loses its end otherwise
    LINE = ('To press something at a moment still to come on this web page: {"do":"react","press":"Claim"} waits until it can be pressed; "says":"Go" or "colour":"green" waits for that instead, "each":true presses every time, '
            '"for":30 seconds. With "each" also "colour":"green","but":"red", or "numbers":"odd". {"do":"react","act":"play"} plays 2048. It waits and presses by itself: then done, no expect.')

    def __init__(self, host):
        self.host, self.outcome, self.took, self.had, self.before = host, "", [], True, None
        self.known, self.mine, self.hit = None, None, {}           # known: what stood on the page when it was last read as a whole, without what is pressed. mine: the number of that. hit: when each was pressed
        self.broad = False                      # all of a kind, and not one that he named
        # took: ms from the look that saw it to the press. had: was what he waits to read there at the last look

    # ---- words -------------------------------------------------------------
    def quick(self, said, window):
        web = hasattr(window, "tap")
        if not (str(window.app).casefold() in reflex.BROWSERS if web else hasattr(window, "hands") and not window.blind and not window.term) or len(said) > 160:
            return None
        if signs(said):
            return None                         # they are lost in text
        text = reflex.plain(said)
        if re.search(r"(?:'s| is)$", text) and re.search(r"\b(?:there|here|on (?:the|this) (?:page|screen))$", " ".join(words.clean(said))):
            text += " there"
        if not web:
            step = meant(text)                  # in a normal window only what has a name
            return step if step and "colour" not in step else None
        if m := PLAY.fullmatch(text):
            if text.startswith("play this 2048") or m["what"] and not VIDEO.search(site(getattr(window, "url", ""))) and re.search(r"(?<!\d)2048(?!\d)", f"{getattr(window, 'title', '')} {getattr(window, 'url', '')}"):
                span = reflex.seconds(m["span"]) if m["span"] else None
                return dict(do="react", act="play", **({"goal": int(m["goal"])} if m["goal"] else {}), **({"for": span} if span else {}))
            return None
        return meant(text)

    def around(self):
        """These lines are only there when he may want it: every request pays for every word in the standing ones."""
        w = getattr(self.host.terppilot, "window", None)          # none yet: nothing has been asked for since the start
        return self.LINE if hasattr(w, "tap") and (tongue.code != "en" or ASKS.search(self.host.said or "")) else ""

    def told(self, step):
        return self.outcome.rstrip(".") or "Watched the page"

    # ---- may it be done here --------------------------------------------------
    def may(self, page):
        if shut := gaming.closed(page.at["window_id"], page.url):
            raise Trouble(shut)
        if handover.above(page.at.get("pid")):
            raise His("admin")
        if SHARED.search(site(page.url)) or self.together(page):
            raise Trouble(TOGETHER)
        if overlay.puzzle(page.body):
            raise His("human")

    def stakes(self, page):
        """All of a kind are only pressed where none of them can be a bet or a booking. Looked at again whenever the page is read anew. What the other tabs are called says nothing about this one."""
        if self.broad and (at := STAKES.search("\n".join([page.title, page.url] + [f"{r['label']}\n{r['value']}" for r in page.body]))):
            raise Trouble(f"this page is about {at[0].casefold()!r}, so there I only press what you name")

    def together(self, page):
        """Does the page itself say that others are playing? Only short lines count: an article about chess is no game."""
        a = pages.client()
        found = page.doc.FindAllBuildCache(4, self.crowd, a.glimpse)
        return any(len((found.GetElement(i).CachedName or "").split()) < 7 for i in range(min(found.Length, 40)))

    @functools.cached_property
    def crowd(self):
        a = pages.client()
        return functools.reduce(a.CreateOrCondition, [a.CreatePropertyConditionEx(pages.NAME, x, 3) for x in OTHERS])

    # ---- doing it -----------------------------------------------------------
    def serve(self, step, page):
        self.outcome, self.took, self.had, self.known, self.mine, self.hit = "", [], True, None, None, {}
        if not hasattr(page, "tap"):
            if step.get("act") == "play" or step.get("colour"):
                raise Trouble("there is no web page in front")
            page = Pane(page)
        if self.host.terppilot.guest:
            raise Trouble("other programs may not use this")
        page.steady()
        if not page.doc:
            raise Trouble("there is no page here")
        if isinstance(page, Pane) and page.blind:
            raise Trouble("this window does not tell me what is in it, so I cannot wait for something there")
        self.may(page)
        self.broad = bool(step.get("but") or step.get("numbers") or step.get("all"))
        self.stakes(page)
        try:
            most, goal, _ = float(step.get("for") or 0), int(step.get("goal") or 0), int(step.get("times") or 0)
        except (TypeError, ValueError, OverflowError):
            raise Trouble('"for", "goal" and "times" are numbers')
        held.let_go(page.at["window_id"])       # a key that stays down there would go on beside it
        most = min(LONGEST, most if most > 0 else EACH if step.get("each") else ONCE)
        getattr(getattr(self.host, "s", None), "under_way", bool)()
        self.host.shown = time.time() + most    # he knows what it waits for, so nobody says "one moment"
        try:
            self.outcome = self.play(page, goal, most) if step.get("act") == "play" else self.watch(step, page, most)
        except LOST:
            raise Trouble("the page went away while I was watching it")
        finally:
            self.host.shown = 0.0               # after a while he may look elsewhere, so the end of it is said
            if self.took:
                self.host.log("react", presses=len(self.took), ms=sorted(self.took)[len(self.took) // 2])
        return self.outcome

    def wants_else(self):
        """He asked for something else meanwhile. What he only calls out while he looks on is not that."""
        s = getattr(self.host, "s", None)
        on = getattr(s, "going", None)
        return bool(on and on.added and words.has_order(on.added)) or any(job[1] and not getattr(job[3], "waits", False) for job in list(getattr(getattr(s, "jobs", None), "queue", ())))

    def finder(self, page, text):
        """Everything on the page with this in its name, asked for in one question that takes less than a millisecond on a small page."""
        a = pages.client()
        part = max(re.split(r"[\W_ß]+|ss", text), key=len) or text     # "Schließen" is "schliessen" in his words, and an apostrophe has two forms
        same = a.CreateAndCondition(a.kinds, a.CreatePropertyConditionEx(pages.NAME, part, 3))       # 3: any part of the name, whatever its capitals
        return lambda: pages.rows_of(page.doc.FindAllBuildCache(4, same, a.wanted), page.known_page, True)

    @staticmethod
    def outer(rows):
        """What can be pressed, without the words that only stand inside it. Words alone count when nothing else is called that."""
        real = [r for r in rows if r["role"] in reflex.PRESSABLE | {"CheckBox", "Image"}]
        rows = real or [r for r in rows if r["role"] in ("Text", "Group")]
        return [r for n, r in enumerate(rows) if not any(m != n and pages.inside(r["at"], o["at"]) and (o["at"] != r["at"] or m < n) for m, o in enumerate(rows))]

    def scene(self, page):
        """All that shows at this moment: kind, words, place and the thing itself. A tenth of the time of a whole reading."""
        a = pages.client()
        found = page.doc.FindAllBuildCache(4, a.showing, a.glimpse)
        return [(e.CachedControlType, e.CachedName or "", (b.left, b.top, b.right, b.bottom), e) for e in map(found.GetElement, range(found.Length)) for b in [e.CachedBoundingRectangle]]

    def unchanged(self, page, row, scene):
        """Is everything around it as it was when the page was last read as a whole? Then that reading still holds, with this one in the place of the last. Otherwise it is read anew.
        Numbers may go on, a score does. This look comes before the reading, so what turns up during that one counts as new the next time.
        It does not tell what stands in a box, and that can be who gets it: a page with boxes is read anew every time. A sentence that moves may belong to another button now. Gives whether the old reading still held."""
        own, bare, hwnd = {words.plain(row.get("label")), ""}, lambda t: re.sub(r"\d+", "#", t), page.at["window_id"]
        spot = lambda kind, name, at: (at[0] // 60, at[1] // 60) if kind == 50020 and re.search(r"[^\W\d_]", name) else None
        now = (tuple(x for x, _ in pages.bubbles(hwnd)), bare(native.title(hwnd)), page.doc.GetCurrentPropertyValue(pages.VALUE) or "",
               Counter((kind, bare(name), spot(kind, name, at)) for kind, name, at, _ in scene if not (pages.inside(at, row["at"]) and words.plain(name) in own)))
        holds = now == self.known and not any(r["role"] in ("Edit", "ComboBox") for r in page.body)
        if not holds:
            address = page.url
            page.steady()
            if site(page.url) != site(address) or "spot" in row and page.url != address:
                raise Trouble("another page is showing now, so I stopped waiting")
            self.known = now
            self.stakes(page)
            if overlay.puzzle(page.body):
                raise His("human")
        if "id" in row:                         # otherwise only a place in the picture
            page.body = [r for r in page.body if r["id"] not in (self.mine, row["id"])] + [row]
            if self.mine != row["id"]:
                page.rows.pop(self.mine, None)
            page.rows[row["id"]], self.mine = row, row["id"]        # in the place it has there already: which boxes belong to it is told by their order
        return holds

    def question(self, page, row):
        """What he has to be asked before this press, or nothing. In a message box of Windows every button means what the box says, and a page has none of those."""
        pilot, click, label = self.host.terppilot, dict(do="click", id=row["id"]), row["label"]
        what = pilot.risk(click, page) or STAKES.search(label) and f"Press {words.shown(label)[:100]}"
        if what or not isinstance(page, Pane):
            return what
        if (files := getattr(self.host, "pickers", None)) and (what := files.asks(click, page)):
            return what
        box = "" if REFUSES.match(label) else pilot.asks(label, page.real)
        return f"Press {label}: {whole(box, 300)}" if box and RISK.search(box) else None

    def eye(self, step, page):
        """look() gives what is there to press now, by something that stays the same for as long as it is the same one."""
        want, says, colour, moving = (" ".join(str(step.get(k) or "").split())[:80] for k in ("press", "says", "colour", "each"))
        colour, named = colour.casefold(), self.finder(page, want) if words.clean(want) else None
        room = isinstance(page, Pane) and native.inside(page.at["window_id"])         # not the Close of its frame

        def target(ready=True):
            rows = [r for r in named() if called(want, r["label"]) and (not room or pages.inside(r["at"], room))]
            return [r for r in self.outer([r for r in rows if words.clean(r["label"]) == words.clean(want)] or rows) if r["enabled"] or not ready]
        if step.get("numbers"):
            return self.counted(page, str(step["numbers"]).casefold())
        if colour:
            but = str(step.get("but") or "").casefold()
            for c in filter(None, (colour, but)):
                if c not in COLOURS:
                    raise Trouble(f"I know {', '.join(COLOURS)}, not {c}")
            if but or step.get("all"):
                return self.patches(page, colour, but)
            return self.painted(page, colour, target if named else None)
        if says:
            if not words.clean(says):
                raise Trouble("say which words to wait for")
            found = self.finder(page, says)
            key = lambda r: re.sub(r"\d+", "", r["label"])         # "Go in 3" and "Go in 2" are the same words still, and a page writes them as a new piece of text each time: so they are counted
            look = lambda: [r for r in found() if has(says, r["label"])]
            there = look() if self.had else []
            before, ids, own = Counter(map(key, there)), {r["id"] for r in there}, {r["id"] for r in target(False)} if named else set()

            def new():
                nonlocal before, ids
                now = look()
                many, self.had = Counter(map(key, now)), bool(now)
                before, ids = before & many, ids & {r["id"] for r in now}       # what stopped saying it can say it again
                fresh = [r for r in now if many[key(r)] > before[key(r)] and r["id"] not in ids]
                if not named:
                    nth, out = Counter(), {}
                    for r in self.outer(fresh):
                        out[key(r), nth[key(r)]], nth[key(r)] = r, nth[key(r)] + 1
                    return out
                return {("says", r["id"]): r for r in (target() or [r for r in fresh if r["id"] in own and r["enabled"]])} if fresh else {}       # "press start when it says go": then it may no longer be called start
            return new
        if not named:
            raise Trouble('"press" needs the name of what to press')
        if moving != "moves":
            return lambda: {r["id"]: r for r in target()}
        places, turn = {}, Counter()

        def jumping():
            """One that jumps somewhere else is a new one. One that glides is not, unless it is still there a while after it was pressed."""
            now, out = time.perf_counter(), {}
            for r in target():
                i, at = r["id"], r["at"]
                was, places[i] = places.get(i, at), at
                if at != was and (max(abs(at[0] - was[0]), abs(at[1] - was[1])) > (at[2] - at[0]) / 2 or now - self.hit.get(i, now) > .3):
                    turn[i] += 1
                out[i, turn[i]] = r
            return out
        return self.or_unnamed(page, jumping) if MOVING.search(want.casefold()) and not isinstance(page, Pane) else jumping        # "Buy" that moves is only what is called so

    def or_unnamed(self, page, named):
        """Most pages with targets do not say that they are called so. When something came up, or stands there, and nothing with that name did, the picture decides: what is round or square and new."""
        eye, since, begun = None, {}, 0.0

        def look():
            nonlocal eye, since, begun
            now, rows = time.perf_counter(), named()
            if look.named or rows and not any(isinstance(k, tuple) for k in self.hit):         # none pressed by its picture yet
                look.named = True
                vars(look).pop("slow", None)
                return rows
            if not hasattr(look, "slow") and now - begun < .25:
                return rows
            eye, begun = eye or self.patches(page, "", ""), now
            seen = eye()
            if not hasattr(look, "slow") and since and (since.keys() - seen.keys() or now - min(since.values()) > .5):
                look.slow = .3
            since = {k: since.get(k, now) for k in seen}
            return rows or (seen if hasattr(look, "slow") else {})
        look.named = False
        return look

    def counted(self, page, which):
        """The odd numbers, or the even ones. Only what can be pressed: a score is a number as well."""
        if which not in ("odd", "even"):
            raise Trouble('"numbers" is odd or even')
        a = pages.client()

        def look():
            found = page.doc.FindAllBuildCache(4, a.visible, a.wanted)
            hits = [e for e in map(found.GetElement, range(found.Length)) if re.fullmatch(r"[0-9]{1,9}", (e.CachedName or "").strip()) and int(e.CachedName) % 2 == (which == "odd")]
            rows = [r for r in pages.rows_of(Some(hits), page.known_page, not isinstance(page, Pane)) if r["role"] in reflex.PRESSABLE | {"CheckBox", "Image", "Group"} and r["enabled"]]
            return {(r["id"], r["label"]): r for r in self.outer(rows)}
        return look

    @staticmethod
    def shot(page):
        """Full pixels and screen origin. Only the component search is subsampled."""
        import strokes
        image, (x, y) = strokes.picture(page.at["window_id"])
        l, t, r, b = pages.box_of(page.doc)
        view = image[max(0, t - y):max(0, b - y), max(0, l - x):max(0, r - x)]
        if not view.size:
            raise Trouble("the page is outside the window")
        return view, (max(l, x), max(t, y))

    @staticmethod
    def mask(view, colour):
        import cv2
        hsv = cv2.cvtColor(view, cv2.COLOR_BGR2HSV)
        return functools.reduce(cv2.bitwise_or, [cv2.inRange(hsv, (a, 90, 70), (z, 255, 255)) for a, z in COLOURS[colour]])

    @staticmethod
    def pixel(shot, spot, colour):
        """True on the requested colour, None on neutral lettering or background."""
        import cv2
        view, (left, top) = shot
        x, y = spot[0] - left, spot[1] - top
        if not (0 <= y < view.shape[0] and 0 <= x < view.shape[1]):
            return False
        hue, saturation, value = cv2.cvtColor(view[y:y + 1, x:x + 1], cv2.COLOR_BGR2HSV)[0, 0]
        if saturation >= 90 and value >= 70:
            return any(a <= hue <= z for a, z in COLOURS[colour])
        return None

    @staticmethod
    def coloured_row(shot, spot, colour, box, labels, index):
        """Track the centre. Aim inside the same component if lettering or a hole occupies it."""
        import cv2
        row = dict(spot=spot, at=box)
        exact = React.pixel(shot, spot, colour)
        if exact is False:                      # another colour covers this target
            return None
        if exact is None:
            left, top = shot[1]
            l, t, r, b = box
            part = labels[(t - top)//2:(b - top)//2, (l - left)//2:(r - left)//2]
            mask = cv2.copyMakeBorder((part == index).astype("uint8"), 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
            _, _, _, (x, y) = cv2.minMaxLoc(cv2.distanceTransform(mask, cv2.DIST_L2, 3))
            row["aim"] = l + 2 * (x - 1), t + 2 * (y - 1)
        return row

    @staticmethod
    def clear_spot(shot, spot, colour, box):
        """Never redirect after choosing a point. Recheck the exact, full-resolution pixel."""
        import cv2
        view, (left, top) = shot
        l, t, r, b = box
        if not (l <= spot[0] < r and t <= spot[1] < b) or not React.pixel(shot, spot, colour):
            return False
        region = view[max(0, t - top):max(0, b - top):2, max(0, l - left):max(0, r - left):2]
        return bool(region.size and cv2.countNonZero(React.mask(region, colour)) >= 60)

    @staticmethod
    def shapes(shot, colour):
        """What has that colour in it. Without one: what stands out from the page and is as high as wide."""
        import cv2
        import numpy as np
        import strokes
        frame, (x, y) = shot
        part = np.ascontiguousarray(frame[::2, ::2])
        if colour:
            on, slim, full = React.mask(part, colour), 5, .4
        else:
            paper = np.array(strokes.paper(part), int)
            on, slim, full = cv2.bitwise_not(cv2.inRange(part, np.clip(paper - 40, 0, 255), np.clip(paper + 40, 0, 255))), 1.25, .5
        n, labels, boxes, middles = cv2.connectedComponentsWithStats(on)
        for i, ((l, t, wide, high, many), (mx, my)) in enumerate(zip(boxes[1:].tolist(), middles[1:].tolist()), 1):
            if many >= 60 and min(wide, high) * slim >= max(wide, high) and many > full * wide * high and (colour or 12 <= wide <= 100):       # 16 by 16. A frame, a line and a word are no targets
                spot = x + round(2 * mx), y + round(2 * my)
                box = x + 2 * l, y + 2 * t, x + 2 * (l + wide), y + 2 * (t + high)
                row = React.coloured_row(shot, spot, colour, box, labels, i) if colour else dict(spot=spot, at=box)
                if row:
                    yield row

    def gliding(self, page, box):
        """Where it is by now, or None. A browser does not tell of a thing that glides, so its picture shows the places and the page says at which of them this one lies."""
        for q in self.shapes(self.shot(page), ""):
            if .6 < (q["at"][2] - q["at"][0]) / max(1, box[2] - box[0]) < 1.6 and page.lands(box, *q["spot"]) is True:
                return q["spot"]

    def patches(self, page, colour, but):
        """Every patch of that colour, by its place, for targets that have no name. What was there from the start only counts beside one like it in the colour he does not want: a logo is green as well.
        Without a colour: what stands out from the page and is as high as wide. There one that was there counts when it is the only one and nothing is written in it, and after the first press only its like."""
        known, new, deep = [], iter(range(10 ** 9)), None       # known: [middle, its number]

        def look():
            nonlocal known, deep
            was, deep = deep, pages.depth(page.doc)
            shot = self.shot(page)
            size, now, out = lambda q: q["at"][2] - q["at"][0], time.perf_counter(), {}
            rows = [q for q in self.shapes(shot, colour) if not look.like or .6 < size(q) / look.like < 1.6]
            if look.first or was != deep:       # just begun, or scrolled
                like = [size(q) for q in self.shapes(shot, but)] if but else []
                old = [q for q in rows if not (look.first and any(.6 < size(q) / z < 1.6 for z in like))]
                if look.first and not colour and len(rows) == 1 and not any(name.strip() and pages.inside(at, rows[0]["at"]) for _, name, at, _ in self.scene(page)):
                    old = []
                look.first, look.old = False, [q["spot"] for q in old]
            near = lambda p, q, far: max(abs(p[0] - q[0]), abs(p[1] - q[1])) <= far
            look.old = [p for p in look.old if any(near(p, q["spot"], 4) for q in rows)]
            kept = []
            for q in rows:
                if any(near(p, q["spot"], 4) for p in look.old):
                    continue
                k = next((k for p, k in known if near(p, q["spot"], size(q) / 2 if now - self.hit.get(("patch", k), 0) < .12 else 4)), None)        # just pressed: the picture may be a moment behind
                k = next(new) if k is None else k
                kept.append((q["spot"], k))
                out["patch", k] = q
            known = kept
            if not colour and not look.like:
                look.like = next((size(q) for k, q in out.items() if k in self.hit), 0)
            return out
        look.slow, look.first, look.old, look.like = .3, True, [], 0
        return look

    def painted(self, page, colour, target):
        """The page's picture, for what has no words: a light, a square. Only what was not that colour before counts."""
        import cv2

        def mask():
            frame, corner = self.shot(page)
            view = frame[::2, ::2].copy()
            return React.mask(view, colour), view, (frame, corner)
        (first, last, _), deep, still_at = mask(), pages.depth(page.doc), 0.0

        def look():
            nonlocal first, last, deep, still_at
            old, was = last, deep
            (now, last, shot), deep = mask(), pages.depth(page.doc)
            x, y = shot[1]
            if was != deep:                     # scrolled, and the picture may only show it in a moment
                still_at = time.perf_counter() + .4
            if now.shape != first.shape or time.perf_counter() < still_at:
                first = now                     # another size, or scrolled: what is that colour now was not seen to turn
                return {}
            new, still = cv2.bitwise_and(now, cv2.bitwise_not(first)), cv2.bitwise_and(now, first)
            if 2 * cv2.countNonZero(still) < cv2.countNonZero(first):
                first = still                   # most of it is another colour now, so it can turn back
            n, labels, boxes, middles = cv2.connectedComponentsWithStats(new)
            big = max(range(1, n), key=lambda i: boxes[i][4], default=0)
            if not big or boxes[big][4] < 60:   # of every fourth point: a light of 16 by 16
                return {}
            left, top, wide, high = map(int, boxes[big][:4])
            if deep is not None:                # it may only have scrolled, and a page tells of that later than its picture shows it. Then more has changed than this field
                rest = cv2.absdiff(last, old).max(2) > 40
                rest[top:top + high, left:left + wide] = False
                if rest.sum() > 40 or (top == 0) != (top + high == len(now)):
                    time.sleep(.3)
                    if pages.depth(page.doc) != deep:
                        return {}
            if target:
                return {("painted", r["id"]): r for r in target()}
            spot = x + 2 * round(middles[big][0]), y + 2 * round(middles[big][1])
            box = x + 2 * left, y + 2 * top, x + 2 * (left + wide), y + 2 * (top + high)
            row = self.coloured_row(shot, spot, colour, box, labels, big)
            return {("painted",): row} if row else {}
        look.slow = 1.5                         # how long it rests after a look, against how long that took
        return look

    def watch(self, step, page, most):
        pilot, hwnd, home = self.host.terppilot, page.at["window_id"], site(page.url)
        each, begun = step.get("each"), time.perf_counter()
        what = str(step.get("press") or (f"the {step['numbers']} numbers" if step.get("numbers") else f"the {step['colour']} ones" if step.get("but") or step.get("all") else "it"))
        many, last = int(step.get("times") or 0), 0.0
        look, over = self.eye(step, page), set()
        end, checked, looked, count, heard, listened, covered, lost, hid = begun + most, begun, 0.0, 0, None, 0.0, None, 0, False
        stood = lambda: not count and len(getattr(look, "old", ())) > 1          # only what was there from the start. One alone can be a logo
        self.host.push(t="step", text=f"Waiting to press {what}"[:120], ok=True)
        while (now := time.perf_counter()) < end:
            pilot.check()
            if now - listened > 20:             # nobody is listened to for longer than a minute without being asked for
                listened = now
                changes.mark(hwnd)
            # A finite request waits for its count or the deadline, even across quiet gaps.
            if step.get("all") and many <= 0 and not step.get("for") and (count and now - last > QUIET or now - begun > QUIET and not step.get("but") and not step.get("new") and stood()):
                break
            asks = now - checked > .5
            if asks and self.wants_else():
                return self.sums(what, each, count, begun, "you asked for something else")
            news = changes.count.get(hwnd, 0), changes.count.get(0, 0)
            if not asks and news == heard and now - looked < .1 and not hasattr(look, "slow"):       # the page announces what changes on it, so in between nobody asks
                time.sleep(.002)
                continue
            heard, looked = news, now
            try:
                if page.gone():         # another tab is in front: what is pressed now would arrive there
                    hid = True
                    time.sleep(.1)
                    continue
                if asks:
                    checked = now
                    if self.together(page):
                        raise Trouble(TOGETHER)
                    if home != self.where(page):
                        raise ValueError        # it has moved on to another page
                there, lost = look(), 0
            except LOST:
                lost += 1
                if lost < 4 and self.where(page) == home:       # only something on it went while it was read
                    heard = None
                    continue
                self.anew(page, home)
                look = self.eye(step, page)
                continue
            over &= set(there)                  # what was away for a moment is a new one when it comes back
            new = [r for k, r in there.items() if k not in over]
            if not new:
                covered = None
                time.sleep(max(.002, getattr(look, "slow", 1.5) * (time.perf_counter() - now)) if there or hasattr(look, "slow") else .001)
                continue
            if len(new) > 1 and not each:
                raise Trouble(f"there are {len(new)} called {what} now, so I pressed none of them")
            row = new[0]
            try:
                asked = self.press(row, page, step, now)
            except (Stop, comtypes.COMError) as e:
                if isinstance(e, (His, Trouble)):
                    raise
                covered = covered or now        # it may only be sliding in
                if now - covered > COVERED:
                    raise Trouble(f"{what} is there, but I did not press it: {e}")
                time.sleep(.03)
                continue
            covered, count, last = None, count + 1, time.perf_counter()
            for k in [k for k, r in there.items() if r is row]:
                over.add(k)
                self.hit[k if isinstance(k, tuple) and k[0] == "patch" else row.get("id")] = last
            "el" in row and pilot.touch(row, **({} if each else dict(hold=False)))
            if not each:
                return f"Pressed {words.shown(row.get('label') or what)[:60]}{'' if asked or self.changed(page, row) else ', but nothing on the page changed'}."
            if count == many:
                break
        if stood():
            colour = str(step["colour"]).casefold()
            other = next((c for c in COLOURS if c != colour and self.patches(page, colour, c)()), "")           # beside these they count
            return f"The {colour} ones you see were there already, so I left them alone." + (f' Say "press the {colour} ones, not the {other} ones", and I press them.' if other else "")
        return self.sums(what, each, count, begun, "")[:-1] + (", but the page was not showing all that time." if hid else ".")

    @staticmethod
    def where(page):
        """The site that is showing at this moment, or nothing if the page cannot say so."""
        try:
            return site(page.doc.GetCurrentPropertyValue(pages.VALUE))
        except LOST:
            return ""

    def anew(self, page, home):
        """The page came up again. The same site, or this is over."""
        end = time.perf_counter() + 5
        while time.perf_counter() < end:
            self.host.terppilot.check()
            try:
                page.steady()
            except Stop:
                if pages.u.IsWindow(page.at["window_id"]):
                    raise
                raise Trouble("the window was closed, so I stopped waiting")
            if page.doc and page.url:
                if site(page.url) != home:
                    raise Trouble("another page is showing now, so I stopped waiting")
                return self.may(page)
            time.sleep(.05)
        raise Trouble("the page is gone")

    @staticmethod
    def parents(page, el, outer=None):
        """A button can be moved into a dialog without changing its own name, ID or box."""
        a, path = pages.client(), []
        raw = page.fox or outer is not None
        walk = a.RawViewWalker if raw else a.ControlViewWalker
        for _ in range(40 if raw else 25):
            el = walk.GetParentElement(el)
            if not el:
                break
            if a.CompareElements(el, page.doc if outer is None else outer):
                return path
            identity = tuple(el.GetRuntimeId() or ())
            if not identity:
                break
            kind = el.CurrentControlType
            path.append((identity, kind, el.CurrentName, el.CurrentAriaRole, el.CurrentLocalizedControlType,
                         el.GetCurrentPropertyValue(pages.VALUE) if kind == 50030 else None))
        raise Trouble("I could not verify where the button belongs")

    @staticmethod
    def behind_window(page, hit, x, y, control):
        """A browser can receive a direct tap behind another application.
        Ask its own provider for the exact point, including both documents.
        Never use a rectangle alone or excuse an overlay inside the browser.
        """
        pid = page.at.get("pid")
        if not pid or not hit.CurrentProcessId or hit.CurrentProcessId == pid:
            return None
        hwnd = page.at["window_id"]
        other = native.at(x, y)
        if not other or other == hwnd:
            return None
        a = pages.client()
        cover = a.ElementFromHandle(other)
        if (not cover or not cover.CurrentProcessId or cover.CurrentProcessId == pid
                or not pages.Page.part_of(hit, {"el": cover})):
            return None
        # The legacy tree has its own runtime IDs. Cross the two trees
        # only at uniquely identified frames, then compare within each.
        docs = pages.pages_in(a.ElementFromHandle(hwnd), hwnd)
        if len(docs) >= 12:                       # pages_in can be clipped
            return None
        expected = []
        for doc in (page.doc, page.outer_page[0]):
            key = pages.address_of(doc), pages.box_of(doc)
            matches = [d for d in docs if (pages.address_of(d), pages.box_of(d)) == key]
            if not key[0] or len(matches) != 1 or not a.CompareElements(matches[0], doc):
                return None
            expected.append(key)
        root = page.guess(x, y)
        if not root:
            return None
        time.sleep(.016)                          # as in Page.lands, the first reply is a guess
        item = root.accHitTest(x, y)
        path, found, button = [], [], False
        while item and not isinstance(item, int) and len(path) < 40:
            item = item.QueryInterface(pages.U.IAccessible)
            identity = tuple(a.ElementFromIAccessible(item, 0).GetRuntimeId() or ())
            if not identity:
                return None
            role = item.accRole(0)
            left, top, width, height = item.accLocation(0)
            box = left, top, left + width, top + height
            if not path and not pages.holds_spot(box, x, y):
                return None
            path.append((identity, role, box))
            if role in pages.PUSHED or role in pages.ANSWERS:
                if (not control or button or found or control["at"] != box or
                        SPOT_ROLES.get(control["role"]) != role
                        or (item.accName(0) or "").strip() != control["label"]
                        or role == 30 and item.accValue(0) != control["value"]):
                    return None
                button = True
            if role == 15:
                url = item.accValue(0)
                if url:
                    found.append((url, box))
                    if len(found) == 2:
                        return path if found == expected and button == bool(control) else None
                elif not found or box != found[0][1]:     # Chromium's unnamed frame wrapper
                    return None
            item = item.accParent
        return None

    def press(self, row, page, step, seen):
        """The last look before the press, and then the press. Gives whether he was asked."""
        pilot, scene, web = self.host.terppilot, None, not isinstance(page, Pane)
        colour = str(step.get("colour") or "").strip().casefold() if "spot" in row else ""
        patch = row["at"] if colour else None

        def at_spot(items, x, y):
            return [q for q in items if pages.ROLES.get(q[0]) in SPOT_ROLES and pages.holds_spot(q[2], x, y)]

        def local(items):
            return [q for q in items if pages.inside(q[2], patch) or pages.holds_spot(q[2], x, y)]

        background = None
        def ready(x, y):
            nonlocal background
            if colour:
                if hits:
                    time.sleep(max(0, asked + ANSWER - time.perf_counter()))
                if (page.at["window_id"] != hwnd or not page.doc or page.gone() or page.url != address
                        or not pages.client().CompareElements(doc, page.doc) or (page.doc.GetCurrentPropertyValue(pages.VALUE) or "") != address
                        or tuple(h for h, _ in pages.bubbles(hwnd)) != bubbles):
                    raise Trouble("another page is showing now, so I stopped waiting")
                if outer:
                    top, url = outer
                    if (not page.still_there(expected=top) or top.CurrentIsOffscreen or pages.address_of(top) != url
                            or not all(pages.holds_spot(pages.box_of(d), x, y) for d in (top, page.doc))
                            or self.parents(page, page.doc, top) != frames):
                        raise Trouble("the page around that spot changed, so I did not press it")
                elif not page.still_there():
                    raise Trouble("another page is showing now, so I stopped waiting")
                live = local(self.scene(page))
                if len(live) != len(near) or any(a[:3] != b[:3] or not pages.client().CompareElements(a[3], b[3])
                                                 for a, b in zip(near, live)):
                    raise Trouble("what was there changed during the last look, so I did not press it")
            if colour and hits:
                # A small light can be well away from the centre of its button.
                # Never fall back to another point if the light is covered.
                box = pages.box_of(row["el"])
                if (box != row["at"] or not pages.holds_spot(box, x, y) or not pages.holds_spot(pages.box_of(page.doc), x, y)
                        or page.lands(box, x, y) is not True or not page.hits or not page.owns(row, box)
                        or row["role"] not in pages.PRESSES and page.other(row, page.hits)):
                    raise Stop("something lies over it or it moved")
                if (not row["el"].CurrentIsEnabled or page.named(row) != row["label"] or
                        row["role"] == "Hyperlink" and pages.clean(row["el"].GetCurrentPropertyValue(pages.VALUE)) != row["value"]):
                    raise Stop("the button at that spot changed")
                if row["id"] not in page.rows or self.parents(page, row["el"]) != parents or page.around(row["id"]) != context:
                    raise Trouble("what the button belongs to changed, so I did not press it")
            if colour and not self.clear_spot(self.shot(page), (x, y), colour, patch):
                raise Stop("the colour at that spot changed")
            if colour and outer:
                # A translucent overlay in the host page can leave both the
                # colour and the inner frame's accessibility tree unchanged.
                # Check who will receive this exact point after the last shot.
                try:
                    hit = pages.client().ElementFromPoint(pages.w.POINT(x, y))
                    if not hit or not pages.Page.part_of(hit, row if hits else {"el": doc}):
                        proof = hit and self.behind_window(page, hit, x, y, row if hits else None)
                        if not proof or background and background != proof:
                            raise Stop("the nested page no longer owns that spot")
                        background = proof
                except LOST + (AttributeError, TypeError, OSError) as error:
                    raise Stop("I could not verify the nested page at that spot") from error
            pilot.check()
        if "spot" in row:                       # only a place in the picture: whatever lies there has to be harmless as well
            (x, y), scene = row["spot"], self.scene(page)
            hits = at_spot(scene, x, y)
            if colour and "aim" in row:
                if at_spot(scene, *row["aim"]) != hits:
                    raise Stop("the coloured part and centre belong to different controls")
                x, y = row["aim"]
            if colour:
                hwnd, doc, address, near = page.at["window_id"], page.doc, page.url, local(scene)
                bubbles = tuple(h for h, _ in pages.bubbles(hwnd))
                # A second document found by Page.once may instead be a sibling
                # or another tab. Only a proven child of the original page counts.
                outer = getattr(page, "outer_page", None)
                if outer:
                    frames = self.parents(page, doc, outer[0])
            if not hits:
                if not self.unchanged(page, row, scene) and not colour:
                    # A new button can cover the spot during the full reading, even without navigation.
                    def target(items):
                        return [(kind, name, at) for kind, name, at, _ in items if pages.inside(at, row["at"]) or pages.holds_spot(at, x, y)]
                    if target(scene) != target(self.scene(page)):
                        raise Trouble("what was there changed during the last look, so I did not press it")
                self.before = self.rest(page, row)
                if says := next((name for _, name, at, _ in scene if (pages.inside(at, row["at"]) or pages.holds_spot(at, x, y)) and (risky(name) or STAKES.search(name))), ""):
                    raise Trouble(f"what turned that colour says {words.shown(says)[:80]!r}, so I did not press it")
                ready(x, y)
                page.tap(x, y, pause=PAUSE)
                return self.took.append(round(1000 * (time.perf_counter() - seen)))
            least = min(hits, key=lambda q: (q[2][2] - q[2][0]) * (q[2][3] - q[2][1]))
            controls = pages.rows_of(Some([least[3].BuildUpdatedCache(pages.client().wanted)]), page.known_page, web)
            if not controls or colour and (controls[0]["at"] != least[2] or controls[0]["label"] != least[1].strip()
                                           or controls[0]["role"] != pages.ROLES.get(least[0]) or controls[0].get("is_password")):
                raise Stop("the button at that spot changed")
            row.update(controls[0])
            if colour:
                parents = self.parents(page, row["el"])
        x, y = row.get("aim", row["spot"]) if colour else self.middle(row["at"])
        page.felt, asked = self.ask(page, x, y), time.perf_counter()      # the page answers a moment later, and meanwhile everything else is looked at
        same = self.unchanged(page, row, scene or self.scene(page))      # what "OK" means, or who gets access by it, stands around it, and that came up along with it
        label = page.named(row)
        if label != row["label"]:
            raise Stop(f"it says {label!r} now")
        if overlay.HUMAN.search(label):
            raise His("human")
        self.before = self.rest(page, row)
        if colour:
            context = page.around(row["id"])
        if risk := self.question(page, row):
            if same:                            # the numbers in it may have gone on, and he is asked about those
                page.steady()
                page.rows[row["id"]] = row
                risk = self.question(page, row) or risk
            ready(x, y)
            def approved(current):
                if (not current.get("web") or not current.get("el") or current.get("is_password") or current.get("seen") or
                        any(current.get(k) != row.get(k) for k in ("id", "role", "label", "at", "value")) or
                        not pages.client().CompareElements(row["el"], current["el"])):
                    raise Stop("the approved button at that spot changed")
                page.felt = None                # lands must ask afresh at the light, even if reach tried the centre
                ready(x, y)
                return x, y
            try:
                click = dict(dict(do="click", id=row["id"]) if web else page.twin(row), careful=risk)
                pilot.act(click, page if web else page.real, **(dict(colour_point=approved) if colour else {}))
            except PermissionError as e:
                raise No(str(e))
            except Stop as e:                   # it may have been pressed, so nobody tries again
                raise Trouble(str(e))
            return True
        if colour:
            ready(x, y)
            page.tap(x, y, pause=PAUSE)
            return self.took.append(round(1000 * (time.perf_counter() - seen)))
        for first in (True, False):
            time.sleep(max(0, asked + ANSWER * web - time.perf_counter()))
            box = pages.box_of(row["el"])       # asked again after that, for it may be moving
            mx, my = self.middle(box)
            got, d = False, pages.box_of(page.doc)         # out of view nothing answers, and that would count as a yes: there lie the tabs of the browser
            if not (d[0] <= x < d[2] and d[1] <= y < d[3]):
                if not first:
                    raise Stop("it is out of view")
            elif not first or row["role"] != "Hyperlink" and abs(mx - x) <= .3 * (box[2] - box[0]) and abs(my - y) <= .3 * (box[3] - box[1]):        # a link can run over two lines, and then has nothing in its middle
                felt = page.felt
                while (got := page.lands(box, x, y)) is not True and web and time.perf_counter() < asked + 3 * ANSWER:         # its answer can still be about the last spot
                    time.sleep(.003)
                    page.felt = felt
            if got is True or not first:
                break
            x, y = page.reach(row, False)
            page.felt, asked = self.ask(page, x, y), time.perf_counter()
        if got is not True and web and step.get("each") == "moves" and (spot := self.gliding(page, box)):
            (x, y), got = spot, True
        if got is not True and not (got and pages.inside(got[0], (box[0] - 40, box[1] - 40, box[2] + 40, box[3] + 40))):       # in earnest: what lies there has to be the thing itself
            raise Stop("something lies over it" if box[0] <= x < box[2] and box[1] <= y < box[3] else "it does not stand still")
        ready(x, y)
        if web:
            page.tap(x, y, pause=PAUSE)
        elif not page.push(row, box):
            pilot.act(page.twin(row), page.real)        # another kind of control is pressed as ever
        self.took.append(round(1000 * (time.perf_counter() - seen)))

    @staticmethod
    def middle(box):
        return (box[0] + box[2]) // 2, (box[1] + box[3]) // 2

    @staticmethod
    def ask(page, x, y):
        """What lies there? The answer is fetched later. The pointer the page thinks of goes there already."""
        try:
            top = page.guess(x, y)
            if top:
                p = pages.w.POINT(x, y)
                pages.u.ScreenToClient(page.at["window_id"], pages.c.byref(p))
                pages.u.PostMessageW(page.at["window_id"], 0x200, 0, (p.y & 0xFFFF) << 16 | p.x & 0xFFFF)
            return (x, y), top
        except (OSError, comtypes.COMError):
            return None

    @staticmethod
    def rest(page, row):
        """The page without what is pressed."""
        return page.url, [(r["role"], r["label"], r["selected"]) for r in page.body if r["id"] != row.get("id") and r["label"] != row.get("label")]

    def changed(self, page, row):
        """Did the page answer the press?"""
        end = time.perf_counter() + 1.5
        while time.perf_counter() < end:
            time.sleep(.05)
            try:
                now = next((r for r in page.steady().body if r["id"] == row.get("id")), None)
            except Stop:                        # it is on its way somewhere else
                return True
            if "id" in row and (not now or any(now[k] != row[k] for k in ("label", "enabled", "selected"))) or self.rest(page, row) != self.before:
                return True
        return False

    @staticmethod
    def sums(what, each, count, begun, why):
        took = reflex.lasting(max(1, round(time.perf_counter() - begun)))
        did = f"Pressed {what} {count} time{'s' * (count != 1)} in {took}" if count else f"{what[:1].upper() + what[1:]} did not come up in {took}"
        return did + (f", then stopped because {why}" if why else "") + "."

    # ---- 2048 ---------------------------------------------------------------
    def numbers(self, page):
        """Every number on the page that a field of 2048 can hold: its own mark, its middle, and what it says."""
        a = pages.client()
        found, out = page.doc.FindAllBuildCache(4, a.CreateAndCondition(a.CreatePropertyCondition(pages.KIND, 50020), a.CreatePropertyCondition(pages.OFF, False)), a.wanted), {}
        for e in (found.GetElement(i) for i in range(min(found.Length, 400))):
            try:
                name, b, key = (e.CachedName or "").strip(), e.CachedBoundingRectangle, tuple(e.GetCachedPropertyValue(pages.RUNTIME) or ())
            except comtypes.COMError:           # two that joined: one of them went while it was read
                continue
            if name.isdecimal() and (n := int(name)) > 1 and not n & n - 1:
                out[key] = (b.left + b.right) / 2, (b.top + b.bottom) / 2, n
        return out

    def find_board(self, page):
        """A few pushes show where the fields are. The page hears no keys before something on it was clicked, and a number on the board is harmless to click: one that is part of a button or a link is not on a board."""
        seen = [list(self.numbers(page).values())]
        if not seen[0]:
            raise Trouble("this page does not tell me the numbers on its board")
        for n, way in enumerate(("left", "up", "right", "down") * 5):
            self.host.terppilot.check()
            page.key(way)
            time.sleep(.3)
            seen.append(list(self.numbers(page).values()))
            same = all(x == seen[0] for x in seen)
            if same and n == 5:                 # its numbers are only a picture
                break
            if same and n == 2:
                spot = tuple(map(round, max(seen[0], key=lambda s: s[1])[:2]))
                if not self.idle_spot(page, *spot):
                    raise Trouble("the numbers on this page are on things that can be pressed, so I leave them alone")
                page.tap(*spot)
            if n > 4 and (at := lattice(seen)):
                return at
        raise Trouble("I cannot see a whole board of four by four numbers on this page")

    @staticmethod
    def idle_spot(page, x, y):
        """Is there nothing here that a click would press? What does not answer counts as something."""
        top = page.guess(x, y)
        hit = top and top.accHitTest(x, y)
        if not hit or isinstance(hit, int):
            return False
        for _ in range(12):                     # up to the page itself
            hit = hit.QueryInterface(pages.U.IAccessible)
            if (role := hit.accRole(0)) in PRESSED:
                return False
            if role == 15 or not (up := hit.accParent):         # 15: the document
                return True
            hit = up
        return True

    def field(self, page, at, x, y):
        """What this field shows. The page is asked what lies there: where it says a number is can be a push old, because numbers that glide are not told anew."""
        self.host.terppilot.check()
        x, y = round(at[0] + x * at[2]), round(at[1] + y * at[2])
        top = page.guess(x, y)
        time.sleep(.004)
        hit = top and top.accHitTest(x, y)
        for _ in range(2):
            if not hit or isinstance(hit, int):
                break
            hit = hit.QueryInterface(pages.U.IAccessible)
            if (name := (hit.accName(0) or "").strip()).isdecimal():
                return int(name)
            hit = hit.accParent
        return 0

    def board(self, page, at):
        return tuple(tuple(self.field(page, at, x, y) for x in range(4)) for y in range(4))

    def play(self, page, goal, most):
        pilot, begun, home = self.host.terppilot, time.perf_counter(), site(page.url)
        if not GAME.search(f"{page.title} {page.url} {pilot.order or pilot.spoken}"):          # a planner can say "play" on any page, and arrow keys and a click are not harmless on all of them
            raise Trouble("this page is not a 2048")
        self.host.push(t="step", text="Playing 2048", ok=True)
        at, pushes, stuck, checked, why = self.find_board(page), 0, 0, 0.0, "the time was up"
        top = lambda: max(map(max, grid))
        time.sleep(.3)
        grid = self.board(page, at)
        while time.perf_counter() - begun < most:
            pilot.check()
            if time.perf_counter() - checked > .5:
                checked = time.perf_counter()
                if page.gone() or self.where(page) != home:
                    raise Trouble(f"the game is no longer showing. It had reached {top()}")
                if self.together(page):
                    raise Trouble(TOGETHER)
                if self.wants_else():
                    why = "you asked for something else"
                    break
            way = best(grid)
            if goal and top() >= goal or not way or stuck or pushes % 25 == 24:         # every so often, and before anything is said, the whole board is read
                time.sleep(.2)
                now = self.board(page, at)
                if goal and max(map(max, now)) >= goal:
                    grid, why = now, ""
                    break
                if now == grid and not way:
                    why = "the game is over"
                    break
                if stuck > 4 or not any(map(any, now)):         # its own "You win", a menu, or it does not listen any more
                    why = "it took no more moves"
                    break
                grid, pushes, way = now, pushes + (not stuck), best(now)
                if not way:
                    continue
            new = self.pushed(page, at, grid, way)
            grid, pushes, stuck = (new, pushes + 1, 0) if new else (grid, pushes, stuck + 1)
        took = reflex.lasting(max(1, round(time.perf_counter() - begun)))
        return f"Reached {top()} in {took}" + (f". Then {why}." if why else ".")

    def pushed(self, page, at, grid, way):
        """The board after a push: what the push makes of it, and the one new number, wherever that came up."""
        want, old = WAYS[way](grid), set(self.numbers(page))
        free = [(x, y) for y, r in enumerate(want) for x, n in enumerate(r) if not n]
        joined = sum(map(bool, sum(grid, ()))) - sum(map(bool, sum(want, ())))
        put = lambda x, y, n: tuple(tuple(n if (a, b) == (x, y) else v for a, v in enumerate(r)) for b, r in enumerate(want))
        page.key(way)
        end = time.perf_counter() + .16         # as long as they glide
        while time.perf_counter() < end:
            self.host.terppilot.check()
            time.sleep(.008)
            fresh = [v for k, v in self.numbers(page).items() if k not in old]
            if len(fresh) == joined + 1:        # every pair that joined is a new one, and one more: that is the one
                came = [(x, y, n) for a, b, n in fresh for x, y in free if n < 5 and max(abs(a - at[0] - x * at[2]), abs(b - at[1] - y * at[2])) < .2 * at[2]]
                if len(came) == 1:
                    return put(*came[0])
        for x, y in free:                       # a page that draws all of them anew: then each empty field is asked
            if n := self.field(page, at, x, y):
                return put(x, y, n) if n < 5 else None

    def stop(self):
        pass                                    # it asks before every look whether he said stop

    def close(self):
        pass
