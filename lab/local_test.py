"""What the 48 jobs of lab/bench.py found with a small model at home: the first of a long list taken for the one he said, a text left alone because its beginning was there already,
"which one?" where only one is meant, a row of a table named as one text.

    python lab/local_test.py        the real planner and window on a pretend form, with a scripted model. No window
"""
import sys, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import knobs, pilot, overlay, small
good = []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True)


class Form:
    """A program with a list of people beside a form, as its driver tells it."""
    ZONES = [f"Town {i}" for i in range(70)] + ["Wellington", "New York"]

    def __init__(s):
        s.v = dict(name="", course="", day="Monday", seats="1", lunch=False, note="", zone="Town 3", at=-1)

    def rows(s):
        v = s.v; tick = lambda name, on, role="CheckBox", **k: dict(role=role, label=name, selected=on, **k)
        return [dict(role="ListItem", label="Lena Fischer, Watercolour", selected=v["at"] == 0), dict(role="Edit", label="Name", value=v["name"]), dict(role="ComboBox", label="Course", value=v["course"]),
                *(tick(d, v["day"] == d, "RadioButton", parent_index=90) for d in ("Monday", "Friday")), dict(role="Edit", label="Seats", value=v["seats"]), tick("Lunch", v["lunch"]),
                dict(role="Edit", label="Note", value=v["note"]), dict(role="ComboBox", label="Time zone", value=v["zone"]), dict(role="Button", label="Save")]

    def call(s, what, **k):
        ok = dict(ok=True, ms=1, text="", data={}, image=None); i = int(k["element_token"].split(":")[1]) if k.get("element_token") else None
        if what == "get_window_state":
            rows = [dict(r, element_index=n, enabled=True) for n, r in enumerate(s.rows())]
            return dict(ok, data=dict(snapshot_id="s", tree_markdown="", elements=rows, window_title="Sign-up", app_name="form.exe"))
        if what == "click":
            if i == 0: s.v.update(name="Lena Fischer", course="Watercolour", day="Friday", seats="2", lunch=True, note="Brushes", at=0)
            elif i in (3, 4): s.v["day"] = ("Monday", "Friday")[i - 3]
            elif i == 6: s.v["lunch"] = not s.v["lunch"]
        elif what == "set_value":
            s.v[{1: "name", 2: "course", 5: "seats", 7: "note", 8: "zone"}[i]] = k["value"]
        return ok


class Model:
    """Says what it is given to say, piece by piece as a model does, and keeps what it was told."""
    long, name, short, slow, dropped, careful = 10 ** 9, "m", False, True, False, True
    def __init__(s, *said): s.said, s.asked = list(said), []
    def ask(s, text, on_text=None, picture=None):
        s.asked.append(text)
        for piece in (s.said.pop(0) if s.said else '{"do":"fail","say":"no more"}').splitlines(True) or []:
            for n in range(0, len(piece), 60): on_text(piece[n:n + 60])
        on_text("\n"); return {}
    def drop(s): return True
    def gone(s): return False


pilot.native.options = lambda hwnd, rows: {8: Form.ZONES, 2: ["Pottery", "Watercolour"]}
knobs.put = lambda window, row, value: False                # there is no real window to look into


def job(goal, form, *said):
    m = Model(*said); l = pilot.TerpPilot(form, m, lambda *a: False); return l.run(goal, pilot.Window(form, 1, 1), 8), m


# ---- a long drop-down
f = Form(); r, m = job("Set the time zone to Wellington.", f, '{"do":"set","id":8,"value":"Wellington"}\n{"do":"done","expect":[{"id":8,"value":"Wellington"}],"say":"Done."}')
check("what he said is told, though it is far down in the list", '8 also offers "Wellington"' in m.asked[0] and '"Town 59"' in m.asked[0] and '"New York"' not in m.asked[0], m.asked[0][-1500:])
say = lambda goal, names=Form.ZONES: knobs.named(type("W", (), dict(options={1: names})), goal)
check("two words, a list without spaces, and nothing when nothing fits", '"New York"' in say("I'm in new york now") and "東京" in say("東京にして", ["x"] * 30 + ["東京"]) and not say("Make it dark") and not say("Wellington", ["Wellington"]), say("I'm in new york now"))
kinds = ["Our favourites", "Price, low to high", "Price, high to low"]
check("an option is found without its comma", knobs.one("price: low to high", kinds, loose=True) == 1)
for want, names in (("A+", ["A-", "B"]), ("C++", ["C", "Java"]), ("-5", ["5", "10"]), ("10:30", ["10 30", "11 30"])):
    try: check(f"{want!r} is not taken for {names[0]!r}", False, knobs.one(want, names, loose=True))
    except ValueError: check(f"{want!r} is not taken for {names[0]!r}", True)
for want, names, loose in (("Price", kinds, True), ("save as", ["Save, as"], False)):
    try: knobs.one(want, names, loose=loose); check(f"{want!r} is not clear", False)
    except ValueError as e: check(f"{want!r} is not clear, and where one entry ends can be seen", "2 entries" in str(e) or '"Save, as"' in str(e), e)

keyed = ["Find", "Pin thread (Ctrl+Shift+P)", "Settle Ctrl+Shift+S", "Rename (F2)", "Delete (Del)", "Paste (Ctrl+V)", "Paste (Ctrl+Shift+V)", "Copy (A)", "Go to (Home)", "New Alt + N", "Save as... (Ctrl+Shift+S)", "Zoom in Ctrl++", "Send Ctrl+Alt+Del", "Open Windows+Linux", "Toggle Shift+Click", "Next page (Ctrl+Page Down)", "Envoyer Ctrl+Alt+Suppr", "Effacer (Suppr)"]
check("an entry with its shortcut behind it is found by its name", [knobs.one(x, keyed) for x in ("Pin thread", "settle", "Rename", "Delete", "Pin thread (Ctrl+Shift+P)", "Save as", "zoom in", "next page", "effacer")] == [1, 2, 3, 4, 1, 10, 11, 15, 17])
for want in ("Pin", "Paste", "Copy", "Go to", "Send", "Open", "Toggle", "Envoyer"):
    try: check(f"  {want!r} is not", False, knobs.one(want, keyed))
    except ValueError as e: check(f"  {want!r} is not", "2 entries" in str(e) if want == "Paste" else "is not here" in str(e), e)

# ---- which one
def picks(goal, i, *names):
    w = type("W", (), dict(rows={n: dict(role="ListItem", label=x) for n, x in enumerate(names)}, text="")); g = small.Guard(lambda: goal, (), pilot.Stop)
    try: g.step(dict(do="click", id=i), w); g.step(dict(do="key", keys="f2"), w); return "done"
    except pilot.Stop as e: return "stop: " + str(e)
    except small.Which as e: return "ask: " + str(e)
albums = "Family (540 photos)", "Trip (214 photos)", "Road trip (66 photos)"
check("the one that is called just that is not asked about", picks("Rename the Trip album to Lisbon", 1, *albums) == "done", picks("Rename the Trip album to Lisbon", 1, *albums))
check("the longer name is not taken for it", picks("Rename the Trip album to Lisbon", 2, *albums).startswith('stop: "Trip (214 photos)"'), picks("Rename the Trip album to Lisbon", 2, *albums))
for goal, names in (("Give Kim three seats", ("Kim Adler, Monday", "Kim Osei, Friday")), ("Delete the report", ("Report 1", "Report 2")), ("Delete the trip", ("Trip (3)", "Trip (4)")), ("Rename the invoice to May", ("Invoice 7", "Invoice draft"))):
    check(f"two that fit equally are still asked about: {names}", picks(goal, 0, *names).startswith("ask: "), picks(goal, 0, *names))

# ---- a text that begins with what is there already
f = Form(); f.v["note"] = "Things for the trip\n- lunch box\n- rain jacket\n- bus ticket and the small map"; new = f.v["note"] + "\n- water bottle"
write = '{"do":"set","id":7,"value":' + pilot.json.dumps(new) + '}\n'
r, m = job("Add water bottle to the end of the list.", f, write + '{"do":"done","expect":[{"shows":"water bottle"}],"say":"Added."}'); check("a longer text is written, though it begins like the old one", f.v["note"] == new and r["status"] == "done", (f.v["note"], r))
f = Form(); f.v["note"] = new; r, m = job("Make Lena's note right.", f, '{"do":"set","id":7,"value":' + pilot.json.dumps(new[:new.index(" and the")]) + '}\n{"do":"done","expect":[{"id":7,"value":"x"}],"say":"Done."}')
check("one that is only a part of it is still left alone, and the model hears why", f.v["note"] == new and "is only a part of what" in m.asked[1], (f.v["note"], m.asked[1][:400]))

f = Form(); f.v["note"] = "Old"; r, m = job("Four seats.", f, '{"do":"set","id":7,"value":null}\n', '{"do":"set","id":5,"value":"4"}\n{"do":"done","expect":[{"id":5,"value":"4"}],"say":"Done."}'); check("a step without a text writes nothing, least of all None", f.v["seats"] == "4" and f.v["note"] == "Old" and "needs a value" in m.asked[1] and r["status"] == "done", (f.v, r))
f = Form(); f.v["note"] = new; short = new.replace("- rain jacket\n", ""); r, m = job("Take the rain jacket off Lena's list.", f, '{"do":"set","id":7,"value":' + pilot.json.dumps(short) + '}\n{"do":"done","expect":[{"id":7,"value":' + pilot.json.dumps(short) + '}],"say":"Done."}')
check("the same text without the line he wants out is no slip", f.v["note"] == short and r["status"] == "done", (f.v["note"], r))
f = Form(); f.v["note"] = new; less = short.replace("- lunch box\n", ""); r, m = job("Take the rain jacket off Lena's list.", f, '{"do":"set","id":7,"value":' + pilot.json.dumps(less) + '}\n{"do":"done","expect":[{"id":7,"value":"x"}],"say":"Done."}')
check("but not when another line is gone with it", f.v["note"] == new and "is only a part of what" in m.asked[1], (f.v["note"], m.asked[1:]))
check("rows of a list that are only called that are still asked about", picks("Open the book row", 0, "Book Row 1", "Book Row 2").startswith("ask: "), picks("Open the book row", 0, "Book Row 1", "Book Row 2"))
def cell(goal, i, heads=("Name", "Hours", "Paid")):
    lines = [("Mia", "3", "no"), ("Jon", "4", "yes"), ("Ada", "2", "no")]; rows = [dict(role="Header", label=x) for x in heads] + [dict(role="ListItem", label=f"{h} Row {n}", value=v) for n, line in enumerate(lines, 1) for h, v in zip(("Name", "Hours", "Paid"), line)]
    w = type("W", (), dict(rows=dict(enumerate(rows)), text="", read=lambda: None)); g = small.Guard(lambda: goal, (), pilot.Stop); at = len(heads) + i
    try: g.step(dict(do="click", id=at), w); g.step(dict(do="key", keys="f2"), w); return "done"
    except pilot.Stop as e: return "stop: " + str(e)
    except small.Which as e: return "ask: " + str(e)
check("a cell of a table is not one of several that fit, when he calls its row by its name", cell("Set Jon's hours to two", 4) == "done", cell("Set Jon's hours to two", 4))
check("but without headings nothing says whose it is, and he is asked", cell("Set Jon's hours to two", 4, ()).startswith("ask: "), cell("Set Jon's hours to two", 4, ()))
check("the same cell of another row is not taken for it", cell("Set Jon's hours to two", 1) != "done", cell("Set Jon's hours to two", 1))
class Endless:
    text = "Things for the trip"
    def whole(s, check=lambda: None): check(); raise AssertionError("nobody asked whether he said stop")
def stop(): raise pilot.Halt()
w = type("W", (), dict(rows={7: dict(role="Edit", label="Note", value=new)}, text="Note")); g = small.Guard(lambda: "Add water bottle", (), pilot.Stop, check=stop)
try: g.step(dict(do="set", id=7, value=Endless()), w); check("stop is heard while a long text is waited for", False)
except pilot.Halt: check("stop is heard while a long text is waited for", True)

# ---- a look at what it was just given
f = Form(); r, m = job("Four seats.", f, '{"do":"click","id":0}\n{"do":"look"}', '{"do":"look"}\n{"do":"set","id":5,"value":"4"}\n{"do":"done","expect":[{"id":5,"value":"4"}],"say":"Done."}')
check("a look before anything was done does not cost another question", len(m.asked) == 2 and f.v["seats"] == "4" and r["status"] == "done", (len(m.asked), r))
f = Form(); r, m = job("Four seats.", f, '{"do":"look"}', '{"do":"look"}', '{"do":"set","id":5,"value":"4"}\n{"do":"done","expect":[{"id":5,"value":"4"}],"say":"Done."}'); check("a look alone still is one", len(m.asked) == 3 and r["status"] == "done", (len(m.asked), r))
f = Form(); r, m = job("Four seats.", f, *['{"do":"click","id":77}'] * 4); check("when nothing at all was done it does not say that it could not confirm it", r["status"] == "unverified" and "confirm" not in r["say"], r)

# ---- closing a window is not emptying it
f = Form(); end = '{"do":"done","expect":[{"id":5,"value":"4"}],"say":"Closed."}'; small.native = type("N", (), dict(u=type("U", (), dict(IsWindowVisible=lambda h: True))))
r, m = job("Close this text without saving the changes.", f, '{"do":"set","id":5,"value":"4"}\n' + end, end); check("the end of a closing job is questioned while the window is there, once", len(m.asked) == 2 and "still open" in m.asked[1] and '"act":"close"' in m.asked[1] and r["status"] == "done", (len(m.asked), r))
g = small.Guard(lambda: "Close this window.", (), pilot.Stop, window=pilot.Window(None, 1, 1)); there = dict(do="done", say="Closed.")
check("the window behind it, which shows once it is closed, is left alone", g.ending(there, pilot.Window(None, 1, 2), []) is None and g.ending(there, pilot.Window(None, 1, 1), []))
f = Form(); r, m = job("Close the deal with Lena, four seats.", f, '{"do":"set","id":5,"value":"4"}\n' + end); check("other things that are closed are not meant", len(m.asked) == 1, m.asked[1:])

# ---- one control, and what it says
f = Form(); f.v["at"] = 0; w = pilot.Window(f, 1, 1).read(); holds = lambda **c: w.holds(c)
check("a check with a number and words is about that one control", holds(id=0, selected=True, shows="Lena Fischer") and holds(id=5, shows="1") and not holds(id=1, shows="Lena Fischer") and not holds(id=0, selected=False, shows="Lena Fischer") and not holds(id=77, shows="Lena Fischer"))

f = Form(); r, m = job("Pick Lena.", f, '{"do":"click","id":0}\n{"do":"done","expect":[{"id":1,"name":"Tom Becker"}],"say":"Done."}', '{"do":"done","expect":[{"id":0,"name":"Lena Fischer","selected":true}],"say":"Done."}')
check("a check may call what it shows its name, and is still a check", len(m.asked) == 2 and "do not hold" in m.asked[1] and r["status"] == "done", (m.asked[1:], r))

# ---- a menu that was only opened
real, knobs.menu = knobs.menu, lambda window, path, *a: [["File", "Export as", "PDF"]] if len(path) == 2 else []
end = '{"do":"done","expect":[{"id":5,"value":"4"}],"say":"Exported."}'
f = Form(); r, m = job("Four seats, and export it as a PDF.", f, '{"do":"set","id":5,"value":"4"}\n{"do":"menu","path":["File","Export as"]}\n' + end, '{"do":"menu","path":["File","Export as","PDF"]}\n' + end); knobs.menu = real
check("an opened menu is not a command that was given", len(m.asked) == 2 and "only opened a menu" in m.asked[1] and "PDF" in m.asked[1] and r["status"] == "done", (m.asked[1:], r))

ran = [dict(do="menu", path=["View", "Word Wrap"])]; again = dict(do="menu", path=["View", "Word wrap"])
def twice(goal, *more, again=again):
    g = small.Guard(lambda: goal, (), pilot.Stop, ran=ran + list(more)); w = type("W", (), dict(rows={2: dict(role="MenuItem", label="View")}, text=""))
    try: return g.step(dict(again), w)
    except pilot.Stop as e: return str(e)
check("a switch in a menu is not chosen a second time to make sure", "turns it back" in str(twice("Switch on word wrap.")) and "turns it back" in str(twice("Switch on word wrap.", dict(do="menu", path=["View"]))) and "turns it back" in str(twice("Zoom in to 150 percent.")) and "turns it back" in str(twice("Switch on word wrap.", again=dict(do="menu", id=2, path=["Word wrap"]))), twice("Switch on word wrap."))
check("but it is after something else, or when he wants it twice", twice("Wrap both.", dict(do="click", id=2)) is True and twice("Choose word wrap twice.") is True)

# ---- a country code
f = Form(); r, m = job("The new number is 91 555 0163.", f, '{"do":"set","id":7,"value":"+91 555 0163"}\n' + end, '{"do":"set","id":7,"value":"+34 91 555 0163"}\n{"do":"done","expect":[{"id":7,"value":"+34 91 555 0163"}],"say":"Done."}')
check("the first digits he said do not become the country code", f.v["note"] == "+34 91 555 0163" and "country code" in m.asked[1] and r["status"] == "done", (f.v, m.asked[1:], r))
f = Form(); r, m = job("The new number is +91 555 0163.", f, '{"do":"set","id":7,"value":"+91 555 0163"}\n{"do":"done","expect":[{"id":7,"value":"+91 555 0163"}],"say":"Done."}')
check("one that he said with it is written as it is", f.v["note"] == "+91 555 0163" and len(m.asked) == 1, (f.v, m.asked[1:]))

# ---- a row that is named as one text
cell = lambda x, y, label, value=None: dict(role="DataItem", label=label, value=value, frame=dict(x=x, y=y, w=50, h=20))
grid = pilot.Window(None, 1, 1); grid.rows = dict(enumerate([cell(0, 0, "Item Row 1", "Rice"), cell(60, 0, "Shelf Row 1", "D1"), cell(120, 0, "Stock Row 1", "31"), cell(0, 22, "Item Row 2", "Salt"), cell(60, 22, "Shelf Row 2", "A3"), cell(120, 22, "Stock Row 2", "4")])); grid.text = "\n".join(f"{r['label']}\n{r['value']}" for r in grid.rows.values())
check("a row with these cells is there", grid.holds(dict(shows="Rice, D1, 31")) and not grid.holds(dict(gone="Rice, D1, 31")))
big = pilot.Window(None, 1, 1); big.rows = dict(enumerate(cell(60 * x, 22 * y, f"{n} Row {y}", v) for y in range(1500) for x, (n, v) in enumerate((("Paid", "Yes"), ("Shelf", f"S{y}"))))); big.text = "\n".join(r["value"] for r in big.rows.values())
t = time.perf_counter(); there = big.holds(dict(shows="Yes, S1499")), big.holds(dict(shows="Yes, S1500")); t = time.perf_counter() - t; check("1,500 rows", there == (True, False) and t < 3, (there, t))
check("cells of two rows are not one", not grid.holds(dict(shows="Rice, A3, 31")) and not grid.holds(dict(shows="Rice, D1, 3")) and grid.holds(dict(gone="Salt, D1")))

# ---- a layer over a page, with the boxes a browser gave for such pages
import page
P, MAIN, BAR = (101, 221, 2180, 1580), (101, 250, 2157, 1610), [((101, 220, 2180, 1580), False), ((90, 90, 2190, 1590), False)]; doc, veil, wrap = (P, True), (P, False), (P, False)
for name, got, holds, over in (("nothing but the page itself", [(MAIN, False), doc], [(MAIN, False), doc], None), ("a dark layer as large as the page", [veil, doc], [(MAIN, False), doc], P),
                               ("the same around a part that fills the page", [wrap, doc], [wrap, doc], None), ("a page in a frame", [wrap, doc, doc, doc], [wrap, doc, doc, doc], None),
                               ("a layer inside the frame", [veil, doc, doc, doc], [(MAIN, False), doc, doc, doc], P), ("a layer over the frame", [veil, doc], [wrap[:1] + (True,), doc, doc], P),
                               ("a small notice", [((900, 300, 1200, 400), False), doc], [(MAIN, False), doc], (900, 300, 1200, 400))):
    check(f"what lies over it: {name}", page.layer(got + BAR, holds + BAR) == over, page.layer(got + BAR, holds + BAR))

# ---- an offer over a shop
box = lambda n, role, label: dict(id=n, role=role, label=label, value="", at=(10, 10 * n, 90, 10 * n + 9), enabled=True); shut = lambda *names: [r["label"] for r in overlay.closer([box(n, "Button", x) for n, x in enumerate(names)], (0, 0, 100, 100))]
check("a no with a remark is a no", shut("Subscribe", "No thanks, I like paying full price", "No thank you. I’ll pass") == ["No thanks, I like paying full price", "No thank you. I’ll pass"], shut("Subscribe", "No thanks, I like paying full price", "No thank you. I’ll pass"))
check("and nothing else is", not shut("No thanks, delete it", "No thanks needed, subscribe", "Thanks, I am in", "No"), shut("No thanks, delete it", "No thanks needed, subscribe", "Thanks, I am in", "No"))
still = "No thanks, I still want to cancel", "No thanks, I'll finish my order", "No thank you. I agree to the terms", "No thanks, I'm leaving"; check("a no that does something is not pressed on the way", not shut(*still), shut(*still))
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
