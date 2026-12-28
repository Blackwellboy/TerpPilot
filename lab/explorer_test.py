"""File Explorer itself: a double click goes into a folder, by its name, in the tab that is showing. python lab/explorer_test.py (opens a folder window for a few seconds)"""
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace as Fake

ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT), str(ROOT / "src")]
import native
import strokes
import system

bad = 0


def check(name, ok, more=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, more if not ok else "")


def windows():
    """The folder windows, and what each tab shows."""
    import carry
    out = []
    t = threading.Thread(target=lambda: out.extend(carry.folders()))
    t.start()
    t.join(20)
    return out


with tempfile.TemporaryDirectory() as d:
    d = os.path.realpath(d)
    for name in ("Harbor", "harbor_old", "Harbor/Boats"):
        os.mkdir(os.path.join(d, name))
    Path(d, "list.txt").write_text("three boats")
    had = {h for h, *_ in windows()}
    os.startfile(d)
    system.until(lambda: any(os.path.normcase(p) == os.path.normcase(d) for _, p, _ in windows()), 30, .5)
    mine = [(h, p) for h, p, _ in windows() if os.path.normcase(p) == os.path.normcase(d)]
    check("the folder window opened", len(mine) == 1, windows())
    if mine:
        h = mine[0][0]
        asked, opened, shows = [], [], lambda: [p for x, p, _ in windows() if x == h]
        s = system.System.__new__(system.System)
        s.host = Fake(approve=lambda what, item="": asked.append(what) and False)
        s.open = opened.append
        window = Fake(at=dict(window_id=h), rows={})
        try:
            check("it is a folder window", native.kind(h) == "CabinetWClass", native.kind(h))
            check("a name that is not there is left to the other way", s.enter(window, "harbour") is None)
            check("a file is not opened, its path comes back", s.enter(window, "list.txt") == os.path.join(d, "list.txt") and shows() == [d], shows())
            pen = strokes.Strokes.__new__(strokes.Strokes)
            pen.host = Fake(system=s)
            pen.find = lambda window, at: ((0, 0), dict(role="ListItem", label=at))
            began = time.perf_counter()
            check("a double click goes into the folder", pen.poke(window, "double", "Harbor", {}) is None and shows() == [os.path.join(d, "Harbor")], shows())
            print(f"     {1000 * (time.perf_counter() - began):.0f} ms")
            check("and from there into the next one, without a question", s.enter(window, "boats") is True and shows() == [os.path.join(d, "Harbor", "Boats")] and not asked + opened, (shows(), asked, opened))
        finally:
            if h not in had:
                native.u.PostMessageW(h, 0x10, 0, 0)
                system.until(lambda: not native.u.IsWindow(h), 5, .1)

print("all good" if not bad else f"{bad} failed")
os._exit(bool(bad))
