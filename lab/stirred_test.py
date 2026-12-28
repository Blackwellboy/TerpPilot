"""Waiting for his last word while the brain writes: a step that is there wakes it, it never spins, and it leaves the proof of the steps alone. No model, no window.    python lab/stirred_test.py"""
from here import ROOT
import sys, threading, time; sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import ast, queue
from pathlib import Path
from types import SimpleNamespace as Fake
import app, pilot

bad = []
def check(name, ok, got=""): print("PASS" if ok else "FAIL", name, "" if ok else got); ok or bad.append(name)


class Brain:
    long, name, slow, asking, dropped = 10 ** 9, "b", False, False, False
    def ask(self, prompt, on_text=None, picture=None): on_text('{"do":"click","id":1}\n'); return dict(final="", text="")


def looks(change, wait=.5):
    """How often wait() looks in so many seconds, and what change(head) did to it."""
    head, seen = app.Head("a"), []
    threading.Timer(wait, head.over, ("a",)).start(); change(head); head.wait("a", lambda: False, lambda: seen.append(time.perf_counter()) or getattr(head, "due", None))
    return seen


# the host's own proof of what it did was once replaced by this wake-up, and then no spoken request was proven any more
l = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), Brain(), lambda *a: False); asked = []
l.landed = lambda: asked.append(threading.current_thread())
l.steps, l.served, l.sound = [dict(do="scroll")], 1, (0, 0, 0)
check("one step that was seen to work is proven", l.arrived() is True, l.arrived()); asked.clear()
s = app.Session.__new__(app.Session); s.terppilot, s.alone, s.head = l, True, None; s.rested = lambda head: None; s.push = lambda **k: None
head = app.Head("a"); head.over("a"); s.all_said(head, "a", Fake(start=lambda: None))
check("and still is after a spoken request", l.arrived() is True, l.arrived()); asked.clear()
l.window, l.sent = Fake(painted=None), 0; lines = queue.Queue(); head.stirred = False; l.think("x", lines)
first = lines.get(); check("a step that is written wakes the one who waits", head.stirred and first[0] == "step", first); check("and looks at no window meanwhile", not asked, asked)
twice = [f"{f.name} {c.name}.{k}" for f in (Path(ROOT) / "app.py", Path(ROOT) / "pilot.py") for c in ast.walk(ast.parse(f.read_text(encoding="utf-8"))) if isinstance(c, ast.ClassDef)
         for names in [[n for b in c.body for n in ([b.name] if isinstance(b, ast.FunctionDef) and not b.decorator_list else [t.id for t in b.targets if isinstance(t, ast.Name)] if isinstance(b, ast.Assign) else [])]] for k in set(names) if names.count(k) > 1]
check("no name stands for two things in one class", not twice, twice)

check("news from before the wait is not lost", min(looks(lambda h: h.stir())) and len(looks(lambda h: h.stir())) >= 2)
n = len(looks(lambda h: None)); check("nothing new: 20 looks a second", n <= 12, n)
n = len(looks(lambda h: setattr(h, "due", time.perf_counter() - 5))); check("a moment that is long over does not make it spin", n <= 600, n)
for _ in range(3):                          # a busy PC looks late now and then, and not three times running
    t = time.perf_counter(); seen = looks(lambda h: setattr(h, "due", t + .12)); hit = any(0 <= x - t - .12 < .02 for x in seen)
    if hit: break
check("it looks at the moment that was named", hit, [round(x - t, 3) for x in seen][:9])
print("good" if not bad else "not good"); sys.stdout.flush(); import os; os._exit(bool(bad))
