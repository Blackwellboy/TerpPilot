"""The add-on's own test, on a pretend clock and in a folder that is gone afterwards. First the file, because that is what may not get lost, then days, then sentences."""
import datetime
import errno
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

import pc                                       # what host.keep writes with
import reflex                                   # what TerpPilot cuts off before quick is asked


def fresh(at="2026-12-25 14:30"):
    """A new one with nothing in it, and a clock that stands."""
    global a, host, folder, file
    a, host = load(__file__)
    clock(at)
    folder = host.data / "addons-data" / "streaks"
    file = folder / "habits.json"


def clock(at):
    a.module.now = lambda: datetime.datetime.fromisoformat(at)


def do(act, **more):
    return a.serve(dict(do="streaks", act=act, **more), None)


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


def days(name="running"):
    return json.loads(file.read_text("utf-8"))["habits"][name]["days"]


def again():
    """TerpPilot was closed and started again."""
    at, a.real = a.module.now, type(a.real)(a.real.host)
    a.module.now = at


def fill(name, *dates):
    data = json.loads(file.read_text("utf-8"))
    data["habits"][name] = dict(since=min(dates), days=dict.fromkeys(dates, 1))
    file.write_text(json.dumps(data), "utf-8")


# ---- nothing exists before it is asked for ------------------------------------
fresh()
for text in ("I went running today", "I drank a glass of water", "how is my running streak", "stop tracking running", "take that back", "how many times did I read this week"):
    assert say(text) is None, f"{text!r} was taken with no habit there"
fails("not tracking running", "done", name="running")
assert "not tracking any habit" in do("show") and a.around() == "" and not file.exists(), "a file was made for nothing"

# ---- counting, and a file a person can read -----------------------------------
assert do("start", name="My Running") == "Tracking running. Tell me when you have done it."
assert do("done", name="running") == "Counted running for today."
assert do("done", name="run", day="yesterday") == "Counted running for yesterday. 2 days in a row."
do("start", name="water")
do("done", name="water", n="2")
assert "That makes 3 so far." in do("done", name="water")
assert "already" in do("start", name="run") and set(a.real.known) == {"running", "water"}, "the same habit twice"
assert days() == {"2026-12-24": 1, "2026-12-25": 1} and days("water") == {"2026-12-25": 3}
assert '\n    "2026-12-24": 1' in file.read_text("utf-8"), "a person should be able to read it line by line"
again()
assert do("show", name="running") == "Running: 2 days in a row, today included." and not host.asked and not a.around()

# what makes no sense changes nothing
for n in (0, -1, 101, "many", 1.5, True, None, [], "1e9", 10 ** 30):
    fails("how many times", "done", name="running", n=n)
for day in ("tomorrow", "2026-13-01", "20261224", "0001-01-01", "9999-12-31", ["x"], 7):
    fails("which day", "done", name="running", day=day)
fails("still to come", "done", name="running", day="2026-12-26")
fails("cannot explode", "explode")
fails("not decade", "show", name="running", span="decade")
fails("say which habit", "done")
fails("say which habit", "done", name=dict(a=1))
fails("needs a name", "start", name="...")
fails("needs a name", "start", name="the")
fails("too long", "start", name="x" * 41)
clock("2009-01-01 12:00")
fails("clock says 2009", "done", name="running")
clock("2026-12-25 14:30")
do("start", name='odd\n"},\x00{ löpning 👟 \ud800')
again()
assert 'odd "}, { löpning 👟' in a.real.known, a.real.known

# ---- what can be lost waits for a yes -----------------------------------------
before = file.read_bytes()
assert do("drop", name="running") == "Still tracking running." and do("less", name="water").startswith("Left as it was")
assert file.read_bytes() == before and host.asked == ["Stop tracking running and delete its 2 days", "Take water off today, all 3"], host.asked
host.yes = True
assert do("less", name="water", n=1) == "Water stands at 2 for today now." and host.asked[-1] == "Take 1 of 3 water off today"
assert do("less", name="water") == "Water stands at 0 for today now." and days("water") == {}
assert do("less", name="water").startswith("There is nothing counted") and len(host.asked) == 4, "it asked about nothing"
assert do("undo", name="water") == "Took that back. Water stands at 2 for Friday again." and days("water") == {"2026-12-25": 2}
assert do("drop", name="running") == "Stopped tracking running. Its 2 days are deleted."
assert not any(b"2026-12-24" in p.read_bytes() for p in folder.iterdir()), "it said deleted, and a copy still has it"
assert "with its 2 days" in do("undo") and len(days()) == 2
asked = len(host.asked)
do("start", name="yoga")
do("drop", name="yoga")
assert len(host.asked) == asked, "nothing would have been lost, and it asked"


def meanwhile(what, item="", who=""):
    fill("running", "2026-12-20", "2026-12-21", "2026-12-22")
    return True


answer, host.approve = host.approve, meanwhile         # the file changes while the question stands there
try:
    do("drop", name="running")
    raise SystemExit("it deleted days that it had not asked about")
except RuntimeError as e:
    assert "meantime" in str(e) and len(days()) == 3
host.approve = answer

# ---- taking back --------------------------------------------------------------
fresh()
fails("nothing to take back", "undo")
do("start", name="running")
do("start", name="reading")
do("done", name="running")
do("done", name="reading")
assert "Running stands at 0" in do("undo", name="my run") and days() == {} and days("reading"), "the wrong one was taken back"
assert "Reading stands at 0" in do("undo") and "do not track reading" in do("undo") and list(a.real.known) == ["running"]
do("done", name="running")
fill("running", "2026-12-24")                   # by hand, afterwards
fails("meantime", "undo")

# "undo that" goes through TerpPilot, which asks after each step how that one is taken back
fresh()
back = lambda act, **more: (do(act, **more), a.way_back(dict(do="streaks", act=act)))[1]
one, two = back("start", name="running"), back("done", name="running")
assert one and two and one != two and not back("show") and not back("less", name="running"), "looking, or a no, is nothing to take back"
try:
    a.serve(one, None)
    raise SystemExit("it took back the count, and was asked for the start")
except RuntimeError as e:
    assert "since" in str(e) and days() == {"2026-12-25": 1}
assert "Running stands at 0" in a.serve(two, None) and days() == {} and not a.way_back(two), "taking back can be taken back"
three = back("done", name="running")
try:
    a.serve(two, None)
    raise SystemExit("one that was taken back already took the next one with it")
except RuntimeError as e:
    assert "since" in str(e) and days()
fails("since", "undo", mark=two["mark"])
assert a.serve(three, None) and "do not track running" in a.serve(one, None) and not a.real.known
host.yes = True
do("start", name="running")
do("done", name="running")
assert "with its 1 day" in a.serve(back("drop", name="running"), None) and days()

# ---- the file: cut off, damaged, locked, gone ---------------------------------
fresh()
do("start", name="running")
do("done", name="running", day="yesterday")
do("done", name="running")
whole = file.read_bytes()
for n, broken in enumerate((whole[:len(whole) // 2], b"", b"\0" * 300, b"[]", b"[" * 100_000, b"\xff\xfe", b'{"habits": []}', b'{"habits": {"running": {"since": "2026-12-24", "days": {"2026-12-24": -3}}}}',
                            b'{"habits": {"running": {"since": "2026-12-24", "days": {"Thursday": 1}}}}', b'{"habits": {"running": null}}'), 1):
    file.write_bytes(broken)
    (folder / "habits.before.json").write_bytes(whole)
    again()
    note = a.around()
    assert "was damaged" in note and "went back to the copy" in note, note
    aside = [p for p in folder.iterdir() if ".damaged " in p.name]
    assert len(aside) == n and broken in [p.read_bytes() for p in aside], "the damaged one was not kept as it was"
    again()                                     # nobody had heard it yet
    said = do("show", name="running")
    assert "was damaged" in said and said.endswith("2 days in a row, today included."), said
    assert not a.around() and "damaged" not in do("show", name="running"), "it goes on about it"

file.write_bytes(whole[:-20])                   # damaged while it runs, and no good copy either
(folder / "habits.before.json").write_bytes(b"{")
try:
    do("done", name="running")
    raise SystemExit("counted into nothing")
except RuntimeError as e:
    assert "not tracking running" in str(e) and "no good copy" in a.around()
assert whole[:-20] in [p.read_bytes() for p in folder.iterdir()], "the damaged file is lost"
assert "no good copy" in do("start", name="running")

fresh()
do("start", name="running")
do("done", name="running")
file.unlink()
assert "was gone" in do("show"), "the file vanished and nobody was told"
file.write_bytes(b"\xef\xbb\xbf" + file.read_bytes().replace(b'"day ends at": 4', b'"day ends at": "noon", "mine": "a note"'))       # Notepad, and a wrong hour: no reason to put it aside
do("done", name="running")
assert json.loads(file.read_text("utf-8"))["mine"] == "a note" and not [p for p in folder.iterdir() if "damaged" in p.name], "what the user wrote in it is gone"

Kind = type(file)
real = {x: getattr(Kind, x) for x in ("read_bytes", "replace")}
was = real["read_bytes"](file)
for name, says in (("read_bytes", "cannot be opened"), ("replace", "could not be written")):
    def held(self, *_, name=name):
        raise PermissionError(13, "held by another program")
    setattr(Kind, name, held)
    try:
        do("done", name="running")
        raise SystemExit(f"{name} did not work and it said it did")
    except RuntimeError as e:
        assert says in str(e), e
    finally:
        setattr(Kind, name, real[name])
    assert file.read_bytes() == was and not [p for p in folder.iterdir() if "damaged" in p.name], f"{name}: a file that is only held was touched"


class Full(io.FileIO):                          # the disk is full half way through
    def write(self, data):
        super().write(data[:len(data) // 2])
        raise OSError(errno.ENOSPC, "full")


pc.open = lambda path, mode: Full(path, mode)
try:
    do("done", name="running")
    raise SystemExit("half a file was taken for a whole one")
except RuntimeError as e:
    assert "could not be written" in str(e) and "disk is full" in str(e) and file.read_bytes() == was and not list(folder.glob("*.new"))
finally:
    del pc.open
do("done", name="running")

# ---- days ---------------------------------------------------------------------
fresh("2026-12-25 00:30")
do("start", name="running")
said = do("done", name="running")
assert said == "Counted running for Thursday, because it is not yet 4 in the morning." and days() == {"2026-12-24": 1}, said
assert "Wednesday" in do("done", name="running", day="yesterday")
clock("2026-12-25 04:00")
assert "for today. 3 days in a row." in do("done", name="running")
clock("2026-12-26 23:00")
assert "3 days in a row. Today is still open." in do("show", name="running")
clock("2026-12-27 03:59")
assert "3 days in a row" in do("show", name="running")
clock("2026-12-27 04:00")
assert "no streak right now. The last time was Friday, 25 December. The longest was 3 days." in do("show", name="running")
assert "Monday, 21 December" in do("done", name="running", day="monday")
assert "for Sunday, 20 December" in do("done", name="running", day="last sunday"), "Sunday on a Sunday is the one before"

for year, month in ((2027, 3), (2027, 10)):     # the clocks change on the last Sunday of both
    fresh(f"{year}-{month:02}-25 23:59")
    do("start", name="running")
    for day in range(25, 32):
        clock(f"{year}-{month:02}-{day} {'04:00' if day % 2 else '23:59'}")
        do("done", name="running")
    assert "7 days in a row" in do("show", name="running")

fresh("2026-12-25 12:00")                       # the clock was set back, and later it is right again
do("start", name="running")
fill("running", *(f"2026-12-{d}" for d in range(16, 26)))
clock("2026-12-20 12:00")
said = do("show", name="running")
assert "10 days in a row" in said and "clock may be wrong" in said, said
assert "clock may be wrong" in do("done", name="running") and len(days()) == 10
clock("2026-11-01 12:00")
said = do("done", name="running")
assert "clock may be wrong" in said and len(days()) == 11, said
clock("2026-10-01 12:00")
assert "cannot tell the streak" in do("show", name="running")
clock("2026-12-26 12:00")
assert "10 days in a row. Today" in do("show", name="running")

fresh("2027-01-01 12:00")                       # a Friday
do("start", name="reading")
fill("reading", "2026-11-30", "2026-12-01", "2026-12-21", "2026-12-27", "2026-12-28", "2026-12-31", "2027-01-01")
for span, n in dict(today="once", yesterday="once", week="3 times", month="once", year="once", all="7 times").items():
    assert f": {n} " in do("show", name="reading", span=span), (span, do("show", name="reading", span=span))
assert "twice last week" in do("show", name="reading", span="last week") and "5 times last month" in do("show", name="reading", span="last month")
do("done", name="reading", n=4)
assert "7 times this week, on 3 days." in do("show", name="reading", span="this week")
do("start", name="yoga")
assert "not once last week. I have only counted it since today." in do("show", name="yoga", span="last week")
assert do("show").count("\n") == 1

# ---- what a second look found ---------------------------------------------------
fresh("2026-12-25 00:30")                       # Friday by the calendar, still Thursday here
do("start", name="running")
do("done", name="running", day="thursday")
do("done", name="running", day="2026-12-25")
do("done", name="running", day="last thursday")
assert days() == {"2026-12-17": 1, "2026-12-24": 2}, "the night belongs to the day before, whatever it is called"
do("less", name="running")
assert host.asked[-1] == "Take running off Thursday, all 2", host.asked
file.write_text('{"habits": {"Running": {"days": {"2026-12-23": 0, "2026-12-24": 1}}, "Push-ups": {"days": {}}}}')        # by hand: capitals, a 0, and no "since"
assert do("show", name="running").startswith("Running: 1 day in a row") and "once this month." in do("show", name="running", span="month")
assert say("I did push ups")["name"] == "Push-ups" and "already" in do("start", name="running") and "Counted Running" in do("done", name="running")
do("done", name="push ups")
assert "Push-ups stands at 0" in do("undo", name="push ups")
file.write_text(file.read_text().replace('"Push-ups": {', '"Yoga": {"days": {"2026-12-20": 0}}, "Push-ups": {'))
asked = len(host.asked)
assert do("drop", name="yoga") == "Stopped tracking Yoga." and len(host.asked) == asked, "a 0 is no day that can be lost"
assert say("undo my running") and not any("damaged" in x.name for x in folder.iterdir())
for x in a.real.past:
    x["at"] -= 3600
assert say("undo my running") is None, "with nothing counted lately this is about something else"

# ---- sentences ----------------------------------------------------------------
fresh()
for name in ("running", "water", "reading", "stretches", "workout", "guitar", "morning walk"):
    do("start", name=name)
MINE = {
    "I went running today": dict(act="done", name="running", n=1, day="today"),
    "I just went for a run": dict(act="done", name="running", n=1, day="today", more=True),
    "Today I ran": dict(act="done", name="running", n=1, day="today", more=True),
    "I've drunk a glass of water": dict(act="done", name="water", n=1, day="today", more=True),
    "I drank another glass of water": dict(act="done", name="water", n=1, day="today", more=True),
    "I drank two glasses of water this morning": dict(act="done", name="water", n=2, day="today"),
    "I did my stretches yesterday.": dict(act="done", name="stretches", n=1, day="yesterday"),
    "I stretched twice today": dict(act="done", name="stretches", n=2, day="today"),
    "I worked out three times yesterday": dict(act="done", name="workout", n=3, day="yesterday"),
    "I played guitar today": dict(act="done", name="guitar", n=1, day="today"),
    "I went for a morning walk today": dict(act="done", name="morning walk", n=1, day="today"),
    "How is my running streak?": dict(act="show", name="running"),
    "how's my running streak going": dict(act="show", name="running"),
    "how many days in a row have I read": dict(act="show", name="reading"),
    "how are my streaks": dict(act="show"),
    "How many times did I read this week?": dict(act="show", name="reading", span="week"),
    "how often have I gone running last month": dict(act="show", name="running", span="last month"),
    "how many glasses of water did I drink today": dict(act="show", name="water", span="today"),
    "how much water have I had today": dict(act="show", name="water", span="today"),
    "did I run yesterday": dict(act="show", name="running", span="yesterday"),
    "I didn't go running today": dict(act="less", name="running", day="today"),
    "Stop tracking running": dict(act="drop", name="running"),
    "take back my last run": dict(act="undo", name="running"),
    "track yoga": dict(act="start", name="yoga", more=True),
    "start tracking my meditation please": dict(act="start", name="meditation", more=True),
    "track cold showers as a habit": dict(act="start", name="cold showers", more=True),
    "track cold showers for me as a habit": dict(act="start", name="cold showers", more=True),
}
for text, want in MINE.items():
    assert say(text) == dict(do="streaks", **want), (text, say(text))
    if want["act"] != "less":
        a.serve(say(text), None)                # what quick hands over, serve understands
    if want["act"] == "drop":
        do("start", name="running")
CLOSE = """I ran into Sam today|I ran out of time|I ran out of water|I ran the script|I ran|I had to run|I need water|I need to run|I want to read|I like running|I hate running|I stopped running|I skipped running today|I missed my run yesterday
I read your message|I read that Tesla is up|I read about running today|I read the news today|I went running with Sam today|I didn't run|I never ran today|I did not|I did it|I went home|I went shopping today|I watered the plants today|I will go running today
I was running late today|I went running in Minecraft today|I drank half a glass of water|I drank some cups of water|I ran for 30 minutes today|I read 20 pages today|I drank two glasses of water three times today|I went to a meeting today|I took a screenshot
how is my snapchat streak|how is Sam's running streak|how is the running market|what is running|stop running|stop reading|stop tracking bitcoin|stop tracking|stop|track my package|track this stream|track the price of bitcoin|track running shoes|keep track of the score
track running and tell me when it stops|track it as a habit|when I say running open spotify|undo|undo that|take back what you wrote|how many times did I open youtube this week|how much is water|remember that I went running today|what habits do I have
list my habits|remind me to drink water|add running shoes to my list|did I win today|read this out loud|I read, and close this tab|I read a|I read the|I run today|I go running today|i went running today and yesterday|show me my streaming|water|running|run""".replace("\n", "|").split("|")
CLOSE.remove("I ran")                           # that one is a run
assert say("I ran")["name"] == "running"
for text in CLOSE:
    assert say(text) is None, (text, say(text))
for text in ("I went running today", "i drank " + "water " * 5000, "track " + "a " * 5000 + "as a habit", "how many times did i " * 500, "\0", "", "👟" * 100):
    say(text)

# "take that back" right after a count, and not when nothing happened here
fresh()
do("start", name="running")
assert say("take that back") == dict(do="streaks", act="undo")
a.real.past[-1]["at"] -= 3600
assert say("take that back") is None
assert not host.logged and not host.aloud and not host.shown, "what the user does all day is nobody else's business"
print("ok")
