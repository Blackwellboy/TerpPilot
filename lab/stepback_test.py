"""What he says to a guide that is open, without a window: "go back" is one step back in the guide, and not the page.

    python lab/stepback_test.py
"""
from here import LAB, ROOT
import sys
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import guide, reflex
good = []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen}", flush=True)


g = guide.Guide(Fake()); hears = lambda *said: [(g.quick(reflex.plain(x), None) or {}).get("act") for x in said]
g.lesson = Fake(open=True, lending=None, past=["the first step"])
r = hears("go back", "Okay, go back please", "back", "go back a step", "previous step"); check("back in the guide, however he says it", r == ["back"] * 5, r)
r = hears("go back a page", "go back to the last page", "go back to my inbox"); check("the page when he says so", r == [None] * 3, r)
g.lesson.past = []; r = hears("go back", "okay go back"); check("at the first step there is nothing to go back to, so that is the page", r == [None] * 2, r)
g.lesson = None; r = hears("go back", "back"); check("and without a guide it is the page as well", r == [None] * 2, r)
print("all good" if all(good) else f"{good.count(False)} WRONG"); sys.exit(not all(good))
