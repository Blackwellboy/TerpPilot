"""Schedules and the clock: when something planned is due next, what is done and what was missed, and what Windows' own scheduler is told.

The right answers come from the calendar and from New York's rules for summer time, worked out in here, never from src/habits.py or src/when.py. Proved over many
moments made up from a fixed seed: the hour that is left out and the one that comes twice, ends of months and February 29, a PC that slept through several times,
several at the same minute, a clock that was set back, another time zone. Then the tasks that start TerpPilot while it is closed, against a made-up scheduler.
The clock is made up too: nothing waits, nothing is opened, no request is run and Windows' real scheduler is not touched.

    python lab/scheduledeep_test.py
"""
from here import LAB, ROOT, SCRATCH
import contextlib, ctypes, datetime as dt, json, os, random, subprocess, sys, tempfile, threading, time, types
import xml.etree.ElementTree as ET
from pathlib import Path
if os.environ.get("TZ") != "EST5EDT":           # New York's rules: an hour is lost on the second Sunday of March, and one comes twice on the first Sunday of November
    sys.exit(subprocess.run([sys.executable, os.path.abspath(__file__), *sys.argv[1:]], env=dict(os.environ, TZ="EST5EDT")).returncode)
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import habits, late, pc, scheduler, undo
from pc import Trouble

R, count, D, M = random.Random(20261225), [0, 0], dt.timedelta(1), dt.timedelta(minutes=1)
ALL, WORK, EPOCH = [*range(7)], [*range(5)], dt.datetime(1970, 1, 1)
NS = "{http://schemas.microsoft.com/windows/2004/02/mit/task}"


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1; print("PASS" if good else "FAIL", f"{name:92}", note if note != "" and not good else "", flush=True)


def many(name, tries, least=100):
    """tries gives (what was tried, whether it went right, what came out). One line for all of them, with the first that failed."""
    n, bad = 0, []
    for what, good, got in tries:
        n += 1
        if not good: bad.append((what, got))
    ok(f"{name} ({n})", n >= least and not bad, f"{len(bad)} wrong, first {bad[:1]}" if bad else f"only {n} tried")


def refused(do):
    try: do()
    except (Trouble, habits.No) as e: return str(e)


# ---- New York, worked out by hand --------------------------------------------
def sunday(year, month, nth):
    first = dt.datetime(year, month, 1, 2)
    return first + D * ((6 - first.weekday()) % 7 + 7 * (nth - 1))


def T(*wall, west=5):
    """This time on the wall, in seconds. One that is left out counts on from before the change, so it is an hour later on the wall; of one that comes twice it is the first."""
    t = wall[0] if isinstance(wall[0], dt.datetime) else dt.datetime(*wall)
    summer = sunday(t.year, 3, 2) + 60 * M <= t < sunday(t.year, 11, 1)
    return (t - EPOCH).total_seconds() + 3600 * (west - summer)


def days_on(start, clock, days, n):
    """The next n moments of it from the day of start on, day by day in the calendar."""
    h, m = map(int, clock.split(":")); out, d = [], start.replace(hour=h, minute=m, second=0, microsecond=0)
    while len(out) < n:
        if d.weekday() in days: out.append(T(d))
        d += D
    return out


# ---- a clock and a program without the rest ---------------------------------
class Clock:
    """The only time there is. Waiting moves it, and takes none."""
    now = 0.0
    def time(self): return self.now
    def monotonic(self): return self.now
    def sleep(self, s): self.now += s
    def __getattr__(self, name): return getattr(time, name)


class Today(dt.date):
    @classmethod
    def today(cls): return cls(*time.localtime(clock.now)[:3])


clock = Clock(); habits.time = late.time = scheduler.time = pc.time = clock
habits.dt = types.SimpleNamespace(datetime=dt.datetime, timedelta=dt.timedelta, time=dt.time, date=Today, timezone=dt.timezone)
class AtOnce:
    """What would run beside the rest runs right here."""
    def __init__(self, target, args=(), **_): self.do = lambda: target(*args)
    def start(self): self.do()
habits.threading = types.SimpleNamespace(Thread=AtOnce, Lock=threading.Lock, RLock=threading.RLock)


class Host:
    said, order, yes = "schedule that every day at nine", "", True
    def __init__(self): self.asked, self.logs, self.pushed = [], [], []
    def push(self, **m): self.pushed.append(m)
    def log(self, *_, **m): self.logs.append(m)
    def approve(self, what, item): self.asked.append((what, item)); return self.yes


class Starter:
    """Windows' list, as a dict."""
    def __init__(self): self.rows, self.puts, self.keeps = {}, [], True
    def list(self): return dict(self.rows)
    def put(self, id, text): self.puts.append(id); self.rows.update({id: text} if self.keeps else {})
    def drop(self, id): self.rows.pop(id, None)


BOX = tempfile.TemporaryDirectory(prefix="scheduledeep-"); BOXES = iter(range(9999))


def plan(now, *rows, file=True):
    """The habits with these schedules at this moment, without their thread. ran: (request, for when, at what time)."""
    clock.now = now; h = habits.Habits.__new__(habits.Habits); h.host, h.path = Host(), Path(BOX.name) / str(next(BOXES)) / "habits.json"
    h.state = dict(routines={}, course={}, watchers=[], schedules=[dict(x, id=n) for n, x in enumerate(rows, 1)], missed=[], late=[], next=len(rows) + 1)
    h.lock, h.clock, h.names, h.live, h.going, h.slow, h.timers, h.woken, h.starter = threading.RLock(), threading.Lock(), {}, {}, {}, set(), None, None, Starter()
    h.unread = False; h.since = h.seen = now; h.dark, h.zone, h.wake, h.rung, h.bell, h.touched, h.returned = (0, 0), late.zone(), None, None, None, False, {}
    h.ran, h.behind = [], []; h.show = lambda: None; h.hand_in = lambda ask, window, x, at: (h.ran.append((ask, at, clock.now)), h.going.clear())
    h.late = types.SimpleNamespace(rows=[], add=h.behind.extend, drop=lambda r: None)
    if not file: h.jot = lambda: None
    return h


def goes(h, to, step=30):
    """The thread comes by every half minute and when something is due, until then."""
    while clock.now < to:
        clock.now = min([to, clock.now + step] + [x["next"] for x in h.state["schedules"] if x["next"] > clock.now]); h.due()


def sleeps(h, to): clock.now = to; h.due()
def nexts(h): return [x["next"] for x in h.state["schedules"]]
def on(t): return str(dt.datetime.fromtimestamp(t))


following = habits.Habits.following
EDGES = [dt.datetime(*x) for x in ((2026, 12, 31, 23, 59), (2027, 1, 1), (2027, 2, 28, 22, 30), (2028, 2, 28, 23, 45), (2028, 2, 29), (2028, 2, 29, 12), (2027, 4, 30, 23), (2027, 1, 31, 8), (2027, 3, 13, 20), (2027, 3, 14), (2027, 3, 14, 1, 59),
                                   (2027, 3, 14, 3), (2027, 3, 14, 3, 30), (2027, 3, 14, 4), (2027, 11, 6, 21), (2027, 11, 7), (2027, 11, 7, 0, 59), (2027, 11, 7, 1, 30), (2027, 11, 7, 2), (2027, 3, 7, 2, 30), (2027, 10, 31, 1, 30))]
MOMENTS = [T(x) for x in EDGES] + [T(2027, 11, 7, 1, m) + 3600 for m in (0, 29, 30, 31, 59)] + [T(dt.datetime(2026, 1, 1) + M * R.randrange(6 * 525600)) for _ in range(120)]
CLOCKS = ["00:00", "00:01", "01:00", "01:30", "02:00", "02:30", "02:59", "03:00", "09:00", "23:59"]


def next_():
    ok("New York's clock here is the one of this PC", all(dt.datetime.fromtimestamp(T(x)) == x for x in EDGES) and on(T(2027, 3, 14, 2, 30))[11:16] == "03:30" and on(T(2027, 11, 7, 1, 30) + 3600)[11:16] == "01:30", [on(T(x)) for x in EDGES])

    def daily():
        for now in MOMENTS:
            for at in CLOCKS:
                for days in (None, ALL, WORK, [5, 6], [R.randrange(7)], sorted(R.sample(ALL, 3))):
                    here = dt.datetime.fromtimestamp(now); want = next(x for x in days_on(here, at, days or ALL, 3) if x > now); got = following(dict(at=at, **(dict(days=days) if days else {})), now)
                    yield (on(now), at, days), got == want, (got and on(got), on(want))
    many("the next time on its days, whatever the moment", daily(), 5000)

    def chain():
        for at in CLOCKS:
            for start in ((2027, 3, 10), (2027, 11, 3), (2028, 2, 26), (2026, 12, 28), (2027, 6, 28)):
                t, got = T(*start) - 1, []
                for _ in range(12): t = following(dict(at=at, days=ALL), t); got.append(t)
                want = days_on(dt.datetime(*start), at, ALL, 12); yield (at, start), got == want, list(map(on, got))
    many("day after day over a change of the clocks, the end of a month and of a year: each day once", chain(), 50)

    def every():
        for _ in range(3000):
            n, first = R.choice([1, 1.5, 7, 30, 45, 60, 240, 1440, 86400]), T(2027, 3, 1) + R.randrange(9 * 10 ** 6); gone = R.choice([0, 1, 60 * n - 1, 60 * n, 60 * n + 1, R.randrange(10 ** 7)]); got = following(dict(next=first, every=n), first + gone)
            yield (n, gone), first + gone < got <= first + gone + 60 * n and (got - first) % (60 * n) == 0, got - first
    many("every so many minutes: the next one after now, and still in step with the first", every(), 3000)
    ok("  the clock was set back meanwhile: still one step on, and never backwards", following(dict(next=5000, every=10), 100) == 5600)


def asked():
    """What the planner writes down, all the way into the list."""
    do = lambda h, **step: h.serve(dict(do="habit", act="schedule", request="open my calendar", **step)); now = T(2026, 12, 25, 9)
    def one(now, **step):
        h = plan(now); note = do(h, **step); return h, h.state["schedules"][0], note

    def good():
        for step, want, days, text in ((dict(at="09:00", days="weekdays"), (2026, 12, 28, 9), WORK, "weekdays at 9:00 AM"), (dict(at="9:01", days="daily"), (2026, 12, 25, 9, 1), ALL, "every day at 9:01 AM"), (dict(at="00:00", days="weekends"), (2026, 12, 26), [5, 6], "weekends at 12:00 AM"),
                                       (dict(at="12:00", days=["Thursday", "mon", "MON"]), (2026, 12, 28, 12), [0, 3], "Mon, Thu at 12:00 PM"), (dict(at="09:00", days="friday"), (2027, 1, 1, 9), [4], "Fri at 9:00 AM"), (dict(at="09:00"), (2026, 12, 26, 9), None, "tomorrow at 9:00 AM"),
                                       (dict(at="23:59"), (2026, 12, 25, 23, 59), None, "today at 11:59 PM"), (dict(at="08:00", on="2027-02-28"), (2027, 2, 28, 8), None, "Sunday, February 28 at 8:00 AM"), (dict(at="08:00", on="2028-02-29"), (2028, 2, 29, 8), None, "Tuesday, February 29 at 8:00 AM"),
                                       (dict(at="02:30", on="2027-03-14"), (2027, 3, 14, 3, 30), None, "Sunday, March 14 at 3:30 AM"), (dict(at="10:00", on="2027-01-31"), (2027, 1, 31, 10), None, "Sunday, January 31 at 10:00 AM")):
            h, x, note = one(now, **step); yield step, x["next"] == T(*want) and x.get("days") == days and f"Scheduled {text}, while this app is open." == note, (on(x["next"]), note)
        for step, more, text in (({"in": 20}, 1200, "today at 9:20 AM"), ({"in": .5}, 30, "today at 9:00 AM"), ({"in": 900}, 54000, "tomorrow at 12:00 AM"), (dict(every=30), 1800, "every 30 minutes"), (dict(every="90"), 5400, "every 90 minutes"), ({"in": 86400}, 86400 * 60, "Tuesday, February 23 at 9:00 AM")):
            h, x, note = one(now, **step); yield step, x["next"] == now + more and ("every" in x) == ("every" in step) and "at" not in x and f"Scheduled {text}, while" in note, (on(x["next"]), note)
    many("what he asks for: its first time, its days, and the words for it", good(), 17)

    def bad():
        for step in (dict(at="24:00"), dict(at="9"), dict(at="09:60"), dict(at="-1:00"), dict(at=""), dict(at="09:00:01"), dict(at="9 Uhr"), {}, dict(at="09:00", days="now and then"), dict(at="09:00", days=["x"]), dict(at="09:00", on="2027-02-29"), dict(at="09:00", on="2027-04-31"), dict(at="09:00", on="soon"),
                     dict(at="09:00", on="2027-13-01"), dict(at="09:00", on="2026-12-25"), dict(at="23:59", on="2026-12-24"), {"in": 0}, {"in": -5}, {"in": 86401}, dict(every=.5), dict(every=-1), dict(every=86401), dict(every="nan"), {"in": "nan"}, {"in": "inf"}):
            h = plan(now); why = refused(lambda: do(h, **step)); yield step, why and not h.state["schedules"], (why, h.state["schedules"])
    many("no such time, no such date, over already, too often or too far: said, and nothing is planned", bad(), 25)
    h, x, note = one(now, at="09:00:00")
    ok("zero seconds are the same minute, even when it is tomorrow", x["at"] == "09:00" and x["next"] == T(2026, 12, 26, 9) and note == "Scheduled tomorrow at 9:00 AM, while this app is open.", (x, note))
    h = plan(now); do(h, at="09:00", days="daily"); again = refused(lambda: do(h, at="9:00", days=["sun", "mon", "tue", "wed", "thu", "fri", "sat"])); do(h, at="09:01", days="daily"); do(h, at="09:00", days="weekdays")
    ok("the same one twice is refused, another minute or other days are not", again and len(h.state["schedules"]) == 3, (again, h.state)); ok("  each has a number of its own", len({x["id"] for x in h.state["schedules"]}) == 3)
    h = plan(now); h.host.said = "what a nice day"; ok("he did not ask for it: nothing is planned", refused(lambda: do(h, at="10:00")) and not h.state["schedules"])

    def left_out():
        """Said the day before the clocks go forward, on the day itself, and long after."""
        for at, text, first in (("02:30", "2:30 AM", (2027, 3, 14, 3, 30)), ("02:00", "2:00 AM", (2027, 3, 14, 3)), ("03:30", "3:30 AM", (2027, 3, 14, 3, 30)), ("01:59", "1:59 AM", (2027, 3, 14, 1, 59)), ("03:00", "3:00 AM", (2027, 3, 14, 3))):
            for days, name in (("daily", "every day"), (["sun"], "Sun"), ("weekends", "weekends")):
                h, x, note = one(T(2027, 3, 13, 23), at=at, days=days); yield (at, days), x["next"] == T(*first) and note == f"Scheduled {name} at {text}, while this app is open.", (on(x["next"]), note)
                late = habits.Habits.when(dict(x, next=following(x, x["next"]))); yield (at, days, "the time after"), f"Scheduled {late}, while this app is open." == note, late
    many("the hour that is left out: the first one is later, and what he hears is the time he said", left_out(), 30)
    h = plan(T(2027, 3, 13, 23)); do(h, at="02:30", days="daily"); again = refused(lambda: do(h, at="02:30", days="daily")); other = refused(lambda: do(h, at="03:30", days="daily"))
    ok("  so half past three is not the same as half past two, and half past two twice is", again and not other and [x["at"] for x in h.state["schedules"]] == ["02:30", "03:30"], (again, other, h.state["schedules"]))
    was, habits.tongue.code = habits.tongue.code, "de"; got = [habits.Habits.when(dict(at=at, days=ALL, next=T(2027, 3, 14, 3, 30))) for at in ("02:30", "03:30")]; habits.tongue.code = was; ok("  also with a clock that counts to 24", got == ["every day at 2:30", "every day at 3:30"], got)
    odd = [habits.Habits.when(dict(x, next=T(2027, 3, 14, 3, 30))) for x in (dict(days=ALL), dict(days=ALL, at="x"), dict(days=ALL, at=None))]; ok("  a line of the file without a time that can be read is still shown", odd == ["every day at 3:30 AM"] * 3, odd)

    h = plan(T(2027, 11, 6, 12))
    ok("a Sunday is not the first Monday", refused(lambda: do(h, at="01:30", days=["mon"], on="2027-11-07")) and not nexts(h))

    def twice():
        """Said in the hour that comes twice. Only at the second half past one is it over for that day."""
        half, after = T(2027, 11, 7, 1, 30), T(2027, 11, 8, 1, 30); first, second = T(2027, 11, 7, 1, 10), T(2027, 11, 7, 1, 10) + 3600
        for now, step, want in ((first, dict(days="daily"), half), (first, dict(days=["sun"]), half), (first, {}, half), (first, dict(on="2027-11-07"), half), (second, dict(days="daily"), half + 3600), (second, dict(days=["sun"]), half + 3600), (second, dict(days="weekends"), half + 3600), (second, {}, half + 3600),
                                (second, dict(on="2027-11-07"), half + 3600), (second, dict(days="weekdays"), after), (second, dict(days=["mon"]), after), (second, dict(on="2027-11-08"), after), (second + 1200, dict(days="daily"), after), (second + 1260, dict(days="daily"), after), (second + 1260, {}, after),
                                (second + 1260, dict(days=["sun"]), T(2027, 11, 14, 1, 30)), (first + 1260, dict(days="daily"), half + 3600), (T(2027, 11, 7, 2, 10), dict(days="daily"), after), (T(2027, 11, 6, 12), dict(days="daily"), half), (T(2027, 11, 6, 1, 40), dict(days="daily"), half)):
            h = plan(now); why = refused(lambda: do(h, at="01:30", **step)); yield (on(now), now - first, step), nexts(h) == [want], why or on(nexts(h)[0])
        for at, want in (("01:05", T(2027, 11, 8, 1, 5)), ("00:30", T(2027, 11, 8, 0, 30)), ("01:10", T(2027, 11, 8, 1, 10)), ("02:00", T(2027, 11, 7, 2)), ("09:00", T(2027, 11, 7, 9))): h, x, _ = one(second, at=at, days="daily"); yield (at, "second hour"), x["next"] == want, on(x["next"])
        for now, step in ((second + 1260, dict(at="01:30", on="2027-11-07")), (second, dict(at="01:05", on="2027-11-07")), (T(2027, 3, 14, 3, 40), dict(at="02:30", on="2027-03-14"))): h = plan(now); why = refused(lambda: do(h, **step)); yield (on(now), step), why == "that time is already over" and not h.state["schedules"], why
    many("the hour that comes twice: in the second one, half past one is still ahead", twice(), 28)
    for said, step, left in (("every day", dict(days="daily"), [T(2027, 11, 8, 1, 30)]), ("once", {}, [])):
        h = one(T(2027, 11, 7, 1, 10) + 3600, at="01:30", **step)[0]; h.save(); h.zone = None; h.moved(); kept = nexts(h); goes(h, T(2027, 11, 7, 12), 600)
        ok(f"  {said}: started again before it is due, it stays at the second one, and is done once that day", kept == [T(2027, 11, 7, 1, 30) + 3600] and [r[1] for r in h.ran] == kept and nexts(h) == left and not h.behind, (list(map(on, kept)), h.ran, nexts(h)))


def runs():
    """Awake all the time, or asleep, closed and behind."""
    daily = lambda at, days=ALL, **more: dict(request="send the report", at=at, days=days, **more)
    def awake():
        for at in CLOCKS:
            for start in ((2027, 3, 12, 12), (2027, 11, 5, 12), (2028, 2, 27, 12), (2026, 12, 30, 12)):
                for days in (ALL, WORK, [6]):
                    now, x = T(*start), daily(at, days); want = [t for t in days_on(dt.datetime(*start), at, days, 6) if now < t <= now + 5 * 86400]; x["next"] = days_on(dt.datetime(*start) + D, at, days, 1)[0] if at < "12:00" else next(t for t in days_on(dt.datetime(*start), at, days, 2) if t > now)
                    h = plan(now, x, file=False); goes(h, now + 5 * 86400, 7200); yield (at, start, days), [r[1] for r in h.ran] == want and all(0 <= r[2] - r[1] < 1 for r in h.ran) and not h.behind, ([on(r[1]) for r in h.ran], list(map(on, want)))
    many("awake for five days over each kind of edge: once on each of its days, at its minute", awake(), 100)

    def asleep():
        for _ in range(500):
            at, days, first = R.choice(CLOCKS), sorted(R.sample(ALL, R.randrange(1, 8))), dt.datetime(2027, R.choice([2, 3, 10, 11, 12]), R.randrange(1, 28), 12); due = days_on(first + D, at, days, 60)
            now = R.choice([R.choice(due[:30]) + R.choice([0, 1, 59, 60, 61, 90, 3600]), T(first) + 86400 * R.randrange(1, 40) + R.randrange(86400)])
            if now < due[0]: continue
            h = plan(T(first), daily(at, days, next=due[0]), file=False); sleeps(h, now); last, new = max(t for t in due if t <= now), min(t for t in due if t > now)
            right = [r[1] for r in h.ran] == [last] and not h.behind if now - last <= 60 else not h.ran and [(b["at"], b["why"]) for b in h.behind] == [(last, "asleep")]
            yield (at, days, on(due[0]), on(now)), right and nexts(h) == [new], (h.ran, [(on(b["at"]), b["why"]) for b in h.behind], list(map(on, nexts(h))))
    many("slept through one or through weeks of them: only the last one counts, once, and then the next", asleep(), 300)

    def often():
        for _ in range(400):
            n, first, gone = R.choice([1, 5, 45, 240, 241, 480, 1440]), T(2027, 3, 13, R.randrange(24)), R.choice([0, 30, 60, 61, 7200, R.randrange(10 ** 6)]); h = plan(first - 60, dict(request="check the build", every=n, next=first), file=False); sleeps(h, first + gone)
            last = first + gone // (60 * n) * 60 * n; soon = first + gone - last <= 60; yield (n, gone), len(h.ran) == soon and len(h.behind) == (not soon and n > 240) and nexts(h) == [last + 60 * n], (h.ran, len(h.behind), nexts(h)[0] - first)
    many("every so many minutes: a missed one is not made up for up to four hours, longer ones are asked", often(), 400)

    now = T(2027, 1, 31, 9); once = lambda ask, t: dict(request=ask, next=t); h = plan(now - 9, once("send b", now), once("send a", now), once("send c", now - 1), once("send later", now + 60)); goes(h, now + 1)
    ok("several at the same minute: each once, in the order in which they were planned", [r[0] for r in h.ran] == ["send c", "send b", "send a"] and [x["request"] for x in h.state["schedules"]] == ["send later"], h.ran)
    goes(h, now + 100); ok("  and the next one a minute later", [r[0] for r in h.ran][3:] == ["send later"] and not h.state["schedules"], h.ran)
    h = plan(now, daily("09:00", next=now), once("send b", now), daily("09:00", WORK, next=T(2027, 2, 1, 9))); kept = []; hand = h.hand_in; h.hand_in = lambda *a: (kept.append(json.loads(h.path.read_text("utf-8"))["schedules"]), hand(*a)); h.due()
    ok("it is in the file that it was done before it is done: a crash never runs it twice", len(kept) == 2 and [x["next"] for x in kept[0]] == [T(2027, 2, 1, 9)] * 2 and [x["wall"] for x in kept[0]] == ["2027-02-01T09:00:00"] * 2, kept)
    h = plan(now); h.state["schedules"] = [dict(once("send it", now - 7200), id=1)]; h.due(); ok("due before this program was started: it was closed", [b["why"] for b in h.behind] == ["closed"] and not h.state["schedules"] and h.state["late"][0]["at"] == now - 7200, h.behind)
    h = plan(now - 100, once("send it", now)); h.seen = clock.now = now + 61; h.due(); ok("awake, but over a minute behind: neither closed nor asleep", [b["why"] for b in h.behind] == ["behind"], h.behind)
    h = plan(now - 100, once("send a", now), daily("09:30", next=now + 1800), once("send b", now + 9000)); sleeps(h, now + 4000); ok("asleep over two of three: both in their order, the third stays", [b["ask"] for b in h.behind] == ["send a", "send the report"] and nexts(h) == [now + 86400 + 1800, now + 9000], h.behind)
    h = plan(now, daily("09:00", next=now)); h.going[1] = [0, False]; h.due(); ok("the last one is still on its way: not a second time, but counted, and it goes on tomorrow", not h.ran and h.going[1][0] == 1 and nexts(h) == [now + 86400], (h.ran, h.going))


def back():
    """The clock is set back, or he is somewhere else."""
    def again():
        for hours in (.01, 1, 5, 23, 49):
            now = T(2027, 6, 15, 9); x = dict(request="send the report", at="09:00", days=ALL, next=now); h = plan(now - 60, x, dict(request="send b", next=now), dict(request="check c", every=60, next=now), file=False); goes(h, now + 1); clock.now -= 3600 * hours; h.due(); goes(h, now + 2, 900)
            yield hours, [r[0] for r in h.ran] == ["send the report", "send b", "check c"] and nexts(h) == [now + 86400, now + 3600], (h.ran, nexts(h))
            goes(h, now + 86401, 1800); yield (hours, "a day on"), [r[0] for r in h.ran].count("send the report") == 2 and h.ran[-1][0] == "check c" and len(h.ran) == 28, len(h.ran)
    many("the clock is set back after they were done: none of them a second time, and then on as before", again(), 10)
    now = T(2027, 11, 7, 1, 30); h = plan(now - 60, dict(request="send it", at="01:30", days=ALL, next=now), file=False); goes(h, now + 7200); ok("the half past one that comes twice: once, and the next day at half past one", len(h.ran) == 1 and nexts(h) == [T(2027, 11, 8, 1, 30)], (h.ran, nexts(h)))
    now = T(2027, 3, 14, 1); h = plan(now, dict(request="send it", at="02:30", days=ALL, next=following(dict(at="02:30", days=ALL), now)), file=False); goes(h, now + 86400 * 2); ok("a time that is left out: an hour later that night, and as always the night after", [on(r[1])[8:16] for r in h.ran] == ["14 03:30", "15 02:30"], h.ran)

    crt, was, turn = ctypes.CDLL("ucrtbase"), late.zone, late.follow_zone; bias = getattr(crt, "__dstbias"); bias.restype = ctypes.POINTER(ctypes.c_long); at = ["EST5EDT"]
    def follow(): crt._putenv(f"TZ={at[0]}".encode()); turn(); bias()[0] = -3600           # as in latecare_test.py
    late.zone, late.follow_zone = lambda: (at[0], 0, False), follow
    try:
        def trips():
            for month, day in ((1, 31), (3, 13), (6, 30), (11, 6), (12, 31)):
                for to, west in (("PST8PDT", 8), ("EST5EDT", 5), ("CST6CDT", 6)):
                    at[0] = "EST5EDT"; follow(); now = T(2027, month, day, 12); d = dt.datetime(2027, month, day, 9) + D; h = plan(now, dict(request="a", at="09:00", days=ALL, next=T(d)), dict(request="b", at="09:00", next=T(d + 40 * D)), dict(request="c", next=now + 1200)); h.save()
                    at[0] = to; h.moved(); yield (month, day, to), nexts(h) == [T(d, west=west), T(d + 40 * D, west=west), now + 1200] and [x["next"] for x in json.loads(h.path.read_text("utf-8"))["schedules"]] == nexts(h) and h.since == (now if west == 5 else 0), (list(map(on, nexts(h))), h.since)
                    at[0] = "EST5EDT"; h.moved(); yield (month, day, to, "home"), nexts(h) == [T(d), T(d + 40 * D), now + 1200], list(map(on, nexts(h)))
        many("another time zone: nine is nine o'clock there, in twenty minutes is in twenty minutes, and home again", trips(), 30)
    finally: at[0] = "EST5EDT"; follow(); late.zone, late.follow_zone = was, turn


def undone():
    """Taken off, and put back by "undo that"."""
    now, said, was = T(2027, 1, 30, 12), [], undo.note; habits.undo.note = lambda host, kind, text, back, *a, **k: said.append(back)
    try:
        h = plan(now, dict(request="send a", at="09:00", days=ALL, next=T(2027, 1, 31, 9)), dict(request="send b", next=now + 60), dict(request="check c", every=60, next=now + 60)); gone = h.take("schedules", list(h.state["schedules"]), True); h.note("schedules", gone, False)
        ok("taken off: nothing is due any more", len(gone) == 3 and (goes(h, now + 86400 * 2 + 5, 3600), h.ran, h.behind)[1:] == ([], [])); said[-1]()
        ok("put back two days later: the next times to come, and what is over stays off", [(x["request"], x["next"]) for x in h.state["schedules"]] == [("send a", T(2027, 2, 2, 9)), ("check c", now + 86400 * 2 + 60)], h.state["schedules"]); h.due(); ok("  and nothing is made up for", not h.ran and not h.behind)
        h = plan(now, dict(request="send b", next=now + 60)); h.note("schedules", h.take("schedules", h.state["schedules"], True), False); clock.now += 61
        try: said[-1](); left = ""
        except undo.Left as e: left = str(e)
        ok("one that was only once and is over: he hears so, and it stays off", "time is over" in left and not h.state["schedules"], left)
    finally: habits.undo.note = was


def windows():
    """What starts this program while it is closed."""
    def read(text):
        root = ET.fromstring(text); day = root.find(f".//{NS}DaysOfWeek"); return root, dt.datetime.fromisoformat(root.find(f".//{NS}StartBoundary").text), None if day is None else sorted(scheduler.DAYS.index(x.tag.removeprefix(NS)) for x in day)
    def tasks():
        for at in CLOCKS + ["00:02", "00:03", "12:00"]:
            for days in (ALL, WORK, [0], [6], [5, 6], sorted(R.sample(ALL, 3)), None):
                now = T(2027, 5, 31, 12); first = next(t for t in days_on(dt.datetime(2027, 5, 31), at, days or ALL, 3) if t > now); h = plan(now, dict(request="send it", at=at, next=first, wakes=True, **(dict(days=days) if days else {})), dict(request="other", next=now + 60)); h.wakers()
                if list(h.starter.rows) != ["1"]: yield (at, days), False, h.starter.rows; continue
                root, start, on_ = read(h.starter.rows["1"]); its = [start + D * n for n in range(15) if on_ is None and n == 0 or on_ and (start + D * n).weekday() in on_]
                want = [dt.datetime.fromtimestamp(t) - 2 * M for t in (days_on(dt.datetime.fromtimestamp(first), at, days, len(its)) if days else [first])]
                yield (at, days), its == want and root.find(f".//{NS}StartWhenAvailable").text == "false" and root.find(f".//{NS}Arguments").text.endswith("wake"), (its[:3], want[:3])
    many("Windows starts it two minutes before each of its times, also around midnight and on the right days", tasks(), 91)

    # The weekly clock label is fixed, but a single wake must represent an exact instant.
    for due in (T(2027, 3, 14, 3), T(2027, 3, 14, 3, 1), T(2027, 11, 7, 1, 1) + 3600, T(2027, 11, 7, 1, 30) + 3600):
        h = plan(due - 900, dict(request="check the calendar", next=due, wakes=True))
        h.wakers()
        _, start, on_ = read(h.starter.rows["1"])
        ok(f"one wake two elapsed minutes before {due}", on_ is None and start.timestamp() == due - 120, start)

    def change():
        """Asked for around the night on which the clocks go forward. host.said is his request twice and what he said before, as the program has it."""
        for now in (T(2027, 3, 13, 12), T(2027, 3, 14, 1), T(2027, 3, 14, 12), T(2027, 11, 6, 12), T(2027, 11, 7, 1, 10) + 3600):
            for at in ("02:30", "02:00", "02:01", "03:00", "03:01", "03:30", "01:30", "00:01"):
                for days in ("daily", ["sun"], "weekdays"):
                    h = plan(now); text = f"open my calendar {days if days == 'daily' else 'every week'} at {at}, even when you are closed"; h.host.said, h.host.order = f"{text} {text} set the volume to 40", text
                    note = h.serve(dict(do="habit", act="schedule", request="open my calendar", at=at, days=days)); x = h.state["schedules"][0]; _, start, on_ = read(h.starter.rows["1"])
                    later = [following(x, x["next"])]; [later.append(following(x, later[-1])) for _ in range(6)]; want = [dt.datetime.fromtimestamp(t) - 2 * M for t in later if dt.datetime.fromtimestamp(t).strftime("%H:%M") == at]
                    yield (on(now), at, days), len(want) >= 6 and all(t.time() == start.time() and t.weekday() in on_ and t > start for t in want) and len(on_) == len(x["days"]), (str(start), on_, list(map(str, want[:2])))
                    gone = dt.datetime.fromtimestamp(x["next"]) - 2 * M; yield (on(now), at, days, "the first"), gone - start == 60 * M * (gone.date() == dt.date(2027, 3, 14) and at in ("02:30", "02:00", "02:01")), (str(start), str(gone))
                    row = h.starter.rows["1"]; h.woken = None; clock.now = x["next"]; h.due(); h.wakers(); yield (on(now), at, days, "after it was done"), h.starter.rows == {"1": row} and h.starter.puts == ["1"] and f" at {habits.clock(later[0], False)}, also when I am closed. Windows" in note, (h.starter.puts, note)
    many("the clocks change on the first day: Windows starts it by the time he said on all the days after", change(), 360)
    now = T(2027, 5, 31, 12); daily = lambda **k: dict(request="send it", at="09:00", days=ALL, next=T(2027, 6, 1, 9), **k); h = plan(now, daily(wakes=True), daily(), daily(wakes=True)); h.starter.rows = {"1": "his", "77": "left over"}; h.wakers()
    ok("one that is there stays as he left it, one left over goes, a new one comes", h.starter.rows["1"] == "his" and set(h.starter.rows) == {"1", "3"} and h.starter.puts == ["3"], h.starter.rows); h.starter.list = lambda: 1 / 0; h.wakers(); ok("  nothing changed: Windows is not asked again", h.woken == {"1", "3"})
    ask = lambda h, **k: h.serve(dict(act="schedule", request="open my calendar", **k)); h = plan(now); h.host.said = "every day at nine open my calendar, even when you are closed"; ask(h, at="09:00", days="daily"); x = h.state["schedules"]
    ok("even when you are closed: he is asked, and then it is on Windows' list", len(h.host.asked) == 1 and "Let Windows start TerpPilot" in h.host.asked[0][0] and x[0]["wakes"] and list(h.starter.rows) == ["1"], (h.host.asked, x))
    h = plan(now, dict(daily(), request="open my calendar")); h.host.said = "every day at nine open my calendar, even when you are closed"; h.starter.keeps = False; why = refused(lambda: ask(h, at="09:00", days="daily")); ok("Windows did not keep it: said, and what was planned before stays", why and [x["id"] for x in h.state["schedules"]] == [1], (why, h.state))
    h.starter.keeps, h.host.yes = True, False; why = refused(lambda: ask(h, at="09:00", days="daily")); ok("he says no: nothing changes", why and len(h.state["schedules"]) == 1 and not h.starter.rows, h.state)
    h.host.yes = True; ask(h, at="09:00", days="daily"); ok("he says yes: it takes the place of the one from before", [bool(x.get("wakes")) for x in h.state["schedules"]] == [True] and len(h.starter.rows) == 1, h.state); ok("every hour while closed cannot be", "time of day only" in (refused(lambda: ask(h, every=60)) or ""))
    rows = []; h = plan(now, daily(), dict(request="x" * 300, next=now + 60)); h.bell = types.SimpleNamespace(keep=rows.append); h.tell_windows(); h.tell_windows()
    ok("what Windows says if this program is closed then: a minute late, and handed over once", len(rows) == 1 and sorted(v[0] for v in rows[0].values()) == [now + 125, T(2027, 6, 1, 9) + 65] and all(len(k) <= 16 and len(v[1]) < 110 for k, v in rows[0].items()), rows); clock.now += 61; h.due(); h.tell_windows(); ok("  and again once one of them is over", len(rows) == 2 and len(rows[1]) == 1, rows)


class Task:
    def __init__(s, box, name, **k): s.box, s.Name, s.stopped, s.ran = box, name, 0, 0; s.__dict__.update(dict(Enabled=True, NextRunTime=dt.datetime(2027, 1, 1, 9), LastRunTime=dt.datetime(1999, 11, 30), LastTaskResult=0x41303, State=3), **k)
    def Stop(s, _): s.stopped += 1
    def Run(s, _): s.ran += 1; return s
class Folder:
    def __init__(s): s.all = []
    def GetTasks(s, _): return types.SimpleNamespace(Count=len(s.all), Item=lambda n: s.all[n - 1])
    def RegisterTask(s, name, text, how, *_): s.all = [t for t in s.all if t.Name != name] + [Task(s, name, text=text, how=how)]
    def DeleteTask(s, name, _): s.all = [t for t in s.all if t.Name != name]


def tasks():
    """scheduler.py by itself."""
    def texts():
        for ask in ("a & b <c>", '"quoted" \'too\'', "caf\u00e9 \u4e2d\u6587 \U0001f3b5", "]]> --> &amp;", "", "x" * 5000):
            command = [r"C:\Program Files\a & b\pythonw.exe", r"C:\x <y>\it.py", ask, "wake"]; root = ET.fromstring(scheduler.xml(command, ask, [0, 6], dt.datetime(2027, 1, 31, 9, 5, 7, 999)).encode()); get = lambda n: root.find(f".//{NS}{n}").text or ""
            yield ask, get("Description") == ask and get("Command") == command[0] and get("Arguments") == subprocess.list2cmdline(command[1:]) and get("StartBoundary") == "2027-01-31T09:05:07" and get("RunLevel") == "LeastPrivilege" and get("StartWhenAvailable") == "true" and get("WeeksInterval") == "1", ET.tostring(root)[:300]
    many("what Windows is given can be read again, whatever is written in it", texts(), 6)
    kinds = [(ET.fromstring(scheduler.xml(["a", "b"], "", days, at)).find(f"{NS}Triggers")) for days, at in ((None, None), ([1], None), (None, dt.datetime(2027, 1, 1)), ([1, 3], dt.datetime(2027, 1, 1)))]
    ok("only when asked for, once, or every week on its days", [[x.tag.removeprefix(NS) for x in t] for t in kinds] == [[], [], ["TimeTrigger"], ["CalendarTrigger"]] and [x.tag.removeprefix(NS) for x in kinds[3].find(f".//{NS}DaysOfWeek")] == ["Tuesday", "Thursday"], kinds)
    box = Folder(); there = contextlib.contextmanager(lambda make=False: iter([box])); top = Path(BOX.name)
    def one(data, kind): t = scheduler.Tasks(top / data, kind, "practice"); t.there = there; return t
    a, b, c_ = one("a", "Start"), one("b", "Start"), one("a", "Backup"); [t.put(i, "x") for t in (a, b, c_) for i in (1, 11)]; box.all.append(Task(box, "Start his own")); box.all.append(Task(box, "Starter 5 " + a.mark))
    ok("two copies, two kinds and what somebody else put there: each sees its own", [list(t.list()) for t in (a, b, c_)] == [["1", "11"]] * 3 and len(box.all) == 8, [t.Name for t in box.all]); ok("  the same folder in other letters is the same copy", scheduler.Tasks(str(top / "A").upper(), "Start").mark == a.mark)
    a.put(1, "new"); ok("put again: in place of the old one", len(a.list()) == 2 and [t.text for t in box.all if t.Name == a.name(1)] == ["new"]); one_ = next(t for t in box.all if t.Name == a.name(1)); a.drop(1)
    ok("taken off: it is ended, and 11 and the others stay", one_.stopped == 1 and [list(t.list()) for t in (a, b, c_)] == [["11"], ["1", "11"], ["1", "11"]], [t.Name for t in box.all]); a.drop(99); ok("  one that is not there is no trouble", len(a.list()) == 1)
    mine = next(t for t in box.all if t.Name == a.name(11)); row = a.list()["11"]; ok("never run yet: no last time, and no trouble", row["last"] is None and row["next"] == dt.datetime(2027, 1, 1, 9) and row["on"] and not row["running"] and row["trouble"] == "", row)
    said = []
    for code in (0x80070002, 0x80070002 - 2 ** 32, 0x41306, 0x800710E0 - 2 ** 32, 0, 1): mine.LastTaskResult = code; said.append(a.list()["11"]["trouble"])
    ok("why nothing came of it, also when Windows gives the number as a negative one", said[0] == said[1] == "the program for it is gone" and "ended" in said[2] and "not allowed" in said[3] and said[4:] == ["", ""], said); mine.NextRunTime = None; mine.LastRunTime, mine.State = dt.datetime(2027, 1, 1), 4; row = a.list()["11"]; ok("  no next time, and running", row["next"] is None and row["running"] and row["last"].year == 2027, row)
    clock.now = 100; r = a.run("11"); ok("it is still ending: five seconds are waited for it, not for ever", r is True and mine.ran == 1 and 105 <= clock.now < 105.2, clock.now); ok("  one that is not there is not run", a.run(1) is False and a.run("") is False); box = None; ok("no folder yet: nothing is on the list, and nothing can be run", a.list() == {} and a.run(1) is False and a.drop(1) is None)

    was, calls = (scheduler.http.client, scheduler.HERE), []; (top / "app/src").mkdir(parents=True); scheduler.HERE = top / "app/src"
    class Port:
        up = False
        def __init__(s, *a, **k): calls.append(a)
        def request(s, *_):
            if not Port.up: raise ConnectionRefusedError
        def close(s): calls.append("closed")
    scheduler.http.client = types.SimpleNamespace(HTTPConnection=Port); started = []; go = lambda: scheduler.wake(1234, lambda command, **k: started.append((command, k)))
    try:
        ok("it does not run: it is started, by a name of its own", go() is True and started[0][0][1].endswith("app.py") and started[0][1]["cwd"] == scheduler.HERE and calls == [("127.0.0.1", 1234), "closed"], (started, calls)); (top / "app/src/start.py").write_text("", "utf-8"); go(); ok("  by start.py where there is one", started[1][0][1].endswith("start.py"), started)
        Port.up = True; ok("it runs: nothing is started", go() is False and len(started) == 2 and calls[-1] == "closed"); Port.up = False; (top / "app/.venv").mkdir(); (top / "app/.venv/unfinished").write_text("", "utf-8"); n = len(calls); ok("in the middle of an update: nothing is started or asked", go() is False and len(started) == 2 and len(calls) == n)
    finally: scheduler.http.client, scheduler.HERE = was


for part in (next_, asked, runs, back, undone, windows, tasks): part()
BOX.cleanup()
print(f"{count[0]} of {count[1]}")
sys.stdout.flush(); os._exit(count[0] != count[1])
