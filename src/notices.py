"""What he does again and again, noticed and offered. Nothing here ever does it by itself.

  schedule   the same plain request at about the same time on several days: "open my calendar" near nine  ->  the schedule of habits.py
  routine    the same two or three requests, one right after the other, on several days: open Discord, open OBS, mute  ->  a routine of habits.py

The offers wait on the panel's page Memory and are told when he asks "what have you noticed?". They never come up by themselves, and only his click or his own words take one.
Only a request that is one of a few plain sentences counts (SAYS), about an app or a site this PC knows. So no name of a person, no message and nothing he typed can get in:
there is no sentence here that they would fit into. What needed a yes, what is private and what did not work are not counted either.

data/memory/noticed.json holds the minute and those few words, for 30 days at most, and a mark without words for each offer that is settled.
"""
import collections
import datetime as dt
import functools
import hashlib
import json
import re
import statistics
import threading
import time
from pathlib import Path

import memory
import pc
import privacy
import reflex
import sent
import undo
import words
from desktop import FOLDERS
from habits import SPANS, Habits, cap, key
from pc import Trouble
from privacy import Sure

# Tried in lab/notices_test.py on months of made-up days: how often chance alone makes an offer, and how often a real habit gets one.
DAYS = 4                        # on so many different days, or it is chance
PAIR = 5                        # two requests meet by chance more easily than three, so a routine of two needs one day more
WIDE = 30                       # minutes: "about the same time" is within so many
SHARE = .6                      # of the days on which it could have been, it was on so many
EXACT = .75                     # and if it is only certain days, such as Mondays, on more of them: which days those are was read out of the same rows
MOSTLY = .5                     # and of all the times he said it, so many were at that time. What he says all day long hits every time of day as well
TOGETHER = 5 * 60               # seconds from the first to the last request of a routine
FOLLOWS = .5                    # and of all the times he said the first one, the others came right after it so often. Else two favourites meet by chance
AGE = 30 * 86400                # nothing older is kept
MOST, SETTLED = 600, 200        # requests that are kept, and marks of settled offers
SHOWN = 5                       # offers at a time
FRESH = 120                     # seconds that "the first one" means one of the offers he was just told

OPEN = r"(?:open(?: up)?|launch|start|go(?: back)? to|take me to|show me|bring up|pull up|switch to)"
OURS = r"(?:calendar|mail|mails|email|emails|e mail|inbox|browser|settings|music)"       # what he calls his own, whichever app that is
NUM = r"(?:\d{1,3}|(?:%s)(?: (?:%s))?)" % ("|".join([*reflex.NUMBERS, *reflex.TENS]), "|".join(list(reflex.NUMBERS)[1:10]))
SAYS = dict(
    look=re.compile(r"(?:(?:turn on|switch to|enable) )?(?:dark|light) mode(?: on)?"),
    open=re.compile(rf"{OPEN} (?:(?:the|my) )?(?P<name>.{{1,40}}?)(?: (?:app|window|folder|website))?"),
    place=re.compile(r"(?:put|move|snap) (?:the |my )?(?P<name>.{1,40}?) (?:to|on|onto) (?:the |my )?(?:left|right|top|bottom|main|first|second|third)(?: (?:half|side|screen|monitor))?"),
    sound=re.compile(rf"mute|unmute|(?:(?:set|turn|put) )?(?:the |my )?(?:volume|sound) (?:up |down )?(?:to |at )?(?P<to>{NUM})(?: percent)?"),
    tell=re.compile(r"(?:what's|what is|how's|how is) the weather(?: (?:like|today|like today))?"))
TIMED = {"open", "tell"}        # what makes sense at a time of day by itself. "Mute" alone at nine helps nobody
STEPS = {"open": None, "go": None, "tab": None, "window": None, "weather": None, "pc": {"mute", "unmute", "volume", "move"}, "sys": {"snap", "theme", "settings"}}       # and only if nothing else was done for it

NOTICED = re.compile(r"(?:so )?what (?:have you|did you|do you|you've) (?:noticed?)(?: (?:about me|about what i do|that i do|so far|lately|recently))*|(?:have|did) you noticed? anything (?:about me|about what i do|that i do|i do)(?: (?:so far|lately|recently|often|again and again))*|"
                     r"(?:show|tell|read) me what you(?:'ve| have)? noticed(?: (?:about me|so far|lately))*")
STOP = re.compile(r"(?:stop|quit) noticing(?: (?:things|anything|everything|patterns|my habits|habits|what i do|things about me))?|(?:don't|do not) notice (?:things|anything|what i do|my habits)(?: any ?more)?")
CLEAR = re.compile(r"(?:forget|delete|erase|remove|clear|wipe) (?:everything |all |all of )?(?:that |what )?(?:you(?:'ve| have)? )noticed(?: (?:about me|about what i do|so far|lately|recently))*")
START = re.compile(r"(?:start|begin|keep) noticing(?: (?:things|patterns|my habits|habits|what i do|things about me))?(?: again)?")
ORDER = {x: n for some in ("first second third fourth fifth", "one two three four five", "1 2 3 4 5") for n, x in enumerate(some.split(), 1)}
HERE = re.compile(r"(?i)\b(?:on|in) (?:this|that|the|my) (?:\w+ )?(?:page|screen|site|website|window|tab)\b")        # then he means what is in front of him
WHICH = r"(?:(?:it|that|that one|this one)|the (first|second|third|fourth|fifth)(?: one)?|(?:number|offer) (one|two|three|four|five|[1-5]))"
TAKE, LEAVE = re.compile(rf"set up {WHICH}|set {WHICH} up"), re.compile(rf"(?:no to|don't offer|do not offer|never offer) {WHICH}(?: again)?")
GREETING = re.compile(r"(?:hello|hi|hey|good (?:morning|afternoon|evening))(?: there)?(?:[ ,]+terp(?: ?pilot)?)?[ ,.!]+(?:please )?", re.I)

Ask = collections.namedtuple("Ask", "kind key name")


@functools.lru_cache(2000)
def understood(text):
    """What a plain request is, or nothing: its kind, the same key however he puts it, and the app or site in it."""
    said = reflex.plain(text)
    for kind, rule in SAYS.items():
        if m := rule.fullmatch(said):
            name = m.groupdict().get("name") or ""
            if kind == "sound" and m["to"]:
                n = reflex.number(m["to"])
                return n is not None and n <= 100 and Ask(kind, f"volume {n}", "") or None
            return Ask(kind, "open " + name if kind == "open" else "weather" if kind == "tell" else memory.key(said), name)
    return None


def as_said(said, goal):
    """These plain words in his own spelling: "open discord" in "Hey Terp, open Discord please" is "open Discord"."""
    m = re.search(r"[^\w']+".join(map(re.escape, said.split())).replace(r"[^\w']+plus[^\w']+plus", r"(?:\+\+|\W+plus\W+plus)"), goal.replace("’", "'"), re.I)
    return m[0] if m else said


def mark(kind, keys):
    """An offer without its words, so that it can be settled for good and nobody can read what it was."""
    return hashlib.sha256("\n".join([kind, *keys]).encode()).hexdigest()[:16]


def runs(keys):
    """Two requests of a routine that belong together are a routine too: a no to the one is a no to the other."""
    return [keys[i:i + n] for n in (2, 3) for i in range(len(keys) - n + 1)]


# ---- what comes again and again ----------------------------------------------
def at_a_time(days, seen, now):
    """The time and the days of something, if it has them. days: the minutes at which it was said, by date. seen: the dates on which he asked for anything at all."""
    minutes, best = sorted({m for x in days.values() for m in x}), None
    for start in minutes:
        hit = {d: min(m for m in x if start <= m <= start + WIDE) for d, x in days.items() if any(start <= m <= start + WIDE for m in x)}
        if len(hit) >= DAYS and (best is None or len(hit) > len(best)):
            best = hit
    if not best:
        return None
    at, first = int(statistics.median(best.values())), min(best)
    could = [d for d in seen if d >= first and (d < now.date() or d in best or now.hour * 60 + now.minute > max(best.values()))]
    share = lambda some: sum(d in best for d in some) / len(some) if some else 0
    dates = lambda w: [d for d in could if d.weekday() == w]
    misses, his = {w for w in range(7) if len(dates(w)) > 1 and share(dates(w)) < .5}, {d.weekday() for d in best}         # one Tuesday without it says nothing yet
    spans = [SPANS[n] for n in ("weekends", "weekdays", "daily") if his <= set(SPANS[n]) and len(his) >= min(3, len(SPANS[n])) and not misses & set(SPANS[n])]
    for on, least in [*((x, SHARE) for x in spans), (sorted(his - misses), EXACT)]:
        inside = [d for d in could if d.weekday() in on]
        if sum(d in best for d in inside) >= DAYS and share(inside) >= least:
            break
    else:
        return None
    if len(best) < MOSTLY * sum(len(x) for d, x in days.items() if d >= first):
        return None
    return f"{at // 60:02}:{at % 60 // 5 * 5:02}", list(on), len(best)


def older(path, since):
    """For privacy.py, while this part is switched off: only what was counted before then stays, and the marks of settled offers. Broken goes as a whole. Trouble if another program holds it."""
    try:
        kept = json.loads((pc.bytes_of(path) or b"{}").decode("utf-8-sig"))
        rows, no = [x for x in kept.get("rows", []) if max(0, time.time() - AGE) <= x[0] <= since - 60], kept.get("no", [])
    except (ValueError, AttributeError, TypeError, LookupError, RecursionError):
        rows, no = [], []
    if since > 0 and (rows or no):
        pc.keep(path, json.dumps(dict(rows=rows, no=no), ensure_ascii=False))
    else:
        path.unlink(missing_ok=True)


def found(rows, now=None):
    """Everything worth an offer in these rows of [second, request], the longest routine first. Whether he wants it or has it already is not asked here: a routine he said no to also ends the offers for its parts."""
    now, asks = dt.datetime.fromtimestamp(now or time.time()), []
    for at, text in rows:
        if ask := understood(text):
            asks.append((at, dt.datetime.fromtimestamp(at), ask, text))
    seen, last, times = {t.date() for _, t, *_ in asks}, {}, collections.defaultdict(lambda: collections.defaultdict(list))
    for _, t, ask, text in asks:
        last[ask.key] = text                    # the way he put it the last time
        times[ask.key][t.date()].append(t.hour * 60 + t.minute)
    row = [x for n, x in enumerate(asks) if not n or x[2].key != asks[n - 1][2].key or x[0] - asks[n - 1][0] > TOGETHER]       # said twice is once
    rows_of, offers, said = collections.defaultdict(list), [], collections.defaultdict(list)
    for x in row:
        said[x[2].key].append(x[1].date())
    for n in (3, 2):
        for i in range(len(row) - n + 1):
            some = row[i:i + n]
            keys = tuple(x[2].key for x in some)
            if some[-1][0] - some[0][0] <= TOGETHER and len(set(keys)) == n and any(x[2].kind == "open" for x in some):
                rows_of[keys].append(some[0][1].date())
    for keys, came in sorted(rows_of.items(), key=lambda x: (-len(x[0]), -len(x[1]))):
        days, begun = set(came), sum(d >= min(came) for d in said[keys[0]])
        if len(days) >= (PAIR if len(keys) == 2 else DAYS) and len(came) >= FOLLOWS * begun and not any(set(keys) & set(o["keys"]) for o in offers):
            offers.append(dict(kind="routine", keys=list(keys), steps=[last[k] for k in keys], days=len(days)))
    for key, days in times.items():
        if understood(last[key]).kind in TIMED and not any(key in o["keys"] for o in offers) and (got := at_a_time(days, seen, now)):
            offers.append(dict(kind="schedule", keys=[key], request=last[key], at=got[0], on=got[1], days=got[2]))
    return [dict(o, id=mark(o["kind"], o["keys"])) for o in offers]


class Notices:
    WHOLE = True                                # his words as they are: "on this page" must not be lost
    DO, PROMPT, PAGE = {"notice"}, "", {"notice", "memory"}       # no words for the planner: only he asks for this. The offers come along when the page Memory is opened

    def __init__(self, host):
        self.host, self.path, self.lock, self.taking, self.off = host, Path(host.data) / "memory" / "noticed.json", threading.RLock(), threading.Lock(), threading.Event()
        self.rows, self.no, self.told_at, self.offered, self.seen = [], [], 0.0, [], {}        # seen: each offer as he saw it last; offered: what he was told last, for "the first one"
        self.due, self.stuck, self.unread, self.writing, self.last = False, False, False, None, None
        self.turn, self.gone = 0, None          # turn: goes up when something is to be forgotten. gone: from when to when, while the file could not be read
        try:
            self.load()
        except Trouble:
            self.unread = True                  # another program holds it: nothing is written over it before it was read
        threading.Thread(target=self.daily, daemon=True).start()

    # ---- the file ----------------------------------------------------------
    def load(self):
        try:
            kept = json.loads((pc.bytes_of(self.path) or b"{}").decode("utf-8-sig"))
            rows, no = kept.get("rows", []), kept.get("no", [])
        except (ValueError, AttributeError, RecursionError):
            rows, no = [], []                   # broken: it notices again, and that costs him nothing
        with self.lock:
            fine = lambda x: isinstance(x, list) and len(x) == 2 and type(x[0]) is int and 0 < x[0] < time.time() + 86400 and isinstance(x[1], str) and len(x[1]) < 100 and understood(x[1]) and not (self.gone and self.gone[0] <= x[0] + 60 and x[0] <= self.gone[1])
            self.rows = sorted((x for x in rows if fine(x)), key=lambda x: x[0]) if isinstance(rows, list) else []
            self.no = [x for x in no if isinstance(x, str) and re.fullmatch(r"[0-9a-f]{16}", x)] if isinstance(no, list) else []
        off = self.chosen() is False and bool(self.rows or self.no)        # switched off by hand in the settings file: then nothing stays here either
        off and self.empty()
        changed, _ = self.trim()
        if changed or off:
            self.save()

    def trim(self):
        """Return whether history changed and whether it is safe to make suggestions."""
        with self.lock:
            had, old = len(self.rows), time.time() - AGE
            named = {t: name for t in {x[1] for x in self.rows} if (name := understood(t).name)}
            shut = privacy.names.private_targets(set(named.values()))
            # A temporary read failure is not a decision to forget every app.
            # Age, size and explicit Forget still apply while the file is held.
            self.rows = [x for x in self.rows if x[0] >= old and (not shut or named.get(x[1]) not in shut)][-MOST:]
            self.no = self.no[-SETTLED:]
            if shut is None:
                self.offered, self.seen = [], {}
            return len(self.rows) < had, shut is not None

    def empty(self):
        with self.lock:
            self.rows, self.no, self.offered, self.last, self.gone, self.turn = [], [], [], None, None, self.turn + 1

    def daily(self):
        """It gets older also while he asks for nothing."""
        while not self.off.wait(86400):
            changed, _ = self.trim()
            if changed:
                self.save()

    def save(self):
        """On a thread of its own: his answer does not wait for the disk."""
        with self.lock:
            if self.due:
                return
            self.due = True
            self.writing = threading.Thread(target=self.write, daemon=True)
            self.writing.start()

    def write(self):
        with self.lock:
            self.due = False
            try:
                if self.unread:
                    mine, no, self.unread = self.rows, self.no, False
                    try:
                        self.load()
                        self.gone = None
                    except Trouble:
                        self.unread = True
                        raise
                    self.rows, self.no = [*self.rows, *mine], [*self.no, *no]
                if self.rows or self.no:
                    pc.keep(self.path, json.dumps(dict(rows=self.rows, no=self.no), ensure_ascii=False))
                else:
                    self.path.unlink(missing_ok=True)
                self.stuck = False
            except (Trouble, OSError):          # another program holds it: what stands in there now is the old one
                self.stuck = True

    def written(self):
        """Waits until it is on the disk. Gives whether it is."""
        if self.writing:
            self.writing.join(5)
        return not (self.stuck or self.writing and self.writing.is_alive())

    def lately(self, since):
        """He wants everything from then on forgotten. A mark of a settled offer has no words and no time, so it stays, unless everything goes. Gives the file, if it could not follow."""
        with self.lock:
            self.turn += 1                      # what is being counted right now is not written behind this
            self.rows, self.offered, self.last = [x for x in self.rows if x[0] + 60 <= since], [], None       # to the minute, so rather one too many
            if since <= 0:
                self.empty()
                self.unread = False             # nothing in it is wanted any more
            elif self.unread:
                mine, no, self.gone = self.rows, self.no, (min(since, self.gone[0] if self.gone else since), time.time())
                try:
                    self.load()
                except Trouble:
                    self.stuck = True
                    return [self.path.name]     # and what is in it goes as soon as it can be read
                self.rows, self.no, self.unread, self.gone = sorted([*self.rows, *mine], key=lambda x: x[0]), [*self.no, *no], False, None
            self.save()
        if not self.written():
            return [self.path.name]
        self.show()
        return []

    # ---- the switch --------------------------------------------------------
    def chosen(self):
        """In the settings, so that neither a broken file here nor "delete everything" switches it on again. None if they cannot be read."""
        try:
            return json.loads((pc.bytes_of(Path(self.host.data) / "settings.json") or b"{}").decode("utf-8-sig")).get("notice", True) is True
        except (Trouble, ValueError, AttributeError):
            return None

    def on(self):
        return self.chosen() is True

    def switch(self, on):
        self.host.push(t="say notice", on=on)
        if not on:
            with self.lock:
                self.empty()
                self.unread = False
                self.save()
            if not self.written():
                raise Trouble(f"{self.path.name} is held by another program, so it is not empty yet")
        if self.on() != on:
            raise Trouble("the setting could not be written")
        self.show()

    # ---- counting ----------------------------------------------------------
    def habits(self):
        return getattr(self.host, "addons", {}).get("habits")

    def his(self):
        """Did he ask for the request that runs now himself, just now? Not another program, a routine, a schedule or a watcher."""
        job, habits = getattr(getattr(self.host, "s", None), "job", None), self.habits()
        errand = job[3] if isinstance(job, tuple) and len(job) > 3 else None
        return not (getattr(self.host.terppilot, "guest", None) or getattr(errand, "waits", False) or habits and habits.busy())

    def asked(self):
        """Was he asked for a yes on the way? By whichever part: every question stands in the book."""
        last = sent.BOOK.list[-1] if sent.BOOK.list else None
        return bool(getattr(self.host.terppilot, "waited", 0) or last and any(x[1] == "hold" for x in last.marks))

    def known(self, name):
        """An app, a site or a folder that this PC knows, and not a private one. Any other word could be somebody's name."""
        if privacy.names.hides(name, name):
            return False
        return bool(re.fullmatch(OURS, name) or name in reflex.HOMES or name in FOLDERS or self.host.desktop.has(name))

    def private(self):
        """Is the window he is in now one that is left alone, or a private one of a browser?"""
        hwnd = (getattr(getattr(self.host.terppilot, "window", None), "at", None) or {}).get("window_id")
        return bool(sent.BOOK.here() or hwnd and (sent.BOOK.shut(hwnd) or privacy.names.shut(hwnd)))

    def noted(self, goal, r):
        """The host tells every finished request here."""
        last, self.last, r, turn, at = self.last, None, r or {}, self.turn, int(time.time()) // 60 * 60
        steps = r.get("steps") or []
        if self.his() and not any(s.get("do") == "notice" for s in steps):
            self.offered = []                   # after something else "the first one" is none of these
        if last and (undo.SAID.match(reflex.plain(goal)) or memory.NO.match(" ".join(words.clean(goal)))):
            with self.lock:                     # it was not what he wanted
                if self.rows and self.rows[-1] is last:         # two requests in the same minute can look alike
                    self.rows.pop()
                    self.save()
            return
        plain = lambda s: s.get("do") in STEPS and (STEPS[s["do"]] is None or str(s.get("act")) in STEPS[s["do"]])
        if r.get("status") != "done" or not steps or not all(map(plain, steps)) or getattr(getattr(self.host, "s", None), "hush", False):
            return
        ask = understood(goal)
        if not ask or privacy.secret(goal) or self.asked() or not self.his() or self.private() or ask.name and not self.known(ask.name) or not self.habits() or not self.on():
            return
        with self.lock:
            if turn != self.turn or privacy.names.all() is privacy.names.UNREAD:
                return
            self.last = [at, as_said(reflex.plain(goal), goal)]
            self.rows.append(self.last)
            self.trim()
            self.save()

    # ---- offering ----------------------------------------------------------
    def offers(self):
        """What he can have now: not what is settled, and not what he has already."""
        if not (habits := self.habits()):
            return []
        with self.lock:
            changed, readable = self.trim()
            if changed:
                self.save()
            if not readable:
                return []
            rows, no = list(self.rows), set(self.no)
        same = lambda text: ask.key if (ask := understood(text)) else memory.key(text)
        with habits.lock:
            planned, routines = {same(x["request"]) for x in habits.state["schedules"]}, [{same(x) for x in r["steps"]} for r in habits.state["routines"].values()]
        has = lambda o: any(k in planned for k in o["keys"]) if o["kind"] == "schedule" else any(set(o["keys"]) <= r for r in routines)
        out = [o for o in found(rows) if o["id"] not in no and not (o["kind"] == "routine" and any(mark("routine", x) in no for x in runs(o["keys"]))) and not has(o)]
        return [dict(o, name=self.name(o["steps"], habits)) if o["kind"] == "routine" else o for o in out[:SHOWN]]

    @staticmethod
    def name(steps, habits):
        """What the routine is called until he calls it something else: by the first app in it."""
        app = next(as_said(ask.name, x) for x in steps if (ask := understood(x)).kind == "open")
        while len(key(f"{app} routine 99").split()) > 6 and " " in app:         # habits.py takes no longer name
            app = app.rsplit(" ", 1)[0]
        return next(n for n in (f"{app} routine", *(f"{app} routine {i}" for i in range(2, 99))) if key(n) not in habits.names)

    @staticmethod
    def when(o):
        """ "every weekday at 9:00 AM", as habits.py says it."""
        return Habits.when(dict(days=o["on"], next=dt.datetime.combine(dt.date.today(), dt.time(*map(int, o["at"].split(":")))).timestamp())).replace("weekdays", "every weekday").replace("weekends", "every weekend")

    def told_of(self, o):
        """An offer in two lines: what he does, and what he could have."""
        if o["kind"] == "schedule":
            return cap(o["request"]), f"On {o['days']} days at about this time. I can do it {self.when(o)}."
        return cap(", then ".join(o["steps"])), f"On {o['days']} days, one right after the other. As a routine, \"start {o['name']}\" does all of it."

    def show(self, offers=None):
        offers = self.offers() if offers is None else offers
        self.seen = {o["id"]: self.promise(o) for o in offers}
        self.host.push(t="notice", do="list", on=self.on(), offers=[dict(zip(("id", "text", "about"), (o["id"], *self.told_of(o)))) for o in offers])

    @staticmethod
    def promise(o):
        """What a yes to it makes: exactly this, and nothing that was counted since."""
        return [o.get(x) for x in ("name", "steps", "request", "at", "on")]

    def spoken_mark(self, o):
        # A panel refresh can change the time without changing the offer ID.
        return mark("spoken", [json.dumps(self.promise(o), sort_keys=True)])

    def settle(self, o):
        with self.lock:
            marks = [mark("routine", x) for x in runs(o["keys"])] if o["kind"] == "routine" else [o["id"]]
            self.no = [*self.no, *(m for m in marks if m not in self.no)]
            self.save()

    def take(self, id, click=False, spoken=None):
        """He said yes to it. From here on it is a habit like any other: habits.py keeps it, shows it, asks before what needs a yes, and removes it."""
        with self.taking:                       # two clicks are one yes
            if not (o := next((o for o in self.offers() if o["id"] == id), None)):
                if click:
                    return self.show()          # the second click of two
                raise Trouble("that one is not on offer any more")
            if self.seen.get(id) != self.promise(o) or spoken is not None and spoken != self.spoken_mark(o):
                self.show()
                raise Trouble("that offer has changed since you saw it. Look at it once more")
            past = undo.past(self.host)
            had = past.count if past else 0
            said = self.make(o)
            if click and past:                  # a click in the panel is one thing by itself, whatever he asked for last or is still being done
                for d in past.done:
                    if d.n > had and d.kind == "habit":
                        d.job = past.job + d.n / 1e6
            return said

    def make(self, o):
        if not (habits := self.habits()):
            raise Trouble("routines are switched off in the settings")
        if o["kind"] == "routine":
            habits.store(o["name"], o["steps"])
            said = f"Saved. Say \"start {o['name']}\"."
        else:
            x = dict(id=0, request=o["request"], at=o["at"], days=o["on"])
            x["next"] = habits.following(x, time.time())
            habits.put("schedules", x)
            habits.note("schedules", [x], True)
            pc.k.SetEvent(habits.wake)
            habits.show()
            said = f"Scheduled {habits.when(x)}, while this app is open" + ("; if it is closed then, Windows tells you." if habits.bell else ".")
        self.settle(o)
        self.show()
        return said

    def leave(self, o):
        self.settle(o)
        self.show()
        return "Okay, I will not offer that again."

    def clicked(self, d):
        """His own click in the panel."""
        do = d.get("do") if d.get("t") == "notice" else "list"
        if do in ("stop", "start"):
            return self.switch(do == "start")
        if do in ("take", "no"):
            if o := next((o for o in self.offers() if o["id"] == d.get("id")), None):
                return self.take(o["id"], click=True) if do == "take" else self.leave(o)
        self.show()

    # ---- his words ---------------------------------------------------------
    def quick(self, text, window=None):
        if HERE.search(text):
            return None
        original = text
        raw, text = " ".join(re.findall(r"[\w']+", text.lower().replace("\u2019", "'"))), reflex.plain(text)
        no = {"no", "nope", "nah"}.intersection(raw.split())           # plain() drops it also after "Hey Terp", and a no must never set it up
        for act, rule in (("list", NOTICED), ("stop", STOP), ("clear", CLEAR), ("start", START)):
            if rule.fullmatch(text):
                return Sure(do="notice", act=act)
        if self.offered and time.time() - self.told_at < FRESH:
            if no and text.startswith("to ") and "no to " in raw:
                text = "no " + text
            # Strip a longer greeting only for an explicit refusal, never to set anything up.
            if greeting := GREETING.match(original):
                reply = original[greeting.end():].lower().replace("’", "'").rstrip(" .!")
                if LEAVE.fullmatch(reply):
                    text = reply
            for act, rule in (("take", TAKE), ("no", LEAVE)):
                if m := not (no and act == "take") and rule.fullmatch(text):
                    n = next((ORDER[x] for x in m.groups() if x), len(self.offered) == 1 and 1)         # "it" is only clear when there is one
                    if n and n <= len(self.offered):
                        step = Sure(do="notice", act=act, id=self.offered[n - 1])
                        step.heard = self.offered
                        return step
        return None

    def serve(self, step, window=None):
        if not isinstance(step, Sure) or not self.his():
            raise Trouble("only his own words can do that")
        act = step.get("act")
        if act == "stop":
            self.switch(False)
            return "Okay, I stopped noticing, and what I had counted is deleted. Say start noticing if you want it back."
        if act == "clear":
            held = self.lately(0)
            return "I could not delete all of it, because noticed.json is held by another program. Say it again in a moment." if held else "Okay, what I had noticed is deleted." + (" I go on noticing. Say stop noticing if you do not want that." if self.on() else "")
        if act == "start":
            self.switch(True)
            return "Okay, I notice again what you do often. I only offer it, under Memory in the panel, or when you ask what I have noticed."
        if not self.habits():
            return "Routines are switched off in the settings, so I have nothing to offer."
        offers = self.offers()
        if act in ("take", "no"):
            if not (o := next((o for o in offers if o["id"] == step.get("id")), None)):
                raise Trouble("that one is not on offer any more")
            if getattr(step, "heard", None) is not self.offered or time.time() - self.told_at >= FRESH:
                raise Trouble("please ask what I noticed again")
            return self.take(o["id"], spoken=self.spoken[o["id"]]) if act == "take" else self.leave(o)
        self.spoken = {o["id"]: self.spoken_mark(o) for o in offers}
        self.told_at, self.offered = time.time(), list(self.spoken)
        self.show(offers)
        if not self.on():
            return "I am not noticing anything. Say start noticing to switch it on."
        if not offers:
            return "Nothing yet that you ask for again and again. I only look at plain requests, such as opening an app."
        lines = [f"{text}. {about}" for text, about in map(self.told_of, offers)]
        how = ' Say "set it up" or "no to that one".' if len(offers) == 1 else ' Say "set up the first one", or "no to the second one".'
        return " ".join(lines if len(lines) == 1 else (f"{n}: {x}" for n, x in enumerate(lines, 1))) + how

    def told(self, step):
        return dict(stop="Stopped noticing", clear="Forgot what I noticed", start="Noticing again", take="Set it up", no="Not offered again").get(step.get("act"), "Told you what I noticed")

    def around(self):
        return ""                               # nobody needs to know it but him

    def stop(self):
        pass

    def close(self):
        self.off.set()
        if self.stuck:
            self.save()                         # another program held it, and what he wants forgotten may still stand there
        if self.writing:
            self.writing.join(2)
