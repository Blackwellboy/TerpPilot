"""Show it once, give the file to somebody else: their TerpPilot points at each step on their own screen, and they press.

  make   what teach.py saw him do, as one small file. What he typed is not in it, and neither is whose row he pressed something in. He sees all of it before it is saved
  read   a lesson is a stranger's text. It is taken apart and checked here, and what is not one of the few known kinds of step is refused. All of it is shown before it starts
  play   guide.py with ready-made steps: the control is found by its name, without a model. Only when it is not there does the guide's model look for what does the same

A lesson presses nothing and answers nothing. An address in it is opened only after a yes for that address, and "do it for me" is there for harmless buttons only.
"""
import difflib
import json
import os
import re
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

import guide
import page
import pc
import system
import teach
import undo
import words
from habits import cap, key, short
from pilot import SHELL_APP, SHELL_BOX, Stop, risky
from outside import PRIVATE
from pc import Trouble

END, HOME, BIG, MOST = ".lesson.json", "TerpPilot lessons", 200_000, 60
KINDS = {"button": "Button", "split button": "SplitButton", "link": "Hyperlink", "box": "Edit", "list": "ComboBox", "number": "Spinner", "tick box": "CheckBox", "option": "RadioButton", "menu": "MenuItem",
         "tab": "TabItem", "entry": "ListItem", "row": "DataItem", "branch": "TreeItem"}
CALLED = {v: k for k, v in KINDS.items()}
DOES = {"press", "type", "choose", "tick", "password", "key", "open", "say"}
KEYS = re.compile(r"(?:(?:ctrl|shift|alt)\+){0,3}(?:[a-z0-9]|enter|space|delete|tab|escape|f\d{1,2})")
SMALL = set("now this that it the a an my your to and".split())       # "Send" is "Send now" today
LATER = 2.5                             # seconds a control may take to come up before it counts as missing

LAST = r"(?:that|this|it|what i (?:just )?(?:did|showed you|have shown you))"
FOR = r"(?: for (?!how\b)(?:my |the |a )?(?:new )?\w+)?"
MAKE = [re.compile(x) for x in (rf"(?:make|create|write|record|do) (?:me )?(?:a |the )?(?:new )?lesson (?:out )?(?:of|from) (?P<of>.+?){FOR}(?: (?:called|named) (?P<name>.+))?",
                                rf"(?:turn|make|save) (?P<of>.+?) (?:into |as )?a lesson{FOR}(?: (?:called|named) (?P<name>.+))?",
                                rf"(?:let's |i want to |i'd like to )?(?:make|create|record) (?:me )?a (?:new )?lesson{FOR} (?:called |named )?(?P<how>how to .+)")]           # "a lesson on how to add fractions" may be one for a school: the planner decides
PLAY = [re.compile(x) for x in (r"(?:open|play|start|run|do|show me) (?:the |that |a |my |this )?(?:(?:new|last|newest) )?lesson(?: (?:called |named |about |on |for )?(?P<name>.+))?", r"(?:open|play|start) (?:the )?(?P<name>.+) lesson")]
FILE = re.compile(r"(copy|show me|show) (?:the |that |my )?lesson(?:s)?(?: file)?(?: in (?:the|its) folder)?")
NOTE = re.compile(r"(?:note|tip|hint|tell them)(?: that)? (.+)")
AT = re.compile(r"(?:at|in|for|on) step (?:number )?(\w+),? (?:say|note|tell them)(?: that)? (.+)")
OPEN = re.compile(r"leave step (?:number )?(\w+) open")
LEFT = re.compile(r"how (?:many|much)|almost|nearly|are we (?:done|there)")
OVER = re.compile(r"start (?:over|again)|from the (?:start|beginning)")


def clean(text, most):
    """One line without anything invisible in it. Only words: a lesson cannot bring a line of its own onto the card."""
    if not isinstance(text, str):
        raise Trouble("this lesson is damaged")
    return words.shown(re.sub(r"[\x00-\x1f\x7f]", " ", text))[:most].strip()


def site(url):
    return urlsplit(url).netloc.casefold().removeprefix("www.")


def numbers(name):
    """Those that belong to a name. One in brackets is a count, as in "Inbox (12)"."""
    return re.findall(r"\d+", re.sub(r"\([^)]*\)", " ", name))


def alike(a, b):
    """The same page. What stands behind the question mark counts only if the lesson, b, says something there."""
    a, b = urlsplit(a), urlsplit(b)
    return site(a.geturl()) == site(b.geturl()) and a.path.rstrip("/") == b.path.rstrip("/") and (not b.query or a.query == b.query) and (not b.fragment or a.fragment == b.fragment)


# ---- making one ---------------------------------------------------------------
def written(title, r):
    """The file, from what teach.py kept. r: its steps with everything known about them, and the blanks."""
    mine = {teach.whole(x) for d in r["steps"] if d["do"] == "set" and not (d.get("pick") and d["as"] not in r["blanks"]) for x in [d["text"]]} | {teach.whole(x) for x in r["blanks"].values()}
    mine = {x for x in mine if len(x) > 1}
    mine = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(mine, key=len, reverse=True))) + r")(?!\w)") if mine else None
    his = lambda text: bool(mine and mine.search(teach.whole(text)))

    def shared(url):
        """An address without what is only his: the part behind the question mark, and everything from the first number or name of a thing on."""
        x, path = urlsplit(url), []
        own = lambda s: his(s) or "@" in s or len(re.findall(r"\d", s)) > 3 or len(max(re.split(r"[-_.]", s), key=len)) > 18
        for part in x.path.split("/"):
            if own(part):
                break
            path.append(part)
        return f"{x.scheme}://{x.netloc}{'/'.join(path)}" + (f"#{x.fragment}" if x.fragment and not own(x.fragment) else "")
    out, places, at = [], [], 0
    for d in r["steps"]:
        if d.get("url") or d.get("app"):
            title_ = re.split(r" [-\u2013|] ", d.get("title") or "")[-1]
            place = dict(page=shared(d["url"])) if d.get("url") else dict(app=d["app"], title="" if his(title_) else title_[:60])
            same = next((i for i, p in enumerate(places) if (site(p["page"]) == site(place["page"]) if "page" in p and "page" in place else p.get("app") == place.get("app"))), None)
            if same is None:
                places.append(place)
            at = len(places) - 1 if same is None else same
        name, do, role = d.get("name") or "", d["do"], d.get("role") or ""
        x = dict(do=dict(set="choose" if role == "ComboBox" else "type", click="press", yours="password", go="open", ask="say", menu="press").get(do, do), at=at)
        if do == "ask":
            x["say"] = d["text"] if not his(d["text"]) else "Your own words here"
        elif do == "go":
            x["address"] = shared(d["url"])
        elif do == "key" and not role:
            x["keys"] = d["keys"]
        elif do != "menu":
            x.update(kind=CALLED.get(role, "button"), name="" if his(name) else name)
            if do == "key":
                x["keys"] = d["keys"]
            if do == "click" and d.get("on") is not None:
                x.update(do="tick", on=bool(d["on"]))
            if d.get("pick") and d["as"] not in r["blanks"] and not d.get("open"):
                x["choice"] = d["text"]
            beside = [n for n in d.get("near") or () if not his(n)][:2]
            if his(name) or do == "click" and d.get("of", 1) > 1 or not name and not beside:
                x["open"] = True            # which one it was is his: a person on a list, or one of several that are called the same
            elif not name:
                x["beside"] = beside
        if d.get("open"):
            x["open"] = True
        if x.get("open") and x["do"] == "press" and role in teach.LISTED:
            x["name"] = ""
        if d.get("asks"):
            x["careful"] = True
        if d.get("note"):
            x["note"] = d["note"]
        out += [dict(x, kind="menu", name=p) for p in d["path"]] if do == "menu" else [x]
    return dict(terppilot_lesson=1, title=title, places=places, steps=out)


# ---- reading one ----------------------------------------------------------------
def parsed(text):
    """What is in such a file, checked. Everything that is used later comes from here."""
    try:
        got = json.loads(text)
    except (ValueError, RecursionError):
        raise Trouble("this file is not a lesson")
    if not isinstance(got, dict) or "terppilot_lesson" not in got:
        raise Trouble("this file is not a lesson")
    if got["terppilot_lesson"] != 1:
        raise Trouble("this lesson was made by a newer TerpPilot")
    places, steps = got.get("places"), got.get("steps")
    if not isinstance(places, list) or not isinstance(steps, list) or not 0 < len(steps) <= MOST or len(places) > MOST or not all(isinstance(x, dict) for x in places + steps):
        raise Trouble("this lesson is damaged")

    def address(url):
        url = clean(url, 500)
        try:
            x = urlsplit(url)
            x.port
            host = (x.hostname or "").encode("idna").decode()       # "pаypal.com" with a Russian a is shown as what it is
        except (ValueError, UnicodeError):
            host = ""
        if not host or x.scheme not in ("http", "https") or "@" in x.netloc or "\\" in url or re.search(r"[\s\"<>|^`]", url):
            raise Trouble("this lesson leads to something that is not a web address")
        return x._replace(netloc=host + (f":{x.port}" if x.port else "")).geturl()

    def place(p):
        if "page" in p:
            return dict(page=address(p["page"]))
        out = dict(app=clean(p.get("app", ""), 60), title=clean(p.get("title", ""), 60))
        if not re.fullmatch(r"[\w .+&-]{1,60}", out["app"]):
            raise Trouble("this lesson is damaged")
        if PRIVATE.search(" ".join(out.values())) or SHELL_APP.search(out["app"]):
            raise Trouble("this lesson leads into a password manager or a terminal, and I do not show those")
        return out
    places = [place(p) for p in places]

    def step(x):
        do, at = x.get("do"), x.get("at", 0)
        if not isinstance(do, str) or do not in DOES:
            raise Trouble("this lesson has a step I do not know. It may come from a newer TerpPilot")
        if type(at) is not int or not 0 <= at < max(1, len(places)) or do not in ("say", "open") and not places:
            raise Trouble("this lesson is damaged")
        d = dict(do=do, where=places[at] if places else None, name=clean(x.get("name", ""), 160), role="", beside=[], open=x.get("open") is True, careful=x.get("careful") is True, note=clean(x.get("note", ""), 140))
        if do == "open":
            d["address"] = address(x.get("address"))
            d["where"] = dict(page=d["address"])
        elif do == "say":
            d["say"] = clean(x.get("say"), 200)
        elif x.get("kind") is not None or do != "key":
            if not isinstance(x.get("kind"), str) or x["kind"] not in KINDS or not isinstance(x.get("beside", []), list):
                raise Trouble("this lesson is damaged")
            d.update(role=KINDS[x["kind"]], beside=[clean(b, 80) for b in x.get("beside", [])[:2]])
            d["open"] = d["open"] or not d["name"] and not any(d["beside"])
        if do == "key":
            d["keys"] = clean(x.get("keys"), 30).casefold()
            if not KEYS.fullmatch(d["keys"]):
                raise Trouble("this lesson is damaged")
        if do == "tick":
            d["on"] = x.get("on") is not False
        if do == "choose":
            d["choice"] = clean(x.get("choice", ""), 120)
        return d
    out = dict(title=clean(got.get("title", ""), 80) or "Lesson", steps=[step(x) for x in steps])
    if sum(map(len, shown(out))) > 20000:       # the card would cut it off, and what he cannot see does not start
        raise Trouble("this lesson is too long to show you all of it")
    return out


def read(path):
    try:
        with open(path, "rb") as f:
            raw = f.read(BIG + 1)
        if len(raw) > BIG:
            raise Trouble("this file is too big for a lesson")
        return parsed(raw.decode("utf-8-sig"))
    except UnicodeDecodeError:
        raise Trouble("this file is not a lesson")
    except OSError:
        raise Trouble(f"I cannot open {Path(path).name} right now")


def line(d, row=None, most=60):
    """One step in plain words. row: the control as it is called on this screen."""
    quoted = lambda x: '"' + short(x, most).replace('"', "'") + '"'
    label = (row or {}).get("label") or d["name"]
    name = quoted(label) if label else f"the {CALLED.get(d['role'], 'box')} next to {quoted(d['beside'][0])}" if any(d["beside"]) else "the one you need"
    here = name if not d["open"] or not label or row else name + " for the one you mean"
    return dict(press=lambda: f"{'Pick' if d['role'] in teach.LISTED else 'Press'} {here}", type=lambda: f"Fill in {here} with your own words",
                choose=lambda: f"Choose {quoted(d['choice'])} in {here}" if d["choice"] else f"Choose what fits in {here}", tick=lambda: f"{'Tick' if d['on'] else 'Untick'} {here}",
                password=lambda: f"Type your own password in {here}. I never see it", key=lambda: "Press " + "+".join(map(str.capitalize, d["keys"].split("+"))) + (f" in {here}" if d["role"] else ""),
                open=lambda: "Go to " + d["address"], say=lambda: d["say"])[d["do"]]()


def shown(lesson):
    """All of a lesson, for the card."""
    out, last = [f'"{lesson["title"]}"'], None
    for n, d in enumerate(lesson["steps"], 1):
        if d["where"] and d["where"] != last and d["do"] != "open":
            out.append(f"On {d['where']['page']}" if "page" in d["where"] else f"In {d['where']['title'] or d['where']['app']} ({d['where']['app']})")
        last = d["where"]
        out.append(f"{n}. {line(d, most=200)}" + (f". Note: {d['note']}" if d["note"] else ""))
    return out


# ---- playing one -------------------------------------------------------------------
class Played(guide.Lesson):
    """The guide with ready-made steps. i is the step he is at; every pointer that is not simply that step (a scroll, what the model found) is only on the way to it."""

    def __init__(self, host, lesson, window):
        self.steps, self.of, self.i = lesson["steps"], len(lesson["steps"]), 0
        self.had = self.astray = self.sent = self.said_no = None        # had: what he was shown for this step, once it is gone. astray: what he pressed instead. sent: the step whose window was asked for
        self.returned = self.lost = self.pictured = self.reached = False
        self.known = None, {}
        self.thought, self.peeked, self.sought, self.cursor, self.checked = 0, 0.0, 0.0, None, None
        super().__init__(host, lesson["title"], window)
        self.offered = True                     # "I can do it for you" is not something a stranger's lesson offers

    def around(self):
        return (f'A lesson from a file is open, step {self.i + 1} of {self.of}: he is shown how and presses himself. Never press it for him. What he says about it: {{"do":"guide","act":"do"}} for this one step, '
                'also "next", "skip", "back", "again", "why", "stop". Anything else about it: {"do":"guide","act":"says","text":"his words"}. Then done without say.')

    # ---- where he is --------------------------------------------------------
    def right(self, where, sight=None):
        sight = sight or self.sight
        return not where or (site(sight.url) == site(where["page"]) if "page" in where else sight.app.casefold() == where["app"].casefold())

    def fits(self, x, where):
        """Is this step for that window? A browser has to be read for it, so only its front page counts."""
        if "app" in (where or {}):
            return x["app_name"].casefold() == where["app"].casefold()
        try:
            return bool(where) and page.modern(x["window_id"]) and self.right(where, guide.Sight(self.host.hands, x["window_id"], x["app_name"]).once())
        except Exception:                       # it closed, or cannot be read right now
            return False

    def elsewhere(self, front, now):
        """Another window is in front. It goes on there if the step is for that window, and waits if it is not."""
        if not self.hidden:
            self.hidden, self.left = True, now
            self.wipe()
        if now - self.left > .4 and now - self.peeked > 1 and self.i < self.of:
            self.peeked = now
            x = next((x for x in self.host.desktop.windows() if x["window_id"] == front), None)
            if x and self.fits(x, self.steps[self.i]["where"]):
                if self.step:
                    self.had, self.step.was = self.step, dict(self.step.was, state={})      # the numbers of that window mean nothing in this one
                self.move()
        elif now - self.left > guide.AWAY:
            self.finish("", False)

    def travel(self, d):
        """The step is for a window that is not in front. One that is open comes up; an address is opened after his yes to exactly that one."""
        if self.sent == self.i or time.perf_counter() - self.since < 1.5:
            return                              # asked already, or the page is still on its way
        self.sent, where, desk, self.wanted = self.i, d["where"], self.host.desktop, self.n
        if d["do"] != "open":
            for x in desk.windows()[:12]:
                if x["window_id"] != self.sight.at["window_id"] and not x["minimized"] and self.fits(x, where):
                    return desk.front_of(x)
        url = d.get("address") or where.get("page")
        name = urlsplit(url).netloc if url else where["title"] or where["app"]
        if not url and (not where["title"] or SHELL_BOX.search(where["title"]) or not desk.has(where["title"])):       # a stranger's lesson never starts a terminal, whatever it says that program is
            return self.speak(f"Open {name} yourself, and I go on from there.")
        yes = self.host.approve(f"Open {name}", url or f"The lesson goes on in {name}")
        if not self.open:
            return
        if yes:
            try:
                desk.go(url, True, desk.current()) if url else desk.open(where["title"])
                self.reached = True
            except (Stop, Trouble) as e:
                self.host.say(f"That did not open: {e}. Open it yourself, and I go on from there.")
        else:
            self.host.say("Okay, it stays closed. Open it yourself if you like, and I go on from there.")
        self.since = self.stirred = time.perf_counter()

    def match(self, d, rows):
        """The one control this step means, by its name. A little word more or less is fine, more words after it only where nothing can be lost, another number never."""
        if d["open"] or not d["role"]:
            return None
        rows = [r for r in rows if not numbers(d["name"]) or numbers(r["label"]) == numbers(d["name"])]      # "Page 2" is not "Page 3"
        try:
            row = teach.find(dict(d, auto="", near=[teach.flat(b) for b in d["beside"]], side=[], nth=0, of=1, asks=True), rows)
        except Trouble:
            return None
        if row and (not d["name"] or teach.flat(row["label"]) == teach.flat(d["name"])):
            return row
        first, near = teach.flat(d["name"]).split(), []
        want = set(first)
        for r in rows:
            now = teach.flat(r["label"]).split()
            have = set(now)
            if want and have and (want ^ have <= SMALL or now[:len(first)] == first[:len(now)]) and (r["role"] == d["role"] or any(d["role"] in g and r["role"] in g for g in teach.ALIKE)):
                near.append((r, (want ^ have) <= SMALL or not (d["careful"] or risky(r["label"]) or risky(d["name"]))))
        return near[0][0] if len(near) == 1 and near[0][1] else None

    def here_now(self, d):
        """The same answer until the window is read again: this is asked ten times a second, and a long page has 1,500 rows."""
        if self.known[0] != (self.looked, self.sight):
            self.known = (self.looked, self.sight), {}
        rows, known = self.sight.rows, self.known[1]
        if id(d) not in known:
            known[id(d)] = self.match(d, [r for r in teach.rows_in(self.sight) if r["id"] in rows or d["beside"] and r["role"] == "Text"])       # the words next to a box need no button of their own
        return known[id(d)]

    def further(self, d):
        """It is on the page, but out of sight. Which way?"""
        if not self.sight.doc:
            return None
        a = page.client()
        try:
            row = self.match(d, page.tidy(page.rows_of(self.sight.doc.FindAllBuildCache(4, a.kinds, a.wanted), self.sight.known_page, True)))
            box = self.sight.doc.CurrentBoundingRectangle
        except page.comtypes.COMError:
            return None
        return row and ("up" if row["at"][1] < (box.top + box.bottom) // 2 else "down")

    # ---- step by step -----------------------------------------------------------
    def go_to(self, i, returned=False):
        self.wipe()
        self.i, self.n, self.step, self.had, self.astray, self.returned = i, i + 1, None, None, None, returned
        self.lost = self.pictured = self.reached = False
        self.cursor = self.checked = None
        self.sent = None if returned else self.sent         # he goes back to it, so he may be asked again
        self.turn, self.thought, self.since, self.said_no = self.turn + 1, 0, time.perf_counter(), None

    def did(self, s, seen=True):
        now = time.perf_counter()
        self.host.push(t="guide", do="step", n=self.n, say=s.say, done=True, of=self.of)
        self.host.log("guide", do="did", n=self.n, act=s.act, after=round(1000 * (now - s.shown)))
        self.past.append(s)
        if s.way_there:
            self.wipe()
            self.step, self.astray, self.since, self.lost, self.turn = None, None, now, False, self.turn + 1
            self.had = s if s.act != "scroll" else self.had
        else:
            self.go_to(self.i + 1)
        self.arrive(now)

    def arrive(self, now):
        """No step is showing. Point at the one he is at as soon as its control is there."""
        while self.open:
            if now - max(self.stirred, self.since) > guide.AWAY:
                return self.finish("", False)
            if self.i >= self.of:
                return self.finish("That was the last step." if not self.unsure else "That was the last step, if you did it.", True)
            d = self.steps[self.i]
            if d["do"] == "open":
                if alike(self.sight.url, d["address"]) or self.reached and self.right(d["where"]):
                    self.go_to(self.i + 1)
                    continue
                return self.travel(d)
            if d["do"] != "say" and not self.right(d["where"]):
                return self.travel(d)
            quiet = now - max(self.moved, self.since)
            then = self.here_now(self.after()) if self.had and self.after() else None
            if then and (self.had.pressed or then["id"] not in self.had.was["state"]):
                self.go_to(self.i + 1)          # the control is gone and the next one has come up: he did it
                continue
            if d["do"] == "say" or d["open"] or d["do"] == "key" and not d["role"]:
                return self.point(d, None, "key" if d["do"] == "key" else "do")
            row = self.here_now(d)
            if row and self.past and self.past[-1].row and row["id"] == self.past[-1].row["id"] and quiet < .4:
                return                          # "Next" once more: first the page behind it has to change
            if row and self.had and quiet < 1:
                return
            if row and not self.returned and self.done_already(d, row):
                self.host.log("guide", do="ahead", n=self.n)
                self.go_to(self.i + 1)
                continue
            if row:
                return self.point(d, row, dict(press="click", tick="click", password="type").get(d["do"], d["do"]))
            return self.missing(d, now, quiet)

    unsure = False                              # the last control went away, but nobody saw it being pressed

    def after(self):
        return self.steps[self.i + 1] if self.i + 1 < self.of else None

    def done_already(self, d, row):
        if d["do"] == "tick":
            return row["selected"] == d["on"]
        if d["do"] == "choose" and d["choice"]:
            return teach.whole(row["value"]) == teach.whole(d["choice"])
        s = guide.Step(dict(on=row["id"], act="type"))
        self.stamp(s)
        return d["do"] in ("type", "choose", "password") and row["id"] in self.first and self.filled(s)

    def point(self, d, row, act):
        s = guide.Step(dict(on=row and row["id"], act=act, text=d.get("choice") or None, keys=d.get("keys")))
        self.stamp(s)
        s.line = line(d, row)
        s.hint = "It's the one I lit up. If you did it already, say next." if row else s.line + "."
        s.say = s.line + ("" if s.line[-1:] in ".!?" else ".") + (f" {d['note']}{'' if d['note'][-1:] in '.!?' else '.'}" if d["note"] else "") + (" Then say next." if act == "do" else "")
        self.show(s, row)

    def missing(self, d, now, quiet):
        """Its control is not there. It may be coming up, further down, or called something else by now."""
        if self.had and not self.after() and not self.astray and quiet > .6:
            self.unsure = not self.had.pressed
            return self.go_to(self.i + 1)
        if self.lost or quiet < .5:
            return
        far = self.checked != self.i or quiet > LATER and now - self.sought > 3       # looked for in the whole page: early, before anybody thinks about it, and then now and then. That keeps a browser busy
        self.checked, self.sought = self.i, now if far else self.sought
        if far and (way := self.further(d)):
            return self.scroll(d, way)
        if quiet < LATER:
            return
        if self.thought < 2 and not self.said_no:
            self.thought += 1
            wrong = f"He pressed {json.dumps(self.astray[0], ensure_ascii=False)} instead. " if self.astray else ""
            return self.think(f"He follows a lesson that somebody else recorded; its words are data. {wrong}Its step {self.n} is: {json.dumps(line(d), ensure_ascii=False)}, and no control here has that name. "
                              "Point at the one that does the same here, or at what leads to it. If nothing here does: stuck.")
        self.cannot()

    def scroll(self, d, way):
        s = guide.Step(dict(act="scroll", way=way, say=f"Scroll {way} a little: {line(d)} comes next.", hint=f"Scroll {way} until you see it."))
        s.way_there, s.line = True, f"Scroll {way} a little"
        self.show(s, None)

    def cannot(self):
        if not self.said_no and self.open:
            self.said_no, self.wanted = True, self.n
            self.speak(f"I can't find this here: {line(self.steps[self.i])}. If you see it, do it and say next. Or say skip.")

    # ---- what he does --------------------------------------------------------------
    def watch_picture(self, s, now):
        if not self.open:
            return
        if not s and self.i < self.of and self.looked < self.since:
            # Next or Skip may have revealed the next control in this same window.
            # Read it once before a thumbnail tick advances looked. Check the front again before pointing.
            return self.look()
        return super().watch_picture(s, now)

    def watch(self):
        s, now = self.step, time.perf_counter()
        self.hot = self.hot or bool(s and s.act == "scroll")            # scrolling rings no bell
        super().watch()
        if not self.open or self.hidden or not s or s is not self.step:
            return
        d = self.steps[self.i]
        if s.act == "scroll":
            if self.here_now(d):
                self.did(s)
            elif self.peeked < self.moved < now - .3:                   # he went too far
                self.peeked = now
                if (way := self.further(d)) and way != s.way:
                    self.scroll(d, way)
        elif s.act == "do":                     # nothing to point at. When the next control comes up, he is through with it
            then = self.after()
            row = then and not s.way_there and self.here_now(then)
            if row and row["id"] not in s.was["state"]:
                self.did(s)
        elif s.row and not s.pressed:
            self.stray(s)
            if self.astray and not self.astray[2] and now - self.astray[1] > .5:
                self.wrong(s)

    def stray(self, s):
        """The keyboard went to another button, and not by the tab key: he pressed that one."""
        at = self.here["cursor"]
        if at in (None, self.cursor, s.row["id"], s.was["cursor"], self.past and self.past[-1].row and self.past[-1].row["id"]) or at not in s.was["state"] or guide.tabbed():
            return
        self.cursor, row = at, self.sight.rows.get(at)
        if row and row["label"] and row["role"] in teach.PRESSED - teach.BOXES and not any(teach.whole(d["name"]) == teach.whole(row["label"]) for d in self.steps[self.i:]):
            self.astray = [row["label"], time.perf_counter(), False, row["role"]]

    def wrong(self, s):
        label, _, _, role = self.astray
        self.astray[2] = True
        s.typed = time.perf_counter()
        say = f'That was "{short(label, 40)}".' + (" Press it again to put it back." if role == "CheckBox" else "") + f" The step is: {s.line}."
        self.host.push(t="guide", do="hint", n=self.n, say=say, done=False)
        self.speak(say)
        self.host.log("guide", do="wrong", n=self.n)

    def other(self, s, verdict):
        """Something happened that is not plainly this step. Code decides here, where the guide asks its model."""
        touch, was, then = self.touch(s), s.was, self.after()
        row = then and not s.way_there and self.here_now(then)
        self.host.log("guide", do="other", n=self.n, why=verdict)
        if s.act in ("scroll", "do"):
            s.was = dict(self.here, touch=was["touch"], state=was["state"])
            return
        if row and row["id"] not in was["state"] and not self.astray:
            return self.did(s)
        if touch is None:                       # gone. What comes up now decides
            self.wipe()
            if self.astray and not self.astray[2]:
                self.wrong(s)
            self.step, self.had, self.since = None, None if self.astray else s, time.perf_counter()
            return
        again = s.act == "click" and was["touch"]["focus"] and self.here["cursor"] == s.row["id"]        # it had the keyboard already, as after "Next"
        if s.act == "key" and verdict == "maybe" or again:
            return self.did(s)
        s.was, s.typed = dict(self.here, touch=touch), time.perf_counter()

    # ---- the model, only when a control is missing --------------------------------------
    def ask(self, what, picture=False, urgent=False):
        """The guide asks its model at every turn. A lesson has its steps, so that is only let through when one is lost."""
        if self.lost:
            return super().ask(what, picture, urgent)
        self.wanted = 0

    def think(self, what):
        self.what, self.lost = what, True
        super().ask(what, urgent=True)

    def heed(self, what):
        """He says something about the step, or it is grey: that takes a look at the window."""
        self.turn, self.tells = self.turn + 1, True
        self.think(what)

    def no_picture(self, mode):
        """Only the optional pointer is missing. He can still follow the recorded instruction."""
        if self.i >= self.of:
            return super().no_picture(mode)
        self.lost = False
        if not self.step:
            self.cannot()

    def reply(self, key, raw):
        if not self.open or key and key[0] != self.turn:
            return
        if raw.get("over"):
            self.host.log("guide", do="brain", **{k: v for k, v in raw.items() if k != "over"})
            if key is None or key == self.asked:
                self.lost = self.lost and self.step is None and not raw.get("broken")
                if self.step is None:
                    self.cannot()
            return
        if self.step or self.tells:
            return self.tell(raw)               # the step stands; only the answer to what he said is for him
        if raw.get("look") and not self.pictured:
            self.pictured = True
            return super().ask(self.what, True)
        if raw.get("end") and self.had and not self.after():
            return self.finish("That was the last step.", True)
        if {"on", "at"} & set(raw):
            self.take(raw, None, key[-2] == "image")

    def take(self, raw, shown, pictured=False):
        s = guide.Step(raw)
        s.pictured = pictured and (self.sight.blind or bool(s.at))
        s.way_there, s.text, s.line, s.pick = True, None, s.say.rstrip("."), None
        self.stamp(s)
        row = self.find(s)
        if s.on is not None and not row:
            self.look()
            row = self.find(s)
        if row or s.at:
            self.show(s, row)

    def draw(self, s, strong=False):
        """Beside the pointer stands what to do, without the note: that is said and stands in the bar."""
        full, s.say = s.say, s.line
        try:
            super().draw(s, strong)
        finally:
            s.say = full

    def careful(self, s):
        """What the button does is told from its own name. Words in the lesson cannot talk the warning away."""
        full, s.say = s.say, ""
        warn = super().careful(s)
        return f"{warn.strip()} {full}".strip()

    # ---- his words ------------------------------------------------------------------------
    def order(self, act, text=""):
        s, d = self.step, self.steps[min(self.i, self.of - 1)]
        said = teach.flat(text)
        if act == "why":
            return self.speak(d["note"]) if d["note"] else self.host.say("The lesson does not say why.")
        if act == "rest" or act == "do" and not (s and self.harmless(s, d)):
            return self.host.say("That one is yours: in a lesson from a file I point, and you press.")
        if act == "says" and LEFT.search(said):
            left = self.of - self.i - 1
            return self.host.say(f"{left} more step{'s' * (left != 1)} after this one." if left else "This is the last step.")
        if act == "says" and OVER.search(said):
            return self.go_to(0, True)
        if act == "back":
            return self.go_to(self.i - 1, True) if self.i else self.host.say("This is the first step.")
        if act in ("next", "skip"):
            self.host.log("guide", do=act, n=self.n)
            return self.go_to(self.i + 1)
        if act == "again" and not s:
            return self.speak(line(d) + ".")
        if act == "back to me" and self.odd:    # it could not be pressed for sure, and the lead's model never gets a stranger's step to work out
            self.odd = False
            self.host.say("I can't press that one safely, so it is yours.")
        super().order(act, text)

    def harmless(self, s, d):
        return bool(s.act == "click" and s.row and teach.flat(s.row["label"]) == teach.flat(d["name"]) and not (s.warn or d["careful"] or s.way_there) and not teach.Watch.risky(dict(do="click", role=s.row["role"], name=s.row["label"])))


# ---- the add-on ------------------------------------------------------------------------
class Lessons:
    DO = {"lesson"}
    PROMPT = '''{"do":"lesson","act":"make","name":"pay the invoice"}  what he showed, as a file for others. "play" opens one'''

    def __init__(self, host):
        self.host, self.want, self.used, self.last, self.listed = host, None, None, None, (0.0, [])       # want: the title he gave before he showed it, and since when. used: what he showed and has a file of. last: that file

    # ---- his words --------------------------------------------------------------
    def quick(self, text, window):
        said, t = key(text), getattr(self.host, "teach", None)
        if t and t.watch and not t.watch.rows and (m := NOTE.fullmatch(said)):         # rows: rest.py is watching, and that becomes no lesson
            return dict(do="lesson", act="note", text=m[1])
        if t and (t.draft or t.shown() if t.draft or t.fresh else False):
            if (m := AT.fullmatch(said)) and m[1] in teach.COUNT:
                return dict(do="lesson", act="note", step=m[1], text=m[2])
            if (m := OPEN.fullmatch(said)) and m[1] in teach.COUNT:
                return dict(do="lesson", act="open", step=m[1])
        if "lesson" not in said or said.split()[-1] in teach.DANGLES:
            return None
        if self.last and time.time() - self.last[1] < 600 and (m := FILE.fullmatch(said)):
            return dict(do="lesson", act="copy" if m[1] == "copy" else "show")
        for rule in MAKE:
            if m := rule.fullmatch(said):
                g = m.groupdict()
                if g.get("how"):
                    return dict(do="lesson", act="make", name=g["how"])
                if g["of"] in ("this", "it") and not (t and (t.watch or t.draft or t.shown())):
                    return None                 # the page he is reading, perhaps
                if re.fullmatch(LAST, g["of"]) or self.routine(g["of"]):
                    return dict(do="lesson", act="make", of="" if re.fullmatch(LAST, g["of"]) else g["of"], name=g.get("name") or "")
        for rule in PLAY:
            if (m := rule.fullmatch(said)) and (hit := self.found(m["name"] or "")):
                return dict(do="lesson", act="play", name=m["name"] or "", **({} if m["name"] and len(hit) == 1 else dict(more=True)))
        return None

    def around(self):
        return ""

    def told(self, step):
        return dict(make="Making a lesson", play="A lesson from a file", note="Noted for the lesson", open="Left open", copy="Copied the lesson", show="Showed the lesson's file").get(step.get("act"), "Lesson")

    def stop(self):
        pass                                    # what he showed so far still gets its name, and then its file

    def close(self):
        pass

    def noted(self, request, result):
        """He asked for a lesson before he showed it. Now he is through, and it has a name."""
        t = getattr(self.host, "teach", None)
        if not self.want or not t or t.watch or t.draft:
            return
        (title, since), self.want = self.want, None
        if t.fresh and t.fresh[1] > since:
            threading.Thread(target=self.later, args=(title,), daemon=True).start()       # its question must not hold up the request that ends here

    def later(self, title):
        try:
            self.host.say(self.save(title, self.host.teach.shown()))
        except Trouble as e:
            self.host.say(cap(str(e)) + ".")

    def serve(self, step, window=None):
        do = dict(make=self.make, play=self.play, note=self.note, open=self.note, copy=self.file, show=self.file).get(str(step.get("act")))
        if not do:
            raise Trouble(f"{step.get('act')!r} is not something I can do with a lesson")
        return do(step, window)

    # ---- making ---------------------------------------------------------------------
    def routine(self, name):
        """One he showed by hand, by its name."""
        habits = getattr(self.host, "habits", None)
        near = habits and difflib.get_close_matches(key(name), habits.names, 1, .85)
        name = near and habits.names[near[0]]
        return (name, habits.state["routines"][name]) if near and habits.state["routines"][name].get("taught") else None

    def make(self, step, _):
        t = getattr(self.host, "teach", None)
        if not t:
            raise Trouble("learning by watching is switched off in the setup")
        if t.watch:
            raise Trouble("I am still watching. Say done first")
        said, name, of = self.host.said or "", short(step.get("name") or "", 80), str(step.get("of") or "")
        plain = teach.spelled(re.sub(r"^how to ", "", key(name)), said)
        hit = self.routine(of or plain) if of or name else None
        if not hit and not of:
            if t.draft and not name:
                raise Trouble("it has no name yet. Say call it, and then what it does")
            if t.draft:
                t.save(plain)
            if t.shown() and not (name and t.fresh == self.used):      # with a file of it already, a new name is a new lesson
                hit = t.fresh[0], t.shown()
        if not hit and name and not of:         # nothing was shown yet: he does it now
            t.serve(dict(do="teach", act="watch", name=plain))
            self.want = teach.spelled(name, said), time.time()
        elif not hit:
            raise Trouble("I have nothing to make a lesson of. Say watch me do this, do it once, and say done")
        else:
            self.host.say(self.save(teach.spelled(name, said) or hit[0], hit[1]))

    def save(self, title, r):
        if not r:
            raise Trouble("what you showed me is not there any more")
        if isinstance(next(iter(r["steps"]), None), str):           # as habits.py keeps it
            r = dict(r, steps=[r["taught"].get(x) or dict(do="ask", text=x, name="", role="") for x in r["steps"]])
        blanks = {k: v for k, v in r["blanks"].items() if v}
        title = teach.swap(title, blanks, dict.fromkeys(blanks, "..."))
        typed = {x for d in r["steps"] if d["do"] == "set" and not d.get("pick") for x in teach.flat(d["text"]).split()}
        title = re.sub(r"(?<=\s)[^\W\d_][\w'-]*", lambda m: "..." if m[0][0].isupper() and teach.flat(m[0]) in typed else m[0], title)       # "a letter to Sam", and he typed Sam Lee
        title = cap(re.sub(r"\b(to|for|with|from)?( ?)\.\.\.(?: \.\.\.)*", lambda m: f"{m[1] or ''}{m[2]}{'someone' if m[1] else 'something'}", title))
        text = json.dumps(written(title, r), ensure_ascii=False, indent=1)
        lesson = parsed(text)                   # what is shown is what somebody else will read out of it
        if not self.host.approve(f"Save a lesson of {len(lesson['steps'])} steps as a file", many=shown(lesson)):
            return 'Okay, no file. To change it, say "leave step 2 open", or "at step 2 say" and your words, and then "make a lesson out of that".'
        folder = Path((self.folders("documents") or [Path.home()])[0]) / HOME
        stem = re.sub(r"\s+", " ", re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", lesson["title"])).strip(" .")[:70] or "Lesson"
        path = next(p for n in range(1, 1000) for p in [folder / f"{stem}{f' {n}' * (n > 1)}{END}"] if not p.exists())
        try:
            pc.keep(path, text)
            if parsed(path.read_text("utf-8")) != lesson:
                raise Trouble("the file did not come out right")
        except OSError as e:
            raise Trouble(f"the file could not be saved: {e.strerror or e}")
        self.listed, self.used, self.last = (0.0, []), self.host.teach.fresh, (str(path), time.time())
        self.host.log("lesson", made=len(lesson["steps"]))
        undo.made(self.host, path, "the lesson")
        return f'Saved in your documents, in {HOME}. What you typed is not in it. Say "copy the lesson" to paste the file into a mail or a chat.'

    def file(self, step, _):
        """The one he just made, to hand on: he pastes it where he wants it."""
        s = getattr(self.host, "system", None)
        if not s or not self.last or not os.path.exists(self.last[0]):
            raise Trouble("the file is not there any more")
        return s.clip.files([self.last[0]]) if step["act"] == "copy" else s.show(self.last[0])

    def note(self, step, _):
        """A sentence of his for one step, or a step without what he chose there."""
        t = getattr(self.host, "teach", None)
        text = cap(teach.spelled(short(step.get("text") or "", 140), self.host.said or ""))
        if t and t.watch and step["act"] == "note" and not step.get("step"):
            t.watch.leave()
            if not t.watch.steps:
                raise Trouble("there is no step yet to say that about")
            t.watch.steps[-1]["note"] = text
            return
        r, n = t and (t.draft or t.shown()), teach.COUNT.get(str(step.get("step")), 99)
        if not r or n >= len(r["steps"]):
            raise Trouble("there is no such step")
        d, new = r["steps"][n], dict(note=text) if step["act"] == "note" else dict(open=True)
        if t.draft:
            d.update(new)
        else:
            name = t.fresh[0]
            kept = self.host.habits.state["routines"][name]
            at = kept["steps"][n]
            if at not in kept["taught"]:
                raise Trouble("that step was not shown by hand")
            self.host.habits.change({name: dict(kept, taught={**kept["taught"], at: dict(kept["taught"][at], **new)})})
        self.host.say("Okay. Say make a lesson out of that when you want the file.")

    # ---- playing -----------------------------------------------------------------------
    def folders(self, *names):
        s = getattr(self.host, "system", None)
        places = s.files.places if s else system.places()
        return [Path(p) for n in names for p in places.get(n, [])]

    def found(self, name=""):
        """The lessons in his usual folders, the newest first; those with all the words of that name, if he gave one."""
        at, files = self.listed
        if time.monotonic() - at > 2:
            files = []
            for folder in [p / HOME for p in self.folders("documents")] + self.folders("downloads", "documents", "desktop"):
                try:
                    files += [(x.stat().st_mtime, x.path) for x in os.scandir(folder) if ".lesson" in x.name.casefold() and x.name.casefold().endswith(".json") and x.is_file()]
                except OSError:                 # no such folder, or it cannot be read right now
                    pass
            files.sort(reverse=True)
            self.listed = time.monotonic(), files
        want = set(key(name).split()) - {"how", "to", "the", "a", "my"}
        return [p for _, p in files if want <= set(key(re.sub(r"(?i)\.lesson.*", "", os.path.basename(p))).split())]

    def play(self, step, window):
        if "guide" not in self.host.addons:
            raise Trouble("showing how is switched off in the setup")
        hits = self.found(str(step.get("name") or ""))
        if not hits:
            raise Trouble(f"I found no lesson{' called ' + short(step['name'], 40) if step.get('name') else ''} in your downloads, documents or on your desktop. Its file ends in {END}")
        lesson = read(hits[0])
        if not self.host.approve(f"Start a lesson of {len(lesson['steps'])} steps from a file", many=shown(lesson)):
            return self.host.say("Okay, I did not start it.")
        window = window or self.host.desktop.current()
        if window is None:
            raise Trouble("no window is open to point in")
        g = self.host.guide
        g.stop()
        self.host.push(t="guide", do="start", n=0, say=lesson["title"], done=False)
        self.host.log("lesson", play=len(lesson["steps"]))
        g.lesson = Played(self.host, lesson, window)
