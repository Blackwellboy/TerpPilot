"""Clock times in his own words, without a model: "wake me at six thirty", "remind me every weekday at nine to ...", "remind me on March 3 at noon to ...".

    asked(said, now)     what he said, as the step the planner would write for it. Nothing unless every word of it is understood
    row(step, now)       that step as a line for pc.Timers: its next moment, and how it comes back
    catch_up(row, now)   the last moment of a line that is due, and the next one
    told(row)            that line in words, for "Okay, ..."
    answer(text)         what he says to something that rings: 0 for "okay", seconds for "snooze"
    change(said)         "five more minutes on the pasta", "pause the timer": what is to happen to one that runs, and to which

All of it goes by the clock on the wall: every day at nine stays nine when the clocks change.
"""
import datetime as dt
import re
import time

import reflex
import tongue
import words

DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
MONTHS = "january february march april may june july august september october november december".split()
SPANS = dict(daily=[0, 1, 2, 3, 4, 5, 6], weekdays=[0, 1, 2, 3, 4], weekends=[5, 6])
KEYS = ("kind", "days", "clock", "on", "long", "every", "rang", "left")       # what a line may have besides its moment and what it is about. left: it is paused, with so many seconds to go
FAR = 5 * 366 * 86400

# ---- reading ---------------------------------------------------------------
UNITS = {w: n for n, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split(), 1)}
UNITS |= {f"{ten} {w}": n + UNITS[w] for ten, n in (("twenty", 20), ("thirty", 30)) for w in list(UNITS)[:9] if n + UNITS[w] < 32} | {"thirtieth": 30}
HOURS = {w: n for w, n in reflex.NUMBERS.items() if 1 <= n <= 12}
any_of = lambda names: "|".join(sorted(names, key=len, reverse=True))
SIXTY = rf"(?:{any_of(reflex.TENS)})(?: (?:{any_of(list(reflex.NUMBERS)[1:10])}))?|{any_of(list(reflex.NUMBERS)[1:])}"
MINUTES = rf"(?:{any_of(reflex.TENS)})(?: (?:{any_of(list(reflex.NUMBERS)[1:10])}))?|{any_of(list(reflex.NUMBERS)[10:])}"       # "seven. Seven o'clock." is not 7:07: that would be "seven oh seven"
HOUR = rf"\d\d?|{any_of(HOURS)}"
PART = r"am|pm|in the (?:morning|afternoon|evening)|at night|tonight|this (?:morning|afternoon|evening)"
TIME = re.compile(rf"(?:(?P<at>at|around|for) (?:(?:like|about|around|roughly) )?)?(?:(?:(?:12|twelve)(?: 00)? )?(?P<noon>noon|midday|midnight)|(?P<h2>{HOUR}) (?P<m>[0-5]\d|(?:oh|o) (?:{any_of(list(reflex.NUMBERS)[1:10])})|{MINUTES})(?= |$)|(?P<both>\d{{3,4}})"
                  rf"|(?:(?P<off>half|a quarter|quarter|\d\d?|{SIXTY})(?: minutes?)? (?P<way>past|after|to|till|before|of) )?(?:(?P<h>{HOUR})|(?<= )(?P<twelve>noon|midday|midnight)))(?P<oc> o ?'?clock)?(?: (?P<part>{PART}))?(?= |$)")
DATE = rf"(?P<d>\d\d?(?:st|nd|rd|th)?|{any_of(UNITS)})"
OF_DAY = r"(?: (?P<of>morning|afternoon|evening|night))?"
DAY = re.compile("(?:" + "|".join((r"(?P<near>the day after tomorrow|today|tonight|tomorrow|this(?= (?:morning|afternoon|evening)))" + OF_DAY,
                 rf"(?:on )?(?:(?P<by>{'|'.join(DAYS)}) )?(?:the )?(?:(?P<mon>{'|'.join(MONTHS)}) (?:the )?{DATE}|{DATE.replace('<d>', '<d2>')} (?:of )?(?P<mon2>{'|'.join(MONTHS)}))(?: (?P<year>20\d\d))?",
                 rf"(?:(?:on )?(?P<by2>{'|'.join(DAYS)}) (?:the |(?=\d+[snrt]|[a-z]))|on the ){DATE.replace('<d>', '<d3>')}", rf"(?:on )?(?:this )?(?P<week>{'|'.join(DAYS)})" + OF_DAY.replace("<of>", "<of2>"), r"in (?!(?:every|each) )(?P<n>a|\d+|\w+) (?P<unit>days?|weeks?)")) + ")(?= |$)")
LIST = rf"(?P<list>(?:{'|'.join(DAYS)})s?(?:(?: and| on)*(?: every| each)? (?:{'|'.join(DAYS)})s?)*)"
EVERY = re.compile(rf"(?:(?P<all>every ?day|each day|daily|every single day)|(?:every|each) (?P<of>morning|afternoon|evening|night)|(?P<work>(?:every |each |on |all )?weekdays?|(?:every|each) work ?day)|(?P<end>(?:every |on )?weekends?)|"
                   rf"(?:every|each) {LIST}|on (?P<plural>(?:{'|'.join(DAYS)})s(?: and (?:on )?(?:{'|'.join(DAYS)})s)*)){OF_DAY.replace('<of>', '<of2>')}(?= |$)")
OFTEN = re.compile(r"every (?:(?P<half>half (?:an )?hour)|(?:(?P<n>[a-z]+(?: [a-z]+)?|\d+) )?(?P<unit>minutes?|hours?))(?= |$)")
# An interval has no end or repeat count. Look in the whole request: split() can
# turn "for 30 minutes to stretch" into a label without the leading "for".
INTERVAL_LIMIT = re.compile(r"\bfor (?:[\w-]+ ){1,2}hours?\b|"
                            rf"\bfor {reflex.ABOUT}(?:another )?(?:\d+|(?:{reflex.FIGURE}|an?|few|several|couple) (?:(?!every )[\w-]+ ){{0,4}})"
                            r"(?:hours?|minutes?|seconds?|hrs?|mins?|secs?|[hms])\b|"
                            rf"\b(?:once|twice|thrice|(?:\d+|{SIXTY}) (?:more )?times?)\b")
GO = r"(?:(?:set|make|create|add|give me|start|put on) )?(?:up )?(?:(?:me )?(?:an?|another|the|my) )?"
CALLED = r"(?:to|about|that|for|called|named|labeled)"
ALARMS = [re.compile(x) for x in (r"(?:wake|get) me(?: up)? (?P<rest>.+)", rf"{GO}(?:(?P<b>[a-z]+) )?alarm(?: clock)? (?P<rest>.+)", rf"{GO}(?P<when>.+?) alarm(?: clock)?(?: (?P<a>{CALLED} .+))?",
                                  r"(?P<when>.+) (?:wake|get) me(?: up)?(?: (?P<a>(?:to|for) .+))?")]
REMINDERS = [re.compile(x) for x in (r"remind me (?P<rest>.+)", rf"{GO}reminder(?: for me)? (?P<rest>.+)", r"(?P<when>.+?) remind me (?P<a>(?:to|about|that) .+)")]
SPAN = re.compile(rf"(?:in|for) {reflex.ABOUT}(?P<span>{reflex.SPANS})(?: from(?: now)?)?")        # "now" at the end is gone already, see reflex.END
VAGUE = re.compile(r"\b(?:this|these|those|every|each|next|weekly|monthly|yearly)\b|\b(?:to|about) (?:that|it)\b")       # the brain sees what he means and can write it down
OPEN = re.compile(r" (?:in the (?:morning|afternoon|evening)|this (?:morning|afternoon|evening)|at night)$")
# Behind something that comes back: where it ends, starts or leaves out a day. No line of the list can hold that, and without it, it rings for ever: "for ten days", "until Friday", "except Sunday"
LIMIT = re.compile(rf"\b(?:the rest of|until|till|except|excluding|unless|apart from|other than|but not|not on|as of|(?<!to )only|today(?!'s)|(?<!for )(?<!plan )tomorrow(?!'s)|tonight|(?:start|beginn)ing|from (?:now|today|tomorrow|{'|'.join(DAYS)})|for (?:the )?(?:(?:next|rest) )?(?:of )?(?:[\w-]+ ){{0,2}}(?:days?|nights?|weeks?|months?|years?)|"
                   rf"(?:on )?(?:week|work)(?:days?|ends?)|(?:{'|'.join(DAYS)})s?)\b")
# Dates as he types them: "Feb 29", "2028-02-29", "29/02/2028", "Tue". Nothing in here reads them (is 3/4 in March or in April?), and the signs between the numbers are gone by now
SHORT, NTH, DAY_NO = "(?:jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)", rf"(?:\d\d?(?:st|nd|rd|th)?|{any_of(UNITS)})", r"(?:0?[1-9]|[12]\d|3[01])"
SHORT_DAY = r"(?:mon|tues?|weds?|thu(?:rs?)?|fri|sat|sun)"
YEAR = r"(?:(?: in| of)? 20\d\d)?"
TYPED = rf"(?:(?:{SHORT} (?:the )?{NTH}|{NTH} (?:of )?{SHORT})(?: (?:20)?\d\d)?|20\d\d {DAY_NO} {DAY_NO}|{DAY_NO} {DAY_NO} 20\d\d|{SHORT_DAY} (?:(?:the )?\d\d?(?:st|nd|rd|th)|morning|afternoon|evening|night)|tues?|weds|thu(?:rs?)?|fri)"
BARE = rf"(?:{DAY_NO} {DAY_NO}(?: \d\d)?|mon|wed|sat|sun)"         # ambiguous words need a date marker: "enjoy the sun"
# "On Fri evening", "on Feb 29 in the evening" and "on the evening of Feb 29" are days like "on Fri" and "on Feb 29"
HALF_DAY = re.compile(r"(?:^|(?<=\bon ))the (?:morning|afternoon|evening|night) of |(?<! by)(?<! before)(?<! after)(?<! until)(?<! till) (?:(?:in the )?(?:morning|afternoon|evening|night)|at night)$")
FESTIVE = r"new year'?s?(?: eve| day)?|(?:christmas|xmas|boxing|valentine'?s|mother'?s|father'?s)(?: eve| day)?|easter(?: \w+)?|halloween|thanksgiving"
OCCASION = r"(?:[\w']+ ){0,3}(?:birthday|anniversary|eve|day)"
NTH_DAY = re.compile(rf"\b(?:first|second|third|fourth|fifth|last|1st|2nd|3rd|4th|5th) (?:{'|'.join(DAYS)}|(?:business|work|working) day|weekday|weekend|{SHORT_DAY}(?= (?:of|in|at)\b))\b")
# A day in front of "at 3" that is not understood: with the time alone it would ring today. "A ticket for Friday at five" is meant as it is
DATED = re.compile(rf"\b(?:(?:by|to|from|on|after|before|until|till|since)(?: the)? (?:{'|'.join(DAYS)}|today|tomorrow|tonight|weekends?)|(?:days?|weeks?|months?) (?:from|after|before) [\w' ]+|{FESTIVE}|"
                   rf"on {OCCASION}|(?:day|end|beginning|start|middle) of (?:the |next |this )?(?:month|week|year|{'|'.join(MONTHS)})|(?:in|by|early|late) (?:{'|'.join(MONTHS)})|(?:{'|'.join(DAYS)}|the)(?: the)? (?:\d\d?(?:st|nd|rd|th)|{any_of(UNITS)})|"
                   rf"(?:{'|'.join(MONTHS)}) (?:the )?\d\d?(?:st|nd|rd|th)?|(?:no|not) later than|(?:on|every|each) (?:(?:{'|'.join(DAYS)}|weekday|weekend) )?(?:mornings?|afternoons?|evenings?|nights?)|in the (?:mornings|afternoons|evenings)|(?:on )?(?:week|school|work)(?:nights|days)|{TYPED}|(?:on|by|before|after|until|till) {BARE}|by|until|till|before|after){YEAR}$")
FEAST = re.compile(r"\b(?:black|good|cyber|ash|palm|easter|fat|shrove|super bowl) (?:friday|monday|tuesday|wednesday|sunday)\b")       # days with a name of their own: "about Black Friday at 9" is not "Black", on Friday
HALF = re.compile(r"\b(?:(morning|breakfast)|evening|night|nightly|bedtime|dinner|supper)\b")
CLOCKED = re.compile(rf"\b(?:{HOUR}|[0-5]\d) (?:am|pm|o'clock)\b|\bat (?:{HOUR})\b")
RELATIVE = re.compile(rf"\bin (?:an?|another|few|several|half|\d+|{SIXTY})(?: [\w-]+){{0,3}} (?:seconds?|minutes?|hours?|days?|weekdays?|weekends?|weeks?|fortnights?|months?|years?)\b")
# What is left in the name when only part of a time was read: "at half" before "seven tonight", or "Friday week" before "at noon".
SLIP = re.compile(rf"(?:{CLOCKED.pattern}|\b(?:at|for) .*).*\b(?:no|nope|or|sorry|wait|actually|rather|i mean)$|(?<!\w)(?:the|my|our|your|a)$|"
                  r"\b(?:half|arvo|(?:weeks?|fortnights?)(?:'?s? time)?|diwali|anzac day|hogmanay)$")         # "6 am, no, 7 am", "at 3 or 3:30". And "about my 3 pm" is what it is about
# "Remind me to pay rent mañana at five": the day he named is still in the label.
OTHER_DAYS = {day for d in tongue.ALL.values() for names in d.get("when", {}).get("week", ()) for day in names.split("|")}
OTHER_DAYS.update(day for d in tongue.ALL.values() for names in d.get("when", {}).get("days", {}).values() for day in names)
OTHER_DAY = re.compile(rf"\b(?:{tongue.either(OTHER_DAYS)})$")
# Where a day or a time can begin at the end of what it is about: "a ticket for Friday" has none
APART = "(?<! for)(?<! by)(?<! on)(?<! of)(?<! at)(?<! to)(?<! the)(?<! my)(?<! before)(?<! after)(?<! until)(?<! from)(?<! since)(?<! next)(?<! last)(?<! about)(?<! with)(?<! and) "
OTHER_DATE = re.compile(rf"{APART}(?:(?:on )?(?:the )?{TYPED}|on (?:{BARE}|{FESTIVE}|{OCCASION})|in (?:{'|'.join(MONTHS)})){YEAR}$")
CUT_OFF = re.compile(rf"\bat (?:\w+ ){{0,3}}(?:past|\d\d?|{any_of(reflex.NUMBERS)})$")         # "at 11" or "at half past" in front of "noon"
SPEAKS = re.compile(r"\b(?:wake|get me up|alarm|remind|reminder)\b")


# After punctuation is gone, a trailing month/day pair is ambiguous. A chapter,
# a software version or part of a phone number still belongs to the label.
DATE_PAIR = re.compile(rf"{APART}({DAY_NO}) ({DAY_NO})(?: \d\d)?$")


def possible_date(text):
    pair = DATE_PAIR.search(text)
    return bool(pair and min(int(pair[1]), int(pair[2])) <= 12 and not re.search(
        r"\b(?:chapter|section|page|version|part|episode|volume|level|\d+)$", text[:pair.start()]))


def read(text, tail=""):
    """The day and the time in these words, if they are nothing else. tail: at the end of what it is about, where a bare number is no time, and "for four" is only one for an alarm."""
    got, text = {}, text if tail else re.sub(r"^for (?!the \w+(?: \w+)?$)", "", re.sub(r"^for the (?=\d)", "on the ", text))        # "a reminder for tomorrow at 4"
    while text:
        for name, rule in (("often", OFTEN), ("every", EVERY), ("day", DAY), ("time", TIME)):
            m = None if name in got else rule.match(text)
            if m and not (name == "time" and tail and not (m["at"] and (m["at"] != "for" or tail == "alarm") or m["noon"] or m["twelve"] or m["part"] or m["oc"])):
                got[name], text = m, text[m.end():].lstrip()
                break
        else:
            return None
    return got if got and len({"often", "every", "day"} & set(got)) < 2 and not ("often" in got and "time" in got) else None


def of_time(m):
    """Hour, minute, which half of the day he said, and whether the hour can only be one."""
    if (anchor := m["noon"] or m["twelve"]) and m["part"]:
        if m["part"] not in (("am", "at night", "tonight") if anchor == "midnight" else ("pm",)):
            return None                         # "12 noon tonight" has no unambiguous hour
    if m["noon"]:
        return (0, 0, "midnight", True) if m["noon"] == "midnight" else (12, 0, "", True)
    n = lambda x: reflex.number(re.sub(r"^oh? ", "", x))
    if m["twelve"]:                             # "ten to noon"
        off = 30 if m["off"] == "half" else 15 if "quarter" in m["off"] else n(m["off"])
        early, night = m["way"] not in ("past", "after"), m["twelve"] == "midnight"
        return None if not off or off > 59 or m["off"] == "half" and m["way"] != "past" else (23 if night else 11, 60 - off, "", True) if early else (0, off, "midnight", True) if night else (12, off, "", True)
    raw = m["h"] or m["h2"] or m["both"][:-2]
    h, minute, exact = n(raw), n(m["m"] or (m["both"] or "")[-2:] or "0"), raw[0] == "0" and bool(m["m"] or m["both"]) and not m["part"]        # "0605" is as sure as "06:05", and "06:05 pm" is the evening
    if m["off"]:
        off = 30 if m["off"] == "half" else 15 if "quarter" in m["off"] else n(m["off"])
        if not off or off > 59 or h > 12 or m["off"] == "half" and m["way"] != "past" or off < 13 and off not in (5, 10) and m["way"] in ("to", "till") and " minute" not in m[0]:
            return None                         # "from 6 to 8 pm" is no 7:54
        if h == 12 and m["way"] not in ("past", "after") and m["part"] in ("am", "pm"):
            return None                         # "a quarter to 12 pm": before noon, or in the evening?
        h, minute = (h, off) if m["way"] in ("past", "after") else (h - 1 if h > 1 else 12, 60 - off)
        if h and not n(raw):
            h = 23                              # "quarter to 0" is before midnight, not before one
    return None if h > 23 or minute > 59 or m["oc"] and h > 12 else (h, minute, m["part"] or "", exact or h > 12 or h == 0)


def usual(h, alarm):
    """Nobody said which half of the day: what people mean by it on some other day."""
    return h if h == 12 or (4 if alarm else 7) <= h < 12 else h + 12


def count(text):
    """A whole number of days or intervals. 'Half' and 'full' are percentages only on a volume control."""
    n = reflex.hundreds(text)
    return n if isinstance(n, int) and 0 < n <= 100 else None


def on_day(m, now):
    """The day he named: a date, or None if there is none such."""
    today = now.date()
    if m["near"]:
        return today + dt.timedelta({"tomorrow": 1, "the day after tomorrow": 2}.get(m["near"], 0))
    if m["week"]:
        return today + dt.timedelta((DAYS.index(m["week"]) - today.weekday()) % 7)
    if m["n"]:
        n = 1 if m["n"] == "a" else count(m["n"])
        return today + dt.timedelta(n * (7 if "week" in m["unit"] else 1)) if n else None
    raw, month, by = m["d"] or m["d2"] or m["d3"], m["mon"] or m["mon2"], m["by"] or m["by2"]
    d = UNITS.get(raw) or int(re.sub(r"\D", "", raw))
    for k in range(48):                         # the next one there is: the 31st, or February 29
        y, mo = (today.year + k, MONTHS.index(month) + 1) if month else (today.year + (today.month - 1 + k) // 12, (today.month - 1 + k) % 12 + 1)
        try:
            day = dt.date(int(m["year"] or y), mo, d)
        except ValueError:
            continue
        if day >= today:
            return day if not by or DAYS[day.weekday()] == by else None        # "Tuesday the 29th", and the 29th is a Friday: one of them is wrong
    return None


def meant(got, alarm, wake, now):
    """The step for what was read, or None when only somebody who thinks can tell."""
    if m := got.get("often"):
        n = 30 if m["half"] else (count(m["n"]) or 0 if m["n"] else 1) * (60 if m["unit"].startswith("h") else 1)
        return dict(every=n) if not alarm and n and 1 <= n <= 86400 else None
    day, every, today, morning = got.get("day"), got.get("every"), now.date(), ("am", "morning")
    of = next((x for m in (day, every) if m for x in (m["of"], m["of2"]) if x), "") or ("night" if day and day["near"] == "tonight" else "")
    t = of_time(got["time"]) if "time" in got else None if of or alarm or not day or day["near"] else (now.hour, now.minute, "", True) if day["n"] else (9, 0, "", True)
    if not t:                                   # "tomorrow", "every day": when exactly? A date alone is in the morning, "in three days" is at this time of day
        return None
    h, m, part, sure = t
    if of and "time" in got and (anchor := got["time"]["noon"] or got["time"]["twelve"]):
        if of != ("night" if anchor == "midnight" else "morning" if h < 12 else "afternoon"):
            return None                         # "tonight at 12 noon" in the other order
    if part and of and part != "midnight" and part.endswith(morning) != (of == "morning") and not (of == "night" and part == "am" and h % 12 < 5):
        return None                             # "tomorrow morning at 7 pm"
    half, night = part or of, "night" in part or of == "night"
    if half and not sure:
        h, sure = h % 12 + 12 * (not half.endswith(morning) and not (night or "evening" in half and h == 12) or night and part not in morning and 5 <= h < 12), True
    elif half and part != "midnight" and (h < 12) != half.endswith(morning) and not (night and h < 5):
        return None                             # "15:00 in the morning"
    full = tongue.code != "en"                  # his clock counts to 24: the evening is "18 Uhr 45" there and midnight "0 Uhr", so for an alarm 6:45 is the morning and 12 is noon
    if alarm and not sure and 0 < h < 4 and (every or day and day["near"] != "today"):
        return None                             # "tomorrow at 3": before the early flight, or in the afternoon?
    if day and now.hour < 4 and day["near"] in ("tomorrow", "the day after tomorrow"):
        return None                             # at twenty to one "tomorrow at 8" is mostly after this night, not a day later
    late = night and h < 5                      # the night goes on after midnight
    at = lambda hour: dict(at=f"{hour:02}:{m:02}")
    stamp = lambda d, hour: dt.datetime.combine(d, dt.time(hour, m))
    if every:
        some = every["list"] or every["plural"]
        days = SPANS["weekdays"] if every["work"] else SPANS["weekends"] if every["end"] else sorted({DAYS.index(x) for x in re.findall("|".join(DAYS), some)}) if some else SPANS["daily"]
        if part == "midnight" and len(days) < 7:
            return None                         # Friday at midnight: the night before or the one after?
        return dict(at(h if sure else usual(h, alarm)), days=sorted((d + late) % 7 for d in days))
    if sure and (target := stamp(today, h)) <= now and (not day or on_day(day, now) == today):
        # During the first 1:40 the second 1:30 can still be ahead. Keep today's
        # date so row() can select that occurrence instead of skipping a day or week.
        if target.timestamp() <= now.timestamp() < target.replace(fold=1).timestamp():
            return dict(at(h), on=today.isoformat())
    if day or part.startswith(("this", "tonight")):
        date = on_day(day, now) if day else today
        if not date or part == "midnight" and date != today:
            return None
        if late and not (date == today and stamp(date, h) > now):
            date += dt.timedelta(1)
        hours = [h] if sure else [h % 12, h % 12 + 12] if date == today else [usual(h, alarm)]
        hit = next((x for x in hours if stamp(date, x) > now), None)
        if hit is None and day and day["week"]:         # it is Friday, and he means the next one
            date, hit = date + dt.timedelta(7), h if sure else usual(h, alarm)
        return dict(at(hit), on=date.isoformat()) if hit is not None else None
    soon, other = sorted(min(x for k in (0, 1) if (x := stamp(today + dt.timedelta(k), hour)) > now) for hour in ([h, h] if sure else [h % 12, h % 12 + 12]))
    hours = (soon - now).total_seconds() / 3600
    if not sure and ((not 1 <= soon.hour < 17 if full else 17 <= soon.hour < 23) and not (now.hour < 18 and hours <= (2 if wake or full else 8)) if alarm else soon.hour < 6 and hours > 4):
        soon = other
    if alarm and not sure and not full and soon.hour == 0:
        return None                             # "an alarm for 12", said at two: noon or midnight?
    # "wake me at seven", said in the evening, is the morning; "remind me at five to call mom" is not the middle of the night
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
            what, more = tail(text[x.end():], alarm, "day" in got or "every" in got)
            if more and "time" in got and ("day" in more or "every" in more) and "time" not in more and not {"day", "every"} & set(got):
                return None, ""                 # "at five to get ready for the meeting on Friday": is Friday the reminder's or the meeting's?
            return (got | more, named(what)) if more and "often" not in got and set(more) == {"time"} and "time" not in got else (got, named(text[x.end():]))
    what, got = tail(text, alarm) if re.match(CALLED + " ", text) else ("", None)
    return got, named(what)


def tail(text, alarm, dated=False):
    """What it is about, and the time at the end of it. "A ticket for Friday" has none. dated: the day is known already."""
    for x in re.finditer(APART, text):
        if got := read(text[x.end():], "alarm" if alarm else "reminder"):
            what = text[:x.start()]
            if FEAST.search(text) or "time" in got and got["time"]["noon"] and not got["time"]["at"] and CUT_OFF.search(what):
                return text, None
            if not alarm and (reflex.WANTS.search(re.sub(rf"^{CALLED}(?<!that) ", "", what)) or not (dated or "day" in got or "every" in got) and (DATED.search(what) or DATED.search(HALF_DAY.sub("", what)))):
                return text, None               # "that the call is at 5", "the dentist on New Year's Eve at 3"
            return text[:x.start()], got
    return text, None


def interval_limit(said):
    # An ordinal in the subject ("ask for a second opinion") is not
    # a time limit. Do not strip bare durations or a trailing limit.
    return INTERVAL_LIMIT.search(re.sub(
        r"\bfor a second (?!(?:to|in|and|or|then|more|only|before|after|until|from|at|every|please|starting|for)\b)(?=[a-z])",
        "for another ", said))


def asked(said, now=None):
    """said: reflex.plain() of his words. Two things at once, or anything that is not clear, is for the brain."""
    if not SPEAKS.search(said) or len(said) > 200:
        return None
    if NTH_DAY.search(said):
        return None                             # "the last Friday of January at nine" is not just "at nine"
    if re.match(r"(?:the|my) ", said):
        return None                             # "my 7 am alarm": which one he means, and no order to set it
    if not re.search(r"\b(?:move|change|shift|push|switch|reschedule|from)\b", said):
        said = re.sub(r"\b(?:(?:every|each|on) )?monday (?:to|through|thru|till|until) friday\b", "every weekday", said)
    said, now = re.sub(r"\b([ap]) m\b", r"\1m", re.sub(r"(?<=\d)(am|pm)\b", r" \1", said)), dt.datetime.fromtimestamp(time.time() if now is None else now)
    for alarm, rule in [(True, x) for x in ALARMS] + [(False, x) for x in REMINDERS]:
        if not (m := rule.fullmatch(said)):
            continue
        d = m.groupdict()
        first = d.get("b") or ""
        if first and reflex.NO_NAME.search(first):
            return None                         # "cancel alarm for 6:30"
        if alarm and "rest" in d and (span := SPAN.fullmatch(d["rest"])) and (seconds := reflex.seconds(span["span"])):
            return dict(seconds=round(seconds), alarm=True) if 60 <= seconds <= 86400 else None        # "wake me in twenty minutes"
        got, name = split(re.sub(r"^to (?=\S+(?: \S+){0,3}$)", "for ", d["rest"]) if alarm else d["rest"], alarm) if "rest" in d else (read(d["when"]), named(d["a"]))
        if first in ("daily", "weekday", "weekend") and got:
            got = read("every " + first.replace("daily", "day") + " " + got["time"][0]) if set(got) == {"time"} else None
        elif first and first != "new":
            name = name or first
        if got and "time" in got and not (got["time"]["part"] or got["time"]["noon"]) and OPEN.search(name):
            return None                         # "at nine to call Ana in the evening": is that nine in the evening, or what the call is?
        whole = HALF_DAY.sub("", name)
        if name and (read(re.sub("^to ", "", name)) or alarm and read(whole) or re.match(r"(?:to|through|thru) (?:" + "|".join(DAYS) + r")\b", name) or alarm and (DATED.search(name) or DATED.search(whole) or re.fullmatch(BARE, whole))):
            return None                         # "for seven, for seven thirty", "at seven Tuesday to Friday", "for 12/24/26 at seven"
        if got and RELATIVE.search(name if "day" in got else said):
            return None                         # "in two business days" must not be lost on either side of "at nine"
        if got and name and set(got) == {"time"} and any(possible_date(x) or OTHER_DATE.search(x) or {"day", "every"} & set(tail(x, alarm, True)[1] or ()) for x in (name, whole)):
            return None                         # "at six to call Sam on Feb 29", "at six remind me to call Sam on Friday evening": not today
        if got and name and tongue.code == "en" and set(got) == {"time"} and OTHER_DAY.search(tongue.plain(name)):
            return None
        if got and (SLIP.search(name) or "time" not in got and CLOCKED.search(name)):
            return None                         # "about the 3 pm meeting on Friday": nine in the morning is a guess
        open_ = lambda text: re.sub(r" for the (?:day|night)$", "", text) if got and "every" in got else text        # "every night at 11 to lock up for the night" has no end, "every hour ... for the night" has one
        if got and "often" in got and interval_limit(said):
            return None
        if got and ("every" in got or "often" in got) and (LIMIT.search(open_(name)) or re.search(r"\b(?:until|till|except|unless|for (?!every|each)\w+ (?:days?|weeks?|months?))\b", open_(said))):
            return None
        if got and (name or alarm) and not (reflex.unclear(name) or VAGUE.search(name) or SPEAKS.search(name) or first in ("recurring", "repeating")):
            step = meant(got, alarm, "wake me" in said or "get me up" in said, now)
            if step and "at" in step and (half := HALF.search(name)) and "time" in got and not got["time"]["part"] and (int(step["at"][:2]) < 12) != bool(half[1]):
                return None                     # "at eight to take my evening pill"
            if step and alarm and "at" in step and int(step["at"][:2]) > 11 and re.search(r"\d am\b", name) and not got["time"]["part"]:
                return None                     # "for 5:45 for the 7 am train" is not a quarter to six in the evening
            return step and dict(step, **({"alarm": True} if alarm else {}), **({"for": name} if name else {}))
    return None


# ---- the line for the list -------------------------------------------------
def on_clock(text):
    """"18:05" for "18:05", "6:05 PM", "18:05:00" and "6 PM", or nothing."""
    m = re.fullmatch(r"(\d\d?)(?::(\d\d)(?::00)?)?(?: ?([ap])\.?m\.?)?", str(text or "").strip().casefold())
    if not m or not (m[2] or m[3]):
        return ""
    h, minute = int(m[1]), int(m[2] or 0)
    if m[3] and 1 <= h <= 12:
        h = h % 12 + 12 * (m[3] == "p")
    return f"{h:02}:{minute:02}" if h < 24 and minute < 60 else ""


def week(days):
    """The days in "weekdays", "mon, wed", ["Mon-Fri"] or [0, 2], 0 is Monday. Nothing if a word of it is no day: half of what he wants is worse than being asked again."""
    days = list(days) if isinstance(days, (list, tuple)) else [days]
    if days and all(type(d) is int for d in days):
        return sorted(set(days)) if set(days) <= set(range(7)) else []
    text = re.sub(r" ?(?:[-\u2013]|\b(?:to|through|thru|until|till)\b) ?", " - ", re.sub(r"\bevery ?day\b|\beach day\b", "daily", " , ".join(map(str, days)).casefold()))
    out, last, to = set(), None, False
    for x in re.findall(r"[^\W_]+|-", text):
        if x in ("every", "each", "on", "and"):
            continue
        if x == "-":
            if last is None or to:
                return []
            to = True
            continue
        n = next((n for n, d in enumerate(DAYS) if len(x) > 1 and d.startswith(x) or x == d + "s"), None)
        span = SPANS.get(x) or SPANS.get(x + "s")
        if n is None and (not span or to):
            return []
        out |= set(span) if n is None else {(last + k) % 7 for k in range((n - last) % 7 + 1)} if to else {n}
        last, to = n, False
    return [] if to else sorted(out)


def row(step, now):
    """What he or the planner wants, as {at, what, kind, and days with clock, or every}. Raises ValueError with words for him."""
    what = str(step.get("for") or "").strip()[:120].encode("utf-8", "ignore").decode()
    alarm = step.get("alarm") is True
    out = dict(at=0.0, what=what or ("Alarm" if alarm else "Reminder"), kind="alarm" if alarm else "reminder")
    if step.get("every"):
        if not 1 <= float(step["every"]) <= 60 * 24 * 60:
            raise ValueError("that is not a time I can set")
        return dict(out, at=now + 60 * float(step["every"]), every=float(step["every"]))
    if not (clock := on_clock(step.get("at"))):
        raise ValueError("it needs a time, such as 18:30")
    days = []
    if step.get("days"):
        days = week(step["days"])
        if not days:
            raise ValueError("it needs days, such as daily, weekdays or mon")
        out.update(days=days, clock=clock)
    try:
        date = dt.date.fromisoformat(str(step["on"])) if not days and step.get("on") else None
    except ValueError:
        raise ValueError("that is not a date")
    out["at"] = at(date, clock) if date else following(out if days else dict(clock=clock, days=SPANS["daily"]), now)
    today = date or dt.datetime.fromtimestamp(now).date()
    if (not days or today.weekday() in days) and at(today, clock) <= now < (again := at(today, clock, 1)):       # the night the clocks go back has this time twice, and only the first one is over
        out["at"] = again
    if not days:                                # only a one-off has a fixed date, see pc.Timers.moved
        out.update(on=(date or dt.datetime.fromtimestamp(out["at"]).date()).isoformat(), clock=clock)
    if out["at"] <= now:
        raise ValueError("that time is already over")
    if out["at"] > now + FAR:
        raise ValueError("that is too far away")
    return out


def at(date, clock, fold=0):
    """fold=1: the second time it is this late, where the clocks go back."""
    return dt.datetime.combine(date, dt.time(*map(int, clock.split(":")), fold=fold)).timestamp()


def on_date(t, day):
    """Keep a second occurrence chosen when setting the alarm. Subsequent days still have just one ring."""
    first = at(day, t["clock"]) + t["at"] % 1
    if first < t["at"] and abs(at(day, t["clock"], 1) + t["at"] % 1 - t["at"]) < 1:
        return t["at"]
    return first


def there(t):
    """When a line that rings once is due by the clock of the time zone the PC is in now. One that was set as "in an hour" has no such clock."""
    return on_date(t, dt.date.fromisoformat(t["on"])) if t.get("on") else t["at"]


def here(t, now, listed=()):
    """When a line is due by the clock of the time zone the PC is in now, also if its old moment has passed: an alarm for seven in New York is not over at five in Los Angeles. listed: see days_of."""
    if not t.get("days"):
        return there(t)
    day = next((day for moment, day in listed if abs(moment - t["at"]) < 1), None)
    new = on_date(t, dt.date.fromisoformat(day)) if day else t["at"]
    if abs(new - t["at"]) < 1 and settled(t):
        return t["at"]
    return new if day and (new > now or t["at"] <= now) else following(t, now)          # over here, and not yet where he came from: that one he has skipped by travelling


def days_of(t):
    """The moments under which Windows gets a line that comes back, each with its day. In another time zone the moments are no longer to be had from the clock, and the days not from the moments."""
    return [[x, dt.datetime.fromtimestamp(x).date().isoformat()] for x in ahead(t)] if t.get("days") else []


def listing(saved):
    """The old moments and their dates from the timer file, checked independently of the timer itself."""
    out = []
    for moment, day in saved:
        moment, date = float(moment), dt.date.fromisoformat(day)
        dt.datetime.fromtimestamp(moment)
        at(date, "00:00")
        out.append([moment, date.isoformat()])
    return out


def settled(t):
    """Whether it is due by the clock of the time zone the PC is in now."""
    if not t.get("days"):
        return True
    day = dt.datetime.fromtimestamp(t["at"]).date()
    return day.weekday() in t["days"] and abs(on_date(t, day) - t["at"]) < 1


def elapsed_intervals(t, now):
    """Whole intervals since the first ring. Compare actual timestamps at the rounding boundary."""
    start, step = t["at"], 60 * t["every"]
    n = int(max(0, now - start) // step)
    if start + (n + 1) * step <= now:
        return n + 1
    return n - 1 if n and start + n * step > now else n


def following(t, after):
    """The next time a line that comes back is due, after this moment. The thousandths stay as they are: two at the same minute differ in them, see pc.Timers.put."""
    if t.get("every"):
        step = 60 * t["every"]
        return t["at"] + step * (elapsed_intervals(t, after) + 1)
    day = dt.datetime.fromtimestamp(after).date()
    return next(x for n in range(9) if (day + dt.timedelta(n)).weekday() in t["days"] and (x := at(day + dt.timedelta(n), t["clock"]) + t.get("at", 0) % 1) > after)


def catch_up(t, now):
    """A line that is due. When it last was, however long the PC was off, and when it is again, or None."""
    last = t["at"]
    if not (t.get("days") or t.get("every")):
        return last, None
    if t.get("every"):
        last += 60 * t["every"] * elapsed_intervals(t, now)
    else:
        days = (dt.datetime.fromtimestamp(now).date() - dt.timedelta(n) for n in range(8))
        last = next((x for d in days if d.weekday() in t["days"] and last <= (x := at(d, t["clock"]) + last % 1) <= now), last)
    return last, following(t, now)


def ahead(t, most=14):
    """Its next moments, for Windows' own list: a line that comes back rings on while this program is closed."""
    out = [t["at"]]
    while len(out) < most and (t.get("days") or t.get("every")):
        out.append(following(t, out[-1]))
    return out


def sound(t):
    """A line from the file, if it makes sense. Raises whatever it likes otherwise."""
    out = dict(at=float(t["at"]), what=str(t["what"]), **{k: t[k] for k in KEYS if t.get(k)})
    dt.datetime.fromtimestamp(out["at"])       # a number can still be no date, and stop the other timers
    if "days" in out and "every" in out or "left" in out and "rang" in out:
        raise ValueError("conflicting timer settings")
    if out.get("days") and not (isinstance(out["days"], list) and all(type(d) is int and 0 <= d < 7 for d in out["days"])):
        raise ValueError("not days of the week")
    if "clock" in out and on_clock(out["clock"]) != out["clock"]:
        raise ValueError("not a time on the clock")
    if not 1 <= out.get("every", 1) <= 60 * 24 * 60:
        raise ValueError("that is not an interval I can set")
    if out.get("days") or out.get("every"):
        dt.datetime.fromtimestamp(ahead(out)[-1])
    elif out.get("on"):
        there(out)
    if "rang" in out:
        out["rang"] = float(out["rang"])
        dt.datetime.fromtimestamp(out["rang"])
    if "left" in out:
        out["left"] = float(out["left"])
        if not 0 < out["left"] <= FAR:
            raise ValueError("no time that can be left")
    return out


# ---- in words ---------------------------------------------------------------
def often(t):
    """"every weekday", "every Monday and Thursday", "every 30 minutes"; nothing for a line that rings once."""
    if t.get("every"):
        n, unit = (t["every"] / 60, "hour") if t["every"] % 60 == 0 else (t["every"], "minute")
        return f"every {unit}" if n == 1 else f"every {n:g} {unit}s"
    if not t.get("days"):
        return ""
    span, names = next((n for n in SPANS if SPANS[n] == t["days"]), ""), [DAYS[d].capitalize() for d in t["days"]]
    return dict(daily="every day", weekdays="every weekday", weekends="every Saturday and Sunday").get(span) or "every " + " and ".join(filter(None, (", ".join(names[:-1]), names[-1])))


def at_times(t):
    """"every weekday at 9:00 AM", for one that comes back, and "at 9:00 AM" for one that does not."""
    if t.get("left"):
        return "paused"
    if t.get("every"):
        return often(t)
    # When the clocks go forward the next ring may be at 3:30, but every day is still 2:30.
    moment = dt.time(*map(int, t["clock"].split(":"))) if t.get("clock") else dt.datetime.fromtimestamp(t["at"])
    return (often(t) + " at " + time_of_day(moment)).strip()


def time_of_day(t):
    return t.strftime("%I:%M %p").lstrip("0") if tongue.code == "en" else f"{t.hour:02}:{t.minute:02}"


def clock(at, day=True, now=None):
    """"6:10 PM", with the day if that is not today."""
    t, today = dt.datetime.fromtimestamp(at), dt.datetime.fromtimestamp(time.time() if now is None else now).date()
    days = (t.date() - today).days * day
    return time_of_day(t) + ("" if days == 0 else " tomorrow" if days == 1 else t.strftime(" on %A" if -7 < days < 7 else f" on %B {t.day}" + ("" if t.year == today.year else ", %Y")))


def told(t, now=None):
    """What is set, for "Okay, ...": when he hears the time he notices a wrong one."""
    what = "" if t["what"] in ("Alarm", "Reminder") else t["what"]
    at = at_times(t) if often(t) else "at " + clock(t["at"], True, now)
    if at.endswith(" tomorrow") and dt.datetime.fromtimestamp(time.time() if now is None else now).hour < 5:
        at += dt.datetime.fromtimestamp(t["at"]).strftime(", on %A")        # after midnight many say tomorrow and mean the morning that comes
    return (f"the alarm rings {at}" if t.get("kind") == "alarm" else f"I'll remind you {at}") + (f" {yours(what)}" if what.startswith("to ") else what and f": {yours(what)}")


def brief(step):
    """A step of the planner, for the bar while it works: "Set a timer for 20 minutes", "Set an alarm for 06:30"."""
    if step.get("cancel"):
        return f"Cancelled {step['cancel']}"
    kind = "an alarm" if step.get("alarm") is True else "a reminder" if step.get("at") or step.get("every") or str(step.get("for")).startswith("to ") else "a timer"
    return f"Set {kind} " + (f"every {step['every']} minutes" if step.get("every") else f"for {step.get('at') or reflex.lasting(round(60 * float(step.get('minutes') or 0) + float(step.get('seconds') or 0)))}")


def length(name):
    """The seconds in "the 10 minute pasta timer", and the words besides them, or nothing."""
    said = words.clean(name.replace("-", " "))
    for i in range(len(said)):
        m = re.match(reflex.SPANS + "(?= |$)", rest := " ".join(said[i:]))
        if m and (seconds := reflex.seconds(m[1])):
            return round(seconds), [*said[:i], *rest[m.end():].split()]
    return None


def timer_number(rows, name):
    """A bare number can name a numbered timer. Keep leading zeroes distinct."""
    number = " ".join(words.numbers(name))
    if number.isdigit() and any(not row.get("kind") and row["what"].isdigit() for row in rows):
        return number


def called(t, name):
    """Does he mean this one by "7 am", "laundry", "daily"? A number is its time, to the minute."""
    said = [str(reflex.number(x) or x) for x in re.sub(r"\b([ap]) m\b", r"\1m", name).split() if x not in ("the", "my", "o'clock", "clock", "o", "at", "for", "00")]
    hour, minute, half = dt.datetime.fromtimestamp(t["at"]).strftime("%I %M %p").lstrip("0").casefold().split()         # not clock(): that has no AM and PM in other languages
    numbers = [x.lstrip("0") for x in said if x.isdigit()]
    label = set(words.clean(t["what"]))
    if numbers and re.search(r"\d", t["what"]) and any(x in label and not x.isdigit() for x in said) and not words.same_numbers(" ".join(words.numbers(name)), t["what"]):
        return False                            # "room 12" is not "room 120" even if the timer rings at twelve
    has = label | {half, str(t.get("kind")), "daily" if t.get("days") == SPANS["daily"] else ""} | set(words.clean(often(t)))
    return bool(said) and numbers in ([], [hour] + [minute.lstrip("0")] * (minute != "00")) and {x for x in said if not x.isdigit()} <= has


def yours(what):
    """His words, said back to him: "to call my mom" is "to call your mom"."""
    turn = {"my": "your", "i": "you", "i'm": "you're", "i've": "you've", "i'll": "you'll", "me": "you", "mine": "yours", "myself": "yourself", "i am": "you are", "am i": "are you"}
    return re.sub(rf"(?i)(?:\d|\b(?:{any_of([*reflex.NUMBERS, *reflex.TENS])}|clock)) am\b|\b(?:am i(?!')|i'm|i've|i'll|myself|mine|my|me|i(?! am\b)|i am)\b", lambda m: turn.get(m[0].casefold(), m[0]), what)        # the "am" of "7 am" stays


# ---- a timer that runs already --------------------------------------------------
EXTRA = re.compile(r"\b(more|extra|additional) (hours?|minutes?|mins?|seconds?|secs?)\b")
ANOTHER = re.compile(rf"\b(?:another|an (?:extra|additional)) (?:(?=(?:hour|minute|min|second|sec)\b)|({reflex.SPAN}))")
S, WHO = reflex.SPANS.replace("(", "(?P<span>", 1), r"(?P<who>[\w']+(?: [\w']+){0,6})"
LONGER = [re.compile(x) for x in (rf"add {S}(?: more)?(?: (?:on|to|onto|for) {WHO})?", rf"(?:(?:put|set|give me|i need|just) )?{S} more (?:on|to|onto|for|with) {WHO}", rf"put {S} (?:on|onto) {WHO}", rf"give {WHO} {S} more",
                                  rf"(?:extend|lengthen) {WHO} by {S}", rf"make {WHO} {S} longer")]
SHORTER = [re.compile(x) for x in (rf"(?:take|knock|shave|cut) {S} (?:off|from|off of|away from)(?: {WHO})?", rf"(?:take|knock|shave|cut) off {S}", rf"(?:subtract|remove|deduct) {S} from {WHO}", rf"shorten {WHO} by {S}", rf"make {WHO} {S} shorter")]
HOLD = [re.compile(x) for x in (rf"(?:pause|hold|freeze|halt|suspend) {WHO}", rf"(?:put|set) {WHO} on (?:pause|hold)")]
GO_ON = [re.compile(x) for x in (rf"(?:resume|unpause|unfreeze|continue|(?:carry|go|keep) on with|keep going with) {WHO}", rf"let {WHO} (?:run|go) on", rf"start {WHO} again")]
ONE = re.compile(r"(?:(?:the|my|that|this) )?(?:(?P<a>(?!(?:the|my|an?)\b)[\w']+(?: [\w']+){0,5}?) )?timer(?P<s>s)?(?: (?:for|called|about) (?:(?:the|my) )?(?P<b>.+))?")
ALL = re.compile(r"(?:all|both)(?: of)?(?: (?:the|my))?|every")
WHILE = {"bit", "bits", "moment", "moments", "while", "second", "seconds", "sec", "secs", "min", "mins", "minute", "minutes", "hour", "hours", "hr", "hrs",
         "day", "days", "week", "weeks", "month", "months", "year", "years", "few", "couple", "several", "little", "next", "another", "rest", "half", "quarter",
         "everything", "everybody", "everyone", "us", "them", "time", "being", "soon", "quick", "forever", "ages", "weekend", "weekdays"}


def change(said):
    """said: his words, clean. Gives {act: more, less, pause or on; seconds; name; every}, or nothing. Pausing needs the word timer: "pause" and "pause the video" are for what plays.
    more and less without it are for one that has just this name, and it is the caller who knows whether there is any."""
    said = EXTRA.sub(r"\2 more", ANOTHER.sub(lambda m: f"{m[1]} more " if m[1] else "one more ", said))
    said = " ".join(EXTRA.sub(r"\2 more", said).split())
    for act, rules in (("more", LONGER), ("less", SHORTER), ("pause", HOLD), ("on", GO_ON)):
        for m in filter(None, (rule.fullmatch(said) for rule in rules)):
            d = m.groupdict()
            seconds, who = reflex.seconds(d["span"]) if "span" in d else 0, d.get("who") or ""
            if seconds is None or "span" in d and not 1 <= seconds <= 86400:
                return None
            t = ONE.fullmatch(who)
            every = bool(t and (t["s"] or t["a"] == "every"))
            all_ = bool(t and ALL.fullmatch(t["a"] or ""))
            before = t["a"] if t and not all_ else ""
            after = (t["b"] or "") if t else ""
            if all_ and after and all(w.isdigit() or reflex.number(w) is not None or w in words.SMALL | words.FILLER | WHILE for w in words.clean(after)):
                after = ""                # "for a bit", "for 5 minutes", "for us": how long, or who for, not a name
            name = (before or after) if t else re.sub(r"^(?:the|my|that) ", "", who)
            if before and t["b"] or not t and (act in ("pause", "on") or bool(who) and set(name.split()) <= words.SMALL | {"it", "this", "that", "me", "one"}) or reflex.JOINED.search(name):
                return None
            return dict(act=act, name=name, **({"seconds": round(seconds)} if seconds else {}), **({"every": True} if every else {}))
    return None


def matches_name(t, name):
    """The words can come in any order, but the numbers in a label have to stay together."""
    return set(words.clean(name)) <= set(words.clean(t["what"])) and words.same_numbers(name, t["what"])


def which(rows, name, still=None):
    """The timers he can mean by this name, all of them without one. Not the alarms and reminders at a time on the clock: those have no time that runs.
    still: he wants one that stands, or one that runs, and gets another only if there is none like that."""
    rows = [t for t in rows if not t.get("kind") and not often(t)]

    def fit(name):
        said = words.clean(name)
        hit = [t for t in rows if matches_name(t, name)] if said else [t for t in rows if not t["what"].startswith("to ")] or rows
        hit = said and [t for t in hit if words.clean(t["what"]) == said] or hit         # "pasta", beside "pasta sauce"
        return [t for t in hit if still is None or ("left" in t) == still] or hit
    order, _, rest = name.partition(" ")
    if (hit := fit(name)) or order not in ("first", "next", "last"):
        return hit
    hit = sorted(fit(rest), key=lambda t: t.get("left") or t["at"] - time.time())       # "the first timer", "the first pasta timer"
    return hit[-1:] if order == "last" else hit[:1]


# ---- his answer ---------------------------------------------------------------
LEAD = re.compile(r"^(?:(?:ok|okay|alright|all right|hey|terp ?pilot|terp|please|yeah|yep|yes|no|oh|just|and|thanks|thank you|can you|could you|sure|ugh|god|i'm up|i'm awake) )+")
HEARD_ = (r"(?:ok|okay|okey|alright|all right|yes|yeah|yep|yup|sure|fine|cool|thanks|thank you|got it|gotcha|done|on it|will do|i will|i know|i did(?: it| that)?|i(?:'m| am) (?:up|awake|on it|coming|doing it|getting up)|i (?:hear|heard) (?:you|it|that)|already (?:did|done|took|taken)(?: (?:it|them|that))?|i'll do it|"
                   r"i(?:'ve| have)? (?:just |already )?(?:taken|took|had|done|did) (?:it|them|that|(?:my|the|all my|both) (?:(?!wrong |other |extra )\w+ )?(?:pills?|tablets?|medicines?|medication|meds|drops|insulin|vitamins?|antibiotics?)))")
HEARD = re.compile(rf"{HEARD_}(?: (?:{HEARD_}|now|already|very much|dear|terp))*")       # "okay, I'm up", "I've taken my pill, thank you"
WHAT = r"(?: (?:it|that|this|(?:(?:the|my|this|that) )?(?:alarm|timer|reminder|ringing|ring|sound|noise|bell|beeping)))"
OFF = re.compile(rf"(?:stop|hush|cancel|dismiss|silence|end|quiet|enough|shut up|be quiet|shush|(?:turn|switch)(?: off)?{WHAT}? ?off|(?:turn|switch) off{WHAT}|(?:alarm|timer|reminder) off|(?:stop|cancel|dismiss|silence|end|kill|mute|quit){WHAT}|stop ringing|shut{WHAT} (?:up|off))(?: (?:now|please|already|thanks|thank you))*")
LATER = re.compile(rf"(?:(?:hit )?snooze(?:{WHAT})?|(?:remind|wake|tell|ring) me (?:again )?later|later|not now|not yet|again later|a (?:bit|little) (?:more|longer|later))")
IN = re.compile(rf"(?:snooze(?:{WHAT})?|(?:remind|wake|tell|ring|ask) me(?: up)?|give me|i need|again|just)?(?: ?(?:again|for|in|by|another))*(?:^| |(?<= ))(?P<span>{reflex.SPANS})(?: (?:more|longer|again|later|from now))?")
NAMED = re.compile(r"(?i)\b(?:snooze|alarm|timer|reminder|ringing|beeping)\b")
MORE = re.compile(rf"snooze(?: for)? (?P<n>\d\d?|{SIXTY})(?: more)?|(?:just )?(?P<n2>\d\d?|{SIXTY}) more")        # "snooze ten": minutes
SNOOZE = 600


def unnamed(text, ringing):
    """"Five more minutes on the pasta", while the pasta and nothing else rings, is "five more minutes". So is "add five minutes to the timer" while a timer rings, whatever else still runs."""
    if not ringing or not (c := change(" ".join(words.clean(text)))) or c["act"] != "more" or c.get("every"):
        return text
    if c["name"]:
        his = len(ringing) == 1 and set(c["name"].split()) <= set(words.clean(ringing[0]["what"]))
    else:
        his = any(not t.get("kind") for t in ringing)
    return f"{c['seconds']} seconds" if his else text


def answer(text, plain=True):
    """Seconds until it is to ring again, 0 if he has heard it, None if he says something else. plain: "okay" and "yes" count, because nothing else was asked."""
    said = " ".join(words.clean(tongue.en(text)))
    bare = re.sub(r"(?: (?:please|thanks|thank you|now|terp ?pilot|terp|okay|ok))+$", "", LEAD.sub("", said + " ").strip()) or said
    if plain and (HEARD.fullmatch(said) or HEARD.fullmatch(bare) or words.verdict(text)):
        return 0
    if OFF.fullmatch(bare) or words.is_stop(text):
        return 0
    if (m := re.fullmatch(r"snooze (?:until|till) (.+)", bare)) and (got := read(re.sub(r"\b([ap]) m\b", r"\1m", m[1]))) and "time" in got and (steps := [s for s in (meant(got, x, x, dt.datetime.now()) for x in (True, False)) if s and "on" in s]):
        return round(min(row(s, time.time())["at"] for s in steps) - time.time())        # the next seven there is, also in the evening
    if (m := MORE.fullmatch(bare)) and (n := reflex.number(m["n"] or m["n2"])):
        return 60 * n if n <= 60 else None
    if LATER.fullmatch(bare) or LATER.fullmatch(said):
        return SNOOZE
    m = IN.fullmatch(re.sub(r"\b(\w+) more (?=minutes?\b|hours?\b|mins?\b)", r"\1 ", bare))
    seconds = m and reflex.seconds(m["span"])
    return round(seconds) if seconds and 60 <= seconds <= 86400 else None
