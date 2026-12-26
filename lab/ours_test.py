"""A long text must never be lost quietly. No model, no window.

    python lab/ours_test.py
"""
from here import ROOT
import sys
from types import SimpleNamespace as Fake
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import page, pilot                                          # page first, as in app.py

bad = []


def check(what, ok, more=""):
    print(("PASS " if ok else "FAIL ") + what + ("" if ok or more == "" else f" | {more}"), flush=True)
    ok or bad.append(what)


def texts():
    long = "\n".join(f"line {n} is about the garden" for n in range(900))
    row = lambda text, role="Document": dict(element_index=5, role=role, label="Text", value=text, frame=dict(x=0, y=0, w=9, h=9))
    window = lambda *rows: Fake(rows={i: r for i, r in enumerate(rows, 5)}, at=dict(window_id=1))
    t = pilot.TerpPilot.__new__(pilot.TerpPilot)
    t.past, t.spoken = Fake(busy=False), "swap the first two lines"
    def refused(what):
        try:
            what()
        except pilot.Stop as e:
            return str(e)
    r = row(long)
    check("one long text is shown far beyond 300 characters", pilot.room({5: r}) == pilot.SHOWN and pilot.room({5: r, 6: row(long)}) == pilot.SHOWN // 2)
    check("a set that would throw away what was not shown is refused", "nothing was written" in (refused(lambda: t.whole(dict(do="set", id=5, value="line 1\nline 0\nsomething else"), r, window(r))) or ""))
    check("adding to it is not", refused(lambda: t.whole(dict(do="set", id=5, value="bread", add=True), r, window(r))) is None)
    t.spoken = "replace all of it with good morning"
    check("nor is his own text in its place", refused(lambda: t.whole(dict(do="set", id=5, value="good morning"), r, window(r))) is None)
    check("nor any change of a text that was shown whole", refused(lambda: t.whole(dict(do="set", id=5, value="anything new"), row("milk"), window(row("milk")))) is None)
    real, empty = page.text_in, row("")
    try:
        page.text_in = lambda *a: None
        check("a field that cannot be read is not taken for an empty one", "cannot be read" in (refused(lambda: t.really(empty, window(empty))) or ""))
        page.text_in = lambda *a: "milk"
        check("what Windows itself can read is kept", t.really(empty, window(empty)) == "milk")
    finally:
        page.text_in = real


if __name__ == "__main__":
    for f in (texts,):
        try:
            f()
        except Exception as e:
            check(f.__name__, False, repr(e))
    sys.exit(bool(bad))
