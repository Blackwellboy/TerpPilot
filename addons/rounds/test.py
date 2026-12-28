"""Whole sets in a few milliseconds. The clock is a pretend one: it moves when somebody waits for it, so nobody has to.

Most of it calls look() by hand, in the order the thread would. The end tries the thread itself, on a clock that runs 60 times as fast.
"""
import random
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

import reflex

a, host = load(__file__)
real, plan = a.real, a.module.plan
host.live = True


class Pretend:
    t = 5000.0
    now = lambda self: self.t


class Still:                                    # a thread that never runs: the test does its work
    def __init__(self, **k): pass
    start = lambda self: None
    join = lambda self, wait=None: None


clock, threads = Pretend(), a.module.threading
real.clock = clock
a.module.threading = SimpleNamespace(Thread=Still, current_thread=threads.current_thread)
do = lambda act, **step: a.serve(dict(step, do="rounds", act=act), None)
said = []                                       # (seconds since the start, what)
slow = lambda text: 0                           # how long the voice keeps the thread


def go(until=1e9):
    """Does what the thread does, up to that second of the set."""
    turn = real.turn
    begun = real.zero
    while (what := real.look(turn)) is not None:
        if isinstance(what, str):
            said.append((round(clock.t - begun, 2), what))
            clock.t += slow(what)
        elif clock.t - begun + what > until:
            clock.t = max(clock.t, begun + until)
            return
        else:
            assert what > 0, f"it would spin: {what}"
            clock.t += what + random.random() / 100         # nobody is ever woken exactly in time


def fresh(act="start", **step):
    said.clear()
    return do(act, **step)


def fails(says, act, **step):
    try:
        do(act, **step)
    except RuntimeError as e:
        assert says in str(e) and "mistake" not in str(e), e
    else:
        raise SystemExit(f"{act} {step} should not have worked")


words = lambda: [w for _, w in said]
ask = lambda text: a.quick(text if a.WHOLE else reflex.plain(text), None)         # as TerpPilot hands them over

# ---- a whole set, word for word
told = fresh(rounds=2, work=40, rest=20)
assert told == "2 rounds, 40 seconds on, 20 seconds off. It starts in 10 seconds.", told
assert a.busy() and a.there()
go()
assert words() == ["Three, two, one.", "Round 1 of 2. Go.", "Halfway.", "Three, two, one.", "Rest, 20 seconds.", "Three, two, one.", "Last round. Go.", "Halfway.", "Three, two, one.", "Done. That was the last round."], said
assert all(0 <= t - when < .02 for (t, _), when in zip(said, (6.5, 10, 30, 46.5, 50, 66.5, 70, 90, 106.5, 110))), said
assert not a.busy() and not a.there() and a.around() == ""

# ---- 30 rounds with a voice that takes its time: nothing adds up, and nothing is lost
slow = lambda text: 1.4 + random.random()
fresh(rounds=30, work=20, rest=10)
go()
starts = [t for t, w in said if w.endswith("Go.")]
assert len(starts) == 30 and all(abs(t - (10 + 30 * i)) < .02 for i, t in enumerate(starts)), starts
assert len(said) == 1 + 30 * 2 + 29 * 2 + 1 and "Halfway." not in words(), len(said)
slow = lambda text: 0

# ---- a question waits for the user's yes: nothing is said into it, nothing is saved up for afterwards, and the time goes on
asking = threads.Lock()
host.s = SimpleNamespace(asking=asking)
fresh(rounds=3, work=40, rest=20)
go(until=45)
n = len(said)
host.waiting = True
go(until=75)                                    # the countdown, the rest and round 2 fall into it
assert len(said) == n, said[n:]
host.waiting = False
go(until=109)
assert said[n][1] == "Round 2 of 3, 35 seconds left." and words()[n + 1:] == ["Halfway.", "Three, two, one."], said[n:]
host.waiting = True
go(until=10_000)
assert not a.busy() and len(said) == n + 3, "a question left open for ever keeps it going, or it spoke into it"
host.waiting = False

# ---- the voice hangs in the middle: once it is free it says where they are, and not all that it missed
slow = lambda text: 47 if text == "Round 1 of 3. Go." else 0
fresh(rounds=3, work=40, rest=20)
go(until=69)
assert words()[1:] == ["Round 1 of 3. Go.", "Rest, 13 seconds left.", "Three, two, one."], said
slow = lambda text: 0
clock.t += 9 * 3600                             # the PC slept
n = len(said)
go()
assert len(said) == n and not a.busy(), said[n:]

# ---- box breathing
assert fresh("breathe", minutes=3) == "Box breathing, 11 rounds, about 3 minutes. It starts in 10 seconds."
go()
assert words()[1:5] == ["Breathe in.", "Hold.", "Breathe out.", "Hold."] and len(said) == 1 + 44 + 1, said
assert all(abs(t - (10 + 4 * i)) < .02 for i, (t, _) in enumerate(said[1:])), said
fresh("breathe", minutes=1, counts=[4, 7, 8, 0])
go(until=32)
assert words()[1:] == ["Breathe in.", "Hold.", "Breathe out.", "Breathe in."], said
do("skip")
go(until=1)                                     # what is due at once
assert real.part().round == 3 and words()[-1] == "Breathe in."

# ---- pause, go on, skip, how many are left
fresh(rounds=8, work=40, rest=20)
go(until=5)
assert do("left") == "The first round starts in 5 seconds. 8 rounds, 7 minutes 45 seconds to go.", do("left")
go(until=25)
assert do("left") == "Round 1 of 8, 25 seconds left. 7 more rounds after this, 7 minutes 25 seconds to go.", do("left")
assert "round 1 of 8, 25 seconds left" in a.around()
assert ask("resume") is None, "it runs, so that is about the music"
assert do("pause") == do("pause") == "Paused: round 1 of 8, 25 seconds left."
n = len(said)
clock.t += 100
assert real.look(real.turn) > 60 and len(said) == n and a.busy() and a.there()
assert ask("pause") is None and ask("resume") == ask("go on") == dict(do="rounds", act="go")
assert "still paused" in do("skip") and "rest after round 1 of 8, 20 seconds left" in a.around(), a.around()
real.clock.t = 5000.1                           # a skip that lands a hair before the part it goes to is in that part all the same
for _ in range(300):
    clock.t += .1
    fresh(rounds=2, work=40, rest=20)
    clock.t += 1.7
    do("pause")
    assert "paused: round 1 of 2, 40" in do("skip") and "paused: rest after round 1" in do("skip"), "the second skip stayed where it was"
    do("go")
fresh(rounds=8, work=40, rest=20)
go(until=25)
n = len(said)
do("pause")
do("skip")
assert do("go") == "Going on: rest after round 1 of 8, 20 seconds left."
go(until=69)
assert words()[n:] == ["Rest, 20 seconds.", "Three, two, one."], said[n:]
real.move(real.parts[-1].at + 1)
assert do("skip") == "Skipped. That was the last round, so it is over." and not a.busy()
fresh(rounds=2, work=10)
do("skip")                                      # before the first round: at once
go()
assert words() == ["Round 1 of 2. Go.", "Three, two, one.", "Last round. Go.", "Three, two, one.", "Done. That was the last round."], said

# ---- a pause that everybody forgot
fresh(rounds=2, work=40)
do("pause")
clock.t += 6 * 60
assert a.busy() and not a.there(), "a forgotten pause keeps the call open"
clock.t += 25 * 60
assert real.look(real.turn) is None and not a.busy()

# ---- stop: at once, without a word, also for a thread that is just about to speak
fresh(rounds=8, work=40, rest=20)
old = real.turn
a.stop()
a.stop()
clock.t += 10
assert real.look(old) is None and not a.busy()
fresh(rounds=3, work=30)
assert "replaces" in do("start", rounds=1, work=60) and real.look(old + 2) is None, "two sets talk at the same time"
assert do("end") == "Ended: the first round starts in 10 seconds." and not a.busy()
for act in ("pause", "go", "skip", "left", "end"):
    fails("no rounds are running", act)

# ---- what a model may write
for wrong in (0, 51, 2.5, -1, "many", float("nan"), float("inf"), [3], None, {}):
    fails("1 to 50 rounds", "start", rounds=wrong, work=40)
for wrong in (None, 4, 1801, "long", float("nan"), "9" * 400):
    fails("a round can last", "start", rounds=8, work=wrong)
for wrong in (3, -5, 1801, "short"):
    fails("a rest can be", "start", rounds=8, work=40, rest=wrong)
fails("longer than two hours", "start", rounds=50, work=600)
fails("longer than two hours", "start", rounds=4, work=1800)        # the call would end just before the last word
for wrong in (0, 21, "x"):
    fails("half a minute to 20 minutes", "breathe", minutes=wrong)
for wrong in ([4, 4], [4, 60, 4, 4], [0, 4, 4, 4], [4, 1, 4, 4], "4444", ["in", 4, 4], [None] * 4, 7):
    fails("breathing needs seconds", "breathe", counts=wrong)
fails("cannot dance", "dance")
fails("cannot __init__", "__init__")
assert not a.busy(), "something started although it said no"
assert do("start", rounds="8", work="40", rest="20").startswith("8 rounds, 40 seconds on")
a.stop()
host.live = False
assert "not hear them" in do("start", rounds=1, work=40), "nobody can hear it, and it does not say so"
host.live = True
a.stop()

# ---- the user's words
start = lambda n, work, rest, **more: dict(do="rounds", act="start", rounds=n, work=work, rest=rest, **more)
for text, step in {
        "Eight rounds of 40 seconds work and 20 rest": start(8, 40, 20), "Can you do 8 rounds of 40 seconds on, 20 seconds off please": start(8, 40, 20), "40 seconds on 20 off for eight rounds": start(8, 40, 20),
        "ten rounds of a minute with half a minute rest": start(10, 60, 30), "Three rounds of three minutes with one minute rest": start(3, 180, 60), "twenty-five rounds of thirty seconds": start(25, 30, 0, more=True),
        "Hey, tabata, please!": start(8, 20, 10), "Start a tabata timer": start(8, 20, 10), "Box breathing for three minutes": dict(do="rounds", act="breathe", minutes=3), "box breathing": dict(do="rounds", act="breathe", minutes=3, more=True)}.items():
    assert ask(text) == step, (text, ask(text))
    a.serve(step, None)
    a.stop()
MINE = {"pause": "pause", "skip this round": "skip", "how many are left": "left", "how many rounds are left": "left", "which round is this": "left", "stop the workout": "end"}
OTHERS = """set a timer for ten minutes|set a timer for 40 seconds|start a ten minute timer|focus for 25 minutes|start a pomodoro|stop focusing|remind me every 30 minutes to stand up|what is a tabata workout|play tabata music|find box breathing videos
how many rounds are in a boxing match|eight rounds|a round of applause|three rounds of drinks|three minutes on and one off for five rounds|eight rounds of 40 seconds and a rest|40 seconds on 20 off|skip ahead 40 seconds|round it to two decimals
stop|cancel|pause it|pause the music|pause the video|skip|skip this song|next song|resume the video|how many are there|how many unread mails are left|stop the video|hit pause|put it on pause|Pause. The music.|eight rounds of 1.5 minutes|cancel the timer|continue reading|how much time is left""".replace("\n", "|").split("|")
for text in [*OTHERS, *MINE]:
    assert ask(text) is None, f"{text}: nothing runs, so it is not its own"
do("start", rounds=8, work=40, rest=20)
for text in OTHERS:
    assert ask(text) is None, f"{text}: not its own, also while rounds run"
for text, act in MINE.items():
    assert ask(text) == dict(do="rounds", act=act), text
a.stop()
assert all(ask(text) is None for text in MINE), "the rounds are over, and it still listens"

# ---- the thread itself, 60 times as fast
a.module.threading, host.aloud[:] = threads, []


class Fast:
    now = lambda self: 60 * time.perf_counter()
    wait = lambda self, bell, seconds: bell.wait(seconds / 60)


def gone(thread):
    thread.join(5)
    return not thread.is_alive()


real.clock = Fast()
do("start", rounds=2, work=60, rest=60)
assert gone(real.thread) and not a.busy() and host.aloud[0] == "Three, two, one." and host.aloud[-1] == "Done. That was the last round.", host.aloud
real.clock = a.module.Clock()                   # and with the real clock, where the next word is seconds away: it is woken for each of these
n = len(host.aloud)
do("start", rounds=2, work=60, rest=60)
one = real.thread
do("skip")
end = time.monotonic() + 5
while len(host.aloud) == n and time.monotonic() < end:
    time.sleep(.005)
assert host.aloud[n:] == ["Round 1 of 2. Go."], host.aloud[n:]
do("start", rounds=2, work=60)
assert gone(one), "the thread of the old set is still there"
one = real.thread
a.stop()
assert gone(one) and len(host.aloud) == n + 1, "stop did not end the thread, or it still had something to say"


def broken(text, exact=False):
    raise OSError("no voice")


host.say, real.clock = broken, Fast()           # the voice breaks: it does not go on as if somebody could hear it
do("start", rounds=2, work=60)
assert gone(real.thread) and not a.busy() and "no voice" in str(host.logged[-1])
real.clock = a.module.Clock()
do("start", rounds=2, work=60)
one = real.thread
a.close()
assert not one.is_alive() and not a.busy() and not any(t.name == "rounds" for t in threads.enumerate())
assert not host.asked and not list(host.data.rglob("*.*")), "it asked for something, or left something behind"
print("ok")
