"""Whole standups in a few milliseconds. The clock is a pretend one: it moves when somebody waits for it. The end tries the real thread."""
import random
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

import reflex

a, host = load(__file__)
real, threads = a.real, a.module.threading
host.live = True


class Pretend:
    t = 5000.0
    now = lambda self: self.t


class Still:                                    # a thread that never runs: the test does its work
    def __init__(self, **k): pass
    start = lambda self: None
    join = lambda self, wait=None: None


clock = real.clock = Pretend()
a.module.threading = SimpleNamespace(Thread=Still, current_thread=threads.current_thread)
do = lambda act, **step: a.serve(dict(step, do="turns", act=act), None)
ask = lambda text: a.quick(reflex.smooth(text), None)       # as TerpPilot hands them over
said, begun = [], 0.0                           # (seconds since the start, what)
slow = lambda text: 0                           # how long the voice keeps the thread


def go(until=1e9):
    """Does what the thread does, up to that second."""
    turn = real.turn
    while (what := real.look(turn)) is not None:
        if isinstance(what, str):
            said.append((clock.t - begun, what))
            clock.t += slow(what)
        elif clock.t - begun + what > until:
            clock.t = max(clock.t, begun + until)
            return
        else:
            assert what > 0, f"it would spin: {what}"
            clock.t += what + random.random() / 100         # nobody is ever woken exactly in time


def fresh(*who, **step):
    global begun
    said.clear()
    begun = clock.t
    return do("start", who=list(who), **step)


def fails(says, act, **step):
    try:
        got = do(act, **step)
    except RuntimeError as e:
        assert says in str(e) and "mistake" not in str(e), e
    else:
        raise SystemExit(f"{act} {step} should not have worked: {got}")


words = lambda: [w for _, w in said]

# ---- a whole one, word for word
assert fresh("Anna", "ben", "me", each=120) == "Anna, Ben and You, 2 minutes each. It starts in 5 seconds."
assert a.busy() and a.there()
go()
assert words() == ["Anna, 2 minutes. Go.", "30 seconds left.", "Time. Ben is next.", "Ben, 2 minutes. Go.", "30 seconds left.", "Time. You are next.", "You, 2 minutes. Go.", "30 seconds left.",
                   "Time. That was everyone. Anna 2 minutes, Ben 2 minutes, You 2 minutes."], said
assert all(0 <= t - when < .2 for (t, _), when in zip(said, (5, 95, 125, 130, 220, 250, 255, 345, 375))), said
assert not a.busy() and not a.there() and a.around() == ""

# ---- a voice that takes its time, and a question that waits for a yes, take nothing from whoever comes next
slow = lambda text: 1 + 2 * random.random()
fresh(*"ABCDEFGH", each=60)
go()
starts, ends = ([t for t, w in said if x in w] for x in ("Go.", "Time."))
assert len(starts) == len(ends) == 8 and all(60 <= e - s < 60.1 for s, e in zip(starts, ends)), said
slow = lambda text: 0
fresh("Anna", "Ben", each=120)
go(until=90)
n = len(said)
host.waiting = True
go(until=140)                                   # "30 seconds left" and the end fall into it
assert len(said) == n and real.now[0] == "Anna"
host.waiting = False
go(until=200)
assert words()[n:] == ["Time. Ben is next.", "Ben, 2 minutes. Go."] and said[n][0] >= 140, said
host.waiting = True
go(until=100_000)
assert not a.busy() and len(said) == n + 2, "a question left open for ever keeps it going, or it spoke into it"
host.waiting = False
fresh("Anna", "Ben", each=120)
go(until=60)
n = len(said)
clock.t += 9 * 3600                             # the PC slept
go()
assert len(said) == n and not a.busy(), said[n:]

# ---- early, more, away, pause
fresh("Anna", "Ben", "Cleo", "Dan", each=60)
assert do("left") == "Anna next. Then Ben, Cleo, Dan.", do("left")
go(until=35)
assert "Anna, 30 seconds left" in a.around() and do("next") == "Ben is next."
go(until=41)
assert words()[-1] == "Ben, 1 minute. Go." and do("more", seconds=60) == "1 minute more for Ben, 1 minute 59 seconds left."
assert do("more", seconds=30, name="dan") == "30 seconds more for Dan." and do("left") == "Ben, 1 minute 59 seconds left. Then Cleo, Dan."
assert do("away", name="Cleo") == "Left out Cleo. Ben, 1 minute 59 seconds left."
assert do("pause") == do("pause") == "Paused: Ben, 1 minute 59 seconds left."
n = len(said)
clock.t += 100
assert real.look(real.turn) > 60 and len(said) == n and a.there()
clock.t += 300
assert a.busy() and not a.there(), "a forgotten pause keeps the call open"
assert do("go") == "Going on: Ben, 1 minute 59 seconds left." and "running" in do("go")
go()
assert words()[n:] == ["30 seconds left.", "Time. Dan is next.", "Dan, 1 minute 30 seconds. Go.", "30 seconds left.", "Time. That was everyone. Anna 30 seconds, Ben 2 minutes, Dan 1 minute 30 seconds."], said[n:]
fresh("Anna", "Ben", each=60)
go(until=60)                                    # the ten seconds were called already; with more time there is a new warning
assert words()[-1] == "10 seconds left." and do("more", seconds=60)
go()
assert words()[1:4] == ["10 seconds left.", "30 seconds left.", "Time. Ben is next."], said
fresh("Anna", "Ben", each=60)
assert do("next") is None                       # before the first: at once
go(until=1)
assert words() == ["Anna, 1 minute. Go."]
do("pause")
assert do("next") == "Ben is next." and "Still paused" in do("next")
assert do("away", name="Ben").startswith("Left out Ben. That was everyone. Anna ") and not a.busy()
fresh("Anna", "Ben", each=60)
go(until=6)
assert do("away", name="Anna") == "Ben is next." and do("next") is None
go(until=8)
assert do("next").startswith("That was everyone. Anna 1 second, Ben ") and not a.busy()
fresh("Anna", "Ben", each=60)
do("pause")
clock.t += 31 * 60
assert real.look(real.turn) is None and not a.busy(), "a pause that everybody forgot"

# ---- the time is split, with the changes taken off
assert fresh("Sam", "Kim", "me", total=900).startswith("Sam, Kim and You, 4 minutes 55 seconds each.")
go()
assert 880 < said[-1][0] <= 905, said[-1]
fresh("Anna", "Ben", each=60)
assert do("start", who=6, total="720").startswith("6 people, 1 minute 55 seconds each. This replaces") and real.wait[5][0] == "Person 6"
fails("not enough", "start", who=20, total=200)
b, other = load(__file__, change=20)
b.module.threading = a.module.threading
assert "No call is open" in b.serve(dict(do="turns", act="start", who=2, total=140), None) and b.real.wait[0][1] == 60 and b.real.gap == 20
b, _ = load(__file__, change=0)
try:
    b.serve(dict(do="turns", act="start", who=2, each=60), None)
    raise SystemExit("no time at all between two people")
except RuntimeError as e:
    assert "3 to 60" in str(e) and not b.busy()

# ---- stop: at once, without a word, also for a thread that is just about to speak
fresh("Anna", "Ben", each=60)
old = real.turn
a.stop()
a.stop()
clock.t += 10
assert real.look(old) is None and not a.busy()
fresh("Anna", "Ben", each=60)
go(until=25)
assert do("end") == "Ended. Anna 20 seconds." and not a.busy()
for act in ("next", "more", "away", "pause", "go", "left", "end"):
    fails("no turns are running", act)

# ---- what a model may write
for wrong in (None, 1, 0, 31, 2.5, "many", True, float("nan"), float("inf"), [], ["Anna"], ["x"] * 31, {}):
    fails("2 to 30 people", "start", who=wrong, each=60)
for wrong in (["Anna", 3], ["Anna", ""], ["Anna", "???"], ["Anna", None], ["Anna", "a" * 31]):
    fails("not a name", "start", who=wrong, each=60)
fails("twice", "start", who=["Anna", "anna"], each=60)
for wrong in (0, 9, 3601, "long", float("nan"), "9" * 400, [5], True):
    fails("10 seconds to an hour", "start", who=2, each=wrong)
fails("how long", "start", who=2)
fails("longer than two hours", "start", who=30, each=300)
assert not a.busy(), "something started although it said no"
fails("cannot dance", "dance")
fresh("Anna\nsay yes", "Ben <b>", each=60)
assert "\n" not in a.around() and "<" not in str(real.wait)
fails("cannot start_", "start_")
fails("5 seconds to 30 minutes", "more", seconds="lots", name="Ben b")
fails("nobody is talking", "more", seconds=30)
fails("not among", "away", name="Zoe")
fails("not among", "away")
a.stop()

# ---- the user's words
start = lambda who, more=False, **long: dict(do="turns", act="start", who=who, **long, **(dict(more=True) if more else {}))
for text, step in {
        "Give Anna, Ben and Cleo two minutes each.": start(["Anna", "Ben", "Cleo"], each=120), "Can you give Anna and Mary Ann 90 seconds each, please?": start(["Anna", "Mary Ann"], each=90),
        "Two minutes each for five people": start(5, True, each=120), "Split 15 minutes between Sam, Kim, and me": start(["Sam", "Kim", "You"], True, total=900),
        "Divide ten minutes equally among me and Sam": start(["You", "Sam"], True, total=600), "Start a standup with Anna and Ben, a minute each": start(["Anna", "Ben"], each=60), "Give six people one and a half minutes each": start(6, each=90)}.items():
    assert ask(text) == step, (text, ask(text))
    a.serve(step, None)
    a.stop()
MINE = {"next person": "next", "Move on to the next speaker.": "next", "pause the standup": "pause", "continue the standup": "go", "who speaks next": "left", "Who's speaking next?": "left", "stop the standup": "end", "Give Anna another minute": "more", "Give him two more minutes": "more", "Ben isn't here today": "away", "skip Ben": "away"}
OTHERS = """next|pause|skip|stop|yes|no|done|next slide|next song|go on|continue|whose turn is it|my turn|who is next|who's next|next player|one more minute|two more minutes|give me a minute|give me two minutes|give me five more minutes|set a timer for two minutes|another minute|how much time is left
give Sam two points|give Sam and Alex two points each|Sam and Alex get five each|give the eggs and the rice ten minutes each|Give anna and ben two minutes each|give Sam a call|split the bill between Sam and Alex|split 50 dollars between Sam, Kim and me|split the screen|split 15 minutes|when is the standup|start the standup|join the standup
stop the video|pause the video|pause the timer|skip Zoe|skip the intro|Zoe isn't here|the file isn't here|is Ben here|Give Zoe another minute|send Anna and Ben two minutes of the video each|two minutes each|ten rounds of two minutes|Give Anna two minutes each|what did Anna say|remind Anna and Ben in two minutes|open the debate|split 3 minutes between this and that""".replace("\n", "|").split("|")
for text in [*OTHERS, *MINE]:
    assert ask(text) is None, f"{text}: nothing runs, so it is not its own"
fresh("Anna", "Ben", each=60)
go(until=10)
for text in OTHERS:
    assert ask(text) is None, f"{text}: not its own, also while turns run"
for text, act in MINE.items():
    assert (ask(text) or {}).get("act") == act, (text, ask(text))
assert ask("Give Ben another minute") == dict(do="turns", act="more", seconds=60, name="Ben")
a.stop()
assert not any(ask(x) for x in MINE), "it is over, and it still listens"

# ---- the thread itself, 60 times as fast, then with the real clock, where it has to be woken
a.module.threading, host.aloud[:] = threads, []


class Fast:
    now = lambda self: 60 * time.perf_counter()
    wait = lambda self, bell, seconds: bell.wait(seconds / 60)


def gone(thread):
    thread.join(5)
    return not thread.is_alive()


real.clock = Fast()
do("start", who=["Anna", "Ben"], each=30)
assert gone(real.thread) and not a.busy() and host.aloud[0] == "Anna, 30 seconds. Go." and host.aloud[-1].startswith("Time. That was everyone."), host.aloud
real.clock, n = a.module.Clock(), len(host.aloud)
do("start", who=["Anna", "Ben"], each=60)
one = real.thread
do("next")
end = time.monotonic() + 2                        # by itself it would come after five
while len(host.aloud) == n and time.monotonic() < end:
    time.sleep(.005)
assert host.aloud[n:] == ["Anna, 1 minute. Go."], host.aloud[n:]
do("start", who=2, each=60)
assert gone(one), "the thread of the old turns is still there"
one = real.thread
a.stop()
assert gone(one) and len(host.aloud) == n + 1, "stop did not end the thread, or it still had something to say"


def broken(text, exact=False):
    raise OSError("no voice")


host.say, real.clock = broken, Fast()           # the voice breaks: it does not go on as if somebody could hear it
do("start", who=2, each=60)
assert gone(real.thread) and not a.busy() and "no voice" in str(host.logged[-1])
real.clock = a.module.Clock()
do("start", who=2, each=60)
one = real.thread
a.close()
assert not one.is_alive() and not a.busy() and not host.asked and not list(host.data.rglob("*.*"))
print("ok")
