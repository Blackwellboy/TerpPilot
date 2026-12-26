"""A long text must never be lost quietly. No model, no window.

    python lab/ours_test.py
"""
from here import ROOT
import sys
from types import SimpleNamespace as Fake
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import page, pilot, proof                                   # page first, as in app.py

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
        page.text_in = lambda *a: "milk\r"
        check("the line end that Windows adds to a rich text is not part of it", t.really(empty, window(empty)) == "milk")
        page.text_in = lambda *a: "milk"
        check("what Windows itself can read is kept", t.really(empty, window(empty)) == "milk")
    finally:
        page.text_in = real


def behind():
    document, edit = dict(role="Document"), dict(role="Edit")
    for row, had, text, want in ((edit, "milk\r\neggs", "bread", "\r\n"), (document, "milk", "bread", "\r\n"), (document, "milk\reggs", "bread", "\r"), (edit, "Good", "morning", " "), (edit, "Good", ", yes", ""), (document, "", "bread", ""),
                                 (edit, "milk\r\n", "bread", ""), (edit, "milk", "bread\ntea", "\r\n")):
        got = pilot.joint(row, had, text)
        check(f"{text!r} behind {had!r}", got == want, repr(got))
    snapshot = dict(ok=True, data=dict(snapshot_id="s", window_title="Note", app_name="x", tree_markdown="", elements=[dict(element_index=0, role="Document", label="Text", value="milk\r\r")]))
    w = pilot.Window(Fake(call=lambda *a, **k: snapshot), 1, 1).read()
    check("nor does reading and writing back make an empty line more each time", w.rows[0]["value"] == "milk\r", w.rows)


def saving():
    """ctrl+s that the program ignores: the text stands there either way, and nothing is on the disk."""
    from alike_test import Win, done, go, thing
    keep, pilot.TerpPilot.shortcut = pilot.TerpPilot.shortcut, lambda me, keys, window, *more: me.hands.call("hotkey", keys=keys.split("+"))
    form = lambda: Win([thing("Edit", "Text", 0, 0, value="milk"), thing("Text", "Not saved", 0, 90)])
    steps = [dict(do="set", id=0, value="milk eggs"), dict(do="key", keys="ctrl+s"), done("milk eggs", say="Saved.")]
    def put(window, t): t["role"] == "key" and window.things[1].update(label="Saved")
    try:
        r = go("add eggs and save it", form(), steps, press=put)
        check("saved, and the window shows it", r.status == "done" and r.say == "Saved." and len(r.told) == 1, (r.r, r.told[1:]))
        r = go("add eggs and save it", form(), steps, [done("milk eggs", say="Saved.")])
        check("nothing shows that it was saved: he hears that", r.status == "unproven" and "nothing shows that it was saved" in r.say and "Save button or menu" in r.told[1], (r.r, r.told[1:]))
    finally:
        pilot.TerpPilot.shortcut = keep
    check("Save as is another thing", [proof.saves(x) for x in (dict(do="key", keys="Ctrl + S"), dict(do="menu", path=["File", "Save"]), dict(do="menu", path=["File", "Save as..."]), dict(do="key", keys="ctrl+a"))] == [True, True, False, False])


if __name__ == "__main__":
    for f in (texts, behind, saving):
        try:
            f()
        except Exception as e:
            check(f.__name__, False, repr(e))
    sys.exit(bool(bad))
