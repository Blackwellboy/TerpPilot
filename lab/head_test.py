"""With the local voice it thinks before it is certain that he is done talking. Nothing may be done for it until then, and nothing he adds may get lost.

    python lab/head_test.py        with a stand-in for the model. No sound, no window
"""
import os
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import app, pilot


def make(say, slow=.03):
    log = []
    class Brain:
        long, name, slow = 10**9, "b", True; asking = dropped = False
        def ask(self, text, on_text=None, picture=None):
            self.asking, self.dropped = True, False; log.append(("ask", text))
            for line in say(text):
                time.sleep(slow)
                if self.dropped: log.append(("cut",)); break
                on_text(line + "\n")
            self.asking = False; return dict(final="", text="")
        def drop(self): self.dropped = self.asking; return True
        def gone(self): return False
    done = []
    window = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="", app="x.exe")
    l = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), Brain(), lambda *a: False)
    l.act = lambda step, w: done.append(step["id"]); l.reflex = lambda *a, **k: None
    return l, window, log, done
desk = Fake(describe=lambda w: "", current=lambda: None)
good = []
steps = lambda text: ['{"do":"click","id":%d}' % i for i in (range(1, 4) if "urgent" not in text else range(7, 9))] + ['{"do":"answer","say":"ok"}']
def run(script, first="five mats", slow=.03):
    l, window, log, done = make(steps, slow); head = app.Head(first)
    l.pointed = lambda g: ""
    def talk():
        for wait, what in script:
            time.sleep(wait); what(l, head)
    threading.Thread(target=talk, daemon=True).start()
    r = l.run(first, window, 8, desk, [], head=lambda known: head.wait(known, lambda: l.halted))
    return r, [x[0] for x in log], done, log
def check(name, ok, seen):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen)
more, over = (lambda text: lambda l, h: h.more(text)), (lambda text: lambda l, h: h.over(text))
both = "five mats urgent"
for name, script, first, want in [
  ("done at once", [(.3, over("five mats"))], "five mats", (["ask"], [1, 2, 3])),
  ("he goes on while it thinks", [(.05, more(both)), (.3, over(both))], "five mats", (["ask", "cut", "ask"], [7, 8])),
  ("he goes on after it thought", [(.4, more(both)), (.3, over(both))], "five mats", (["ask", "ask"], [7, 8])),
  ("all of it comes with the end", [(.3, over(both))], "five mats", (["ask", "ask"], [7, 8])),
  ("forget it", [(.2, over(None))], "five mats", (["ask"], [])),
  ("stop", [(.05, lambda l, h: setattr(l, "halted", True))], "five mats", (["ask"], [])),
  ("the window is read while he talks", [(.3, more("five mats")), (.2, over("five mats"))], "", (["ask", "ask"], [1, 2, 3])),
  ("and he goes on after that", [(.3, more("five mats")), (.05, more(both)), (.2, over(both))], "", (["ask", "ask", "cut", "ask"], [7, 8])),
  ("it was only a cough", [(.2, over(None))], "", (["ask"], [])),
]:
    r, asked, done, log = run(script, first); check(name, (asked, done) == want, (asked, done, r))
    if not first and done == [1, 2, 3]:
        check("then the window is not sent again", "just begun" in log[0][1] and "A window." in log[0][1] and "as described before." in log[1][1] and "A window." not in log[1][1] and "five mats" in log[1][1], log)
l, window, log, done = make(steps, slow=1); head = app.Head(""); l.pointed = lambda g: ""
l.reflex = lambda goal, *a, **k: dict(status="done", say="", steps=[], quick=True) if goal == "volume up" else None
threading.Timer(.1, over("volume up"), (l, head)).start(); start = time.time()
r = l.run("", window, 8, desk, [], head=lambda known: head.wait(known, lambda: False))
check("what needs no model does not wait for the reading", time.time() - start < .5 and r and r["status"] == "done", (time.time() - start, r))
for first, script in [("", [(.2, over(both))]), ("five", [(.05, more(both)), (.2, over(both))])]:
    l, window, log, done = make(steps); head = app.Head(first); l.pointed = lambda g: ""; l.act = lambda step, w: done.append(l.goal)
    threading.Thread(target=lambda: [(time.sleep(wait), what(l, head)) for wait, what in script], daemon=True).start()
    l.run(first, window, 8, desk, [], head=lambda known: head.wait(known, lambda: False))
    check(f"a step knows all he said, begun with {first!r}", done == [both] * 2, done)         # a drawing goes to Paint because of these words
rows = ["Window: x"] + ['{"id": %d, "name": "row %d"}' % (i, i) for i in range(40)]
now = rows[:7] + ['{"id": 6, "name": "row six"}'] + rows[8:]
told = pilot.changes("\n".join(rows), "\n".join(now))
check("only what changed is told", told and "row six" in told and "row 6" not in told and "row 7" not in told, told)
check("nothing changed", pilot.changes("a\nb", "a\nb") == "The window is as described before.", "")
l, window, log, done = make(steps); l.pointed = lambda g: ""; window.describe = lambda: "A window." + "\nrow" * 1200
ask = lambda goal: (l.run(goal, window, 8, desk, []), log[-1][1])[1]
first, second = ask("five mats"), ask("five mats"); l.brain.cut = 1; third, fourth = ask("five mats"), ask("five mats"); l.sent += 40000; fifth = ask("five mats"); l.brain.slow = False; sixth = ask("five mats")
check("a second request in the same window does not send it again", "A window." in first and "A window." not in second and "as described before" in second, (first, second))
check("but it does when the brain forgot something, after a long talk, and always for a quick one", ["A window." in x for x in (third, fourth, fifth, sixth)] == [True, False, True, True], (third, fourth, fifth, sixth))
# he says stop while the brain is in the middle of a line
l, window, log, done = make(lambda text: ['{"do":"click","id":1}', '{"do":"cli'])
class Half:
    long, name, slow, asking, dropped = 10**9, "b", False, False, False
    def __init__(self): self.asked = 0
    def ask(self, text, on_text=None, picture=None):
        self.asked += 1; self.asking, self.dropped = True, False; on_text('{"do":"click","id":1}\n{"do":"cli')
        while not self.dropped and self.asked < 2: time.sleep(.01)
        self.asking = False; return dict(final="", text="")
    def drop(self): self.dropped = self.asking; return False
l.brain = Half(); threading.Timer(.3, lambda: (setattr(l, "halted", True), l.brain.drop())).start()
r = l.run("press it", window, 4, desk, []); time.sleep(.1)
check("after a stop nothing more is asked", r["status"] == "stopped" and l.brain.asked == 1 and done == [1], (r["status"], l.brain.asked, done))
# saving adds a row, and then every control below it has another number
orders = lambda *names: {i: dict(role=r, label=n, value=v) for i, (r, n, v) in enumerate([("ListItem", n, None) for n in names] + [("Button", "New order", None), ("Edit", "Customer", "Ada"), ("Edit", "Quantity", "2")])}
class Form:
    at, title, app = dict(window_id=1), "", "x.exe"
    def __init__(self): self.rows, self.text = orders("Maya"), ""
    def read(self): return self
    def describe(self): return "A window."
    holds = pilot.Window.holds
def saved(rows, *checks):
    l, _, _, _ = make(lambda text: ['{"do":"click","id":1}', pilot.json.dumps(dict(do="done", say="Saved.", expect=list(checks)))] if "Problem" not in text else ['{"do":"fail","say":"not saved"}'])
    form = Form(); form.rows[2]["value"] = form.rows[3]["value"] = ""; l.act = lambda step, w: setattr(form, "rows", rows)
    return l.run("add an order for Ada", form, 4, desk, [])["status"]
check("a check still finds its field after a new row moved it", saved(orders("Maya", "Ada"), {"id": 2, "value": "Ada"}, {"id": 3, "value": "2"}) == "done", "")
check("and still says no when that field is wrong", saved(orders("Maya", "Ada"), {"id": 2, "value": "Grace"}) == "fail", "")
twice = orders("Maya", "Ada"); twice[9] = dict(role="Edit", label="Customer", value="Ada")
check("or when two fields could be meant", saved(twice, {"id": 2, "value": "Ada"}) == "fail", "")
# somebody selects another row while a yes is asked for: the yes does not count, and the next one may not be for the wrong row
class List(Form):
    snapshot, blind = 1, False
    def __init__(self): self.rows, self.text = {**{i: dict(role="ListItem", label=n, selected=False) for i, n in enumerate(("Maya", "Priya"))}, 2: dict(role="Button", label="Delete order")}, ""
    def describe(self): return str(self.rows)
    def pick(self, at): [r.update(selected=i == at) for i, r in self.rows.items() if i < 2]
forms, asked, pressed = List(), [], []
def approve(what, chosen):
    asked.append(chosen)
    if len(asked) == 1: forms.pick(0)
    return True
def press(name, element_token=None, **k):
    n = int(element_token.split(":")[1]); pressed.append((n, [r["label"] for r in forms.rows.values() if r.get("selected")]))
    if n < 2: forms.pick(n)
    return dict(ok=True, ms=1, data={}, image=None, text="")
l = pilot.TerpPilot(Fake(call=press), l.brain, approve); real_kind, pilot.native.kind = pilot.native.kind, lambda w: ""
l.steps, l.served, l.waited = [], 0, 0; do = lambda n: l.act(dict(do="click", id=n), forms)
def told(n):
    try: do(n)
    except pilot.Stop as e: return str(e)
do(1); first, second = told(2), told(2); do(1); third = told(2)
check("a yes for a row that is no longer selected does not count", "approval was dropped" in first and asked[0] == ["Priya"], (first, asked))
check("and another row is not asked about by mistake", second and '"Maya"' in second and '"Priya"' in second and third is None and asked == [["Priya"], ["Priya"]] and [p for p in pressed if p[0] == 2] == [(2, ["Priya"])], (second, third, asked, pressed))
pilot.native.kind = real_kind
check("another window is told in full", pilot.changes("\n".join(rows), "\n".join(["Window: y"] + rows[1:])) is None and pilot.changes("\n".join(rows), "\n".join(rows[:1] + [r.replace("row", "line") for r in rows[1:]])) is None, "")
print(f"{sum(good)}/{len(good)}", flush=True)
os._exit(not all(good))
