"""Pretend windows only: nothing of the user's is pressed."""
import sys
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import Window, load

a, host = load(__file__)


def box(label, on=False, **more):
    return dict(role="CheckBox", label=label, selected=on, **more)


def state(w):
    return {r["label"]: r["selected"] for r in w.rows.values() if r["role"] == "CheckBox"}


def do(w, **step):
    """What is said, or what went wrong, and how many presses it took."""
    n = len(host.steps)
    try:
        said = a.serve(dict(step, do="boxes"), w)
    except (RuntimeError, PermissionError) as e:
        said = f"went wrong: {e}"
    return said, len(host.steps) - n


# all of them, and only those that were not so already
w = Window("Days", box("Monday"), box("Tuesday", True), box("Wednesday"), dict(role="Button", label="Save"))
assert do(w, to="on") == ("Ticked 2 boxes.", 2) and set(state(w).values()) == {True}
assert do(w, to="on") == ("Nothing to do: all that I may change are ticked already.", 0)
assert do(w, to="off", but=["tuesday"]) == ("Cleared 2 boxes.", 2) and state(w) == dict(Monday=False, Tuesday=True, Wednesday=False)
assert do(w, to=True, **{"with": "Monday"}) == ("Ticked 1 box.", 1) and not state(w)["Wednesday"]
assert all(s["do"] == "click" for s in host.steps) and not host.asked, "TerpPilot asks where it is needed, not the add-on"
assert a.way_back(dict(do="boxes")) == {}, "TerpPilot takes back presses itself, and both together would turn them twice"

# a name that is not there, or a step that makes no sense, changes nothing
w = Window(box("Marketing", True), box("Necessary", True), box("Mon", True))
for step in (dict(to="off", but=["Nessessary"]), {"to": "off", "with": ["Monday"]}, dict(to="off", but=[1]), dict(to="off", but={"a": 1}), dict(to="maybe"), dict(), dict(to=None), dict(to="off", but=["mark"])):
    said, n = do(w, **step)
    assert said.startswith("went wrong") and not n and all(state(w).values()), (step, said)
assert "no window" in do(None, to="on")[0] and "no check boxes" in do(Window("Hi"), to="on")[0]

# what it leaves alone, and says so
w = Window(box("Select all"), box("News"), box("I agree to the terms"), box("Locked", enabled=False), box("Half", None), box(""))
said, n = do(w, to="on")
assert n == 1 and state(w) == {"Select all": False, "News": True, "I agree to the terms": False, "Locked": False, "Half": None, "": False}, state(w)
assert said == "Ticked 1 box. I left I agree to the terms to you, because that agrees to something. 1 box cannot be changed here. 1 box did not say whether it is ticked. 1 box without a name I left alone.", said
assert do(Window(box("All day")), to="on")[1] == 1, "that is no box for all the others"

# a box that does not take it, a no, one that turns others, a stop in the middle
w, host.trouble = Window(box("A"), box("B")), True
assert do(w, to="on") == ("went wrong: I pressed A, but it did not change.", 1)
host.trouble = PermissionError("you said no")
assert do(w, to="on") == ("went wrong: you said no", 1), "after a no it went on"
host.trouble = None
w = Window(box("Everyone here"), box("Sam", True), box("Alex"))
w.takes = lambda step: [r.update(selected=not r["selected"]) for r in w.rows.values()]
said, n = do(w, to="on")
assert n == 1 and "changed Sam as well, so I stopped" in said, said
w = Window(*(box(f"n{i}") for i in range(5)))
plain = w.takes
w.takes = lambda step: (plain(step), len([x for x in state(w).values() if x]) == 2 and a.stop())
assert do(w, to="on") == ("went wrong: I stopped after 2 of 5", 2) and do(w, to="off") == ("Cleared 2 boxes.", 2)

# a list that moves: what is ticked goes away, numbers are given anew, and two have one name
w = Window(box("Milk"), box("Milk"), box("Eggs"))


def finished(step):
    del w.rows[step["id"]]
    w.rows = {n: dict(r, id=n) for n, r in enumerate(w.rows.values(), 1)}


w.takes = finished
assert do(w, to="on") == ("I pressed 3 boxes that then went out of sight.", 3) and not w.rows
w = Window(box("Post"))
w.takes = lambda step: (w.rows[1].update(selected=True), w.rows.update({9: dict(box("By e-mail"), id=9, enabled=True)}))
assert do(w, to="on") == ("Ticked 1 box. 1 box came up meanwhile, and I left it.", 1)
assert do(Window(*(box(f"n{i}") for i in range(61))), to="on")[1] == 0, "too many at once"
assert len(do(Window(box("x " * 5000), box("Terms " * 900)), to="on")[0]) < 200

# only what is certain, and only with a window
w = Window(box("A"))
for said, to in (("tick all the boxes", "on"), ("uncheck all boxes on this page", "off"), ("clear all of these check boxes", "off"), ("check all the checkboxes", "on")):
    assert a.quick(said, w) == dict(do="boxes", to=to), said
    assert a.quick(said, None) is None
for said in ("tick the box", "does it tick all the boxes", "select all", "tick all the boxes except", "check all the mailboxes", "clear all", "tick all the boxes on monday", "check all"):
    assert a.quick(said, w) is None, said
print("ok")
