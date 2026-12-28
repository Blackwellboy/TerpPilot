"""Clock times and dates in his words, over thousands of generated sentences: the right day and the right minute, whatever the moment is at which he says it.

Each sentence is built from a moment that is known beforehand, so the test never asks src/when.py what it should have answered. The moments at which he speaks are
fixed: just before and after midnight, the last day of a month and of a year, February 28 and 29, the nights on which the clocks change, and fifty others.
No clock is read, no model, no window, nothing on Windows' list. It runs itself twice more, side by side, with a time zone that has summer time, so that this is the same on every PC.

    python lab/whendeep_test.py
"""
from here import LAB, ROOT, SCRATCH
import calendar, datetime as dt, functools, os, random, re, subprocess, sys
if os.environ.get("TZ") != "EST5EDT":           # New York's rules: an hour is lost on the second Sunday of March, and one comes twice on the first Sunday of November
    halves = [subprocess.Popen([sys.executable, os.path.abspath(__file__), half], env=dict(os.environ, TZ="EST5EDT"), stdout=subprocess.PIPE, encoding="utf-8") for half in ("english", "tongues")]       # side by side: half of the time goes into getting five languages ready
    said = [half.communicate()[0].rstrip().rpartition("\n") for half in halves]; sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(front if half.returncode in (0, 1) else front + "\n" + last for half, (front, _, last) in zip(halves, said)))
    broken = [half.args[-1] for half, (_, _, last) in zip(halves, said) if not re.fullmatch(r"\d+ of \d+", last)]
    print(f"FAIL  did not run to its end: {broken}" if broken else "{} of {}".format(*map(sum, zip(*(map(int, last.split(" of ")) for _, _, last in said)))))
    sys.exit(bool(broken) or any(half.returncode for half in halves))
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import reflex, tongue, when
tongue.plain = functools.lru_cache(None)(tongue.plain)           # the same words always give the same: a language is ready in half the time

R, count, D, H = random.Random(20261224), [0, 0], dt.timedelta(1), dt.timedelta(hours=1)
WEEK, MONTHS = list(calendar.day_name), list(calendar.month_name)
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
FIRST = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split()
word = lambda n: ONES[n] if n < 20 else ["twenty", "thirty", "forty", "fifty"][n // 10 - 2] + (" " + ONES[n % 10] if n % 10 else "")
nth = lambda n: FIRST[n - 1] if n < 21 else "thirtieth" if n == 30 else f"{'twenty' if n < 30 else 'thirty'} {FIRST[n % 10 - 1]}"
st = lambda n: f"{n}{'th' if 10 < n < 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
EDGES = [dt.datetime(*x) for x in ((2026, 12, 23, 14, 0), (2026, 12, 31, 23, 59), (2027, 1, 1, 0, 0), (2027, 1, 1, 0, 1), (2027, 2, 28, 22, 30), (2028, 2, 28, 23, 45), (2028, 2, 29, 0, 0), (2028, 2, 29, 12, 0), (2028, 3, 1, 9, 0),
                                   (2027, 3, 13, 20, 0), (2027, 3, 14, 1, 30), (2027, 3, 14, 4, 0), (2027, 11, 6, 21, 0), (2027, 11, 7, 0, 30), (2027, 4, 30, 23, 0), (2027, 1, 31, 8, 0), (2026, 8, 31, 17, 59), (2027, 6, 30, 12, 0))]
NOWS = EDGES + [dt.datetime(2026, 1, 1) + dt.timedelta(minutes=R.randrange(8 * 525600)) for _ in range(50)]
NOWS = [n for n in NOWS if dt.datetime.fromtimestamp(n.timestamp()) == n]        # not in the hour that does not exist
TASKS = ["call mom", "take the bins out", "water the plants", "send the invoice", "feed the cat"]


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1; print("PASS" if good else "FAIL", f"{name:92}", note if note != "" and not good else "", flush=True)


def asked(text, now):
    return when.asked(reflex.plain(text), now.timestamp())


def rings(text, now):
    """The step for it and the moment on the wall at which it rings, all the way through the line for the list."""
    step = asked(text, now)
    return step, step and "at" in step and dt.datetime.fromtimestamp(when.row(step, now.timestamp())["at"])


def there(t):
    """This time on the wall, or an hour later on the night on which it is left out."""
    return dt.datetime.fromtimestamp(t.timestamp())


def many(name, tries, least=100):
    """tries gives (what was tried, whether it went right, what came out). One line for all of them, with the first that failed."""
    n, bad = 0, []
    try:
        for what, good, got in tries:
            n += 1
            if not good: bad.append((what, got))
    except Exception as e: bad.append(repr(e))
    ok(f"{name} ({n})", not bad and n >= least, f"{len(bad)} wrong: {bad[:3]}")


def spoken(h, m, night=True):
    """A way to say this time that leaves no doubt which half of the day is meant."""
    h12 = h % 12 or 12
    parts = ["am" if h < 12 else "pm", "a.m." if h < 12 else "p.m."] + ["in the morning"] * (1 <= h < 12) + ["in the afternoon"] * (12 <= h < 18) + ["in the evening"] * (17 <= h < 24) + ["at night"] * (night and (h > 20 or h < 4))
    ways = [f"{h12}:{m:02} {{}}", f"{h12}{m:02} {{}}", f"{h12}:{m:02}{{}}" if R.random() < .5 else f"{word(h12)} {m:02} {{}}"] if m else [f"{h12} {{}}", f"{word(h12)} {{}}", f"{h12} o'clock {{}}", f"{word(h12)} o'clock {{}}"]
    ways += [f"{word(h12)} {'oh ' if m < 10 else ''}{word(m)} {{}}"] * bool(m)
    ways += [f"{R.choice([word(m), str(m), word(m) + ' minutes'])} {R.choice(['past', 'after'])} {word(h12)} {{}}"] * (0 < m < 30) + [f"half past {word(h12)} {{}}", f"half past {h12} {{}}"] * (m == 30) + [f"{R.choice(['quarter', 'a quarter'])} past {h12} {{}}"] * (m == 15)
    if m > 30 and h12 != 11:                    # "ten to twelve am" is before noon for one and before midnight for the other
        left, way = 60 - m, R.choice(["to", "till", "before", "of"]); bare = left > 12 or left in (5, 10) or way in ("before", "of")        # "seven to eight" can be from seven to eight, so it is no 7:53
        ways += [f"{R.choice([word(left), str(left)] * bare + [word(left) + ' minutes'])} {way} {word(h12 % 12 + 1)} {{}}"] + [f"{R.choice(['quarter', 'a quarter'])} to {h12 % 12 + 1} {{}}"] * (m == 45)
    sure = [f"{h:02}:{m:02}"] * (h < 10 or h > 12) + [f"{h}{m:02}"] * (h > 12)
    way = R.choice(ways + sure * 2 + ["noon", "midday"] * (h == 12 and not m) * 3)
    return way.format(R.choice(parts) if " {}" in way else parts[0])


def small(text, now):
    """At half past midnight "tomorrow" is after this night for most, and the day after it for the calendar: that is a question."""
    return now.hour < 4 and re.search(r"\btomorrow\b", text) is not None


def dates(day, today):
    """Ways to name this day, said today."""
    n, month, d = (day - today).days, MONTHS[day.month], day.day
    out = ["today"] * (n == 0) + ["tomorrow"] * (n == 1) + ["the day after tomorrow"] * (n == 2) + [f"on {WEEK[day.weekday()]}", WEEK[day.weekday()]] * (n < 7) + [f"in {n} days"] * (1 < n < 60) + [f"in {word(min(n, 20))} days"] * (1 < n < 21) + ["in a day"] * (n == 1)
    out += [f"in {n // 7} weeks", f"in {word(min(n // 7, 20))} weeks"] * (n % 7 == 0 and 7 < n < 100) + ["in a week"] * (n == 7)
    if all((today + D * k).month != day.month or (today + D * k).day != d for k in range(n)):         # the next one there is
        out += [f"on {month} {d}", f"on {month} {st(d)}", f"on {d} {month}", f"on the {st(d)} of {month}", f"on {month} {nth(d)}", f"on the {nth(d)} of {month}", f"{month} the {st(d)}"]
    if all((today + D * k).day != d for k in range(n)): out += [f"on the {st(d)}", f"on the {nth(d)}"]
    return out + [f"on {month} {d}, {day.year}", f"on the {st(d)} of {month} {day.year}"]


def once():
    def alone():
        for now in NOWS:
            for _ in range(12):
                h, m = R.choice([(now.hour, now.minute), (0, 0), (12, 0), (R.randrange(24), R.choice([0, 0, 5, 15, 30, 45, R.randrange(60)]))]); want = now.replace(hour=h, minute=m); want += D * (want <= now)
                t, task = spoken(h, m), R.choice(TASKS); alarm = R.random() < .4
                text = R.choice([f"wake me up at {t}", f"set an alarm for {t}", f"wake me at {t}", f"please set an alarm for {t} called {task}"] if alarm else [f"remind me at {t} to {task}", f"remind me to {task} at {t}", f"at {t} remind me to {task}", f"set a reminder to {task} at {t}"])
                step, got = rings(text, now); good = step and (step["at"], step["on"]) == (f"{h:02}:{m:02}", want.date().isoformat()) and got == there(want) and step.get("alarm", False) == alarm and (alarm or step["for"] == "to " + task)
                yield (text, str(now)), good, step
    many("a time and no day is the next moment with that time, never now and never one that is over", alone(), 700)

    def dated():
        for now in NOWS:
            for _ in range(12):
                n = R.choice([0, 1, 1, 2, 3, 6, 7, 14, R.randrange(8, 60), R.randrange(60, 366)]); day = now.date() + D * n; h, m = R.choice([(0, 5), (12, 0), (23, 59), (R.randrange(24), R.choice([0, 15, 30, 45, R.randrange(60)]))])
                name, t, task = R.choice(dates(day, now.date())), spoken(h, m, False), R.choice(TASKS); want = dt.datetime.combine(day, dt.time(h, m)); over = want <= now or small(name, now)
                if over and not small(name, now) and WEEK[day.weekday()] in name: want, over = want + 7 * D, False          # today's is over: he means the next one
                text = R.choice([f"remind me {name} at {t} to {task}", f"remind me at {t} {name} to {task}", f"remind me {name} to {task} at {t}", f"{name} at {t} remind me to {task}", f"wake me up {name} at {t}", f"set an alarm for {t} {name}"])
                step, got = rings(text, now)
                yield (text, str(now)), step is None if over else step and (step["at"], step["on"]) == (f"{h:02}:{m:02}", want.date().isoformat()) and got == there(want), step
    many("a day and a time is that minute of that day, and one that is over is not set", dated(), 700)

    def night():
        for now in NOWS:
            for h in (0, 1, 2, 4, 20, 21, 23):
                for n in (0, 1, 2, 5):
                    day = now.date() + D * n; name = {0: "tonight", 1: "tomorrow night"}.get(n, f"on {WEEK[day.weekday()]} night"); want = dt.datetime.combine(day, dt.time(h, 30)); text = f"remind me {name} at {h % 12 or 12}:30 to call"
                    if h < 5 and not (n == 0 and want > now): want += D
                    step, got = rings(text, now); yield (text, str(now)), step is None if want <= now or small(name, now) else got == there(want), step
    many("the night goes on after midnight: Friday night at half past one is on Saturday", night(), 700)

    def midnight():
        for now in NOWS:
            want = dt.datetime.combine(now.date() + D, dt.time())
            for text in ("remind me at midnight to call", "remind me tonight at midnight to call", "wake me at midnight", "remind me at 12 am to call", "remind me at 00:00 to call"): step, got = rings(text, now); yield (text, str(now)), got == want, step
            for text in ("remind me tomorrow at midnight to call", f"remind me on {WEEK[now.weekday() - 2]} at midnight to call"): step = asked(text, now); yield (text, str(now)), step is None, step
    many("midnight is the one that comes next, and with a day it is a question", midnight(), 300)

    def leap():
        for now in NOWS:
            day = next(now.date() + D * k for k in range(2500) if (now.date() + D * k).timetuple()[1:3] == (2, 29)); want = dt.datetime.combine(day, dt.time(21, 0)); want = want if want > now else None
            step, got = rings("remind me on February 29 at 9 pm to celebrate", now); yield str(now), got == want if want else step is None, step
            year = now.year + 1; step = asked(f"remind me on February 29, {year} at 9 pm to celebrate", now); yield (year, str(now)), bool(step) == calendar.isleap(year) and (not step or step["on"] == f"{year}-02-29"), step
            for d in (29, 30, 31):
                k = next(k for k in range(100) if (now.date() + D * k).day == d and (k or now.hour < 21)); today = now.day == d and now.hour >= 21; step = asked(f"remind me on the {st(d)} at 9 pm to pay", now)
                yield (d, str(now)), step is None if today else step and step["on"] == (now.date() + D * k).isoformat(), step
    many("February 29, and the 29th, 30th and 31st, are the next ones there are", leap(), 250)

    def typed():
        """A date as he types it may be too much for a rule. Then it is a question, and never another day."""
        for now in NOWS:
            for n in (1, 2, 5, 6, 13, 40, 100, 250):
                day = now.date() + D * n; mon, d, m, y = MONTHS[day.month][:3], day.day, day.month, day.year
                for name in [f"{mon} {d}", f"{mon} {st(d)}", f"{d} {mon}", f"the {st(d)} of {mon}", f"{mon} {d}, {y}", f"{y}-{m:02}-{d:02}", f"{d:02}/{m:02}/{y}", f"{m}/{d}/{y}", f"{m}/{d}", f"{d}.{m}.", f"{m}/{d}/{y % 100}"] + [WEEK[day.weekday()][:3]] * (n < 7):
                    for text in (f"remind me to water the plants on {name} at 6:30 pm", f"remind me on {name} at 6:30 pm to water the plants", f"remind me at 6:30 pm to water the plants on {name}", f"at 6:30 pm remind me to water the plants on {name}", f"set an alarm for {name} at 6:30 pm"):
                        step = asked(text, now); yield (text, str(now)), step is None or step.get("on") == day.isoformat() and step.get("for") in ("to water the plants", None), step
    many("a date in short or in numbers: that day or a question, and never today", typed(), 20000)

    def half_days():
        """The same with a part of the day or a number behind it, and the hour with its zero."""
        for now in NOWS:
            for n in (1, 2, 5, 6, 13, 40):
                day = now.date() + D * n; mon, long, d, week = MONTHS[day.month][:3], MONTHS[day.month], day.day, WEEK[day.weekday()]
                for name in [f"{week} in the evening"] * (n < 7) + [f"on {x} {part}" for x in (f"{mon} {d}", f"{long} {d}", f"{day.month}/{d}/{day.year}", f"{day.month}/{d}") for part in ("in the evening", "at night")] + [f"on the evening of {mon} {d}", f"on {week[:3]} {st(d)}", f"on {week[:3]} the {st(d)}", f"on {week} the {st(d)} in the evening"] \
                        + [f"on {week[:3]} evening", f"{week[:3]} evening", f"on {week[:3]} night", f"on {week} in the evening", f"on the evening of {week[:3]}"] * (n < 7):
                    for text in (f"remind me to water the plants {name} at 06:30 PM", f"at 06:30 PM remind me to water the plants {name}", f"remind me at 6:30 pm to water the plants {name}", f"set an alarm for {name.removeprefix('on ')} at 06:30 PM"):
                        step = asked(text, now); yield (text, str(now)), step is None or step.get("on") == day.isoformat() and step.get("for") in ("to water the plants", None), step
    many("and so are the evening of that day, and the weekday with its number", half_days(), 10000)

    def twelve():
        for now in NOWS:
            for n in (0, 1, 3, 9):
                day = now.date() + D * n; want = dt.datetime.combine(day, dt.time(12)); name = f"on {MONTHS[day.month]} {day.day}"
                for t in ("12 noon", "twelve noon", "12:00 noon", "12 midday"):
                    for text in (f"remind me to call {name} at {t}", f"remind me {name} at {t} to call", f"remind me at {t} {name} to call"): step, got = rings(text, now); yield (text, str(now)), step is None if want <= now else got == want and step["for"] == "to call", step
                if n: text = f"remind me to call {name} at 12 midnight"; step = asked(text, now); yield (text, str(now)), step is None, step
            step, got = rings("remind me to call at 12 midnight", now); yield str(now), got == dt.datetime.combine(now.date() + D, dt.time()) and step["for"] == "to call", step
    many("12 noon is noon and 12 midnight is midnight, on the day he names", twelve(), 3000)


def bare():
    """Only an hour: which half of the day is meant."""
    def soon():
        for now in NOWS:
            for h in range(1, 13):
                m = R.choice([0, 10, 30, 59]); t = R.choice([f"{h}:{m:02}", word(h) + (" " + word(m) if m else "")]); both = sorted(x if x > now else x + D for x in (now.replace(hour=h % 12, minute=m), now.replace(hour=h % 12 + 12, minute=m)))
                step, got = rings(f"remind me at {t} to call", now); first, second = both; want = second if first.hour < 6 and first - now > 4 * H else first
                yield (t, str(now)), got == there(want), step
                step, got = rings(f"wake me up at {t}", now); yield ("wake", t, str(now)), step is None if h == 12 and first.hour == 0 else got in map(there, both) and (now.hour < 18 or not 4 <= h < 11 or step["at"] < "12"), step
    many("a bare hour is the next one, only not hours ahead in the middle of the night; to wake up, a morning", soon(), 1200)

    def other():
        for now in NOWS[:60]:
            for h in range(1, 13):
                for name, n in (("tomorrow", 1), ("the day after tomorrow", 2), ("in five days", 5)):
                    for text, first in ((f"remind me {name} at {h} to call", 7), (f"wake me up {name} at {h}", 4)):
                        want = h if h == 12 or h >= first else h + 12; step = asked(text, now); yield (text, str(now)), step is None if small(name, now) or "wake" in text and h < 4 else step and (step["at"], step["on"]) == (f"{want:02}:00", (now.date() + D * n).isoformat()), step
    many("on another day it is by day: a reminder from 7 to 18, an alarm from 4 to 12, and one at 1, 2 or 3 is a question", other(), 4000)

    def digits():
        for now in NOWS:
            for h in range(10):
                m = R.choice([0, 5, 30, 59])
                for n, name in ((None, ""), (1, "tomorrow ")):
                    want = now.replace(hour=h, minute=m); want += D * (n or want <= now); text = f"remind me {name}at {h:02}{m:02} to call"
                    step, got = rings(text, now); yield (text, str(now)), step is None if small(name, now) else step and step["at"] == f"{h:02}:{m:02}" and got == there(want), step
            for t, m in (("quarter to 0", 45), ("a quarter to 00", 45), ("ten to 0", 50), ("20 minutes before 0", 40)):
                want = now.replace(hour=23, minute=m); want += D * (want <= now); step, got = rings(f"remind me at {t} to call", now); yield (t, str(now)), got == there(want), step
    many("0605 is the morning like 06:05, and a quarter to 0 is before midnight", digits(), 1500)
    ok("0605 pm is the evening", (asked("remind me at 0605 pm to call", EDGES[0]) or {}).get("at") == "18:05")
    many("so is 06:05 pm, and 06:05 am is the morning", ((text, (asked(text, EDGES[0]) or {}).get("at") == f"{h % 12 + 12 * late:02}:{m:02}", asked(text, EDGES[0])) for h in range(1, 13) for m in (5, 30) for half, late in (("am", 0), ("pm", 1), ("p.m.", 1), ("in the evening", 1)) if half != "in the evening" or 5 <= h < 12
        for text in (f"remind me at {h:02}:{m:02} {half} to call", f"remind me to call at {h:02}:{m:02} {half}", f"remind me to call tomorrow at {h:02}:{m:02} {half}")), 200)
    now = EDGES[0]
    for h in range(1, 12):
        got = [(asked(f"remind me tomorrow {p} at {h} to call", now) or {}).get("at") for p in ("morning", "afternoon", "evening")]
        if got != [f"{h:02}:00", f"{h + 12}:00", f"{h + 12}:00"]: ok(f"tomorrow morning, afternoon and evening at {h}", False, got)
    ok("a date alone is at nine, some days or weeks are at this time of day, tomorrow alone is a question", [(asked(f"remind me {x} to call", now.replace(minute=7)) or {}).get("at") for x in ("on Friday", "on March 3", "on the 31st", "in three days", "in a week", "tomorrow", "today", "every day")] == ["09:00"] * 3 + ["14:07"] * 2 + [None] * 3)


def nothing():
    now = EDGES[0]; none = [f"{h}:{m:02}" for h, m in ((24, 0), (25, 0), (99, 10), (7, 60), (7, 75), (12, 99))] + ["775", "0799", "1160", "2400", "quarter past 13", "sixty to six", "half to six", "13 o'clock", "15:00 in the morning", "7 am at night", "0 pm in the morning"]
    many("no such time: nothing is set", ((t, asked(f"remind me at {t} to call", now) is None, asked(f"remind me at {t} to call", now)) for t in none), 16)
    none = [f"{MONTHS[m]} {d}" for m in range(1, 13) for d in range(calendar.monthrange(2028, m)[1] + 1, 40)] + ["the 0th", "the 32nd", "the 45th of May", "February 29, 2027", "February 29, 2030", "April 31, 2027", "March 3, 2026", "December 22, 2026"]
    many("no such day, or one that is over: nothing is set", ((d, asked(f"remind me on {d} at 9 am to call", now) is None, asked(f"remind me on {d} at 9 am to call", now)) for d in none), 100)
    many("two things that do not go together: nothing is set", ((t, asked(t, now) is None, asked(t, now)) for t in ("remind me tomorrow morning at 7 pm to call", "remind me tomorrow evening at 7 am to call", "remind me every morning at 8 pm to call", "remind me every day tomorrow at 9 to call", "remind me today tomorrow at 9 am to call",
        "remind me at 9 am at 10 am to call", "remind me every hour at nine to call", "wake me every 30 minutes", "remind me every zero minutes to call", "remind me in zero days to call", "remind me every Friday at midnight to call", "remind me at 5 pm to pack for the trip on Friday", "wake me in 25 hours", "wake me in 30 seconds", "remind me next Friday at 9 am to call",
        "remind me at 9 am to call and at 10 am to eat", "wake me at", "remind me at 7 am", "alarm", "remind me at 9 am to " + "call " * 50)), 20)
    bag = "remind me wake up alarm set an a for at on in the every each day days week weeks today tonight tomorrow morning evening night noon midnight half quarter past to till of am pm o'clock oh minutes hour hours first 31st february march may friday mondays weekday weekends and 0 1 7 12 13 24 29 31 45 60 99 100 630 2400 2027 seven twelve twenty thirty two called about later snooze ½ ٣ é 9999999999".split()

    def salad():
        for k in range(2500):
            now = R.choice(NOWS); text = R.choice(["remind me ", "wake me ", "set an alarm for ", ""]) + " ".join(R.choices(bag, k=R.randrange(1, 9))) + R.choice(["", " to call"])
            try:
                step = asked(text, now); when.read(reflex.plain(text)); when.answer(text); good = step is None
                if step and "seconds" in step: good = 60 <= step["seconds"] <= 86400
                elif step: row = when.row(step, now.timestamp()); good = row["at"] > now.timestamp() and when.told(row, now.timestamp()) and when.sound(row) == row
            except Exception as e: good, step = False, repr(e)
            yield (text, str(now)), good, step
    many("2500 heaps of such words: no error, and what is set lies ahead", salad(), 2500)


def again():
    SETS = {"every day": range(7), "daily": range(7), "every single day": range(7), "every weekday": range(5), "on weekdays": range(5), "every workday": range(5), "every weekend": (5, 6), "on weekends": (5, 6)}

    def said():
        for now in NOWS:
            for _ in range(8):
                some = sorted(R.sample(range(7), R.randrange(1, 4))); names = [WEEK[d] for d in R.sample(some, len(some))]; how, days = R.choice([*SETS.items(), *[("every " + " and ".join(names), some), ("on " + " and ".join(n + "s" for n in names), some), ("each " + " and every ".join(names), some)] * 3])
                h, m = R.randrange(24), R.choice([0, 30, 59]); t, task = spoken(h, m, False).replace(" till ", " to "), R.choice(TASKS); text = R.choice([f"remind me {how} at {t} to {task}", f"{how} at {t} remind me to {task}", f"remind me {how} to {task} at {t}", f"set an alarm for {how} at {t}"])
                step, got = rings(text, now); want = next(x for k in range(9) if (x := dt.datetime.combine(now.date() + D * k, dt.time(h, m))) > now and x.weekday() in days)
                yield (text, str(now)), step and step.get("days") == list(days) and step["at"] == f"{h:02}:{m:02}" and got == there(want), step
    many("every weekday, Mondays and Thursdays, weekends: these days, and first the next of them", said(), 400)
    got = [(asked(f"remind me {x} to look", EDGES[0]) or {}) for x in ("every Friday night at 1", "every Sunday night at 12:30", "every weekday night at 2 am", "every night at 11", "every morning at 7", "every Monday evening at 8")]
    ok("every Friday night at one is on Saturdays, and Sunday night ends on Monday", [(x.get("at"), x.get("days")) for x in got[:2] + got[3:]] == [("01:00", [5]), ("00:30", [0]), ("23:00", [*range(7)]), ("07:00", [*range(7)]), ("20:00", [0])], got)
    many("every so many minutes or hours", ((text, (asked(text, EDGES[0]) or {}).get("every") == n, n) for text, n in [(f"remind me every {w} {u} to drink", n * k) for u, k in (("minutes", 1), ("hours", 60)) for n in range(2, 60) for w in (n, word(n))] + [("remind me every hour to drink", 60), ("remind me every half hour to drink", 30), ("remind me every half an hour to drink", 30), ("remind me every minute to drink", 1)]), 200)

    def next_():
        """following, catch_up and ahead against walking through the days one by one"""
        for now in NOWS:
            days, h, m = sorted(R.sample(range(7), R.randrange(1, 8))), R.choice([0, 1, 2, 3, 9, 23]), R.choice([0, 30, 59]); row = when.row(dict(at=f"{h:02}:{m:02}", days=days), now.timestamp()); row["at"] += R.choice([0, .003, .25]); more = row["at"] % 1
            due = [x for k in range(80) if (now.date() + D * k).weekday() in days and (x := dt.datetime.combine(now.date() + D * k, dt.time(h, m)).timestamp() + more) >= row["at"]]
            yield (row, str(now)), when.ahead(row, 9) == due[:9], [when.ahead(row, 9), due[:9]]
            for late in (0, 1, 3600, 86400 - 1, 86400, 86400 * R.randrange(2, 25) + R.randrange(86400)):
                then = row["at"] + late; want = max(x for x in due if x <= then), min(x for x in due if x > then); yield (row, late), when.catch_up(row, then) == want, (when.catch_up(row, then), want)
    many("what comes back: its next moments, and after days switched off the last one missed", next_(), 400)

    def often():
        for _ in range(600):
            n, at = R.choice([1, 1.5, 7, 45, 60, 90, 1440]), 1.8e9 + R.random() * 1e6; row = dict(at=at, what="x", every=n); late = R.choice([0, 1, 60 * n, R.random() * 1e6]); last, new = when.catch_up(row, at + late)
            yield (row, late), last <= at + late < new and abs(new - last - 60 * n) < 1e-3 and abs((last - at) / (60 * n) - round((last - at) / (60 * n))) < 1e-4 and last >= at, (last - at, new - at)
    many("every so many minutes keeps its beat, however late it is", often(), 600)
    ok("one that rings once does not come back", when.catch_up(dict(at=5.0, what="x"), 99) == (5.0, None) and when.ahead(dict(at=5.0, what="x")) == [5.0])

    summer = []
    for y, mo, d, hours in ((2027, 3, 13, 23), (2027, 11, 6, 25)):              # from the day before to the day of the change
        row = when.row(dict(at="09:00", days="daily"), dt.datetime(y, mo, d, 8).timestamp()); a = when.ahead(row, 3); summer.append([(a[1] - a[0]) / 3600 == hours, (a[2] - a[1]) / 3600 == 24, *(dt.datetime.fromtimestamp(x).hour == 9 for x in a)])
        got = rings("remind me tomorrow at 9 am to call", dt.datetime(y, mo, d, 20))[1]; summer.append([got == dt.datetime(y, mo, d + 1, 9)]); row = when.row(dict(every=60), dt.datetime(y, mo, d, 23, 30).timestamp()); a = when.ahead(row, 6); summer.append([b - c == 3600 for b, c in zip(a[1:], a)])
    ok("the clocks change: nine stays nine, a day has 23 or 25 hours, and every hour stays an hour", all(map(all, summer)), summer)
    row = when.row(dict(at="01:30", days="daily"), dt.datetime(2027, 11, 6, 12).timestamp()); a = when.ahead(row, 3); ok("the hour that comes twice: half past one rings once", [dt.datetime.fromtimestamp(x).day for x in a] == [7, 8, 9], a)
    second = dt.datetime(2027, 11, 7, 1, 10, fold=1).timestamp(); first = second - 3600; half = dt.datetime(2027, 11, 7, 1, 30).timestamp()

    def rung(step, now):
        try: return when.row(step, now)["at"] - half
        except ValueError as e: return str(e)
    got = [rung(step, now) for now in (first, second) for step in (when.asked("remind me at 1 30 am to call", now), dict(at="01:30", on="2027-11-07"), dict(at="01:30"))]
    ok("said in the hour that comes twice, half past one is the next there is: in the second one it is not over", got == [0] * 3 + [3600] * 3, got)
    got = [rung(dict(at="01:30", days=days), second) for days in ("daily", "weekdays", "weekends")]
    ok("set a new repeating alarm in the second hour: today still counts if it is one of its days", got == [3600, 90000, 3600], got)
    ok("and what is over in the second one as well is over", rung(dict(at="01:05", on="2027-11-07"), second) == "that time is already over")
    row = when.row(dict(at="02:30", days="daily"), dt.datetime(2027, 3, 13, 12).timestamp()); a = when.ahead(row, 3); ok("the hour that is left out: half past two still rings on that day, once", [dt.datetime.fromtimestamp(x).day for x in a] == [14, 15, 16] and dt.datetime.fromtimestamp(a[1]).hour == 2, a)
    ok("the hour that is left out does not change the time he hears for every day", when.at_times(row) == "every day at 2:30 AM", when.at_times(row))


def lines():
    now = EDGES[0].timestamp(); at = lambda step: when.row(step, now)

    def written():
        for h in range(24):
            for m in (0, 5, 59):
                want = dt.datetime(2026, 12, 25, h, m).timestamp()
                for t in {f"{h}:{m:02}", f"{h:02}:{m:02}", f"{h:02}:{m:02}:00", f"{h % 12 or 12}:{m:02} {'ap'[h > 11]}m", f"{h % 12 or 12}:{m:02} {'AP'[h > 11]}.M.", f" {h % 12 or 12}:{m:02}{'ap'[h > 11]}m "}: yield t, at(dict(at=t, on="2026-12-25"))["at"] == want, t
    many("a time as a planner writes it", written(), 350)
    good = {("mon",): [0], ("Mon", "friday"): [0, 4], (6, 0, 6): [0, 6], "daily": [*range(7)], "weekdays": [*range(5)], "weekends": [5, 6], "Tuesday": [1], ("sunday", "SAT"): [5, 6]}
    ok("days as a planner writes them", all(at(dict(at="09:00", days=list(k) if isinstance(k, tuple) else k))["days"] == v for k, v in good.items()))

    def refused(step):
        try: return at(step), False
        except ValueError as e: return str(e), True
    bad = [dict(at=x) for x in ("", None, "7", "24:00", "7:60", "007:00", "７h", "7:00 xm", "-1:30", "13", [], {})] + [dict(at="09:00", on=x) for x in ("2027-02-29", "2026-13-01", "31.12.2026", "2026-12-22", "2032-12-25", "soon")] + [dict(at="14:00", on="2026-12-23")] + [dict(every=x) for x in (.5, -5, 86401, float("nan"), float("inf"))] + [dict(at="09:00", days=x) for x in ("never", [9], [-1], ["x"], ["", None])]
    many("a line that makes no sense is refused in words", ((s, refused(s)[1], refused(s)[0]) for s in bad), 25)
    row = at({"at": "18:00", "for": "  x\ud800" + "y" * 300}); ok("what it is for is cut and can be written to a file", row["what"].startswith("xy") and len(row["what"]) <= 120 and row["what"].encode("utf-8"), row)
    ok("only a real true makes it an alarm", [at(dict(at="18:00", alarm=x))["kind"] for x in (True, "true", 1, None)] == ["alarm"] + ["reminder"] * 3)

    def broken(t):
        try: when.sound(t); return False
        except Exception: return True
    ok("a spoiled line of the file is refused", all(map(broken, (dict(what="x"), dict(at=1), dict(at="x", what="y"), dict(at=1, what="x", every=.5), dict(at=1, what="x", every="often"), dict(at=1, what="x", days=[9], clock="09:00"), dict(at=1, what="x", days=[0]), dict(at=1, what="x", rang="x")))))

    def words():
        for now in NOWS:
            for n, far in ((0, ""), (1, " tomorrow"), (2, 0), (6, 0), (7, 1), (40, 1), (400, 1)):
                t = dt.datetime.combine(now.date() + D * n, dt.time(R.randrange(24), R.randrange(60))); far = far if far == "" or n == 1 else f" on {MONTHS[t.month]} {t.day}" + (f", {t.year}" if t.year != now.year else "") if far else f" on {WEEK[t.weekday()]}"
                if there(t) == t: want = f"{t.hour % 12 or 12}:{t.minute:02} {'AP'[t.hour > 11]}M{far}"; got = when.clock(t.timestamp(), True, now.timestamp()); yield str(t), got == want, (got, want)
    many("a time said back, with the day if it is not today", words(), 400)
    tell = lambda **k: when.often(dict(k))
    ok("how often, in words", [tell(days=[*range(7)]), tell(days=[*range(5)]), tell(days=[5, 6]), tell(days=[0]), tell(days=[0, 3]), tell(days=[0, 2, 4]), tell(every=60), tell(every=120), tell(every=1), tell(every=45), tell(every=90), tell()] ==
       ["every day", "every weekday", "every Saturday and Sunday", "every Monday", "every Monday and Thursday", "every Monday, Wednesday and Friday", "every hour", "every 2 hours", "every minute", "every 45 minutes", "every 90 minutes", ""])
    ok("his words turned round", all(when.yours(a) == b for a, b in {"to call my mom": "to call your mom", "I am late": "you are late", "to tell Ana that I'm up": "to tell Ana that you're up", "the myth of mine": "the myth of yours", "to ask what am I": "to ask what are you", "Am I late": "are you late", "at 7 am I leave": "at 7 am you leave", "at six thirty am I leave": "at six thirty am you leave", "time": "time"}.items()))

    def names():
        for h in range(24):
            for m in (0, 5, 30):
                t = dict(at(dict(at=f"{h:02}:{m:02}", on="2026-12-25", alarm=True)), what="laundry"); h12, half = h % 12 or 12, "ap"[h > 11] + "m"; other = "pa"[h > 11] + "m"
                right = [f"{h12} {m:02} {half}", "laundry", half, f"the {h12} {m:02}"] + [f"{h12} {half}", f"{h12} o'clock"] * (not m); wrong = [f"{h12} {m:02} {other}", f"{h12 % 12 + 1} {m:02}", f"{h12} {m + 1:02} {half}", "dishes", "laundry at noon", ""] + [f"{h12} {half}"] * bool(m)
                yield from (((h, m, x), when.called(t, x), x) for x in right); yield from (((h, m, x), not when.called(t, x), "not " + x) for x in wrong)
    many("which one he means by its time or its name", names(), 700)


# his words, the numbers as he says them, and the time of day in minutes for an hour h and minutes m
TONGUES = {
    "de": dict(remind="erinnere mich {} an die Wäsche", wake="weck mich {}", days={"heute": 0, "morgen": 1, "übermorgen": 2}, week="montag dienstag mittwoch donnerstag freitag samstag sonntag", on="am {}", every="jeden {}", daily="jeden tag", work="werktags",
               at=["um {h} uhr {m}", "um {h}:{m:02}"], full=["um {h} uhr"], half=("um halb {n}", 30), quarter=("um viertel vor {n}", 45), past=("um viertel nach {h}", 15), pm="{} nachmittags", am="{} morgens", late="{} abends"),
    "es": dict(remind="recuérdame {} que llame a mamá", wake="despiértame {}", days={"hoy": 0, "mañana": 1, "pasado mañana": 2}, week="lunes martes miércoles jueves viernes sábado domingo", on="el {}", every="todos los {}", daily="todos los días", work="de lunes a viernes",
               at=["a las {h} y {m}", "a las {h}:{m:02}"], full=["a las {h}", "a las {h} en punto"], half=("a las {h} y media", 30), quarter=("a las {n} menos cuarto", 45), past=("a las {h} y cuarto", 15), pm="{} de la tarde", am="{} de la mañana", late="{} de la noche"),
    "fr": dict(remind="rappelle-moi {} de sortir", wake="réveille-moi {}", days={"aujourd'hui": 0, "demain": 1, "après-demain": 2}, week="lundi mardi mercredi jeudi vendredi samedi dimanche", on="{}", every="chaque {}", daily="tous les jours", work="en semaine",
               at=["à {h}h{m:02}", "à {h} heures {m}"], full=["à {h} heures", "à {h}h"], half=("à {h} heures et demie", 30), quarter=("à {n} heures moins le quart", 45), past=("à {h} heures et quart", 15), pm="{} de l'après-midi", am="{} du matin", late="{} du soir"),
    "pt": dict(remind="me lembra {} de sair", wake="me acorda {}", days={"hoje": 0, "amanhã": 1, "depois de amanhã": 2}, week="segunda-feira terça-feira quarta-feira quinta-feira sexta-feira sábado domingo", on="na {}", every="toda {}", daily="todos os dias", work=None,
               at=["às {h}h{m:02}", "às {h} e {m}"], full=["às {h} horas", "às {h}"], half=("às {h} e meia", 30), quarter=("às 15 para as {n}", 45), past=("às {h} e 15", 15), pm="{} da tarde", am="{} da manhã", late="{} da noite"),
    "it": dict(remind="ricordami {} di uscire", wake="svegliami {}", days={"oggi": 0, "domani": 1, "dopodomani": 2}, week="lunedì martedì mercoledì giovedì venerdì sabato domenica", on="{}", every="ogni {}", daily="ogni giorno", work=None,
               at=["alle {h} e {m}", "alle {h}:{m:02}"], full=["alle {h}"], half=("alle {h} e mezza", 30), quarter=("alle {n} meno un quarto", 45), past=("alle {h} e un quarto", 15), pm="{} di pomeriggio", am="{} di mattina", late="{} di sera")}
def tongues():
    def said(code, text, now):
        tongue.code = code
        try: english = tongue.en(text); return english, asked(english, now)
        finally: tongue.code = "en"

    def all_of(code, L):
        for now in NOWS[:40]:
            for _ in range(7):
                h, m = R.choice([0, *range(13, 24)]), R.choice([0, 15, 30, 45, R.randrange(1, 60)]); how = R.randrange(4)
                if how == 0: h = R.randrange(2, 11)                                 # with the half of the day behind it
                if h in (0, 23) and m >= 30: m = 29                                  # "halb eins" is half past twelve, and what is before "null" is no time that it reads
                t = R.choice(L["at"]) if m else R.choice(L["full"]); t = next((x for x, k in (L["half"], L["quarter"], L["past"]) if k == m and R.random() < .8), t)
                n, hour = h + 1, h
                t = t.format(h=h, n=n, m=m)
                if how == 0:
                    part = R.choice([("am", 0)] + [("pm", 12)] * (h < 6) + [("late", 12)] * (h > 6)); t, hour = L[part[0]].format(t), h + part[1]
                want = now.replace(hour=hour, minute=m); want += D * (want <= now); days = None; kind = R.randrange(5)
                if kind == 1: name, k = R.choice(list(L["days"].items())); want = dt.datetime.combine(now.date() + D * k, dt.time(hour, m)); t = f"{name} {t}"
                if kind == 2: k = R.randrange(1, 7); day = now.date() + D * k; want = dt.datetime.combine(day, dt.time(hour, m)); name = L["week"].split()[day.weekday()]; t = f"{L['on'].format(name) if code != 'pt' or day.weekday() < 5 else 'no ' + name} {t}"
                if kind == 3: d = R.randrange(7 if code != "pt" else 5); days = [d]; t = f"{L['every'].format(L['week'].split()[d])} {t}"
                if kind == 4: days = [*range(7)]; t = f"{L['daily']} {t}"
                alarm = R.random() < .5; text = L["wake" if alarm else "remind"].format(t); english, step = said(code, text, now)
                if want <= now or small(english, now): yield (text, str(now)), step is None, (english, step); continue
                yield (text, str(now)), step and step["at"] == f"{hour:02}:{m:02}" and step.get("days") == days and (days or step["on"] == want.date().isoformat()) and bool(step.get("alarm")) == alarm, (english, step)
    for code, L in TONGUES.items():
        many(f"{tongue.ALL[code]['english']}: the same days and minutes", all_of(code, L), 200)
        early = dict(de="um {}", es="a las {}", fr="à {}", pt="às {}", it="alle {}")[code]
        now = EDGES[0].replace(hour=17, minute=30)
        got = [said(code, L["wake"].format(early.format(t)), now)[1] for t in ("07:00", "07:15")]
        ok(f"{code}: 07:00 and 07:15 are in the morning even just before seven in the evening", [(s["at"], s["on"]) for s in got if s] == [("07:00", "2026-12-24"), ("07:15", "2026-12-24")], got)
        tongue.code = code
        clock = when.clock(now.replace(hour=2, minute=30).timestamp(), False, now.timestamp())
        tongue.code = "en"
        ok(f"{code}: the hour of 02:30 stays clear when he says it back", (said(code, L["wake"].format(f"{list(L['days'])[1]} {early.format(clock)}"), now)[1] or {}).get("at") == "02:30", clock)
        late, early = EDGES[0].replace(hour=22), EDGES[0]; t = lambda h: L["full"][0].format(h=h); tomorrow = list(L["days"])[1]
        ok(f"{tongue.ALL[code]['english']}: to wake up at 5 to 11 is the morning, and tomorrow at 3 is a question", all((said(code, L["wake"].format(t(h)), late)[1] or {}).get("at") == f"{h:02}:00" for h in range(5, 12)) and said(code, L["wake"].format(f"{tomorrow} {t(3)}"), early)[1] is None and said(code, L["wake"].format(f"{tomorrow} {t(4)}"), early)[1]["at"] == "04:00",
           [said(code, L["wake"].format(t(h)), late) for h in range(5, 12)])


def answers():
    def spans():
        for n in range(1, 60):
            for w in (n, word(n)):
                u = "minute" + "s" * (n > 1)
                for text in (f"snooze for {w} {u}", f"snooze {w} {u}", f"{w} more {u}", f"remind me again in {w} {u}", f"okay, {w} {u}", f"give me {w} {u} please"): yield text, when.answer(text) == 60 * n, when.answer(text)
        for n in range(1, 24): yield n, when.answer(f"snooze for {n} hours") == 3600 * n, when.answer(f"snooze for {n} hours")
    many("snooze for so long", spans(), 600)
    ok("too short, too long or no number is no snooze", [when.answer(x) for x in ("snooze for 30 seconds", "snooze for 25 hours", "snooze for zero minutes", "snooze for some minutes", "ten", "minutes", "9" * 500, " ", "\ud800")] == [None] * 9)


for part in (tongues,) if sys.argv[1:] == ["tongues"] else (once, bare, nothing, again, lines, answers): part()
print(f"{count[0]} of {count[1]}")
sys.exit(count[0] != count[1])
