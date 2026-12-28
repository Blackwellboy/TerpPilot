"""A calendar file, read: what is on between two moments, in the order it happens.

This is the format every calendar can give out (iCalendar, RFC 5545): Google, Outlook, iCloud, Proton, Nextcloud. Repeating entries with all their
exceptions, single days that were moved or cancelled, and times of other places are worked out here. Nothing in the file is ever run or followed.
Inside a series the clock on the wall counts: a call at nine in New York stays at nine there when only one of the two places changes its clocks.
Where a place stands on the clock is written in the file. If a zone is only named there, Windows knows it (icu.dll, part of it since Windows 10).
"""
import ctypes as c
import re
import threading
import time
from bisect import bisect_right
from calendar import monthrange
from collections import namedtuple
from datetime import date, datetime, timedelta
from itertools import count, islice

Entry = namedtuple("Entry", "start end name where whole free sure")       # start, end: seconds since 1970. whole: all day. free: the time still counts as free. sure: False if its zone or its rule could not be read
EPOCH, DAY = datetime(1970, 1, 1), 86400
DAYS = "MO TU WE TH FR SA SU".split()
LONG = 3660                 # days one entry can last
MANY, MOST = 50000, 3000    # steps of one rule at most, and times it gives. Strangers can put an invitation into a calendar, and none of them may keep this busy
CROWDED = 96                # times that a rule gives for one day at most: every quarter of an hour
TURNS = 10000               # steps of all rules of one zone together. Outlook's begin in 1601 and need about 450 each
WANTED = {b"BEGIN", b"END", b"UID", b"DTSTART", b"DTEND", b"DURATION", b"RRULE", b"RDATE", b"EXDATE", b"RECURRENCE-ID", b"SUMMARY", b"LOCATION", b"STATUS", b"TRANSP", b"SEQUENCE", b"LAST-MODIFIED",
          b"DTSTAMP", b"ATTENDEE", b"X-WR-CALNAME", b"X-MICROSOFT-CDO-BUSYSTATUS", b"TZID", b"TZOFFSETFROM", b"TZOFFSETTO"}
LINE = re.compile(r'([\w-]+)((?:;[^=:;"]+=(?:"[^"]*"|[^":;])*)*):(.*)', re.S)
secs = lambda wall: (wall - EPOCH).days * DAY + (wall - EPOCH).seconds
one = lambda found: found[0] if found else ("", {})


class NoCalendar(ValueError):
    """It is something else, or only a part of one came: half a calendar would say that he is free when he is not."""


# ---- where a place stands on the clock -----------------------------------------
class Zone:
    """offset(at): how many seconds the clocks there are ahead of UTC at that moment. This one is UTC."""

    def offset(self, at):
        return 0

    def wall(self, at):
        return EPOCH + timedelta(seconds=at + self.offset(at))

    def stamp(self, wall):
        """The moment the clock there shows this. An hour that comes twice is the first one, and one that is skipped counts on from before it, as RFC 5545 wants it."""
        t = secs(wall)
        before, after = self.offset(t - DAY), self.offset(t + DAY)
        return t - after if self.offset(t - before) != before and self.offset(t - after) == after else t - before


class Here(Zone):
    """This PC."""

    def offset(self, at):
        return time.localtime(min(max(at, 0), 32 * 10 ** 9)).tm_gmtoff          # Windows knows the years 1970 to 3000


class Windows(Zone):
    """A place by its name, "Europe/Berlin" or Windows' own "W. Europe Standard Time". A country that changed its clocks lately can be missing here: Egypt was, in December 2026."""
    dll, lock = None, threading.Lock()

    def __init__(self, name):
        if Windows.dll is None:
            Windows.dll = d = c.WinDLL("icu.dll")
            d.ucal_open.restype, d.ucal_open.argtypes = c.c_void_p, [c.c_wchar_p, c.c_int32, c.c_char_p, c.c_int, c.c_void_p]
            d.ucal_setMillis.argtypes, d.ucal_get.argtypes = [c.c_void_p, c.c_double, c.c_void_p], [c.c_void_p, c.c_int, c.c_void_p]
        wrong, out, real = c.c_int(0), c.create_unicode_buffer(128), c.c_byte(0)
        if self.dll.ucal_getTimeZoneIDForWindowsID(c.c_wchar_p(name), -1, None, out, 128, c.byref(wrong)) > 0 and wrong.value <= 0:
            name = out.value
        wrong.value = 0
        self.dll.ucal_getCanonicalTimeZoneID(c.c_wchar_p(name), -1, out, 128, c.byref(real), c.byref(wrong))
        if wrong.value > 0 or not real.value:
            raise LookupError(name)
        self.at = self.dll.ucal_open(name, -1, b"en", 0, c.byref(wrong))

    def offset(self, at):
        wrong = c.c_int(0)
        with self.lock:
            self.dll.ucal_setMillis(self.at, 1000.0 * at, c.byref(wrong))
            return (self.dll.ucal_get(self.at, 15, c.byref(wrong)) + self.dll.ucal_get(self.at, 16, c.byref(wrong))) // 1000


class Own(Zone):
    """A zone as the file describes it: since when, or by which rule, its clocks change from one offset to another."""

    def __init__(self, changes):
        self.changes = [(start, old, new, rule and Rule(rule, start, lambda w, old=old: secs(w) - old), more) for start, old, new, rule, more in changes]        # a rule that cannot be read is found here, and not at the first question
        self.known = (None, [], [min(changes)[1]])         # until when it is worked out, when it changes, and the offsets. All three at once: two may ask at the same time

    def offset(self, at):
        until, times, offsets = self.known
        if until is None or at > until:
            until, all_, left = at + 5 * 366 * DAY, set(), iter(range(TURNS))          # one number for all of them: a small file can hold hundreds of rules
            for start, old, new, rule, more in self.changes:
                walls = [start, *more] + (list(islice(rule.walls(start, EPOCH + timedelta(seconds=until), left), MOST)) if rule else [])
                all_ |= {(secs(w) - old, new) for w in walls}
            if next(left, None) is None:                # no farther than this, and never tried again
                until = float("inf")
            self.known = until, times, offsets = until, [t for t, _ in sorted(all_)], offsets[:1] + [o for _, o in sorted(all_)]
        return offsets[bisect_right(times, at)]


ZONES, NAMING = {}, threading.Lock()        # two calendars are read at the same time, and the second must not find a zone that is still being looked up


def zone(name):
    """The place of this name, or nothing if nobody knows it. Some programs write "/somebody.org/2005/Europe/Berlin"."""
    with NAMING:
        if name not in ZONES:
            ZONES[name] = None
            for x in dict.fromkeys((name.strip(), "/".join(name.strip("/ ").split("/")[-2:]))):
                try:
                    ZONES[name] = Zone() if x.upper() in ("UTC", "GMT", "Z") else Windows(x)
                    break
                except (LookupError, OSError, AttributeError):
                    pass
        return ZONES[name]


# ---- "every last Friday of the month" --------------------------------------------
class Rule:
    """RRULE. It counts on the wall clock of its place; stamp turns that into a moment, for a rule that ends at one."""

    def __init__(self, text, start, stamp):
        p = dict(x.split("=", 1) for x in text.upper().replace(" ", "").split(";") if "=" in x)
        numbers = lambda name: sorted({int(x) for x in p.get(name, "").split(",") if x})
        self.start, self.stamp, self.freq = start, stamp, p["FREQ"]
        self.step = dict(YEARLY=0, MONTHLY=0, WEEKLY=7 * DAY, DAILY=DAY, HOURLY=3600, MINUTELY=60, SECONDLY=1)[self.freq]
        self.every, self.count, self.first = max(1, int(p.get("INTERVAL", 1))), int(p.get("COUNT", 0)), DAYS.index(p.get("WKST", "MO"))
        self.months, self.dates, self.yeardays, self.weeks, self.pick = map(numbers, ("BYMONTH", "BYMONTHDAY", "BYYEARDAY", "BYWEEKNO", "BYSETPOS"))
        self.hours, self.minutes, self.seconds = map(numbers, ("BYHOUR", "BYMINUTE", "BYSECOND"))
        self.days = sorted({(int(x[:-2] or 0), DAYS.index(x[-2:])) for x in p.get("BYDAY", "").split(",") if x})
        listed = (*self.months, *self.dates, *self.yeardays, *self.weeks, *self.pick, *self.hours, *self.minutes, *self.seconds, *(n for n, _ in self.days))
        if not 0 < self.step < DAY and len(self.hours or [0]) * len(self.minutes or [0]) * len(self.seconds or [0]) > CROWDED or any(abs(n) > 366 for n in listed):
            raise ValueError("too much for one day")        # all of these are worked out before one of them is counted
        self.until = p.get("UNTIL", "")
        self.end = moment(self.until)[0] if self.until else None

    def over(self, wall):
        """Is this after its last day?"""
        if not self.end:
            return False
        return wall.date() > self.end.date() if len(self.until) == 8 or not self.stamp else self.stamp(wall) > secs(self.end) if self.until[-1] == "Z" else wall > self.end

    def walls(self, since, until, left=None, *, incomplete=None):
        """Its starts from one time on the wall to another. The first one is always the entry's own, also where the rule would not have it. left: the steps it may take, where several share them."""
        s, n, made = self.start, 1, 0
        if since <= s <= until:
            yield s
        k = 0
        # An hourly shift with no calendar filters except weekdays repeats after 168
        # steps, for any whole-hour interval. Count whole cycles after DTSTART once.
        cyclic = self.freq == "HOURLY" and not (self.months or self.dates or self.yeardays or self.weeks or self.pick or self.hours or self.minutes or self.seconds)
        if (not self.count or cyclic) and since > s:
            d = since - s
            k = max(0, ((since.year - s.year) * (12 if self.freq == "MONTHLY" else 1) + (since.month - s.month) * (self.freq == "MONTHLY") if not self.step else (d.days * DAY + d.seconds) // self.step) // self.every - 1)
            if self.count and k:
                cycles = (k - 1) // 168
                k = 1 + cycles * 168
                if cycles:
                    n += cycles * sum(self.fits((s + timedelta(hours=i * self.every)).date()) for i in range(1, 169))
                    if n >= self.count:
                        return
        for k, _ in zip(count(k), left or iter(range(MANY))):
            try:
                began, all_ = self.period(k * self.every)
            except (OverflowError, ValueError):         # the year 10000
                return
            if began > until:
                return
            made += len(all_)
            if made > MANY:                             # also those count that are before the time he asked about
                break
            all_ = sorted(set(all_))
            if self.pick:
                all_ = sorted({all_[i - (i > 0)] for i in self.pick if i and -len(all_) <= i - (i > 0) < len(all_)})
            for w in all_:
                if w <= s:
                    continue
                n += 1
                if self.count and n > self.count or w > until or self.over(w):
                    return
                if w >= since:
                    yield w
        if incomplete:
            incomplete()

    def period(self, k):
        """The year, month, week, day or hour that is k further on: when it begins, and what the rule picks in it."""
        s, day = self.start, self.start.date()
        if 0 < self.step < DAY:
            w = s + timedelta(seconds=k * self.step)
            hour, second = self.step == 3600, self.step == 1               # what is smaller than the step is picked in it (every hour at :00 and :30), the rest has to fit
            fits = self.fits(w.date()) and w.hour in (self.hours or [w.hour]) and (hour or w.minute in (self.minutes or [w.minute])) and (not second or w.second in (self.seconds or [w.second]))
            return w - timedelta(seconds=(60 * w.minute + w.second) % self.step), [w + timedelta(minutes=m - w.minute, seconds=x - w.second) for m in hour and self.minutes or [w.minute]
                                                                                   for x in not second and self.seconds or [w.second]] if fits else []
        if self.freq == "DAILY":
            first = day + timedelta(k)
            found = [first] if self.fits(first) else []
        elif self.freq == "WEEKLY":
            first = day - timedelta((day.weekday() - self.first) % 7) + timedelta(7 * k)
            want = {d for _, d in self.days} or {day.weekday()}
            found = [d for d in (first + timedelta(i) for i in range(7)) if d.weekday() in want and d.month in (self.months or [d.month])]
        elif self.freq == "MONTHLY":
            first = date(s.year + (s.month - 1 + k) // 12, (s.month - 1 + k) % 12 + 1, 1)
            found = self.month(first.year, first.month) if first.month in (self.months or [first.month]) else []
        else:
            first = date(s.year + k, 1, 1)
            found = self.year(first.year)
        times = [timedelta(hours=h, minutes=m, seconds=x) for h in self.hours or [s.hour] for m in self.minutes or [s.minute] for x in self.seconds or [s.second]]
        return datetime.combine(first, datetime.min.time()), [datetime.combine(d, datetime.min.time()) + t for d in found for t in times]

    def fits(self, d):
        if self.yeardays:
            n = (d - date(d.year, 1, 1)).days + 1
            if n not in self.yeardays and (d - date(d.year, 12, 31)).days - 1 not in self.yeardays:
                return False
        last = monthrange(d.year, d.month)[1]
        return (d.month in (self.months or [d.month]) and (not self.dates or d.day in self.dates or d.day - last - 1 in self.dates) and d.weekday() in ({x for _, x in self.days} or {d.weekday()}))

    def month(self, y, m):
        last = monthrange(y, m)[1]
        numbers = {x if x > 0 else last + x + 1 for x in self.dates} if self.dates else range(1, last + 1) if self.days else [self.start.day]
        found = [date(y, m, x) for x in numbers if 1 <= x <= last]
        return [d for d in found if any(d.weekday() == w and n in (0, (d.day - 1) // 7 + 1, -((last - d.day) // 7 + 1)) for n, w in self.days)] if self.days else found

    def year(self, y):
        if self.weeks:                                  # week 1 is the one with January 4 in it
            begins = lambda y: date(y, 1, 4) - timedelta((date(y, 1, 4).weekday() - self.first) % 7)
            want, starts = {d for _, d in self.days} or {self.start.weekday()}, []
            for a, b in ((begins(z), begins(z + 1)) for z in (y - 1, y, y + 1)):           # the last days of December can be in week 1 of the next year, and the first of January in the last week of the one before
                starts += [x for n in self.weeks if n for x in [a + timedelta(7 * (n - 1)) if n > 0 else b + timedelta(7 * n)] if a <= x < b]
            return [d for x in starts for d in (x + timedelta(i) for i in range(7)) if d.year == y and d.weekday() in want and self.fits(d)]
        if self.yeardays:
            a, b = date(y, 1, 1), date(y + 1, 1, 1)
            return [d for d in (a + timedelta(n - 1) if n > 0 else b + timedelta(n) for n in self.yeardays if n) if a <= d < b and self.fits(d)]
        if self.days and not self.months and not self.dates:            # the 20th Monday of the year
            out = []
            for n, w in self.days:
                a = date(y, 1, 1) + timedelta((w - date(y, 1, 1).weekday()) % 7)
                every = [a + timedelta(7 * i) for i in range(53) if (a + timedelta(7 * i)).year == y]
                out += every if n == 0 else every[n - 1:n] if n > 0 else every[n:len(every) + n + 1]
            return out
        return [d for m in self.months or (range(1, 13) if self.dates or self.days else [self.start.month]) for d in self.month(y, m)]


# ---- the file --------------------------------------------------------------------
def moment(text):
    """"20260105T090000Z": the time on the wall there, and whether it is only a day."""
    m = re.match(r"(\d{4})(\d\d)(\d\d)(?:T(\d\d)(\d\d)(\d\d)?)?", text.strip())
    y, mo, d, h, mi, s = (int(x or 0) for x in m.groups())
    return datetime(y, mo, d, h, mi, min(s, 59)), m[4] is None


def lasting(text):
    """"P1DT2H": days, and seconds besides."""
    m = re.fullmatch(r"([+-]?)P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", text.strip().upper())
    w, d, h, mi, s = (int(x or 0) for x in m.groups()[1:])
    return (0, 0) if m[1] == "-" else (7 * w + d, 3600 * h + 60 * mi + s)


def ahead(text):
    """"-0500" in seconds."""
    m = re.fullmatch(r"([+-]?)(\d\d):?(\d\d)(?::?(\d\d))?", text.strip())
    return (-1 if m[1] == "-" else 1) * (3600 * int(m[2]) + 60 * int(m[3]) + int(m[4] or 0))


def told(text):
    return re.sub(r"\\(.)", lambda m: " " if m[1] in "nN" else m[1], text, flags=re.S)


def blocks(raw):
    """Every VEVENT, every VTIMEZONE and the calendar itself: name -> [(value, its parameters)]. What stands inside another one, such as an alarm with times of its own, does not get mixed up with it."""
    raw = re.sub(rb"(?:\r\n?|\n)[ \t]", b"", raw.removeprefix(b"\xef\xbb\xbf"))         # a long line goes on in the next. On the bytes, because some cut a letter in two
    open_, out = [], []
    for line in re.split(rb"[\r\n]+", raw):
        if re.split(rb"[;:]", line, maxsplit=1)[0].upper() not in WANTED:
            continue
        m = LINE.match(line.decode("utf-8", "replace"))
        if not m:
            continue
        name, value = m[1].upper(), m[3]
        if name == "BEGIN":
            kind = value.strip().upper()
            open_.append((kind, {}, []))
            if len(open_) > 1:
                open_[-2][2].append(open_[-1])
            if kind in ("VCALENDAR", "VEVENT", "VTIMEZONE"):
                out.append(open_[-1])
        elif name == "END":
            if open_:
                open_.pop()
        elif open_:
            params = {k.upper(): v.strip('"') for k, _, v in (x.partition("=") for x in re.findall(r';((?:"[^"]*"|[^;"])+)', m[2]))} if m[2] else {}
            open_[-1][1].setdefault(name, []).append((value, params))
    return out


class Calendar:
    """here: the zone of the one who asks. mine: his own mail addresses, small letters: what he declined is not on his calendar."""

    def __init__(self, raw, here=None, mine=()):
        if b"BEGIN:VCALENDAR" not in raw[:2000].upper() or b"END:VCALENDAR" not in raw[-2000:].upper():
            raise NoCalendar
        self.here, self.zones, self.odd, self.lost, found = here or Here(), {}, 0, set(), blocks(raw)          # lost: which of the series could not be worked out when somebody asked
        self.name = next((told(one(p.get("X-WR-CALNAME"))[0]) for kind, p, _ in found if kind == "VCALENDAR" and p.get("X-WR-CALNAME")), "")
        self.mine = {x.strip().casefold() for x in (*mine, self.name)} - {""}
        for kind, p, inner in found:
            if kind == "VTIMEZONE":
                try:
                    place = Own([(moment(one(x["DTSTART"])[0])[0], ahead(one(x["TZOFFSETFROM"])[0]), ahead(one(x["TZOFFSETTO"])[0]), one(x.get("RRULE"))[0],
                                                                  [moment(v)[0] for r, _ in x.get("RDATE", ()) for v in r.split(",")]) for _, x, _ in inner])
                    place.offset(int(time.time()))
                    if place.known[0] < float("inf"):   # else no clock on earth changes like that, and what it says is not certain
                        self.zones[one(p["TZID"])[0].strip()] = place
                except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
                    pass
        self.single, self.series, last = [], [], {}
        for n, (_, p, _) in enumerate(x for x in found if x[0] == "VEVENT"):
            try:
                uid, again = one(p.get("UID"))[0] or n, p.get("RECURRENCE-ID") and self.day(*p["RECURRENCE-ID"][0])
                version = int(one(p.get("SEQUENCE"))[0] or 0), one(p.get("LAST-MODIFIED"))[0], one(p.get("DTSTAMP"))[0]
                key = uid, again and (again.date() if isinstance(again, datetime) else again)
                if key not in last or version >= last[key][0]:                  # the same one twice: the later version counts
                    last[key] = version, p
            except (ValueError, KeyError, TypeError, AttributeError):
                self.odd += 1
        moved = {}
        for (uid, again), (_, p) in last.items():
            if again is not None:
                moved.setdefault(uid, set()).add(again)
        gone = {uid for (uid, again), (_, p) in last.items() if again is None and one(p.get("STATUS"))[0].strip().upper() == "CANCELLED"}        # of one that he only declined he may still go to a single day
        whole, later = {}, {}
        for (uid, again), (_, p) in last.items():
            onward = again is not None and p["RECURRENCE-ID"][0][1].get("RANGE", "").upper() == "THISANDFUTURE"
            if uid in gone or self.off(p):
                if onward:
                    later.setdefault(uid, []).append((again, None))
                continue
            try:
                x = self.take(p, moved.get(uid, set()) if again is None else None)
                if again is None:
                    whole[uid] = x
                elif onward:
                    later.setdefault(uid, []).append((again, x))
            except (ValueError, KeyError, TypeError, AttributeError, OverflowError):          # one odd entry must not take the others with it
                self.odd += 1
        for uid, turns in later.items():
            if uid in whole:
                try:
                    self.turn(whole[uid], turns)
                except (ValueError, OverflowError):
                    self.odd += 1
        self.count = len(self.single) + len(self.series)
        self.names = {e.name for e in self.single} | {x["name"] for x in self.series}

    def off(self, p):
        """Cancelled, or he declined."""
        said = lambda q, v: q.get("PARTSTAT", "").upper() == "DECLINED" and v.casefold().removeprefix("mailto:").strip() in self.mine
        return one(p.get("STATUS"))[0].strip().upper() == "CANCELLED" or any(said(q, v) for v, q in p.get("ATTENDEE", ()))

    def place(self, value, params):
        """In which zone this is written, and whether that is certain."""
        name = params.get("TZID", "").strip()
        if value.strip()[-1:].upper() == "Z":
            return Zone(), True
        got = self.zones.get(name) or zone(name) if name else self.here
        return got or self.here, bool(got)

    def day(self, value, params):
        """A moment, or a date where it is only that."""
        wall, whole = moment(value)
        return wall.date() if whole else self.place(value, params)[0].stamp(wall)

    def take(self, p, moved):
        """moved: the starts in a series that have an entry of their own, or None if this is one of those."""
        value, params = p["DTSTART"][0]
        (wall, whole), (place, sure) = moment(value), self.place(value, params)
        days, more = lasting(one(p["DURATION"])[0]) if p.get("DURATION") and not p.get("DTEND") else (int(whole), 0)
        if whole:
            if p.get("DTEND"):
                days = (moment(one(p["DTEND"])[0])[0].date() - wall.date()).days
            place, days, more = self.here, max(days, 1), 0
        elif p.get("DTEND"):
            more = max(0, self.place(*p["DTEND"][0])[0].stamp(moment(p["DTEND"][0][0])[0]) - place.stamp(wall))
        if days * DAY + more > LONG * DAY:
            raise ValueError("ten years")
        free = one(p.get("TRANSP"))[0].strip().upper() == "TRANSPARENT" or one(p.get("X-MICROSOFT-CDO-BUSYSTATUS"))[0].strip().upper() == "FREE"
        x = dict(wall=wall, place=place, of=place, shift=timedelta(0), first=datetime.min, last=datetime.max, days=days, more=more, name=told(one(p.get("SUMMARY"))[0]), where=told(one(p.get("LOCATION"))[0]), whole=whole, free=free, sure=sure, skip=set(), extra=[], rule=None)
        if moved is None or not (p.get("RRULE") or p.get("RDATE")):
            self.single.append(self.entry(x, wall))
            return x
        x["skip"] = moved | {self.day(v, q) for r, q in p.get("EXDATE", ()) for v in r.split(",") if v.strip()}
        if whole:                                       # Outlook writes these as midnight somewhere
            x["skip"] |= {moment(v)[0].date() for r, _ in p.get("EXDATE", ()) for v in r.split(",") if v.strip()}
        for v, q in ((v, q) for r, q in p.get("RDATE", ()) for v in r.split(",") if v.strip()):
            v, _, long = v.partition("/")               # "start/end" or "start/how long": a day more that has a length of its own
            w, own = moment(v)[0], {}
            if not whole:
                there = self.place(v, q)[0]
                start, begins = there.stamp(w), w
                w = place.wall(start)
                if long:
                    d, s = lasting(long) if "P" in long.upper() else (0, max(0, self.place(long, q)[0].stamp(moment(long)[0]) - start))
                    if d * DAY + s > LONG * DAY:
                        raise ValueError("ten years")
                    own = dict(days=0, more=there.stamp(begins + timedelta(d)) - start + s)       # a day is one where this was written, and the clocks may change only here
            x["extra"].append((w, own))
        try:
            x["rule"] = Rule(p["RRULE"][0][0], wall, None if whole else place.stamp) if p.get("RRULE") else None
        except (KeyError, ValueError, AttributeError):  # at least its first day is known
            x["sure"] = False
            self.lost.add(len(self.series))       # a later day can look empty when its repetitions cannot be read
        self.series.append(x)
        return x

    def turn(self, x, turns):
        """"This one and all that follow" were changed: the series ends there, and goes on as another one. turns: from which start on, and the entry that says how, or None if they are cancelled."""
        if not x["rule"] and not x["extra"]:
            return
        for wall, y in sorted(((x["of"].wall(at) if isinstance(at, int) else datetime.combine(at, x["wall"].time()), y) for at, y in turns), key=lambda t: t[0]):
            if y and abs(y["wall"] - wall) > timedelta(LONG):
                raise ValueError("ten years")
            x["last"] = wall
            x = {**x, "first": wall, "last": datetime.max}
            if y:
                x.update({k: y[k] for k in ("place", "days", "more", "name", "where", "whole", "free", "sure")}, shift=y["wall"] - wall, extra=[(w, {}) for w, _ in x["extra"]])         # how long they are is new as well, also for a day that had a length of its own
                self.series.append(x)

    @staticmethod
    def entry(x, wall):
        """One time that this is on, starting at this time on the wall."""
        start = x["place"].stamp(wall)
        end = (x["place"].stamp(wall + timedelta(x["days"])) if x["days"] else start) + x["more"]
        midnight = x["whole"] or end > start and wall.time() == datetime.min.time() and not (end + x["place"].offset(end)) % DAY       # midnight to midnight can be 23 or 25 hours
        return Entry(start, end, x["name"], x["where"], midnight, x["free"], x["sure"])

    def times(self, x, since, until, n):
        """When one series is on between these two moments."""
        place, room, shift, out = x["place"], timedelta(x["days"] + 1, x["more"]), x["shift"], []           # shift: how far these were moved from where the rule has them
        a, b = place.wall(since) - room - shift, place.wall(until) + timedelta(1) - shift
        times = x["rule"].walls(a, b, incomplete=lambda: self.lost.add(n)) if x["rule"] else [x["wall"]]
        walls = dict.fromkeys(islice(times, MOST + 1), {})
        if len(walls) > MOST:
            walls.popitem()
            self.lost.add(n)
        walls.update((w, own) for w, own in x["extra"] if a - timedelta(own.get("days", 0), own.get("more", 0)) <= w <= b)
        for w, own in walls.items():
            if not x["first"] <= w < x["last"]:
                continue
            e = self.entry({**x, **own} if own else x, w + shift)
            if e.start < until and (e.end > since or e.start >= since) and w.date() not in x["skip"] and (not x["skip"] or x["of"].stamp(w) not in x["skip"]):
                out.append(e)
        return out

    def between(self, since, until):
        """Everything that is on at some time between these two moments."""
        out = [e for e in self.single if e.start < until and (e.end > since or e.start >= since)]
        for n, x in enumerate(self.series):
            try:
                out += self.times(x, since, until, n)
            except (ValueError, KeyError, TypeError, AttributeError, OverflowError):          # the others are still told, and he hears that one is missing
                self.lost.add(n)
        return sorted(out, key=lambda e: (e.start, not e.whole, e.end, e.name))
