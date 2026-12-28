"""Two things that lab/bench.py found. A window that is only brought up on the way does not end the job, and a name that answers a question is not a row to press.

    python lab/going_test.py        with a stand-in for the model. No window
"""
import sys
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import pilot, native, surf
import across  # noqa: F401  Bind the planner's Windows imports before replacing native.u.
good = []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else str(seen)[:400])


class Brain:
    long, name, short, slow, asking, dropped = 10 ** 9, "b", False, False, False, False
    def __init__(self, *answers): self.answers, self.asked = list(answers), []
    def ask(self, text, on_text=None, picture=None): self.asked.append(text); on_text(self.answers.pop(0) + "\n"); return dict(final="", text="")
    def drop(self): return True
    def gone(self): return False


pressed = []
def window(n, *names):
    rows = {i: dict(role="ListItem", label=x, selected=False) for i, x in enumerate(names)}
    w = Fake(at=dict(window_id=n, pid=1), rows=rows, text=" ".join(names), title=f"w{n}", app="x.exe", options={}, blind=False, snapshot=1, describe=lambda: f"Window {n}" + "".join(f" {i} pressed" for i in pressed), holds=lambda c: False)
    w.read = lambda: w; return w
people, letter = window(1, "Kim Adler, Monday", "Kim Osei, Wednesday"), window(2, "A letter")
desk = Fake(describe=lambda w: "", current=lambda: people, view=lambda n, show=False: shown.append(show) or letter, has=lambda name: False, running=lambda name: None, elsewhere=lambda *a: None, seen={})
native.u = Fake(IsWindow=lambda h: True); shown = []


def ready(*answers):
    pressed.clear(); shown.clear(); l = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), Brain(*answers), lambda *a: False)
    l.act = lambda step, w: (pressed.append(step["id"]), l.steps.append(dict(step, ms=1))); return l


look_it_up, finish = '{"do":"window","window":2,"say":"Opening the letter."}', '{"do":"done","expect":[],"say":"Filled in."}'
l = ready(look_it_up, finish); r = l.run("Fill in this claim from the letter.", people, 8, desk)
check("a window on the way does not end the job", len(l.brain.asked) == 2 and r["say"] == "Filled in.", (r, shown))
l = ready(look_it_up, finish, finish); r = l.run("Fill in this claim from the letter and save it.", people, 8, desk)
check("nor does \"done\" when nothing was saved yet: it is asked about that, once", len(l.brain.asked) == 3 and "save it" in str(l.brain.asked[2]) and r["say"] == "Filled in.", (r, l.brain.asked[2:]))
for goal in ("Zeig mir den Brief", "I need the letter up here"):         # other words for the same: one more turn, but it is on his screen at once, and saying it twice is enough
    l = ready(look_it_up, look_it_up); r = l.run(goal, people, 8, desk); check(f"{goal!r} shows it at once and ends when it says so again", len(l.brain.asked) == 2 and r["say"] == "Opening the letter." and shown == [True, True], (r, shown))
for goal in ("Show me the letter", "okay, can you go back to the letter", "Switch to the letter please", "Let me get back to the letter"):
    l = ready(look_it_up); r = l.run(goal, people, 8, desk); check(f"{goal!r} ends there, at once", len(l.brain.asked) == 1 and r["say"] == "Opening the letter." and shown == [True], (r, shown))

l = ready(); r = l.run("Kim Osei.", people, 8, desk); check("a name by itself is still pressed without the model", pressed == [1] and not l.brain.asked, (r, pressed))
l = ready('{"do":"ask","say":"Which Kim?"}', '{"do":"answer","say":"Three seats for Kim Osei."}', '{"do":"answer","say":"no"}')
r = l.run("Change Kim's seats to three.", people, 8, desk); r = l.run("Kim Osei.", people, 8, desk, ["user: Change Kim's seats to three.", "assistant: Which Kim?"])
check("but not when it answers a question", not pressed and r["say"] == "Three seats for Kim Osei.", (r, pressed))
r = l.run("Kim Osei.", people, 8, desk); check("and once that is settled it is pressed again", pressed == [1], (r, pressed))

# Stop can win while an answer is already on its way, or the provider
# can break off. Neither gives a bare corrected name permission to click.
for late in (True, False):
    l = ready('{"do":"ask","say":"Which Kim?"}', '{"do":"answer","say":"Three seats for Kim Adler."}')
    goal = "Change Kim's seats to three."
    talk = ["user: " + goal, "assistant: Which Kim?"]
    l.run(goal, people, 8, desk)
    ask = l.brain.ask
    def interrupted(text, on_text=None, picture=None):
        l.halted = True
        if not late:
            raise RuntimeError("request cancelled")
        on_text('{"do":"answer","say":"Late answer."}\n')
        return dict(final="", text="")
    l.brain.ask = interrupted
    r = l.run("Kim Osei.", people, 8, desk, talk)
    check(f"Stop suppresses the answer (late={late})", r["status"] == "stopped" and "Late answer" not in r["say"] and not pressed, r)
    l.brain.ask = ask
    r = l.run("Kim Adler.", people, 8, desk, talk)
    check(f"the new name still answers the question (late={late})", not pressed and r["say"] == "Three seats for Kim Adler." and "Which Kim?" in l.brain.asked[-1], (r, pressed))
    pressed.clear()
    l.run("Click Kim Osei.", people, 8, desk)
    check(f"an explicit click still works (late={late})", pressed == [1], pressed)

for goal, answers in (("What is new over there?", ('{"do":"go","url":"https://news.example/a"}', '{"do":"answer","say":"no"}')), ("Go to youtube.", ())):
    l = ready(*answers)
    def slow(*a): l.halted = True; raise pilot.Stop("he said stop while the page was on its way")
    desk.go = slow; r = l.run(goal, people, 8, desk); check(f"{goal!r}, and he says stop while the page loads: it is stopped, and not a failure", r and r["status"] == "stopped" and len(l.brain.asked) == len(answers[:1]), (r, l.brain.asked))
def slides(press):
    """A browser whose row of tabs moves while one is pressed, as when another tab is just opening: the neighbour comes up."""
    rows = [dict(id=i, role="TabItem", label=x, selected=not i, web=False) for i, x in enumerate(("Inbox", "Invoice - Northbank Billing", "Weather"))]; asked = []
    def on(n): [r.__setitem__("selected", r["id"] == n) for r in rows]
    p = Fake(tap=1, visit=1, tabs=rows, body=[], rows={r["id"]: r for r in rows}, labels=[], options={}, at=dict(window_id=1, pid=1), url="https://a.test/", title="Inbox", text="Inbox", app="chrome.exe", blind=False, snapshot=1, canvas=None, describe=lambda: "", click=lambda t: on(press(t)), select=lambda t: (asked.append(t["id"]), on(t["id"])))
    p.read = p.steady = p.glance = lambda: p; return p, asked, lambda: next(r["id"] for r in rows if r["selected"])
for name, press, want in (("it comes up", lambda t: t["id"], []), ("the row slid, and its neighbour came up", lambda t: 2, [1])):
    p, asked, on = slides(press); l = ready(); r = l.run("go to the billing tab", p, 8, desk, quick=True); check(f"a tab by its name: {name}", on() == 1 and asked == want and r["status"] == "done" and r["say"].startswith("Done"), (on(), asked, r))
    p, asked, on = slides(press); surf.Surf(Fake()).show(p, p.tabs[1]) if on() == 0 else 0; check(f"  also where a tab is looked for by what is on it: {name}", on() == 1 and asked == want, (on(), asked))
went = []; desk.go = lambda url, *a: went.append(url) or letter; seen = []; real, pilot.envelope.where = pilot.envelope.where, lambda url, *a: seen.append(url) or ""
for url, want in (("https://shop.example/search?q=red shoes", "https://shop.example/search?q=red%20shoes"), ("shop.example/away?to=https://news.example/a", "https://shop.example/away?to=https://news.example/a")):
    went.clear(); seen.clear(); l = ready('{"do":"go","url":"%s","say":"There."}' % url); r = l.run("Look for red shoes in that shop", people, 8, desk); check(f"what is judged is what is opened: {url}", went == seen == [want], (went, seen, r))
pilot.envelope.where = real
def torn(*a): raise pilot.knobs.COMError(-2147220991, "gone", (None,) * 5)
desk.go = torn; l = ready('{"do":"go","url":"https://news.example/a"}', '{"do":"fail","say":"It went away."}'); r = None
try: r = l.run("What is new over there?", people, 8, desk)
except pilot.knobs.COMError as e: r = repr(e)
check("a window that goes away in the middle of going there is told to the brain, and ends nothing", isinstance(r, dict) and r["say"] == "It went away." and len(l.brain.asked) == 2, r)
# "Which address?" "The second one." In front is a page whose second post would open
feed, opened = window(3, "Home"), []; feed.__dict__.update(tap=lambda *a: None, glance=lambda: feed, url="https://x.com/home", tabs=[], body=[dict(id=n, role="Hyperlink", label=f"Post {n}", value=f"https://x.com/ada/status/10{n}", selected=False) for n in range(3)])
def second(asked): l = ready(); l.window, l.open, l.goal, l.later = feed, asked, "The second one.", lambda hit, *a: opened.append(hit.name); opened.clear(); l.reflex("The second one.", 0, desk); return opened
check("the second one of a page is opened at once", second(False) == ["Post 1"], opened); check("but not when it answers a question", not second(True), opened)
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
