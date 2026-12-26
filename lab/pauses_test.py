"""He stops to think in the middle of a request. Is it still one request, whichever voice is on?

    python lab/pauses_test.py [names]

The real session and the real planner loop, with a brain that follows a script and a window that only counts what was done. What the microphone, this PC's
ears and the voice service would send comes at the times they really take. No sound, no model, no window. About a minute.
"""
import json, os, queue, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src")); sys.stdout.reconfigure(encoding="utf-8")
import app, pilot, words

EAR, LAG = .26, 1.1             # seconds from his last word until this PC's ears have it, and until the voice service has


class Brain:
    """Needs `think` seconds for its first step and `pace` for each one after it. The number of the control says what it was told: 1 for the first half alone, 2 for all of it, 3 for the rest alone."""
    long, name, slow = 10 ** 9, "b", False
    def __init__(b, call): b.call, b.asked, b.dropped = call, [], False
    def gone(b): return False
    def drop(b): b.dropped = True; return True
    def ask(b, prompt, feed, picture=None):
        b.asked.append(prompt); b.dropped, c = False, b.call
        has = [all(w in words.clean(c.terppilot.goal) for w in words.clean(x)) for x in c.halves]
        for n in range(c.steps + 1):
            end = time.perf_counter() + (c.pace if n else c.think)
            while time.perf_counter() < end and not b.dropped: time.sleep(.01)
            if b.dropped: break
            feed((json.dumps(dict(do="click", id=(1 if not has[1] else 2 if has[0] else 3))) if n < c.steps else '{"do":"answer","say":"ok"}') + "\n")
        return dict(final="", text="")


class Call:
    def __init__(c, halves, kind="chatgpt", think=.9, steps=1, pace=.4, ears=True):
        c.halves, c.think, c.steps, c.pace, c.did, c.kind, c.log = halves, think, steps, pace, [], kind, []
        s = c.s = app.Session.__new__(app.Session)
        s.odd, s.ringing = {}, False
        c.terppilot = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), Brain(c), lambda *a: False)
        c.terppilot.act = lambda step, w, *_: (c.terppilot.check(), c.did.append((c.now(), step["id"], c.terppilot.goal)), c.terppilot.steps.append(dict(step, ms=1)))
        c.terppilot.reflex, c.terppilot.pointed = (lambda *a, **k: None), lambda g: ""
        window = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="", app="x.exe")
        s.push, s.log, s.terppilot, s.desktop = (lambda **m: None), (lambda k, **f: c.log.append((c.now(), k, f))), c.terppilot, Fake(current=lambda: window, describe=lambda w: "")
        s.voice = Fake(say=lambda t: None, know=lambda t: None, hush=lambda: False, kind=kind, sure=True); s.alone = kind == "local"
        s.jobs, s.pending, s.answered, s.active, s.state, s.epoch, s.goals, s.thinker = queue.Queue(), None, 0.0, None, "live", 1, 0, None
        s.ears = Fake(talking=False, since=0.0, level=.08, peak=.08, model=ears or None); s.lane, s.asking, s.outcome, s.asked = threading.RLock(), threading.Lock(), None, (0.0, 0.0)
        s.host = Fake(stop=lambda: None, busy=lambda: False, heard=lambda t: None, noted=lambda g, r: None, shown=0, doing=lambda t: False, addons={}, around=lambda: "", owner=lambda do: None)
        s.quiet, s.moved, s.file, s.last, s.tell_front, s.head, s.mode, s.opened = None, 0, None, None, lambda: None, None, "", 0.0
        s.forget(); c.zero = time.perf_counter(); s.near = .08; c.ears = ears
        for f in (s.work, s.watch_orders): threading.Thread(target=f, daemon=True).start()

    def now(c): return round(time.perf_counter() - c.zero, 2)

    def play(c, gap, long=1.2, turns=False, level=.08, spelled=None, missed=False):
        """He says the first half, ending at 0, is quiet for `gap`, and says the second in `long` seconds. turns: the voice service takes each half for a turn of its own and passes it on by itself.
        missed: this PC's ears heard him talk and wrote nothing down, as with anything over seven seconds."""
        s, (first, second), local = c.s, c.halves, c.kind == "local"
        c.zero, end = time.perf_counter(), gap + long; at = lambda t: c.zero + t; whole = (spelled or first).rstrip(".") + " " + second
        def talk(on):
            if on: s.ears.since, s.ears.level = time.perf_counter(), level
            if c.ears: s.ears.talking = on
            if on: s.ear, s.heard_from = None, time.perf_counter()
        heard = lambda text, final: s.on_voice("heard", dict(text=text, final=final)); hand = lambda text: s.on_voice("handoff", dict(id="x", text=text, talk=[], at=0))
        listen = lambda text, a, b: (s.turn_here if local else s.here)(text, at(a), at(b))
        ev = [(gap + .06, lambda: talk(True)), (end + EAR + .02, lambda: talk(False)), (.3, lambda: setattr(s, "ear", time.perf_counter())), (end + .3, lambda: setattr(s, "ear", time.perf_counter()))]
        if c.ears: ev += [(EAR, lambda: listen(first, -1.5, 0)), (end + EAR, lambda: missed or listen(second, gap, end))]
        if not local:
            said = (spelled or first).split(); n = len(second.split())
            ev += [(max(0, LAG - .2 - 1.5 + 1.5 * (k + 1) / len(said)), lambda k=k: heard(" ".join(said[:k + 1]), False)) for k in range(len(said))]
            start = "" if turns else " ".join(said) + " "
            if turns: ev += [(LAG, lambda: heard(spelled or first, True)), (LAG + .02, lambda: hand(spelled or first))]
            ev += [(max(LAG + .1, gap + long * (k + 1) / n + LAG - .2), lambda k=k: heard(start + " ".join(second.split()[:k + 1]), False)) for k in range(n)]
            ev += [(end + LAG, lambda: hand(second if turns else whole)), (end + LAG + .1, lambda: heard(start + second, True))]
        for t, f in sorted(ev, key=lambda x: x[0]): time.sleep(max(0, at(t) - time.perf_counter())); f()
        time.sleep(max(1.5, c.think + 1) + c.steps * c.pace); c.end = end; s.state = "over"; return c


SAYS = [("Draw a chart that shows why somebody who loses his savings should not.", "try to win it back by betting."), ("Search on YouTube.", "Just like a jazz song."), ("Put on Golden Hour.", "by the brass band."), ("Find me a", "cheap flight to Oslo.")]
good, lock = [], threading.Lock()
def check(name, ok, seen=""):
    with lock: good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen, flush=True)
ids = lambda c: [i for _, i, _ in c.did]


def one_request(kind, gap, turns, halves, **more):
    c = Call(halves, kind, **more).play(gap, turns=turns); check(f"{kind}{', passed on in two' if turns else ''}, {gap} s: {halves[0][:18]} | {halves[1][:18]}", ids(c) == [2] and c.s.jobs.empty() and words.clean(c.did[0][2]) == words.clean(" ".join(halves)), (c.did, c.log))


def pauses():
    """The brain is still at it when he goes on. What happens when it was faster than he is comes further down."""
    jobs = [threading.Thread(target=one_request, args=(kind, gap, turns, halves), kwargs=dict(think=max(1.6, gap + .2))) for kind, turns in (("chatgpt", False), ("chatgpt", True), ("api", False), ("local", False)) for gap in (.4, .8, 1.2, 1.8) for halves in SAYS]
    [t.start() for t in jobs]; [t.join() for t in jobs]


def two_orders():
    """What stands by itself stays by itself."""
    for kind in ("chatgpt", "api"):
        for turns in (False, True):
            c = Call(("Add an order for a lamp.", "Open the calculator for me."), kind, think=1.6).play(1.5, turns=turns); check(f"{kind}: two orders are two, each done once", ids(c) == [1, 3], (c.did, c.log))


def after_the_first_step():
    """Some of it is done already when he goes on. Nothing is done twice, and the brain is told all of it."""
    for kind in ("chatgpt", "api", "local"):
        c = Call(("Add an order for Ada Lovelace.", "with two brass gears."), kind, think=.4, steps=3, pace=1.0).play(1.3)
        check(f"{kind}: he goes on while it works", ids(c)[0] == 1 and set(ids(c)[1:]) == {2} and len(c.terppilot.brain.asked) == 2 and "went on talking" in c.terppilot.brain.asked[1] and "click" in c.terppilot.brain.asked[1].split("already ran")[1][:80], (c.did, c.terppilot.brain.asked, c.log))


def breaks_off():
    """The brain breaks off just after he went on. What he added must not be lost with that answer."""
    c = Call(("Add an order for Ada Lovelace.", "with two brass gears."), think=.4, steps=3, pace=1.0); b = c.terppilot.brain; ask, c.terppilot.mend = b.ask, lambda e: b
    def broken(prompt, feed, picture=None):
        n = []
        def some(x):
            feed(x); n.append(x)
            if len(n) == 3 and len(b.asked) == 1: raise RuntimeError("the line is gone")
        return ask(prompt, some)
    b.ask = broken; c.play(1.3); time.sleep(2); check("the brain breaks off after he went on", ids(c)[0] == 1 and set(ids(c)[1:]) == {2}, (c.did, c.log))


def open_question():
    """A question is open while he goes on: that is no yes, and what he is asked about does not change under it."""
    c = Call(("Send Priya the report.", "with two brass gears."), think=.3); do = c.terppilot.act
    def act(step, w, *_):
        if not c.s.approve("Press Send", "the report"): raise PermissionError("Press Send: no")
        do(step, w)
    c.terppilot.act = act; c.play(1.0); p = c.s.pending; check("a question stays open while he goes on", p and not p["yes"] and not p["done"].is_set() and ids(c) == [] and not c.s.going.added, (c.did, c.log)); c.s.answer(False, "card")


def after_the_end():
    """It is done with the first half when he goes on: the rest is a request, and it is told what it belongs to."""
    for kind in ("chatgpt", "local"):
        for turns in (False, True)[:1 + (kind != "local")]:
            c = Call(("Put on Golden Hour.", "by the brass band."), kind, think=.2, pace=.05).play(2.0, turns=turns)
            check(f"{kind}: the rest comes when it is done", ids(c) == [1, 3] and "goes on after a pause" in c.terppilot.brain.asked[-1], (c.did, c.terppilot.brain.asked, c.log))


def odd_timing():
    """Long and short second halves, no ears on this PC, three parts, a short command, and a name the voice service spells its own way."""
    for name, how, turns, more in (("a long second half that this PC's ears leave out", {}, True, dict(long=7.6, missed=True)), ("a long second half in one turn", {}, False, dict(long=7.6, missed=True)),
                                   ("without ears on this PC", dict(ears=False), True, {}), ("a short second half while it thinks", dict(think=2.4), False, dict(long=.4)), ("a short second half, in turns", dict(think=2.4), True, dict(long=.4))):
        c = Call(SAYS[0], **how).play(.9, turns=turns, **more); check(name, ids(c) == [2] and words.clean(c.did[0][2]) == words.clean(" ".join(SAYS[0])), (c.did, c.log))
    c = Call(("Put on Golden Hour.", "by the brass band.")); s, z = c.s, time.perf_counter(); c.zero = z
    for wait, text, a, b in ((.26, "Put on Golden Hour.", -1, 0), (1.0, "by the brass", .8, 1.3), (.9, "band from Leeds.", 2.0, 2.4)):
        s.ears.talking, s.ears.since = True, z + a; time.sleep(max(0, z + b + EAR - time.perf_counter())); s.here(text, z + a, z + b); s.ears.talking = False
        time.sleep(max(0, z + {0: .8, 1.3: 2.0}.get(b, b) - time.perf_counter()))
    time.sleep(2); check("in three parts", [g for _, _, g in c.did] == ["Put on Golden Hour. by the brass band from Leeds."], (c.did, c.log))
    c = Call(("Write a mail to Priya.", "but don't send it."), think=1.6).play(1.0); check("what he does not want is part of it", ids(c) == [2], (c.did, c.log))
    c = Call(("Add an order for a lamp.", "Louder.")).play(1.0); check("a short command is no part of it", 2 not in ids(c), (c.did, c.log))


def other_spelling():
    s = Call(("a", "b")).s; s.state = "live"; s.jobs, s.handed = queue.Queue(), words.clean("draw a chart of why ann loses")
    s.on_voice("heard", dict(text="should never win it back", final=False)); s.on_voice("handoff", dict(id="", text="Draw a chart of why Anne loses should never win it back", talk=[]))
    s2 = [j[1] for j in list(s.jobs.queue)]; check("the rest is not thrown away as a repeat", s2 == ["should never win it back"] or s.active == "should never win it back" or "should never win it back" in s.terppilot.goal, (s2, s.active))


def noise():
    """A television after his order holds nothing up for long, and is no part of it."""
    c = Call(("Add an order for a lamp.", "the committee met on Tuesday."), think=.6); c.s.on_voice = lambda *a: None; c.play(.9, long=5, level=.015)
    check("somebody far away is not waited for", ids(c)[:1] == [1] and c.did[0][0] < 1.6 and 2 not in ids(c), (c.did, c.log))
    c = Call(("Add an order for a lamp.", ""), think=.6); c.s.here, here = (lambda text, *a: text and here(text, *a)), c.s.here; c.s.on_voice = lambda *a: None; c.play(.9, long=6)
    check("a noise without words does not hold it up", c.did and c.did[0][0] < 4, (c.did, c.log))


def stops():
    c = Call(("Add an order for Ada Lovelace.", "Stop."), think=1.6).play(1.0); check("stop is a stop", ids(c) == [], (c.did, c.log))
    c = Call(("Add an order for Ada Lovelace.", "Yes, do it."), think=1.6).play(1.0); check("a yes is no part of it", 2 not in ids(c), (c.did, c.log))


def no_later():
    """A plain order starts as soon as its first step is there: heard after .26 s, thought about for .9 s."""
    took = []
    for _ in range(5):
        c = Call(("Add an order for Ada Lovelace.", "zzz")); s = c.s; c.zero = time.perf_counter(); time.sleep(EAR); s.here(c.halves[0], c.zero - 1.5, c.zero)
        time.sleep(.6); part = lambda: s.on_voice("heard", dict(text=c.halves[0], final=False)); part(); time.sleep(1); took.append(c.did[0][0] if c.did else 9); s.state = "over"
    check(f"a plain order is not held up ({sorted(took)[2]:.2f} s after the last word)", sorted(took)[2] < 1.3, took)


def rule():
    more = ["and make it urgent", "No, make that five.", "with four shelves", "the red one", "Actually, make it 6.", "for Priya", "but only the first two", "but don't send it", "Not that one.", "do not save it", "Don't send it. Save it as a draft."]
    alone = ["Open the calculator.", "Then open the calculator.", "Is Priya in that list?", "And what time is it?", "Never mind.", "Never mind, go back.", "Cancel that and go home.", "Thanks.", "Yes.", "No.", "No, don't.", "Yes, do it.", "Okay.", "Mhm.", "Um.", "Stop.", "I'm back.", ""]
    bad = [x for x in more if not words.goes_on("Add an order for a lamp.", x)] + [x for x in alone if words.goes_on("Add an order for a lamp.", x)] + [x for x in ("red lamp", "who won the race", "open door") if not words.goes_on("Search for the", x)]
    bad += [t for t in ("Hold on, don't close it.", "Hang on, do not save it.", "Hold on a second, don't send it.") if not (words.corrects(t) and words.goes_on("Finish the form.", t))]
    check("what belongs to the sentence before", not bad, bad)


if __name__ == "__main__":
    parts = [rule, pauses, two_orders, after_the_first_step, breaks_off, open_question, after_the_end, odd_timing, other_spelling, noise, stops, no_later]
    todo = [f for f in parts if not sys.argv[1:] or f.__name__ in sys.argv[1:]]
    if pauses in todo: pauses(); todo.remove(pauses)
    crew = [threading.Thread(target=f) for f in todo]; [t.start() for t in crew]; [t.join() for t in crew]
    print(f"{sum(good)} of {len(good)}", "pauses: all good" if all(good) else "good"); sys.stdout.flush(); os._exit(not all(good))
