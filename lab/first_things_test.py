"""What is got ready ahead of need waits until the planner is up, one after the other, and what he asks for never waits. No model, no window, no sound.

    python lab/first_things_test.py
"""
import os, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
os.environ.setdefault("TERPPILOT_DATA", tempfile.mkdtemp(prefix="first-things-"))
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import draw, host as hosts, strokes, workers
bad, began, now, most, lock = [], [], 0, 0, threading.Lock()


def check(name, ok, seen=""): print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True); ok or bad.append(name)
def until(ok, wait=20):
    end = time.time() + wait
    while time.time() < end and not ok(): time.sleep(.01)
    return bool(ok())


def starts(what, seconds=.3):
    """A program that needs its time to start. Counts how many do so at once."""
    global now, most
    with lock: began.append(what); now += 1; most = max(most, now)
    time.sleep(seconds)
    with lock: now -= 1


class Brain:
    long, dropped = 10 ** 6, False
    def __init__(self, role, system): self.role = role
    def warm(self): starts("mind"); return self
    def gone(self): return False
    def ask(self, text, on_text=None, picture=None): return "answer"
    def kill(self): pass
    close = kill


class Agent:                                    # as Claude in workers.py: it is there at once, and ready a little later
    n, p = 1, Fake(poll=lambda: None)
    def __init__(self): self.ready = threading.Event(); threading.Thread(target=lambda: (starts("agent"), self.ready.set()), daemon=True).start()
    def close(self): pass


hosts.make = lambda role, system, setup=None: Brain(role, system)
workers.Workers.hatch, workers.Workers.recall, workers.toolbox = lambda team: Agent(), lambda team: None, lambda: None


def begin(**more):
    """The three add-ons on the real host, with a session that has no planner yet."""
    global most
    began.clear(); most = 0; none = lambda *a, **k: None
    s = Fake(**dict(dict(push=none, log=none, approve=none, hands=None, desktop=None, data=Path(os.environ["TERPPILOT_DATA"]), terppilot=None), **more)); h = hosts.Host(s)
    h.addons.update(draw=draw.Draw(h), strokes=strokes.Strokes(h), workers=workers.Workers(h))
    return s, h


def shut(h): h.draw.closed = h.strokes.closed = h.workers.closed = True


s, h = begin(); time.sleep(1.5)
check("nothing starts beside the planner", not began, began)
check("the tools of the agents do not wait for it", h.workers.tools.is_set())
s.terppilot = Fake()
check("once it is up, the three get ready", until(lambda: len(began) == 3 and not now) and sorted(began) == ["agent", "mind", "mind"], began)
check("one after the other", most == 1, most)
check("and they are the right ones", h.minds["deep"].real and h.minds["chart"].real and len(h.workers.warm) == 1 and not h.minds["art"].real)
shut(h)

s, h = begin(); t = time.perf_counter(); h.brain("deep").ask("a drawing"); took = time.perf_counter() - t
check("a drawing that is asked for early starts its mind at once", took < 1 and began == ["mind"], (took, began))
one = h.workers.take(); check("and so does a job for an agent", isinstance(one, Agent) and until(lambda: began == ["mind", "agent"]), began)
s.terppilot = Fake(); until(lambda: h.minds["chart"].real and h.workers.warm); time.sleep(.5)
check("that mind is not started a second time", began.count("mind") == 2, began)
shut(h)

s, h = begin()
with h.turn:                                    # something is getting ready just now, and takes long
    s.terppilot = Fake(); time.sleep(.3); t = time.perf_counter(); h.brain("deep").ask("a drawing"); took = time.perf_counter() - t; shut(h)       # closed in here, so that nothing of this one starts in the next
check("nor does it wait for the turn of another", took < 1, took)

before = threading.active_count(); s, h = begin(); shut(h); h.workers.todo.put(None)
check("closed before the planner came: nobody goes on waiting", until(lambda: threading.active_count() <= before, 5), threading.enumerate())
s.terppilot = Fake(); time.sleep(.5); check("and nothing starts any more", not began, began)

s, h = begin()
with h.turn: s.terppilot = Fake(); time.sleep(.3); shut(h)
time.sleep(.5); check("closed while they stand in line: nothing starts either", not began, began)

was, hosts.time = hosts.time, Fake(monotonic=iter(range(0, 10 ** 6, 200)).__next__, sleep=time.sleep, time=time.time, perf_counter=time.perf_counter)
try: s, h = begin(); time.sleep(2)
finally: hosts.time = was
s.terppilot = Fake(); time.sleep(.5); check("a planner that never comes: they give up", not began, began)
shut(h)

s = Fake(push=None, log=None, approve=None, hands=None, desktop=None, data=None); did = []
hosts.Host(s).when_up(lambda: did.append(1), lambda: False); check("a session that knows of no planner is not waited for", did == [1])
began.clear(); mind = Fake(warm=lambda: starts("mind")); plain = Fake(brain=lambda kind: mind, push=lambda **k: None, log=lambda *a, **k: None, data=os.environ["TERPPILOT_DATA"])
d, p, team = draw.Draw(plain), strokes.Strokes(plain), workers.Workers(plain)
check("nor does a host without all this stop them", until(lambda: len(began) == 3), began)

print(f"{len(bad)} wrong" if bad else "all good"); sys.stdout.flush(); os._exit(bool(bad))
