"""A question for the thinker is put to it as soon as the planner's step is there, not when the planner's whole answer is over. No model, no window.    python lab/handedon_test.py [slow]"""
from here import ROOT
import json, sys, time; sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
from types import SimpleNamespace as Fake
import pilot

bad = []
def check(name, ok, got=""): print("PASS" if ok else "FAIL", name, "" if ok else got); ok or bad.append(name)


class Planner:
    """Its step is there after `first` seconds, and it writes on for `rest` more."""
    long, name, slow, asking, dropped, careful = 10 ** 9, "b", False, False, False, False
    def __init__(b, first=.1, rest=.3, step=None, breaks=False): b.first, b.rest, b.step, b.breaks, b.spans, b.drops = first, rest, step or dict(do="think", needs="window"), breaks, [], 0
    def gone(b): return False
    def drop(b): b.drops += 1; return True
    def ask(b, prompt, feed, picture=None):
        start = time.perf_counter(); time.sleep(b.first)
        b.fed = time.perf_counter()
        feed(json.dumps(b.step) + "\n"); time.sleep(b.rest / 2)
        if b.breaks: b.spans.append((start, time.perf_counter())); raise RuntimeError("it broke off")
        feed('{"do":"click","id":1}\n'); time.sleep(b.rest / 2); b.spans.append((start, time.perf_counter()))
        return dict(final="", text="")


def made(brain):
    window = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="", app="x.exe")
    l = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), brain, lambda *a: False)
    l.reflex, l.pointed, l.did = (lambda *a, **k: None), (lambda g: ""), []
    l.act = lambda step, w, *_: l.did.append(step)
    def ask(goal="should I hire an editor"):
        t = time.perf_counter(); r = l.run(goal, window, desktop=Fake(describe=lambda w: "", current=lambda: None)); return r, time.perf_counter() - t
    return l, ask


if "slow" in sys.argv:          # the times of a real call: how long until the thinker is asked, and until its first word 600 ms later
    took = sorted(made(Planner(.7, .3))[1]()[1] for _ in range(7))[3]
    print(f"thinker asked after {1000 * took:.0f} ms, its first word after {1000 * took + 600:.0f} ms"); sys.exit()

b = Planner(); l, ask = made(b); r, took = ask()
# A cold first window read precedes the planner. The handoff must still
# beat its next line, with the original answer continuing in the background.
handoff = time.perf_counter() - b.fed
check("the step is handed on at once", r["status"] == "think" and handoff < b.rest / 2 and l.busy.locked(), (r, took, handoff))
check("with what it needs", r["needs"] == "window", r)
check("the planner is not cut off, so it remembers what it wrote", b.drops == 0, b.drops)
r, took = ask("and a second one"); check("the next question waits until the first answer is over", len(l.did) == 0 and b.spans and took > .3, took)
time.sleep(.5); check("two answers never run at once", len(b.spans) == 2 and b.spans[1][0] >= b.spans[0][1], b.spans); check("what stood behind the step is never done", l.did == [], l.did)
b = Planner(breaks=True); l, ask = made(b); r, took = ask(); time.sleep(.3)
check("an answer that breaks off behind the step changes nothing", r["status"] == "think" and not l.busy.locked(), r)
b = Planner(step=dict(do="fail", say="no")); l, ask = made(b); r, took = ask(); check("every other ending still waits for the whole answer", r["status"] == "fail" and took > .39, (r, took))
print("good" if not bad else "not good"); sys.stdout.flush(); import os; os._exit(bool(bad))
