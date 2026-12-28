"""What time it is somewhere else, what a time there is here, whether it is too late to call, and which hours suit several places.

places.py has the cities and their rules. The user's own time is the one Windows shows. Nothing is guessed: a city that is not in the table is told as that.
"""
import datetime as dt
import json
import re
import time

from .places import CITIES, FROM, LANDS, LONGEST, NAMES, TWINS, WIDE, ahead, fold

HERE = {"", "here", "me", "my time", "my place", "local", "local time", "for me"}
EARLY, LATE = 8, 21                             # from 8 in the morning to 9 in the evening nobody minds a call
DAYS, STEP, MOST, FAR = 7, 15, 10, 730                    # how far ahead it looks for a time that suits all, in steps of how many minutes, for how many places, and how many days ahead a date may be
NUMBERS = {w: n for n, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)}
WORDS = "|".join(NUMBERS)
CLOCK = rf"(?:noon|midday|midnight|(?:\d\d?|{WORDS})(?:[: ]?[0-5]\d)?(?: ?(?:am|pm|a m|p m))?)"
NOW = [re.compile(x) for x in (
    r"(?:what|which) time is it (?:right now |now |currently )?(?:over )?(?P<how>in|for) (?P<where>.+?)(?: right now| now| at the moment)?",
    r"(?:tell me |do you know )?what time it is (?:right now |now )?(?:over )?(?P<how>in|for) (?P<where>.+?)(?: right now| now)?",
    r"(?:what's|whats|what is|tell me) the (?:current |local )?time (?:right now |now )?(?:over )?(?P<how>in|for) (?P<where>.+?)(?: right now| now)?")]
WHEN = [re.compile(x) for x in (
    rf"(?:when|if) (?:it's|its|it is) (?P<at>{CLOCK}) (?:(?P<me>here)|(?:over )?(?:in|for) (?P<there>.+?)) (?:then )?what time is it(?: then)?(?: (?:(?P<me2>here|for me)|(?:over )?(?:in|for) (?P<where>.+)))?",
    rf"(?:what's|whats|what is|what time is) (?P<at>{CLOCK}) (?:in )?(?P<there>.+?)(?: time)? (?:(?P<me2>here|for me|in my time|my time)|in (?P<where>.+))")]
CALL = re.compile(r"(?:is it|would it be|is it now) (?:too|very) (?:late|early) (?:now )?to (?:call|ring|phone|text|message) (?:back )?(?P<who>.+?)(?: back)?(?: in (?P<where>.+?))?(?: now| right now)?")
NOBODY = set("in it for off out on up to about with again today tonight tomorrow".split())         # "call in sick", "call it a day", "call Sam tomorrow": with one of these it is no name
MEET = re.compile(rf"find (?:me |us )?(?:a|some) (?:good )?(?:time|slot|hour)(?: (?:that's|that is|which is))? (?:within|between|from|in) (?P<a>{CLOCK}) (?:to|and|till|until) (?P<b>{CLOCK}) (?:that works |that is good )?for (?P<where>.+)")


def hour(text):
    """Minutes since midnight for "15:00", "3 pm" or "noon", and whether that can only be one. None when it is no time."""
    text = " ".join(str(text).casefold().replace(".", "").split())
    if text in ("noon", "midday", "midnight"):
        return 0 if text == "midnight" else 720, True
    m = re.fullmatch(rf"(\d\d?|{WORDS})(?:[: ]?([0-5]\d))?(?::00)?(?: ?([ap]) ?m)?", text)
    if not m:
        return None
    h, minute = NUMBERS.get(m[1]) or int(m[1]), int(m[2] or 0)
    if m[3]:
        return ((h % 12 + 12 * (m[3] == "p")) * 60 + minute, True) if 1 <= h <= 12 else None
    return (h * 60 + minute, h > 12 or m[1][0] == "0") if h < 24 or h == 24 and not minute else None


def spoken(t, part=True):
    """"7 in the morning", "3:30 in the afternoon", "noon"."""
    if not t.minute and t.hour in (0, 12):
        return "noon" if t.hour else "midnight"
    return f"{t.hour % 12 or 12}" + (f":{t.minute:02}" if t.minute else "") + (f" {part_of(t)}" if part else "")


def part_of(t):
    return "in the morning" if t.hour < 12 else "in the afternoon" if t.hour < 18 else "in the evening" if t.hour < 21 else "at night"


def listed(items):
    return " and ".join(filter(None, (", ".join(items[:-1]), items[-1])))


def on_day(text, t, day):
    """The time with its day behind it. "Midnight tomorrow" could be either end of it, so that is said another way."""
    return text if not day else f"midnight, when {day.removeprefix('on ')} begins" if t.hour == t.minute == 0 else f"{text} {day}"


def date(day):
    return f"{day:%A}, {day:%B} {day.day}" + (f", {day.year}" if day.year != dt.date.fromtimestamp(time.time()).year else "")


def dated(day, today):
    """The day as somebody says it whose own day is today."""
    n = (day - today).days
    return {-1: "yesterday", 0: "today", 1: "tomorrow"}.get(n) or (f"on {day:%A}" if 1 < n < 7 else f"on {date(day)}")


def named(who):
    """What was heard has no capitals: "sam" is Sam, "my sister" is your sister."""
    return "your " + who[3:] if who.startswith("my ") else who if re.match(r"(?:the|a|an|our|him|her|them|it|some\w+|any\w+)\b", who) else who.title()


def beside(day, other):
    """The same day, or the one after or before?"""
    return {0: "", 1: "the next day", -1: "the day before"}.get((day - other).days, f"on {date(day)}")


class Place:
    """Somewhere with a clock. city None is where the user is."""

    def __init__(self, city=None, who=""):
        self.city, self.said = city, "here" if city is None else (f"for {who} " if who else "") + f"in {city}"

    def at(self, stamp):
        """What the clock on the wall shows there."""
        if self.city is None:
            return dt.datetime.fromtimestamp(stamp)
        utc = dt.datetime(1970, 1, 1) + dt.timedelta(seconds=stamp)
        return utc + dt.timedelta(minutes=ahead(self.city, utc))

    def moments(self, wall):
        """When its clock shows that: once, or twice when it is set back, or never when it is set forward."""
        if self.city is None:
            some = {wall.replace(fold=n).timestamp() for n in (0, 1)}
        else:
            base = (wall - dt.datetime(1970, 1, 1)).total_seconds() - 60 * CITIES[self.city][0]
            some = {base, base - 3600}
        return sorted(x for x in some if self.at(x).replace(fold=0) == wall)


class Addon:
    DO = {"worldclock"}
    PROMPT = """
    The time in other cities, never for only "what time is it" or alarms. "here" is where the user is. A place is a city, or a person whose city is kept. Do not work times out yourself.
    {"do":"worldclock","act":"now","in":["Tokyo"]}  what time it is there
    {"do":"worldclock","act":"when","at":"15:00","there":"New York","in":["here"]}  what 15:00 in New York is here. "on":"2026-12-31" for a day there
    {"do":"worldclock","act":"call","who":"Sam","there":"Sydney"}  is it too late to call? Leave "there" out when the user did not say it
    {"do":"worldclock","act":"meet","in":["here","London","Singapore"],"between":["09:00","17:00"],"minutes":30}  a time that suits all, on workdays. "on" for one day, "weekend":true to allow Saturday and Sunday
    {"do":"worldclock","act":"keep","who":"Sam","there":"Sydney"}  only when the user says where a person is
    {"do":"worldclock","act":"drop","who":"Sam"}  forgets where they are. {"do":"worldclock","act":"who"} tells who is kept
    The user is told by itself. End with done and no expect.
    """

    def __init__(self, host):
        self.host, self.now, self.file, self.torn = host, time.time, host.data / "people.json", ""
        self.know({})
        try:
            kept = json.loads(self.file.read_text("utf-8"))
            if not isinstance(kept, dict) or not all(isinstance(x, str) for x in kept.values()):
                raise ValueError("not a list of people")
            self.know(kept)
        except FileNotFoundError:
            pass
        except (OSError, ValueError):           # half a file: it is never written over, and the user hears of it when it matters
            self.torn = "The list of who is where cannot be read, so I left it alone. It is people.json in this add-on's data folder; mend or remove it, then start TerpPilot again"

    def know(self, people):
        self.people, self.names = people, {fold(x): x for x in people}

    # ---- which place is meant
    def person(self, name):
        """The kept name that is meant, or nothing."""
        return self.names.get(fold(name), "")

    def place(self, name, person=False):
        """person: a person of that name comes before a city, as Sydney may be somebody's name."""
        want = fold(name if isinstance(name, str) else "")
        who = self.person(name) if want else ""
        if want in HERE and (want or name is None):
            return Place()
        if who and (person or want not in NAMES):
            if self.people[who] not in CITIES:
                raise RuntimeError(f"{who} is kept in {self.people[who][:40]}, which is not in my table of cities")
            return Place(self.people[who], who)
        if want in TWINS:
            raise RuntimeError(f"there is more than one {str(name)[:40]}. Say {TWINS[want]}")
        if want in NAMES:
            return Place(NAMES[want])
        if want in WIDE:
            raise RuntimeError(f"{str(name)[:40]} has more than one time. Name a city, such as {listed(WIDE[want][:3])}")
        if not want:
            raise RuntimeError("it needs a city")
        raise RuntimeError(f"I have no {' '.join(str(name).split())[:40]} in my table of cities, so I cannot say what time it is there" + (f". {self.torn}" if self.torn else ""))

    def places(self, some):
        some = [some] if isinstance(some, str) else some if isinstance(some, list) else []
        if not some or len(some) > MOST:
            raise RuntimeError(f"it needs one to {MOST} cities")
        out = {}
        for x in map(self.place, some):
            out.setdefault(x.said, x)
        return list(out.values())

    # ---- doing it
    def serve(self, step, window):
        act = str(step.get("act") or "now")
        if act not in ("now", "when", "call", "meet", "keep", "drop", "who"):
            raise RuntimeError(f"the world clock cannot {act[:40]}")
        return getattr(self, "do_" + act)(step)

    def do_now(self, step):
        stamp, out = self.now(), []
        today = Place().at(stamp).date()
        for x in self.places(step.get("in") or step.get("there")):
            t = x.at(stamp)
            out.append(f"{on_day(spoken(t), t, '' if t.date() == today else dated(t.date(), today))} {x.said}")
        return f"It is {listed(out)}."

    def do_when(self, step):
        there, to, got = self.place(step.get("there") or "here"), self.places(step.get("in") or "here"), hour(step.get("at") or "")
        if not got or got[0] >= 1440:
            raise RuntimeError("it needs a time, such as 15:00")
        now, clock = self.now(), dt.time(*divmod(got[0], 60))
        today, day = there.at(now).date(), self.day(step, now)
        if day and day < today:
            raise RuntimeError("that day is already over there")
        wall = dt.datetime.combine(day or today, clock)
        some = there.moments(wall)
        if not day and some and some[-1] < now - 60:            # it is past three there, so it is the next three o'clock that counts
            wall += dt.timedelta(1)
            some = there.moments(wall)
        if not some:
            raise RuntimeError(f"the clocks are set forward {there.said} {dated(wall.date(), today)}, so {spoken(wall)} does not happen there that day")
        said = []
        for stamp in some:
            said.append(listed([f"{on_day(spoken(t), t, beside(t.date(), wall.date()))} {x.said}" for x in to for t in [x.at(stamp)]]))
        day = f" {dated(day, Place().at(now).date())}" if day else ""
        return f"When it is {on_day(spoken(wall), wall, day.strip())} {there.said}, it is {said[0]}." + (
            f" The clocks are set back there that night, so that time comes twice: the second time it is {said[1]}." if len(said) > 1 and said[0] != said[1] else "")

    def do_call(self, step):
        who, there = self.name(step, ""), step.get("there")
        if not there and not who:
            raise RuntimeError("say who, or which city")
        if not there and not self.person(who) and fold(who) not in {*NAMES, *TWINS, *WIDE}:
            raise RuntimeError(self.torn or f"I do not know where {who} is. Tell me the city, and I keep it if you like")
        x, stamp = self.place(there or who, person=not there), self.now()
        t, whom = x.at(stamp), f" to call {self.person(who) or who}" if who and fold(who) not in NAMES else " to call"
        today, where = Place().at(stamp).date(), "here" if x.city is None else f"in {x.city}"
        text = f"It is {on_day(spoken(t), t, '' if t.date() == today else dated(t.date(), today))} {where}"
        if EARLY <= t.hour < LATE:
            return f"{text}, so it is neither too early nor too late{whom}."
        day = t.date() + dt.timedelta(t.hour >= LATE)
        text += f", so it is rather {'early' if 5 <= t.hour < EARLY else 'late'}{whom}."
        if x.city is None:
            return text
        ok = Place().at(x.moments(dt.datetime.combine(day, dt.time(EARLY)))[0])                # no clock is set at 8 in the morning
        if (ok.date(), ok.hour, ok.minute) == (day, EARLY, 0):          # the same clock here and there
            return f"{text} Better after {spoken(ok)}{'' if day == today else ' ' + dated(day, today)}."
        return f"{text} From {spoken(ok)}{'' if ok.date() == today else ' ' + dated(ok.date(), today)} here it is {EARLY} in the morning there."

    def do_meet(self, step):
        some, hours, long = sorted(self.places(step.get("in")), key=lambda x: x.city is not None), step.get("between") or ["09:00", "17:00"], step.get("minutes") or 30
        if len(some) < 2:
            raise RuntimeError("it needs at least two places")
        a, b = [hour(x) for x in hours] if isinstance(hours, list) and len(hours) == 2 else (None, None)
        if not a or not b or isinstance(long, bool) or not isinstance(long, (int, float)) or not 5 <= long <= 720:
            raise RuntimeError("it needs hours such as 09:00 to 17:00, and a length in minutes")
        a, b, long = a[0], b[0] or 1440, int(long)
        if b - a < long:
            raise RuntimeError("those hours have to lie within one day and be long enough for it")
        now, first = self.now(), some[0]
        day = self.day(step, now)
        today = first.at(now).date()
        if day and day < today:
            raise RuntimeError("that day is already over")
        start = now
        if day and day > today:
            start = next(x for m in range(0, 240, 15) for x in first.moments(dt.datetime.combine(day, dt.time(m // 60, m % 60))))         # a few places set the clocks at midnight, so that day begins at one
        start, last, run, near = -(-start // (60 * STEP)) * 60 * STEP, day or today + dt.timedelta(DAYS), [], None
        while first.at(start).date() <= last:
            walls = [x.at(start) for x in some]
            if day or step.get("weekend") is True or all(t.weekday() < 5 for t in walls):
                off = [self.outside(t.hour * 60 + t.minute, a, b, long) for t in walls]
                if not any(off):
                    run.append(start)
                elif not run:
                    near = min(near or (9999, 0, 0), (max(off), sum(off), start))
            if run and run[-1] != start:
                break
            start += 60 * STEP
        if run:
            return self.told_window(some, run[0], run[-1] + 60 * long, today)
        if not near:
            raise RuntimeError(f"there are no {long} minutes left {'that day' if day else 'on a workday in the next week'}")
        t = first.at(near[2])
        others = [f"{on_day(spoken(w), w, beside(w.date(), t.date()))} {x.said}" for x in some[1:] for w in [x.at(near[2])]]
        when = dated(t.date(), today)
        when = f"{when} at {spoken(t)}" if t.hour or t.minute else on_day("", t, when)
        return f"No {long} minutes lie within those hours for everybody{' that day' if day else ''}. The closest is {when} {first.said}, which is {listed(others)}."

    @staticmethod
    def outside(at, a, b, long):
        """How many minutes of it, at most, lie too early or too late."""
        return 0 if a <= at and at + long <= b else min((a - at) % 1440, (at + long - b) % 1440)

    @staticmethod
    def told_window(some, start, end, today):
        def span(x):
            s, e = x.at(start), x.at(end)
            short = part_of(s) == part_of(e) and s.date() == e.date() and spoken(s) != "noon"
            return s, f"{spoken(s, not short)} to {spoken(e)}"
        (s, text), more = span(some[0]), [(x, *span(x)) for x in some[1:]]
        day = dated(s.date(), today)
        return f"{day[:1].upper() + day[1:]} from {text} {some[0].said}. That is " + listed([f"{t}{' ' * (w.date() != s.date()) + beside(w.date(), s.date())} {x.said}" for x, w, t in more]) + "."

    @staticmethod
    def day(step, now):
        try:
            day = dt.date.fromisoformat(str(step["on"])) if step.get("on") else None
        except ValueError:
            raise RuntimeError("that is not a date, such as 2026-12-31")
        if day and day > dt.date.fromtimestamp(now) + dt.timedelta(FAR):
            raise RuntimeError(f"that is more than two years away, and my table of clock changes is from {FROM}")
        return day

    # ---- people
    def name(self, step, lacks="say who"):
        who = " ".join(str(step.get("who") or "").split())
        if not who and lacks:
            raise RuntimeError(lacks)
        if len(who) > 40 or any(not c.isprintable() for c in who):
            raise RuntimeError("that is not a name I can keep")
        return who

    def do_keep(self, step):
        who = self.name(step)
        if fold(who) in HERE or not fold(who):
            raise RuntimeError("your own time is the one this PC shows, so there is nothing to keep")
        x = self.place(step.get("there") or "")
        if x.city is None:
            raise RuntimeError("say the city, so that I still know it when you travel")
        old = self.person(who)
        if old and self.people[old] == x.city:
            return f"I have {old} in {x.city} already."
        if old and not self.host.approve(f"Change where {old} is from {self.people[old]} to {x.city}"):
            return f"Left as it was: {old} is in {self.people[old]}."
        self.save({**self.people, old or who: x.city})
        return f"Kept: {old or who} is in {x.city}."

    def do_drop(self, step):
        who = self.name(step)
        old = self.person(who)
        if not old:
            raise RuntimeError(self.torn or f"I have not kept where {who} is")
        if not self.host.approve(f"Forget that {old} is in {self.people[old]}"):
            return "Still kept."
        self.save({x: city for x, city in self.people.items() if x != old})
        return f"Forgotten where {old} is."

    def do_who(self, step):
        if self.torn:
            raise RuntimeError(self.torn)
        return listed([f"{x} is in {city}" for x, city in self.people.items()]) + "." if self.people else "Nobody is kept yet."

    def save(self, people):
        if self.torn:
            raise RuntimeError(self.torn)
        new = self.file.with_suffix(".new")     # written beside it first, so a crash never leaves half a file
        try:
            new.write_text(json.dumps(people, ensure_ascii=False, indent=1), "utf-8")
            new.replace(self.file)
            back = json.loads(self.file.read_text("utf-8"))
        except (OSError, ValueError):
            raise RuntimeError("the list of who is where could not be written")
        self.know(back)
        if back != people:
            raise RuntimeError("the list of who is where does not hold what I wrote")

    # ---- without a model
    def split(self, text):
        """"me london and new york" as its places. There are no commas in what is heard, so the longest name that fits is taken. None unless all of it is understood.
        Two names with no "and" in front of the last may be one place, such as Rome New York, so the planner has those."""
        words, out, joined = text.split(), [], True
        while words:
            joined = not out or words[0] == "and"
            words = words[1:] if out and joined else words
            for n in range(min(LONGEST, len(words)), 0, -1):
                name = " ".join(words[:n])
                if out and not joined and fold(name) in LANDS:
                    return None
                if name in ("me", "here") or fold(name) in NAMES and fold(name) not in TWINS or self.person(name):
                    out.append("here" if name == "me" else name)
                    words = words[n:]
                    break
            else:
                return None
        return out if joined and 0 < len(out) <= MOST else None

    def quick(self, text, window):
        if len(text) > 160 or not re.search(r"\b(?:time|slot|hour)\b|\btoo (?:late|early)\b", text):
            return None
        for rule in NOW:
            if m := rule.fullmatch(text):
                some = self.split(m["where"])
                if not some or set(some) == {"here"}:
                    return None                 # plain "what time is it" is not ours
                return dict(do="worldclock", act="now", **{"in": some})
        for rule in WHEN:
            if m := rule.fullmatch(text):
                d, at = m.groupdict(), hour(m["at"])
                there, to = ["here"] if d.get("me") else self.split(d["there"]), ["here"] if d["me2"] or not d["where"] else self.split(d["where"])
                last = {} if d["me2"] or d["where"] else {"more": True}          # "what time is it" with nothing behind it means here, and may go on: "in Tokyo"
                return dict(do="worldclock", act="when", at=f"{at[0] // 60:02}:{at[0] % 60:02}", there=there[0], **{"in": to}, **last) if at and at[1] and at[0] < 1440 and there and len(there) == 1 and to and there != to else None
        if m := CALL.fullmatch(text):
            if NOBODY & set(m["who"].split()):
                return None
            if m["where"]:
                there = self.split(m["where"])
                return dict(do="worldclock", act="call", who=self.person(m["who"]) or named(m["who"]), there=there[0]) if there and len(there) == 1 and len(m["who"].split()) < 4 and there != ["here"] else None
            return dict(do="worldclock", act="call", who=self.person(m["who"])) if self.person(m["who"]) else None
        if m := MEET.fullmatch(text):
            a, b, some = hour(m["a"]), hour(m["b"]), self.split(m["where"])
            if not a or not b or not some or len(some) < 2:
                return None
            if b[0] <= a[0] and 360 <= a[0] < 720 and not a[1] and not b[1]:           # "nine to five"
                b = b[0] + 720, True
            elif not a[1] or not b[1]:
                return None                     # "eight to ten" could be either half of the day
            if a[0] >= (b[0] or 1440):
                return None
            return dict(do="worldclock", act="meet", between=[f"{x // 60:02}:{x % 60:02}" for x in (a[0], b[0])], **{"in": some})
        return None

    def around(self):
        return f"The world clock knows the city of: {', '.join(list(self.people)[:20])}" if self.people else ""

    def way_back(self, step):
        """What only looks leaves "undo that" to what was done before it."""
        return None if step.get("act") in ("keep", "drop") else {}

    def told(self, step):
        return dict(when="Turned the time into another place's", call="Looked how late it is there", meet="Looked for a time that suits all", keep="Wrote down who is where", drop="Looked who is where", who="Looked who is where").get(step.get("act"), "Looked at the clock there")
