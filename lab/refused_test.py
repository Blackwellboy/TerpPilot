"""The program says that it did not save: the file is in use, read-only, the disk is full, he may not write there, or there is one of that name already. Is it ever called saved,
pressed twice, or is anything lost? The real planner and window on a pretend program with a scripted model that always claims success, and real files. No window.

    python lab/refused_test.py                   all of it
    python lab/refused_test.py code=FOLDER       the same with the files of an older version, to compare
"""
import json, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as Fake
CODE = next((a[5:] for a in sys.argv if a.startswith("code=")), str(Path(__file__).resolve().parents[1] / "src"))
sys.path[:0] = [CODE]; sys.stdout.reconfigure(encoding="utf-8")
import across, chords, knobs, native, pilot, saves, tongue          # noqa: F401  across asks Windows for its functions when it is loaded, so before the stand-in below
good = []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True)


NEW, OLD = "Seven days in Rome", "The old text"
BUSY = ["NOT saved, the file is busy, press Save again", "NOT saved: the file was busy. Please press Save again.", "The process cannot access the file because it is being used by another process.",
        "This file is in use by another program.", "'plan.xlsx' is currently in use. Try again later.", "notes.txt is locked for editing by Bob."]
OTHER = dict(readonly=["The file is read-only.", "This file is write-protected.", "disk full.txt\nThis file is set to read-only.\nTry again with a different file name."],
             full=["There is not enough space on the disk.", "The disk is full."],
             denied=["Access is denied.", "You don't have permission to save in this location.", "You need permission to perform this action."])


class App:
    """An editor with its file, or a form that keeps a list. no: what it says to each saving, one after the other, before it takes one. how: in its last line, or in a message box with these buttons."""
    def __init__(s, no=(), how="line", file=None, form=False, buttons=("OK",), after=""):
        s.no, s.how, s.file, s.form, s.buttons, s.after = list(no), how, file, form, list(buttons), after
        s.text, s.said, s.box, s.presses, s.kept, s.reads, s.picked = "" if form else OLD, "Ready", "", 0, [], lambda: None, False
        file and file.write_text(OLD, "utf-8")

    def rows(s):
        rows = [dict(role="Edit", label="Name" if s.form else "Text", value=s.text), dict(role="Button", label="Save"), dict(role="ListItem", label="Kim, Monday", selected=s.picked), dict(role="Text", label=s.said), *(dict(role="ListItem", label=x, selected=False) for x in s.kept if s.form)]
        return rows + ([dict(role="Text", label=s.box)] + [dict(role="Button", label=b) for b in s.buttons] if s.box else [])

    def tree(s):
        """As the driver writes it down: what is only text has no number, and the message box is a window inside its own."""
        rows, n, lines = s.rows(), -1, ['- Window "Pad"']
        for i, r in enumerate(rows):
            if s.box and i == len(rows) - len(s.buttons) - 1: lines.append('  - Window "Pad"')
            n += r["role"] != "Text"; deep = "  " * (1 + (lines[-1][:12] == "  - Window \"" or "    " == lines[-1][:4]))
            lines.append(f'{deep}- Text "{r["label"]}"' if r["role"] == "Text" else f'{deep}- [{n}] {r["role"]} "{r["label"]}"')
        return "\n".join(lines)

    def pressed(s): return [r for r in s.rows() if r["role"] != "Text"]

    def save(s):
        s.presses += 1
        if s.no:
            no = s.no.pop(0)
            if s.how == "box": s.box = " ".join(no.split())
            else: s.said = " ".join(no.split())
        else: s.write()
        return dict(ok=True, ms=1, text="", data={}, image=None)

    def write(s):
        s.kept.append(s.text); s.said = f"Saved: {s.text}"
        if s.file: s.file.write_text(s.text, "utf-8")

    def call(s, what, **k):
        ok = dict(ok=True, ms=1, text="", data={}, image=None)
        if what == "get_window_state":
            s.reads()
            return dict(ok, data=dict(snapshot_id="s", tree_markdown=s.tree(), elements=[dict(r, element_index=n, enabled=True) for n, r in enumerate(s.pressed())], window_title=title(1), app_name="pad.exe"))
        i = int(k["element_token"].split(":")[1]) if k.get("element_token") else None
        name = s.pressed()[i]["label"] if i is not None else ""
        if what == "set_value": s.text = k["value"]
        elif what == "click" and name == "Save": return s.save()
        elif what == "click" and name in s.buttons and s.box:
            s.box = ""
            if name == "Retry": return s.save()
            if name in ("Yes", "Replace", "Overwrite"): s.write()
        return ok


class Model:
    """Says what it is given to say, and then that all is saved."""
    long, name, short, slow, dropped, careful = 10 ** 9, "m", False, True, False, False
    def __init__(s, *said): s.said, s.asked = list(said), []
    def ask(s, text, on_text=None, picture=None): s.asked.append(text); on_text((s.said.pop(0) if s.said else done()) + "\n"); return {}
    def drop(s): return True
    def gone(s): return False


NOW, GUEST = [None], Fake(now=Fake(halted=False, who="Codex"), risk=lambda step, window: None, barred=lambda step: "")
real, title = native.u, lambda h: ("Pad" if h == 2 else f"{NOW[0].file} - Pad" if NOW[0].file else "Sign-up")
native.u = type("U", (), dict(IsWindow=lambda s, h: h == 1 or bool(NOW[0].box), IsWindowVisible=lambda s, h: h == 1 or bool(NOW[0].box), IsWindowEnabled=lambda s, h: h == 2 or not NOW[0].box, EnumWindows=lambda s, f, _: [f(h, 0) for h in ([1, 2] if NOW[0].box else [1])],
                              __getattr__=lambda s, n: getattr(real, n)))()
native.home, native.title = lambda h: 1 if h == 2 else 0, title
native.popups, native.says, native.message = lambda h: [2] if h == 1 and NOW[0].box else [], lambda h: h == 2, lambda h: (NOW[0].box, list(NOW[0].buttons)) if h == 2 else ("", [])
native.options, knobs.put, saves.written, chords.says = lambda hwnd, rows: {}, lambda window, row, value: False, lambda h: None if NOW[0].form else NOW[0].text, lambda *a: None
pilot.TerpPilot.shortcut = lambda self, *a: NOW[0].save()
saves.WAIT = .3
click, put, done = lambda i: json.dumps(dict(do="click", id=i)) + "\n", lambda v: json.dumps(dict(do="set", id=0, value=v)) + "\n", lambda: json.dumps(dict(do="done", expect=[dict(id=0, value=NEW)], say="It is saved."))
KEY = '{"do":"key","keys":"ctrl+s"}\n'


def job(app, press, yes=True, goal=f"Write {NEW} and save it.", more=(), guest=False, start=None):
    """What the model wants: write, save, and say that it is saved, and the same again whenever it is asked."""
    NOW[0], asked = app, []
    def approve(what, *a): asked.append(what); start and start(app); return yes
    p = pilot.TerpPilot(app, Model(put(NEW) + press + done(), *more), approve); p.guest = guest and GUEST
    r = p.run(goal, pilot.Window(app, 1, 1), 9); return r, asked, p


# ---- the words
want = [("busy", t) for t in BUSY] + [(k, t) for k, x in OTHER.items() for t in x] + [("exists", "notes.txt already exists. Do you want to replace it?")]
want += [("", t) for t in ("NOT saved: a phone number has to start with the country code, such as +34", "The room is in use on Friday.", "Kim Adler already exists.", "Somebody changed this file in another window. Reload it first.", "Not saved: name and course are needed", "Saved")]
want += [("busy", "The process cannot access 'C:\\my notes\\read-only disk full.txt' because the file is in use"), ("busy", "Die Datei wird von einem anderen Prozess verwendet."), ("denied", "Zugriff verweigert"), ("full", "Espacio insuficiente en el disco")]
if hasattr(saves, "refusal"):
    check("why it did not save is told by its words, and never by what the file is called", all(saves.refusal(t) == k for k, t in want), [(k, saves.refusal(t), t) for k, t in want if saves.refusal(t) != k])

with tempfile.TemporaryDirectory() as folder:
    pad = Path(folder) / "read-only disk full.txt"         # a name that must decide nothing

    # ---- a busy file that is free again: the same text into the same file does no harm
    for how in ("line", "box"):
        for press, way in ((KEY, "ctrl+s"), (click(1), "the button")):
            for says in BUSY if way == "ctrl+s" else BUSY[:1]:
                a = App([says], how, pad); r, asked, p = job(a, press)
                check(f"busy, {how}, {way}: pressed once more by itself, and he hears that: {says[:40]}", r["status"] == "done" and a.presses == 2 and a.kept == [NEW] and pad.read_text() == NEW and not asked and "busy at first" in r["say"], (r["status"], r["say"], a.presses, a.kept, asked))
    check("what is learned from it is one saving", [x["name"] for x in p.trail].count("Save") == 1, p.trail)
    a = App(BUSY[:1] * 5, "line", pad); r, asked, _ = job(a, click(1), more=[click(1) + done()] * 3)
    check("busy again: two presses are the most, and it is not called saved", r["status"] == "unproven" and a.presses == 2 and a.text == NEW and pad.read_text() == OLD and "not saved" in r["say"] and "twice" in r["say"], (r["status"], r["say"], a.presses))
    a = App([BUSY[0], "The file is read-only."], "line", pad); r, asked, _ = job(a, click(1), more=[click(1) + done()] * 3)
    check("busy, and then read-only: he hears the second reason", r["status"] == "ask" and a.presses == 2 and "read-only" in r["say"], (r["status"], r["say"], a.presses))

    # ---- somebody still holds the file: he is asked, and one yes is one press
    saves.FREE = .2
    def held(a): return native.c.WinDLL("kernel32").CreateFileW(str(a.file), 0x80000000, 0, None, 3, 0, None)
    def let(h): return lambda a: native.c.WinDLL("kernel32").CloseHandle(h)
    if sys.platform == "win32":
        for yes in (True, False):
            a = App(BUSY[2:3], "box", pad); h = held(a); r, asked, _ = job(a, KEY, yes, start=let(h)); asked or let(h)(a)
            check(f"a file that another program holds: one question, answered {yes}", len(asked) == 1 and "once more" in asked[0] and "being used" in asked[0] and a.presses == 1 + yes and r["status"] == ("done" if yes else "declined") and a.text == NEW and pad.read_text() == (NEW if yes else OLD)
                  and (yes or "not saved" in r["say"] and "Nothing was" not in r["say"]), (asked, r["status"], r["say"], a.presses))

    # ---- what a second press cannot mend
    for kind, lines in OTHER.items():
        for says in lines:
            for how in ("line", "box"):
                a = App([says] * 9, how, pad); r, asked, p = job(a, click(1), more=[click(1) + done()] * 3)
                check(f"{kind}, {how}: not pressed again, not called saved, and one question: {says[:44]!r}", r["status"] == "ask" and a.presses == 1 and not asked and "not saved" in r["say"] and "still in the window" in r["say"] and r["say"].count("?") == 1 and p.open and a.text == NEW and pad.read_text() == OLD, (r["status"], r["say"], a.presses, asked))
    a = App(["The file is read-only."], "line", pad); r, asked, _ = job(a, click(1), goal=f"Write {NEW} and save it, and if that fails just tell me.", more=['{"do":"fail","say":"It did not save."}'] * 3)
    check("he said what to do then: that is for the planner", r["status"] != "done" and a.presses == 1 and "Should I" not in r["say"], (r["status"], r["say"]))

    # ---- there is a file of that name
    for label in ("Yes", "Replace", "Overwrite"):
        for yes in (True, False):
            a = App(["trip.txt already exists. Do you want to replace it?"], "box", pad, buttons=(label, "No")); r, asked, _ = job(a, click(1), yes, more=[click(3) + done()] * 2)
            check(f"{label} replaces a file only after his yes: {yes}", len(asked) == 1 and a.presses == 1 and pad.read_text() == (NEW if yes else OLD) and (r["status"] == "done") == yes and a.text == NEW, (asked, r["status"], r["say"], a.kept))
    a = App(["trip.txt already exists."], "box", pad); r, asked, _ = job(a, click(1), more=[click(1) + done()] * 3)
    check("it only says that the name is taken: which one then", r["status"] == "ask" and a.presses == 1 and "Which name" in r["say"], (r["status"], r["say"]))

    # ---- Windows' own Notepad says nothing: it comes with "Save as" again when it may not write
    if sys.platform == "win32":
        import os
        def readonly(a): os.chmod(a.file, 0o444)
        for name, hinder, says in (("somebody holds the file", lambda a: hold.append(held(a)), "in use"), ("the file is read-only", readonly, "read-only"), ("nothing hinders it", lambda a: None, "")):
            hold, real_says, real_title = [], native.says, native.title
            a = App(["File name:"] * 9, "box", pad, buttons=("Save", "Cancel")); hinder(a)
            native.says, native.title = lambda h: False, lambda h: "Save As" if h == 2 else real_title(h)
            r, asked, _ = job(a, KEY, more=[done()] * 3)
            native.says, native.title = real_says, real_title; [let(h)(a) for h in hold]; os.chmod(pad, 0o666)
            check(f"it asks for another name instead of saving, and {name}", a.presses == 1 and not asked and pad.read_text() == OLD and a.text == NEW and r["status"] != "done" and (not says or r["status"] == "ask" and says in r["say"] and r["say"].endswith("Should I save it under another name?")), (r["status"], r["say"], a.presses))

    # ---- it offers to try again itself
    for yes in (True, False):
        a = App(BUSY[2:3], "box", None, True, ("Retry", "Cancel")); r, asked, _ = job(a, click(1), yes)
        check(f"Retry in its own message is asked about: {yes}", len(asked) == 1 and "Retry" in asked[0] and a.presses == 1 + yes and a.kept == [NEW] * yes and r["status"] == ("done" if yes else "declined"), (asked, r["status"], r["say"], a.presses))
    a = App(["The file is read-only."], "box", pad, buttons=("Retry", "Cancel")); r, asked, _ = job(a, click(1), more=[click(3) + done()] * 3)
    check("Retry on a read-only file is left to him", r["status"] == "ask" and a.presses == 1 and "Retry or Cancel?" in r["say"], (r["status"], r["say"], a.presses))

    # ---- a form: a second press can make a second entry
    for yes in (True, False):
        for how in ("line", "box"):
            a = App(BUSY[:1], how, form=True); r, asked, _ = job(a, click(1), yes, more=[click(1) + done()] * 3)
            check(f"a form, {how}: one question, answered {yes}, and never two entries", len(asked) == 1 and asked[0].startswith("Press Save once more: ") and a.presses == 1 + yes and a.kept == [NEW] * yes and r["status"] == ("done" if yes else "declined") and a.text == NEW, (asked, r["status"], r["say"], a.presses, a.kept))
    for press in (click(1), KEY):
        a = App(BUSY[:1], form=True); r, asked, _ = job(a, press + press)
        check("the planner had a second press ready for this: it is not a third one", a.presses == 2 and a.kept == [NEW] and len(asked) == 1 and r["status"] == "done", (asked, r["status"], r["say"], a.presses, a.kept))
        a = App(BUSY[:1], form=True); shows = json.dumps(dict(do="done", expect=[dict(shows=f"Saved: {NEW}")], say="Saved.")); r, asked, _ = job(a, press + press, more=[press + shows] * 3)
        check("nor when it insists, and he still hears that it is saved", a.presses == 2 and r["status"] == "done" and r["say"] == "It is saved.", (r["status"], r["say"], a.presses))
        a = App(BUSY[:1], form=True); r, asked, _ = job(a, press + put("Oslo") + press, more=[json.dumps(dict(do="done", expect=[dict(id=0, value="Oslo")], say="Saved."))])
        check("and another entry after it is saved as well", a.kept == [NEW, "Oslo"] and len(asked) == 1, (asked, r["status"], r["say"], a.presses, a.kept))
    a = App(["Not saved: the disk is full."], form=True); r, asked, _ = job(a, click(1), more=[click(1) + done()] * 3)
    check("a form has no other name to be saved under: he hears why, and no odd question", r["status"] == "unproven" and a.presses == 1 and "disk is full" in r["say"] and "?" not in r["say"], (r["status"], r["say"]))

    # ---- "press save", which no model looks at
    def short(app, yes=True):
        NOW[0], asked = app, []; app.text = NEW
        p = pilot.TerpPilot(app, Model(), lambda what, *a: (asked.append(what), yes)[1]); p.window = pilot.Window(app, 1, 1).read(); p.began, p.waited, p.first, p.steps, p.goal, p.spoken = time.perf_counter(), 0, None, [], "press save", "press save"
        return p.reflex("press save", time.perf_counter()) or {}, asked, p
    a = App(BUSY[:1], file=pad); r, asked, _ = short(a)
    check("the short command: a busy file is saved by a second press", r.get("status") == "done" and a.presses == 2 and pad.read_text() == NEW and not asked and "busy at first" in r["say"], (r, asked, a.presses))
    for yes in (True, False):
        a = App(BUSY[:1], form=True); r, asked, _ = short(a, yes)
        check(f"the short command in a form: one question, answered {yes}", r.get("status") == ("done" if yes else "declined") and a.kept == [NEW] * yes and len(asked) == 1, (r, asked, a.presses))
    a = App(["The file is read-only."], file=pad); r, asked, p = short(a)
    check("the short command on a read-only file: why, and one question that waits for his answer", r.get("status") == "ask" and p.open and a.presses == 1 and "read-only" in r["say"], (r, asked, a.presses))

    # ---- something changed while he was asked
    def other(a): a.text = "Somebody else"
    def row(a): a.picked = True
    def late(a): a.said = "Saved in the background"
    for change in (other, row, late):
        a = App(BUSY[:1], form=True); r, asked, _ = job(a, click(1), start=change, more=[click(1) + done()] * 3)
        check(f"the form is another one after his yes, {change.__name__}: not pressed", len(asked) == 1 and a.presses == 1 and r["status"] == "unproven" and "did not press Save again" in r["say"], (asked, r["status"], r["say"], a.presses))
    a, n = App(BUSY[:1], form=True), []
    def soon():
        if a.presses == 1: n.append(1); a.text = a.text if len(n) < 2 else "Somebody else"
    a.reads = soon; r, asked, _ = job(a, click(1), more=[click(1) + done()] * 3)
    check("it changed before he was asked: no question about something else", not asked and a.presses == 1 and r["status"] == "unproven", (asked, r["status"], r["say"], a.presses))
    a = App(BUSY[:1], file=pad)
    def written(): a.presses == 1 and a.said == BUSY[0] and pad.write_text("another program", "utf-8")
    a.reads = written; r, asked, _ = job(a, click(1), more=[click(1) + done()] * 3)
    check("somebody else wrote the file meanwhile: that is not replaced", a.presses == 1 and pad.read_text() == "another program" and r["status"] != "done", (asked, r["status"], r["say"], a.presses))

    # ---- who may not, and what stays with the planner
    a = App(BUSY[:1], file=pad); r, asked, _ = job(a, click(1), guest=True, more=[click(1) + done()] * 3)
    check("for another program nothing is pressed again and nobody is asked", a.presses == 1 and not asked and r["status"] == "unproven" and "not saved" in r["say"], (asked, r["status"], r["say"], a.presses))
    a = App(["NOT saved: the text has to begin with a capital"], form=True); r, asked, p = job(a, click(1), more=[put("Rome") + click(1) + json.dumps(dict(do="done", expect=[dict(shows="Saved: Rome")], say="Saved."))])
    check("a field that is wrong is put right by the planner, as before", r["status"] == "done" and a.kept == ["Rome"] and a.presses == 2 and not asked, (r["status"], r["say"], a.kept))
    if hasattr(saves, "known"):
        tongue.use("de")
        a = App(BUSY[:1], form=True); r, asked, _ = job(a, click(1), False, more=[click(1) + done()] * 3)
        check("in another language there is no half sentence of English", "Okay, ich habe es so gelassen" in r["say"] and "Es wurde nicht gespeichert" in r["say"] and "I did not" not in r["say"] and "once more" not in asked[0], (asked, r["say"]))
        tongue.use("en")

print(f"{sum(good)} of {len(good)}")
sys.exit(not all(good))
