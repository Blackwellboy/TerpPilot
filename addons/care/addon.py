"""Things that come round again: when they were last done, and when they are due.

TerpPilot has two neighbours of this, and it takes nothing from them. A reminder rings at a time of the clock, whether the plants were watered yesterday or not. The
add-on streaks counts how many days in a row. Here the next time is counted from the day it was really done, however late that was, and nothing rings.

Everything is a date on the user's own calendar, never a number of hours. store.py keeps the file, spoken.py understands short sentences without a model.
"""
import calendar
import copy
import datetime
import re
import threading
import unicodedata

from . import spoken
from .store import Store

WEEKDAYS = spoken.DAYS.split("|")
UNITS = ("days", "weeks", "months", "years")
LONGEST = dict(days=3650, weeks=520, months=120, years=10)
MOST = 200
SOON = 7                                        # days ahead that "what is due" looks
ONE = datetime.timedelta(days=1)
MEDICINE = re.compile(r"(?i)\b(?:medic(?:ine|ation|ines|ations|al)|meds?|pills?|tablets?|capsules?|dos(?:e|es|ing|age)|insulin|inhalers?|injections?|inject|vitamins?|antibiotics?|vaccin\w*|jabs?|prescriptions?|painkillers?|ibuprofen|aspirin|paracetamol|"
                      r"contracepti\w*|chemo\w*|dialysis|infusions?|eye ?drops|blood (?:sugar|pressure|test)|worming|wormer|dewormer|flea (?:treatment|drops))\b")
now = datetime.datetime.now                     # the test puts its own clock here


def date(text):
    """A date as it stands in the file, or ValueError."""
    day = datetime.date.fromisoformat(text)
    if day.isoformat() != text or not 1990 <= day.year < 9000:
        raise ValueError(text)
    return day


def sound(data):
    """Is the file whole? One wrong entry is enough: better put aside and said than counted wrong."""
    for name, thing in data["things"].items():
        n, unit = thing["every"], thing["unit"]
        if not name.strip() or n is not None and (type(n) is not int or unit not in UNITS or not 1 <= n <= LONGEST[unit]) or not isinstance(thing["done"], list) or not all(date(x) for x in thing["done"]):
            return False
    return True


def tidy(name):
    """A name as it is kept: "The  Car Service." is "car service"."""
    text = "".join(" " if unicodedata.category(c)[0] in "CZ" else c for c in unicodedata.normalize("NFC", name if isinstance(name, str) else ""))
    return re.sub(r"^(?:my|the|our|to) (?=\S)", "", " ".join(text.casefold().split()).strip(" .!?,"))


def stems(name):
    return spoken.content(" ".join(re.sub(r"[^\w' ]+", " ", tidy(name)).split()))


def many(n, what):
    return f"{n} {what}{'s' * (n != 1)}"


def big(text):
    return text[:1].upper() + text[1:]


def later(day, n, unit):
    """The day n units after this one. A month after 31 January is the last day of February."""
    if unit in ("days", "weeks"):
        return day + ONE * n * (7 if unit == "weeks" else 1)
    month = day.year * 12 + day.month - 1 + n * (12 if unit == "years" else 1)
    year, month = month // 12, month % 12 + 1
    return datetime.date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def interval(thing):
    n, unit = thing["every"], thing["unit"]
    return "" if n is None else f"every {unit[:-1]}" if n == 1 else f"every {n} {unit}"


def named(day, today):
    """How a day is called out loud."""
    if abs((day - today).days) < 2:
        return ("yesterday", "today", "tomorrow")[(day - today).days + 1]
    return f"{day:%A}, {day.day} {day:%B}" + f" {day.year}" * (day.year != today.year)


class Addon:
    DO = {"care"}
    PROMPT = """
    When a recurring chore was last done, and when it is due, counted from that day. "Remind me" is a timer or "habit". Never medicine.
    {"do":"care","act":"start","name":"water the plants","every":10,"unit":"days","last":"2026-12-20"}  only when asked to keep track. Never guess "every" or "last": leave them out. Also changes "every"
    {"do":"care","act":"done","name":"water the plants","day":"yesterday"}  or monday, "3 weeks ago", 2026-12-24
    {"do":"care","act":"show","name":"car service"}  without "name": everything
    {"do":"care","act":"due","within":30}  days
    {"do":"care","act":"less","name":"car service","day":"today"}  not done that day after all. "drop" forgets all of it
    The answer is told by itself: done, no expect.
    """

    def __init__(self, host):
        self.host, self.lock, self.known, self.past, self.marks, self.did = host, threading.RLock(), {}, [], 0, None
        self.store = Store(host, "care", {"about": "Kept by TerpPilot's add-on care: what comes round again, how often, and the days on which it was done.", "things": {}}, sound)
        self.note = ""
        try:
            self.load()
        except RuntimeError as e:               # held by another program: it is read again at the next request
            host.log("trouble", why=e)

    # ---- the file -------------------------------------------------------------
    def load(self):
        """Read every time, so what the user changes in it by hand counts."""
        with self.lock:
            data, note = self.store.read()
            if note:
                self.store.write(data)
                self.note = f"{self.note} {note}".strip()
            self.known = {name: stems(name) for name in data["things"]}
            return data

    def change(self, name, thing, was, said):
        """Puts one thing in the place of what it was, or forgets it with None. was: as it was when this was decided. A question takes time, and what came in between is not lost."""
        with self.lock:
            data = self.load()
            if data["things"].get(name) != was:
                raise RuntimeError(f"{name} was changed in the meantime, so I left it as it is")
            if thing is None:
                data["things"].pop(name, None)
            else:
                data["things"][name] = thing
            self.store.write(data, forget=thing is None)
            self.load()
            self.marks += 1
            self.did = self.marks
            self.past = [*self.past[-49:], dict(mark=self.did, name=name, was=copy.deepcopy(was), now=copy.deepcopy(thing), said=said)]

    def serve(self, step, window):
        act = str(step.get("act") or "due")
        if act not in ("start", "done", "show", "due", "less", "drop", "undo"):
            raise RuntimeError(f"care cannot {act[:40]}")
        self.did = None
        said = getattr(self, f"do_{act}")(step, self.load())
        note, self.note = self.note, ""         # what went wrong with the file comes first, once
        return f"{note} {said}".strip()

    # ---- days -----------------------------------------------------------------
    @staticmethod
    def today():
        at = now()
        if at.year < 2026:
            raise RuntimeError(f"this PC's clock says {at.year}, so I do not know what day it is")
        return at.date()

    @staticmethod
    def day(said, today):
        said = " ".join(str(said or "today").casefold().split()).removeprefix("on ")
        plain = said.removeprefix("last ")
        if said in ("today", "yesterday"):
            return today - ONE * (said == "yesterday")
        if plain in WEEKDAYS:                   # on a Monday "Monday" is the one a week ago: today would be called today
            return today - ONE * ((today.weekday() - WEEKDAYS.index(plain)) % 7 or 7)
        if m := spoken.AGO.fullmatch(said):
            n = int(m["n"]) if m["n"].isdecimal() else spoken.NUMBERS[m["n"]]
            return later(today, -n, m["unit"] + "s")
        try:
            day = date(said)
        except ValueError:
            raise RuntimeError(f"I do not know which day {said[:40]} is") from None
        if day > today:
            raise RuntimeError("that day is still to come, and I only note what is done")
        return day

    @staticmethod
    def times(thing, today):
        """The last day it was done, the day it is due, and how many days lie in the future because a clock was wrong."""
        days = sorted(map(date, thing["done"]))
        past = [x for x in days if x <= today]
        last = past[-1] if past else None
        return last, last and thing["every"] and later(last, thing["every"], thing["unit"]) or None, len(days) - len(past)

    def line(self, name, thing, today):
        """One thing in a sentence or two."""
        last, due, ahead = self.times(thing, today)
        out = f"{big(name)}: " + (f"last done {named(last, today)}" + f", {many((today - last).days, 'day')} ago" * ((today - last).days > 1) if last else "I do not know when it was last done") + "."
        if due:
            out += f" It comes {interval(thing)}, so it " + (f"was due {named(due, today)}, {many((today - due).days, 'day')} ago" if due < today else f"is due {named(due, today)}" + f", in {many((due - today).days, 'day')}" * ((due - today).days > 1)) + "."
        elif thing["every"]:
            out += f" It comes {interval(thing)}. Tell me when you do it, and I count from there."
        if ahead:
            out += f" {many(ahead, 'day')} in my list {'is' if ahead == 1 else 'are'} still to come by this PC's clock, so I did not count {'it' if ahead == 1 else 'them'}."
        return out

    # ---- what is asked for ----------------------------------------------------
    def find(self, step, data):
        """The thing that is meant. "the filter" finds "change the furnace filter" when there is only one."""
        name = tidy(step.get("name"))
        if not name:
            raise RuntimeError("say what")
        if name in data["things"]:
            return name, data["things"][name]
        got = spoken.which(re.sub(r"[^\w' ]+", " ", name), self.known)
        words = stems(name) - spoken.CARRY
        near = [got] if got else [x for x, has in self.known.items() if words and words <= has]
        if len(near) != 1:
            names = near or list(self.known)
            raise RuntimeError(f"more than one fits: {', '.join(near[:6])}" if near else f"I keep nothing about {name[:40]}" + (f", only {', '.join(names[:8])}" + f" and {len(names) - 8} more" * (len(names) > 8) if names else " or anything else yet") + ". Say keep track of it to start")
        return near[0], data["things"][near[0]]

    @staticmethod
    def often(step):
        """(3, "months") or (None, "days")."""
        if step.get("every") is None:
            return None, "days"
        unit = str(step.get("unit") or "").casefold().strip()
        unit += "s" * (not unit.endswith("s"))
        if unit not in UNITS:
            raise RuntimeError("I can count days, weeks, months and years, and nothing else such as miles")
        try:
            n = int(str(step["every"]))
        except ValueError:
            n = 0
        if not 1 <= n <= LONGEST[unit]:
            raise RuntimeError(f"say how many {unit}, a whole number from 1 to {LONGEST[unit]}")
        return n, unit

    def do_start(self, step, data):
        name, today = tidy(step.get("name")), self.today()
        words = stems(name)
        if not re.search(r"\w", name) or not words:
            raise RuntimeError("it needs a name, such as water the plants")
        if len(name) > 60:
            raise RuntimeError("that name is too long. Say it in a few words")
        if MEDICINE.search(name):
            raise RuntimeError("I keep no medicine or treatment here. For that go by what the doctor or the pharmacy wrote, and set a reminder that rings")
        (n, unit), last = self.often(step), self.day(step["last"], today) if step.get("last") else None
        there = next((x for x in self.known if x == name or self.known[x] == words), None)
        if there is None and len(data["things"]) >= MOST:
            raise RuntimeError(f"I keep {MOST} things, and that is the most")
        old = data["things"].get(there) if there else None
        new = copy.deepcopy(old) if old else dict(every=n, unit=unit, done=[])
        if n is not None:
            new.update(every=n, unit=unit)
        if last:
            new["done"] = sorted({*new["done"], last.isoformat()})
        if new == old:
            return f"I keep that already. {self.line(there, old, today)}"
        self.change(there or name, new, old, f"{big(there)} is as it was before" if there else f"I do not keep track of {name} any more")
        return ("Changed. " if there else "I keep track of it. ") + self.line(there or name, new, today) + " I do not ring by myself: ask me what is due." * (not there)

    def do_done(self, step, data):
        (name, thing), today = self.find(step, data), self.today()
        day = self.day(step.get("day"), today)
        if day.isoformat() in thing["done"]:
            return f"That is noted for {named(day, today)} already. {self.line(name, thing, today)}"
        new = dict(thing, done=sorted([*thing["done"], day.isoformat()]))
        self.change(name, new, thing, f"{big(name)} is not noted for {named(day, today)} any more")
        return f"Noted for {named(day, today)}. {self.line(name, new, today)}"

    def do_show(self, step, data):
        today = self.today()
        if step.get("name"):
            return self.line(*self.find(step, data), today)
        lines = [self.line(name, thing, today) for name, thing in data["things"].items()]
        return "\n".join(lines[:12] + [f"And {len(lines) - 12} more."] * (len(lines) > 12)) or "I keep track of nothing yet. Say for example: keep track of when I water the plants, every ten days."

    def do_due(self, step, data):
        today = self.today()
        try:
            within = SOON if step.get("within") is None else int(str(step["within"]))
        except ValueError:
            within = -1
        if not 0 <= within <= 3650:
            raise RuntimeError("say within how many days")
        if not data["things"]:
            return self.do_show({}, data)
        rows = [(name, *self.times(thing, today)) for name, thing in data["things"].items()]
        dated = sorted((due, name) for name, _, due, _ in rows if due)
        over, soon = [x for x in dated if x[0] <= today], [x for x in dated if 0 < (x[0] - today).days <= within]
        out = ["Due now: " + "; ".join(name + (f", since {named(due, today)}" if due < today else ", today") for due, name in over[:12]) + f"; and {len(over) - 12} more" * (len(over) > 12) + "."] if over else ["Nothing is due now."]
        if soon:
            out.append(f"In the next {many(within, 'day')}: " + "; ".join(f"{name}, {named(due, today)}" for due, name in soon[:12]) + f"; and {len(soon) - 12} more" * (len(soon) > 12) + ".")
        elif not over and dated:
            out.append(f"The next is {dated[0][1]}, {named(dated[0][0], today)}.")
        unknown = [name for name, last, _, _ in rows if not last and data["things"][name]["every"]]
        if unknown:                             # not due and not undue: nobody told me
            out.append(f"I do not know when you last did {many(len(unknown), 'thing')}: {', '.join(unknown[:6])}" + f" and {len(unknown) - 6} more" * (len(unknown) > 6) + ".")
        if ahead := [name for name, _, _, n in rows if n]:
            out.append(f"By this PC's clock some days noted for {', '.join(ahead[:4])} are still to come, so I did not count them.")
        return " ".join(out)

    def do_less(self, step, data):
        (name, thing), today = self.find(step, data), self.today()
        day = self.day(step.get("day"), today)
        if day.isoformat() not in thing["done"]:
            return f"Nothing is noted for {name} {named(day, today)}. {self.line(name, thing, today)}"
        if not self.host.approve(f"Take {name} off {named(day, today)}", name):
            return "Left as it was."
        new = dict(thing, done=[x for x in thing["done"] if x != day.isoformat()])
        self.change(name, new, thing, f"{big(name)} is noted for {named(day, today)} again")
        return self.line(name, new, today)

    def do_drop(self, step, data):
        name, thing = self.find(step, data)
        if not self.host.approve(f"Forget {name} and the {many(len(thing['done']), 'day')} noted for it", name):
            return f"I still keep track of {name}."
        self.change(name, None, thing, f"I keep track of {name} again")
        return f"I do not keep track of {name} any more."

    def do_undo(self, step, data):
        last = self.past[-1] if self.past else None
        if not last or step.get("mark") not in (None, last["mark"]):
            raise RuntimeError("something else was changed there since, so I left it" if last else "there is nothing here to take back since I started")
        rest = self.past[:-1]
        self.change(last["name"], copy.deepcopy(last["was"]), last["now"], "")
        self.past, self.did = rest, None        # taking back is not one more thing to take back
        return f"Took that back. {last['said']}."

    # ---- for TerpPilot --------------------------------------------------------
    def way_back(self, step):
        """The change this one made. {} when it made none, so that "undo that" goes to what was done before it."""
        return dict(do="care", act="undo", mark=self.did) if self.did else None if step.get("act") == "undo" else {}

    def quick(self, text, window):
        step = spoken.step(text, self.known)
        return step and dict(do="care", **step)

    def told(self, step):
        return dict(start="Keeping track of it", done="Noted that it was done", show="Looked when it was done", due="Looked what is due", less="Your noted days", drop="What you keep track of", undo="Took that back").get(step.get("act"), "Things that come round")
