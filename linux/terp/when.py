"""Numbers, lengths of time and clock times in the user's own words, without a model: "forty seven", "an hour and a half", "wake me at half past six",
"remind me every weekday at nine to ...". Ported from src/when.py.

    asked(said, now)    what was said, as the step a planner would write for it. Nothing unless every word of it is understood
"""
from __future__ import annotations

import datetime as dt
import re

# ---- numbers and lengths ----

SMALL = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
JOINED = re.compile(r"\b(?:and|then|but)\b")


def number(text: str) -> int | None:
    """"Forty seven", "47", "half", "max": 0 to 100, or nothing."""
    if text in ("max", "maximum", "full", "a hundred", "one hundred", "hundred"):
        return 100
    if text in ("half", "halfway"):
        return 50
    p = text.split()
    if len(p) == 1:
        n = int(p[0]) if p[0].isascii() and p[0].isdigit() and len(p[0]) < 4 else SMALL.get(p[0], TENS.get(p[0]))
    else:
        n = TENS[p[0]] + SMALL[p[1]] if len(p) == 2 and p[0] in TENS and 0 < SMALL.get(p[1], 0) < 10 else None
    return n if n is not None and 0 <= n <= 100 else None


UNIT = r"(?:hours?|minutes?|mins?|seconds?|secs?)"
SPAN = r"(?:[\w.]+(?: [\w.]+)? and a (?:half|quarter) (?:hours?|minutes?|mins?)|(?:half an|a quarter of an|three quarters of an|a couple of|an?|[\d.]+|\w+(?: \w+)?) (?:hours?|minutes?|mins?|seconds?|secs?)(?: and a (?:half|quarter))?)"
SPANS = rf"({SPAN}(?:(?: and)? {SPAN}){{0,2}})"
_ONE, _ALL = re.compile(SPAN), re.compile(SPANS)


def dashed(text: str) -> str:
    return re.sub(r"(?<=\w)-(?=(?:hour|minute|min|second|sec))", " ", text)


def seconds(text: str) -> float | None:
    """"An hour and ten minutes", in seconds. Nothing unless all of it is such a time."""
    text = dashed(text)
    if not _ALL.fullmatch(text):
        return None
    total = 0.0
    for x in _ONE.finditer(text):
        s = x[0]
        more = .5 if " and a half" in s else .25 if " and a quarter" in s else 0
        n, unit = re.sub(r" and a (?:half|quarter)", "", s).rsplit(" ", 1)
        n = n.removeprefix("and ")
        many = {"half an": .5, "a quarter of an": .25, "three quarters of an": .75, "a couple of": 2, "a": 1, "an": 1}.get(n)
        if many is None:
            many = float(n) if re.fullmatch(r"\d{1,5}(?:\.\d+)?", n) else None if n in ("half", "max", "full") else number(n)
        if many is None:
            return None
        total += (many + more) * dict(h=3600, m=60, s=1)[unit[0]]
    return total


def lasting(s: int) -> str:
    """90 is "1 minute 30 seconds"."""
    return " ".join(f"{n} {name}{'' if n == 1 else 's'}" for n, name in ((s // 3600, "hour"), (s % 3600 // 60, "minute"), (s % 60, "second")) if n)


# ---- a countdown ----

_BEGIN, _FOR = r"(?:(?:set|start|make|put on|give me|add|create) )?(?:me )?", r"(?: (?:for|called|named|labeled) (?:the |my |an? )?(.+))?"
_CLOCKS = [re.compile(x) for x in (
    _BEGIN + rf"(?:(?:an?|another|the|my) )?(?:([a-z]+(?: [a-z]+)?) )?timer (?:for|of|to) {SPANS}{_FOR}", _BEGIN + rf"(?:(?:an?|another) )?{SPANS} timer{_FOR}",
    _BEGIN + rf"(?:(?:an?|another) )?timer {SPANS}{_FOR}", rf"remind me in {SPANS} ((?:to|about|that) .+)", rf"remind me ((?:to|about) .+) in {SPANS}", rf"in {SPANS} remind me ((?:to|about|that) .+)")]
_TWICE = re.compile(rf"\b(?:timer|and|then|but|{SPAN})\b")


def clock(said: str) -> tuple[int, str] | None:
    """"Set a ten minute timer for the pasta": how many seconds, and what for. Nothing unless every word of it is understood."""
    said = dashed(said)
    if "timer" not in said and "remind me" not in said:
        return None
    m = next((m for m in (r.fullmatch(said) for r in _CLOCKS) if m), None)
    i = m and next((i for i, g in enumerate(m.groups()) if g and _ALL.fullmatch(g) and seconds(g) is not None), None)
    if i is None:
        return None
    total = seconds(m.groups()[i])
    what = next((g for k, g in enumerate(m.groups()) if k != i and g), "")
    if what.startswith(("about ", "that ")):
        what = re.sub(r"^(?:about|that) (?:the |my |an? )?", "", what)
    if what in ("new", "quick", "kitchen", "simple"):
        what = ""
    if not 1 <= total <= 86400 or _TWICE.search(what):
        return None                             # two of them, or something else as well: that is for the brain
    return round(total), what


# ---- by the clock on the wall ----

DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
MONTHS = "january february march april may june july august september october november december".split()
SOME = dict(daily=[0, 1, 2, 3, 4, 5, 6], weekdays=[0, 1, 2, 3, 4], weekends=[5, 6])

UNITS = {w: n for n, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split(), 1)}
UNITS |= {f"{ten} {w}": n + UNITS[w] for ten, n in (("twenty", 20), ("thirty", 30)) for w in list(UNITS)[:9] if n + UNITS[w] < 32} | {"thirtieth": 30}
HOURS = {w: n for w, n in SMALL.items() if 1 <= n <= 12}
any_of = lambda names: "|".join(sorted(names, key=len, reverse=True))
SIXTY = rf"(?:{any_of(TENS)})(?: (?:{any_of(list(SMALL)[1:10])}))?|{any_of(list(SMALL)[1:])}"
HOUR = rf"\d\d?|{any_of(HOURS)}"
PART = r"am|pm|in the (?:morning|afternoon|evening)|at night|tonight|this (?:morning|afternoon|evening)"
TIME = re.compile(rf"(?:(?P<at>at|around|for) )?(?:(?P<noon>noon|midday|midnight)|(?P<h2>{HOUR}) (?P<m>[0-5]\d|(?:oh|o) (?:{any_of(list(SMALL)[1:10])})|{SIXTY})(?= |$)|(?P<both>\d{{3,4}})"
                  rf"|(?:(?P<off>half|a quarter|quarter|\d\d?|{SIXTY})(?: minutes?)? (?P<way>past|after|to|till|before|of) )?(?P<h>{HOUR}))(?P<oc> o ?'?clock)?(?: (?P<part>{PART}))?(?= |$)")
DATE = rf"(?P<d>\d\d?(?:st|nd|rd|th)?|{any_of(UNITS)})"
OF_DAY = r"(?: (?P<of>morning|afternoon|evening|night))?"
DAY = re.compile("(?:" + "|".join((r"(?P<near>the day after tomorrow|today|tonight|tomorrow|this(?= (?:morning|afternoon|evening)))" + OF_DAY, rf"(?:on )?(?:this )?(?P<week>{'|'.join(DAYS)})" + OF_DAY.replace("<of>", "<of2>"),
                 rf"(?:on )?(?:the )?(?:(?P<mon>{'|'.join(MONTHS)}) (?:the )?{DATE}|{DATE.replace('<d>', '<d2>')} (?:of )?(?P<mon2>{'|'.join(MONTHS)}))(?: (?P<year>20\d\d))?",
                 rf"on the {DATE.replace('<d>', '<d3>')}", r"in (?P<n>a|\d+|\w+) (?P<unit>days?|weeks?)")) + ")(?= |$)")
LIST = rf"(?P<list>(?:{'|'.join(DAYS)})s?(?:(?: and| on)*(?: every| each)? (?:{'|'.join(DAYS)})s?)*)"
EVERY = re.compile(rf"(?:(?P<all>every ?day|each day|daily|every single day)|(?:every|each) (?P<of>morning|afternoon|evening|night)|(?P<work>(?:every |each |on |all )?weekdays?|(?:every|each) work ?day)|(?P<end>(?:every |on )?weekends?)|"
                   rf"(?:every|each) {LIST}|on (?P<plural>(?:{'|'.join(DAYS)})s(?: and (?:on )?(?:{'|'.join(DAYS)})s)*)){OF_DAY.replace('<of>', '<of2>')}(?= |$)")
OFTEN = re.compile(r"every (?:(?P<half>half (?:an )?hour)|(?:(?P<n>[a-z]+(?: [a-z]+)?|\d+) )?(?P<unit>minutes?|hours?))(?= |$)")
# Behind something that comes back: where it ends, starts or leaves out a day. Nothing here can hold that, and without it, it rings for ever: "for ten days", "until Friday", "except Sunday"
LIMIT = re.compile(rf"\b(?:the rest of|until|till|except|excluding|unless|apart from|other than|but not|not on|as of|(?<!to )only|today(?!'s)|(?<!for )(?<!plan )tomorrow(?!'s)|tonight|(?:start|beginn)ing|from (?:now|today|tomorrow|{'|'.join(DAYS)})|through (?:the end|{'|'.join(MONTHS)})|for (?:about |at least )?(?:the )?(?:(?:next|rest) )?(?:of )?(?:[\w-]+ (?:of |or |to )?){{0,2}}(?:days?|nights?|weeks?|fortnights?|months?|years?)|"
                   rf"(?:on )?(?:week|work)(?:days?|ends?)|(?:{'|'.join(DAYS)})s?)\b")
ABOUT, SO_MANY = r"(?:about |around |at least |up to )?(?:the next |the |another )?", rf"(?:\d+(?:[ .]\d+)?|{SIXTY})"
LONG = re.compile(rf"\bfor {ABOUT}({SO_MANY}) ?(?:hours?|hrs?|h)\b")        # "every day ... for 48 hours" is an end, and "to work out for 2 hours" is none
INTERVAL_LIMIT = re.compile(rf"\bfor {ABOUT}(?:{SO_MANY}(?: (?:or|to) {SO_MANY})?|an?|half an?|(?:a )?few|several|(?:a )?couple(?: of)?)(?: (?:and )?a half)? ?(?:hours?|hrs?|(?<=[\d ])h|minutes?|mins?|seconds?|secs?)\b|\b(?:once|twice|thrice|(?:\d+|{SIXTY}) (?:more )?times?)\b")
GO = r"(?:(?:set|make|create|add|give me|start|put on) )?(?:up )?(?:(?:me )?(?:an?|another|the|my) )?"
CALLED = r"(?:to|about|that|for|called|named|labeled)"
ALARMS = [re.compile(x) for x in (r"(?:wake|get) me(?: up)? (?P<rest>.+)", rf"{GO}(?:(?P<b>[a-z]+) )?alarm(?: clock)? (?P<rest>.+)", rf"{GO}(?P<when>.+?) alarm(?: clock)?(?: (?P<a>{CALLED} .+))?",
                                  r"(?P<when>.+) (?:wake|get) me(?: up)?(?: (?P<a>(?:to|for) .+))?")]
REMINDERS = [re.compile(x) for x in (r"remind me (?P<rest>.+)", rf"{GO}reminder(?: for me)? (?P<rest>.+)", r"(?P<when>.+?) remind me (?P<a>(?:to|about|that) .+)")]
IN_SPAN = re.compile(rf"(?:in|for) (?P<span>{SPANS})(?: from now)?")
VAGUE = re.compile(r"\b(?:this|these|those|every|each|next|weekly|monthly|yearly)\b|\b(?:to|about) (?:that|it)\b")       # the brain sees what is meant and can write it down
OPEN = re.compile(r" (?:in the (?:morning|afternoon|evening)|this (?:morning|afternoon|evening)|at night)$")
SPEAKS = re.compile(r"\b(?:wake|get me up|alarm|remind|reminder)\b")


def read(text, tail=""):
    """The day and the time in these words, if they are nothing else. tail: at the end of what it is about, where a bare number is no time, and "for four" is only one for an alarm."""
    got = {}
    while text:
        for name, rule in (("often", OFTEN), ("every", EVERY), ("day", DAY), ("time", TIME)):
            m = None if name in got else rule.match(text)
            if m and not (name == "time" and tail and not (m["at"] and (m["at"] != "for" or tail == "alarm") or m["noon"] or m["part"] or m["oc"])):
                got[name], text = m, text[m.end():].lstrip()
                break
        else:
            return None
    return got if got and len({"often", "every", "day"} & set(got)) < 2 and not ("often" in got and "time" in got) else None


def of_time(m):
    """Hour, minute, which half of the day was said, and whether the hour can only be one."""
    if m["noon"]:
        return (0, 0, "midnight", True) if m["noon"] == "midnight" else (12, 0, "", True)
    n = lambda x: number(re.sub(r"^oh? ", "", x))
    raw = m["h"] or m["h2"] or m["both"][:-2]
    h, minute, exact = n(raw), n(m["m"] or (m["both"] or "")[-2:] or "0"), bool(m["m"]) and raw[0] == "0"
    if m["off"]:
        off = 30 if m["off"] == "half" else 15 if "quarter" in m["off"] else n(m["off"])
        if not off or off > 59 or h > 12 or m["off"] == "half" and m["way"] != "past":
            return None
        h, minute = (h, off) if m["way"] in ("past", "after") else (h - 1 if h > 1 else 12 if h else 23, 60 - off)
    return None if h > 23 or minute > 59 or m["oc"] and h > 12 else (h, minute, m["part"] or "", exact or h > 12 or h == 0)


def usual(h, alarm):
    """Nobody said which half of the day: what people mean by it on some other day."""
    return h if h == 12 or (4 if alarm else 7) <= h < 12 else h + 12


def on_day(m, now):
    """The day that was named: a date, or None if there is none such."""
    today = now.date()
    if m["near"]:
        return today + dt.timedelta({"tomorrow": 1, "the day after tomorrow": 2}.get(m["near"], 0))
    if m["week"]:
        return today + dt.timedelta((DAYS.index(m["week"]) - today.weekday()) % 7)
    if m["n"]:
        n = 1 if m["n"] == "a" else number(m["n"])
        return today + dt.timedelta(n * (7 if "week" in m["unit"] else 1)) if n else None
    raw, month = m["d"] or m["d2"] or m["d3"], m["mon"] or m["mon2"]
    d = UNITS.get(raw) or int(re.sub(r"\D", "", raw))
    for k in range(48):                         # the next one there is: the 31st, or February 29
        y, mo = (today.year + k, MONTHS.index(month) + 1) if month else (today.year + (today.month - 1 + k) // 12, (today.month - 1 + k) % 12 + 1)
        try:
            day = dt.date(int(m["year"] or y), mo, d)
        except ValueError:
            continue
        if day >= today:
            return day
    return None


def meant(got, alarm, wake, now, full=False):
    """The step for what was read, or None when only somebody who thinks can tell."""
    if m := got.get("often"):
        n = 30 if m["half"] else (number(m["n"]) or 0 if m["n"] else 1) * (60 if m["unit"].startswith("h") else 1)
        return dict(every=n) if n and not alarm else None
    day, every, today, morning = got.get("day"), got.get("every"), now.date(), ("am", "morning")
    of = next((x for m in (day, every) if m for x in (m["of"], m["of2"]) if x), "") or ("night" if day and day["near"] == "tonight" else "")
    t = of_time(got["time"]) if "time" in got else None if of or alarm or not day or day["near"] else (now.hour, now.minute, "", True) if day["n"] else (9, 0, "", True)
    if not t:                                   # "tomorrow", "every day": when exactly? A date alone is in the morning, "in three days" is at this time of day
        return None
    h, m, part, sure = t
    if part and of and part != "midnight" and part.endswith(morning) != (of == "morning") and not (of == "night" and part == "am" and h % 12 < 5):
        return None                             # "tomorrow morning at 7 pm"
    half, night = part or of, "night" in part or of == "night"
    if half and not sure:
        h, sure = h % 12 + 12 * (not half.endswith(morning) and not (night or "evening" in half and h == 12) or night and part not in morning and 5 <= h < 12), True
    elif half and part != "midnight" and (h < 12) != half.endswith(morning) and not (night and h < 5):
        return None                             # "15:00 in the morning"
    late = night and h < 5                      # the night goes on after midnight
    at = lambda hour: dict(at=f"{hour:02}:{m:02}")
    stamp = lambda d, hour: dt.datetime.combine(d, dt.time(hour, m))
    if every:
        some = every["list"] or every["plural"]
        days = SOME["weekdays"] if every["work"] else SOME["weekends"] if every["end"] else sorted({DAYS.index(x) for x in re.findall("|".join(DAYS), some)}) if some else SOME["daily"]
        if part == "midnight" and len(days) < 7:
            return None                         # Friday at midnight: the night before or the one after?
        return dict(at(h if sure else usual(h, alarm)), days=sorted((d + late) % 7 for d in days))
    if day or part.startswith(("this", "tonight")):
        date = on_day(day, now) if day else today
        if not date or part == "midnight" and date != today:
            return None
        if late and not (date == today and stamp(date, h) > now):
            date += dt.timedelta(1)
        hours = [h] if sure else [h % 12, h % 12 + 12] if date == today else [usual(h, alarm)]
        hit = next((x for x in hours if stamp(date, x) > now), None)
        if hit is None and day and day["week"]:         # it is Friday, and the next one is meant
            date, hit = date + dt.timedelta(7), h if sure else usual(h, alarm)
        return dict(at(hit), on=date.isoformat()) if hit is not None else None
    soon, other = sorted(min(x for k in (0, 1) if (x := stamp(today + dt.timedelta(k), hour)) > now) for hour in ([h, h] if sure else [h % 12, h % 12 + 12]))
    hours = (soon - now).total_seconds() / 3600         # full: this clock counts to 24. The evening is "18 Uhr 45" there and midnight "0 Uhr", so 6:45 is the morning and 12 is noon
    if not sure and ((not 1 <= soon.hour < 17 if full else 17 <= soon.hour < 23) and not (now.hour < 18 and hours <= (2 if wake or full else 8)) if alarm else soon.hour < 6 and hours > 4):
        soon = other                            # "wake me at seven", said in the evening, is the morning; "remind me at five to call mom" is not the middle of the night
    return dict(at(soon.hour), on=soon.date().isoformat())


def named(text):
    """What it is for, without the word in front: only "to call mom" keeps it, because it rings with "Time to call mom"."""
    m = re.fullmatch(rf"({CALLED}) (.+)", text or "")
    return ("to " if m[1] == "to" else "") + m[2] if m else ""


def split(text, alarm):
    """When, and what for, in either order, or the day in front and the time behind."""
    if got := read(text):
        return got, ""
    for x in reversed(list(re.finditer(rf" (?={CALLED} )", text))):        # "at a quarter to seven to call mom"
        if got := read(text[:x.start()]):
            what, more = tail(text[x.end():], alarm)
            if more and "time" in got and ("day" in more or "every" in more) and "time" not in more and not {"day", "every"} & set(got):
                return None, ""                 # "at five to get ready for the meeting on Friday": is Friday the reminder's or the meeting's?
            return (got | more, named(what)) if more and "often" not in got and set(more) == {"time"} and "time" not in got else (got, named(text[x.end():]))
    what, got = tail(text, alarm) if re.match(CALLED + " ", text) else ("", None)
    return got, named(what)


def tail(text, alarm):
    """What it is about, and the time at the end of it. "A ticket for Friday" has none."""
    for x in re.finditer(r"(?<! for)(?<! by)(?<! on)(?<! of)(?<! at)(?<! to)(?<! the)(?<! before)(?<! after)(?<! until)(?<! from)(?<! since)(?<! next)(?<! last)(?<! about)(?<! with)(?<! and) ", text):
        if got := read(text[x.end():], "alarm" if alarm else "reminder"):
            return text[:x.start()], got
    return text, None


def asked(said, now=None, full=False):
    """said: reflex.plain() of the words. Two things at once, or anything that is not clear, is for the brain."""
    if not SPEAKS.search(said) or len(said) > 200:
        return None
    said, now = re.sub(r"\b([ap]) m\b", r"\1m", re.sub(r"(?<=\d)(am|pm)\b", r" \1", said)), now or dt.datetime.now()
    for alarm, rule in [(True, x) for x in ALARMS] + [(False, x) for x in REMINDERS]:
        if not (m := rule.fullmatch(said)):
            continue
        d = m.groupdict()
        if alarm and "rest" in d and (span := IN_SPAN.fullmatch(d["rest"])) and (long := seconds(span["span"])):
            return dict(seconds=round(long), alarm=True) if 60 <= long <= 86400 else None        # "wake me in twenty minutes"
        got, name = split(d["rest"], alarm) if "rest" in d else (read(d["when"]), named(d["a"]))
        first = d.get("b") or ""
        if first in ("daily", "weekday", "weekend") and got:
            got = read("every " + first.replace("daily", "day") + " " + got["time"][0]) if set(got) == {"time"} else None
        elif first and first != "new":
            name = name or first
        if got and ("every" in got or "often" in got):
            ends = re.sub(r" for the (?:day|night)$", "", name) if "every" in got else name         # "every night at 11 to lock up for the night" has no end, "every hour ... for the night" has one
            if LIMIT.search(ends) or re.match(r"(?:an? |the next |the )?(?:[\w-]+ (?:of )?)?(?:days?|nights?|weeks?|fortnights?|months?|years?)\b", ends) \
                    or (INTERVAL_LIMIT.search(said) if "often" in got else (long := LONG.search(said)) and (number(long[1]) or 0) > 23):
                return None
        if got and "time" in got and not (got["time"]["part"] or got["time"]["noon"]) and OPEN.search(name):
            return None                         # "at nine to call Ana in the evening": is that nine in the evening, or what the call is?
        if got and (name or alarm) and not (JOINED.search(name) or VAGUE.search(name) or SPEAKS.search(name) or first in ("recurring", "repeating")):
            step = meant(got, alarm, "wake me" in said or "get me up" in said, now, full)
            return step and dict(step, **({"alarm": True} if alarm else {}), **({"for": name} if name else {}))
    return None
