"""I do the first one, you do the rest: a hand puts one order into a form, and the other 39 have to go in the same way. What the form took is read from the form itself. No model.

    python lab/rest_test.py words                        how values and rows are matched, without a window
    python lab/aside.py lab/rest_test.py sheet          the list is a Google sheet: in another window, or in a tab that is not showing. A practice page, no sign-in
    python lab/aside.py lab/rest_test.py [page] [desk] [app]   40 orders in one window, the form in another; a form in a desktop program; the whole session, with its queue, its card and its stop
"""
from here import LAB, ROOT, SCRATCH
import functools, http.server, json, os, shutil, sys, tempfile, threading, time, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import pilot, reflex, rest, teach
from pc import Trouble
from guide import Sight

PARTS, count = set(sys.argv[1:]) or {"page", "sheet", "desk", "app"}, [0, 0]


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name:66}", "" if good else str(note)[:900], flush=True)


class Hand:
    """Stands in for teach.Keys: what the test says it pressed. Real mouse and keyboard states do not exist on a hidden desktop."""
    def __init__(self): Hand.now, self.did = self, []
    def look(self): out, self.did = self.did, []; return out


class Person:
    """Presses and types in a window like him, and tells the watcher where he pressed."""
    def __init__(self, hands, d, hwnd, app="chrome.exe"): self.hands, self.d, self.hwnd, self.sight, self.plain = hands, d, hwnd, Sight(hands, hwnd, app), app != "chrome.exe"
    def row(self, label, role=None, nth=0):
        end = time.time() + 6
        while time.time() < end:
            hits = [r for r in self.sight.read().body if r["label"] == label and r["role"] == (role or r["role"]) and r["role"] != "Text"]
            if len(hits) > nth: return hits[nth]
            time.sleep(.1)
        raise RuntimeError(f"no {label} in {[r['label'] for r in self.sight.body][:20]}")
    def press(self, label, role=None, nth=0):
        if self.plain: return self.click(label, role)
        self.d.front = self.hwnd; time.sleep(.45); x, y = self.sight.point(self.row(label, role, nth)); Hand.now.did.append(("press", x, y)); time.sleep(.06); self.sight.tap(x, y); time.sleep(.25)
    def type(self, text):
        for ch in text: self.sight.chars(ch); time.sleep(.015)
        time.sleep(.12)
    def key(self, name): Hand.now.did.append(("key", name)); time.sleep(.02); self.sight.key(name); time.sleep(.5)
    def look(self): self.d.front = self.hwnd; time.sleep(1.4)
    def fill(self, **said):
        for k, v in said.items(): self.put(k, v) if self.plain else (self.press(k.replace("_", " "), "Edit"), self.type(v))
    # a desktop program takes no posted presses on a hidden desktop, so the hands press there
    def hand(self, do, label, role, **more):
        w = next(self.d.at(x) for x in self.d.windows() if x["window_id"] == self.hwnd).read()
        self.hands.call(do, **w.at, element_token=f"{w.snapshot}:{next(i for i, e in w.rows.items() if e.get('label') == label and e['role'] == role)}", **more); time.sleep(.3)
    def click(self, label, role):
        self.d.front = self.hwnd; time.sleep(.45); a = self.row(label, role)["at"]; Hand.now.did.append(("press", (a[0] + a[2]) // 2, (a[1] + a[3]) // 2)); time.sleep(.06); self.hand("click", label, role or "Button")
    def put(self, label, text): self.d.front = self.hwnd; self.row(label, "Edit")["el"].SetFocus(); time.sleep(.3); self.hand("set_value", label, "Edit", value=text)


# ---- values, rows and words --------------------------------------------------------
def went(typed, cells, role="Edit"):
    """What the same change makes of the other cells: one list for every way that fits."""
    out = []
    for w in rest.ways(typed, [cells[0]], [tuple(cells)], role):
        got = [w.make([x]) for x in cells[1:]]
        if got not in out: out.append(got)
    return out


class Table:
    lettered, part = False, False
    def __init__(self, *rows, first=1): self.all_, self.heads, self.first, self.wide = [list(r) for r in rows], list(rows[0]), first, len(rows[0])
    rows = property(lambda s: range(1, len(s.all_)))
    def row(self, n): return n
    def text(self, r, c): return self.all_[r][c]


def book(*rows): return rest.Book(Table(*rows), "Orders")


def step(name, text, role="Edit", hwnd=1, **more):
    return dict(dict(do="set", role=role, name=name, text=text, auto="", near=[], side=[], nth=0, of=1, asks=False, add=False, on=None, hwnd=hwnd, tab=5), **more)


def press(name, role="Button", **more): return step(name, "", role, do="click", **more)


class Plain:
    """The host, as far as learning needs it."""
    def __init__(self):
        self.terppilot = types.SimpleNamespace(check=lambda: None, report="")
        self.teach = types.SimpleNamespace(watch=None, draft=None); self.private = lambda: None


def says(do):
    try: return do()
    except (Trouble, rest.Ask) as e: return e


class Form:
    """An order form in memory. keeps: a choice stays after a save. opens: a button opens it, and a save closes it. refuses: a choice it does not take."""
    refuses = None; HEADS = ["Order", "City", "Priority"]
    def __init__(self, begins, keeps, opens=False): self.begins, self.keeps, self.opens, self.now, self.up, self.saved, self.at, self.snapshot, self.url = begins, keeps, opens, dict(Order="", City="", Priority=begins), not opens, [], dict(window_id=1), 1, ""
    def read(self):
        some = [("Button", "New", None)] * self.opens + [("Edit", "Order", self.now["Order"]), ("Edit", "City", self.now["City"]), ("ComboBox", "Priority", self.now["Priority"]), ("Button", "Save", None)] * self.up
        self.rows = {i: dict(role=role, label=k, value=v, automation_id="", hint="", frame=dict(x=0, y=30 * i, w=100, h=20), enabled=True, selected=None) for i, (role, k, v) in enumerate(some)}; self.labels = [x for r in self.saved for x in r if x]; return self
    def call(self, do, element_token, value=None, **more):
        name = self.read().rows[int(element_token.split(":")[1])]["label"]
        if do == "set_value": self.now[name] = value if value != self.refuses else self.now[name]
        elif name == "New": self.up = True
        else: self.saved.append(list(self.now.values())); self.now.update(Order="", City="", **{} if self.keeps else dict(Priority=self.begins)); self.up = not self.opens
        return dict(ok=True, text="")


def others(form, rows, chose="", had=(), data=None):
    """He does the first row by hand, and the others follow. had: what the list beside the form shows already. Gives what was saved for them, what was on the card, and what he hears."""
    import page; was, cards, at = (page.modern, rest.gaming.closed), [], dict(hwnd=1, tab=None, url=""); page.modern = rest.gaming.closed = lambda h: False
    try:
        host = Plain(); host.data = data; host.addons, host.hands, host.push = {}, form, lambda **k: None; host.terppilot.__dict__.update(risk=lambda *a: None, waited=0, first=1, began=0); host.approve = lambda what, item="", many=(): cards.append(list(many)) or True
        host.desktop = types.SimpleNamespace(windows=lambda: [dict(window_id=1, minimized=False, app_name="x")], at=lambda x: form); form.up = True; form.now.update(Order=rows[0][0], City=rows[0][1])
        steps = [press("New", **at)] * form.opens + [step("Order", rows[0][0], **at), step("City", rows[0][1], **at)] + [step("Priority", chose, "ComboBox", **at)] * bool(chose) + [press("Save", **at)]
        watch = types.SimpleNamespace(books={}, outset={((1, None), "", "Priority", "", 0): form.begins}, forms={(1, None): [dict(r, id=i, at=(0, 30 * i, 100, 30 * i + 20)) for i, r in form.read().rows.items()]})
        if chose: form.now["Priority"] = chose
        form.saved = [list(x) for x in had]; form.call("click", f"1:{len(form.read().rows) - 1}"); own = rest.Book(Table(Form.HEADS, *form.saved), "form", seen=set()); r = rest.Rest(host)
        r.shelf = lambda *a: ([types.SimpleNamespace(spot=spot, been=True, at=1, book=b) for spot, b in (((2, None), book(Form.HEADS, *rows)), ((1, None), own))], {})
        n = len(form.saved); said = says(lambda: r.run(r.learn(steps, watch))); return form.saved[n:], str(cards), str(said)
    finally: page.modern, rest.gaming.closed = was


def test_choices():
    from unittest.mock import patch
    for changed in ("same", "replaced", "refused"):
        events = []
        w = types.SimpleNamespace(tap=lambda *a: None, key=events.append)
        filler = rest.Filler(Plain(), w, None)
        box = dict(role="Edit", id=1, label="City")
        filler.whole = lambda: [dict(box, id=2 if changed == "replaced" else 1)]
        filler.now = lambda desc, rows=None: box if rows is None else rows[0]
        def verify(rows, point):
            events.append("verify")
            if changed == "refused":
                raise pilot.Stop("a field changed")
        with patch.object(rest.bulk.Bulk, "tap", lambda self, row: events.append("focus")):
            try:
                filler.tap(dict(role="Key", d=box), verify)
            except pilot.Stop:
                pass
        expected = {"same": ["focus", "verify", "enter"], "replaced": ["focus"], "refused": ["focus", "verify"]}
        ok("Enter checks the focused box and the row before saving: " + changed, events == expected[changed], events)
    """A row that says nothing for a choice, or that the form has already: it is never sent with the choice of another row, nor a second time."""
    rows = lambda *some: [[f"A{i}", city, how] for i, (city, how) in enumerate(zip(("Oslo", "Rome", "Lyon", "Bonn"), some), 1)]; both = [["A2", "Rome", "Low"], ["A4", "Bonn", "High"]]
    got = others(Form("", True), rows("", "Low", "", "High")); ok("the choice begins empty and then stays: a row without one is left out and named", got[0] == both and "Skipped A3: it has nothing for Priority" in got[2], got)
    got = others(Form("Normal", True, True), rows("High", "Low", "", "High"), "High"); ok("the same where a button opens the form", got[0] == both and "Skipped A3: it has nothing for Priority" in got[2], got)
    form = Form("", True); form.refuses = "Low"; got = others(form, rows("", "High", "Low", "")); ok("the row before was not taken: what still stands there is from the one before that", got[0] == [["A2", "Rome", "High"]] and "Skipped A4: it has nothing for Priority" in got[2], got)
    got = others(Form("Normal", False), rows("High", "Low", "", "High"), "High"); ok("a form that goes back to its own choice takes that row", got[0] == [both[0], ["A3", "Lyon", "Normal"], both[1]], got)
    got = others(Form("Normal", False), rows("High", "Normal", "", ""), "High"); ok("also behind a row that said that very choice", got[0] == [["A2", "Rome", "Normal"], ["A3", "Lyon", "Normal"], ["A4", "Bonn", "Normal"]], got)
    got = others(Form("Normal", False), rows("High", "Low", "", "High"), "High", [["A3", "Lyon", "Normal"]]); ok("it is in the form's list with the form's own choice: not a second time", got[0] == both and "Left out: A3 is in the form's own list already" in got[1], got)
    gap = rows("High", "Low", "Low", "High"); gap[2][1] = ""; got = others(Form("Normal", False), gap, "High", [["A3", "", "Low"]]); ok("nor one with any other empty cell", got[0] == both and "Left out: A3 is in the form's own list already" in got[1], got)
    gap[2][0], gap[2][1] = "", "Rome"; got = others(Form("Normal", False), gap, "High", [["", "Rome", "Low"]]); ok("two rows can be that one: the one with the empty cell is not sent on a guess", got[0] == both and "Left out: Rome may be in the form's own list already" in got[1], got)
    got = others(Form("Normal", False), gap, "High", [["A2", "Rome", "Low"]]); ok("and what is another row's entry holds nobody up", got[0] == [["", "Rome", "Low"], both[1]] and "Left out: A2 is in" in got[1], got)
    import across; watch = object.__new__(rest.Look); watch.outset, watch.books, watch.forms, watch.sheets, watch.steps, watch.snap = {}, {}, {}, {}, [], {}; was, across.tables = (across.tables, rest.gaming.closed), lambda *a: []; rest.gaming.closed = lambda h: False
    try:
        row = lambda i, name, value: dict(id=i, role="ComboBox", label=name, value=value, hint="", at=(0, 30 * i, 100, 30 * i + 20)); boxes = [row(0, "Size 1", "M"), row(1, "Colour", "Red"), row(2, "Size 2", "L")]
        sight = watch.snap[1] = types.SimpleNamespace(body=boxes, extra=[], url="", title="Form", tabs=[]); watch.app = lambda h: "x"; watch.keep(1, sight); said = [teach.Watch.about(watch, r, 1) for r in boxes]
        got = [watch.outset.get(((1, None), "", d["name"], d["auto"], d["nth"])) for d in said]; ok("lists with a number in their name are known again by what they began with", got == ["M", "Red", "L"], (got, watch.outset))
    finally: across.tables, rest.gaming.closed = was


def test_again():
    """The same table once more, after a restart: the card says what went in earlier, and it goes in all the same."""
    with tempfile.TemporaryDirectory() as data:
        rows = [["A1", "Graz", ""], ["A2", "Linz", ""], ["A3", "Wels", ""]]; first = others(Form("Normal", False), rows, data=data); again = others(Form("Normal", False), rows, data=data)
        ok("rows after his own: a second time the card says that they went in earlier", "earlier" not in first[1] and "2 of these went in earlier." in again[1] and len(first[0]) == len(again[0]) == 2, (first, again))


def test_words():
    for said, want in (("do this for everybody in that sheet", 1), ("do the same for everyone else in the sheet", 1), ("okay now do it for all of them", 1), ("do that for every row in this google sheet please", 1), ("you do the rest", 1), ("do the same for me", 0), ("do this for everybody who asked", 0), ("do it", 0), ("read this for everybody in that sheet", 0)):
        ok(f"{said!r} {'goes on with the others' if want else 'is something else'}", bool(rest.GO.fullmatch(said)) == bool(want))
    import bulk; ok("which rows are a Google sheet, and which a file", [bool(bulk.SHEET.fullmatch(x)) for x in ("sheet", "Sheet Team 2.0", "google sheet: Team", "sheet Budget.xlsx", "sheet music.csv", "sheets.csv")] == [True, True, True, True, False, False])
    ok("the same words, and other capitals", went("Berlin", ["Berlin", "Lyon"]) == [["Lyon"]] and went("BERLIN", ["Berlin", "Lyon"]) == [["LYON"]] and went("berlin", ["Berlin", "Le Mans"]) == [["le mans"]])
    ok("a number written his way", went("1240.10", ["$1,240.10", "$980.55", "$12,000.00"]) == [["980.55", "12000.00"]] and went("1.240,10", ["$1,240.10", "$980.50"]) == [["980,50"]] and went("12", ["12.00", "9.00"]) == [["9"]], (went("1240.10", ["$1,240.10", "$980.55"]), went("1.240,10", ["$1,240.10", "$980.50"])))
    ok("cents are never cut off", went("12", ["12.00", "9.75"]) == [["9.75"]] and went("12.0", ["12.00", "9.75"]) == [[None]], (went("12", ["12.00", "9.75"]), went("12.0", ["12.00", "9.75"])))
    ok("a price without a 0 in front stays below one", went("5", ["$5.00", ".75", "$.50", "-$.25"]) == [["0.75", "0.50", "-0.25"]] and went("5,0", ["5,00", ",70"]) == [["0,7"]] and went("0.75", [".75", "12"]) == [["12.00"]], (went("5", ["$5.00", ".75", "$.50", "-$.25"]), went("5,0", ["5,00", ",70"]), went("0.75", [".75", "12"])))
    ok("below zero stays below zero, 0042 stays 0042", went("5", ["5.00", "(7.00)", "-3.00"]) == [["-7", "-3"]] and went("0042", ["#0042", "#0007"]) == [["0007"]], (went("5", ["5.00", "(7.00)", "-3.00"]), went("0042", ["#0042", "#0007"])))
    ok("grams are not kilos", went("5", ["5 kg", "300 g", "7 kg"]) == [[None, "7"]], went("5", ["5 kg", "300 g", "7 kg"]))
    ok("he writes the $ himself", went("$19.50", ["19.50", "7.00"]) == [["$7.00"]], went("$19.50", ["19.50", "7.00"]))
    ok("1.234 can be two things, and the column says which", went("1234", ["1.234", "5.500"]) == [["5500"]] and went("5", ["$5", "$1.200"]) == [["1.200"], ["1200"]] and went("5", ["$5", "$1.200", "$7.55"]) == [["1.200", "7.55"]] and went("1200", ["1.200", "7.55"]) == [], (went("1234", ["1.234", "5.500"]), went("5", ["$5", "$1.200"]), went("5", ["$5", "$1.200", "$7.55"])))
    ok("a date written his way", went("04.03.2026", ["2026-03-04", "2026-12-25"]) == [["25.12.2026"]] and went("3/4/2026", ["2026-03-04", "2026-12-25"]) == [["12/25/2026"]] and went("Mar 4, 2026", ["2026-03-04", "2026-12-25"]) == [["Dec 25, 2026"]], went("04.03.2026", ["2026-03-04", "2026-12-25"]))
    ok("a birthday of 85 is in 1985", went("25.12.1985", ["12/25/85", "1/30/03", "2/28/1999"]) == [["30.01.2003", "28.02.1999"]] and ["2.5.1985"] in went("25.12.2003", ["25.12.03", "2.5.85"]) + went("5.12.2003", ["5.12.03", "2.5.85"]) and ["2035-03-31"] in went("2034-12-25", ["12/25/34", "3/31/35"]), (went("25.12.1985", ["12/25/85", "1/30/03", "2/28/1999"]), went("5.12.2003", ["5.12.03", "2.5.85"]), went("2034-12-25", ["12/25/34", "3/31/35"])))
    ok("a day that can be read two ways stays two ways", went("2026-04-04", ["4/4/2026", "5/6/2026"]) == [["2026-06-05"], ["2026-05-06"]] and went("5 May 2026", ["2026-05-05", "2026-06-07"]) == [["7 Jun 2026"], ["7 June 2026"]], (went("2026-04-04", ["4/4/2026", "5/6/2026"]), went("5 May 2026", ["2026-05-05", "2026-06-07"])))
    names = ["Maya Ortiz", "Mary Ann Smith", "Ludwig van Beek", "Lee, Sam", "Cher"]
    ok("first and last names", went("Maya", names) == [["Mary Ann", "Ludwig", "Sam", None]] and went("Ortiz", names) == [["Smith", "van Beek", "Lee", None]] and went("Ortiz, Maya", names) == [["Smith, Mary Ann", "van Beek, Ludwig", "Lee, Sam", None]], [went("Maya", names), went("Ortiz", names)])
    ok("a part of a cell", went("maya", ["maya@example.com", "theo@example.com", "none"]) == [["theo", None]] and went("4917012345", ["+49 170 12345", "+49 30 777"]) == [["4930777"]], (went("maya", ["maya@example.com", "theo@example.com", "none"]), went("4917012345", ["+49 170 12345", "+49 30 777"])))
    both = rest.ways("Maya Ortiz", ["Ortiz", "Maya"], [("Ortiz", "Nair"), ("Maya", "Priya")]); ok("two columns in one field", [w.make(["Nair", "Priya"]) for w in both] == ["Priya Nair"], both)
    told = rest.ways("Order 1042 for Maya", ["1042", "Maya"], [("1042",), ("Maya",)]); ok("cells inside a sentence", [w.make(["1043", "Theo"]) for w in told] == ["Order 1043 for Theo"] and told[0].make(["1043", ""]) is None, told)
    ok("a choice from a list has other capitals at most", went("high", ["High", "Low"], "ComboBox") == [["Low"]] and went("High", ["High priority", "Low"], "ComboBox") == [], went("High", ["High priority", "Low"], "ComboBox"))

    b = book(["Order", "Name", "City"], ["1", "Maya Ortiz", "Lyon"], ["2", "Theo Beck", "Lyon"], ["3", "Maya Ortiz", "Lyon"], ["4", "Maya Ortiz", "Porto"])
    ok("the row he did", b.fits([("Beck", "Edit"), ("Lyon", "Edit")]) == (2, [1]) and b.fits([("Ortiz", "Edit"), ("Lyon", "Edit")]) == (2, [0, 2]), (b.fits([("Beck", "Edit"), ("Lyon", "Edit")]), b.fits([("Ortiz", "Edit"), ("Lyon", "Edit")])))
    r = rest.Rest(Plain()); shelf = lambda *b: [types.SimpleNamespace(book=x, been=True, spot=(2, 1), at=1) for x in b]
    one = lambda **said: [{k: dict(step(k, v), said=v) for k, v in said.items()}]
    e = says(lambda: r.which(one(Name="Ortiz", City="Lyon"), shelf(b))); ok("two rows fit: he is asked", isinstance(e, rest.Ask) and "Which one was it" in str(e) and len(e.options) == 2, e)
    r.fixed["row 0"] = e.options[1]; ok("and his answer counts", r.which(one(Name="Ortiz", City="Lyon"), shelf(b))[1] == [2]); r.fixed.clear()
    e = says(lambda: r.which(one(Name="Nobody", City="Oslo"), shelf(b))); ok("a row that is nowhere is said by name", isinstance(e, Trouble) and '"Nobody"' in str(e) and '"Oslo"' in str(e), e)
    ok("the same list in two windows is one list", r.which(one(Name="Beck", City="Lyon"), shelf(b, book(*b.table.all_)))[1] == [1])
    other = book(["Who", "Place"], ["Theo Beck", "Lyon"], ["Ada", "Rome"]); ok("two lists that both have it: he is asked", isinstance(says(lambda: r.which(one(Name="Beck", City="Lyon"), shelf(b, other))), rest.Ask))
    looked = []; r.sheets = lambda spots, been: looked.append(spots) or shelf(other); more = {(3, 1): "People"}; r.which(one(Name="Beck", City="Lyon"), shelf(b), more); ok("a Google sheet he was not in is left alone when the row was found", not looked, looked)
    ok("and looked into, once, when it was not", r.which(one(Name="Ada", City="Rome"), shelf(b), more)[1] == [1] and looked == [more], looked); ok("nowhere there either", isinstance(says(lambda: r.which(one(Name="Nobody", City="Oslo"), shelf(b), more)), Trouble) and len(looked) == 2, looked)
    late = book(["Order", "Name", "City"], ["2", "Theo Beck", "Lyon"]); late.seen = set(); ok("the form's own list is not where he copied from", late.fits([("Beck", "Edit")]) == (0, []))

    cities = book(["Order", "Billing city", "Shipping city", "Qty", "Items"], ["1", "Lyon", "Lyon", "2", "2"], ["2", "Rome", "Oslo", "3", "3"])
    e = says(lambda: r.column(step("City", "Lyon"), ["Lyon"], cities, [0], cities.rows[1:])); ok("two columns with the same value: he is asked which", isinstance(e, rest.Ask) and "Billing city" in str(e) and "Shipping city" in str(e), e)
    ok("a field called like one of them needs no question", r.column(step("Shipping city", "Lyon"), ["Lyon"], cities, [0], cities.rows[1:]).cols == (2,))
    ok("two columns that say the same all the way down need none", r.column(step("Pieces", "2"), ["2"], cities, [0], cities.rows[1:]).cols == (3,))
    e = says(lambda: r.column(step("City", "Lyno"), ["Lyno"], cities, [0], cities.rows[1:])); ok("a slip of the finger is asked about, not repeated", isinstance(e, rest.Ask) and '"Lyno"' in str(e) and "always" in str(e), e)
    ok("what stands in no column is always the same", r.column(step("Notes", "fragile"), ["fragile"], cities, [0], cities.rows[1:]) is None)
    two, asked = [step("City", "Lyon", nth=n, of=2) for n in (0, 1)], []
    for n in (0, 1):
        e = says(lambda: [r.column(d, ["Lyon"], cities, [0], cities.rows[1:]) for d in two]); asked.append(str(e)); r.fixed.update({e.what: e.options[n]} if isinstance(e, rest.Ask) else {})
    got = says(lambda: [r.column(d, ["Lyon"], cities, [0], cities.rows[1:]).cols for d in two]); ok("two boxes called City: he is asked about each, and each keeps its own answer", got == [(1,), (2,)] and "number 1" in asked[0] and "number 2" in asked[1], (got, asked)); r.fixed.clear()
    ok("a second example settles it", r.column(step("City", "Lyon"), ["Lyon", "Oslo"], cities, [0, 1], []).cols == (2,))
    e = says(lambda: r.column(step("Notes", "a"), ["fragile", "urgent"], cities, [0, 1], [])); ok("two examples that nothing explains are not guessed", isinstance(e, Trouble) and "urgent" in str(e), e)

    shown = lambda *s: says(lambda: rest.Rest.shown([dict(x) for x in s]))
    a, c, save, new = step("Name", "Maya"), step("City", "Lyon"), press("Save"), press("New")
    ok("open, type, save", [[x["name"] for x in p] for p in (lambda g: (g[2], g[3]))(shown(new, a, c, save))] == [["New"], ["Save"]])
    g = shown(new, a, c, save, new); ok("he opened the next one already", g[4] and [x["name"] for x in g[3]] == ["Save"])
    g = shown(new, a, save, new, step("Name", "Theo"), save); ok("two rows by hand", len(g[1]) == 2 and [x["name"] for x in g[2] + g[3]] == ["New", "Save"], g)
    ok("not saved yet, nothing typed, a password, several pages, ctrl+s: said, not guessed", all(isinstance(x, Trouble) for x in (shown(a), shown(save), shown(a, step("Password", "", do="yours"), save), shown(a, press("Next"), c, save), shown(a, step("", "", "", do="key", keys="ctrl+s")))))
    ok("what he types elsewhere is mentioned", "Search" in str(shown(step("Search", "x", hwnd=7), a, save)[6]))

    line = lambda t: (r.quick(t) or {}).get("act")
    r.plan = types.SimpleNamespace(items=[2, 3], above=[], at=time.time()); r.mine = True
    ok("a question or quotation cannot restart rows", r.WHOLE and all(line(x) is None for x in ("Continue?", "“do the rest”", "keep going…", "ok go on❓")))
    ok("clear requests still restart rows", all(line(x) == "go" for x in ("Continue.", "do the rest", "keep going!", "ok go on", "Can you continue?")))
    r.plan, r.mine = None, False
    r.other = 0; ok("he says it beforehand", [line(x) for x in ("I'll do the first one, you do the rest", "Watch me do the first one", "let me do one and then you do the others", "watch me do this", "I'll do the first one", "I did the first one", "let me do the dishes")] == ["show"] * 3 + [None] * 4)
    ok("he never said it beforehand", line("Okay, now you do the rest.") == "go" and line("do the rest") is None and line("your turn") is None and line("go on") is None)
    r.other = time.time(); ok("after something the brain did, that is the brain's", line("you do the rest") is None); r.other = 0
    r.teach.watch = types.SimpleNamespace(rows=True); ok("while he shows it", [line(x) for x in ("done", "now you do the rest", "do the others like that", "your turn", "take it from here", "stop", "stop watching", "scroll down")] == ["go"] * 5 + [None] * 3); r.teach.watch = None
    r.open = types.SimpleNamespace(options=["Billing city", "Shipping city"], at=time.time(), what="City", text="?")
    ok("the answer to a question", [(r.quick(x) or {}).get("n") for x in ("shipping city", "the first one", "from shipping", "the second", "city", "what time is it", "the")] == [1, 0, 1, 1, None, None, None])
    ok("by its number as well", [(r.quick(x) or {}).get("n") for x in ("number two", "the 2nd one", "option 1", "number three")] == [1, 1, 0, None])
    r.open.options = ["Last name", "First name"]; ok("'the last one' where one is called Last name and another is the last: that is for the brain", [(r.quick(x) or {}).get("n") for x in ("the last one", "the first one", "last name", "the second one")] == [None, None, 0, 1]); r.open = None
    t0 = time.perf_counter(); [r.quick("play the next song on spotify") for _ in range(1000)]; ok("quick is quick", time.perf_counter() - t0 < .2, time.perf_counter() - t0)
    ok("a page cannot start it", "himself" in str(says(lambda: r.show({"act": "show"}))) and "not shown" in str(says(lambda: r.ready())) and not r.teach.watch)
    r.plan = types.SimpleNamespace(items=[], above=[], at=time.time()); ok("said again when all are done: nobody is watched again", line("you do the rest") == "go" and "All rows" in r.ready(himself=True)[1])
    import gdocs; s = object.__new__(gdocs.Sheet); lines = [["Name", "City"], ["Ada", "Graz"], ["", ""], ["", ""], ["Cy", "Rome"]]; s.cells, s.wide, s.high, s.part = {(n, c): dict(text=x) for n, row in enumerate(lines, 1) for c, x in enumerate(row) if x}, 2, 6, False
    r.plan.beyond = rest.Book(s, "People").beyond; ok("rows of the sheet that are not in the list are told", "1 more row, from row 5 on" in r.ready(himself=True)[1], r.ready(himself=True)); r.plan = None
    big = book(["Order", "Name", "Day", "Sum"], *[[str(1000 + i), f"Maya {i}", f"2026-01-{1 + i % 28:02}", f"${i}.50"] for i in range(1500)]); t0 = time.perf_counter()
    n = big.fits([("1700", "Edit"), ("Maya 700", "Edit"), ("29.01.2026", "Edit"), ("700.50", "Edit")]); ok("1,500 rows in less than a second", n[1] == [700] and time.perf_counter() - t0 < 1, (n, time.perf_counter() - t0))
    class Long(Table):                          # as across.py reads a long one: the first 40 rows, and the others when they are asked for
        part, gone, rows = True, False, property(lambda s: range(1, 41 if s.part else len(s.all_)))
        def all(self):
            if self.gone: raise Trouble("gone")
            self.part = False; return self
    lines = lambda: [["Order", "Name", "City"]] + [[f"A{i}", f"Maya {i}", "Lyon"] for i in range(1500)]
    long = rest.Book(Long(*lines()), "Orders"); got = says(lambda: r.which(one(Order="A700", Name="Maya 700", City="Lyon"), shelf(long))); ok("his row is far down in a long list", isinstance(got, tuple) and got[1] == [700], got)
    long = rest.Book(Long(*lines()), "Orders"); long.table.gone = True; e = says(lambda: r.which(one(Order="A700", Name="Maya 700", City="Lyon"), shelf(long))); ok("and when the rest of it cannot be read, that is said", isinstance(e, Trouble) and "beginning" in str(e), e)


# ---- a page and a program ------------------------------------------------------------
class Host:
    """The real planner without a model: a request that needs one gets nowhere, and then the test fails."""
    shown = 0
    def __init__(self, hands, desktop):
        self.s = types.SimpleNamespace(active=None); self.yes, self.hands, self.desktop, self.draw = True, hands, desktop, types.SimpleNamespace(touch=lambda *a, **k: None)
        self.spoken, self.asked, self.bar, self.logs = [], [], [], []
        self.terppilot = pilot.TerpPilot(hands, None, lambda what, chosen="": self.approve(what, chosen)); self.terppilot.host = self; self.terppilot.spoken = ""
        self.addons = {"rest": rest.Rest(self), "teach": teach.Teach(self)}; self.teach = self.addons["teach"]; self.teach.keys = Hand
    said = property(lambda self: self.terppilot.spoken)
    def private(self): pass
    def push(self, **d): json.dumps(d); self.bar.append(d); getattr(self, "on_push", lambda d: None)(d)
    def say(self, text): self.spoken.append(text)
    def log(self, kind, **d): self.logs.append(d)
    def approve(self, what, item="", who="", many=()): self.asked.append((what, list(many))); return self.yes() if callable(self.yes) else self.yes
    def owner(self, do): return next((a for a in self.addons.values() if do in a.DO), None)
    def quick(self, text, window): return next((s for a in self.addons.values() if (s := a.quick(reflex.plain(text), window))), None)
    def do(self, text):
        self.asked.clear(); self.s.active = text; time.sleep(.1); t = time.perf_counter()
        try: r = self.terppilot.run(text, self.desktop.current(), 1, self.desktop) or dict(status="none", say="nobody knew what to do")
        except Exception as e: r = dict(status="error", say=repr(e))
        self.s.active = None; r["took"] = time.perf_counter() - t
        for a in self.addons.values(): hasattr(a, "noted") and a.noted(text, r)
        print(f"     {text!r}: {r['took']:.1f} s, {r['status']}: {r['say'][:260]}", flush=True); return r


FIELDS = ["Order", "First name", "Last name", "City", "Date", "Quantity", "Total", "Notes", "Priority"]


class Room:
    def __init__(self):
        import lab_chrome as lc
        from desktop import Desktop
        from hands import Hands
        self.lc, quiet = lc, type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None))
        site = type("Site", (http.server.ThreadingHTTPServer,), dict(handle_error=lambda *a: None))(("127.0.0.1", 0), functools.partial(quiet, directory=LAB)); threading.Thread(target=site.serve_forever, daemon=True).start()
        self.at, self.n = f"http://127.0.0.1:{site.server_port}/rest.html", 0
        self.h = Hands("restlab"); self.h.call("set_agent_cursor_enabled", enabled=False)
        self.pid, self.list = lc.reuse(self.h, self.at + "#list"); self.d = d = Desktop(self.h, only={self.pid}); d.watching = False
        lc.window(self.at + "#form"); end = time.time() + 15
        while not (new := [x["window_id"] for x in d.windows() if x["window_id"] != self.list]) and time.time() < end: time.sleep(.1)
        self.form = new[0]; time.sleep(1); d.front = self.form; d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
        self.host = Host(self.h, d); self.him = Person(self.h, d, self.form); self.clerk = Person(self.h, d, self.list)
    def js(self, page, code):
        tab = self.lc.Tab(next(p for p in self.lc.pages() if p["url"].endswith("#" + page))["webSocketDebuggerUrl"])
        try: return tab.js(code)
        finally: tab.close()
    def case(self, way="", rows=6, more=""):
        """A fresh list and a fresh form. Gives what the form should hold in the end, field by field."""
        self.n += 1; self.js("list", f"location.href='{self.at}?rows={rows}&n={self.n}{more}#list'"); self.js("form", f"location.href='{self.at}?way={way}&n={self.n}#form'"); time.sleep(1.3)
        self.host.yes, self.host.on_push = True, lambda d: None; self.host.spoken.clear(); t = self.host.teach
        if t.watch: t.end()
        t.draft = None; self.host.addons["rest"] = rest.Rest(self.host)
        out = []
        for order, name, bill, ship, day, many, total, how in self.js("list", "rows"):
            first, last = name.split(" ", 1); y, m, d = day.split("-")
            out.append({"Order": order, "First name": first, "Last name": last, "City": ship, "Bill": bill, "Date": f"{d}.{m}.{y}", "Quantity": many, "Total": total[1:].replace(",", ""), "Notes": "from the shop", "Priority": how})
        return out
    saved = lambda self: self.js("form", "saved()")
    def close(self): self.host.teach.close(); self.d.watching = False; self.lc.stop(); shutil.rmtree(self.lc.HOME, ignore_errors=True); self.h.close()


same = lambda got, want, fields: [{k: x[k] for k in fields} for x in got] == [{k: x[k] for k in fields} for x in want]


def test_page():
    R = Room(); host, him = R.host, R.him
    few = lambda want, i=0, **more: him.fill(**{k.replace(" ", "_"): v for k, v in dict({"Order": want[i]["Order"], "Last name": want[i]["Last name"], "City": want[i]["City"]}, **more).items()})
    FEW = ["Order", "Last name", "City", "Priority"]
    try:
        # the scout's test: 40 orders, he does one
        want = R.case(rows=40); r = host.do("I'll do the first one, you do the rest"); ok("it watches", host.teach.watch and "watching" in r["say"] and host.bar[-1].get("end") == "you do the rest", r)
        R.clerk.look(); him.fill(**{k.replace(" ", "_"): want[0][k] for k in FIELDS[:-1]}); him.press("Save shipment"); time.sleep(.6); before = []
        host.yes = lambda: before.append(len(R.saved())) or True; r = host.do("Okay, now you do the rest."); got = R.saved(); card = host.asked[0][1] if host.asked else []
        ok("39 of 39 right in the form", same(got, want, FIELDS), [(a, b) for a, b in zip(got, want) if any(a[k] != b[k] for k in FIELDS)][:2] or len(got)); ok("none twice", len({x["Order"] for x in got}) == len(got) == 40, len(got))
        ok("no model, one card, nothing pressed before the yes", r.get("calls") == 0 and len(host.asked) == 1 and before == [1], (r.get("calls"), len(host.asked), before)); ok("under 35 seconds", r["took"] < 35, r["took"])
        ok("the card names what stands in no column", any("Always the same" in x and "Notes" in x and "from the shop" in x for x in card), card[:4]); ok("and which column goes where, and every row", any("City from Shipping city" in x and "Priority" in x for x in card) and sum(x.split(".")[0].isdigit() for x in card) == 39, card[:5])
        ok("it says what was counted", "all 39" in r["say"], r["say"]); ok("nobody is watched any more", not host.teach.watch and host.bar and any(x.get("do") == "off" for x in host.bar)); again = host.do("do the rest"); ok("asked again there is nothing left to do", len(R.saved()) == 40, again)

        # two columns fit
        want = R.case(more="&same=1"); host.do("watch me do the first one"); R.clerk.look(); few(want); him.press("Save shipment"); time.sleep(.5)
        r = host.do("you do the rest"); ok("two columns say Berlin: a question, no card", "Billing city" in r["say"] and "Shipping city" in r["say"] and not host.asked and len(R.saved()) == 1, r); host.yes = False
        r = host.do("the shipping city"); ok("the answer goes on to the card, and no is no", len(host.asked) == 1 and any("City from Shipping city" in x for x in host.asked[0][1]) and len(R.saved()) == 1, (r, host.asked)); host.yes = True
        r = host.do("go on"); ok("and a yes later does them", same(R.saved(), want, FEW), R.saved())

        # stop in the middle
        want = R.case(rows=20); host.do("I'll do the first one, you do the rest"); R.clerk.look(); few(want); him.press("Save shipment"); time.sleep(.5); at = []
        host.on_push = lambda d: d.get("t") == "bulk" and d["text"].startswith("10 of") and (at.append(len(R.saved())), setattr(host.terppilot, "halted", True)); r = host.do("you do the rest"); time.sleep(.6); n = len(R.saved())
        ok("stop at row 10: one more row at most", r["status"] == "stopped" and at and n <= at[0] + 1, (r, at, n)); ok("it says how far it was, and what is left", "after 9 of 19" in r["say"] and "go on" in r["say"], r["say"]); host.on_push = lambda d: None
        r = host.do("go on"); ok("the others after a card of their own, none twice", same(R.saved(), want, FEW) and len(host.asked) == 1, (len(R.saved()), r))

        # other kinds of forms
        want = R.case("new"); host.do("I'll do the first one, you do the rest"); R.clerk.look(); him.press("New shipment"); few(want); him.press("Save shipment"); time.sleep(.5); r = host.do("you do the rest")
        ok("a form that a button opens", same(R.saved(), want, FEW) and "New shipment" in host.asked[0][0], (R.saved(), r, host.asked[:1]))
        import knobs; look = knobs.elements; knobs.elements = lambda el, kind, *a: [] if kind == 50007 else look(el, kind, *a)      # on a busy PC the list of a drop-down is late to say what is in it
        want = R.case("new"); host.do("I'll do the first one, you do the rest"); R.clerk.look(); him.press("New shipment"); few(want); him.press("Save shipment"); time.sleep(.5); r = host.do("you do the rest"); knobs.elements = look
        ok("a choice is never pressed through the open list, on the Save below it", same(R.saved(), want, FEW) or __import__("gecko").ours(R.form) and "did not open" in r["say"] and all(x in [{k: w[k] for k in FEW} for w in want] for x in [{k: g[k] for k in FEW} for g in R.saved()]), (R.saved(), r))        # in Firefox the list is nowhere else, so then it says that it did not open
        want = R.case("twin"); host.do("I'll do the first one, you do the rest"); R.clerk.look(); him.press("New shipment"); few(want); him.press("New shipment", nth=1); time.sleep(.5); r = host.do("you do the rest")
        ok("the button that opens it and the one that saves it are called the same", same(R.saved(), want, FEW), (R.saved(), r, host.asked[:1]))
        want = R.case(rows=70); host.do("I'll do the first one, you do the rest"); R.clerk.look(); few(want); him.press("Save shipment"); time.sleep(.5); n = []; host.yes = lambda: n.append(1) or len(n) == 1; r = host.do("you do the rest")
        ok("more than one card holds: it says so, and a no to the second keeps the first", len(host.asked) == 2 and "Rows 1 to 60 of 69" in host.asked[0][1][0] and "Rows 61 to 69 of 69" in host.asked[1][1][0] and len(R.saved()) == 61 and "60 of 69" in r["say"], (len(R.saved()), r, [x[1][:2] for x in host.asked]))
        want = R.case(); host.do("I'll do the first one, you do the rest"); R.clerk.look(); few(want); him.press("Save shipment"); time.sleep(.5); R.js("form", f"location.href='{R.at.replace('127.0.0.1', 'localhost')}?n={R.n}#form'"); time.sleep(1.2); r = host.do("you do the rest")
        ok("another site in that tab, with the very same form", "nother site" in r["say"] and not host.asked and not R.saved(), r); R.js("form", f"location.href='{R.at}?n={R.n}#form'"); time.sleep(1)
        want = R.case("page"); host.do("I'll do the first one, you do the rest"); R.clerk.look(); few(want); him.press("Save shipment"); time.sleep(1); him.press("Add another"); time.sleep(.6); r = host.do("you do the rest")
        ok("every save leads to another page", same(R.saved(), want, FEW), (R.saved(), r))
        want = R.case("enter"); host.do("I'll do the first one, you do the rest"); R.clerk.look(); few(want); him.key("enter"); r = host.do("you do the rest")
        ok("a form that is sent with Enter", same(R.saved(), want, FEW), (R.saved(), r))
        want = R.case("keep"); host.do("I'll do the first one, you do the rest"); R.clerk.look(); few(want); him.press("Save shipment"); time.sleep(.5); r = host.do("you do the rest")
        ok("a form that still shows the last one: said first", "still shows" in r["say"] and not host.asked, r)
        r = host.do("you do the rest"); ok("said again it types over it, and does not call it done", same(R.saved(), want, FEW) and r["say"].startswith("Sent off") and "no sign" in r["say"], (len(R.saved()), r))
        for way in ("choice", ""):
            want = R.case(way, more="&gap=1"); host.do("I'll do the first one, you do the rest"); R.clerk.look(); few(want); him.row("Priority", "ComboBox")["el"].SetFocus(); time.sleep(.3); him.type("H"); time.sleep(.3); him.press("Save shipment"); time.sleep(.5); r = host.do("you do the rest"); card = " ".join(host.asked[0][1]) if host.asked else ""
            if way: ok("the form keeps what was chosen, and one row has nothing for it: that row is left out and named, and never gets the choice of the row before", same(R.saved(), want[:3] + want[4:], FEW) and "nothing for Priority" in card and want[3]["Order"] in card, (R.saved(), card, r))
            else: ok("a form that empties it as well: that row goes in with what the form has by itself", same(R.saved(), want[:3] + [dict(want[3], Priority="Normal")] + want[4:], FEW), (R.saved(), card, r))
        for way in ("choice", ""):
            want = R.case(way, more="&gap=2"); want[3]["Priority"] = "Normal"; host.do("I'll do the first one, you do the rest"); R.clerk.look(); few(want); him.row("Priority", "ComboBox")["el"].SetFocus(); time.sleep(.3); him.type("H"); time.sleep(1.3); him.type("N"); time.sleep(.3); him.press("Save shipment"); time.sleep(.5); r = host.do("you do the rest")
            ok(f"he chose what the form begins with, and it {'keeps the last choice' if way else 'begins anew'}: the row with nothing for it goes in with that, not with the one before", same(R.saved(), want, FEW), (R.saved(), host.asked, r))
        want = R.case("choice&shows=1", more="&gap=2"); want[3]["Priority"] = "Normal"; R.js("form", "sessionStorage[box]=JSON.stringify([" + json.dumps(want[3]) + "]);draw(true)"); time.sleep(.6); host.do("I'll do the first one, you do the rest"); R.clerk.look(); few(want); him.press("Save shipment"); time.sleep(.5); r = host.do("you do the rest")
        ok("a row with nothing for it is in the form's list already, with what the form begins with: not sent a second time", len(R.saved()) == 6 and any("already" in x and want[3]["Order"] in x for x in host.asked[0][1]), (len(R.saved()), host.asked, r))
        want = R.case("choice&filter=1", more="&gap=1"); host.do("I'll do the first one, you do the rest"); R.clerk.look(); time.sleep(.8); R.js("form", f"location.href='{R.at}?way=choice&n={R.n}#form'"); time.sleep(1.2); R.clerk.look(); few(want); him.row("Priority", "ComboBox")["el"].SetFocus(); time.sleep(.3); him.type("H"); time.sleep(.3); him.press("Save shipment"); time.sleep(.5); r = host.do("you do the rest")
        ok("a list of the same name on the page before says nothing about this one", same(R.saved(), want[:3] + want[4:], FEW) and "nothing for Priority" in " ".join(host.asked[0][1] if host.asked else []), (R.saved(), host.asked, r))
        want = R.case("odd"); host.do("I'll do the first one, you do the rest"); R.clerk.look(); few(want); him.press("Save shipment"); time.sleep(.5); r = host.do("you do the rest")
        ok("a row the form refuses is named, the others go in", same(R.saved(), want[:3] + want[4:], FEW) and want[3]["Order"] in r["say"] and "4 of 5" in r["say"], (R.saved(), r["say"]))

        # what is there already, a second example, and nothing announced
        want = R.case(); R.js("form", "sessionStorage[box]=JSON.stringify([" + json.dumps(want[2]) + "]);draw(true)"); time.sleep(.6); host.do("I'll do the first one, you do the rest"); R.clerk.look(); few(want, **{"First name": want[0]["First name"]}); him.press("Save shipment"); time.sleep(.6); r = host.do("you do the rest")
        ok("what the form's list has already is left out and named", len(R.saved()) == 6 and any("already" in x and want[2]["Order"] in x for x in host.asked[0][1]), (len(R.saved()), host.asked, r))
        want = R.case(); host.addons["rest"].other = 0; r = host.do("you do the rest"); ok("not announced: it says so and watches from now on", "did not see" in r["say"] and host.teach.watch and not host.asked, r)
        R.clerk.look(); few(want, 1); him.press("Save shipment"); time.sleep(.5); r = host.do("you do the rest"); ok("from the second row on, and the one above is mentioned", same(R.saved(), want[1:], FEW[:3]) and any("above" in x for x in host.asked[0][1]), (host.asked, R.saved()))
        ok("a choice he left other than his row has it stays so, and the card says it", {x["Priority"] for x in R.saved()} == {"Normal"} and any("because you left it" in x and "Priority" in x for x in host.asked[0][1]), host.asked)
        r = host.do("the one above too"); ok("and done when he says so", len(R.saved()) == 6 and {x["Order"] for x in R.saved()} == {x["Order"] for x in want}, (R.saved(), r))
        want = R.case(); host.do("I'll do the first one, you do the rest"); him.fill(Order="nowhere", City="Atlantis"); him.press("Save shipment"); time.sleep(.5); r = host.do("you do the rest"); ok("a row that is in no table: it says what it did not find", '"nowhere"' in r["say"] and not host.asked and len(R.saved()) == 1, r)
    finally: R.close()


def test_sheet():
    import across, bulk, gdocs, gdocs_test as G, page
    R = Room(); host, him = R.host, R.him; FEW = ["Order", "Last name", "City"]; site = type("Site", (http.server.ThreadingHTTPServer,), dict(daemon_threads=True))(("127.0.0.1", 0), G.Pages); threading.Thread(target=site.serve_forever, daemon=True).start(); gdocs.HOST = base = f"http://127.0.0.1:{site.server_port}"
    R.d.front_of = lambda x: type(R.d).front_of(R.d, x)            # here a window has to come up in truth
    host.addons.update(gdocs=gdocs.Gdocs(host), across=across.Across(host)); host.gdocs, host.across = host.addons["gdocs"], host.addons["across"]
    def sheet(id, rows): G.SHEETS[id] = {4: dict(title=f"Shop {id}", tab="Orders", raw=G.cells(rows), high=60, wide=9, at=[1, 0], delay=300)}; return f"{base}/spreadsheets/d/{id}/edit?gid=4#gid=4"
    def small(want, i=0): him.fill(Order=want[i]["Order"], Last_name=want[i]["Last name"], City=want[i]["City"]); him.press("Save shipment"); time.sleep(.6)
    def beside(url): t = R.lc.Tab(next(p for p in R.lc.pages() if p["url"].endswith("#form"))["webSocketDebuggerUrl"]); t.call("Runtime.evaluate", expression=f"window.open({url!r}); 1", userGesture=True); t.close(); time.sleep(2.5)
    tabs = lambda: [(t["label"].split(" - ")[0], bool(t["selected"])) for t in page.tabs(R.form)]
    try:
        # in a window of its own. Its list begins under a title, and a second one stands below it
        want = R.case(rows=6); cells = R.js("list", "rows"); heads = ["Order", "Customer", "Billing city", "Shipping city", "Date", "Quantity", "Total", "Priority"]; whole = [["Orders of this week"], [], heads, *cells, [], [], ["Order", "Reason"], ["TP-1", "sent back"]]
        R.js("list", f"location.href={sheet('week', whole)!r}"); time.sleep(2.5); host.do("I'll do the first one, you do the rest"); R.clerk.look(); small(want); was = dict(G.SHEETS["week"][4]["raw"])
        r = host.do("do this for everybody in that sheet"); ok("a Google sheet in another window is the list", same(R.saved(), want, FEW) and len(host.asked) == 1 and "each of these 5 rows" in host.asked[0][0], (len(R.saved()), r, host.asked[:1])); ok("the sheet is as it was", G.SHEETS["week"][4]["raw"] == was)
        t = R.lc.Tab(next(p for p in R.lc.pages() if "/d/week/" in p["url"])["webSocketDebuggerUrl"]); t.js(f"location.href='{R.at}#list'; 1"); t.close(); time.sleep(1.5)

        # in a tab beside the form, that he looked at before
        want = R.case(rows=5); cells = [[w["Order"], f"{w['First name']} {w['Last name']}", w["Bill"], w["City"], "", "", "", w["Priority"]] for w in want]; url = sheet("tab", [heads, *cells]); beside(url)
        back = lambda name: (R.d.windows(), R.d.at(next(x for x in R.d.windows() if x["window_id"] == R.form)).click(next(t for t in page.tabs(R.form) if t["label"].startswith(name))), time.sleep(1))
        ok("the sheet has a tab beside the form", len(tabs()) == 2, tabs()); back("New shipment"); host.do("I'll do the first one, you do the rest"); back("Shop tab"); him.look(); back("New shipment"); small(want); host.yes = False; had = tabs(); r = host.do("do the same for everyone else in the sheet")
        ok("read from a tab that is not showing, and a no is a no", len(host.asked) == 1 and "each of these 4 rows" in host.asked[0][0] and len(R.saved()) == 1, (r, host.asked[:1])); ok("the form is the tab he has again", tabs() == had, tabs()); host.yes = True; r = host.do("go on"); ok("and a yes later does them", same(R.saved(), want, FEW), (R.saved(), r))

        # without an example, as the model asks for it
        beside(f"{base}/spreadsheets/d/week/edit?gid=4#gid=4"); back("New shipment"); had = tabs()
        want = R.case(rows=1); G.SHEETS["tab"][4]["raw"] = G.cells([["People"], ["Order", "Last name", "City"], ["TP-1", "Ort, Ada", "Graz"], ["TP-2", "Nair", ""], ["TP-3", "3", "Lyon"]]); back("Shop tab"); R.lc.Tab(next(p for p in R.lc.pages() if "/d/tab/" in p["url"])["webSocketDebuggerUrl"]).js("location.reload(); 1"); time.sleep(2); back("New shipment"); host.addons["gdocs"].kept.clear()
        b = bulk.Bulk(host); host.addons["bulk"] = b; host.asked.clear(); host.terppilot.halted = False; host.terppilot.spoken = "fill this in for everybody in that sheet"; told = b.around(); ok("the model is told which sheets are open", "Shop tab" in told and "Shop week" in told, told); host.terppilot.spoken = "what time is it"; ok("and only when he speaks of a list", b.around() == "", b.around())
        w = lambda: next(R.d.at(x) for x in R.d.windows() if x["window_id"] == R.form).read(); save = lambda w: next(i for i, e in w.rows.items() if e.get("label") == "Save shipment"); at = w()
        try: b.serve(dict(do="each", rows="sheet", then=[save(at)]), at); why = "nothing"
        except Exception as e: why = str(e)
        ok("two sheets are open: it asks which", "Shop week" in why and "Shop tab" in why and not host.asked and not R.saved(), why)
        at = w(); got = b.serve(dict(do="each", rows="sheet Shop tab", then=[save(at)]), at); ok("every row of the sheet that he named, one card, his tab is back", [(x["Order"], x["Last name"], x["City"]) for x in R.saved()] == [("TP-1", "Ort, Ada", "Graz"), ("TP-2", "Nair", ""), ("TP-3", "3", "Lyon")] and len(host.asked) == 1 and tabs() == had, (R.saved(), host.asked, tabs(), got)); ok("the card says where the rows are from", "From Shop tab (Google):" in host.asked[0][1], host.asked)
    finally: site.shutdown(); R.close()


def test_desk():
    from desk import Desk
    R = Room(); one = Desk("rest"); R.d.only.add(one.pid); time.sleep(.5); hwnd = next(x["window_id"] for x in R.d.windows() if x["pid"] == one.pid); host, him = R.host, Person(R.h, R.d, hwnd, "pwsh.exe")
    try:
        want = R.case(); had = len(one.state()["orders"]); host.do("I'll do the first one, you do the rest"); R.clerk.look()
        him.press("New order"); him.fill(Customer=want[0]["First name"], Item=want[0]["Order"], Quantity=want[0]["Quantity"]); him.press("Save order"); time.sleep(.6); r = host.do("you do the rest")
        got = one.state()["orders"][had:]; ok("a form in a desktop program", [(x["customer"], x["item"], str(x["qty"]), x["priority"]) for x in got] == [(x["First name"], x["Order"], x["Quantity"], x["Priority"]) for x in want], (got, r, host.asked[:1]))
    finally: one.close(); R.close()


def test_app():
    """The whole session: its line of requests, its card, its stop. His words come in the way typed ones do, and the brain would only say that it was asked."""
    import tempfile
    from pathlib import Path
    import app, parts
    asked = []
    class Brain:
        long, name, short, slow, asking, sees = 10 ** 9, "script", False, False, False, False
        def ask(self, text, on_text=None, picture=None): asked.append(text); on_text and on_text(json.dumps(dict(do="answer", say="Asked the brain.")) + "\n"); return dict(final="", text="")
        def drop(self): return True
        def gone(self): return False
        def kill(self): pass
        close = kill
    home = Path(tempfile.mkdtemp(prefix="rest-", dir=os.environ.get("TERPPILOT_OUT") or None)); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"] = "none", "off"; parts.NOW["addons"].update(use=["rest", "teach", "bulk", "across", "habits"])
    app.Session.new_brain = app.Session.new_thinker = lambda self, *a, **k: Brain(); app.Session.warm_search = lambda self: None
    R = Room(); s = app.Session(lambda **m: None, {R.pid}, home / "calls"); d = s.desktop; d.watching = False; d.front = R.form; d.front_of = R.d.front_of; s.host.teach.keys = Hand
    him, clerk = Person(R.h, d, R.form), Person(R.h, d, R.list); FEW = ["Order", "Last name", "City"]
    def ask(text): box = []; t = threading.Thread(target=lambda: box.append(s.errand(text, 60)), daemon=True); t.start(); return lambda: (t.join(60), box[0] if box else dict(status="never", say=""))[1]
    def until(test, wait=15):
        end = time.time() + wait
        while not (r := test()) and time.time() < end: time.sleep(.02)
        return r
    def first(rows=6):
        want = R.case(rows=rows); r = ask("I'll do the first one, you do the rest")(); clerk.look(); him.fill(Order=want[0]["Order"], Last_name=want[0]["Last name"], City=want[0]["City"]); him.press("Save shipment"); time.sleep(.6); return want, r
    try:
        want, r = first(); ok("the session watches", s.host.teach.watch and "watching" in r["say"], r); r = ask("Okay, you do the rest."); p = until(lambda: s.pending)
        ok("one card with every row, and nothing is pressed yet", p and p["item"].count("TP-") == 5 and len(R.saved()) == 1, p and p["item"]); s.answer(True, "click"); r = r(); ok("after his yes they are in", same(R.saved(), want, FEW) and "all 5" in r["say"], (R.saved(), r))
        want, _ = first(); r = ask("you do the rest"); until(lambda: s.pending); s.answer(False, "click"); r = r(); ok("no is no", len(R.saved()) == 1 and "nothing was entered" in r["say"].lower(), r)
        want, _ = first(20); r = ask("you do the rest"); until(lambda: s.pending); s.answer(True, "click"); until(lambda: len(R.saved()) > 4); two = ask("go on"); s.stop(); r, two = r(), two(); n = len(R.saved()); time.sleep(1)
        ok("stop: nothing more goes in, also not for the request that was in line", r["status"] == "stopped" and two["status"] == "stopped" and len(R.saved()) == n < 20 and not s.pending, (r, two, n, len(R.saved())))
        r = ask("go on"); ok("go on: a new card with the ones that are left", until(lambda: s.pending) and s.pending["item"].count("TP-") == 20 - n and len(R.saved()) == n, s.pending); s.answer(True, "click"); r(); ok("all of them, none twice", same(R.saved(), want, FEW), len(R.saved()))
        want, _ = first(20); r = ask("you do the rest"); until(lambda: s.pending); s.answer(True, "click"); until(lambda: len(R.saved()) > 3); R.js("form", f"location.href='{R.at.replace('127.0.0.1', 'localhost')}?n={R.n}x#form'"); r = r(); time.sleep(1)
        ok("another site comes up in that tab halfway: it stops there", not R.saved() and ("another page" in r["say"] or "another site" in r["say"]) and "left" in r["say"], r); R.js("form", f"location.href='{R.at}?n={R.n}#form'"); time.sleep(1); n = len(R.saved())
        two = ask("go on"); until(lambda: s.pending); s.answer(True, "click"); two = two(); ok("back on the form, go on does the ones that are left", {x["Order"] for x in R.saved()} == {x["Order"] for x in want} and len(R.saved()) <= 21, (n, len(R.saved()), r, two))
        ok("the brain was never asked", not asked, asked[:1] and asked[0][-1500:])
    finally: s.host.close(); R.close(); shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    import faulthandler; faulthandler.dump_traceback_later(int(os.environ.get("HANG", 580)), exit=True)
    for name, part in (("words", test_words), ("words", test_choices), ("words", test_again), ("page", test_page), ("sheet", test_sheet), ("desk", test_desk), ("app", test_app)):
        if name in PARTS:
            try: part()
            except Exception: import traceback; traceback.print_exc(); ok(name + " ran to its end", False)
    print(f"\n{count[0]} of {count[1]} passed", flush=True); os._exit(count[0] != count[1])
