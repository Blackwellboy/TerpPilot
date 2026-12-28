"""Calendar files, deeper than agenda_test: thousands of repeating entries against a second, slow and simple reading of the standard, clocks that change, long lines cut anywhere, and files that are broken or made by somebody hostile.

    python lab/icsdeep_test.py [part ...]       parts: rules clocks lines entries broken

No window, no internet, no zone that Windows has to know: the places are described in the files. The dice always fall the same way.
"""
from here import LAB, ROOT, SCRATCH
import random, sys, time, traceback
from calendar import monthrange
from datetime import date, datetime, timedelta
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8")
import ics

good, failed = 0, []
D, DAY, UTC = ics.DAYS, 86400, ics.Zone()


def check(name, ok, seen=""):
    global good
    good += bool(ok); ok or failed.append(name)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


def place(name, winter, summer, spring, autumn, rules):
    """A place as Outlook describes it in a file."""
    sign = lambda h: f"{'-' if h < 0 else '+'}{abs(h):02}00"
    part = lambda kind, at, old, new, rule: f"BEGIN:{kind}\nDTSTART:1970{at}\nTZOFFSETFROM:{sign(old)}\nTZOFFSETTO:{sign(new)}\nRRULE:FREQ=YEARLY;{rule}\nEND:{kind}\n"
    return f"BEGIN:VTIMEZONE\nTZID:{name}\n" + part("DAYLIGHT", spring, winter, summer, rules[0]) + part("STANDARD", autumn, summer, winter, rules[1]) + "END:VTIMEZONE\n"


# Made-up names, so that nobody looks them up. The changes are those of Berlin, New York and Sydney
PLACES = (place("Lab East", 1, 2, "0329T020000", "1025T030000", ("BYDAY=-1SU;BYMONTH=3", "BYDAY=-1SU;BYMONTH=10"))
          + place("Lab West", -5, -4, "0308T020000", "1101T020000", ("BYDAY=2SU;BYMONTH=3", "BYDAY=1SU;BYMONTH=11"))
          + place("Lab South", 10, 11, "1004T020000", "0405T030000", ("BYDAY=1SU;BYMONTH=10", "BYDAY=1SU;BYMONTH=4")))
E, W, S = ("DTSTART;TZID=Lab " + x for x in ("East:", "West:", "South:"))


def cal(*events, more=PLACES, name="me@example.com"):
    body = "".join(e if "BEGIN:VEVENT" in e else f"BEGIN:VEVENT\nUID:{n}\n{'' if 'SUMMARY' in e else f'SUMMARY:e{n}' + chr(10)}{e.strip()}\nEND:VEVENT\n" for n, e in enumerate(events))
    return f"BEGIN:VCALENDAR\nVERSION:2.0\nX-WR-CALNAME:{name}\n{more}{body}END:VCALENDAR\n".replace("\n", "\r\n").encode()


HOME = ics.Calendar(cal(), UTC).zones["Lab East"]
same = lambda *events: [f"BEGIN:VEVENT\nUID:x\nSUMMARY:x\n{x.strip()}\nEND:VEVENT\n" for x in events]
at = lambda text, zone=HOME: zone.stamp(datetime.fromisoformat(text))


def on(raw, since="2026-12-01", until="2027-01-01", zone=HOME):
    found = ics.Calendar(raw, HOME).between(at(since), at(until))
    return ", ".join(f"{zone.wall(e.start):%m-%d} " + ("all" if e.whole else f"{zone.wall(e.start):%H:%M}") for e in found)


# ---- repeating ---------------------------------------------------------------------------------------------------------------
def slow(p, start, since, until):
    """The standard, the simple way: look at every single day since the start and ask whether the rule wants it. Nothing here is taken from ics.py."""
    numbers = lambda name: [int(x) for x in p.get(name, "").split(",") if x]
    f, step, wkst, count = p["FREQ"], int(p.get("INTERVAL", 1)), D.index(p.get("WKST", "MO")), int(p.get("COUNT", 0))
    days = [(int(x[:-2] or 0), D.index(x[-2:])) for x in p.get("BYDAY", "").split(",") if x]
    months, dates, yeardays, weeks, pick = map(numbers, ("BYMONTH", "BYMONTHDAY", "BYYEARDAY", "BYWEEKNO", "BYSETPOS"))
    week = lambda d: d.toordinal() - (d.weekday() - wkst) % 7               # the day its week begins
    first, ends = start.date(), datetime.strptime(p["UNTIL"], "%Y%m%dT%H%M%S") if "UNTIL" in p else None

    def turn(d):
        return {"DAILY": d.toordinal() - first.toordinal(), "WEEKLY": (week(d) - week(first)) // 7, "MONTHLY": (d.year - first.year) * 12 + d.month - first.month, "YEARLY": d.year - first.year}[f]

    def numbered(d):
        """Its week, counted from the front and from the back: week 1 is the first that has four days in the year."""
        y = date.fromordinal(week(d) + 3).year; a, b = week(date(y, 1, 4)), week(date(y + 1, 1, 4))
        return (week(d) - a) // 7 + 1, (week(d) - b) // 7

    def wanted(d):
        last = monthrange(d.year, d.month)[1]
        if months and d.month not in months or dates and not {d.day, d.day - last - 1} & set(dates): return False
        if weeks and not set(numbered(d)) & set(weeks): return False
        n = d.timetuple().tm_yday; size = 365 + (monthrange(d.year, 2)[1] == 29)
        if yeardays and not {n, n - size - 1} & set(yeardays): return False
        if days:
            whole = f == "YEARLY" and not months
            place, length = (n, size) if whole else (d.day, last)
            if not any(d.weekday() == w and (not k or k == (place + 6) // 7 or k == -((length - place) // 7 + 1)) for k, w in days): return False
        elif f == "WEEKLY" or weeks:
            if d.weekday() != first.weekday(): return False
        elif f in ("MONTHLY", "YEARLY") and not dates and not yeardays:
            if d.day != first.day or f == "YEARLY" and not months and d.month != first.month: return False
        return True

    clock = [timedelta(hours=h, minutes=m) for h in sorted(numbers("BYHOUR") or [start.hour]) for m in sorted(numbers("BYMINUTE") or [start.minute])]
    rounds, d = {}, date(first.year, 1, 1)
    while d <= date(until.year, 12, 31):
        if (k := turn(d)) >= 0 and k % step == 0 and wanted(d): rounds.setdefault(k, []).extend(datetime(d.year, d.month, d.day) + t for t in clock)
        d += timedelta(1)
    out = [start]
    for k in sorted(rounds):
        r = rounds[k]
        out += [w for i, w in enumerate(r) if (not pick or i + 1 in pick or i - len(r) in pick) and w > start and (not ends or w <= ends)]
    return [w for w in (out[:count] if count else out) if since <= w <= until]


def dice(r, f):
    """A rule as nobody would click it together, but as the standard allows it."""
    some = lambda of, most: ",".join(map(str, r.sample(list(of), r.randint(1, most)))); p = dict(FREQ=f); maybe = lambda chance: r.random() < chance
    start = datetime(2021, 1, 1) + timedelta(r.randrange(500), 1800 * r.randrange(48))
    if maybe(.5): p["INTERVAL"] = str(r.randint(1, 5))
    if maybe(.3): p["BYMONTH"] = some(range(1, 13), 4)
    by = r.choice(["week", "year", "date", "date", "", "", ""]) if f == "YEARLY" else r.choice(["date", ""]) if f in ("MONTHLY", "DAILY") else ""
    if by == "year": p["BYYEARDAY"] = some((1, 60, 100, 365, 366, -1, -60, -366), 3)
    if by == "date": p["BYMONTHDAY"] = some((1, 5, 13, 28, 29, 30, 31, -1, -2, -31), 4)
    if by == "week": p.pop("BYMONTH", 0); p["BYWEEKNO"] = some((1, 2, 10, 20, 40, 51, 52, 53, -1, -2, -5, -50, -52, -53), 3)          # also those that lie in two years
    if maybe(.5): p["BYDAY"] = ",".join((r.choice("1 2 3 4 5 -1 -2 -5".split()) if f in ("MONTHLY", "YEARLY") and not by and maybe(.6) else "") + d for d in r.sample(D, r.randint(1, 3)))
    if maybe(.2): p["BYHOUR"] = some(range(24), 3)
    if maybe(.15): p["BYMINUTE"] = some((0, 15, 30, 45), 3)
    if len(p) > 1 and maybe(.25): p["BYSETPOS"] = r.choice("1 -1 2 -2 1,-1 40 -40".split())
    if maybe(.4) or by == "week": p["WKST"] = r.choice(D)
    if maybe(.3): p["COUNT"] = str(r.randint(1, 25))
    elif maybe(.3): p["UNTIL"] = f"{start + timedelta(r.randrange(900), 1800 * r.randrange(48)):%Y%m%dT%H%M%S}"
    since = start + timedelta(r.randint(-40, 700), 1800 * r.randrange(48))
    return p, start, since, since + timedelta(r.choice((0, 1, 40, 500)))


def rules():
    r = random.Random(5545)
    for f, many in (("DAILY", 120), ("WEEKLY", 120), ("MONTHLY", 160), ("YEARLY", 200)):
        wrong, times = [], 0
        for _ in range(many):
            p, start, since, until = dice(r, f); text = ";".join(f"{k}={v}" for k, v in p.items())
            want, got = slow(p, start, since, until), list(ics.Rule(text, start, ics.secs).walls(since, until)); times += len(want)
            if got != want: wrong.append((text, str(start), str(since), str(until), [str(x) for x in got[:4]], [str(x) for x in want[:4]]))
        check(f"{many} rules, {f.lower()}: the same {times} times as the slow way, in order", not wrong and times > many, (len(wrong), min(wrong, key=lambda w: len(w[0]), default=times)))
    given = lambda text, start, n=99: ", ".join(f"{w:%Y-%m-%d %H:%M}" for w in list(ics.Rule(text, datetime.fromisoformat(start), ics.secs).walls(datetime.fromisoformat(start), datetime(2040, 1, 1)))[:n])
    # the examples of the standard itself (RFC 5545, 3.8.5.3), in the parts where programs differ
    for text, start, n, want in (
            ("FREQ=YEARLY;BYDAY=20MO", "1997-05-19T09:00", 3, "1997-05-19 09:00, 1998-05-18 09:00, 1999-05-17 09:00"), ("FREQ=YEARLY;BYWEEKNO=20;BYDAY=MO", "1997-05-12T09:00", 3, "1997-05-12 09:00, 1998-05-11 09:00, 1999-05-17 09:00"),
            ("FREQ=YEARLY;INTERVAL=3;COUNT=10;BYYEARDAY=1,100,200", "1997-01-01T09:00", 5, "1997-01-01 09:00, 1997-04-10 09:00, 1997-07-19 09:00, 2000-01-01 09:00, 2000-04-09 09:00"),
            ("FREQ=MONTHLY;BYDAY=FR;BYMONTHDAY=13", "1998-02-13T09:00", 4, "1998-02-13 09:00, 1998-03-13 09:00, 1998-11-13 09:00, 1999-08-13 09:00"), ("FREQ=MONTHLY;COUNT=3;BYDAY=TU,WE,TH;BYSETPOS=3", "1997-09-04T09:00", 9, "1997-09-04 09:00, 1997-10-07 09:00, 1997-11-06 09:00"),
            ("FREQ=YEARLY;INTERVAL=4;BYMONTH=11;BYDAY=TU;BYMONTHDAY=2,3,4,5,6,7,8", "1996-11-05T09:00", 3, "1996-11-05 09:00, 2000-11-07 09:00, 2004-11-02 09:00"), ("FREQ=HOURLY;INTERVAL=3;UNTIL=19970902T170000", "1997-09-02T09:00", 9, "1997-09-02 09:00, 1997-09-02 12:00, 1997-09-02 15:00"),
            ("FREQ=MINUTELY;INTERVAL=90;COUNT=4", "1997-09-02T09:00", 9, "1997-09-02 09:00, 1997-09-02 10:30, 1997-09-02 12:00, 1997-09-02 13:30"), ("FREQ=MINUTELY;INTERVAL=20;BYHOUR=9,16", "1997-09-02T09:00", 7, "1997-09-02 09:00, 1997-09-02 09:20, 1997-09-02 09:40, 1997-09-02 16:00, 1997-09-02 16:20, 1997-09-02 16:40, 1997-09-03 09:00"),
            ("FREQ=YEARLY;BYWEEKNO=1;BYDAY=MO", "2024-01-01T09:00", 4, "2024-01-01 09:00, 2024-12-30 09:00, 2025-12-29 09:00, 2027-01-04 09:00"),
            ("FREQ=HOURLY;BYMINUTE=0,30;BYHOUR=9,10;COUNT=5", "2026-12-07T09:30", 9, "2026-12-07 09:30, 2026-12-07 10:00, 2026-12-07 10:30, 2026-12-08 09:00, 2026-12-08 09:30"), ("FREQ=HOURLY;INTERVAL=2;BYMINUTE=0;COUNT=3", "2026-12-07T09:50", 9, "2026-12-07 09:50, 2026-12-07 11:00, 2026-12-07 13:00"),
            ("FREQ=MONTHLY;BYMONTHDAY=15,30;COUNT=5", "2007-01-15T09:00", 9, "2007-01-15 09:00, 2007-01-30 09:00, 2007-02-15 09:00, 2007-03-15 09:00, 2007-03-30 09:00")):
        check(f"the standard's own example: {text}", given(text, start, n) == want, given(text, start, n))
    check("days counted from the end of the year, in long and short ones", given("FREQ=YEARLY;BYYEARDAY=-1,-306,-366", "2023-12-31T09:00", 6) == "2023-12-31 09:00, 2024-01-01 09:00, 2024-03-01 09:00, 2024-12-31 09:00, 2025-03-01 09:00, 2025-12-31 09:00", given("FREQ=YEARLY;BYYEARDAY=-1,-306,-366", "2023-12-31T09:00", 6))
    got = [f"{w:%M:%S}" for f in ("MINUTELY;BYSECOND=0,30", "SECONDLY;BYSECOND=15,45") for w in ics.Rule("FREQ=" + f, datetime(2026, 12, 7, 9), ics.secs).walls(datetime(2026, 12, 7, 9, 1), datetime(2026, 12, 7, 9, 2))]
    check("seconds are picked in every minute, and sorted out of every second", got == ["01:00", "01:30", "02:00", "01:15", "01:45"], got)
    check("small letters and spaces in a rule are read too", given("freq=weekly; byday=mo, we ;count=3", "2026-12-07T09:00") == "2026-12-07 09:00, 2026-12-09 09:00, 2026-12-14 09:00")
    check("the first one counts, also where the rule would not have it", given("FREQ=WEEKLY;BYDAY=FR;COUNT=3", "2026-12-09T09:00") == "2026-12-09 09:00, 2026-12-11 09:00, 2026-12-18 09:00")
    check("a rule that ended before it began leaves the first day", given("FREQ=DAILY;UNTIL=20200101", "2026-12-09T09:00") == "2026-12-09 09:00")
    check("the year 10000 is an end, not an error", len(list(ics.Rule("FREQ=YEARLY", datetime(9990, 5, 5), ics.secs).walls(datetime(9990, 1, 1), datetime.max))) == 10)
    # it leaves out the years before. That may change nothing
    wrong = [(f, k) for f in ("DAILY;INTERVAL=7", "WEEKLY;INTERVAL=3;BYDAY=MO,SU;WKST=SU", "MONTHLY;INTERVAL=5;BYMONTHDAY=-1", "YEARLY", "HOURLY;INTERVAL=7", "HOURLY;INTERVAL=5;BYMINUTE=0,20,59", "MINUTELY;INTERVAL=1001") for rule, a in [(ics.Rule("FREQ=" + f, datetime(2020, 2, 29, 23, 30), ics.secs), datetime(2020, 2, 29, 23, 30))]
             for all_ in [list(rule.walls(a, datetime(2023, 1, 1)))] for k in sorted({0, len(all_) // 2, len(all_) - 1}) if list(rule.walls(all_[k], datetime(2023, 1, 1))) != all_[k:] or list(rule.walls(all_[k] + timedelta(seconds=1), datetime(2023, 1, 1))) != all_[k + 1:]]
    check("begun in the middle it gives the rest of the same row", not wrong, wrong)


# ---- clocks ------------------------------------------------------------------------------------------------------------------
def sunday(y, m, n):
    """The n-th Sunday of a month, -1 the last."""
    all_ = [d for d in range(1, monthrange(y, m)[1] + 1) if date(y, m, d).weekday() == 6]
    return datetime(y, m, all_[n - 1 if n > 0 else n])


def clocks():
    zones, h = ics.Calendar(cal(), UTC).zones, timedelta(hours=1); check("three places in one file", set(zones) == {"Lab East", "Lab West", "Lab South"}, zones)
    # when their clocks change, in world time, by the laws of these places
    law = {"Lab East": lambda y: (1, 2, sunday(y, 3, -1) + h, sunday(y, 10, -1) + h), "Lab West": lambda y: (-5, -4, sunday(y, 3, 2) + 7 * h, sunday(y, 11, 1) + 6 * h), "Lab South": lambda y: (11, 10, sunday(y, 4, 1) - 8 * h, sunday(y, 10, 1) - 8 * h)}
    r = random.Random(7)
    for name, of in law.items():
        wrong, wall = [], []
        for y in [2045, *range(2019, 2045)]:              # a late year first: what is worked out for it has to hold for the early ones
            outer, inner, a, b = of(y)
            for w, hours in ((a - timedelta(seconds=1), outer), (a, inner), (b - timedelta(seconds=1), inner), (b, outer)):
                if zones[name].offset(ics.secs(w)) != hours * 3600: wrong.append((y, str(w)))
            for _ in range(20):
                t = ics.secs(datetime(y, 1, 1)) + r.randrange(365 * DAY); back = zones[name].stamp(zones[name].wall(t))
                if back != t and not (t - back == 3600 and zones[name].wall(back) == zones[name].wall(t)): wall.append((y, t, back))
        check(f"{name}: to the second when its clocks change, for 27 years", not wrong, wrong[:4]); check(f"{name}: from a moment to the wall and back, the first of an hour that comes twice", not wall, wall[:4])
    z = ics.Calendar(cal(), UTC).zones["Lab East"]; got = [z.offset(ics.secs(datetime(y, m, 1))) // 3600 for y, m in ((2019, 7), (2044, 7), (2044, 12), (1971, 7), (2060, 7), (2019, 12))]
    check("a zone asked first for an early year and then for a late one", got == [2, 2, 1, 2, 2, 1], got)
    z = zones["Lab West"]; check("an hour that is skipped counts on", UTC.wall(z.stamp(datetime(2026, 3, 8, 2, 30))) == datetime(2026, 3, 8, 7, 30)); check("one that comes twice is the first", UTC.wall(z.stamp(datetime(2026, 11, 1, 1, 30))) == datetime(2026, 11, 1, 5, 30))
    check("the hours beside them are left alone", [UTC.wall(z.stamp(datetime(2026, *x))).hour for x in ((3, 8, 1, 59), (3, 8, 3, 0), (11, 1, 0, 59), (11, 1, 2, 0))] == [6, 7, 4, 7])
    old = ("BEGIN:VTIMEZONE\nTZID:Lab Law\nBEGIN:STANDARD\nDTSTART:20200101T000000\nTZOFFSETFROM:+0530\nTZOFFSETTO:+0530\nEND:STANDARD\nBEGIN:DAYLIGHT\nDTSTART:20210601T000000\nTZOFFSETFROM:+0530\nTZOFFSETTO:+0630\nRDATE:20220601T000000,20230601T000000\nEND:DAYLIGHT\n"
           "BEGIN:STANDARD\nDTSTART:20211001T000000\nTZOFFSETFROM:+0630\nTZOFFSETTO:+0530\nRRULE:FREQ=YEARLY;UNTIL=20220930T173000Z\nEND:STANDARD\nEND:VTIMEZONE\n")
    z = ics.Calendar(cal(more=old), UTC).zones["Lab Law"]; got = [z.offset(ics.secs(datetime(y, m, 15))) // 60 for y, m in ((2019, 7), (2020, 7), (2021, 7), (2021, 12), (2022, 7), (2022, 11), (2023, 5), (2023, 7), (2030, 1))]
    check("changes on single days, and a law that ended: half hours as well", got == [330, 330, 390, 330, 390, 330, 330, 390, 390], got)
    check("offsets of every kind", [ics.ahead(x) for x in ("+0100", "-0500", "+05:45", "-0330", "+001730", "0200", " +0000 ")] == [3600, -18000, 20700, -12600, 1050, 7200, 0])
    bad = PLACES.replace("TZOFFSETTO:-0500", "TZOFFSETTO:soon"); c = ics.Calendar(cal(W + "20261223T090000", E + "20261223T100000", more=bad), HOME); got = {e.name: e.sure for e in c.between(at("2026-12-01"), at("2027-01-01"))}
    check("a place that is described wrongly is not passed off as certain, the others stay so", got == {"e0": False, "e1": True} and "Lab West" not in c.zones, got)
    # the same call seen from three places
    got = on(cal(W + "20261019T090000\nRRULE:FREQ=WEEKLY"), "2026-10-19", "2026-11-10"); check("nine in the west, from the east", got == "10-19 15:00, 10-26 14:00, 11-02 15:00, 11-09 15:00", got)
    got = on(cal(S + "20260324T080000\nRRULE:FREQ=WEEKLY"), "2026-03-20", "2026-04-15"); check("eight in the south, from the east", got == "03-23 22:00, 03-30 23:00, 04-07 00:00, 04-14 00:00", got)
    got = on(cal('DTSTART;TZID="Lab West":20261223T090000'), zone=UTC); check("the name of a place in quotes", got == "12-23 14:00", got)
    night = lambda more: [(e.end - e.start) / 3600 for e in ics.Calendar(cal(E + "20260327T220000\nRRULE:FREQ=DAILY;COUNT=3\n" + more), HOME).between(at("2026-03-01"), at("2026-05-01"))]
    check("a day lasts from clock to clock, 24 hours are 24 hours", night("DURATION:P1D") == [24, 23, 24] and night("DURATION:PT24H") == [24, 24, 24], (night("DURATION:P1D"), night("DURATION:PT24H")))
    for day in ("20260329", "20261025"):
        got = [e.whole for duration in ("P1D", "PT24H") for e in ics.Calendar(cal(E + day + "T000000\nDURATION:" + duration), HOME).single]
        check(f"{day}: only midnight to midnight is all day when the clocks change", got == [True, False], got)
    whole = ics.Calendar(cal("DTSTART;VALUE=DATE:20260328\nRRULE:FREQ=DAILY;COUNT=3"), HOME).between(at("2026-03-01"), at("2026-05-01")); check("a whole day is the day on his wall, also when it is an hour short", [(HOME.wall(e.start).hour, HOME.wall(e.end).hour, e.end - e.start) for e in whole] == [(0, 0, DAY), (0, 0, 23 * 3600), (0, 0, DAY)], whole)
    got = on(cal(E + "20261020T100000\nRRULE:FREQ=WEEKLY;UNTIL=20261103T090000Z"), "2026-10-01", "2027-01-01"), on(cal(E + "20261020T100000\nRRULE:FREQ=WEEKLY;UNTIL=20261103T085959Z"), "2026-10-01", "2027-01-01")
    check("an end in world time, to the second, after the clocks changed", got == ("10-20 10:00, 10-27 10:00, 11-03 10:00", "10-20 10:00, 10-27 10:00"), got)


# ---- lines -------------------------------------------------------------------------------------------------------------------
def lines():
    r = random.Random(75); letters = "aZ09 ,;\\:\"'=\t-äß€日本🍷👩\u200d🚀\u0301אب"; safe = lambda t: t.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", r.choice(("\\n", "\\N"))); wrong = []
    for _ in range(250):
        name, where = ("".join(r.choice(letters) for _ in range(r.randint(1, 60))) for _ in "ab"); whole = cal(f"SUMMARY;LANGUAGE=de;X-A=\"a:b;c\":{safe(name)}\nLOCATION:{safe(where)}\n{W}20261223T090000").replace(b"\r\n", b"\0"); raw, end = b"", r.choice((b"\r\n", b"\n", b"\r"))
        for line in whole.split(b"\0")[1:-2]:            # cut anywhere, also in the middle of a letter or of a word like DTSTART
            i = 0
            while len(line) - i > 1 and r.random() < .7: n = r.randint(1, min(75, len(line) - i - 1)); raw += line[i:i + n] + end + r.choice((b" ", b"\t")); i += n
            raw += line[i:] + end
        raw += b"END:VCALENDAR" + end
        got = [(e.name, e.where, e.start, e.sure) for e in ics.Calendar(b"BEGIN:VCALENDAR" + end + raw, HOME).between(at("2026-12-01"), at("2027-01-01"))]
        if got != [(name, where, at("2026-12-23T15:00"), True)]: wrong.append((name, where, got))
    check("250 names and places with every kind of letter, their lines cut anywhere, come back as they were", not wrong, wrong[:2])
    check("what is written with a backslash", ics.told(r"a\, b\; c\\n d\ne\N\"") == 'a, b; c\\n d e "', ics.told(r"a\, b\; c\\n d\ne\N\""))
    raw = cal(E + "20261223T100000\nSUMMARY:x\nLOCATION:Room 1"); want = on(raw)
    check("small letters are read too", on(raw.replace(b"BEGIN:VEVENT", b"begin:vevent").replace(b"END:VEVENT", b"End:VEvent").replace(b"DTSTART", b"dtstart").replace(b"TZID=", b"tzid=")) == want == "12-23 10:00")
    check("empty lines and lines that are none do not matter", on(raw.replace(b"\r\n", b"\r\n\r\nno line at all\r\n;=:\r\n:\r\nX-\xff\xfe:\xff\r\n")) == want)
    got = ics.Calendar(cal(E + "20261223T100000").replace(b"SUMMARY:e0", b"SUMMARY:caf\xe9"), HOME).between(at("2026-12-01"), at("2027-01-01")); check("letters in another code do not lose the entry", [e.name for e in got] == ["caf\ufffd"], got)
    check("how long it lasts", [ics.lasting(x) for x in ("P1W", "P2D", "PT1H30M", "P1DT2H3M4S", "+PT45S", "-PT15M", " pt5m ", "PT0S")] == [(7, 0), (2, 0), (0, 5400), (1, 7384), (0, 45), (0, 0), (0, 300), (0, 0)])


# ---- entries -----------------------------------------------------------------------------------------------------------------
def entries():
    # Week one can begin in December, but its other Mondays are not the 30th.
    raw = cal(E + "20241230T100000\nRRULE:FREQ=YEARLY;BYWEEKNO=1;BYDAY=MO;BYMONTHDAY=30")
    got = on(raw, "2024-12-01", "2031-01-01")
    check("week numbers and the day of the month must both fit", got == "12-30 10:00, 12-30 10:00", got)
    raw = cal(E + "20261231T220000\nRRULE:FREQ=HOURLY;BYYEARDAY=-1;COUNT=3")
    got = on(raw, "2026-12-31", "2028-01-01")
    check("hours on the last day of the year resume the next December", got == "12-31 22:00, 12-31 23:00, 12-31 00:00", got)
    first = datetime(2020, 1, 1, 10)
    end = first + timedelta(hours=2 * 50001)
    raw = cal(E + "20200101T100000\nRRULE:FREQ=HOURLY;INTERVAL=2;COUNT=50002")
    c = ics.Calendar(raw, HOME)
    got = [e.start for e in c.between(HOME.stamp(end - timedelta(hours=3)), HOME.stamp(end + timedelta(hours=3)))]
    check("a counted series still has its last two hours years later and no extra one", got == [HOME.stamp(end - timedelta(hours=2)), HOME.stamp(end)] and not c.lost, got)
    raw = cal(E + "20200106T000000\nRRULE:FREQ=HOURLY;BYDAY=MO;COUNT=100000")
    got = on(raw, "2026-12-21T22:00", "2026-12-22T02:00")
    check("the long Monday shift still runs through 23:00 and not into Tuesday", got == "12-21 22:00, 12-21 23:00", got)
    raw = cal(*same(E + "20261231T200000\nRRULE:FREQ=HOURLY;INTERVAL=2;COUNT=5",
                    "RECURRENCE-ID;RANGE=THISANDFUTURE;TZID=Lab East:20261231T220000\n" + E + "20270101T010000",
                    "RECURRENCE-ID;TZID=Lab East:20270101T000000\nSTATUS:CANCELLED"))
    got = on(raw, "2026-12-31", "2027-01-02")
    check("an onward move and a cancellation use the original hourly dates across New Year", got == "12-31 20:00, 01-01 01:00, 01-01 05:00, 01-01 07:00", got)
    daily = E + "20261220T100000\nDTEND;TZID=Lab East:20261220T113000\nRRULE:FREQ=DAILY;COUNT=5"
    moved = "RECURRENCE-ID;TZID=Lab East:202612{}T100000\n" + E + "202612{}\nSEQUENCE:{}"
    onward = "RECURRENCE-ID;RANGE=THISANDFUTURE;TZID=Lab East:202612{}T100000\n" + E + "202612{}"
    for name, want, *events in (
            ("two taken out in one line, a third in a line of its own", "12-20 10:00, 12-24 10:00", daily + "\nEXDATE;TZID=Lab East:20261221T100000,20261222T100000\nEXDATE:20261223T090000Z"),
            ("a day taken out by its date alone", "12-20 10:00, 12-21 10:00, 12-23 10:00, 12-24 10:00", daily + "\nEXDATE;VALUE=DATE:20261222"),
            ("taken out from the clock of another place", "12-20 10:00, 12-22 10:00, 12-23 10:00, 12-24 10:00", daily + "\nEXDATE;TZID=Lab West:20261221T040000"),
            ("a time that is not one of them takes nothing out", "12-20 10:00, 12-21 10:00, 12-22 10:00, 12-23 10:00, 12-24 10:00", daily + "\nEXDATE;TZID=Lab East:20261221T103000\nEXDATE:"),
            ("more days, one of them a day it has anyway", "12-20 10:00, 12-21 10:00, 12-22 10:00, 12-23 10:00, 12-24 10:00, 12-28 07:00, 12-30 15:00", daily + "\nRDATE;TZID=Lab East:20261221T100000,20261228T070000\nRDATE;TZID=Lab West:20261230T090000"),
            ("a day more that lasts from one time to another, one of them a day it has anyway", "12-20 10:00, 12-22 10:00, 12-28 07:00", daily.replace("COUNT=5", "INTERVAL=2;COUNT=2") + "\nRDATE;VALUE=PERIOD:20261222T090000Z/PT3H,20261228T060000Z/20261228T070000Z"),
            ("only single days and no rule", "12-20 10:00, 12-26 10:00", E + "20261220T100000\nRDATE;TZID=Lab East:20261226T100000"),
            ("a day more that is taken out again", "12-20 10:00", E + "20261220T100000\nRDATE;TZID=Lab East:20261226T100000\nEXDATE;TZID=Lab East:20261226T100000"),
            ("moved twice: the later version counts", "12-20 10:00, 12-22 10:00, 12-22 18:00, 12-23 10:00, 12-24 10:00", *same(daily, moved.format(21, "22T180000", 2), moved.format(21, "21T080000", 1))),
            ("same number, cancelled later but written first", "12-20 10:00, 12-22 10:00, 12-23 10:00, 12-24 10:00", *same(daily, moved.format(21, "21T080000", 2) + "\nDTSTAMP:20261219T110000Z\nSTATUS:CANCELLED", moved.format(21, "21T080000", 2) + "\nDTSTAMP:20261219T090000Z")),
            ("two moved, and they changed places", "12-20 10:00, 12-21 09:00, 12-22 11:00, 12-23 10:00, 12-24 10:00", *same(moved.format(21, "22T110000", 0), daily, moved.format(22, "21T090000", 0))),
            ("a moved day whose series is not in the file", "12-21 08:00", *same(moved.format(21, "21T080000", 0))),
            ("this one and all that follow, moved by an hour", "12-20 10:00, 12-21 10:00, 12-22 11:00, 12-23 11:00, 12-24 11:00", *same(daily, onward.format(22, "22T110000"))),
            ("moved to another day, with one taken out and one that has a time of its own", "12-20 10:00, 12-21 10:00, 12-23 17:00, 12-24 08:00", *same(daily + "\nEXDATE;TZID=Lab East:20261224T100000", onward.format(22, "24T080000"), moved.format(23, "23T170000", 0))),
            ("changed twice from some day on", "12-20 10:00, 12-21 11:00, 12-22 11:00, 12-23 12:00, 12-24 12:00", *same(onward.format(23, "23T120000"), daily, onward.format(21, "21T110000"))),
            ("cancelled from one day on", "12-20 10:00, 12-21 10:00", *same(daily, onward.format(22, "22T100000") + "\nSTATUS:CANCELLED")),
            ("whole days, all that follow a day later", "12-20 all, 12-22 all, 12-23 all", *same("DTSTART;VALUE=DATE:20261220\nRRULE:FREQ=DAILY;COUNT=3", "RECURRENCE-ID;VALUE=DATE;RANGE=THISANDFUTURE:20261221\nDTSTART;VALUE=DATE:20261222")),
            ("one of whole days moved", "12-20 all, 12-22 all, 12-29 all", *same("DTSTART;VALUE=DATE:20261220\nRRULE:FREQ=DAILY;COUNT=3", "RECURRENCE-ID;VALUE=DATE:20261221\nDTSTART;VALUE=DATE:20261229")),
            ("whole days taken out as Outlook writes it, at midnight", "12-20 all, 12-22 all", "DTSTART;VALUE=DATE:20261220\nRRULE:FREQ=DAILY;COUNT=3\nEXDATE;TZID=Lab East:20261221T000000"),
            ("from midnight to midnight is a whole day", "12-20 all", E + "20261220T000000\nDTEND;TZID=Lab East:20261221T000000"), ("a day from noon to noon is none", "12-20 12:00", E + "20261220T120000\nDURATION:P1D"),
            ("a task and a note are not on the calendar", "12-20 10:00", "BEGIN:VTODO\nUID:t\nDTSTART:20261221T100000Z\nEND:VTODO\nBEGIN:VJOURNAL\nDTSTART:20261222T100000Z\nEND:VJOURNAL\nBEGIN:VEVENT\nUID:q\n" + E + "20261220T100000\nEND:VEVENT\n"),
            ("he declined it, by the address in small and big letters", "12-20 10:00", E + "20261221T100000\nATTENDEE;CN=\"Me: I; myself\";PARTSTAT=declined:MAILTO:Me@" "Example.com", E + "20261220T100000\nATTENDEE;PARTSTAT=TENTATIVE:mailto:me@example.com\nATTENDEE;PARTSTAT=DECLINED:mailto:not-me@example.com"),
            ("a rule nobody can read: its first day is kept", "12-20 10:00", E + "20261220T100000\nRRULE:FREQ=NOW_AND_THEN")):
        got = on(cal(*events)); check(name, got == want, (got, want))
    look = lambda text: ics.Calendar(cal(text), HOME).between(at("2026-12-01"), at("2027-01-01"))
    got = [(e.end - e.start) / 3600 for e in look(daily + "\nRDATE;VALUE=PERIOD:20261222T090000Z/PT3H,20261228T060000Z/20261228T070000Z,20261130T090000Z/P2D")]; check("a day more keeps the length it is given, also when it began before the time asked about", got == [48, 1.5, 1.5, 3, 1.5, 1.5, 1], got)
    got = [(e.name, (e.end - e.start) / 3600) for e in look("".join(same(daily, onward.format(23, "23T100000") + "\nDURATION:PT3H")).replace("SUMMARY:x\nRECURRENCE", "SUMMARY:longer\nRECURRENCE"))]; check("all that follow have the new name and length", [x[1] for x in got] == [1.5] * 3 + [3] * 2 and [x[0] for x in got][3:] == ["longer"] * 2, got)
    got = [(e.end - e.start) / 3600 for e in look("".join(same(daily + "\nRDATE;VALUE=PERIOD:20261223T140000Z/PT4H,20261221T140000Z/PT4H", onward.format(22, "22T100000") + "\nDURATION:PT2H")))]; check("and a day more behind it has the new length too, one before it keeps its own", got == [1.5, 1.5, 4, 2, 2, 2, 2], got)
    far = ics.Calendar(cal(W + "20270301T100000\nDURATION:PT1H\nRDATE;VALUE=PERIOD:20270313T200000Z/P1D\nRDATE;TZID=Lab West;VALUE=PERIOD:20270313T170000/P1D"), HOME).between(at("2027-03-10"), at("2027-03-20")); got = [(e.end - e.start) / 3600 for e in far]; check("a day more that lasts a day: 24 hours on the world's clock, 23 on that of a place where an hour is left out", sorted(got) == [23, 24], got)
    raw = cal(E + "20261221T100000\nATTENDEE;PARTSTAT=DECLINED:mailto:me@example.com", E + "20261220T100000"); check("a mark in front of the file (BOM) does not lose whose calendar it is", on(b"\xef\xbb\xbf" + raw) == on(raw) == "12-20 10:00" and ics.Calendar(b"\xef\xbb\xbf" + raw, HOME).name == "me@example.com", on(b"\xef\xbb\xbf" + raw))
    e, = look(E + "20261220T100000\nDTEND;TZID=Lab West:20261220T053000"); check("it ends on the clock of another place", e.end - e.start == 5400, e)
    e, = look(E + "20261220T100000\nDTEND;TZID=Lab East:20261220T090000"); check("an end before the start is no time at all", e.end == e.start, e)
    e, = look("DTSTART;VALUE=DATE:20261220\nDTEND;VALUE=DATE:20261220"); check("a whole day that ends on the same day is one day", e.whole and e.end - e.start == DAY, e)
    e, = look(E + "20261220T100000\nRRULE:FREQ=NOW_AND_THEN"); check("and it is not passed off as certain", not e.sure, e)
    check("free by either way of writing it, busy otherwise", [look(E + "20261220T100000\n" + x)[0].free for x in ("TRANSP:TRANSPARENT", "X-MICROSOFT-CDO-BUSYSTATUS:FREE", "TRANSP:OPAQUE", "X-MICROSOFT-CDO-BUSYSTATUS:BUSY")] == [True, True, False, False])
    # one time window after the other gives everything once that begins in it, and what still goes on is there again
    c = ics.Calendar(cal(daily, E + "20261219T220000\nDURATION:PT30H\nRRULE:FREQ=DAILY;INTERVAL=3", W + "20261201T120000\nRRULE:FREQ=HOURLY;INTERVAL=5", "DTSTART;VALUE=DATE:20261201\nRRULE:FREQ=WEEKLY;BYDAY=TU,SA\nDURATION:P2D"), HOME); r, wrong = random.Random(3), []
    big = c.between(at("2026-12-01"), at("2027-01-01"))
    for _ in range(150):
        a = at("2026-12-01") + 900 * r.randrange(2900); b = a + r.choice((900, 3600, DAY, 3 * DAY)); b = min(b, at("2027-01-01")); want = [e for e in big if e.start < b and (e.end > a or e.start >= a)]
        if (got := c.between(a, b)) != want: wrong.append((a, b, len(got), len(want)))
    check("150 small windows show what the big one has at that time, in the same order", len(big) > 150 and not wrong, (len(big), wrong[:3]))


# ---- broken ------------------------------------------------------------------------------------------------------------------
def broken():
    raw = cal(E + "20261220T100000\nRRULE:FREQ=DAILY;COUNT=5\nEXDATE;TZID=Lab East:20261221T100000", "DTSTART;VALUE=DATE:20261220\nDTEND;VALUE=DATE:20261222", W + "20261222T090000\nDURATION:PT1H", *same("RECURRENCE-ID:20261223T090000Z\n" + E + "20261223T120000"))
    a, b = at("2026-12-01"), at("2027-01-01"); whole = ics.Calendar(raw, HOME).between(a, b); half = 0; odd = []
    for n in range(0, len(raw) - 2, 7):
        try: ics.Calendar(raw[:n], HOME); odd.append(n)
        except ics.NoCalendar: half += 1
    check(f"cut off at {half} places: never taken for a whole calendar", not odd and len(whole) == 7, (odd[:3], len(whole)))
    check("an error page in front or behind is none either", all(refused(x) for x in (b"<html>" * 400 + raw, raw + b"<html>" * 400, raw.replace(b"END:VCALENDAR", b""), b"\0" * 5000)))
    r, wrong, read = random.Random(13), [], 0; parts = [x for x in raw.split(b"\r\n") if x]; words = b"BEGIN:VEVENT|END:VEVENT|BEGIN:VALARM|END:VTIMEZONE|DTSTART:|DTSTART;VALUE=DATE:|DTEND:99999999|RRULE:FREQ=|RRULE:FREQ=YEARLY;BYMONTH=13|RRULE:FREQ=MONTHLY;BYDAY=9XX|RRULE:FREQ=DAILY;INTERVAL=-3;COUNT=x|DURATION:P|DURATION:P99999999999D|DTSTART:00010101T000000Z|EXDATE:never|RDATE:,,|SEQUENCE:x|TZOFFSETTO:+99|TZID:|RECURRENCE-ID:|ATTENDEE;PARTSTAT|UID:".split(b"|")
    for n in range(500):
        x = parts[1:-1]
        for _ in range(r.randint(1, 5)):
            i = r.randrange(len(x)); kind = r.randrange(5)
            if kind == 0: del x[i]
            elif kind == 1: x.insert(i, r.choice(words))
            elif kind == 2: x[i] = bytes(r.randrange(256) if r.random() < .1 else c for c in x[i])
            elif kind == 3: j = r.randrange(len(x)); x[i], x[j] = x[j], x[i]
            else: x[i] = x[i][:r.randrange(len(x[i]) + 1)]
        text = b"\r\n".join([parts[0], *x, parts[-1]]) + b"\r\n"
        try:
            got = ics.Calendar(text, HOME).between(a, b); read += len(got)
            if got != sorted(got, key=lambda e: (e.start, not e.whole, e.end, e.name)) or any(e.end < e.start or e.start >= b or max(e.end, e.start + 1) <= a for e in got): wrong.append((n, "order", got))
        except Exception as e: wrong.append((n, repr(e), traceback.format_exc()[-300:], [p for p in x if p not in parts]))
    check("500 files with lines missing, swapped, cut and full of rubbish: each is read as far as it goes", not wrong and read > 1000, (len(wrong), read, wrong[:1]))
    for name, bad in (("a day that does not exist", "DTSTART:20260230T100000Z"), ("an hour that does not exist", "DTSTART:20261220T250000Z"), ("one that lasts longer than ten years", "DTSTART:20261220T100000Z\nDURATION:P9999D"), ("a version that is no number", "DTSTART:20261220T100000Z\nSEQUENCE:x"), ("no start", "SUMMARY:x"), ("a length nobody can read", "DTSTART:20261220T100000Z\nDURATION:1 hour")):
        c = ics.Calendar(cal(bad, E + "20261220T100000"), HOME); check(f"{name}: left out, counted, and the next one is there", (c.odd, c.count, [e.name for e in c.between(a, b)]) == (1, 1, ["e1"]), (c.odd, c.count))
    c = ics.Calendar(cal(E + "20200101T000000\nRRULE:FREQ=MINUTELY"), HOME); check("a stranger's rule gives no more than its limit", 0 < len(c.between(a, b)) <= ics.MOST <= 5000)
    check("the calendar reports when it had to stop listing a dense series", c.lost == {0}, c.lost)
    c = ics.Calendar(cal(E + "20200101T000000\nRRULE:FREQ=HOURLY;BYMONTH=12;COUNT=100000", E + "20261220T100000"), HOME)
    got = c.between(a, b)
    check("an unfinished count warns without losing the unrelated appointment", c.lost == {0} and any(e.name == "e1" for e in got), (c.lost, len(got)))
    seen = []; walk = ics.Rule.period; ics.Rule.period = lambda self, k: seen.append(k) or walk(self, k)
    try: list(ics.Rule("FREQ=SECONDLY;BYMONTH=2;BYMONTHDAY=30", datetime(2020, 1, 1), ics.secs).walls(datetime(2020, 1, 1), datetime(2030, 1, 1)))
    finally: ics.Rule.period = walk
    check("and one that never comes true is given up", len(seen) == ics.MANY <= 100000, len(seen))
    many = "BEGIN:VTIMEZONE\nTZID:Lab Mad\n" + "BEGIN:STANDARD\nDTSTART:19700101T000000\nTZOFFSETFROM:+0100\nTZOFFSETTO:+0200\nRRULE:FREQ=SECONDLY\nEND:STANDARD\n" * 100 + "END:VTIMEZONE\n"; seen = []; ics.Rule.period = lambda self, k: seen.append(k) or walk(self, k); began = time.perf_counter()
    try: got = [(e.name, e.sure) for e in ics.Calendar(cal("DTSTART;TZID=Lab Mad:20261220T100000", E + "20261221T100000", more=PLACES + many), HOME).between(a, b)]
    finally: ics.Rule.period = walk
    check("a zone of a hundred rules for every second is given up as a whole, and is not certain", got == [("e0", False), ("e1", True)] and len(seen) < ics.MANY, (got, len(seen), time.perf_counter() - began))
    old = PLACES.replace("DTSTART:1970", "DTSTART:1601"); c = ics.Calendar(cal(E + "20261020T100000\nRRULE:FREQ=WEEKLY", W + "20990701T090000", more=old), HOME); check("a zone since 1601, as Outlook writes it, is still certain", len(c.zones) == 3 and c.zones["Lab West"].offset(at("2099-07-01")) == -4 * 3600, c.zones)
    deep = cal(E + "20261220T100000", more=PLACES + "BEGIN:X\n" * 3000 + "END:X\n" * 3000); check("three thousand boxes in each other", on(deep) == "12-20 10:00")


def refused(raw):
    try: ics.Calendar(raw, HOME)
    except ics.NoCalendar: return True


for name, part in dict(rules=rules, clocks=clocks, lines=lines, entries=entries, broken=broken).items():
    if sys.argv[1:] and name not in sys.argv[1:]: continue
    try: part()
    except Exception as e: traceback.print_exc(); check(f"{name} ran", False, repr(e))
print(f"{good} good, {len(failed)} wrong", *failed, sep="\n  ")
sys.exit(bool(failed))
