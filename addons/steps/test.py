"""Small steps with a pretend brain: what he gets to hear, and what must not happen. No model, nothing said aloud."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load
from kit import ORDINARY
import reflex

a, host = load(__file__)
real, KITCHEN = a.real, "Here are the steps:\n1. Put one cup in the sink\n2. **Fill the sink with warm water**\n- Wash that cup.\n"
do = lambda act, **step: a.serve(dict(step, do="steps", act=act), None)
hears = lambda said: a.quick(reflex.plain(reflex.gist(said)), None)
act = lambda said: (hears(said) or {}).get("act")


def says(said):
    """What he says, all the way through."""
    return a.serve(hears(said), None)


def fails(why, act, **step):
    try:
        do(act, **step)
    except RuntimeError as e:
        assert why in str(e), e
    else:
        raise SystemExit(f"{act} should not have worked")


def begin():
    host.answer = KITCHEN
    return says("Break this down, I can't start: tidy the kitchen.")


SHORT = {"Done.": "done", "I'm done": "done", "Okay, done": "done", "I did it!": "done", "finished": "done", "Smaller.": "smaller", "smaller please": "smaller", "that step is too big": "smaller",
         "Skip the step.": "skip", "skip this step": "skip", "What was I doing?": "now", "where was I": "now", "Stop the steps.": "stop", "put the steps away": "stop"}
NEAR = ["make it smaller", "that's too big", "next", "next song", "skip", "skip it", "skip this", "skip that", "skip this one", "a bit smaller", "skip the ad", "skip ahead 30 seconds", "skip that song", "stop", "stop it", "are you done", "is it done", "tell me when the render is done", "what was I doing yesterday at nine",
        "what am I looking at", "done with work, close Slack", "yes", "no", "okay", "go on", "smaller font", "delete the steps folder", "what's the next step in this video"]

# ---- before anything is open
assert not [x for x in [*SHORT, *NEAR, *ORDINARY] if hears(x)], "a short word was taken with no steps open"
assert a.around() == "" and not real.mark.exists()
fails("no small steps open", "done")
fails("do not know yet what", "start")
for other in ("break this down", "break this down for me", "break down this chart", "I can't start Discord", "I can't start the car", "break this down, I can't start", "break the page down into small steps"):
    assert hears(other) is None, other      # the brain knows what "this" is

# ---- one at a time
first = hears("Break this down, I can't start: tidy the kitchen")
assert first == dict(do="steps", act="start", what="tidy the kitchen", aloud=True, more=True), first
assert hears("Can you break it down, I just can't get started with my tax return, please?")["what"] == "my tax return"
said = begin()
assert "Put one cup in the sink." in said and "Fill the sink" not in said, said
assert "tidy the kitchen" in host.minds[-1] and real.plan[1] == ["Put one cup in the sink", "Fill the sink with warm water", "Wash that cup."], real.plan
assert {x: act(x) for x in SHORT} == SHORT, {x: act(x) for x in SHORT if act(x) != SHORT[x]}
assert not [x for x in [*NEAR, *ORDINARY] if hears(x)], [x for x in [*NEAR, *ORDINARY] if hears(x)]
assert all(hears(x)["aloud"] for x in SHORT), "it would only stand on the bar"

# ---- a question of TerpPilot waits for his yes: no word is ours, not even "done"
host.waiting = True
assert not [x for x in SHORT if hears(x)], "it took an answer to a question"
host.waiting = False

n = len(host.minds)
assert says("What was I doing?") == "You were at this: tidy the kitchen. The step is: Put one cup in the sink."
assert says("Done.") == "Good. Next: Fill the sink with warm water." and len(host.minds) == n, "that needs no model"
host.answer = "Turn on the warm tap\nPut the plug in"
assert says("Smaller.") == "Only this: Turn on the warm tap." and "The step: Fill the sink with warm water" in host.minds[-1]
assert says("skip the step") == "Fine, not that one. Next: Put the plug in."
host.answer = "Put the plug in"
assert says("smaller").startswith("I cannot make this one any smaller: Put the plug in.") and len(real.plan[1]) == 2
assert says("done") == "Good. The last one: Wash that cup." and says("done") == "Good. That was the last step."
assert real.plan is None and not real.mark.exists() and a.around() == "" and act("done") is None, "it was kept longer than needed"

# ---- it goes when he puts it away, after two hours, and with "delete everything"
begin()
assert "kitchen" not in a.around() and a.around() and real.mark.read_bytes() == b"", "what he does has no place in there"
a.stop()
assert act("done") == "done", "a stop meant for something else took the steps"
assert says("stop the steps") == "All right, the steps are put away." and real.plan is None and act("skip the step") is None
begin()
real.at -= a.module.LONG + 1
assert act("done") is None and real.plan is None and not real.mark.exists()
begin()
real.mark.unlink()
assert act("done") is None and real.plan is None
fails("no small steps open", "now")

begin()
assert a.wipe(time.time() + 1) and real.plan, "a list from before that time stays"
assert a.wipe(time.time() - 600) and real.plan is None and act("done") is None and not real.mark.exists(), "it kept what he had it forget"
begin(); real.made -= 3600
says("done"); assert a.wipe(time.time() - 600) and real.plan
host.answer = "Turn the tap\nWait for it"; says("smaller"); assert a.wipe(time.time() - 600) and real.plan is None, "the smaller steps are from now"
begin(); assert a.wipe(0) and real.plan is None

# ---- the model is slow, away, or says no
begin()
kept, ask = real.plan, real.host._host.brain


class Brain:
    def __init__(self, then): self.then = then
    def ask(self, text): return dict(text=self.then())


def broken(): raise RuntimeError("the model is not there")
def wiped(): real.mark.unlink(); return "Take one\nTake two"


host.brain = lambda kind, *_: Brain(broken)
fails("not there", "smaller")
fails("not there", "start", what="something else")
assert real.plan is kept, "the steps he had are gone because the model was away"
host.brain = lambda kind, *_: Brain(wiped)
fails("put away meanwhile", "smaller")
assert real.plan is None
host.brain = ask
host.answer = "NO: That could hurt somebody, so I will not make steps for it."
assert do("start", what="x") == "That could hurt somebody, so I will not make steps for it." and real.plan is None
host.answer = "\n"
fails("no steps", "start", what="x")
host.answer = "\n".join(f"Pick up thing {i}" for i in range(30))
do("start", what="x")
assert len(real.plan[1]) == a.module.MOST
for _ in range(9):
    host.answer = "\n".join(f"Bit {time.perf_counter_ns()} {i}" for i in range(5))
    do("smaller")
assert len(real.plan[1]) <= a.module.FULL, "the list grew and grew"
assert "from before are put away" in begin() and real.plan[0] == "tidy the kitchen"

# ---- quiet: it never speaks first, and writes nothing of it down
assert not (host.aloud or host.shown or host.asked or host.logged or host.known), "it spoke up by itself"
do("stop")
host.live = True
begin()
do("stop")
assert len(host.known) == 2 and not any("kitchen" in x or "cup" in x for x in host.known), host.known
begin()
a.close()
assert real.plan is None and [p.name for p in real.host.data.rglob("*")] == []
print("ok")
