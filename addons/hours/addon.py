"""How long each program was in front, by day. Off until he says yes to it.

Kept in hours.json in its own folder: per day the seconds of each program and when the first and the last of them were. Nothing else, so what was not
counted has no reason beside it. That file decides: when it is gone, because he had everything deleted, the count is over.
"""
import collections
import datetime
import json
import re
import threading
import time

from . import front

TICK, AWAY, SAVE, KEEP = 10, 120, 300, 30       # seconds between two looks, without a key or the mouse until he counts as away, and until it is written down; days
NAMES = dict(excel="Excel", winword="Word", powerpnt="PowerPoint", outlook="Outlook", olk="Outlook", onenote="OneNote", msaccess="Access", chrome="Chrome", msedge="Edge", firefox="Firefox", brave="Brave", opera="Opera", vivaldi="Vivaldi",
             code="VS Code", cursor="Cursor", devenv="Visual Studio", windowsterminal="Terminal", explorer="Explorer", notepad="Notepad", discord="Discord", slack="Slack", teams="Teams", zoom="Zoom", whatsapp="WhatsApp", telegram="Telegram",
             spotify="Spotify", steam="Steam", steamwebhelper="Steam", obs64="OBS", photoshop="Photoshop", illustrator="Illustrator", blender="Blender", resolve="DaVinci Resolve", javaw="Java", acrobat="Acrobat", mspaint="Paint",
             calculatorapp="Calculator", figma="Figma", notion="Notion", obsidian="Obsidian", claude="Claude", chatgpt="ChatGPT") | {"adobe premiere pro": "Premiere Pro", "ms-teams": "Teams", "whatsapp.root": "WhatsApp"}
WEEK = "monday tuesday wednesday thursday friday saturday sunday".split()
DAY = rf"(?P<day>today|yesterday|this week|(?:in |over )?the (?:last|past) (?:week|seven days|7 days)|(?:on )?(?:{'|'.join(WEEK)}))"
ONE = re.compile(rf"(?:how long|how much time) (?:was i|have i been|did i spend|have i spent|did i use|have i used) (?:in |on |with |using |working in )?(?:microsoft |google )?(?P<app>[\w.+ -]+?)(?: {DAY})?")
ALL = re.compile(rf"(?:where did (?:all )?my (?:time|hours) go|where has my time gone|(?:what|where) did i spend my time(?: on)?|(?:which|what) (?:program|app)s? did i (?:use|spend)(?: the)? (?:most|longest)(?: time in)?|(?:show me|what are) my hours)(?: {DAY})?")
ON = re.compile(r"(?:start |begin )?count(?:ing)? my hours|keep track of my hours")
OFF = re.compile(r"(?:stop counting|don't count|do not count|no longer count) my hours(?: anymore| any more)?")
FORGET = re.compile(r"(?:forget|delete|erase) (?:all )?(?:of )?my hours(?: (?:in|on|with) (?P<app>[\w.+ -]+))?")


def span(seconds):
    minutes = round(seconds / 60)
    h, m = divmod(minutes, 60)
    parts = [f"{n} {word}{'s' * (n != 1)}" for n, word in ((h, "hour"), (m, "minute")) if n]
    return " ".join(parts) or "less than a minute"


def spoken(key):
    return NAMES.get(key) or key[:1].upper() + key[1:]


def today():
    return datetime.date(*time.localtime(time.time())[:3])


def flat(text):
    return " ".join(re.sub(r"[^\w+]+", " ", str(text or "").casefold().removesuffix(".exe")).split())


class Addon:
    DO = {"hours"}
    PROMPT = """
    How long each program was in front, counted only after he switched it on. Programs only: it does not know websites, files or games in a browser.
    {"do":"hours","act":"all","day":"today"}  where his time went. "day" is today, yesterday, a weekday or week (the last seven days)
    {"do":"hours","act":"one","app":"Excel","day":"today"}  how long he was in that program
    {"do":"hours","act":"on"}  begins counting, he is asked first. "off" ends it, what was counted stays
    {"do":"hours","act":"forget"}  deletes what was counted, or with "app" only that program. He is asked first
    The user is told by itself. End with done and no expect.
    """

    def __init__(self, host):
        self.host, self.lock, self.over, self.wake = host, threading.RLock(), False, threading.Event()
        self.file = host.data / "hours.json"
        self.on, self.days, self.had, self.broken, self.dirty, self.saved = False, {}, False, False, False, time.monotonic()
        self.past = collections.deque(maxlen=2000)      # what was counted lately, to the minute and only in memory, for "forget the last ten minutes"
        self.last = None                        # when the last look was, if he was at a program that counts
        self.cuts = 0                           # how often something was forgotten
        if self.file.is_file():
            self.had = True
            try:
                kept = json.loads(self.file.read_text("utf-8"))
                self.days = {day: dict(first=float(x["first"]), last=float(x["last"]), apps={str(k): float(v) for k, v in x["apps"].items()}) for day, x in kept["days"].items() if datetime.date.fromisoformat(day)}
                self.on = kept["on"] is True
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                self.days, self.broken = {}, True
        self.before = max((d["last"] for d in self.days.values()), default=0)       # until then nobody knows any more what was when
        self.old()
        threading.Thread(target=self.watch, daemon=True).start()

    # ---- counting
    def watch(self):
        while not self.over:
            self.wake.wait(TICK if self.on else 3600)
            self.wake.clear()
            if not self.over:
                try:
                    self.look()
                except Exception as e:          # one bad look must not end the count. A window about which nobody can say whether it is private is not counted
                    self.host.log("look", went=type(e).__name__)

    def look(self):
        """One look. The time since the last one counts when he was at a program both times. So a stretch that touches a private window, the lock screen or a sleep is left out."""
        with self.lock:
            if self.had and not self.file.is_file():
                self.on, self.days, self.had, self.last = False, {}, False, None
                self.past.clear()
            self.old()
            if not self.on:
                return
        cuts, was, self.last = self.cuts, self.last, None
        key = self.at()                         # this may take a while
        with self.lock:
            was = was if cuts == self.cuts else None        # what lies before a "forget" does not come back
            now, wall = time.monotonic(), time.time()
            self.last = now if key and self.on else None
            if self.last is not None and was is not None and 0 < now - was <= 2.5 * TICK:
                self.add(key, now - was, wall)
            if self.dirty and now - self.saved > SAVE:
                self.save()

    def at(self):
        """The program he is at, or "" when nothing may be counted. The cheap questions come first."""
        if front.quiet() > AWAY or front.locked():
            return ""
        hwnd = front.window()
        if not hwnd or self.host.desktop.shy(hwnd):
            return ""
        return front.program(hwnd)

    def add(self, key, seconds, now):
        t = time.localtime(now)
        day, start = time.strftime("%Y-%m-%d", t), max(now - seconds, now - t.tm_hour * 3600 - t.tm_min * 60 - t.tm_sec)        # not from before midnight
        d = self.days.setdefault(day, dict(first=start, last=now, apps={}))
        d["apps"][key], d["first"], d["last"] = d["apps"].get(key, 0) + seconds, min(d["first"], start), max(d["last"], now)        # the clock may have been set back
        near = self.past[-1] if self.past else None
        if near and near["key"] == key and near["day"] == day and now - near["from"] < 60:
            near["to"], near["seconds"] = now, near["seconds"] + seconds
        else:
            if len(self.past) == self.past.maxlen:
                self.before = max(self.before, self.past[0]["to"])
            self.past.append(dict(key=key, day=day, seconds=seconds, to=now, **{"from": now - seconds}))
        self.dirty = True

    def old(self):
        """Days that are over the limit go, also while it is switched off."""
        first = (today() - datetime.timedelta(days=KEEP - 1)).isoformat()
        gone = [day for day in self.days if day < first]
        for day in gone:
            del self.days[day]
        if gone:
            self.save()

    def save(self):
        with self.lock:
            if self.had and not self.file.is_file():
                return                          # he had everything deleted. look() ends the count
            if not self.on and not self.days:
                self.file.unlink(missing_ok=True)
                self.had = False
            else:
                new = self.file.with_suffix(".new")
                new.write_text(json.dumps(dict(on=self.on, days=self.days), indent=1), "utf-8")
                new.replace(self.file)
                self.had = True
            self.dirty, self.saved = False, time.monotonic()

    # ---- what he can ask for
    def serve(self, step, window):
        act = str(step.get("act") or "all")
        do = dict(on=self.start, off=self.end, all=self.all, one=self.one, forget=self.drop).get(act)
        if do is None:
            raise RuntimeError(f"I cannot {act} your hours")
        with self.lock:
            if self.had and not self.file.is_file():        # deleted a moment ago
                self.on, self.days, self.had = False, {}, False
        return do(step)

    def start(self, step):
        if self.on:
            return "I am counting already."
        if not self.host.approve("Count how long you use each program", f"Its name and the time per day, for {KEEP} days, on this PC only. No titles, nothing from private windows"):
            return "I count nothing."
        with self.lock:
            self.on, self.last, self.broken = True, None, False
            self.kept()
        self.wake.set()
        return "I count from now on, while I am running. Ask me where your time went, or say stop counting my hours."

    def end(self, step):
        with self.lock:
            was, self.on, self.last = self.on, False, None
            self.kept()
        return ("I stopped counting." if was else "I was not counting.") + (" What I have so far stays until you say forget my hours." if self.days else "")

    def kept(self):
        """Written down, or said that it was not."""
        try:
            self.save()
        except OSError as e:
            raise RuntimeError(f"I could not write that down, so it will not last: {e.strerror}")

    def which(self, step):
        """The days he means, and how to say them."""
        said, now = flat(step.get("day") or "today").removeprefix("on "), today()
        if said == "today":
            return [now], "today"
        if said == "yesterday":
            return [now - datetime.timedelta(days=1)], "yesterday"
        if said in WEEK:
            return [now - datetime.timedelta(days=(now.weekday() - WEEK.index(said) - 1) % 7 + 1)], f"on {said.capitalize()}"
        if "week" in said or "seven" in said or "7" in said:
            return [now - datetime.timedelta(days=n) for n in range(7)], "in the last seven days"
        raise RuntimeError("I can tell you about today, yesterday, a weekday or the last seven days")

    def counted(self, step):
        days, says = self.which(step)
        with self.lock:
            have = [dict(d, apps=dict(d["apps"])) for day in days if (d := self.days.get(day.isoformat()))]
        return have, says

    def nothing(self, says):
        if self.on:
            return f"I counted nothing {says}."
        return ("What I had counted can no longer be read. " if self.broken else "") + (f"I have nothing {says}, and I am not counting now." if self.days else "I do not count your hours.") + " Say count my hours, and I begin."

    def tail(self, have):
        """From when to when it was counted, and how much is missing in between. Why is not known, so all reasons are said."""
        clock = lambda at: time.strftime("%H:%M", time.localtime(at))
        gap = sum(max(0, d["last"] - d["first"] - sum(d["apps"].values())) for d in have)
        return ((f" Counted from {clock(have[0]['first'])} to {clock(have[0]['last'])}." if len(have) == 1 else f" Counted on {len(have)} days.")
                + (f" Another {span(gap)} in between are not in it: no key or mouse was used, the PC was locked or asleep, I was not running, or it was something I leave alone or had to forget." if gap >= 120 else "")
                + ("" if self.on else " I am not counting now."))

    def all(self, step):
        have, says = self.counted(step)
        sums = collections.Counter()
        for d in have:
            for key, seconds in d["apps"].items():
                sums[spoken(key)] += seconds
        top = sums.most_common()
        if not top:
            return self.nothing(says)
        rest = f", and {len(top) - 5} more with {span(sum(s for _, s in top[5:]))}" if len(top) > 5 else ""
        return f"{says[:1].upper() + says[1:]}: " + ", ".join(f"{name} {span(s)}" for name, s in top[:5]) + rest + "." + self.tail(have)

    def keys(self, app):
        """The programs that go by this name: those he was in, and those it knows."""
        want = re.sub(r"^(?:microsoft|google|adobe) (?=.)", "", flat(app))
        with self.lock:
            every = set(NAMES).union(*(d["apps"] for d in self.days.values()))
        return {key for key in every if want and want in (flat(key), flat(spoken(key)))}

    def one(self, step):
        if not flat(step.get("app")):
            raise RuntimeError("say which program")
        have, says = self.counted(step)
        if not have:
            return self.nothing(says)
        keys = self.keys(step["app"])
        name = spoken(min(keys)) if keys else " ".join(str(step["app"]).split())[:40]
        seconds = sum(s for d in have for key, s in d["apps"].items() if key in keys)
        return (f"{span(seconds).capitalize()} in {name} {says}." if seconds else f"I counted no time in {name} {says}. A website counts for its browser.") + self.tail(have)

    def drop(self, step):
        """All of it, or one program. Counting goes on if it was on."""
        app = flat(step.get("app"))
        keys = self.keys(app) if app else set()
        with self.lock:
            n = sum(not app or bool(keys & set(d["apps"])) for d in self.days.values())
        name = spoken(min(keys)) if keys else str(step.get("app") or "")[:40]
        if not n:
            return f"I have no hours in {name}." if app else "There are no hours to forget."
        if not self.host.approve(f"Forget your hours in {name}" if app else "Forget all your hours", f"{n} day{'s' * (n != 1)}. It cannot be undone"):
            return "Nothing was forgotten."
        with self.lock:
            for day, d in list(self.days.items()):
                d["apps"] = {key: s for key, s in d["apps"].items() if app and key not in keys}
                if not d["apps"]:
                    del self.days[day]
            left = [x for x in self.past if app and x["key"] not in keys]
            self.past.clear()
            self.past.extend(left)
            self.last = None
            self.cuts += 1
            self.kept()
        return (f"Your hours in {name} are gone." if app else "Your hours are gone.") + (" I go on counting from now. Say stop counting my hours to end that." if self.on else "")

    def wipe(self, since):
        """ "Forget the last ten minutes" and "delete everything". What it no longer knows to the minute, from before its last start, goes with the whole day."""
        with self.lock:
            day = time.strftime("%Y-%m-%d", time.localtime(max(since, 0)))
            for x in [x for x in self.past if x["to"] > since]:
                if d := self.days.get(x["day"]):
                    d["apps"][x["key"]] = d["apps"].get(x["key"], 0) - x["seconds"]
                    d["last"] = min(d["last"], max(x["from"], d["first"]))
                self.past.remove(x)
            self.cuts += 1
            for name, d in list(self.days.items()):
                d["apps"] = {key: s for key, s in d["apps"].items() if s > .5}
                if name > day or not d["apps"] or since < self.before and name == day and d["last"] > since:
                    del self.days[name]
            self.last = None
            self.save()

    def quick(self, text, window):
        if ON.fullmatch(text):
            return dict(do="hours", act="on")
        if OFF.fullmatch(text):
            return dict(do="hours", act="off")
        if m := FORGET.fullmatch(text):
            return dict(do="hours", act="forget", **({"app": m["app"]} if m["app"] else {}))
        if m := ALL.fullmatch(text):
            return dict(do="hours", act="all", day=m["day"] or "today")
        if (m := ONE.fullmatch(text)) and self.keys(m["app"]):         # "how long was I in the meeting" is for somebody else
            return dict(do="hours", act="one", app=m["app"], day=m["day"] or "today")
        return None

    def way_back(self, step):
        """A look changes nothing, so "undo that" is about what was done before it."""
        return {} if step.get("act") not in ("on", "off", "forget") else None

    def told(self, step):
        return dict(on="Counts your hours", off="Stopped counting", forget="Your hours").get(step.get("act"), "Looked at your hours")

    def close(self):
        self.over = True
        self.wake.set()
        if self.dirty:
            self.save()
