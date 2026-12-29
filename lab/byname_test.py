"""Steps for a control that is not on the screen yet, by its name: one answer that goes on in the dialog it opens. Exactly that control is pressed, or nothing.

    python lab/byname_test.py                         without a window or a model: stand-in windows, but the real planner
    python lab/aside.py lab/byname_test.py real       the same in a real window (dialogs.ps1) and on a page in Chrome, on the hidden desktop
"""
import http.server, os, sys, threading, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import byname, knobs, pilot, plain
from steps import Steps, brief, short
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class Brain:
    """Writes the given answers, all lines of one at once, and keeps what it was asked."""
    long, name, short, slow, sees = 10 ** 9, "script", True, False, False
    def __init__(self, *answers): self.answers, self.asked = list(answers), []
    def ask(self, text, on_text=None, picture=None): self.asked.append(text); on_text((self.answers.pop(0) if self.answers else 'fail "stop"') + "\n"); return dict(text="", final="")
    def drop(self): return True
    def gone(self): return False


def job(window, hands, answer, yes=True, desktop=None, then='fail "stop"'):
    """One request through the planner: (how it ended, what he was asked, the brain, what went wrong)."""
    asked, said = [], []; brain = Brain(answer, then)
    L = pilot.TerpPilot(hands, brain, lambda what, chosen: (asked.append(what), yes)[1], lambda kind, **f: kind == "repair" and said.append(f["why"])); L.services = dict(pc=lambda step, w: None)
    return L.run("do all of it in the practice window", window, 5, desktop), asked, brain, said


# ---- how it is written ----------------------------------------------------------
def written():
    for line, step in (('click "Don\'t save"', dict(do="click", name="Don't save")), ('set "New name" "Lisbon \\"2026\\""', dict(do="set", name="New name", value='Lisbon "2026"')), ('add "Notes" "more"', dict(do="set", name="Notes", value="more", add=True)),
                       ('click \u201cÜbernehmen\u201d', dict(do="click", name="Übernehmen")), ('set "File name" to "a"', dict(do="set", name="File name", value="a"))):
        check(f"{line} is understood", short(line) == step, short(line)); check("  and written the same way again", short(brief(step)) == step, brief(step))
    s = Steps(); got = s.add('click 6\nset "New name" "Lisbon"\nclick "OK"\ndone shows "Lisbon"\n') + s.end(); check("in the middle of an answer", [x["do"] for x in got] == ["click", "set", "click", "done"] and got[2] == dict(do="click", name="OK"), got)
    for line in ('click ""', 'set "New name"', 'click "a" "b"', "click Save"):
        s = Steps(); got = s.add(line + "\n") + s.end(); check(f"{line} is no step", all(str(x["do"]).startswith("unreadable") for x in got), got)
    check("names are compared without the marks of a dialog", byname.flat("File &name:") == byname.flat("File name") and byname.flat("Don\u2019t save") == byname.flat("don't save") and byname.flat("Save as\u2026") == byname.flat("Save as..."))
    check("but with every letter", byname.flat("Löschen") != byname.flat("Loschen") and byname.flat("Save") != byname.flat("Save as") and byname.flat("保存") != byname.flat("删除"))


# What the brain writes, and what real programs write for it. "=" is equal to the letter; "~" only counts when nothing is, and both have to stay apart from everything under "!".
PAIRS = {
    "=": [("Save as...", "Save As\u2026"), ("Save as", "Save As ... "), ("Save as", "Save &As...\tCtrl+Shift+S"), ("Save", "S&ave"), ("Save", "&Save\tCtrl+S"), ("Find & Replace", "Find && Replace"), ("Don't save", "Don\u2018t save"), ("Don't save", "Do&n\u00b4t save"), ('Delete "a"', "Delete \u201ca\u201d"),
          ("Zoom in", "Zoom\u00a0in"), ("Zoom in", "Zoom\u200b in"), ("Save", "\u200eSave\u200f"), ("Email", "E\u00admail"), ("Re-send", "Re\u2011send"), ("Export - PDF", "Export \u2013 PDF"), ("Caf\u00e9", "Cafe\u0301"), ("OK", "Ok"), ("Schließen", "SCHLIESSEN"), ("Sil", "S\u0130L"), ("\u0130ptal", "iptal"),
          ("Save", "\ue105 Save"), ("Save", "Save \U000f0193"), ("Name", "Name *"), ("Name", "* Name"), ("Name", "Name*:"), ("Nom", "Nom\u00a0:"), ("名前", "名前："), ("Save", "Ｓave")],
    "~": [("保存", "保存(S)"), ("保存", "保存(&S)"), ("保存", "保存（S）"), ("名前を付けて保存", "名前を付けて保存(&A)..."), ("浏览", "浏览...(B)"), ("저장", "저장(S)"), ("导出 PDF", "导出 PDF(P)"), ("保存(S)", "保存"), ("OK", "OK(&O)"), ("Save", "Save Ctrl+S"), ("Save", "Save (Ctrl+S)"), ("Save", "Save... (Ctrl+S)"), ("Speichern", "Speichern (Strg+S)"), ("Save (Ctrl+S)", "Save"),
          ("Email", "Email (required)"), ("Notes", "Notes (optional):"), ("邮箱", "邮箱（必填）"), ("Kay\u0131t", "KAYIT")],
    "!": [("Save", "Save as"), ("Save", "Save all"), ("Delete", "Delete all"), ("Create", "Create and share"), ("保存", "另存为(A)"), ("保存", "保存全部(S)"), ("删除", "全部删除(D)"), ("方案(A)", "方案(B)"), ("Drive (C)", "Drive (D)"), ("Drive", "Drive (D)"), ("Drive (C:)", "Drive (D:)"), ("Löschen", "Loschen"), ("Resume", "Résumé"), ("S\u0131k", "Sik"),
          ("Delete", "Delete (3)"), ("Report", "Report (2)"), ("Page 1", "Page 2"), ("Paste (Ctrl+V)", "Paste special (Ctrl+V)"), ("Undo (Ctrl+Z)", "Redo (Ctrl+Z)"), ("Send", "Send Ctrl+Alt+Del"), ("C", "C++"), ("A-", "A+"), ("Next", "Next >"), ("Save", "\ue74e"), ("\ue74e", "\ue74d"), ("Yes", "Yes to all"), ("Allow", "Don't allow"), ("Email (required)", "Phone (required)")]}


def table():
    for kind, want in (("=", (True, True)), ("~", (False, True)), ("!", (False, False))):
        for a, b in PAIRS[kind]:
            got = [(byname.same(x, y), byname.same(x, y, True)) for x, y in ((a, b), (b, a))]; check(f"{a!a} {kind} {b!a}", got == [want] * 2, got)
    check("nothing is no name", not byname.same("Save", "") and not byname.same("Save", "", True) and not byname.same("(&S)", None, True) and byname.flat("*") == "")
    check("a yes or no with its letter still answers a question", all(map(byname.bare, ("是(Y)", "确定(&O)", "はい(Y)", "예(Y)", "否(N)", "OK(O)", "Yes (Y)"))) and not any(map(byname.bare, ("删除(D)", "Create", "浏览(B)"))))
    check("a shortcut does not hide a generic way to go on in Chinese or Japanese", all(map(byname.bare, ("保存", "保存(S)", "儲存(&S)", "続行(C)"))))
    menu = ["新建(&N)\tCtrl+N", "保存(&S)\tCtrl+S", "另存为(&A)..."]; check("an entry of a menu is found without its letter", [knobs.one(x, menu) for x in ("保存", "另存为", "保存(S)")] == [1, 2, 1])
    try: hit = knobs.one("方案", ["方案(A)", "方案(B)"])
    except ValueError as e: hit = str(e)
    check("but two that only differ in it are not guessed at", "2 entries" in str(hit), hit)


# ---- stand-in windows ------------------------------------------------------------
class Desk(pilot.Window):
    """A normal window as the driver tells it. opens: what a press on "Open" brings up, after how many seconds."""
    def __init__(self, opens=(), after=0, main=(), title="New board", nested=True):
        super().__init__(self, 1, 1); self.opens, self.after, self.main, self.head, self.nested, self.at_, self.did, self.boxes, self.next = list(opens), after, [("Button", "Open"), ("ListItem", "Trip"), *main], title, nested, None, [], {}, []; self.title = "Boards"
    def call(self, tool, **a):
        row = self.rows.get(int(str(a.get("element_token", ":-1")).partition(":")[2])) or {}
        if tool == "click": self.did.append(("click", row["label"], row["in"])); self.at_ = time.perf_counter() if row["label"] == "Open" else None if row["in"] else self.at_
        if tool == "click" and row["in"] and self.boxes: self.main.append(("ListItem", list(self.boxes.values())[-1]))
        if tool == "set_value": self.did.append(("set", row["label"], row["in"], a["value"])); self.boxes[row["label"]] = a["value"]
        if tool == "click" and row["in"] and self.next: self.opens, self.next, self.at_ = self.next, [], time.perf_counter()
        return dict(ok=True, ms=1, text="", data={})
    def read(self):
        up = self.at_ is not None and time.perf_counter() - self.at_ >= self.after; rows, tree = [], [f'- Window "Boards"']
        if up and self.opens:           # in Windows the dialog comes first, so every number behind it moves
            if self.nested: tree.append(f'  - Window "{self.head}"')
            for role, label, *more in self.opens:
                off = bool(more and more[0] == "needs a name" and not self.boxes); rows.append(dict(role=role, label=label, value=self.boxes.get(label, ""), enabled=not off, **{"in": True}))
                if role == "Text": tree.append(f'    - Text "{label}"')
                else: tree.append(f'    - [{len(rows) - 1}] {role} "{label}"')
        for role, label in self.main: rows.append(dict(role=role, label=label, value="", enabled=True, **{"in": False})); tree.append(f'  - [{len(rows) - 1}] {role} "{label}"')
        self.rows, self.tree, self.snapshot, self.old, self.blind = dict(enumerate(rows)), "\n".join(tree), "s", False, False
        self.options = {}; self.labels = [r["label"] for r in rows if r["role"] == "Text"]; self.text = "\n".join(f"{r['label']}\n{r['value']}" for r in rows); return self


NEW = [("Text", "What should it be called?"), ("Edit", "Name"), ("Button", "Create", "needs a name"), ("Button", "Cancel")]
def in_dialogs():
    done = lambda w: [d[:2] + d[3:] for d in w.did if d[2]]
    w = Desk(NEW); r, asked, b, said = job(w, w, 'click 0\nset "Name" "Lisbon"\nclick "Create"\ndone shows "Lisbon"')
    check("one answer goes on in the dialog it opened", r["status"] == "done" and r["calls"] == 1 and done(w) == [("set", "Name", "Lisbon"), ("click", "Create")] and not said, (r, w.did, said))
    w = Desk(NEW, .5); r, _, b, said = job(w, w, 'click 0\nset "Name" "Lisbon"\nclick "Create"\ndone shows "Lisbon"'); check("also when it takes a moment to open", r["status"] == "done" and len(done(w)) == 2, (r, w.did, said))
    w = Desk(NEW); r, _, b, _ = job(w, w, 'click 0\nset "Name" "Lisbon"\nlook'); check("what ran is told back by its name, not by a number the brain never saw", 'set "Name" "Lisbon"' in b.asked[1], b.asked[1])
    # Nothing may be pressed in any of these, and the brain gets the window as it is then.
    for name, w, answer in (("two buttons of that name", Desk([("Button", "Create"), ("Button", "Create"), ("Button", "Cancel")]), 'click "Create"'), ("the button is called something else", Desk([("Button", "Create and share"), ("Button", "Cancel")]), 'click "Create"'),
                            ("it never opens", Desk([]), 'click "Create"'), ("it opens too late", Desk(NEW, 9), 'set "Name" "x"'), ("the only one of that name was there before", Desk([], main=[("Button", "Save")]), 'click "Save"'),
                            ("the dialog has none, the window behind it does", Desk(NEW, main=[("Button", "Save")]), 'click "Save"'), ("a dialog that has not come yet, while the same word stands in the window", Desk([("Button", "Save")], 9, [("Button", "Save")]), 'click "Save"'),
                            ("only text says so", Desk([("Text", "Create"), ("Button", "Cancel")]), 'click "Create"'), ("only a letter is different", Desk([("Button", "Loschen")]), 'click "Löschen"'), ("OK under something nobody has read", Desk([("Text", "Stop the import now?"), ("Button", "OK"), ("Button", "Cancel")]), 'click "OK"'),
                            ("nor OK written another way", Desk([("Text", "Stop the import now?"), ("Button", "&OK"), ("Button", "Cancel")]), 'click "OK..."'), ("a box to tick that may be ticked already", Desk([("CheckBox", "Whole words"), ("Button", "Find")]), 'click "Whole words"'),
                            ("Yes, too", Desk([("Button", "Yes"), ("Button", "No")]), 'click "Yes"'), ("and No", Desk([("Button", "Yes"), ("Button", "No")]), 'click "No"')):
        t = time.perf_counter(); r, asked, b, said = job(w, w, f'click 0\n{answer}\nclick 1\ndone shows "Trip"'); t = time.perf_counter() - t
        check(f"{name}: nothing is pressed, and nothing after it runs", w.did == [("click", "Open", False)] and len(b.asked) == 2 and "Problem: " in b.asked[1] and not asked and r["repairs"] == 0 and t < 4, (w.did, said, r["repairs"], round(t, 1)))
    w = Desk([]); L = pilot.TerpPilot(w, Brain('click 0\nclick "Create"\nlook'), None); L.run("make a board", w, 5); heard = plain.stuck(*L.stuck, 1); check("if it stays at that, he hears which one was not there", heard.startswith("I could not press Create: nothing called 'Create' came up."), heard)
    w = Desk([("Text", "New name for Trip"), ("Edit", "New name"), ("Button", "OK")], title="Rename"); r, _, b, said = job(w, w, 'click 0\nset "New name" "Rome"\nclick "OK"\ndone shows "Rome"')
    check("OK is pressed in a dialog where a box had the right name already", r["status"] == "done" and done(w)[-1] == ("click", "OK"), (w.did, said))
    w = Desk(NEW); w.next = [("Text", "There is a Rome already. Replace it?"), ("Button", "OK"), ("Button", "Cancel")]; r, _, b, said = job(w, w, 'click 0\nset "Name" "Rome"\nclick "Create"\nclick "OK"\nlook')
    check("but not in the next dialog, even if that has the same title", done(w)[-1] == ("click", "Create") and "not read yet" in said[0], (w.did, said))
    w = Desk([("Button", "Save"), ("Button", "Cancel")], .3, [("Button", "Save")]); r, _, b, said = job(w, w, 'click 0\nclick "Save"\ndone gone "Cancel"'); check("of two with one name the one in the new dialog", w.did[1:] == [("click", "Save", True)], (w.did, said))
    w = Desk([("Button", "Save"), ("Button", "Cancel")], main=[("Button", "Save")]); r, _, b, said = job(w, w, 'click 0\nlook', then='look'); w2 = Desk([("Button", "Save"), ("Button", "Cancel")], main=[("Button", "Save")]); r, _, b, said = job(w2, w2, 'click 0\nclick 2\nlook')
    check("a number from before the dialog is not used for one of two that say the same", w2.did == [("click", "Open", False)], (w2.did, said))
    for on, want in (("on", [("click", "Whole words")]), ("off", [])):
        w = Desk([("CheckBox", "Whole words"), ("Button", "Find")]); r, _, b, said = job(w, w, f'click 0\nset "Whole words" "{on}"\nlook'); check(f"a box to tick is set {on}, by its name", done(w) == want and (on == "off" or 'click "Whole words"' in b.asked[1]), (w.did, said, b.asked[1:]))
    for name, press, want in (("the Save of a part of the window that only got another title is not new", 'click "Save"', []), ("and a number in it still counts", "click 1", [("click", "Save")])):
        w = Desk([("Edit", "Text"), ("Button", "Save")], main=[("Button", "Save")], title="Plan.txt"); w.at_ = 0; call = w.call
        def star(tool, **a): r = call(tool, **a); w.head = "Plan.txt *"; return r
        w.call = star; r, _, b, said = job(w, w, f'click 2\n{press}\nlook'); check(name, done(w) == want, (w.did, said))
    w = Desk([("Button", "Save")], main=[("Button", "Save")]); w.read(); n = byname.Names(w, 0); w.at_ = 0; w.read(); named = lambda id: n.mixed(w, ("Button", "Save"), dict(do="click", id=id, called="Save"))
    check("one found by its name still has to be the one in the dialog when it is pressed", not named(0) and named(3), w.tree)
    w = Desk([("Button", "OK"), ("Button", "Cancel")], .05); w.at_ = 0; w.opens = []; w.read(); L = byname.Names(w, 0); w.opens = [("Button", "OK")]; L_ = type("Me", (), dict(steps=[], check=lambda s: None))()
    try: L.find(L_, dict(do="click", name="OK"), w); why = ""
    except pilot.Unseen as e: why = str(e)
    check("an OK that came up by itself since the brain looked is not pressed", "nothing called 'OK'" in why, why)
    L_.steps = [dict(do="click", id=0), dict(do="go", url="x")]; w.opens = [("Button", "Create")]
    try: L.find(L_, dict(do="click", name="Create"), w); why = ""
    except pilot.Unseen as e: why = str(e)
    check("nor anything after a step to another place", "cannot be found" in why, why)
    w = Desk(NEW); b = Brain('{"do":"click","name":"Open","id":0}\n{"do":"set","name":"Name","value":"Bern"}\n{"do":"click","name":"Create"}\n{"do":"look"}', '{"do":"fail","say":"stop"}'); b.short = False; L = pilot.TerpPilot(w, b, None); L.run("make a board", w, 5)
    check("the same written as JSON", done(w) == [("set", "Name", "Bern"), ("click", "Create")] and '"name": "Create"' in b.asked[1] and '"called"' not in b.asked[1], (w.did, b.asked[1:]))
    w = Desk(NEW, nested=False); r, _, _, said = job(w, w, 'click 0\nset "Name" "x"\nclick "Create"\ndone gone "Name"'); check("a form that opens inside the window itself", done(w) == [("set", "Name", "x"), ("click", "Create")], (w.did, said))
    for name, opens, answer, want in (("letter and shortcut on the button", [("Edit", "文件名(N):"), ("Button", "保存(S)"), ("Button", "取消")], 'set "文件名" "a"\nclick "保存"', [("set", "文件名(N):", "a"), ("click", "保存(S)")]), ("the one that has it to the letter is taken first", [("Button", "Save (Ctrl+S)"), ("Button", "Save")], 'click "Save"', [("click", "Save")]),
                                      ("two that only have it with something behind", [("Button", "Save (Ctrl+S)"), ("Button", "Save (F2)")], 'click "Save"', []), ("a Yes with its letter, under something nobody has read", [("Text", "要删除吗?"), ("Button", "是(Y)"), ("Button", "否(N)")], 'click "是(Y)"', []), ("the same without the letter", [("Button", "是(Y)"), ("Button", "否(N)")], 'click "是"', [])):
        w = Desk(opens); r, asked, b, said = job(w, w, f'click 0\n{answer}\nlook'); check(f"{name}: {want or 'nothing is pressed'}", done(w) == want and not asked, (w.did, said))
    w = Desk([("Button", "保存(S)"), ("Button", "取消")], main=[("Button", "保存")]); r, asked, b, said = job(w, w, 'click 0\nclick "保存"\nlook')
    check("neither Save is pressed before the dialog is read", not asked and w.did == [("click", "Open", False)] and said and "not read yet" in said[0], (w.did, said))
    w = Desk([("Edit", "文件名(N):"), ("Button", "保存(S)"), ("Button", "取消")], main=[("Button", "保存")]); r, asked, b, said = job(w, w, 'click 0\nset "文件名" "a"\nclick "保存"\nlook')
    check("after filling in the name, Save in that dialog wins over an exact match behind it", not asked and w.did == [("click", "Open", False), ("set", "文件名(N):", True, "a"), ("click", "保存(S)", True)], (w.did, said))
    w = Desk([("Button", "浏览(B)"), ("Button", "取消")], main=[("Button", "浏览")]); r, _, b, said = job(w, w, 'click 0\nclick "浏览"\nlook'); check("Browse in the dialog, though the one behind it has the very name", done(w) == [("click", "浏览(B)")], (w.did, said))
    w = Desk([], main=[("Button", "保存(S)")]); r, _, b, said = job(w, w, 'click 0\nclick "保存"\nlook'); check("one that was there before is not new for having a letter", len(w.did) == 1 and "was there before" in said[0], (w.did, said))
    w = Desk([("Button", "Delete (Del)"), ("Button", "Cancel")]); r, asked, *_ = job(w, w, 'click 0\nclick "Delete"\nlook', yes=False); check("a Delete with its shortcut asks like any other", len(asked) == 1 and not done(w), (asked, w.did))
    # What the brain is told if there is none.
    for name, opens, main, answer, want in (("what comes closest is named", [("Button", "Create and share"), ("Button", "Cancel")], [], 'click "Create"', "nothing called 'Create' came up, but there is 'Create and share'"), ("a slip in the word", [("Edit", "Board name"), ("Edit", "Notes")], [], 'set "Bord name" "x"', "nothing called 'Bord name' came up, but there is 'Board name'"),
                                            ("only what is in the dialog", [("Button", "Make"), ("Button", "Cancel")], [("Button", "Create account")], 'click "Create"', "nothing called 'Create' came up"), ("only what the step can be for", [("Text", "Create a board"), ("Edit", "Create for"), ("Button", "Cancel")], [], 'click "Create"', "nothing called 'Create' came up")):
        w = Desk(opens, main=main); r, _, b, said = job(w, w, f'click 0\n{answer}\nlook'); check(name, said[:1] == [want] and f"Problem: {want}." in b.asked[1] and not done(w), said)
    # The yes comes from what the control says.
    ask = [("Text", "Delete all 3 boards for good?"), ("Button", "Delete"), ("Button", "Cancel")]
    w = Desk(ask); r, asked, *_ = job(w, w, 'click 0\nclick "Delete"\ndone gone "Cancel"', yes=False); check("a Delete by its name asks, and a no does nothing", asked == ["Delete"] and not done(w) and r["status"] == "declined", (asked, w.did, r))
    w = Desk(ask); r, asked, *_ = job(w, w, 'click 0\nclick "Delete"\ndone gone "Cancel"'); check("  and a yes presses it, once", asked == ["Delete"] and done(w) == [("click", "Delete")], (asked, w.did, r))
    w = Desk([("Edit", "Reason"), ("Text", "Delete all 3 boards for good?"), ("Button", "OK")]); r, asked, *_ = job(w, w, 'click 0\nset "Reason" "old"\nclick "OK"\nlook', yes=False); check("an OK asks by what the dialog says", len(asked) == 1 and "Delete all 3 boards" in asked[0] and done(w) == [("set", "Reason", "old")], (asked, w.did))
    w = Desk([("Edit", "Password"), ("Button", "Sign in")]); read = w.read
    def secret(): read(); [r.update(is_password=True) for r in w.rows.values() if r["label"] == "Password"]; return w
    w.read = secret; r, *_, said = job(w, w, 'click 0\nset "Password" "hunter2"\nlook'); check("a password is never filled in by name either", not done(w) and "type your password" in r["say"], (w.did, r, said))
    w = Desk(NEW); L = pilot.TerpPilot(w, None, None); t = threading.Timer(.4, lambda: setattr(L, "halted", True)); w.after = 9; L.brain = Brain('click 0\nset "Name" "x"\nlook'); t.start(); at = time.perf_counter(); r = L.run("do it", w, 5); check("stop is heard while it waits", r["status"] == "stopped" and time.perf_counter() - at < 1.2 and not done(w), r)
    many = Desk(NEW, main=[("ListItem", f"Board {n}") for n in range(1500)]).read(); n = byname.Names(many, 0); many.at_ = 0; many.read(); t = time.perf_counter(); hit = n.in_window(dict(do="set", name="Name"), many, True); t = 1000 * (time.perf_counter() - t); check(f"1,500 rows behind the dialog: found in {t:.0f} ms", hit[1] and t < 250, (hit[1], t))
    t = time.perf_counter(); no = n.in_window(dict(do="click", name="Make"), many, True, True)[1], n.near(dict(do="click", name="Make"), many, ("New board", 1)); t = 1000 * (time.perf_counter() - t); check(f"  and that nothing is called that, in {t:.0f} ms", no == ([], "") and t < 500, (no, t))


class Shelf(pilot.Window):
    """Rows are [role, name, enabled, parent number, optional value]. then: what a step turns them into, after how many seconds."""
    def __init__(self, rows, then=None, after=0): super().__init__(self, 1, 1); self.now, self.then, self.after, self.at_, self.did = rows, then, after, None, []; self.title = "Shelf"
    def call(self, tool, **a):
        if "element_token" in a: self.did.append((self.rows[int(a["element_token"].partition(":")[2])]["mark"])); self.at_ = self.at_ or time.perf_counter()
        return dict(ok=True, ms=1, text="", data={})
    def read(self):
        rows = self.then if self.then and self.at_ and time.perf_counter() - self.at_ >= self.after else self.now
        self.rows = {i: dict(element_index=i, role=r[0], label=r[1], value=r[4] if len(r) > 4 else "", enabled=r[2], parent_index=r[3], mark=(r[1], rows[r[3]][1] if r[3] is not None else None)) for i, r in enumerate(rows)}
        self.snapshot, self.old, self.blind, self.options, self.labels, self.tree = "s", False, False, {}, [], ""; self.text = "\n".join(r["label"] for r in self.rows.values()); return self


def approval_rows():
    """A press chosen by number must still belong to the person he was asked about."""
    def lines(names):
        return [x for n, name in enumerate(names) for x in (["ListItem", name, True, None], ["Button", "Delete", True, 2 * n])]
    def attempt(before, after, number, read=False):
        w, asked, said = Shelf(lines(before)), [], []
        def approve(what, chosen):
            asked.append((what, chosen))
            w.now = lines(after)
            if read: w.read()                  # the list may already have been read again while he was deciding
            return True
        brain = Brain(f"click {number}\nlook", 'fail "stop"')
        L = pilot.TerpPilot(w, brain, approve, lambda kind, **f: kind == "repair" and said.append(f["why"]))
        L.services = dict(pc=lambda step, w: None)
        L.run(f"Delete {before[number // 2]}", w, 5)
        return w.did, asked, said
    for read in (False, True):
        when = "before his yes" if read else "after his yes"
        did, asked, said = attempt(["Ada"], ["Bo"], 1, read)
        check(f"the only row was replaced and read {when}: no second question about Bo and no press", not did and len(asked) == 1 and said, (did, asked, said))
        did, asked, said = attempt(["Ada", "Bo"], ["Bo", "Ada"], 1, read)
        check(f"the list was re-sorted and read {when}: ask again and press only Ada", did == [("Delete", "Ada")] and len(asked) == 2, (did, asked, said))
    same = ["Ada", "Ada", "Bo"]
    did, asked, said = attempt(same, same, 5)
    check("an unchanged list with two Adas still has just one Bo", did == [("Delete", "Bo")] and len(asked) == 1 and not said, (did, asked, said))
    did, asked, said = attempt(same, same, 1)
    check("two indistinguishable Adas: neither is pressed", not did and said, (did, asked, said))

    class Transfers(Shelf):
        def call(self, tool, **a):
            if "element_token" in a:
                i = int(a["element_token"].partition(":")[2])
                self.did.append((i, self.rows[i]["label"], self.rows[i - 2]["value"], self.rows[i - 1]["label"]))
            return dict(ok=True, ms=1, text="", data={})

    def transfers(*accounts):
        return [row for n, account in enumerate(accounts) for row in (
            ["DataItem", "Transfer", True, None], ["Edit", "Recipient", True, 4 * n, "Ada"],
            ["Text", account, True, 4 * n], ["Button", "Delete", True, 4 * n])]

    work = ("Delete", ["Work"], "Work")
    def approve_work(after):
        w, asked = Transfers(transfers("Work", "Personal")), []
        def approve(what, chosen):
            asked.append((what, chosen, L.card.get("line")))
            if asked[-1] != work: return False   # never say yes to a generic question or the other account
            w.now = after
            return True
        L = pilot.TerpPilot(w, Brain("click 3\nlook", 'fail "stop"'), approve)
        L.services = dict(pc=lambda step, w: None)
        L.run("Delete Ada's transfer from Work", w, 5)
        return w.did, asked

    did, asked = approve_work(transfers("Personal", "Work"))
    check("Ada in two accounts: ask again about Work after sorting and follow only that transfer", asked == [work, work] and did == [(7, "Delete", "Ada", "Work")], (did, asked))
    did, asked = approve_work(transfers("Work", "Work"))
    check("a second Work transfer for Ada appeared during approval: neither is pressed", asked == [work] and not did, (did, asked))

    def numbered(*accounts):
        return {i: dict(role=r[0], label=r[1], enabled=r[2], parent_index=r[3], value=r[4] if len(r) > 4 else "")
                for i, r in enumerate(transfers(*accounts))}
    then, now = numbered("$10", "$20"), numbered("$20", "$10")
    check("matching amount alone cannot separate two Adas", pilot.line_mate(then, now, 3) is False)
    check("a missing Work name cannot fall back to place", pilot.line_mate(numbered("Work", "Personal"), numbered("Home", "Personal"), 3) is False)


def approval_text():
    """The program calls every row App.Person. A name beside Delete says whose it is."""
    class People(Shelf):
        def __init__(self, names, change, box):
            self.numbered = box in ("Hyperlink", "Text")
            rows = []
            for person in names:
                i = len(rows)
                rows.append(["ListItem", "App.Person", True, None])
                if box: rows.append([box, person if self.numbered else "Details", True, i])
                rows.append(["Button", "Delete", True, i])
            super().__init__(rows)
            self.box, self.width = box, 3 if box else 2
            self.title, self.people, self.change, self.reads = "People", names, change, 0
        def read(self):
            super().read()
            self.reads += 1
            if self.change == "before" and self.reads == 2: self.people = ["Bo"]
            if self.change == "sort" and self.reads == 2: self.people = self.people[::-1]
            self.labels, lines = [] if self.numbered else list(self.people), ['- Window "People"']
            for n, person in enumerate(self.people):
                i = self.width * n
                button = i + self.width - 1
                self.rows[i]["depth"], self.rows[button]["depth"] = 1, 2
                lines.append(f'  - [{i}] ListItem "App.Person" [actions=[invoke]]')
                if self.box:
                    label = person if self.numbered else "Details"
                    self.rows[i + 1].update(depth=2, label=label)
                    lines.append(f'    - [{i + 1}] {self.box} "{label}" [actions=[invoke]]')
                if not self.numbered: lines.append("  " * bool(self.box) + f'    - Text "{person}"')
                lines.append(f'    - [{button}] Button "Delete" [actions=[invoke]]')
            self.tree = "\n".join(lines)
            self.text = "\n".join([r["label"] for r in self.rows.values()] + self.labels)
            return self
        def call(self, tool, **a):
            if "element_token" in a:
                i = int(a["element_token"].partition(":")[2])
                self.did.append((i, self.people[i // self.width]))
            return dict(ok=True, ms=1, text="", data={})

    def attempt(names, change="", box=""):
        w, asked, said = People(names, change, box), [], []
        def approve(what, chosen):
            asked.append((what, chosen))
            if change == "during": w.people = ["Bo"]
            return True
        target = 0 if change == "sort" else len(names) - 1
        brain = Brain(f"click {w.width * (target + 1) - 1}\nlook", 'fail "stop"')
        L = pilot.TerpPilot(w, brain, approve, lambda kind, **f: kind == "repair" and said.append(f["why"]))
        L.services = dict(pc=lambda step, w: None)
        L.run(f"Delete {names[target]}", w, 5)
        return w.did, asked, said

    did, asked, said = attempt(["Ada"], "before")
    check("unnumbered Ada became Bo before the question: no approval and no press", not asked and not did and said, (did, asked, said))
    did, asked, said = attempt(["Ada"], "during")
    check("unnumbered Ada became Bo during approval: no second question and no press", len(asked) == 1 and not did and said, (did, asked, said))
    did, asked, said = attempt(["Ada", "Bo"])
    check("two unchanged App.Person rows: the question and the press both name Bo", asked == [("Delete", ["Bo"])] and did == [(3, "Bo")] and not said, (did, asked, said))
    did, asked, said = attempt(["Ada"])
    check("one unchanged App.Person row: the approved press still reaches Ada", len(asked) == 1 and did == [(1, "Ada")] and not said, (did, asked, said))
    for box in ("Group", "Pane"):
        did, asked, said = attempt(["Ada"], "before", box)
        check(f"inside a numbered {box}: Ada became Bo before approval, no question and no press", not asked and not did and said, (did, asked, said))
        did, asked, said = attempt(["Ada"], "during", box)
        check(f"inside a numbered {box}: Ada became Bo during approval, no second question and no press", len(asked) == 1 and not did and said, (did, asked, said))
        did, asked, said = attempt(["Ada", "Bo"], "sort", box)
        check(f"inside a numbered {box}: after sorting, ask about Ada and follow her from 2 to 5", asked == [("Delete", ["Ada"])] and did == [(5, "Ada")] and not said, (did, asked, said))
    for role in ("Hyperlink", "Text"):
        did, asked, said = attempt(["Ada"], "before", role)
        check(f"numbered {role} beside Delete changed before approval: no question and no press", not asked and not did and said, (did, asked, said))
        did, asked, said = attempt(["Ada"], "during", role)
        check(f"numbered {role} beside Delete changed during approval: no second question and no press", len(asked) == 1 and not did and said, (did, asked, said))
        did, asked, said = attempt(["Ada", "Bo"], "sort", role)
        check(f"numbered {role} beside Delete moved: ask about Ada and follow her from 2 to 5", asked == [("Delete", ["Ada"])] and did == [(5, "Ada")] and not said, (did, asked, said))
        did, asked, said = attempt(["Ada", "Ada"], box=role)
        check(f"two identical {role} names beside Delete: neither is pressed", not did and said, (did, asked, said))
        did, asked, said = attempt(["Ada"], box=role)
        check(f"unchanged {role} beside Delete: one approved press on Ada", len(asked) == 1 and did == [(2, "Ada")] and not said, (did, asked, said))


def in_numbers():
    """Steps with the numbers that the brain saw, in a normal window: there a number is only a place in the list, and what stands there can be another control by then."""
    B, E, L = "Button", "Edit", "ListItem"
    form = lambda on: [[E, "Name", True, None], [B, "Create", on, None]]
    for after in (0, .4):
        w = Shelf(form(False), form(True), after); r, _, _, said = job(w, w, 'set 0 "Lisbon"\nclick 1\nlook'); check(f"a button that lights up {after} s after the text before it was written is pressed", [x[0] for x in w.did] == ["Name", "Create"], (w.did, said))
    w = Shelf([["RadioButton", "Other", True, None], [E, "Width", False, None]], [["RadioButton", "Other", True, None], [E, "Width", True, None]], .2); r, _, _, said = job(w, w, 'click 0\nset 1 "20"\nlook'); check("so is a box that a choice makes ready", [x[0] for x in w.did] == ["Other", "Width"], (w.did, said))
    w = Shelf(form(False)); t = time.perf_counter(); r, _, _, said = job(w, w, 'set 0 "Lisbon"\nclick 1\nlook'); check("one that stays off is not, and that is said", [x[0] for x in w.did] == ["Name"] and said == ["'Create' is disabled"] and time.perf_counter() - t < 2.5, (w.did, said))
    w = Shelf([[E, "Name", True, None], [B, "Next", False, None]], [[E, "Name", True, None], [B, "Delete all", True, None]], .2); r, asked, _, said = job(w, w, 'set 0 "Lisbon"\nclick 1\nlook'); check("nor one that says something else once it is on", [x[0] for x in w.did] == ["Name"] and not asked, (w.did, asked, said))
    bills = lambda *n: [[B, "Refresh", True, None]] + [[L, f"Invoice {x}", True, None] for x in n]
    for name, then, want in (("one more on top: the one that was meant", bills(1003, 1002, 1001), ["Invoice 1002"]), ("it is gone, and the next one stands there: none", bills(1001, 1000), []), ("only another one is left: none", bills(1001), [])):
        w = Shelf(bills(1002, 1001), then); r, _, _, said = job(w, w, "click 0\nclick 1\nlook"); check(f"lines that only differ in a number, {name}", [x[0] for x in w.did[1:]] == want, (w.did, said))
    w = Shelf([[B, "Refresh", True, None], [B, "Unread 3", True, None]], [[B, "Refresh", True, None], [B, "Unread 4", True, None]]); job(w, w, "click 0\nclick 1\nlook"); check("a count that goes on is still the same button", [x[0] for x in w.did[1:]] == ["Unread 4"], w.did)
    def lines(*names): return [[B, "Refresh", True, None]] + [x for n, name in enumerate(names) for x in ([L, name, True, None], [B, "Open", True, 1 + 2 * n])]
    invoices = lines("Invoice 1001", "Invoice 1002")
    w = Shelf(invoices, lines("Invoice 1001", "Invoice 1003")); _, asked, brain, said = job(w, w, "click 2\nclick 4\nlook")
    check("the second invoice was replaced: stop after the first and look again", w.did == [("Open", "Invoice 1001")] and not asked and said and "the lines moved" in said[0] and "Invoice 1003" in brain.asked[-1], (w.did, asked, said))
    w = Shelf(invoices, lines("Invoice 1002", "Invoice 1003", "Invoice 1001")); job(w, w, "click 2\nclick 4\nlook")
    check("a new invoice and a re-sort: open the two that were meant", w.did == [("Open", "Invoice 1001"), ("Open", "Invoice 1002")], w.did)
    for name, before, after, number in (
            ("the only line changed", lines("Ada"), lines("Ben"), 2),
            ("the name now stands twice", lines("Ada", "Ben"), lines("Ada", "Ada"), 2),
            ("two of that name became one", lines("Ada", "Ada"), lines("Ada"), 2),
            ("the invoice itself now stands twice", bills(1001, 1002), bills(1001, 1002, 1002), 2),
            ("the invoice itself was replaced", bills(1001, 1002), bills(1001, 1003), 2),
            ("the only invoice was replaced", bills(1002), bills(1003), 1)):
        w = Shelf(before, after); _, _, _, said = job(w, w, f"click 0\nclick {number}\nlook")
        check(f"{name}: no second press", w.did == [("Refresh", None)] and said, (w.did, said))
    def nested(name): return [[B, "Refresh", True, None], ["TreeItem", name, True, None], ["Group", "Actions", True, 1], [B, "Open", True, 2]]
    w = Shelf(nested("Ada"), nested("Ben")); job(w, w, "click 0\nclick 3\nlook")
    check("a group between the button and the line does not hide a change", w.did == [("Refresh", None)], w.did)
    def grouped(n): return [[B, "Refresh", True, None], ["Group", f"Invoice {n}", True, None], [B, "Open", True, 1]]
    w = Shelf(grouped(1002), grouped(1003)); job(w, w, "click 0\nclick 2\nlook")
    check("a group can name the line by itself", w.did == [("Refresh", None)], w.did)
    def table(*people):
        return [[B, "Refresh", True, None]] + [x for n, (who, amount) in enumerate(people) for x in (
            ["DataItem", "Invoice", True, None], [B, "Open", True, 1 + 4 * n], [E, "Name", True, 1 + 4 * n, who], [E, "Amount", True, 1 + 4 * n, amount])]
    ana, bob = ("Ana", "10"), ("Bob", "20")
    for role, title, column in (("DataItem", "Invoice", "Invoice number"), ("DataItem", "Invoice", "Invoice #"), ("DataItem", "Order", "Order number"),
                                (L, "", "Name"), (L, "", "ID"), ("DataItem", "", "Name"), ("DataItem", "", "ID")):
        def records(*numbers):
            return [[B, "Refresh", True, None]] + [x for n, number in enumerate(numbers) for x in (
                [role, title, True, None], [B, "Open", True, 1 + 5 * n], [E, column, True, 1 + 5 * n, str(number)],
                [E, "Recipient", True, 1 + 5 * n, "Bob"], [E, "Quantity", True, 1 + 5 * n, str(n + 1)])]
        w = Shelf(records(1002), records(1003)); _, _, _, said = job(w, w, "click 0\nclick 2\nlook")
        check(f"{role} {title!r}: {column} changed for the same recipient", w.did == [("Refresh", None)] and said, (w.did, said))
        w = Shelf(records(1001, 1002), records(1002, 1001)); r, _, _, said = job(w, w, "click 0\nclick 7\nlook")
        check(f"{role} {title!r}: follow {column} after a re-sort and a quantity change", w.did[1:] == [("Open", title)] and r["steps"][-1]["id"] == 2, (w.did, r["steps"], said))
    for name, before, after, number, opened in (
            ("the only recipient changed", table(bob), table(("Kim", "20")), 2, False),
            ("the same name now stands twice with different amounts", table(ana, bob), table(("Bob", "10"), bob), 6, False),
            ("only the number in the name changed", table(ana, ("Customer 1002", "20")), table(ana, ("Customer 1003", "20")), 6, False),
            ("the only amount changed", table(bob), table(("Bob", "21")), 2, True),
            ("the names have numbers and the amount changed", table(("Customer 1001", "10"), ("Customer 1002", "20")), table(("Customer 1001", "10"), ("Customer 1002", "21")), 6, True)):
        w = Shelf(before, after); _, _, _, said = job(w, w, f"click 0\nclick {number}\nlook")
        check(f"the name in the cell counts: {name}", w.did[1:] == [("Open", "Invoice")] * opened, (w.did, said))
    def editor(who): return [["Group", "Details", True, None], [E, "Name", True, 0, who], [B, "Refresh", True, 0], [B, "Preview", True, 0]]
    w = Shelf(editor("Bob"), editor("Kim")); _, _, _, said = job(w, w, 'set 1 "Kim"\nclick 2\nclick 3\nlook')
    check("editing Name in a form still lets the next press through", [x[0] for x in w.did] == ["Name", "Refresh", "Preview"], (w.did, said))
    for name, after, opened in (("a different person", table(ana, ("Kim", "20")), False), ("a different amount", table(ana, ("Bob", "21")), True), ("the same cells twice", table(bob, bob), False)):
        w = Shelf(table(ana, bob), after); _, _, _, said = job(w, w, "click 0\nclick 6\nlook")
        check(f"the lines have the same name but the cells show {name}", w.did[1:] == [("Open", "Invoice")] * opened, (w.did, said))
    for name, then, want in (("a line came on top", lines("New", "Ada", "Ben"), [("Open", "Ada")]), ("the line before it is gone", lines("Ben"), []), ("the lines changed places", lines("Ben", "Ada"), [("Open", "Ada")]), ("a line came below", lines("Ada", "Ben", "Cleo"), [("Open", "Ada")]), ("nothing moved", lines("Ada", "Ben"), [("Open", "Ada")])):
        w = Shelf(lines("Ada", "Ben"), then); r, _, _, said = job(w, w, "click 0\nclick 2\nlook"); check(f"the same button on every line, {name}: {'the one of that line' if want else 'none'}", w.did[1:] == want, (w.did, said))

    flat = lambda *names: [[B, "Refresh", True, None]] + [x for name in names for x in ([L, name, True, None], [B, "Open", True, None])]
    for name, then, want in (("a line came on top: none", flat("New", "Ada", "Ben"), []), ("a line came below", flat("Ada", "Ben", "Cleo"), [("Open", None)])):
        w = Shelf(flat("Ada", "Ben"), then); r, _, _, said = job(w, w, "click 0\nclick 2\nlook"); check(f"where nothing says which line a button is on, {name}", w.did[1:] == want, (w.did, said))
    for name, stay in (("names beside them", lambda *on: [x for i, n in enumerate(("Ada", "Ben", "Cleo")) for x in (["Text", n, True, None], [B, "Following" if i in on else "Follow", True, None])]), ("nothing beside them", lambda *on: [[B, "Following" if i // 2 in on and i % 2 else "Follow" if i % 2 else "", True, None] for i in range(6)])):
        w = Shelf(stay(), stay(0)); r, _, _, said = job(w, w, "click 1\nclick 3\nlook"); check(f"a button that says something else once it was pressed moved nothing, {name}: the next one is pressed", len(w.did) == 2 and not said, (w.did, said))
    turned = lambda *names: [x for i, n in enumerate(names) for x in (["Text", n, True, None], [B, "Following" if n == "Ada" else "Follow", True, None])]
    w = Shelf([["Text", n, True, None] if j == 0 else [B, "Follow", True, None] for n in ("Ada", "Ben", "Cleo") for j in (0, 1)], turned("Ada", "New", "Ben")); r, _, _, said = job(w, w, "click 1\nclick 3\nlook"); check("  but not where the names moved as well", len(w.did) == 1 and "the lines moved" in said[0], (w.did, said))
    many = {i: dict(role=B if i % 2 else L, label="Open" if i % 2 else f"Line {i}", parent_index=None) for i in range(5000)}; t = time.perf_counter(); pilot.line_mate(many, many, 4001); t = 1000 * (time.perf_counter() - t); check(f"5,000 of them cost {t:.0f} ms", t < 400, t)


class Site(pilot.Window):
    """A page: rows are (number, role, name, in a dialog, place). The press on number 1 turns the first list into the second."""
    def __init__(self, was, now, url="https://practice.test/a", to=None, slow=0):
        super().__init__(None, 1, 1); self.sides, self.url, self.to, self.slow, self.up, self.did, self.title, self.tabs, self.snapshot, self.told = (was, now), url, to or url, slow, None, [], "Practice", [dict(id=900, role="TabItem", label="Create", selected=True)], True, None
    def tap(self): pass
    def coming(self): return self.up is not None and time.perf_counter() - self.up < self.slow
    def steady(self):
        side = self.sides[self.up is not None]; self.url = self.to if self.up else self.url
        self.body = [dict(id=i, role=role, label=label, value="", selected=None, focused=False, hint="", enabled=True, dialog=dialog, at=(x, y, x + 80, y + 20)) for i, role, label, dialog, (x, y) in side]
        self.rows = {r["id"]: r for r in self.tabs + self.body if r["role"] != "Text"}; self.labels, self.blind = [r["label"] for r in self.body if r["role"] == "Text"], False; self.text = "\n".join(r["label"] for r in self.body); return self
    read = recent = steady
    def settle(self): return self
    def cursor(self): return None
    def picking(self): return []
    def his(self, r): return False
    def value_of(self, r): return ""
    def reach(self, r): return True
    def signature(self, step): return self.url, step.get("id")
    def whose(self, id, alone=True): return self.around(id)[0]
    def around(self, id): return ("A dialog\n" + "\n".join(self.labels), True) if self.rows[id]["dialog"] else ("", False)
    def describe(self): return self.text
    def click(self, r): self.did.append(r["id"]); self.up = time.perf_counter() if r["id"] == 1 else self.up


def earlier_request():
    """What the brain saw for one request must not hold back the next one, when an add-on or a routine does that without a brain."""
    w = Desk([("Button", "Save"), ("Button", "Cancel")], main=[("Button", "Save")]); L = pilot.TerpPilot(w, Brain('fail "two rows"'), None); L.run("how many rows are there", w, 5)
    w.at_ = 0; w.read()         # he opens the dialog himself, and then says which of the two he means, by its number on the glass
    steps, was = [dict(do="click", id=0)], pilot.cursor; L.services = dict(numbers=lambda step, window: L.act(steps[0], window))
    L.host = type("Host", (), dict(quick=lambda s, goal, page: dict(do="numbers"), owner=lambda s, do: None, addons={}))()
    r = L.run("click number 1", w, 5, object(), quick=True); check("a dialog that he opened since the last request does not stop a press he pointed at", w.did == [("click", "Save", True)], (r, w.did))
    try:
        pilot.cursor = lambda window: (7, "Edit", "Search"); L.brain = Brain('fail "nothing"'); L.host = None; L.run("what is this", w, 5)
        typed = []; pilot.cursor = lambda window: (9, "Edit", "Notes"); w.call = lambda tool, **a: (typed.append((tool, a.get("text"))), dict(ok=True, ms=1, text="", data={}))[1]
        L.send = lambda window, tool, **a: w.call(tool, **a); steps[0] = dict(do="type", text="hello"); L.host = type("Host", (), dict(quick=lambda s, goal, page: dict(do="numbers"), owner=lambda s, do: None, addons={}))()
        r = L.run("type my greeting", w, 5, object(), quick=True); check("nor does it matter where the cursor was then", typed == [("type_text", "hello")], (r, typed))
    finally: pilot.cursor = was


def on_pages():
    base = [(1, "Button", "Open", False, (10, 10)), (2, "Button", "Save", False, (10, 50))]; box = [(7, "Button", "Save", True, (400, 300)), (8, "Button", "Cancel", True, (500, 300))]
    for name, page, answer, want in (("the new one in a dialog, not the one behind it", Site(base, base + box), "Save", [1, 7]), ("a page whose background is taken away behind the dialog", Site(base, box), "Save", [1, 7]),
            ("the old button, drawn anew", Site(base, [(1, "Button", "Open", False, (10, 10)), (12, "Button", "Save", False, (10, 50))]), "Save", [1]), ("the same in a dialog", Site(base, [(1, "Button", "Open", False, (10, 10)), (12, "Button", "Save", True, (10, 50))]), "Save", [1]),
            ("two new ones", Site(base, base + [(7, "Button", "Create", True, (400, 300)), (8, "Button", "Create", True, (500, 300))]), "Create", [1]), ("a part that opens in the page", Site(base, base + [(7, "Button", "Create", False, (10, 90))]), "Create", [1, 7]),
            ("with its shortcut in the name", Site(base, base + [(7, "Button", "Create (Ctrl+Enter)", True, (400, 300))]), "Create", [1, 7]), ("only one that was there, with its shortcut", Site([*base, (5, "Button", "Reply (Ctrl+R)", False, (10, 90))], [*base, (5, "Button", "Reply (Ctrl+R)", False, (10, 90))]), "Reply", [1]),
            ("a tab of the browser with that name", Site(base, base), "Create", [1]), ("another page", Site(base, [(7, "Button", "Create", False, (10, 90))], to="https://practice.test/b"), "Create", [1]), ("a dialog with an address of its own", Site(base, base + [(7, "Button", "Create", True, (400, 300))], to="https://practice.test/a/new"), "Create", [1, 7]),
            ("a page that only moved", Site(base, [(1, "Button", "Open", False, (10, -200)), (7, "Button", "Reply", False, (10, 90))]), "Reply", [1]), ("a page that does not stop loading", Site(base, base + box, slow=99), "Save", [1])):
        r, _, b, said = job(page, None, f'click 1\nclick "{answer}"\nlook'); check(f"on a page, {name}: {'pressed' if len(want) > 1 else 'nothing is pressed'}", page.did == want, (page.did, said))

    pager = lambda *n: [(1, "Button", "Open", False, (10, 10))] + [(20 + i, "Button", str(x), False, (10 + 90 * i, 50)) for i, x in enumerate(n)]
    for name, then, want in (("the page numbers moved on, and the button of 5 is the one of 6 now: nothing is pressed", pager(4, 5, 6), [1]), ("a count that went up is still the same button", pager(3, 4, 6), [1, 22]), ("nothing moved", pager(3, 4, 5), [1, 22])):
        page = Site(pager(3, 4, 5), then); r, _, b, said = job(page, None, "click 1\nclick 22\nlook"); check(f"on a page, {name}", page.did == want, (page.did, said))


# ---- the real thing -----------------------------------------------------------------
PAGE = """<!doctype html><title>Practice</title><style>body{font:16px sans-serif;height:3000px}dialog,[role=dialog]{padding:20px}[role=dialog]{position:fixed;top:200px;left:300px;background:#fff;border:1px solid}</style><script>did=[];d=x=>did.push(x);
function soon(f){setTimeout(f,400)}
function box(html){let e=document.createElement('div');e.setAttribute('role','dialog');e.setAttribute('aria-label','Box');e.innerHTML=html;document.body.append(e)}</script>
<button onclick="d('saved behind')">Save</button> <button onclick="soon(()=>m.showModal())">New board</button> <button onclick="soon(()=>box('<button onclick=d(1)>Create</button> <button onclick=d(2)>Create</button>'))">Two alike</button>
<button onclick="d('nothing')">Nothing</button> <button onclick="soon(()=>box('<p>Delete the board Trip?</p><button onclick=&quot;d(\\'deleted\\')&quot;>Delete</button>'))">Remove</button> <button onclick="soon(()=>box('<label>Title <input aria-label=Title></label><button onclick=&quot;d(\\'made \\'+document.querySelector(\\'[aria-label=Title]\\').value);this.parentNode.remove()&quot;>Save</button>'))">Rename</button>
<dialog id=m aria-label="New board"><p>What should it be called?</p><input aria-label="Name"><button onclick="d('made '+document.querySelector('[aria-label=Name]').value);m.close()">Create</button><button onclick="m.close()">Cancel</button></dialog>"""


class Serve(http.server.BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(PAGE.encode())
    def log_message(self, *a): pass


def real():
    import desk, lab_chrome as lc, native
    from desktop import Desktop; from hands import Hands
    hands = Hands("byname"); hands.call("set_agent_cursor_enabled", enabled=False); D, site = None, None
    def number(w, label): w.read(); return next(i for i, r in w.rows.items() if (r.get("label") or "") == label and r["role"] == "Button")
    def tries(cases, start, did):
        for name, opens, answer, want, ask, yes in cases:
            w = start(); did(); L = job(w, hands, (opens if " > " in opens else f"click {number(w, opens)}") + f"\n{answer}", yes, then='done "Done."'); r, asked, b, said = L; time.sleep(.4); got = did()
            check(f"{name} ({r['total_ms']} ms, {len(b.asked)} answer{'s' * (len(b.asked) > 1)})", got == want and bool(asked) == ask, (got, asked, said, r["status"]))
    try:
        D = desk.Desk("byname", "dialogs.ps1"); old = 0
        def did(): nonlocal old; all_ = [str(x) for x in D.state()["did"] or []]; got, old = all_[old:], len(all_); return got
        def start():            # every try starts with only the main window
            d = Desktop(hands, only={D.pid}); d.watching = False; x = next(x for x in d.windows() if x["title"] == "Boards" and not native.u.GetWindow(x["window_id"], 4))
            for _ in range(20):
                if not (up := native.popups(x["window_id"])): break
                for h in up: native.u.PostMessageW(h, 0x10, 0, 0)
                time.sleep(.2)
            return d.at(x)
        tries([("window: a new board in one answer", "New board...", 'set "Name" "Lisbon"\nclick "Create"\ndone shows "Lisbon"', ["made Lisbon"], False, True), ("a dialog that takes a second to come", "Slow...", 'set "Name" "Rome"\nclick "Create"\ndone shows "Rome"', ["made Rome"], False, True),
               ("Save in the dialog, not the one behind it", "Export...", 'click "Save"\nlook', ["exported"], False, True), ("two buttons of one name", "Two alike...", 'click "Create"\nclick "Create"\nlook', [], False, True), ("another word on the button", "Other words...", 'click "Create"\nlook', [], False, True),
               ("nothing opens", "Nothing", 'click "Create"\nlook', ["nothing"], False, True), ("Delete asks, and a no does nothing", "Remove...", 'click "Delete"\nlook', [], True, False), ("  a yes does it", "Remove...", 'click "Delete"\nlook', ["deleted"], True, True),
               ("the file window of Windows itself", "Save as...", 'set "File name" "practice list"\nclick "Save"\nlook', ["saved as practice list.txt"], False, True),
               ("from a menu into the dialog it opens", 'menu "File" > "Close board"', 'click "Don\'t keep"\nlook', ["closed"], False, True),
               ("OK under a question nobody has read", "Question...", 'click "OK"\nlook', [], False, True)], start, did)
        site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Serve); threading.Thread(target=site.serve_forever, daemon=True).start(); where = f"127.0.0.1:{site.server_port}"
        pid, hwnd = lc.reuse(hands, f"http://{where}/"); time.sleep(2); d = Desktop(hands, only={pid}); d.watching = False; tab = lc.Tab(next(x for x in lc.pages() if where in x["url"])["webSocketDebuggerUrl"])
        def fresh(): tab.js("location.reload()"); time.sleep(1); return next(d.at(x) for x in d.windows() if x["window_id"] == hwnd)
        tries([("page: a new board in one answer", "New board", 'set "Name" "Lisbon"\nclick "Create"\nlook', "made Lisbon", False, True), ("Save in the dialog, not the one behind it", "Rename", 'set "Title" "Oslo"\nclick "Save"\nlook', "made Oslo", False, True), ("two buttons of one name", "Two alike", 'click "Create"\nlook', "", False, True),
               ("nothing opens, and the old Save stays alone", "Nothing", 'click "Save"\nlook', "nothing", False, True), ("Delete asks, and a no does nothing", "Remove", 'click "Delete"\nlook', "", True, False), ("  a yes does it", "Remove", 'click "Delete"\nlook', "deleted", True, True)], fresh, lambda: tab.js("did.splice(0).join()") or "")
        tab.close()
    finally:
        if D: D.close()
        if site: site.shutdown()
        if lc.mine(): lc.stop()
        hands.close()


if __name__ == "__main__":
    if "real" in sys.argv:
        if not os.environ.get("TERPPILOT_LAB"): sys.exit("run this through lab/aside.py")
        real()
    else: written(); table(); in_dialogs(); in_numbers(); approval_rows(); approval_text(); earlier_request(); on_pages()
    print(f"{good} of {good + bad} right"); sys.exit(bool(bad))
