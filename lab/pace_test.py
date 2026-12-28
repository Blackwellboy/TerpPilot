"""How long from the end of his last word until something is done? The part of it that this program itself takes: no sound, no model, no window.

    python lab/pace_test.py        about ten seconds. Milliseconds since his last word

The real session, its rules for when he is done and the real planner loop. This PC's ears have the words 256 ms after the last one, which is the quiet they
wait for, and the brain needs 50 ms for its first step. So what is over those two is waiting on purpose, or time lost. The limits are nearly half
a second above what a PC needs, and each of them gets three tries, because a busy PC runs everything late: they are there for somebody who by accident
makes him wait half a second longer, not for a few milliseconds. A - is for what does not come: a short command asks no brain, and after a pause the job runs already.
"""
import statistics, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import pauses_test, reflex

EAR, THINK, TIMES = .256, .05, 5
ROWS = {n: dict(id=n, role=("Button", "Edit", "Text")[n % 3], label=f"Order {n} for customer {n % 17}", value="") for n in range(300)}       # a window with something in it


def paced_call(kind):
    """A call where the time of each thing that happens is kept."""
    c = pauses_test.Call(("zzz", "zzz"), kind, think=THINK); t, c.at = c.terppilot, {}
    first = lambda what: c.at.setdefault(what, time.perf_counter())
    run, ask, act = t.run, t.brain.ask, t.act
    window = c.s.desktop.current(); window.rows, window.describe = ROWS, lambda: "\n".join(f"{i} {r['role']} {r['label']}" for i, r in ROWS.items())
    def short(goal, *a, **k):                   # what needs no model: the real rules say whether it is that, and pressing it takes no time here
        if not reflex.shaped(reflex.gist(goal)): return None
        first("act"); t.steps.append(dict(do="click", id=1, ms=0)); return dict(status="done", say="Done.", steps=t.steps, calls=0, repairs=0, first_action_ms=1, total_ms=1, focus_ms=0, quick=True)
    t.reflex = short
    t.run = lambda *a, **k: (first("job"), run(*a, **k))[1]
    t.brain.ask = lambda *a, **k: (first("ask"), ask(*a, **k))[1]
    t.act = lambda *a, **k: (first("act"), act(*a, **k))[1]
    return c


def pace_of(kind, *said):
    """Says it, with 0.8 s of quiet between the parts, and gives when each thing happened, counted from his last word."""
    c = paced_call(kind); time.sleep(.02)
    for n, text in enumerate(said):
        if n: time.sleep(.8 - EAR); c.at.clear()                                # what counts is what comes of all of it
        now = time.perf_counter(); ended = now - EAR
        (c.s.turn_here if kind == "local" else c.s.here)(text, ended - .2, ended)
    end = time.perf_counter() + 2.5
    while "act" not in c.at and time.perf_counter() < end: time.sleep(.002)
    c.s.state = "over"; return {k: 1000 * (c.at[k] - ended) for k in ("job", "ask", "act") if k in c.at}


JOBS = [       # name, whose voice, what he says, and at most how many milliseconds until the job starts, the brain is asked and something is done
    ("a short command, live voice", "chatgpt", ["Next tab."], 700, None, 700),
    ("a short command, local voice", "local", ["Next tab."], 780, None, 780),
    ("an order", "local", ["Send the invoice to Karen."], 700, 700, 840),
    ("an order with a pause in it", "local", ["Send the invoice.", "To Karen."], None, 700, 840)]
if __name__ == "__main__":
    print(f"{'milliseconds after his last word':34}{'job starts':>12}{'brain asked':>13}{'first act':>12}"); bad = []
    for name, kind, said, *most in JOBS:
        for _ in range(3):
            got, mid, late = [pace_of(kind, *said) for _ in range(TIMES)], {}, []
            for k, limit in zip(("job", "ask", "act"), most):
                seen = [g[k] for g in got if k in g]; mid[k] = statistics.median(seen) if len(seen) > TIMES // 2 else None
                if limit and (mid[k] is None or mid[k] > limit): late.append(f"{name}: {k} after {mid[k] and round(mid[k])} ms, and {limit} is the most")
            if not late: break
        bad += late
        print(f"{name:34}" + "".join(f"{'-' if mid[k] is None else round(mid[k]):>{w}}" for k, w in (("job", 12), ("ask", 13), ("act", 12))), flush=True)
    print(*bad, sep="\n") if bad else print("pace: all good"); sys.stdout.flush(); __import__("os")._exit(bool(bad))
