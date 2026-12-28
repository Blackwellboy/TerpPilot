"""undo.py's CONTRACT: what each kind of step leaves behind, and that "undo that" never passes over what is out already for something older.

    python lab/undone_test.py                 no model, no window: a form in memory, and a file in a folder of its own
"""
from here import LAB, ROOT, SCRATCH
import ast, os, shutil, sys, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import bulk, pilot, rest, undo
SRC, D, bad = Path(ROOT), Path(SCRATCH) / "undone", []
SRC = SRC if (SRC / "undo.py").exists() else SRC / "src"
Fake = types.SimpleNamespace


def check(name, ok, got=""):
    ok or bad.append(name); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(got)[:400]}", flush=True)


def kinds():
    """Every kind that a part in src says it does, read from the files, so that no part has to start for it."""
    for p in sorted(SRC.glob("*.py")):
        for c in ast.walk(ast.parse(p.read_text("utf-8-sig"))):
            for a in c.body if isinstance(c, ast.ClassDef) else ():
                for t in a.targets if isinstance(a, ast.Assign) else ():
                    pairs = zip(t.elts, a.value.elts) if isinstance(t, ast.Tuple) and isinstance(a.value, ast.Tuple) else [(t, a.value)]
                    for n, v in pairs:
                        if getattr(n, "id", "") == "DO":
                            yield from ((x, p.name) for x in (ast.literal_eval(v) if isinstance(v, (ast.Set, ast.Tuple, ast.List, ast.Dict)) else ()))


class Form:
    """Boxes and a button in a program. stop: at how many rows he says stop."""
    app = title = "Members"; blind, painted, text = False, None, ""
    def __init__(s): s.now, s.saved, s.stop, s.at, s.snapshot = dict(Name="", Email=""), [], None, dict(window_id=0), 0; s.read()
    def read(s): s.labels, s.rows = [], {i: dict(role="Edit", label=k, value=v) for i, (k, v) in enumerate(s.now.items(), 1)} | {9: dict(role="Button", label="Register", value=None)}; return s
    def call(s, what, element_token, value=None, **at):
        if what == "set_value": s.now[s.rows[int(element_token.split(":")[1])]["label"]] = value
        else: s.saved.append(tuple(s.now.values())); s.now = dict(Name="", Email=""); s.L.halted = len(s.saved) == s.stop
        return dict(ok=True, text="")


class Reads:
    """A part that only looks something up."""
    DO, text = {"weather", "peek", "recall", "newkind"}, "It is dry."
    def serve(s, step, window): return s.text


def room():
    form, yes = Form(), []
    form.L = L = pilot.TerpPilot(Fake(call=form.call), Fake(knows=""), lambda *a, **k: yes.append(a) or True, lambda *a, **k: None)
    vars(L).update(guest=None, spoken="put these into the form", order="", goal="", began=1, first=0, waited=0, halted=False)
    sheet = [["Name", "Email"]] + [[f"Person {n}", f"p{n}@x.example"] for n in range(12)]
    host = Fake(terppilot=L, hands=L.hands, push=lambda **m: None, approve=L.approve, private=lambda: None, shown=0, said="", order="", system=None, log=lambda *a, **k: None, title=lambda n: n,
                gdocs=Fake(beyond="", rows=lambda name: (list(enumerate(sheet)), "Members")))
    host.addons = dict(bulk=bulk.Bulk(host), rest=rest.Rest(host), reads=Reads()); host.owner = lambda do: next((a for a in host.addons.values() if do in a.DO), None); L.host = host
    return form, L, host


def moved(L):
    """An older request of his: a file was moved."""
    shutil.rmtree(D, True); (D / "to").mkdir(parents=True); a, b = D / "a.txt", D / "to" / "a.txt"; a.write_text("x"); L.past.begin(); os.replace(a, b)
    L.past.add("files", "a.txt", lambda: os.replace(b, a)); L.past.begin(); return a


def back(L):
    L.past.begin(); return undo.take(L, dict(do="undo"))


EACH = dict(do="each", rows="sheet Members", then=[9])


def table():
    found, code = dict(kinds()), undo.CONTRACT
    check(f"the {len(found)} kinds are read from the files", {"rest", "each", "sys", "recall", "his turn"} <= found.keys() and len(found) > 45, found)
    lost = {k: f for k, f in ({**found, **dict.fromkeys(pilot.HOST, "pilot.py")}).items() if k not in code}; check("each of them stands in undo.CONTRACT", not lost, lost)
    old = code.keys() - found.keys() - pilot.HOST; check("and nothing there is gone from the program", not old, old)
    check("with one of the four words", set(code.values()) == {"reads", "notes", "final", "unknown"}, code)
    odd = [k for k, v in undo.QUIET.items() if k not in code or v is None and code[k] == "final" and k != "rest" or v is not None and code[k] != "final"]; check("QUIET and CONTRACT say the same", not odd, odd)


def forms():
    form, L, host = room(); a = moved(L)
    L.serve(dict(EACH), form); r = back(L); check("each: a list was sent off, and undo says so and leaves the older file where it is", len(form.saved) == 12 and r and not r[0] and '"Register" 12 times' in r[1] and "cannot be taken back" in r[1] and not a.exists(), r)
    r = back(L); check("said once more, it still does not reach for the older one", not a.exists(), r)
    r = undo.take(L, dict(do="undo", what="files")); check("but undo the files does", r[0] and a.exists(), r)
    form, L, host = room(); a = moved(L); form.stop = 3
    try: L.serve(dict(EACH), form); r = "it went on"
    except pilot.Halt: r = "stopped"
    L.halted = False; check("each: he says stop after three rows, and that something is there is known", (r, len(form.saved), L.midway()) == ("stopped", 3, (True, False)), (r, form.saved, L.midway()))
    r = back(L); check("  undo tells of the three", r and '"Register" 3 times' in r[1] and not a.exists(), r)
    form, L, host = room(); a = moved(L); host.gdocs.rows = lambda name: ([(0, ["Name", "Email"])], "Members")
    try: L.serve(dict(EACH), form)
    except pilot.Stop: pass
    r = back(L); check("each: it broke off before the first press, so undo is about the file", r and r[0] and a.exists(), r)
    form, L, host = room(); a = moved(L); L.approve = host.approve = lambda *b, **k: False
    try: L.serve(dict(EACH), form)
    except pilot.No: pass
    r = back(L); check("each: he said no to the card, the same", not form.saved and r and r[0] and a.exists(), r)


def likes():
    """Stopped right after a press that nobody saw through: two can be put back, the third stays, and nothing older is reached for."""
    form, L, host = room(); a = moved(L)
    def press(self, step):
        for i in range(3): self.pressed.append(((f"post {i}",), "Like")); i < 2 and (self.did.append(dict(n=i)), self.done.append(f"post {i}"))
        raise pilot.Halt()
    was, put = (bulk.Bulk.press, bulk.Bulk.back), []; bulk.Bulk.press, bulk.Bulk.back = press, lambda self, items, window: put.extend(items) or []
    try: L.serve(dict(do="each", press="Like"), form)
    except pilot.Halt: pass
    finally: bulk.Bulk.press = was[0]
    L.halted = False; r = back(L); check("likes: he stopped after the third. Two go back, and he hears of the one that stays", len(put) == 2 and r and "2 back" in r[1] and "1 more" in r[1], r)
    r = back(L); bulk.Bulk.back = was[1]; check("  once more: nothing older is reached for", not a.exists() and r and "1 more" in r[1], r)


def rows():
    """rest.py around a stand-in for the filling in: what it learned from his hands has a test of its own."""
    def run(n, stop=False, ready=None):
        form, L, host = room(); a, part = moved(L), host.addons["rest"]; plan = Fake(items=[], spot=None, site="", above=[]); part.ready = ready or (lambda *b: (plan, None)); part.form = lambda *b: form
        def fill(self, step):
            for i in range(n): self.pressed.append(((f"row {i}",), rest.called(dict(do="click", name="Save"))))
            if stop: raise pilot.Halt()
        was, rest.Filler.fill = rest.Filler.fill, fill
        try: L.serve(dict(do="rest", act="go"), form)
        except pilot.Halt: pass
        finally: rest.Filler.fill = was
        return back(L), a, L, form, part
    r, a, *_ = run(40); check("rest: 40 forms were sent off, and undo says so and leaves the older file where it is", r and '"Save" 40 times' in r[1] and not a.exists(), r)
    r, a, *_ = run(7, True); check("rest: stopped after seven, the same", r and '"Save" 7 times' in r[1] and not a.exists(), r)
    r, a, L, form, part = run(5); L.past.done.clear(); a = moved(L); part.ready = lambda *b: (None, "All rows of that list are done."); L.serve(dict(do="rest", act="go"), form)
    r = back(L); check("rest: a later step that sends nothing does not count the rows of the one before", r and r[0] and a.exists(), r)


def looks():
    for do in ("weather", "peek", "recall"):
        form, L, host = room(); a = moved(L); L.serve(dict(do=do), None); r = back(L); check(f"{do}: only a look, so undo moves the file back", r and r[0] and a.exists(), r)
    for step in (dict(do="call", act="muted"), dict(do="saved", act="list"), dict(do="renew", act="look"), dict(do="quiz")):
        form, L, host = room(); a = moved(L); Reads.DO = Reads.DO | {step["do"]}; L.serve(step, None); r = back(L); check(f"{step}: the same", r and r[0] and a.exists(), r)
    form, L, host = room(); a = moved(L); L.serve(dict(do="newkind"), None); r = back(L); check("a kind from somebody else's add-on is said to be done, as before", r and not r[0] and "It is dry" not in r[1] and not a.exists(), r)


for f in (table, forms, likes, rows, looks):
    try: f()
    except Exception as e: import traceback; traceback.print_exc(); check(f"{f.__name__} ran to its end", False, repr(e))
shutil.rmtree(D, True); print("all good" if not bad else f"{len(bad)} failed"); sys.exit(bool(bad))
