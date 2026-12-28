"""Rows into a form, and lists of buttons: tried again after a break, rows that are the same, forms that write a value their own way. All in memory, without a window or a model.

    python lab/bulkrows_test.py
"""
import os, sys, tempfile, time
from types import SimpleNamespace as Fake
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"), os.path.dirname(os.path.abspath(__file__))]; sys.stdout.reconfigure(encoding="utf-8")
import bulk
from pilot import TerpPilot
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class Form:
    """A program's form. write: how it shows what was typed; save: what it makes of a press (None: it takes the row and empties itself)."""
    app = title = "Members"; blind, painted, text = False, None, ""

    def __init__(s, *fields, write=lambda label, x: x, save=None):
        s.now, s.start, s.kinds, s.write, s.save = {k: "" for k in fields}, {k: "" for k in fields}, dict.fromkeys(fields, "Edit"), write, save
        s.saved, s.at, s.snapshot, s.stuck, s.note, s.works, s.later = [], dict(window_id=0), 0, 0, "", True, None; s.read()

    def read(s):
        if s.later and time.perf_counter() > s.later[0]: todo, s.later = s.later[1], None; todo()
        s.rows = {i: dict(role=s.kinds[k], label=k, value=v, selected=v if s.kinds[k] == "CheckBox" else None) for i, (k, v) in enumerate(s.now.items(), 1)} | {9: dict(role="Button", label="Save", value=None, enabled=s.works)} | ({10: dict(role="Text", label=s.note, value=None)} if s.note else {})
        s.labels = []; return s

    def take(s): s.saved.append(tuple(s.now.values())); s.now, s.works = dict(s.start), True

    def call(s, what, element_token, value=None, **at):
        row = s.rows[int(element_token.split(":")[1])]
        if what == "set_value":
            if s.stuck: s.stuck -= 1; return dict(ok=False, text="the box is busy")
            s.now[row["label"]] = s.write(row["label"], value)
        elif s.kinds.get(row["label"]) == "CheckBox": s.now[row["label"]] = not s.now[row["label"]]
        elif s.save: s.save(s)
        else: s.take()
        return dict(ok=True, text="")


class Room:
    """The step as the planner gives it, as often as wanted within one request."""
    def __init__(s, form, copied=""):
        L = s.L = object.__new__(TerpPilot); s.form, s.asked, s.yes = form, [], lambda what: True
        vars(L).update(guest=None, host=None, brain=Fake(knows=""), spoken="put them in", order="put them in", goal="put them in", steps=[], warned=set(), out=["", ""], lately=[], waited=0, began=1, first=0, report="", draft=None, check=lambda: None)
        form.options = {}; s.push = lambda **m: None
        s.host = Fake(terppilot=L, hands=Fake(call=form.call), push=lambda **m: s.push(**m), approve=lambda what, item="", many=(): (s.asked.append(list(many)), s.yes(what))[1], private=lambda: None, shown=0, addons={}, said="put them in",
                      system=Fake(clip=Fake(look=lambda: ("text", copied)), selected=lambda w: copied))
        s.bulk = bulk.Bulk(s.host)

    def go(s, rows="clipboard", **more):
        s.form.read()
        try: return s.bulk.serve(dict(do="each", rows=rows, then=[9], **more), s.form)
        except Exception as e: return f"{type(e).__name__}: {e}"


def breaks(room, at):
    """Something goes wrong as row number `at` of this try begins."""
    n = []
    def push(**m):
        n.append(1)
        if len(n) == at: raise bulk.Trouble("a hiccup")
    room.push = push


def again():
    rows = [["Name", "City"], ["Milk", "2"], ["Eggs", "1"], ["Milk", "2"]]; want = [tuple(r) for r in rows[1:]]
    r = Room(Form("Name", "City")); breaks(r, 3); a = r.go(rows); b = r.go(rows)
    check("a row that stands in the list twice goes in twice, also when it broke off between the two", r.form.saved == want and "Done, all 3" in b, (r.form.saved, a, b))
    r = Room(Form("A", "B", "C")); rows = [["A", "B", "C"], ["Ada", "", "Bern"], ["Ada", "Bern", ""]]; breaks(r, 2); a = r.go(rows); b = r.go(rows)
    check("the same words in other columns are another row", r.form.saved == [("Ada", "", "Bern"), ("Ada", "Bern", "")], (r.form.saved, a, b))
    r = Room(Form("Name", "City")); r.form.stuck = 3; rows = [["Name", "City"]] + [[f"P{n}", f"C{n}"] for n in range(5)]; a = r.go(rows); b = r.go(rows)
    check("three rows did not go in, and at the second try all do: then it says all, not that three are missing", len(r.form.saved) == 5 and "Done, all 5" in b and "Skipped" not in b and "Not done" not in b, (r.form.saved, a, b))
    def refuse(form): form.note = f"{form.now['Name']} already exists" if form.now["Name"] == "P1" else ""; form.note or form.take()
    r = Room(Form("Name", "City", save=refuse)); breaks(r, 4); a = r.go(rows); b = r.go(rows)
    check("one that was sent off and refused is not sent again, and stays named", [x[0] for x in r.form.saved] == ["P0", "P2", "P3", "P4"] and "4 of 5" in b and "P1" in b, (r.form.saved, a, b))


def ticking():
    names = [f"Task {n}" for n in range(1, 6)]; form = Form(*names); form.kinds = dict.fromkeys(names, "CheckBox"); form.now = dict.fromkeys(names, False); off, real = {"Task 1", "Task 2"}, form.read
    def read():
        real()
        for r in form.rows.values(): r["enabled"] = r["label"] not in off
        return form
    form.read = read; r = Room(form); read()
    def go():
        try: return r.bulk.serve(dict(do="each", id=1, most=3), form)
        except Exception as e: return f"{type(e).__name__}: {e}"
    a = go(); off.clear(); b = go()
    check("the first three, and two of them could not be pressed yet: at the second try it is three, and it says so", [k for k, v in form.now.items() if v] == names[:3] and "Done, all 3" in b, (form.now, a, b))


def separate_columns():
    head = ["Name", "From", "To"]
    r = Room(Form(*head))
    r.form.stuck = 1
    a = r.go([head, ["June", "Denver", ""], ["Max", "Austin", ""]])
    b = r.go([head, ["June", "", "Denver"]])
    check("the same city in To does not clear the failed From row", "1 of 2 done" in a and "2 of 3 done" in b and "Not done: June" in b, (a, b))
    c = r.go([head, ["June", "Denver", ""]])
    d = r.go([["Name", "To", "From"], ["June", "", "Denver"]])
    check("both rows go in once, even when retried with reordered columns",
          c.startswith("Done, all 3") and d.startswith("Done, all 3") and r.form.saved == [("Max", "Austin", ""), ("June", "", "Denver"), ("June", "Denver", "")], (c, d, r.form.saved))


def gave_up():
    """One went in, the next ones did not, and it stopped there. Those it had not begun are counted once, also when another try takes them on."""
    P = lambda *some: [["Name"]] + [[f"P{n}"] for n in some]; STOP = "I stopped there"
    def room(*off):
        """off: the rows that the form does not take for now."""
        form, off = Form("Name"), {f"P{n}" for n in off}; real = form.call
        form.call = lambda what, element_token, value=None, **at: dict(ok=False, text="the box is busy") if what == "set_value" and value in off else real(what, element_token, value, **at)
        r = Room(form); r.off, r.bar = off, []; r.push = lambda **m: r.bar.append(m["text"]); return r
    ins = lambda r: sorted(x[0] for x in r.form.saved)
    for size in 4, 5, 7:
        for how, rows in ("the whole list", range(1, size + 1)), ("only what is missing", range(2, size + 1)):
            r = room(2, 3, 4); a = r.go(P(*range(1, size + 1))); r.off.clear(); b = r.go(P(*rows))
            check(f"{size} rows, stopped after the fourth, then {how}: all {size}, each once, and no word of stopping", f"1 of {size} done" in a and STOP in a and b.startswith(f"Done, all {size}") and STOP not in b and "Not done" not in b
                  and r.bar[-1] == f"{size} of {size}" and ins(r) == [f"P{n}" for n in range(1, size + 1)], (a, b, r.bar, r.form.saved))
    r = room(2, 3, 4); r.go(P(*range(1, 7))); a = r.go(P(*range(1, 7))); r.off.clear(); b = r.go(P(*range(1, 7)))
    check("the same three do not go in at the second try either: it stopped there, said once, and the third try has all", "1 of 6 done" in a and a.count(STOP) == 1 and b.startswith("Done, all 6") and STOP not in b, (a, b))
    r = room(2, 3, 4); r.go(P(*range(1, 7))); a = r.go(P(5, 6)); r.off.clear(); b = r.go(P(2, 3, 4))
    check("first the ones it had not begun: the other three are still named, and it did go on", "3 of 6 done" in a and all(f"Not done: P{n}" in a for n in (2, 3, 4)) and STOP not in a and b.startswith("Done, all 6"), (a, b))
    r = room(2, 3, 4); r.go(P(*range(1, 8))); r.off.clear(); a = r.go(P(2, 3, 4)); b = r.go(P(5, 6, 7))
    check("first the three that did not go in: the ones it had not begun still count as not done", "4 of 7 done" in a and STOP not in a and b.startswith("Done, all 7"), (a, b))
    r = room(2, 3, 4); r.go(P(*range(1, 7))); a = r.go(P(11, 12)); r.off.clear(); b = r.go(P(*range(1, 7)))
    check("another list in between: what is missing from the first one still counts, and that it stopped there", "3 of 8 done" in a and a.count(STOP) == 1 and b.startswith("Done, all 8") and STOP not in b, (a, b))
    r = room(2, 3, 4, 12, 13, 14); r.go(P(*range(1, 6))); a = r.go(P(*range(11, 16))); r.off.clear(); b = r.go(P(*range(1, 6))); c = r.go(P(*range(11, 16)))
    check("two lists that both stopped: going on with one leaves the other as it was", "2 of 10 done" in a and a.count(STOP) == 2 and "6 of 10 done" in b and b.count(STOP) == 1 and c.startswith("Done, all 10") and STOP not in c, (a, b, c))
    r = room(2, 3, 4); r.go(P(*range(1, 7))); r.off.clear(); breaks(r, 3); a = r.go(P(*range(1, 7))); r.push = lambda **m: None; b = r.go(P(*range(1, 7)))
    check("the second try breaks off in the middle: the third has all six", "3 of 6 were done before that" in a and b.startswith("Done, all 6") and STOP not in b, (a, b))
    r = room(); breaks(r, 3); r.go(P(*range(1, 6))); r.push = lambda **m: None; a = r.go(P(11, 12)); b = r.go(P(*range(1, 6)))
    check("a try breaks off in the middle, and then comes another list: the rows it had not got to still count as not done", "4 of 7 done" in a and b.startswith("Done, all 7"), (a, b))
    r = room(2, 3, 4); rows = P(1, 2, 3, 4, 1); r.go(rows); r.off.clear(); b = r.go(rows)
    check("a row that stands in the list twice, once before the stop and once behind it, goes in twice", ins(r) == ["P1", "P1", "P2", "P3", "P4"] and b.startswith("Done, all 5"), (b, r.form.saved))
    r = room(2, 3, 4); r.go(P(*range(1, 7))); r.off.clear(); r.L.began = 2; b = r.go(P(*range(2, 7)))
    check("a new request counts from the beginning", b.startswith("Done, all 5") and STOP not in b, b)
    names = [f"Task {n}" for n in range(1, 7)]; form = Form(*names); form.kinds, form.now, off, real = dict.fromkeys(names, "CheckBox"), dict.fromkeys(names, False), {"Task 2", "Task 3"}, form.read
    def read():
        real()
        for x in form.rows.values(): x["enabled"] = x["label"] not in off
        return form
    form.read = read; r = Room(form); read(); a = r.bulk.serve(dict(do="each", id=1), form); off.clear(); b = r.bulk.serve(dict(do="each", id=2), form)
    check("boxes to tick, where it stops after two: all six at the second try", "1 of 6 done" in a and STOP in a and all(form.now.values()) and b.startswith("Done, all 6") and STOP not in b, (a, b, form.now))
    posts, off, pressed = [f"About {x}" for x in ("cats", "dogs", "birds", "fish", "bees")], {"About dogs", "About birds"}, []; b = Room(Form("Name")).bulk
    def go(label):
        row = lambda n, x: dict(label=label, role="Button", id=n, selected=(label, x) in pressed)
        def one(item, then, rest):
            if item["parts"][0] in off: return "its button is off"
            b.pressed.append((item["parts"], label)); pressed.append((label, item["parts"][0]))
        b.items, b.asks, b.state, b.place, b.one = lambda *a: ([dict(parts=(x,), words=(x,), row=row(n, x)) for n, x in enumerate(posts, 1)], 0, []), lambda row: False, lambda row: 0, lambda: 0, one
        return b.serve(dict(do="each", id=2), Fake(rows={2: row(2, posts[1])}, tap=1))
    a = go("Like"); off.clear(); c = go("Save"); d = go("Like")
    check("like these and save them, and it stopped at liking: saving the same ones does not make up for that", "1 of 5" in a and "6 of 10" in c and c.count(STOP) == 1, (a, c))
    check("then the likes again: all ten, each pressed once", d.startswith("Done, all 10") and STOP not in d and len(pressed) == len(set(pressed)) == 10, (d, pressed))


def two_lists():
    """"Like these three posts and save them": two buttons for the same things, and the first did not work for one of them."""
    posts = ["About cats", "About dogs", "About birds"]; b = Room(Form("Name")).bulk; b.web, b.window, b.terppilot = True, Fake(rows={}), b.host.terppilot; pressed = []
    def go(label, off=()):
        def press(step):
            items = [dict(parts=(x,), words=(x,), row=dict(label=label, role="Button", id=n)) for n, x in enumerate(posts)]
            b.pick, b.asks, b.state, b.place, b.items = lambda *a: items, lambda row: False, lambda row: 0, lambda: 0, lambda one: (items, 0, [])
            def one(item, then, rest):
                if item["parts"][0] in off: return "its button is off"
                b.pressed.append((item["parts"], label)); pressed.append((label, item["parts"][0]))
            b.one = one; bulk.Bulk.press(b, step)
        b.press = press; return b.serve(dict(do="each", id=1), Fake(rows={1: dict(role="Button", label=label, selected=None)}, tap=1))
    a = go("Like", off=posts[1:2]); c = go("Save")
    check("one that could not be liked is still named after the same ones were saved", "5 of 6" in c and "About dogs" in c.partition("Not done")[2], (a, c))


def writes():
    # A reactive form may change a previously checked field when Save lights up.
    form = Form("Name", "City")
    room = Room(form)
    buttons = room.bulk.buttons
    def changed(label):
        if form.now["Name"] == "Ada":
            form.now["Name"] = "Other"
        return buttons(label)
    room.bulk.buttons = changed
    result = room.go([["Name", "City"], ["Ada", "Miami"], ["Eve", "Boston"]])
    check("no save after a reviewed field changes while waiting for the button",
          form.saved == [("Eve", "Boston")] and "Ada" in result and "1 of 2" in result, (result, form.saved))
    phone = lambda label, x: f"({x[:3]}) {x[3:6]}-{x[6:]}" if label == "Phone" and len(x) == 10 else x
    r = Room(Form("Name", "Phone", write=phone)); a = r.go([["Name", "Phone"], ["Ada", "5551234567"], ["Bo", "5559876543"]])
    check("a form that puts brackets and dashes into a phone number has taken it", r.form.saved == [("Ada", "(555) 123-4567"), ("Bo", "(555) 987-6543")] and "all 2" in a, (r.form.saved, a))
    r = Room(Form("Name", "Price", write=lambda label, x: f"{float(x):,.2f}" if label == "Price" else x)); a = r.go([["Name", "Price"], ["Ada", "1200"]])
    check("and one that writes 1200 as 1,200.00", r.form.saved == [("Ada", "1,200.00")], (r.form.saved, a))
    r = Room(Form("Name", "Price", write=lambda label, x: f"{int(x) / 100:.2f}" if label == "Price" else x)); a = r.go([["Name", "Price"], ["Ada", "1200"]])
    german = lambda label, x: f"{float(x):.2f}" if label == "Price" else x
    for old in ("", "2"):
        form = Form("Name", "Price", write=german); form.now["Price"] = old; g = Room(form); b = g.go([["Name", "Price"], ["Ada", "2.000"]])
        check(f"two thousand as a German writes it, 2.000, is not 2.00, and not the {old!r} that was there", g.form.saved == [] and "did not take" in b, (g.form.saved, b))
    for value, old, write, kept in ("0.05", "0.05%", lambda label, x: x, "0.05"), ("1,200.00", "", lambda label, x: x.replace(",", "") if label == "Price" else x, "1200.00"), ("2", "2.000", lambda label, x: x, "2"), ("2,500", "2500", lambda label, x: x, "2,500"), ("$1200", "\u20ac1200", lambda label, x: x, "$1200"), \
            ("123456789012345679", "123456789012345678", lambda label, x: x, "123456789012345679"), ("1200", "", lambda label, x: "1\u2019200.00" if label == "Price" else x, "1\u2019200.00"), ("5", "", lambda label, x: "5.000" if label == "Price" else x, "5.000"), ("1200", "", lambda label, x: "\u20ac1.200,00" if label == "Price" else x, "\u20ac1.200,00"), \
            ("1E+06", "", lambda label, x: "1000000" if label == "Price" else x, "1000000"), ("2.5E-03", "", lambda label, x: "0.0025" if label == "Price" else x, "0.0025"), \
            ("\u0661\u0662\u0660\u0660", "", lambda label, x: "1200" if label == "Price" else x, "1200"), ("\u0661\u066c\u0662\u0660\u0660\u066b\u0665", "", lambda label, x: "1,200.50" if label == "Price" else x, "1,200.50"):
        form = Form("Name", "Price", write=write); form.now["Price"] = old; g = Room(form); b = g.go([["Name", "Price"], ["Ada", value]])
        check(f"{value} where {old!r} stood is saved as {kept}", g.form.saved == [("Ada", kept)], (g.form.saved, b))
    for value, shown in ("$1200", "\u20ac1200"), ("5", "5%"), ("1200", "1\u201920.00"), ("123456789012345679", "123456789012345680"), ("0012", "12"), ("1E5", "100000"), ("2,500", "2.50"):
        g = Room(Form("Name", "Price", write=lambda label, x: shown if label == "Price" else x)); b = g.go([["Name", "Price"], ["Ada", value]])
        check(f"{value} that became {shown} was not taken, and he hears what stands there", g.form.saved == [] and f"did not take {value!r} and shows {shown!r}" in b, (g.form.saved, b))
    check("one that makes 12.00 out of it has not", r.form.saved == [] and "did not take" in a, (r.form.saved, a))
    class Leaves(Form):                     # a box is tidied up only when the cursor goes on to another one
        def call(s, what, element_token, value=None, **at):
            got = super().call(what, element_token, value, **at); on = s.rows[int(element_token.split(":")[1])]["label"]
            for k in ("Price", "Discount"):
                if k != on and s.now[k] and what == "set_value": s.now[k] = f"{float(s.now[k].replace(',', '')):,.2f}"
            return got
    r = Room(Leaves("Name", "Price", "Discount")); a = r.go([["Name", "Price", "Discount"], ["Ada", "1200", "25"], ["Bo", "7", "3"]])
    check("two boxes that are each written anew when the other one gets the cursor", r.form.saved == [("Ada", "1,200.00", "25"), ("Bo", "7.00", "3")] and "all 2" in a, (r.form.saved, a))
    form = Form("Name", "Price"); form.kinds["Name"] = "ComboBox"; form.start.update(Name="Ada", Price="2.50"); form.now.update(form.start); r = Room(form); a = r.go([["Name", "Price"], ["Ada", "2,500"]])
    check("after 2,500 was saved the form shows its usual 2.50: that is another number, so it went in", r.form.saved == [("Ada", "2,500")] and "did not react" not in a, (r.form.saved, a))
    def late(form):                         # what was typed is tidied up by the press itself, and what is wrong comes a moment later
        form.now["Price"] = f"{float(form.now['Price']):,.2f}"
        form.later = time.perf_counter() + .5, lambda: setattr(form, "note", "The price is invalid")
    r = Room(Form("Name", "Price", save=late)); a = r.go([["Name", "Price"], ["Ada", "1200"]])
    check("a value that is only written another way after the press is no proof that the row was saved", "None of them worked" in a and "invalid" in a, a)


def slow():
    def busy(form): form.works = False; form.later = time.perf_counter() + 4.5, form.take
    r = Room(Form("Name", save=busy)); a = r.go([["Name"], ["Ada"], ["Bo"]])
    check("the button is off while a slow server saves: it waits for that, and both rows are in once", r.form.saved == [("Ada",), ("Bo",)] and "all 2" in a, (r.form.saved, a))
    r = Room(Form("Name", save=lambda form: None)); t = time.perf_counter(); a = r.go([["Name"], ["Ada"]])
    check("a form that does nothing is not waited for any longer than before", "did not react" in a and time.perf_counter() - t < 5, (a, time.perf_counter() - t))


def reloads():
    """A page that is loaded anew by every save: for a moment there is no form at all."""
    def told(*then, needs=("Name is required",)):
        """then: what is there a little later, as (what the box holds, texts), or None for a page without the form."""
        b = object.__new__(bulk.Bulk); b.terppilot, b.web, start = Fake(check=lambda: None), True, time.perf_counter(); box = lambda n, x: dict(id=n, role="Edit", label="Name", text=x)
        first = {1: box(1, "ada@x.example"), **{n: dict(id=n, role="Text", label=x) for n, x in enumerate(needs, 50)}}
        def page():
            t = time.perf_counter() - start
            if t < .1: return first
            if t < .3 or not then or then[0] is None: return {n: dict(id=n, role="Text", label=x) for n, x in enumerate(then[1] if t >= .3 and then else (), 200)}
            return {100: box(100, then[0]), **{n: dict(id=n, role="Text", label=x) for n, x in enumerate((*needs, *then[1]), 101)}}
        b.seen, b.whole, b.text_in = page, lambda: list(page().values()), lambda row: row.get("text", "")
        return b.saved([(first[1], "ada@x.example")], dict(parts=["ada@x.example"]), first)
    got = told("ada@x.example", ("This e-mail already exists",)); check("it comes back with the row in it and says why: that is not saved", got == "This e-mail already exists", got)
    got = told("", ("ada@x.example already exists",)); check("or it comes back empty and says why", got == "ada@x.example already exists", got)
    got = told("", ("Thank you",)); check("it comes back empty: saved, and what always stands there is no mistake", got is None, got)
    got = told(None, ("Thank you",)); check("another page thanks him: saved", got is None, got)
    got = told(None, ("Something went wrong",)); check("another page says that it went wrong", got == "Something went wrong", got)
    got = told(); check("a box that closes: saved", got is None, got)


def reloads_again():
    """Pages that are loaded anew: the same mistake twice, a server that takes its time, and a form that keeps what was typed."""
    import rest
    text, box, save = lambda n, x: dict(id=n, role="Text", label=x), lambda n, x: dict(id=n, role="Edit", label="Name", text=x), lambda n, on=True: dict(id=n, role="Button", label="Save", enabled=on)
    def told(*pages, before=(), loads=0, b=None, stood=None):
        """pages: from which second on, and what stands there then. loads: how long the browser shows that a page is on its way."""
        b = b or object.__new__(bulk.Bulk); start = time.perf_counter(); b.terppilot, b.web, b.stood, b.window = Fake(check=lambda: None), True, stood, Fake(loading=lambda: time.perf_counter() - start < loads)
        here = lambda: next(rows for at, rows in reversed(pages) if time.perf_counter() - start >= at)
        b.seen, b.whole, b.text_in = lambda: {r["id"]: r for r in here()}, lambda: list(here()), lambda row: row.get("text", "")
        got = b.saved([(pages[0][1][0], "Bo")], dict(parts=["Bo"], row=dict(label="Save")), {r["id"]: r for r in pages[0][1]}); return got, time.perf_counter() - start
    taken = "This name is taken"
    got = told((0, [box(1, "Bo"), save(2), text(3, taken)]), (.1, []), (.3, [box(11, ""), save(12), text(13, taken)]), stood={"Name", "Save"}); check("the row before was refused and this one is, with the same words: it is not counted as saved", got[0] == taken, got)
    got = told((0, [box(1, "Bo"), save(2)]), (.1, []), (1.5, [box(11, ""), save(12), text(13, taken)]), loads=1.4); check("nothing shows until the next page is there, and that one says no", got[0] == taken, got)
    got = told((0, [box(1, "Bo"), save(2)]), (4.2, [box(11, ""), save(12)]), loads=4.2); check("the old page stands there until a slow server has answered: saved", got[0] is None and got[1] > 4, got)
    got = told((0, [box(1, "Bo"), save(2)]), (.1, [text(3, "Welcome")]), loads=99); check("a page that never stops loading holds nobody up for long", got[0] is None and got[1] < 8, got)
    f = object.__new__(rest.Filler); f.plan, f.silent = Fake(stays=True), False
    got = told((0, [box(1, "Bo"), save(2)]), (.1, [box(1, "Bo"), save(2, False)]), b=f); check("a form that keeps the row, with a button that is off until something changes: sent off, without a long wait for each row", got[0] is None and f.silent and got[1] < 5, got)


def tables():
    form = Form("Name", "City"); r = Room(form, "\tName\tCity\n1\tAda\tBern\n2\tBo\tGraz\n"); a = r.go()
    check("copied with a column of numbers that has no heading: nothing moves over by one", form.saved == [("Ada", "Bern"), ("Bo", "Graz")], (form.saved, a))
    form = Form("Name", "City"); r = Room(form); a = r.go([["", ""], ["Ada", "Bern"]]); check("no column has a name: nothing is sent off empty", form.saved == [] and not r.asked and "Say with fill" in a, (form.saved, a))
    name = os.path.join(tempfile.mkdtemp(), "people.txt"); open(name, "wb").write("Name\tCity\r\nJürgen\tŁódź\r\n".encode("utf-16"))
    form = Form("Name", "City"); r = Room(form); a = r.go(name); os.remove(name); os.rmdir(os.path.dirname(name))
    check("a file as Excel saves it as Unicode text", form.saved == [("Jürgen", "Łódź")], (form.saved, a))


def ticks():
    def form(): f = Form("Name", "Member"); f.kinds["Member"] = "CheckBox"; f.now["Member"] = f.start["Member"] = False; f.read(); return f
    r = Room(form()); r.go([["Name", "Member"], ["Ada", "ja"], ["Bo", "nein"], ["Cy", "\u2713"], ["Dee", ""], ["Eva", "s\u00ed"]])
    check("yes and no in his own language tick the box or leave it", r.form.saved == [("Ada", True), ("Bo", False), ("Cy", True), ("Dee", False), ("Eva", True)], r.form.saved)
    r = Room(form()); a = r.go([["Name", "Member"], ["Ada", "since May"], ["Bo", "yes"]])
    check("what is neither yes nor no is not taken for a no: that row is left out and named", r.form.saved == [("Bo", True)] and "since May" in a, (r.form.saved, a))
    # half-ticked (3-state) boxes on both native and web forms
    f = form(); f.now["Member"] = f.start["Member"] = None; f.read()
    order = {None: True, True: False, False: None}
    orig = f.call
    f.call = lambda what, element_token, value=None, **at: (f.now.__setitem__("Member", order[f.now["Member"]]), dict(ok=True, text=""))[1] if what == "click" and f.rows[int(element_token.split(":")[1])]["label"] == "Member" else orig(what, element_token, value, **at)
    r = Room(f); a = r.go([["Name", "Member"], ["Ada", "no"], ["Bo", "yes"]])
    check("a half-ticked box is clicked off instead of skipped", r.form.saved == [("Ada", False), ("Bo", True)] and "all 2" in a, (r.form.saved, a))
    f = form(); f.now["Member"] = f.start["Member"] = None; f.read()
    orig2 = f.call
    f.call = lambda what, element_token, value=None, **at: dict(ok=True, text="") if what == "click" and f.rows[int(element_token.split(":")[1])]["label"] == "Member" else orig2(what, element_token, value, **at)
    r = Room(f); a = r.go([["Name", "Member"], ["Ada", "no"]])
    check("a half-ticked box that never changes is not saved as off", r.form.saved == [] and "did not take" in a, (r.form.saved, a))
    b = object.__new__(bulk.Bulk); b.web = True
    row_of = lambda state: dict(role="CheckBox", label="Member", el=Fake(GetCurrentPropertyValue=lambda prop: state))
    check("on a web page toggle state 2 is neither yes nor no", not b.holds(row_of(2), "no") and not b.holds(row_of(2), "yes") and b.holds(row_of(0), "no") and b.holds(row_of(1), "yes"))


def tick_guard():
    """The first press may redraw the form, or remove the checkbox state."""
    class Changes(Form):
        def __init__(self, change):
            self.change, self.hits = change, []
            super().__init__("Name", "Member")
            self.kinds["Member"] = "CheckBox"
            self.now["Member"] = self.start["Member"] = None

        def read(self):
            super().read()
            if self.hits:
                if self.change == "disabled":
                    self.rows[2]["enabled"] = False
                elif self.change == "window":
                    self.at["window_id"] = 8
                elif self.change == "unreadable":
                    self.rows[2].pop("selected")
            return self

        def call(self, what, element_token, value=None, **at):
            if what == "click" and element_token.endswith(":2"):
                self.hits.append(at["window_id"])
                self.now["Member"] = len(self.hits) == 1
                return dict(ok=True, text="")
            return super().call(what, element_token, value, **at)

    for change in ("none", "disabled", "window", "unreadable"):
        form = Changes(change)
        result = Room(form).go([["Name", "Member"], ["Ada", "no"]])
        want = ([0, 0], [("Ada", False)]) if change == "none" else ([0], [])
        check(f"before a second checkbox press: {change}", (form.hits, form.saved) == want and "Error:" not in result,
              (form.hits, form.saved, result))

    b = object.__new__(bulk.Bulk)
    b.web = True
    box = dict(role="CheckBox", id=2, label="Member", hint="membership")
    for changed in (dict(id=3), dict(label="Renew"), dict(hint="billing")):
        check(f"another web box is not the one reviewed: {changed}", b.now(box, [dict(box, **changed)]) is None)


if __name__ == "__main__":
    for part in (again, ticking, gave_up, separate_columns, two_lists, writes, slow, reloads, reloads_again, tables, ticks, tick_guard): print("--", part.__name__); part()
    print(f"{good}/{good + bad}"); sys.exit(bool(bad))
