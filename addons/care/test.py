"""The add-on's own test, on a pretend clock and in a folder that is gone afterwards: days and months, the file, a no, and sentences that are not its own."""
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

import reflex                                   # what TerpPilot cuts off before quick is asked


def fresh(at="2026-12-25 14:30"):               # a Friday
    global a, host, file
    a, host = load(__file__)
    clock(at)
    file = host.data / "addons-data" / "care" / "care.json"


def clock(at):
    a.module.now = lambda: datetime.datetime.fromisoformat(at)


def do(act, **more):
    return a.serve(dict(do="care", act=act, **more), None)


def fails(says, act, **more):
    was = file.read_bytes() if file.is_file() else None
    try:
        got = do(act, **more)
    except RuntimeError as e:
        assert says in str(e) and "mistake in it" not in str(e), e
    else:
        raise SystemExit(f"{act} {more} should not have worked: {got}")
    assert was == (file.read_bytes() if file.is_file() else None), f"{act} {more} failed and still changed the file"


def say(text):
    return a.quick(reflex.plain(text), None)


def done(name="water the plants"):
    return json.loads(file.read_text("utf-8"))["things"][name]["done"]


# ---- days, weeks and months
fresh()
D, later = datetime.date, a.module.later
for day, n, unit, want in ((D(2026, 1, 31), 1, "months", D(2026, 2, 28)), (D(2028, 1, 31), 1, "months", D(2028, 2, 29)), (D(2026, 11, 30), 3, "months", D(2027, 2, 28)), (D(2028, 2, 29), 1, "years", D(2029, 2, 28)), (D(2026, 12, 31), 1, "days", D(2027, 1, 1)),
                           (D(2026, 12, 1), 2, "weeks", D(2026, 12, 15)), (D(2026, 3, 31), -1, "months", D(2026, 2, 28)), (D(2026, 1, 15), -2, "months", D(2025, 11, 15)), (D(2026, 12, 15), 12, "months", D(2027, 12, 15))):
    assert later(day, n, unit) == want, (day, n, unit, later(day, n, unit))

assert "nothing yet" in do("due") and "nothing yet" in do("show") and not file.exists(), "asking writes nothing"
fails("keep nothing about water the plants", "done", name="water the plants")
said = do("start", name="Water the plants", every=10, unit="days", last="2026-12-20")
assert "last done Sunday, 20 December, 5 days ago" in said and "due Wednesday, 30 December, in 5 days" in said and "do not ring" in said, said
assert "In the next 7 days: water the plants, Wednesday, 30 December." in do("due")
assert "The next is water the plants" in do("due", within=3)

# ---- counted from the day it was done, however late
clock("2027-01-04 09:00")
assert "Due now: water the plants, since Wednesday, 30 December 2026." in do("due")
assert "Noted for today" in (said := do("done", name="plants")) and "due Thursday, 14 January, in 10 days" in said, said
assert "already" in do("done", name="water the plants") and done() == ["2026-12-20", "2027-01-04"]
assert "Nothing is due now" in do("due")
do("done", name="water the plants", day="yesterday")
assert done()[-2:] == ["2027-01-03", "2027-01-04"] and "last done today" in do("show", name="water the plants"), "an earlier day does not move the next one"

# ---- how a day is said
clock("2026-12-25 14:30")
fresh()
do("start", name="car service", every=1, unit="years")
assert "do not know when it was last done" in do("show", name="car service") and "do not know when you last did 1 thing: car service" in do("due") and "Nothing is due now" in do("due")
for said, want in (("friday", "2026-12-18"), ("last monday", "2026-12-21"), ("on Thursday", "2026-12-24"), ("3 weeks ago", "2026-12-04"), ("two months ago", "2026-10-25"), ("a day ago", "2026-12-24"), ("2026-06-01", "2026-06-01")):
    do("done", name="car service", day=said)
    assert want in done("car service"), (said, done("car service"))
fails("still to come", "done", name="car service", day="2026-12-26")
for day in ("tomorrow", "2026-02-30", "20261201", "x" * 500, "0001-01-01", 7):
    fails("do not know which day", "done", name="car service", day=day)
fails("say what", "done")
clock("2019-01-01 00:00")
fails("clock says 2019", "due")
clock("2026-12-20 12:00")
said = do("show", name="car service")
assert "last done Friday, 18 December" in said and "2 days in my list are still to come" in said, said
assert "still to come" in do("due")
clock("2026-12-25 14:30")

# ---- what it refuses to keep
for name in ("take my pills", "insulin", "Blood pressure tablets", "the dog's flea treatment", "vitamins", "give Sam his medicine", "change the dosage"):
    fails("no medicine", "start", name=name, every=1, unit="days")
for name in ("wash the pillows", "test the smoke alarm"):
    do("start", name=name, every=2, unit="months")
fails("nothing else such as miles", "start", name="oil change", every=5000, unit="miles")
fails("nothing else such as miles", "start", name="oil change", every=5000)
for every in (0, -1, 1.5, "often", True, 100000, [3]):
    fails("whole number", "start", name="oil change", every=every, unit="weeks")
for name in ("", None, "the", "!!", ["a"]):
    fails("needs a name", "start", name=name)
fails("too long", "start", name="x" * 61)

# ---- changing how often, undo, and a no
assert "keep that already" in do("start", name="car service", every=1, unit="years")
assert "Changed." in (said := do("start", name="the car's service", every=6, unit="months")) and "every 6 months" in said, said
back = a.way_back(dict(do="care", act="start"))
assert "as it was before" in a.serve(back, None) and "every year" in do("show", name="car service")
do("done", name="wash the pillows")
back = a.way_back(dict(do="care", act="done"))
do("done", name="test the smoke alarm")
fails("something else", **{k: v for k, v in back.items() if k != "do"})
do("show")
assert a.way_back(dict(do="care", act="show")) == {}
fails("keep nothing about boiler", "show", name="boiler")
do("start", name="change the water filter"), do("start", name="change the furnace filter", every=3, unit="months")
fails("more than one fits", "done", name="filter")
assert not host.asked
assert "Left as it was" in do("less", name="wash the pillows", day="today") and done("wash the pillows") == ["2026-12-25"]
assert "still keep track" in do("drop", name="car service") and len(done("car service")) == 6 and host.asked[-1] == "Forget car service and the 6 days noted for it"
host.yes = True
assert "Nothing is noted" in do("less", name="wash the pillows", day="yesterday")
do("less", name="wash the pillows", day="today")
assert done("wash the pillows") == []
do("drop", name="car service")
assert "car service" not in file.read_text("utf-8") and "car service" not in file.with_name("care.before.json").read_text("utf-8")
fails("cannot", "eat"), fails("within how many days", "due", within="soon"), fails("within how many days", "due", within=-1)

# ---- something else changes it while the question is open
do("done", name="wash the pillows")


def meanwhile(what, item="", who=""):
    data = json.loads(file.read_text("utf-8"))
    data["things"]["wash the pillows"]["every"] = 5
    file.write_text(json.dumps(data), "utf-8")
    return True


host.approve = meanwhile
try:
    do("drop", name="wash the pillows")
    raise SystemExit("it deleted what had changed since the question")
except RuntimeError as e:
    assert "changed in the meantime" in str(e)
del host.approve

# ---- sentences
fresh()
assert say("What is due?") is None and say("I watered the plants") is None, "with nothing kept every sentence is somebody else's"
for name in ("water the plants", "change the furnace filter", "car service", "feed the sourdough"):
    do("start", name=name, every=3, unit="months")
P, more = "water the plants", dict(more=True)
for text, want in (("I watered the plants.", dict(act="done", name=P, day="today", **more)), ("I've just watered the plants yesterday.", dict(act="done", name=P, day="yesterday")), ("We watered the plants on Monday.", dict(act="done", name=P, day="monday")),
                   ("I replaced the furnace filter two weeks ago.", dict(act="done", name="change the furnace filter", day="two weeks ago")), ("I had the car serviced last Tuesday.", dict(act="done", name="car service", day="last tuesday")),
                   ("The plants were watered this morning.", dict(act="done", name=P, day="today")), ("I fed the sourdough.", dict(act="done", name="feed the sourdough", day="today", **more)),
                   ("When did I last water the plants?", dict(act="show", name=P)), ("When was the last time I changed the furnace filter?", dict(act="show", name="change the furnace filter")), ("When was the car last serviced?", dict(act="show", name="car service")),
                   ("How long is it since I watered the plants?", dict(act="show", name=P)), ("When is the car service due?", dict(act="show", name="car service")), ("Did I water the plants already?", dict(act="show", name=P)), ("What's due?", dict(act="due", **more))):
    assert say(text) == dict(do="care", **want), (text, say(text))
for step in (say("I replaced the furnace filter two weeks ago"), say("I had the car serviced last Tuesday"), say("I watered the plants")):
    assert "Noted for" in a.serve(step, None), "what quick gives serve has to understand"
for text in ("I haven't watered the plants.", "I didn't water the plants.", "I need to water the plants.", "I almost watered the plants.", "I will water the plants.", "Water the plants.", "Remind me to water the plants.", "I watered the", "I watered the plants with Sam",
             "I changed the filter on this photo", "I ordered the furnace filter", "I bought plants", "I changed my mind", "I drank water", "When did I last open this file?", "What is due today in my calendar?", "What homework is due?", "The plants are pretty",
             "I should have watered the plants", "If I watered the plants", "Were the plants watered in the video", "did you water the plants", "I feed the sourdough"):
    assert say(text) is None, (text, say(text))
assert "around" not in dir(a.real), "what is kept at home does not go into every request"

# ---- started again, cut off half way, written by hand
a.real = type(a.real)(a.real.host)
clock("2026-12-25 14:30")
assert say("I watered the plants") and "last done today" in do("show", name=P)
text = file.read_text("utf-8")
file.write_text(text[:len(text) // 2], "utf-8")
said = do("show")
assert "damaged" in said and "Water the plants" in said and list(file.parent.glob("care.damaged *")) and "damaged" not in do("show"), said
good = json.loads(file.read_text("utf-8"))
for wrong in (dict(every="3", unit="days", done=[]), dict(every=3, unit="miles", done=[]), dict(every=3, unit="days", done=["yesterday"]), dict(every=3, unit="days", done="2026-12-01"), dict(every=3), []):
    file.write_text(json.dumps(dict(good, things=dict(x=wrong))), "utf-8")
    assert "damaged" in do("due"), wrong
file.write_text(json.dumps(dict(good, things={"descale the kettle": dict(every=None, unit="days", done=["2026-12-01"])})), "utf-8")
assert "Descale the kettle: last done Tuesday, 1 December, 24 days ago." == do("show", name="kettle"), "without how often it only remembers"
assert "Nothing is due now." == do("due")
assert not host.aloud and not host.steps and not host.logged
print("ok")
