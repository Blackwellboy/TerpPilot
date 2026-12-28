"""The count with a pretend clock and a pretend Windows: no real window is looked at. What front.py asks Windows itself is not tried here."""
import json
import sys
import time as real_time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load
from kit import ORDINARY

a, host = load(__file__)
m = a.module


class Clock:
    """Friday 6 March 2026, nine in the morning."""
    strftime, localtime = staticmethod(real_time.strftime), staticmethod(real_time.localtime)
    now = START = real_time.mktime((2026, 3, 6, 9, 0, 0, 0, 0, -1))
    time = monotonic = lambda self: self.now


class Pretend:
    idle, shut, hwnd, exe, asked = 0, False, 7, "excel", 0
    quiet = lambda self: self.idle
    locked = lambda self: self.shut
    window = lambda self: self.hwnd

    def program(self, hwnd):
        self.asked += 1
        return self.exe


clock, pc, shy = Clock(), Pretend(), [False]
m.time, m.front = clock, pc
host.desktop = SimpleNamespace(shy=lambda hwnd: shy[0])
do = lambda act="all", **step: a.serve(dict(step, do="hours", act=act), None)


def again():
    """The add-on as it is after TerpPilot was started again. Its own thread is ended, so only the test looks."""
    a.real.over = True
    a.real.wake.set()
    a.real = type(a.real)(a.real.host)
    a.real.over = True
    a.real.wake.set()


def at(exe, minutes):
    pc.exe = exe
    for _ in range(round(minutes * 6)):
        clock.now += 10
        a.real.look()


def has(text, *parts):
    assert all(p in text for p in parts), text


again()
file = a.real.file

# nothing before his yes, whoever asks for it
at("excel", 5)
assert do("on") == "I count nothing." and host.asked and not a.real.on
at("excel", 5)
assert not file.exists() and not pc.asked and a.real.days == {}
has(do(), "I do not count your hours", "count my hours")
host.yes = True
has(do("on"), "from now on")
assert do("on") == "I am counting already."

# it counts what is in front
a.real.look()
at("excel", 65)
at("chrome", 20)
has(do("one", app="Excel"), "1 hour 5 minutes in Excel today", "from 09:10 to 10:35")
assert "in between" not in do("one", app="Microsoft Excel"), do("one", app="Microsoft Excel")
has(do(), "Today: Excel 1 hour 5 minutes, Chrome 20 minutes.")
has(do("one", app="Discord"), "no time in Discord")

# nothing while he is away, the PC is locked, or it is something it leaves alone. And Windows is not even asked for the program's name
asked = pc.asked
pc.idle = 121
at("excel", 10)
pc.idle, pc.shut = 0, True
at("excel", 10)
pc.shut, shy[0] = False, True
at("bank", 10)
shy[0], host.desktop = False, None              # nobody can say whether it is private: then it is
for _ in range(60):
    try:
        at("bank", 1 / 6)
    except AttributeError:
        assert a.real.last is None
    else:
        raise SystemExit("it looked without knowing whether it may")
host.desktop = SimpleNamespace(shy=lambda hwnd: shy[0])
assert pc.asked == asked
clock.now += 3600                               # the PC slept
at("excel", 5)
said = do()
has(said, "Excel 1 hour 10 minutes, Chrome 20 minutes.", "1 hour 40 minutes in between are not in it", "asleep", "not running")
assert "bank" not in said.casefold()

# what lies on the disk: names, seconds and two times. Written seldom, and not at every look
a.real.save()
kept = json.loads(file.read_text("utf-8"))
assert set(kept) == {"on", "days"} and set(kept["days"]) == {"2026-03-06"} and set(kept["days"]["2026-03-06"]) == {"first", "last", "apps"} and set(kept["days"]["2026-03-06"]["apps"]) == {"excel", "chrome"}, kept
writes, save = [], a.real.save
a.real.save = lambda: writes.append(1) or save()
at("excel", 30)
assert 4 <= len(writes) <= 6, len(writes)
a.real.save = save

# "forget the last ten minutes" takes just those, and a day in part when it still knows
before = a.real.days["2026-03-06"]["apps"]["excel"]
at("discord", 10)
a.wipe(clock.now - 600)
kept = json.loads(file.read_text("utf-8"))["days"]["2026-03-06"]
assert "discord" not in kept["apps"] and before - 61 <= kept["apps"]["excel"] <= before and kept["last"] <= clock.now - 590, kept
again()                                         # after a start it knows only the day
at("chrome", 5)
a.wipe(clock.now - 240)
assert a.real.days["2026-03-06"]["apps"]["excel"] == kept["apps"]["excel"]
a.wipe(clock.now - 7200)
assert not a.real.days and a.real.on, a.real.days

# hours of going to and fro are more than it knows to the minute. What it no longer knows goes with the day, also at the second "forget"
start = clock.now
for n in range(2300):
    at(("excel", "chrome")[n % 2], 1 / 6)
a.wipe(clock.now - 600)
a.wipe(start - 10)
assert not a.real.days, a.real.days

# "forget" while a look is still asking about the window: the seconds before it do not come back
at("excel", 1)
host.desktop = SimpleNamespace(shy=lambda hwnd: a.wipe(0) and False)
at("excel", 1 / 6)
assert not a.real.days, a.real.days
host.desktop = SimpleNamespace(shy=lambda hwnd: shy[0])

# over midnight, and a clock that is set back
was, clock.now = clock.now, real_time.mktime((2026, 3, 6, 23, 59, 45, 0, 0, -1))
a.wipe(0)
a.real.look()
at("excel", 40)
has(do(), "Excel 40 minutes. Counted from 00:00 to 00:39.")
clock.now -= 1200
a.real.look()
at("excel", 5)
has(do(), "Excel 45 minutes. Counted from 00:00 to 00:39.")
a.wipe(0)
clock.now = was

# other days, and never more than 30
for _ in range(35):
    at("excel", 2)
    at("winword", 1)
    clock.now += 86400
    a.real.look()
at("code", 2)
a.real.save()
days = sorted(json.loads(file.read_text("utf-8"))["days"])
assert len(days) == 30 and days[-1] == real_time.strftime("%Y-%m-%d", real_time.localtime(clock.now)), (len(days), days)
has(do(day="yesterday"), "Yesterday: ", "Excel 2 minutes")
has(do(day="week"), "In the last seven days: Excel 12 minutes", "Counted on 7 days")
weekday = m.WEEK[(real_time.localtime(clock.now).tm_wday - 2) % 7]
has(do("one", app="word", day=weekday), f"in Word on {weekday.capitalize()}")
for wrong in (dict(day="in 2019"), dict(act="one"), dict(act="sell")):
    try:
        do(**wrong)
    except RuntimeError:
        pass
    else:
        raise SystemExit(f"{wrong} went through")

# switched off: nothing is added, and old days still go
has(do("off"), "stopped counting", "stays")
at("excel", 10)
assert not json.loads(file.read_text("utf-8"))["on"] and "10 minutes" not in do()
has(do(), "not counting now")
again()
assert not a.real.on
clock.now += 20 * 86400
a.real.look()
assert len(a.real.days) == 10, len(a.real.days)

# "forget my hours" waits for a yes
host.yes = False
n = len(host.asked)
assert do("forget") == "Nothing was forgotten." and len(a.real.days) == 10 and host.asked[n:] == ["Forget all your hours"]
host.yes = True
has(do("forget", app="Word"), "Your hours in Word are gone")
assert "winword" not in file.read_text("utf-8") and "excel" in file.read_text("utf-8")
assert do("forget") == "Your hours are gone." and not file.exists() and not a.real.days
has(do("forget"), "no hours")

# "delete everything" while it counts: the file is taken away, and it does not come back
do("on")
a.real.look()
at("excel", 10)
a.wipe(0)
file.unlink()
at("excel", 10)
a.real.save()
assert not a.real.on and not file.exists() and not a.real.days
do("on")
a.real.look()
at("excel", 1)
file.write_text("{ half", "utf-8")
again()
has(do(), "can no longer be read")

# what is his to say, and what is not
for said, act in {"how long was i in excel today": "one", "how much time did i spend in visual studio yesterday": "one", "where did my time go today": "all", "where did my time go": "all", "what did i spend my time on yesterday": "all",
                  "count my hours": "on", "stop counting my hours": "off", "forget my hours": "forget", "forget my hours in excel": "forget"}.items():
    step = a.quick(said, None)
    assert step and step["act"] == act, (said, step)
assert a.quick("how long was i in excel on monday", None) == dict(do="hours", act="one", app="excel", day="on monday")
for said in [*ORDINARY, "how long was i in the meeting today", "how long was i on hold", "how long is this video", "how long is left on the timer", "forget the last hour", "forget the last ten minutes", "forget excel",
             "how long was i in excel today and close it", "where did my file go", "where did my mouse go", "stop counting", "count the rows", "what are my hours at work", "stop"]:
    assert a.quick(said, None) is None, (said, a.quick(said, None))
print("ok")
