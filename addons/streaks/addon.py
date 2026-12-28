"""Habits the user asked to have counted: how often, and how many days in a row.

A day is a date on the user's own calendar, never a number of hours, so summer time cannot break a streak. It ends at four in the morning: who goes
for a run and says so at half past midnight means the day that was. A PC whose clock was set back finds days that are still to come. They stay, they
belong to the streak they touch, and the user hears that the clock looks wrong.

store.py keeps the file, spoken.py understands short sentences without a model.
"""
import copy
import datetime
import re
import threading
import time
import unicodedata

from . import spoken
from .store import Store

ENDS = 4                                        # the hour at which a new day begins. "day ends at" in the file changes it
FRESH = 120                                     # seconds "take that back" is about the last change here. A game says the same, so not for long
MOST = 100                                      # more at once was misheard
WEEKDAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
SPANS = {"today": "today", "yesterday": "yesterday", "week": "this week", "last week": "last week", "month": "this month", "last month": "last month", "year": "this year", "all": "in total"}
ONE = datetime.timedelta(days=1)
now = datetime.datetime.now                     # the test puts its own clock here


def date(text):
    """A date as it stands in the file, or ValueError."""
    day = datetime.date.fromisoformat(text)
    if day.isoformat() != text or not 2000 <= day.year < 9000:
        raise ValueError(text)
    return day


def sound(data):
    """Is the file whole? One wrong entry is enough: better put aside and said than counted wrong."""
    for name, habit in data["habits"].items():
        if "since" in habit:                    # a habit written in by hand may do without
            date(habit["since"])
        if not name.strip() or not all(date(day) and type(n) is int and n >= 0 for day, n in habit["days"].items()):
            return False
    return True


def tidy(name):
    """A name as it is kept: "My  Running" is "running"."""
    text = "".join(" " if unicodedata.category(c)[0] in "CZ" else c for c in unicodedata.normalize("NFC", name if isinstance(name, str) else ""))
    return re.sub(r"^(?:my|the) (?=\S)", "", " ".join(text.casefold().split()))


def stems(name):
    """What a sentence has to say to mean this habit. "Push-ups" written by hand is "push ups" when it is said."""
    return spoken.content(" ".join(re.sub(r"[^\w' ]+", " ", tidy(name)).split()))[0]


def many(n, what="day"):
    return f"{n} {what}{'s' * (n != 1)}"


def big(text):
    return text[:1].upper() + text[1:]


def days_of(habit):
    """Its days. A 0 that somebody wrote by hand is a day on which it was not done."""
    return {date(day): n for day, n in habit["days"].items() if n}


def row(days, today):
    """How many days in a row it is now, and the last of them. A day that is not over yet breaks nothing."""
    last = today if today in days else today - ONE
    if last not in days:
        return 0, None
    first = last
    while first - ONE in days:
        first -= ONE
    while last + ONE in days:                   # counted before the clock was set back
        last += ONE
    return (last - first).days + 1, last


def longest(days):
    best = n = 0
    for day in sorted(days):
        n = n + 1 if day - ONE in days else 1
        best = max(best, n)
    return best


class Addon:
    DO = {"streaks"}
    PROMPT = """
    Counts habits the user asked to have tracked, and their streaks. Routines, reminders and watching for something are "habit", not this.
    {"do":"streaks","act":"start","name":"running"}  only when they ask to track a habit, never because they mention doing something
    {"do":"streaks","act":"done","name":"water","n":2,"day":"yesterday"}  they did it. "n" is how many times, never minutes, miles or pages. "day" is today, yesterday, a weekday that was, or 2026-12-24
    {"do":"streaks","act":"show","name":"reading","span":"week"}  the streak, or with "span" how often: today, yesterday, week, last week, month, last month, year, all. Without "name": every habit
    {"do":"streaks","act":"less","name":"running","day":"today"}  they did not do it that day after all
    {"do":"streaks","act":"undo"}  takes back the last thing counted here. With "name": the last one of that habit
    {"do":"streaks","act":"drop","name":"running"}  stops tracking it and deletes its days. The user is asked by itself
    The answer is told by itself. End with done and no expect.
    """

    def __init__(self, host):
        self.host, self.lock, self.known, self.note, self.past = host, threading.RLock(), {}, "", []
        self.marks, self.did = 0, None          # each change has a number; did: the one that the last step made
        self.store = Store(host, "habits", {"about": "Habits counted by TerpPilot's add-on streaks: each day, and how often. A new day begins at the hour below.", "day ends at": ENDS, "habits": {}}, sound)
        try:
            self.load()
        except RuntimeError as e:               # held by another program: it is read again at the next request
            host.log("trouble", why=e)

    # ---- the file -------------------------------------------------------------
    def load(self):
        """The file is read every time, so what the user changes in it by hand counts."""
        with self.lock:
            data, note = self.store.read()
            if note:                            # kept in the file until the user has heard it, also when that is after a restart
                data["tell the user"] = " ".join(x for x in (data.get("tell the user"), note) if isinstance(x, str))
                self.store.write(data)
            return self.remember(data)

    def remember(self, data):
        self.known = {name: stems(name) for name in data["habits"]}
        note = data.get("tell the user")
        self.note = note[:500] if isinstance(note, str) else ""
        return data

    def change(self, name, habit, was, said):
        """Puts one habit in the place of what it was, or deletes it with None. was: as it was when this was decided. A question to the user takes time, and what came in between is not lost."""
        with self.lock:
            data = self.load()
            if data["habits"].get(name) != was:
                raise RuntimeError(f"{name} was changed in the meantime, so I left it as it is")
            if habit is None:
                data["habits"].pop(name, None)
            else:
                data["habits"][name] = habit
            self.store.write(data, forget=habit is None)
            data = self.load()
            if data["habits"].get(name) != habit:
                raise RuntimeError("the file with your habits is not as I left it, so look at it before you count on this")
            self.past = [*self.past[-49:], dict(name=name, was=was, now=copy.deepcopy(habit), said=said, at=time.monotonic(), mark=self.marks + 1)]
            self.marks = self.did = self.marks + 1

    # ---- days -----------------------------------------------------------------
    def today(self, data):
        """The date of the day that is going on, and whether that is still the one before midnight."""
        at, ends = now(), self.ends(data)
        if at.year < 2026:
            raise RuntimeError(f"this PC's clock says {at.year}, so I do not know what day it is")
        return at.date() - ONE * (at.hour < ends), at.hour < ends

    @staticmethod
    def ends(data):
        hour = data.get("day ends at")
        return hour if type(hour) is int and 0 <= hour <= 12 else ENDS

    def day(self, said, today, late=False):
        """late: it is after midnight and still the day before. Then its weekday is that day and not the one a week ago, and so is the date on the calendar."""
        said = " ".join(str(said or "today").casefold().split())
        if said in ("today", "yesterday"):
            return today - ONE * (said == "yesterday")
        if said.removeprefix("last ") in WEEKDAYS:
            back = (today.weekday() - WEEKDAYS.index(said.removeprefix("last "))) % 7
            if late and said == WEEKDAYS[today.weekday()]:
                return today
            return today - ONE * (back or 7)    # "Monday" on a Monday is the last one: today would be called today
        try:
            day = date(said)
        except ValueError:
            raise RuntimeError(f"I do not know which day {said[:40]} is") from None
        if late and day == today + ONE:
            return today
        if day > today:
            raise RuntimeError("that day is still to come, and I only count what is done")
        return day

    @staticmethod
    def named(day, today):
        """How a day is called out loud."""
        return "today" if day == today else "yesterday" if day == today - ONE else f"{day:%A}, {day.day} {day:%B}" + f" {day.year}" * (day.year != today.year)

    # ---- what is asked for ----------------------------------------------------
    def serve(self, step, window):
        act = str(step.get("act") or "show")
        if act not in ("start", "done", "show", "less", "undo", "drop"):
            raise RuntimeError(f"streaks cannot {act[:40]}")
        self.did = None
        with self.lock:
            data = self.load()
        said = getattr(self, act)(step, data)
        if self.note:                           # what went wrong with the file comes first, once
            said = f"{self.note} {said}"
            try:
                with self.lock:
                    data = self.load()
                    data.pop("tell the user", None)
                    self.store.write(data)
                    self.remember(data)
            except RuntimeError as e:           # what was asked for is done all the same. Then they hear it twice
                self.host.log("trouble", why=e)
        return said

    def find(self, step, data):
        """The habit that is meant. "my run" finds "running"."""
        name = tidy(step.get("name"))
        if not name:
            raise RuntimeError("say which habit")
        got = name if name in data["habits"] else spoken.which(re.sub(r"[^\w' ]+", " ", name), self.known)
        if not got:
            raise RuntimeError(f"I am not tracking {name[:40]}" + (f", only {', '.join(list(self.known)[:8])}" if self.known else " or anything else yet") + ". Say track and its name to start")
        return got, data["habits"][got]

    def start(self, step, data):
        name = tidy(step.get("name"))
        words = stems(name)
        if not re.search(r"\w", name) or not words:
            raise RuntimeError("it needs a name, such as running")
        if len(name) > 40:
            raise RuntimeError("that is too long for the name of a habit")
        there = next((x for x in self.known if x == name or self.known[x] == words), None)
        if there:
            return f"I am tracking {there} already. {self.streak(there, data)}"
        today, _ = self.today(data)
        self.change(name, dict(since=today.isoformat(), days={}), None, f"I do not track {name} any more")
        return f"Tracking {name}. Tell me when you have done it."

    def done(self, step, data):
        name, habit = self.find(step, data)
        n, (today, late) = self.times(step.get("n", 1)), self.today(data)
        day = self.day(step.get("day"), today, late)
        new = copy.deepcopy(habit)
        new["days"][day.isoformat()] = total = habit["days"].get(day.isoformat(), 0) + n
        new["days"] = dict(sorted(new["days"].items()))
        called = self.named(day, today)
        self.change(name, new, habit, f"{big(name)} stands at {total - n} for {day:%A} again")
        data["habits"][name] = new
        if late and day >= today - ONE:         # after midnight "today" could be either, so the day is called by its name
            called = f"{day:%A}" + f", because it is not yet {self.ends(data)} in the morning" * (day == today)
        out = [f"Counted {name} for {called}."] + [f"That makes {total} that day." if day != today else f"That makes {total} so far."] * (total > 1)
        length, _ = row(days_of(new), today)
        if length > 1:
            out.append(f"{length} days in a row.")
        return " ".join(out + self.clock(new, today))

    @staticmethod
    def times(n):
        try:
            whole = int(str(n))
        except ValueError:
            whole = 0
        if not 1 <= whole <= MOST:
            raise RuntimeError(f"I count how many times, from 1 to {MOST}, and not {str(n)[:20]}")
        return whole

    @staticmethod
    def clock(habit, today):
        ahead = sum(day > today for day in days_of(habit))
        return [f"{many(ahead)} in my list {'is' if ahead == 1 else 'are'} still to come by this PC's clock, so the clock may be wrong. I kept {'it' if ahead == 1 else 'them'}."] if ahead else []

    def streak(self, name, data):
        """One habit in a sentence or two."""
        today, _ = self.today(data)
        days = days_of(data["habits"][name])
        if not days:
            return f"{big(name)}: nothing counted yet."
        (length, last), best = row(days, today), longest(days)
        if length:
            text = f"{big(name)}: {many(length)} in a row" + (", today included." if today in days else ". Today is still open.")
        elif before := [day for day in days if day < today]:
            text = f"{big(name)}: no streak right now. The last time was {self.named(max(before), today)}."
        else:
            text = f"{big(name)}: I cannot tell the streak."
        return " ".join([text] + [f"The longest was {many(best)}."] * (best > length and best > 1) + self.clock(data["habits"][name], today))

    def show(self, step, data):
        if not step.get("name"):
            if not data["habits"]:
                return "I am not tracking any habit yet. Say track running, or whatever it is."
            if step.get("span"):
                lines = [self.often(name, step, data) for name in data["habits"]]
            else:
                lines = [self.streak(name, data) for name in data["habits"]]
            return "\n".join(lines[:12] + [f"And {len(lines) - 12} more."] * (len(lines) > 12))
        name, _ = self.find(step, data)
        return self.often(name, step, data) if step.get("span") else self.streak(name, data)

    def often(self, name, step, data):
        span, (today, _) = str(step["span"]).casefold().removeprefix("this ").strip(), self.today(data)
        if span not in SPANS:
            raise RuntimeError(f"I can count {', '.join(SPANS)}, not {span[:40]}")
        habit = data["habits"][name]
        monday, first = today - ONE * today.weekday(), today.replace(day=1)
        end = {"yesterday": today - ONE, "last week": monday - ONE, "last month": first - ONE}.get(span, today)
        begin = {"today": today, "yesterday": end, "week": monday, "last week": monday - 7 * ONE, "month": first, "last month": end.replace(day=1), "year": today.replace(month=1, day=1)}.get(span)
        days = days_of(habit)
        inside = {day: n for day, n in days.items() if day <= end and (begin is None or day >= begin)}
        total = sum(inside.values())
        text = f"{big(name)}: {('not once', 'once', 'twice')[total] if total < 3 else f'{total} times'} {SPANS[span]}" + (f", on {many(len(inside))}." if total > len(inside) and span not in ("today", "yesterday") else ".")
        since = min([*days, *(date(habit[x]) for x in ("since",) if x in habit)], default=None)
        if begin and since and since > begin:             # "twice this month" is no answer when it only began yesterday
            text += f" I have only counted it since {self.named(since, today)}."
        return " ".join([text] + self.clock(habit, today))

    def less(self, step, data):
        name, habit = self.find(step, data)
        today, late = self.today(data)
        day = self.day(step.get("day"), today, late)
        had, called = habit["days"].get(day.isoformat(), 0), self.named(day, today)
        if late and day >= today - ONE:
            called = f"{day:%A}"
        if not had:
            return f"There is nothing counted for {name} {called}."
        n = had if step.get("n") is None else min(had, self.times(step["n"]))
        if not self.host.approve(f"Take {f'{n} of {had} ' * (had > n)}{name} off {called}" + f", all {had}" * (had == n > 1), name):
            return f"Left as it was. {big(name)} stands at {had} for {called}."
        new = copy.deepcopy(habit)
        new["days"].pop(day.isoformat())
        if had > n:
            new["days"] = dict(sorted({**new["days"], day.isoformat(): had - n}.items()))
        self.change(name, new, habit, f"{big(name)} stands at {had} for {day:%A} again")
        return f"{big(name)} stands at {had - n} for {called} now."

    def drop(self, step, data):
        name, habit = self.find(step, data)
        had = len(days_of(habit))
        if had and not self.host.approve(f"Stop tracking {name} and delete its {many(had)}", name):
            return f"Still tracking {name}."
        self.change(name, None, habit, f"{big(name)} is tracked again" + f", with its {many(had)}" * bool(had))
        return f"Stopped tracking {name}." + f" Its {many(had)} {'is' if had == 1 else 'are'} deleted." * bool(had)

    def undo(self, step, data):
        """The last change, or the last one of one habit. Only while it is still as that change left it."""
        if step.get("mark") and (not self.past or self.past[-1]["mark"] != step["mark"]):
            raise RuntimeError("something else was changed there since, so I left it")
        want = tidy(step.get("name"))
        gone = {x["name"]: stems(x["name"]) for x in self.past}
        want = want and (want if want in gone else spoken.which(want, gone) or want)
        last = next((x for x in reversed(self.past) if want in ("", x["name"])), None)
        if last is None:
            raise RuntimeError(f"there is nothing{f' about {want[:40]}' if want else ''} to take back since I started. To take a day off, say I did not do it, and which day")
        rest = [x for x in self.past if x is not last]
        self.change(last["name"], copy.deepcopy(last["was"]), last["now"], "")
        self.past, self.did = rest, None        # taking back is not one more thing to take back
        return f"Took that back. {last['said']}."

    # ---- for TerpPilot --------------------------------------------------------
    def way_back(self, step):
        """For "undo that", asked right after each step: exactly what that one changed, and nothing when it changed nothing. {} for what only looked."""
        return dict(do="streaks", act="undo", mark=self.did) if self.did else {} if step.get("act") == "show" else None

    def quick(self, text, window):
        if text == "take that back":            # TerpPilot's own undo hears it first. It gets here only when that one has nothing
            return dict(do="streaks", act="undo") if self.past and time.monotonic() - self.past[-1]["at"] < FRESH else None
        step = spoken.step(text, self.known)
        if step and step["act"] == "undo" and not any(x["name"] == step["name"] and time.monotonic() - x["at"] < FRESH for x in self.past):
            return None                         # "undo my writing" is then about a text
        return step and dict(do="streaks", **step)

    def around(self):
        return f"Tell the user about their habits: {self.note}" if self.note else ""        # nothing else: what they do all day need not go to the model with every request

    def told(self, step):                       # the name of it is enough: after a no nothing was stopped
        return dict(start="Tracking a habit", done="Counted a habit", show="Looked at your habits", less="Your counted habits", undo="Took back the last count", drop="Your tracked habits").get(step.get("act"), "Your habits")
