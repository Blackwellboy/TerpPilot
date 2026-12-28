"""The add-on's own test, with pretend windows: nothing of the user's is pressed. kit/practice.py says what a, host and Window can do."""
import sys
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import Window, load

a, host = load(__file__)
w = Window("Settings", dict(role="CheckBox", label="Dark mode", selected=False), dict(role="CheckBox", label="Sync", selected=True), dict(role="Button", label="Save"))


def turn(box, to, window=w):
    """What is said, or what went wrong."""
    try:
        return a.serve(dict(do="acts", box=box, to=to), window)
    except (RuntimeError, PermissionError) as e:
        return f"went wrong: {e}"


def state():
    return [r["selected"] for r in w.rows.values() if r["role"] == "CheckBox"]


assert a.quick("turn the box dark mode on", w) == dict(do="acts", box="dark mode", to="on")
assert a.quick("turn the box dark mode on", None) is None and a.quick("turn the volume down", w) is None, "it took a sentence that is not its own"
assert turn("dark mode", "on") == "Dark mode is on." and state() == [True, True]
assert turn("Dark mode", "on") == "Dark mode is on already." and len(host.steps) == 1, "it pressed what was right already"

# not a word of success when it did not take, and nothing more after a no
host.trouble = True
assert "did not turn off" in turn("Sync", "off") and len(host.steps) == 2
host.trouble = PermissionError("you said no")
assert turn("Sync", "off") == "went wrong: you said no" and len(host.steps) == 3 and state() == [True, True]
host.trouble = None

# what is not there, is there twice, or makes no sense: nothing is pressed
two = Window(*[dict(role="CheckBox", label="On", selected=False)] * 2)
for wrong in (("Save", "on"), ("Light mode", "on"), ("On", "on", two), ("Sync", "maybe"), (None, "on"), ("Sync", None), ("Sync", "off", None)):
    assert turn(*wrong).startswith("went wrong"), wrong
assert len(host.steps) == 3 and a.way_back(dict(do="acts")) == {}, "TerpPilot takes back presses itself"
print("ok")
