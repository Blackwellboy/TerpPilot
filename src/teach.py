"""Watch me do this: he does something once by hand, and it becomes a routine that works in any window like it.

  watch   which control he pressed, and what a box says once he leaves it. Letters are not looked at one by one, passwords and card numbers are never kept
  name    "send the weekly report to Sam": what he typed or picked and also said after "to" is a blank, so next time it can be Priya
  again   each step finds the same control by its name, its kind and what stands next to it, never by where it was. If it is not sure, it stops and says so

Routines live in habits.py, which also runs them, one step at a time. Every press goes through the gate in pilot.py, so what needs a yes asks every time.
"""
import ctypes as c
import queue
import re
import threading
import time
from urllib.parse import parse_qsl, urlencode, urlsplit

import psutil

import desktop
import effects
import gaming
import native
import page
import reflex
import sent
import tongue
from guide import Sight
from habits import cap, foreign, key, one, short
from pilot import CAPTION, FIRST, RISKY_LINK, SEARCHY, SHELL_APP, SHELL_WINDOW, SHUT, STRONG, renumbered, risky, wording
from native import u, w
from outside import PRIVATE
from pc import Trouble

BOXES = {"Edit", "ComboBox", "Spinner"}
LISTED = {"ListItem", "DataItem", "TreeItem"}           # one of many: what it says is often the part that changes
PRESSED = {"Button", "SplitButton", "CheckBox", "RadioButton", "Hyperlink", "MenuItem", "TabItem"} | LISTED | BOXES
ALIKE = [BOXES, {"Button", "SplitButton", "Hyperlink", "MenuItem"}, {"CheckBox", "RadioButton"}, LISTED | {"Hyperlink"}, {"TabItem", "RadioButton"}]
SECRET = re.compile(r"passw|passcode|passphrase|\bpin\b|card number|\bcvv?\b|\bcvc\b|security code|(?:one[- ]time|verification|authentication|2fa|login|backup|recovery) (?:code|key|phrase)|"
                    r"\bssn\b|\botp\b|\btoken\b|social security|routing number|account number|\biban\b|api key|secret|private key|seed phrase|access token", re.I)
CARD = re.compile(r"(?:\d[ -]?){13,19}")
LEADS = set("to with for about from named called message text email call ping ask tell add search google find play up on".split())      # the word after one of these is what changes: "send it to Sam"
OPEN_END = {"someone", "somebody", "whoever", "anyone", "anybody", "blank", "something", "whatever", "anything"}
FILLER = set("please now real quick quickly okay ok then and learn remember it this that for me once so you can do know how terp".split())     # "watch me do this real quick" is not called "real quick"
IDLE, MOST = 180, 900                   # seconds without a step, and in all, after which it stops watching by itself
GRACE = .8                              # a page finishes a word he began ("Sam" becomes "Sam Lee"): that is not him typing

THIS = r"(?:(?:watch (?:me )?(?:(?:how i )?do (?:this|it|something)|what i do)|learn (?:how i do (?:this|it)|this from me|from me)|(?:let me|i'll|i will|i'm going to|i'm gonna) (?:show|teach) you how i do (?:this|it))(?: once)?)"
WATCH = re.compile(rf"{THIS}(?: (?:and )?(?:it's called|its called|call it|this is how (?:to|i|you|we)|to|how (?:to|i|you|we))?(?: ?(.+))?)?|(?:let me|i'll|i will|i'm going to|i'm gonna) (?:show|teach) you how(?: (?:to|i|you|we) (.+))?")
DONE = re.compile(r"(?:(?:i'm|im|we're|and|that's|okay|ok|alright) )*(?:done|all done|finished|that's it|that is it|thats it|that's all|that was it|stop|end|that's how (?:it's done|you do it|i do it))(?: (?:watching|recording|now|with it))?")
DROP = re.compile(r"(?:never ?mind|forget (?:it|that|about it)|cancel(?: (?:it|that))?|throw (?:it|that) away|don't save (?:it|that))")
UNDO = re.compile(r"(?:no )?(?:ignore|scratch|forget|not) (?:that (?:one|step)|the last (?:one|step))|(?:ignore|scratch) that|that (?:one )?was (?:wrong|a mistake)")
NAMED = re.compile(r"(?:call|name) (?:it|that|this) (.+)|save (?:it|that|this) as (.+)|it's called (.+)")
VARIES = re.compile(r"(?:the |my )?(.+?) (?:changes|is different|varies|will (?:change|be different))(?: (?:each|every) time)?|(?:make|leave) (?:the )?(.+?) (?:a )?blank|"
                    r"(?:always )?ask me (?:for|about) (?:the )?(.+?)(?: (?:each|every) time)?")
LESS = re.compile(r"(?:leave out|take out|drop|remove|skip|delete) (?:the (\w+) step|step (?:number )?(\w+))")
COUNT = dict({"last": -1}, **{x: n // 3 for n, x in enumerate("first one 1 second two 2 third three 3 fourth four 4 fifth five 5 sixth six 6 seventh seven 7 eighth eight 8 ninth nine 9 tenth ten 10".split())})
MORE = {"that", "saying", "about", "because", "if", "when", "and", "at", "on", "in", "every", "today", "tonight", "tomorrow", "later", "after", "before", "instead", "too"}      # "message Sam that I'm late", "to Sam at nine": more than a name, so that is for the planner
DANGLES = {"to", "the", "a", "an", "my", "for", "with", "of", "um", "uh"}      # he is not done talking
KEYS = {13: "enter", 32: "space", 46: "delete"}
QUIET = set("ACVXYZ")                   # with ctrl: these only move text about, and what a box says in the end is what counts

# By these words he begins to show something himself. languages.toml has them for the other languages.
HIMSELF = re.compile(r"\b(?:watch|show|teach|learn|record(?:ing)?|demonstrate|observe|mimic|imitate|memori[sz]e|copy|repeat|attention|steps?)\b|\b(?:how|what|while|as|like|when) i(?:'m)? (?:do|did|doing|click|type)\b|\b(?:like|after) me\b|"
                     r"\b(?:let me|i'll|i will|i'm (?:going to|gonna)) (?:do|go) (?:it|this|that|one|first)\b|\b(?:make|create|want|need) (?:me )?(?:a |the )?(?:new )?lesson\b")
at_point = c.WINFUNCTYPE(w.HWND, w.POINT)(("WindowFromPoint", u))      # prototypes of their own, because user32 is shared with the other files
root_of = c.WINFUNCTYPE(w.HWND, w.HWND, w.UINT)(("GetAncestor", u))
pressed_now = c.WINFUNCTYPE(w.SHORT, c.c_int)(("GetAsyncKeyState", u))


def flat(text):
    """A name as it is compared: without counts and punctuation, so "Inbox (12)" is still "Inbox"."""
    return " ".join(re.sub(r"[^\w&+#@]+|\d+", " ", str(text or "").casefold()).split())


def whole(text):
    return " ".join(str(text or "").split()).casefold()


def spelled(text, said):
    """His words with their capitals and signs again: the short commands only get "priya acme com"."""
    parts = key(text).split()
    m = re.search(r"\W+".join(map(re.escape, parts)), said, re.I) if parts else None
    return m[0] if m else text


def address(url):
    """Where a page is, without what may let somebody else in."""
    x = urlsplit(url)
    if x.scheme not in ("http", "https"):
        return ""
    keep = [(k, v) for k, v in parse_qsl(x.query, True) if not re.search(r"(?i)tok|key|sig|auth|code|sess|sid|pass|secret|state|nonce|jwt", k)]
    return f"{x.scheme}://{x.netloc.rpartition('@')[2]}{x.path}" + ("?" + urlencode(keep) if keep else "") + ("#" + x.fragment if x.fragment and not re.search(r"=|\w{20}", x.fragment) else "")


def swap(text, blanks, values):
    """This time's name in place of the one he used while he showed it, wherever it stands as a word of its own."""
    new = {re.escape(x).replace("ss", "(?:ss|\u00df)"): values[b] for b, was in blanks.items() if values.get(b) is not None for x in (was.casefold(), was)}        # casefold() makes "Strauss" of "Strau\u00df", and it was that one's chat that opened next time
    return re.sub(r"(?<!\w)(?:" + "|".join(sorted(new, key=len, reverse=True)) + r")(?!\w)", lambda m: next(v for x, v in new.items() if re.fullmatch(x, m[0], re.I)), text, flags=re.I) if new else text


SMALL = set("now this that it the a an my your to and required optional".split())       # "Send" is "Send now" today. "Reply all" is not "Reply", nor "Don't save" "Save"
TURNS = set("all everyone everything not don t no never stop un without other another later delete remove cancel".split())      # with these it does something else, also when the page still calls it the same inside
MADE = re.compile(r"\d|^[:_]|^$")        # an id that the page counts through, "input-3" or ":r5:": once a box is added, the next one has it


def another(d, label):
    """The same words with another number: is that another thing? "Page 3" is not "Page 2", and "Inbox (12)" is "Inbox (3)"."""
    return renumbered(d["name"], label, d["of"] > 1 or d["asks"])       # one of several, or one that needs a yes: there every number counts


def owned(row, rows, alike):
    """The words next to it that no other of its name has as near, "Blue lamp" above one of many "Edit": without them it is another one. And how they are compared: with their numbers only if nothing else differs."""
    for how in (flat, whole):
        mine, theirs = near(row, rows, how), [near(r, rows, how) for r in alike[:40] if r["id"] != row["id"]]
        for n, text in enumerate(mine):
            if theirs and not any(text in x[:n + 1] for x in theirs):
                return [text, how.__name__]
    return []


def near(row, rows, how=None):
    """What stands next to a control, nearest first. That tells one "Delete" from the next, and a box without a name from another."""
    how = how or flat
    x0, y0, x1, y1 = row["at"]
    out, most = [], max(500, 333 * native.scale_at(row["at"]))          # 500 was measured at 150%. Never less, or what he showed at 100% is not found again
    for r in rows:
        a0, b0, a1, b1 = r["at"]
        text = how(r["label"])
        if r["id"] == row["id"] or not text or text == how(row["label"]):
            continue
        if min(y1, b1) - max(y0, b0) > .5 * min(y1 - y0, b1 - b0):          # on the same line
            far = max(a0 - x1, x0 - a1, 0)
        elif y0 - b1 > -5 and min(x1, a1) > max(x0, a0):                    # above it
            far = 1.5 * (y0 - b1)
        else:
            continue
        if far < most:
            out.append((far, text[:80]))
    return list(dict.fromkeys(t for _, t in sorted(out)))[:5]


def side(row, rows, alike=None):
    """Whose control it is: what the list entry around it says, or else everything on its line that the others of the same name do not have. Numbers count here: order 1042 is not order 1043."""
    a, el = page.client(), row.get("el")
    try:
        for _ in range(5 if el else 0):
            el = a.ControlViewWalker.GetParentElementBuildCache(el, a.wanted)
            if not el or el.CachedControlType in (50030, 50032):
                break
            text = " ".join(re.sub(re.escape(" ".join(row["label"].split())), " ", " ".join((el.CachedName or "").split()), count=1, flags=re.I).split())
            if el.CachedControlType in (50007, 50024, 50029) and text:
                return [text[:300]]
    except page.comtypes.COMError:
        pass
    if alike is not None and len(alike) < 2:
        return []

    def line(r):
        (x0, y0, x1, y1), most = r["at"], max(600, 400 * native.scale_at(r["at"]))          # as in near()
        return [" ".join(x["label"].split())[:300] for x in sorted(rows, key=lambda x: x["at"][0]) if min(y1, x["at"][3]) - max(y0, x["at"][1]) > .5 * (y1 - y0) and max(x["at"][0] - x1, x0 - x["at"][2]) < most
                and whole(x["label"]) not in ("", whole(r["label"]))]
    others = {whole(x) for r in alike or () if r["id"] != row["id"] for x in line(r)}
    return [x for x in line(row) if whole(x) not in others][:6]


def rows_in(sight):
    return [*sight.body, *sight.tabs, *sight.extra]


def find(d, rows):
    """The one control he means, or nothing. With several that could be it and nothing to tell them apart, that is said and nothing is pressed."""
    want, best, top, seen = d["name"], [], 0, {}

    def company(r):
        if r["id"] not in seen:
            seen[r["id"]] = len(set(d["near"]) & set(near(r, rows))) / len(d["near"]) if d["near"] else 0
        return seen[r["id"]]
    for r in rows:
        if r["role"] != d["role"] and not any(d["role"] in group and r["role"] in group for group in ALIKE):
            continue
        a, b, same_id = whole(r["label"]), whole(want), bool(d["auto"]) and r["hint"] == d["auto"]
        x, y = set(flat(a).split()), set(flat(b).split())
        if d.get("slot"):                       # picked from a list, and it is somebody else this time
            score = 9 if a == whole(d.get("was")) else 8 if a == b else 7 if re.match(re.escape(b) + r"(?!\w)", a) else 6 if (m := re.search(r"(?<!\w)" + re.escape(b) + r"(?!\w)", a)) and (
                r["role"] in LISTED or a[:m.start()] == whole(d.get("was")).partition(b)[0]) else 0          # a link or a button says what it does in front of the name: "Block Sam" is not "Message Sam"
        elif a == b:
            score = 8 if want else 5 if same_id and (not (r.get("web") and MADE.search(d["auto"])) or not d["near"] or company(r) >= .5) else 4 if company(r) >= .5 else 0
        elif x and flat(a) == flat(b):
            score = 0 if another(d, r["label"]) else 7
        elif same_id and r["role"] in BOXES and not (r.get("web") and MADE.search(d["auto"])):
            score = 6
        else:                                   # "Send" is "Send now" today, in the same place
            score = 4 if x and y and (x ^ y <= SMALL or r["role"] in BOXES and x & y == {"search"} or same_id and not MADE.search(d["auto"]) and not (x ^ y) & TURNS) and not another(d, r["label"]) and (same_id or company(r) >= .5) else 0
        score += .5 * (r["role"] == d["role"]) if score else 0
        if score > top:
            best, top = [], score
        if score and score == top:
            best.append(r)
    if not best:
        return None
    name = short(want, 60) or "that control"
    if d.get("slot"):
        if len(best) > 1:
            raise Trouble(f"more than one fits {name}: " + ", ".join(short(r["label"], 40) for r in best[:4]))
        return best[0]
    if len(best) > 1 and d["auto"]:
        best = [r for r in best if r["hint"] == d["auto"]] or best
    if d["side"]:                               # it was Theo's, so it has to be Theo's again, also when there is only one left
        same = (lambda a, b: re.search(rf"(?<!\w){re.escape(a)}(?!\w)", b, re.I)) if d.get("other") else lambda a, b: whole(a) == whole(b)
        mine = [r for r in best for now in [side(r, rows)] if all(any(same(a, b) for b in now) for a in d["side"])]
        if len(mine) != 1:
            raise Trouble(f"there is {'more than one' if mine else 'no'} {name} next to {short(d['side'][0], 40)!r}")
        return mine[0]
    if d.get("own"):                            # the same where his words stand above it, as on a card
        text, how = d["own"]
        ranks = [(next((n for n, t in enumerate(near(r, rows, whole if how == "whole" else flat)) if (re.search(rf"(?<!\w){re.escape(text)}(?!\w)", t) if d.get("whose") else t == text)), 9), r) for r in best]
        first = min(n for n, _ in ranks)
        mine = [r for n, r in ranks if n == first < 9]
        if len(mine) != 1:
            raise Trouble(f"there is {'more than one' if mine else 'no'} {name} next to {short(text, 40)!r}")
        return mine[0]
    if len(best) == 1:
        return best[0]
    close = max(map(company, best))
    same = [r for r in best if company(r) == close >= .5]
    if len(same) == 1:
        return same[0]
    if len(best) != d["of"] or d["asks"]:       # by its place in the row only when nothing can go wrong
        raise Trouble(f"there are {len(best)} called {name}, and I cannot tell which one")
    return best[d["nth"]]


def told(d, blanks=None, asks=True):
    """One step in plain words."""
    blanks = blanks or {}
    gone = dict.fromkeys(blanks, "...")
    if d["do"] == "ask":
        return d["text"]
    name = short(swap(d["name"], blanks, gone), 60)
    if d["do"] == "click" and d["role"] in LISTED and "..." in name:
        name = "..."                            # not "... Lee, online": what stood behind the name changes with it
    text, quoted = swap(d.get("text") or "", blanks, gone), lambda x: x if x == "..." else f'"{short(x, 60)}"'
    where = name or (f"the box next to {d['near'][0]!r}" if d["near"] else "the box")
    line = (f"Choose {quoted(text)} in {where}" if d["do"] == "set" and d["role"] == "ComboBox" else
            f"{'Add' if d['add'] else 'Type'} {quoted(text)} in {where}" if d["do"] == "set" else
            f"{'Tick' if d['on'] else 'Untick'} {quoted(name)}" if d["do"] == "click" and d["on"] is not None else
            f"{'Pick' if d['role'] in LISTED else 'Press'} {quoted(name) if name else where.replace('box', 'button')}" if d["do"] == "click" else
            "Press " + "+".join(k.capitalize() for k in d["keys"].split("+")) + (f" in {where}" if d["role"] else "") if d["do"] == "key" else
            "Choose " + " > ".join(d["path"]) if d["do"] == "menu" else
            "Open " + short(re.sub(r"^https?://(?:www\.)?", "", d["url"]).rstrip("/") or "another page", 60) if d["do"] == "go" else
            f"You fill in {where} yourself")
    if d["do"] == "click" and d["of"] > 1 and d["side"]:
        line += " next to " + quoted(short(swap(d["side"][0], blanks, gone), 40))
    return line + (", after your yes" if asks and d["asks"] else "")


def calm(line):
    """The same words, so that nobody takes them for two requests: Press "Save and close" is one press."""
    return re.sub(r"\s+", " ", re.sub(r"[-\u2013\u2014]+(?=[\s,.])", " ", re.sub(r"[.!?\u2026]+(?=\s)", ",", re.sub(r"(?i)\b(?:and|then)\b", "&", line))))


class Keys:
    """What he presses, asked for about 120 times a second. A hook would sit between him and his mouse and could slow it down.
    Only the mouse, enter, space, delete and shortcuts with ctrl are asked about. Which letters he types is never looked at."""

    def __init__(self):
        self.held, self.down = set(), None
        self.left, self.right = (2, 1) if u.GetSystemMetrics(23) else (1, 2)        # a mouse for the left hand
        self.look()                             # what was pressed before does not count

    def fell(self, code, seen=0x8001):
        """seen: what counts as pressed. The low bit says "since somebody asked last", and nobody asks about letters until ctrl is down: there it would bring up all he typed before."""
        now = native.since(code, "teach", pressed_now)
        new = bool(now & seen) and code not in self.held
        (self.held.add if now & 0x8000 else self.held.discard)(code)
        return new

    def look(self):
        out, p = [], w.POINT()
        u.GetPhysicalCursorPos(c.byref(p))
        if self.fell(self.left):
            self.down = p.x, p.y
            out.append(("press", p.x, p.y))
        elif self.down and self.left not in self.held:
            if abs(p.x - self.down[0]) + abs(p.y - self.down[1]) > 24:
                out.append(("drag",))
            self.down = None
        if self.fell(self.right):
            out.append(("right",))
        with_ = [n for n, code in (("ctrl", 17), ("shift", 16), ("alt", 18)) if pressed_now(code) & 0x8000]
        codes = list(KEYS) + (list(range(65, 91)) if "ctrl" in with_ and "alt" not in with_ else [])
        return out + [("key", "+".join(with_ + [KEYS.get(x) or chr(x).lower()])) for x in codes if self.fell(x, 0x8001 if x in KEYS else 0x8000) and "alt" not in with_ and chr(x) not in QUIET]


class One:
    """A single control, the way page.rows_of wants it."""
    Length = 1

    def __init__(self, el):
        self.GetElement = lambda _: el


class Watch:
    """While he shows it. One thread sees what he presses, one reads the window he is in, one makes steps of both."""
    rows = False                                # rest.py watches him do one row of a list, which does not become a routine

    def __init__(self, host, keys, name=""):
        self.host, self.keys, self.name, self.hwnd = host, keys, name, None
        self.steps, self.left_out, self.ticks, self.box, self.last_box, self.snap, self.apps = [], [], [], None, None, {}, {}
        self.todo, self.on, self.start, self.last, self.calm_until = queue.Queue(), True, time.time(), time.time(), 0.0
        self.began = 0.0                        # when the mouse button went down last
        self.texts, self.again = {}, 0.0        # documents he was in, and what they said, as a number only; when to look again
        self.threads = [threading.Thread(target=f, daemon=True, name="teach " + f.__name__) for f in (self.make, self.see, self.feel)]
        for t in self.threads:
            t.start()

    def feel(self):
        while self.on:
            for e in self.keys.look():
                self.todo.put(e)
            time.sleep(.008)

    def see(self):
        """How the window looks just before a press: the names around the control, and which of several it was."""
        while self.on:
            t = time.perf_counter()
            if self.front():
                self.read(self.front())
            time.sleep(max(.3, 2 * (time.perf_counter() - t)))

    def front(self):
        return getattr(self.host.desktop, "front", None) or self.hwnd

    def read(self, hwnd):
        try:
            if self.closed(hwnd):
                return None
            sight = Sight(self.host.hands, hwnd, self.app(hwnd)).once()
        except Exception:                       # a page that is changing right now, or a window that just closed: as it was before
            return self.snap.get(hwnd)
        for d in self.steps:                    # another page, by its address or its tab: where that led is known once it is there
            if d["do"] == "go" and not d["url"] and d["hwnd"] == hwnd and address(sight.url) not in ("", d["from"]):
                d["url"], d["title"] = address(sight.url), sight.title
        self.snap[hwnd] = sight
        return sight

    def app(self, hwnd):
        if hwnd not in self.apps:
            pid = w.DWORD()
            u.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(pid))
            try:
                self.apps[hwnd] = psutil.Process(pid.value).name(), pid.value
            except psutil.Error:
                return ""
        return self.apps[hwnd][0]

    def closed(self, hwnd):
        """Windows that are none of its business. Says which kind, or nothing for all others."""
        app, title, kind = self.app(hwnd), c.create_unicode_buffer(300), native.kind(hwnd)
        u.GetWindowTextW(w.HWND(hwnd), title, 300)
        if not app or not self.host.desktop.allowed(self.apps[hwnd][1]) or app.casefold() in desktop.HIDDEN or kind in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Progman", "WorkerW"):
            return "nothing"                    # TerpPilot's own, the taskbar, the start menu
        return "a password manager" if PRIVATE.search(f"{app} {title.value}") else "a private window" if sent.BOOK.shut(hwnd) else "a terminal" if SHELL_APP.search(app) or SHELL_WINDOW.search(kind) else None

    # ---- what he did -------------------------------------------------------
    def make(self):
        while True:
            try:
                e = self.todo.get(timeout=.04)
            except queue.Empty:
                e = None
            try:
                if e == "end":
                    self.leave()
                    return self.settle(True)
                if getattr(getattr(self.host, "s", None), "active", None):
                    self.leave()                # TerpPilot is doing something he asked for, "done" for one. What he typed until now counts, what changes now is not his doing
                    self.texts.clear()
                    continue
                if e:
                    self.last = time.time()
                    dict(press=self.press, key=self.key, right=self.right, drag=self.drag)[e[0]](*e[1:])
                self.settle()
                self.follow()
            except Exception as x:              # a window that closed under it. The next thing he does still counts
                self.host.log("teach", trouble=repr(x)[:200])
                if e == "end":
                    return

    def out(self, what):
        if what not in self.left_out:
            self.left_out.append(what)

    def right(self):
        self.out("a right-click")

    def drag(self):
        """What began as a press on a thing was a drag."""
        if self.steps and self.steps[-1]["when"] >= self.began and self.steps[-1]["do"] == "click" and self.steps[-1]["role"] in LISTED | {"Hyperlink", "TabItem"}:
            self.steps.pop()
            self.out("a drag")

    @staticmethod
    def row(el, hwnd):
        return page.rows_of(One(el), page.Known.of(hwnd), page.modern(hwnd))[0]

    def under(self, x, y, hwnd):
        """The control at that point. The picture or the words inside a button stand for the button."""
        if gaming.closed(hwnd):
            return None
        a, first = page.client(), None
        try:
            el = a.ElementFromPointBuildCache(w.POINT(x, y), a.wanted)
            for _ in range(7):
                if not el or el.CachedControlType in (50030, 50032):        # the page or the window itself
                    break
                row = self.row(el, hwnd)
                if row["role"] in PRESSED:
                    return row
                first = first or row
                el = a.ControlViewWalker.GetParentElementBuildCache(el, a.wanted)
        except (page.comtypes.COMError, ValueError):
            pass
        sight = self.snap.get(hwnd)             # it is gone already, so as it was a moment ago
        there = [r for r in rows_in(sight) if r["role"] in PRESSED and r["at"][0] <= x < r["at"][2] and r["at"][1] <= y < r["at"][3]] if sight else []
        return min(there, key=lambda r: (r["at"][2] - r["at"][0]) * (r["at"][3] - r["at"][1]), default=first)

    def about(self, row, hwnd):
        """Everything that helps to find this control again."""
        sight = self.snap.get(hwnd)
        if sight is None or row and row["id"] not in {r["id"] for r in rows_in(sight)}:
            sight = self.read(hwnd)
        rows, row = rows_in(sight) if sight else [], row or dict(id=0, role="", label="", hint="", at=(0, 0, 0, 0))
        alike = [r for r in rows if r["role"] == row["role"] and flat(r["label"]) == flat(row["label"])]
        same = [r["id"] for r in alike]
        return dict(side=side(row, rows, alike) if row["role"] else [], own=owned(row, rows, alike) if len(same) > 1 else [], role=row["role"], name=one(row["label"], 160), auto=row["hint"], near=near(row, rows) if row["role"] else [], nth=same.index(row["id"]) if row["id"] in same else 0, of=max(1, len(same)),
                    app=self.app(hwnd), title=sight.title if sight else "", url=address(sight.url) if sight else "", hwnd=hwnd)

    def add(self, do, about, **more):
        d = dict(about, do=do, when=time.time(), **more)
        d["asks"] = self.risky(d)
        if d["of"] < 2 and not d["asks"]:
            d["side"] = []                      # the only one of its name, and harmless: "Inbox" may stand next to another number tomorrow
        self.steps.append(d)
        self.calm_until = time.time() + GRACE
        self.show(told(d))

    def show(self, text):
        self.host.push(t="teach", do="step", n=len(self.steps), text=text)

    @staticmethod
    def risky(d):
        """Will this need a yes? To tell him beforehand. When it runs, pilot.py decides again, and what is marked here asks in any case."""
        name = " ".join(d["path"]) if d["do"] == "menu" else d["name"]
        if d["do"] == "key":
            return d["keys"].endswith("delete") or d["keys"].endswith("enter") and not SEARCHY.search(name)
        return d["do"] in ("click", "menu") and bool(RISKY_LINK.search(name) if d["role"] == "Hyperlink" else STRONG.match(name) or FIRST.search(name) if d["role"] in LISTED | {"TabItem"} else
                                                     risky(name) or bool(effects.ends(name)))

    def press(self, x, y):
        hwnd = root_of(at_point(w.POINT(x, y)) or 0, 2)
        why = self.closed(hwnd) if hwnd else "nothing"
        self.leave()
        self.began = time.time()
        if why:
            return why != "nothing" and self.out("what you did in " + why)
        self.hwnd, box = hwnd, self.last_box
        row = self.under(x, y, hwnd)
        self.pressed(row, hwnd, box) if row else self.out("a press on something without a name")

    def pressed(self, row, hwnd, box=None):
        role, label = row["role"], row["label"]
        if role in BOXES or role in LISTED and box and box["row"]["role"] == "ComboBox":
            return                              # what the box says in the end is the step
        if role not in PRESSED:
            return self.out(f"a press on {short(label, 40)!r}, which does not say it is a button" if label else "a press on something without a name")
        if label in CAPTION and not row["web"]:
            return self.out("closing a window") if label in SHUT else None
        sight = self.snap.get(hwnd) or self.read(hwnd)
        if role == "TabItem" and sight and any(t["at"] == row["at"] for t in sight.tabs):
            return self.lead(hwnd)
        last = self.steps[-1] if self.steps else {}
        if role in LISTED and last.get("name") == one(label, 160) and time.time() - last["when"] < .6:
            return self.out("the second press of a double-click")
        was = next((r["selected"] for r in rows_in(sight) if r["id"] == row["id"]), None) if sight else None
        self.add("click", self.about(row, hwnd), on=None)
        if role == "CheckBox":                  # as it was before he pressed, and the other way round until it says so itself
            self.ticks.append((time.time() + 1.5, self.steps[-1], row, row["selected"] if was is None else was))

    def lead(self, hwnd):
        """He goes to another page by its tab or its address. Where to is known once it is there."""
        about = self.about(None, hwnd)
        self.steps.append(dict(about, do="go", when=time.time(), asks=False, url="", title="", **{"from": about["url"]}))
        self.show("Another page")

    def settle(self, last=False):
        """A box he ticked: is it on now? A slow app shows it a moment after the press."""
        for x in list(self.ticks):
            until, d, row, was = x
            try:
                d["on"] = row["el"].GetCurrentPropertyValue(page.TOGGLE) == 1
            except page.comtypes.COMError:
                d["on"] = was
            if last and d["on"] == was:
                d["on"] = not was
            if last or d["on"] != was or time.time() > until:
                self.ticks.remove(x)

    def key(self, keys):
        hwnd = self.front()
        if not hwnd or self.closed(hwnd):
            return
        row, b, plain = self.focused(hwnd), self.box, keys.split("+")[-1]
        if keys in ("enter", "space") and row and row["role"] in PRESSED - BOXES:
            self.leave()
            return self.pressed(row, hwnd)
        if keys == "shift+enter" or plain == "space" or plain == "delete" and row and row["role"] in BOXES or keys == "enter" and not b:
            return                              # a part of the text, or nothing this can repeat
        if keys == "enter" and page.BARS.search(b["row"]["el"].CurrentClassName or ""):
            self.box = None
            return self.lead(hwnd)
        if keys == "enter" and not b["secret"] and self.lines(b):       # a new line, or does this chat send with enter? The box tells in a moment
            b["enter"] = time.time(), b["now"]
            return
        self.leave()
        self.add("key", b["about"] if b else self.about(None, hwnd), keys=keys)

    def lines(self, b):
        """Can this box hold more than one line?"""
        row = b["row"]
        try:
            return row["plain"] or row["at"][3] - row["at"][1] > 60 * native.zoom(self.hwnd) or "multiline=true" in (row["el"].CurrentAriaProperties or "")
        except page.comtypes.COMError:
            return False

    # ---- what he typed: only what the box says ------------------------------
    def focused(self, hwnd):
        """The control that has the keyboard."""
        a = page.client()
        try:
            el = a.GetFocusedElementBuildCache(a.wanted)
            if not el or el.CachedControlType in (50032, 50033):            # Windows only names the window or the desktop
                el = a.ElementFromHandle(hwnd).FindFirstBuildCache(4, a.CreatePropertyCondition(page.FOCUS, True), a.wanted)
            if el and el.CachedControlType == 50030:
                return self.document(el, hwnd)
            return self.row(el, hwnd) if el else None
        except (page.comtypes.COMError, ValueError):
            return None

    def document(self, el, hwnd):
        """The text of Word, of a mail in Outlook or of the new Notepad. Typing there cannot be repeated yet, so once it has changed he is told that it is missing."""
        if page.modern(hwnd) or time.time() < self.again or el.CurrentFrameworkId == "Chrome":      # a page is one as well, and changes by itself
            return
        now, self.again = hash(page.written(el)), time.time() + .5
        if self.texts.setdefault(tuple(el.GetCachedPropertyValue(page.RUNTIME) or ()), now) != now:
            self.out("what changed in the text of a document")

    def follow(self):
        """Which box he is in, and what it says by now."""
        hwnd = self.front()
        if not hwnd or self.closed(hwnd):
            return
        row, b = self.focused(hwnd), self.box
        if not b or not row or row["id"] != b["row"]["id"]:
            self.leave()
            if row and row["role"] in BOXES and row["enabled"]:
                secret = row["is_password"] or bool(SECRET.search(f"{row['label']} {row['hint']}"))
                now = "" if secret else row["value"]
                row["value"] = ""
                self.box, self.hwnd = dict(row=row, secret=secret, was=now, now=now, enter=None, about=self.about(row, hwnd)), hwnd
            return
        now = "" if b["secret"] else row["value"]
        if b["enter"]:
            since, before = b["enter"]
            if before and not now:              # enter sent it
                b["now"], b["enter"] = before, None
                self.leave()
                return self.add("key", b["about"], keys="enter")
            if time.time() - since > 1.5 or len(now) > len(before) + 2:
                b["enter"] = None
        if time.time() < self.calm_until and b["was"] and whole(b["was"]) in whole(now):
            b["was"] = now                      # the page finished the word for him
        if now != b["now"]:
            b["now"], self.last = now, time.time()

    @staticmethod
    def picks(row):
        """A drop-down that takes no typing: what it says is one of the app's own words, not his."""
        try:
            return row["role"] == "ComboBox" and not row["el"].GetCurrentPattern(10014) and (row["web"] or row["el"].GetCurrentPropertyValue(page.READONLY) is not False)
        except page.comtypes.COMError:
            return False

    def leave(self):
        """He is done with a box. What it says is the step, unless nothing changed."""
        b, self.box, self.last_box = self.box, None, self.box
        if not b:
            return
        about, was, now = b["about"], b["was"], b["now"]
        if b["secret"] or CARD.fullmatch(now.strip()):
            if not any(d["do"] == "yours" and d["name"] == about["name"] for d in self.steps):
                self.add("yours", about)
            return
        if now == was or not now or page.BARS.search(about["auto"]) or not about["app"]:
            return
        more = len(was) > 60 and now.startswith(was)
        same = lambda d: d["do"] == "set" and all(d[k] == about[k] for k in ("name", "nth", "hwnd"))
        old = next((n for n in range(len(self.steps) - 1, -1, -1) if same(self.steps[n])), None)
        if old is not None and all(d["do"] == "set" for d in self.steps[old:]) and not self.steps[old]["add"]:      # he went back to it and put it right
            self.steps[old]["text"] = now
            return self.show(told(self.steps[old]))
        if len(was) > 200 and not more:
            return self.out(f"what you changed inside a longer text in {short(about['name'], 40) or 'a box'}")
        self.add("set", about, text=now[len(was):].strip() if more else now, add=more, empty=not was, pick=self.picks(b["row"]))

    def end(self):
        """No more watching, at once. Gives the steps."""
        self.on = False
        self.todo.put("end")
        for t in self.threads:
            t.join(4)
        for d in self.steps:                    # the page he went to last may only just have come up
            if d["do"] == "go" and not d["url"]:
                self.read(d["hwnd"])
        return joined([d for d in self.steps if d["do"] != "go" or d["url"]])


class Teach:
    DO, PAGE = {"teach"}, ("draw bar",)            # the bar's page has just begun, or found its way back after the PC slept
    SHORT = '''teach: {"do":"teach","act":"watch"} "watch me do this", "let me show you how": he does it, you learn it.'''
    PROMPT = '''{"do":"teach","act":"watch","name":"send the weekly report to Sam"}   "watch me do this", "let me show you how": he does it once and it becomes a routine. name: only if he said one. Then done, no expect'''

    def __init__(self, host):
        self.host, self.keys, self.lock = host, Keys, threading.RLock()
        self.watch = self.draft = self.fresh = self.armed = None         # what is going on; what has no name yet; the one saved last, for "the subject changes each time"; the step that is next
        self.line = ""
        self.hwnd, self.open_then, self.typed, self.filled, self.sights, self.still, self.last_press, self.at_step, self.rest = None, None, None, {}, {}, False, None, "", ()        # while a routine runs; open_then: the windows there were at its first step; filled: what it put in which box; rest: the steps still to come; last_press: which one, and how the window looked after it

    # ---- the host's side ---------------------------------------------------
    def quick(self, text, window=None):
        said = key(text)
        if self.draft and time.time() - self.draft["at"] > 300:
            self.draft = None                   # he had something else to do
        if self.armed and key(reflex.plain(self.armed[0])) == key(reflex.plain(text)):
            return dict(do="teach", act="step")
        if self.watch:
            for rule, act in ((DONE, "done"), (UNDO, "undo"), (DROP, "drop")):
                if rule.fullmatch(said):
                    return dict(do="teach", act=act)
            if self.watch.rows:
                return None
        elif (m := WATCH.fullmatch(said)) and (m[1] or m[2] or "").split()[-1:] not in [[x] for x in DANGLES]:
            return dict(do="teach", act="watch", name=m[1] or m[2] or "")
        if self.watch or self.draft or self.fresh and self.shown():
            if (m := NAMED.fullmatch(said)) and (self.watch or self.draft or re.match(r"(?:call|name) it ", said)):      # once it has a name, "name that song" is about something else, and "save it as budget" is about his file
                name = next(filter(None, m.groups()))
                return None if name in ("a day", "quits") or name.split()[-1] in DANGLES else dict(do="teach", act="name", name=name)
            if self.draft and DROP.fullmatch(said):
                return dict(do="teach", act="drop")
            if not self.watch and (m := LESS.fullmatch(said)) and (m[1] or m[2]) in COUNT:
                return dict(do="teach", act="less", step=m[1] or m[2])
            if not self.watch and (m := VARIES.fullmatch(said)) and self.field(what := next(filter(None, m.groups()))):
                return dict(do="teach", act="blank", what=what)
        return self.called(text)

    def called(self, text):
        """"Send the weekly report to Priya": a routine he showed, with the blank filled in."""
        habits = getattr(self.host, "habits", None) if self.armed is None else None
        shown = [(n, r) for n, r in habits.state["routines"].items() if r.get("order")] if habits else []
        if not shown or len(reflex.parts(text)) > 1:
            return None
        said, gap = re.sub(r"^(?:(?:start|run|do) )", "", key(text)), (r"\s+", r"\s*")          # "send it tomorrow" is not "send it to" and "morrow"
        for name, r in shown:
            m = re.fullmatch("(.+?)".join(gap[not x[:1].isspace()] + re.escape(key(x)) + gap[not x[-1:].isspace()] for x in name.split("...")), said)
            if m and all(len(x.split()) < 7 and x.split()[-1] not in DANGLES and not MORE & set(x.split()) for x in m.groups()):
                return dict(do="habit", act="run", name=name, **{"with": dict(zip(r["order"], m.groups()))})
        return None

    def around(self):
        if self.watch and self.watch.rows:
            return ""
        if self.watch:
            return f'He is showing you something by hand, {len(self.watch.steps)} steps so far. When he is finished: {{"do":"teach","act":"done"}}. To forget it: "act":"drop"'
        if self.draft:
            return "You asked what to call what he just showed you: " + "; ".join(self.lines(self.draft)) + '. When he says: {"do":"teach","act":"name","name":"his words"}'
        return ""

    def say(self, text):
        self.line = text
        self.host.say(text)

    def told(self, step):
        """The bar shows this last, so it is what was said, with the question in it."""
        return dict(watch="Watching you", drop="Forgot it", undo="Left that out", step=self.at_step).get(step.get("act")) or self.line

    def noted(self, request, result):
        """What he asked for in words while he showed the rest by hand is a step as well."""
        if self.watch and not getattr(self.host, "by_phone", False) and not self.watch.rows and (result or {}).get("status") == "done" and not any(s.get("do") in ("teach", "lesson") for s in result.get("steps") or []) and not sent.BOOK.here():
            self.watch.steps.append(dict(do="ask", text=one(request, 300), name="", role="", when=time.time(), asks=False, hwnd=None))
            self.watch.show(cap(request))

    def busy(self):
        return bool(self.watch)

    def clicked(self, d):
        """The bar says that he is watched for as long as he is, and not longer."""
        with self.lock:
            if self.watch:
                self.host.push(t="teach", do="on", text="Watching you", **(dict(end="you do the rest") if self.watch.rows else {}))
            else:
                self.host.push(t="teach", do="off", text="Stopped watching")

    def stop(self):
        """Nothing is watched any more. What he showed so far waits for a name."""
        self.armed = None
        if self.watch:
            threading.Thread(target=self.finish, args=(False,), daemon=True).start()

    def close(self):
        if self.watch:
            self.watch.on = False
            self.watch.todo.put("end")

    def serve(self, step, window=None):
        if getattr(self.host, "by_phone", False):         # what is kept here runs later as his own word
            raise Trouble("showing me something is done at the PC")
        do = dict(watch=self.begin, done=self.done, drop=self.drop, undo=self.undo, name=self.name, blank=self.blank, less=self.less, step=self.step).get(str(step.get("act")))
        if not do:
            raise Trouble(f"{step.get('act')!r} is not something I can do with what he shows me")
        do(step)

    # ---- showing -------------------------------------------------------------
    def begin(self, step):
        said = re.split(r" (?:user|assistant): ", self.host.said or "")[0]
        if not (HIMSELF.search(key(said)) or tongue.wants("lesson", said)):
            raise Trouble("he did not ask for this himself")
        if self.watch:
            raise Trouble("I am watching already")
        if "habits" not in self.host.addons:
            raise Trouble("routines are switched off in the setup, so I could not keep it")
        name = one(step.get("name"))
        if not name and (m := re.search(r"(?i)\b(?:do|show you how i do) (?:this|it)\W+(\w.*)$", said)):       # "Watch me do this. Send the report to Sam." came as two sentences
            name = m[1].strip(" .!")
        name = "" if foreign(name, said) or set(key(name).split()) <= FILLER else spelled(name, said)
        self.draft, self.watch = None, Watch(self.host, self.keys(), name)
        threading.Thread(target=self.mind, args=(self.watch,), daemon=True).start()
        self.host.push(t="teach", do="on", text="Watching you")
        self.say("Okay, I'm watching. Do it once, then say done.")

    def mind(self, watch):
        """Nobody is watched for longer than he meant."""
        while watch.on:
            time.sleep(1)
            if watch.on and (time.time() - watch.last > IDLE or time.time() - watch.start > MOST):
                self.finish(False)

    def end(self):
        with self.lock:
            watch, self.watch = self.watch, None
        steps = watch.end() if watch else []
        self.host.push(t="teach", do="off", text="Stopped watching")
        return watch, steps

    def finish(self, save=True):
        """The end of watching: the steps in plain words, and what is still missing."""
        watch, steps = self.end()
        if not watch:
            return
        if watch.rows:
            return self.say(self.host.rest.over(watch, steps))
        out = f" I left out {' and '.join(watch.left_out[:3])}: I cannot repeat that yet." if watch.left_out else ""
        self.host.log("teach", steps=len(steps), left_out=len(watch.left_out))
        if not steps:
            return self.say("I stopped watching. I saw nothing I could repeat." + out)
        self.draft = dict(steps=steps, blanks={}, order=[], out=out, at=time.time())
        if save and watch.name:
            try:
                return self.save(watch.name)
            except Trouble as e:                # what he showed is still there, it only needs another name
                return self.say(f"I stopped watching, but {e}. What should I call it?")
        self.say(f"I stopped watching. {self.summary(steps, {})}{out} What should I call it?")

    def done(self, step=None):
        if not self.watch:
            raise Trouble("I am not watching anything")
        self.finish()

    def drop(self, step=None):
        if self.watch:
            self.end()
        self.draft = None

    def undo(self, step=None):
        if not self.watch:
            raise Trouble("I am not watching anything")
        self.watch.leave()
        if not self.watch.steps:
            raise Trouble("there is no step yet")
        self.watch.show("Left out: " + told(self.watch.steps.pop()))

    @staticmethod
    def lines(r):
        return [told(d, r["blanks"]) for d in r["steps"]]

    def summary(self, steps, blanks):
        lines = self.lines(dict(steps=steps, blanks=blanks))
        return f"{len(lines)} step{'s' * (len(lines) != 1)}: " + ". ".join(lines[:7]) + (f", and {len(lines) - 7} more." if len(lines) > 7 else ".")

    # ---- its name and its blanks ---------------------------------------------
    def shown(self):
        """The routine he showed last, the way a draft looks. For five minutes: later "the last step" means something else."""
        r = self.host.habits.state["routines"].get(self.fresh[0]) if self.fresh and time.time() - self.fresh[1] < 300 else None
        return r and r.get("taught") and dict(r, steps=[r["taught"].get(x) or dict(do="ask", text=x, name="", role="", asks=False) for x in r["steps"]], out="")

    def field(self, what):
        """The box he means by "the subject", or by what he typed there."""
        r, want = self.draft or self.shown(), key(what)
        sets = [d for d in r["steps"] if d["do"] == "set"] if r and want else []
        for fits in (lambda d: want in (key(d["name"]), d["as"], key(d["text"])), lambda d: re.search(rf"\b{re.escape(want)}\b", key(d["name"]))):
            if hits := [d for d in sets if fits(d)]:
                return hits[0]

    def name(self, step):
        name = one(step.get("name"))
        if foreign(name, self.host.said or ""):
            raise Trouble("that is not a name he said")
        name = spelled(name, self.host.said or "")
        if self.watch:
            self.watch.name = name
            return self.finish()
        self.save(name)

    def save(self, name):
        """Into habits, under his name for it. "Send the weekly report to Sam" becomes "send the weekly report to ..."."""
        r = self.draft or self.shown()
        if not r:
            raise Trouble("there is nothing to give a name to")
        name, blanks, order = blanked(name, r["steps"], dict(r["blanks"]))
        self.store(name, dict(r, blanks=blanks, order=order))

    def store(self, name, r):
        habits, taught, lines, old = self.host.habits, {}, [], None if self.draft else self.fresh[0]
        for d in r["steps"]:
            line = told(d, r["blanks"])
            if d["do"] != "ask":
                while line in taught and taught[line] is not d:
                    line += " again"
                taught[line] = {k: v for k, v in d.items() if k not in ("hwnd", "when", "from")}
            lines.append(line)
        if key(name) != key(old or ""):
            habits.replaces(name, lines)
        habits.store(name, lines, 10, dict(taught=taught, blanks=r["blanks"], order=r["order"]), old)
        name = habits.names[key(name)]
        self.draft, self.fresh = None, (name, time.time())
        rest = [b for b in r["blanks"] if b not in r["order"]]
        self.say(f"Saved. {self.summary(r['steps'], r['blanks'])}{r['out']} Next time say {name.replace('...', 'somebody else' if r['order'] == ['to'] else 'something else')}." +
                      (f" I will need {' and '.join(rest)} for it." if rest else ""))

    def blank(self, step):
        r, d = self.draft or self.shown(), self.field(step.get("what"))
        if not d:
            raise Trouble("I could not tell which part you mean")
        r["blanks"] = {**r["blanks"], d["as"]: d["text"]}
        if self.draft:
            return self.say(f"Okay, {d['as']} is a blank. What should I call it?")
        self.store(self.fresh[0], r)

    def less(self, step):
        r, n = self.draft or self.shown(), COUNT.get(str(step.get("step")), 99)
        if not r or n >= len(r["steps"]) or len(r["steps"]) < 2:
            raise Trouble("there is no such step to leave out")
        b, left = r["steps"].pop(n).get("as"), r["blanks"]
        if b in left and b not in r["order"] and all(told(d, {b: left[b]}) == told(d) for d in r["steps"]):       # its blank goes with it, or the routine asks for something it has no use for, and does not start
            r["blanks"] = {k: v for k, v in left.items() if k != b}
        if self.draft:
            return self.say(self.summary(r["steps"], r["blanks"]) + " What should I call it?")
        self.store(self.fresh[0], r)

    # ---- doing it again --------------------------------------------------------
    def ready(self, name, r, given, said=None):
        """The steps with this time's words in them, as (request, step). habits.py asks for them before a routine starts. said: his sentence, if it was an earlier one."""
        blanks, sets = r["blanks"], [d["as"] for d in r["taught"].values() if d["do"] == "set"]
        if not isinstance(given, dict):
            one_way = list(blanks) or sets
            given = {one_way[0]: given} if given and len(one_way) == 1 else {}
        given = {key(k): spelled(one(v, 2000), (self.host.said if said is None else said) or "") for k, v in given.items() if v}
        if missing := [b for b in blanks if b not in given]:
            raise Trouble(f"{name} needs to know: {', '.join(missing)}")
        if wrong := [k for k in given if k not in blanks and k not in sets]:
            raise Trouble(f"{name} has no blank called {wrong[0]!r}; there are: {', '.join(dict.fromkeys([*blanks, *sets]))}")
        self.hwnd, self.open_then, self.typed, self.filled, self.sights, self.still, self.last_press, out = None, None, None, {}, {}, False, None, []
        for line in r["steps"]:
            d = r["taught"].get(line)
            if d:
                d, had = dict(d), d["name"]
                d["name"] = swap(had, blanks, given)
                if (whose := [swap(x, blanks, given) for x in d["side"]]) != d["side"]:
                    d["side"], d["other"] = whose, True
                if d.get("own") and (who := [b for b in blanks if swap(d["own"][0], {b: blanks[b]}, {b: "\0"}) != d["own"][0]]):
                    d["own"], d["whose"] = [(flat if d["own"][1] == "flat" else whole)(given[who[0]]), d["own"][1]], True
                if d["do"] == "set":
                    d["text"] = given[d["as"]] if d["as"] in given else swap(d["text"], blanks, given)
                if d["do"] == "click" and d["role"] in LISTED | {"Hyperlink"} and (who := [b for b in blanks if swap(had, {b: blanks[b]}, {b: "\0"}) != had]):
                    d["slot"], d["was"], d["name"] = True, d["name"], given[who[0]]     # "Sam Lee, online" was picked for Sam. What stands behind Priya is not known, and Sam may be offline today
            out.append((calm(told(d, asks=False)) if d else swap(line, blanks, given), d))
        return out

    def step(self, _=None):
        """One step of a routine he showed."""
        (self.at_step, d), self.armed = self.armed or ("", None), None
        if not d:
            raise Trouble("there is no step to do")
        L = self.host.terppilot
        L.check()
        L.typed = self.typed                    # so that the question before "Send" can say what goes out
        try:
            dict(set=self.fill, click=self.click, key=self.chord, menu=self.menu, go=self.open, yours=self.yours)[d["do"]](L, d)
        except PermissionError:
            raise Trouble("you did not say yes")
        self.typed = L.typed

    def looks(self, d):
        """The windows this can be in, each as it is now: the one the last step was in first, then others of the same app or site: the one he looks at, the one he showed it in, the rest."""
        front, called = getattr(self.host.desktop, "front", None), lambda title: page.tab_name(title).strip("* ")      # Notepad puts a * before what is not saved yet
        for x in sorted(self.host.desktop.windows(), key=lambda x: (x["window_id"] != self.hwnd, x["window_id"] != front, called(x["title"]) != called(d["title"]))):
            web = bool(d["url"]) and x["app_name"].casefold() in desktop.BROWSERS
            if x["minimized"] or not web and x["app_name"].casefold() != d["app"].casefold():
                continue
            try:
                sight = self.see(x["window_id"], x["app_name"])
            except Exception:                   # it closed, or cannot be read right now
                continue
            if not web or urlsplit(sight.url).netloc == urlsplit(d["url"]).netloc:
                yield sight

    def see(self, hwnd, app=""):
        """The first look waits for a page that is still coming up. After that place() looks again by itself, and a page scrolled to an empty part is not waited for."""
        if hwnd in self.sights:
            return self.sights[hwnd].once()
        self.sights[hwnd] = sight = Sight(self.host.hands, hwnd, app)
        return sight.read()

    def place(self, d, wait=6):
        """The control and its window, as soon as it is there. A page may still be coming up, or the control may be further down."""
        L, start, brought = self.host.terppilot, time.perf_counter(), False
        while True:
            L.check()
            there, why = None, None
            for sight in self.looks(d):
                there = there or sight
                if self.elsewhere(d, sight, time.perf_counter() - start):
                    continue
                try:
                    row = find(d, rows_in(sight))
                except Trouble as e:
                    row, why = None, why or e
                if row:
                    if self.open_then is None:
                        self.open_then = {x["window_id"] for x in self.host.desktop.windows()}
                    self.hwnd, L.window = sight.at["window_id"], sight
                    return sight, row
            gone = time.perf_counter() - start
            if not there and not brought:
                if found := self.alike(d):
                    return found
                self.bring(d)
                brought, start = True, time.perf_counter()
                continue
            if gone > (2 if why else wait):
                raise why or Trouble(f"I cannot find {short(d['name'], 60) or 'the control'} in {short(there.title, 60) if there else 'any window'}. It may be called something else now")
            if there and there.doc and gone > .3 and not why:
                self.further(d, there)
            time.sleep(.12)

    def elsewhere(self, d, sight, gone):
        """A second window of the same app that was open before, while the one the last step was in is still there and may only be slow: the "Send" in it belongs to another letter.
        It is taken later, and for what needs a yes only if it is called what the one he showed it in was called."""
        i = sight.at["window_id"]
        if i == self.hwnd or i not in (self.open_then or ()) or not any(x["window_id"] == self.hwnd and not x["minimized"] for x in self.host.desktop.windows()):
            return False
        return gone < 2 or d["asks"] and page.tab_name(sight.title).strip("* ") != page.tab_name(d["title"]).strip("* ")

    def alike(self, d):
        """The same form on another site or in another app, in front of him: it has to have this very control, with the same things around it."""
        now = self.host.desktop.current()
        if self.hwnd or now is None or bool(d["url"]) != page.modern(now.at["window_id"]):
            return None
        sight = self.see(now.at["window_id"], now.app)
        rows = rows_in(sight)
        try:
            row = find(d, rows)
        except Trouble:
            return None
        if row and d["name"] and whole(row["label"]) == whole(d["name"]) and set(near(row, rows)) & set(d["near"]):
            self.hwnd, self.host.terppilot.window = sight.at["window_id"], sight
            for x in self.rest:                 # and the steps after it are for this place, too
                if x and (x["app"], urlsplit(x["url"]).netloc) == (d["app"], urlsplit(d["url"]).netloc):
                    x["app"], x["url"] = now.app, address(sight.url)
            return sight, row

    @staticmethod
    def further(d, sight):
        """Scrolled out of sight. The page still knows it, and can bring it up."""
        a = page.client()
        try:
            row = find(d, page.tidy(page.rows_of(sight.doc.FindAllBuildCache(4, a.kinds, a.wanted), sight.known_page, True)))
            if row:
                sight.point(row)
        except Exception:                       # then it is looked for again, and he is told if it stays away
            pass

    def bring(self, d):
        """Nothing like it is open: the site or the app it was shown in."""
        L, desk = self.host.terppilot, self.host.desktop
        if not d["url"]:
            tail = re.split(r" [-\u2013|] ", d["title"])[-1]
            return desk.open(tail if desk.has(tail) else re.sub(r"(?i)\.exe$", "", d["app"]))
        for x in desk.windows():
            for t in page.tabs(x["window_id"]) if x["app_name"].casefold() in desktop.BROWSERS else ():
                if t["label"] and t["label"] == page.tab_name(d["title"]):
                    return desk.tab(desk.numbers[x["window_id"]], t["id"])
        new = L.carries(d["url"], self.host.said or "")
        if new and not L.approve(f'Open {urlsplit(d["url"]).hostname} with "{" ".join(new)[:200]}" in the address', []):
            raise PermissionError
        return desk.go(d["url"], True, desk.current())

    def classic(self, sight):
        """A classic app's window as the hands know it. A page needs no other view of itself."""
        if page.modern(sight.at["window_id"]):
            return sight
        x = next((x for x in self.host.desktop.windows() if x["window_id"] == sight.at["window_id"]), None)
        if not x:
            raise Trouble("that window is closed")
        self.host.terppilot.window = window = self.host.desktop.at(x)
        window.read()
        return window

    def reach(self, sight, row):
        """The window, and the number the hands know this control by: they count the controls of a classic app differently."""
        window = self.classic(sight)
        if window is sight:
            return sight, row["id"]
        middle = lambda f: (f["x"] + f["w"] / 2, f["y"] + f["h"] / 2)
        mine = ((row["at"][0] + row["at"][2]) / 2, (row["at"][1] + row["at"][3]) / 2)
        hits = [i for i, e in window.rows.items() if e["role"] == row["role"] and e.get("frame") and all(abs(a - b) < 5 for a, b in zip(middle(e["frame"]), mine))]
        if len(hits) != 1 or wording(window.rows[hits[0]])[1].strip() != wording(row)[1].strip():
            raise Trouble(f"{short(row['label'], 60)!r} moved just now")
        return window, hits[0]

    def act(self, L, d, step, window):
        """Through the gate. What was marked as needing a yes when he showed it gets one, even if the button has a harmless name today."""
        if d["asks"]:
            step = dict(step, careful=told(d, asks=False))
        before, moved = self.mark(window), False
        L.act(step, window)
        end = time.perf_counter() + .9          # the next step must not press the old page
        while not moved and time.perf_counter() < end:
            L.check()
            time.sleep(.05)
            moved = self.mark(window) != before
        self.still = not moved

    def mark(self, window):
        try:
            sight = self.sights[window.at["window_id"]].once()
            return sight.url, sight.title, [(r["role"], r["label"], r["value"], r["selected"], r["enabled"]) for r in rows_in(sight)[:300]]
        except Exception:                       # it closed, or it is changing: something happened
            return None

    def fill(self, L, d):
        sight, row = self.place(d)
        now, text = row["value"], d["text"]
        self.filled[short(row["label"], 30) or d["as"]] = text
        if whole(now) == whole(text) and not d["add"]:
            L.typed = row["label"], text
            return
        if not d["add"] and len(now) > (60 if d["empty"] else 200) and not self.host.approve(f"Replace what is in {short(row['label'], 60) or 'this box'}", now):
            raise PermissionError               # it was empty when he showed it, or held no more than 200 characters, see leave(). This may be something he has not sent yet
        window, i = self.reach(sight, row)
        if window is sight:                     # a page's box is read back by the one who types into it
            self.act(L, d, dict(do="set", id=i, value=text, **(dict(add=True) if d["add"] else {})), window)
        else:
            if row["role"] == "ComboBox" and i in window.options and whole(text) not in map(whole, window.options[i]):
                raise Trouble(f"{short(text, 40)!r} is not one of the choices in {row['label']}")
            self.act(L, d, dict(do="set", id=i, value=now + "\r\n" + text if d["add"] and now else text), window)
            end = time.perf_counter() + .8
            while whole(text) not in whole(back := sight.value_of(row)):
                if time.perf_counter() > end:
                    raise Trouble(f"{short(row['label'], 40)} says {short(back, 60)!r} instead")
                time.sleep(.05)
        self.still = False

    def click(self, L, d):
        sight, row = self.place(d)
        if d["on"] is not None and row["selected"] == d["on"]:
            return                              # it is that way already
        what, last = (sight.at["window_id"], row["role"], whole(row["label"])), self.last_press
        if self.still and last and last[0] == what:       # "Next" and "Next" again: nothing has changed since the first one, so this may be the old page still
            end = time.perf_counter() + 4
            while not (moved := self.mark(sight) != last[1]) and time.perf_counter() < end:
                L.check()
                time.sleep(.1)
            if moved:
                sight, row = self.place(d)
            elif d["asks"]:
                raise Trouble(f"nothing changed after I pressed {short(row['label'], 60) or 'it'}, so I did not press it a second time")
        window, i = self.reach(sight, row)
        if len(self.filled) > 1:                # before Send he hears who it goes to as well, not only the last box
            L.typed = (L.typed or ("",))[0], "; ".join(f"{k}: {v}" for k, v in self.filled.items())
        self.last_press = None
        self.act(L, d, dict(do="click", id=i), window)
        if self.still:
            self.last_press = what, self.mark(sight)
        if d["on"] is not None and next((r["selected"] for r in rows_in(sight.once()) if r["id"] == row["id"]), d["on"]) != d["on"]:
            raise Trouble(f"{short(row['label'], 60)} did not change")

    def chord(self, L, d):
        if d["role"]:
            sight, row = self.place(d)
            window, i = self.reach(sight, row)
            if not row["focused"]:
                L.act(dict(do="click", id=i), window)
                time.sleep(.08)
        else:
            sight = next(iter(self.looks(d)), None)
            if not sight:
                raise Trouble("the window for it is not open")
            L.window = window = self.classic(sight)
        self.act(L, d, dict(do="key", keys=d["keys"]), window)

    def menu(self, L, d):
        sight, _ = self.place(d)                # the first word of the menu
        self.act(L, d, dict(do="menu", path=d["path"]), self.classic(sight))

    def open(self, L, d):
        there = next((sight.at["window_id"] for sight in self.looks(d) if address(sight.url) == d["url"]), None)
        if not there:
            self.bring(d)
        self.hwnd = there or getattr(self.host.desktop, "front", None)

    def yours(self, L, d):
        """A password or a card number. It was never kept, so he puts it in himself, and only his yes goes on."""
        try:
            self.place(d, 1.5)
        except Trouble:
            return                              # signed in already
        if not self.host.approve(f"{cap(short(d['name'], 40) or 'That box')} is yours to fill in. Then I go on"):
            raise PermissionError


def joined(steps):
    """Menus as one step, and a name for every box."""
    out, names, apart = [], set(), False        # apart: the menu that is open is a window of its own
    for d in map(dict, steps):
        if d["do"] == "click" and d["role"] == "MenuItem" and not page.modern(d["hwnd"]):
            if out and out[-1]["do"] == "menu" and out[-1]["app"] == d["app"] and not (apart and out[-1]["hwnd"] == d["hwnd"]):       # else he is back in the menu bar, for the next choice
                out[-1]["path"].append(d["name"])
                out[-1]["asks"] = Watch.risky(out[-1])
                apart = apart or out[-1]["hwnd"] != d["hwnd"]
                continue
            d.update(do="menu", path=[d["name"]])
            apart = False
        if d["do"] == "set":
            d["as"] = name = " ".join(key(d["name"] or (d["near"] or ["text"])[0]).split()[:3]) or "text"
            again = 2
            while d["as"] in names:
                d["as"], again = f"{name} {again}", again + 1
            names.add(d["as"])
        out.append(d)
    return [d for d in out if d["do"] != "menu" or len(d["path"]) > 1]


def blanked(name, steps, blanks):
    """What in his name for it is a blank: "to Sam", when Sam is what he typed or picked. Or "to someone", when he says so himself."""
    said = name.split()
    bare, whose = [key(x) for x in said], [None] * len(said)       # whose: the blank each "..." of the name stands for. called() fills them in the order of the name, and he may have filled in To before Subject
    boxes = {d["as"] for d in steps if d["do"] == "set"}
    for d in steps:
        picked = d["do"] == "click" and d["role"] in LISTED | {"Hyperlink"}
        want = key(d["text"] if d["do"] == "set" else d["name"] if picked else "").split()
        for i in range(1, len(bare)):
            n = next((n for n in range(min(len(want), len(bare) - i, 6), 0, -1) if bare[i:i + n] == want[:n] and (n == len(want) or picked and i + n == len(bare))), 0)     # "message Sam", and he picks "Sam Lee, online"
            if n and bare[i - 1] in LEADS:
                his = " ".join(said[i:i + n]).strip(".,!?\"'")
                b = d.get("as") or next(x for k in range(1, 99) for x in [f"name {k}" if k > 1 else "name"] if x not in boxes and key(blanks.get(x, his)) == key(his))      # "from Inbox to Archive": two that he picked are two blanks
                blanks[b] = his
                said[i:i + n], bare[i:i + n], whose[i:i + n] = ["..."], ["..."], [b]
                break
    sets = [d for d in steps if d["do"] == "set" and d["as"] not in blanks]
    if len(bare) > 1 and bare[-1] in OPEN_END and sets:
        d = next((d for d in sets if d["as"].split()[0] == bare[-2]), sets[0])
        blanks[d["as"]], said[-1], whose[-1] = d["text"], "...", d["as"]
    return " ".join(said), blanks, [b for b in whose if b]
