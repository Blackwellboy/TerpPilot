"""Spreadsheets and documents that are not as tidy as the practice ones: merged and hidden cells, filters, protected forms, a program that is busy, curly quotes.

    python lab/office_odd_test.py

No window and no Office: office.py talks to the sheet and the text of lab/office_stand.py in this very process, and what they lack is added here the way
Microsoft documents it. It says that office.py does the right thing with such answers, not that every version of Office gives them.
"""
from here import LAB, ROOT
import datetime as dt, sys, time, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import across, count, gdocs, native, office, office_stand as stand, pc, undo
import pythoncom
good, DEVICE = [], types.SimpleNamespace(at=dict(window_id=77, pid=0))


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)
def said(f):
    try: return f()
    except pc.Trouble as e: return f"NO: {e}"


class Refused(pythoncom.com_error):
    """How a call that Excel turns away arrives."""
    def __init__(self, code, words=None): Exception.__init__(self, code, words); self.hresult, self.strerror, self.excepinfo, self.argerror = code, "", words and (0, "Microsoft Excel", words, None, 0, code), None
BUSY = -2147418111


stand.pythoncom = types.SimpleNamespace(Empty=None)          # that is how an empty cell arrives here
stand.Sheets.__call__, stand.Paras.__call__ = stand.Sheets.Item, stand.Paras.Item          # win32com calls the thing itself for that


class Range(stand.Cells):
    """Also merged cells, locked ones and rows that a filter hides. Only the first cell of merged ones can hold anything: what is written to the others is lost without a word."""
    def first(self, k): return all(k == (m[0], m[1]) or not (m[0] <= k[0] <= m[2] and m[1] <= k[1] <= m[3]) for m in self.s.merged)
    def put(self, k, v):
        if self.s.ProtectContents and k not in self.s.unlocked: raise Refused(-2147352567, "The cell is protected")
        if self.first(k) and k[0] not in self.s.hidden: super().put(k, v)
    def all(self, k, v):
        if self.s.ProtectContents: raise Refused(-2147352567, "Unable to set the property of the Range class")
        super().all(k, v)
    @property
    def Locked(self): got = {k not in self.s.unlocked for k in self.keys()}; return got.pop() if len(got) == 1 else None
    @property
    def EntireRow(self):
        if self.s.visibility == "missing": return stand.bag()
        if self.s.visibility == "busy": raise Refused(BUSY)
        states = {r in self.s.hidden for r in range(self.box[0], self.box[2] + 1)}
        return stand.bag(Hidden=states.pop() if len(states) == 1 else None)
    @property
    def MergeArea(self): return next((Range(self.s, *m) for m in self.s.merged if m[0] <= self.box[0] <= m[2] and m[1] <= self.box[1] <= m[3]), self)
    def Select(self):
        if self.s.stuck: raise Refused(-2147352567, "Select method of Range class failed")
        return super().Select()
    Formula = property(stand.Cells.Formula.fget, lambda s, v: s._set_formula(v))


class Sort(stand.Sort):
    """Rows that a filter hides stay where they are."""
    applied = 0
    def Apply(self):
        self.applied += 1
        kept = {k: v for k, v in self.s.raw.items() if k[0] in self.s.hidden}; rows = [r for r in range(self.where.box[0], self.where.box[2] + 1) if r not in self.s.hidden]
        if not kept: return super().Apply()
        (key, order), x, x2 = self.by[0], self.where.box[1], self.where.box[3]; old = dict(self.s.raw)
        for new, a in zip(rows, sorted(rows, key=lambda a: old[a, key.box[1]], reverse=order == 2)): self.s.raw.update({(new, b): old[a, b] for b in range(x, x2 + 1)})


class Sheet(stand.Sheet):
    merged, hidden, unlocked, stuck, FilterMode, Visible = (), (), (), False, False, -1
    visibility = "available"
    def __init__(self, book, name): super().__init__(book, name); self.Sort = Sort(self)
    def Range(self, at): r = super().Range(at); return Range(self, *r.box)
    def Activate(self):
        if self.Visible != -1: raise Refused(-2147352567, "Activate method of Worksheet class failed")
        super().Activate()


class Host:
    yes = None
    def __init__(self): self.terppilot, self.asked = types.SimpleNamespace(window=DEVICE, past=undo.Past(), check=lambda: None), []
    def approve(self, what, item="", who=""): self.asked.append((what, item)); return self.yes
    def log(self, *a, **k): pass


native.kind = lambda h: "XLMAIN"
class Excel:
    """One sheet with these rows from A1 on, and office.py on it."""
    def __init__(self, rows=(), **odd):
        self.book, self.host = stand.Book(), Host(); self.book.ActiveSheet = self.sheet = Sheet(self.book, "Data"); self.book.Worksheets.all[:] = [self.sheet]
        for y, row in enumerate(rows, 1): self.sheet.raw.update({(y, x): v for x, v in enumerate(row, 1) if v is not None})
        self.sheet.__dict__.update(odd); self.o = office.Office(self.host); self.opened = lambda: office.Excel(self.book); office.DOORS["XLMAIN"] = lambda line, h: self.opened()
    def do(self, **step): return said(lambda: self.o.serve(dict(do="cells", **step), DEVICE))
    def close(self): self.o.close()


def merged():
    x = Excel([["Plan", None, None], ["Rent", 900, None]], merged=[(1, 1, 1, 3)])
    got = x.do(put="May", at="B1"); check("a value for the inside of merged cells is not said to be there", got.startswith("NO:") and "merged" in got and "B1" in got, got)
    got = x.do(put=[["Food", 5], ["Gas", 7]], at="A3"); check("  and beside them everything goes in", got == "Filled in A3:B4." and x.sheet.raw[4, 2] == 7, got)
    got = x.do(put="Budget", at="A1"); check("  and so does the first of them", got == "Filled in A1." and x.sheet.raw[1, 1] == "Budget", got)
    got = x.do(put="Costs", at="A1:C1"); check("  and one title for all of them, as they are marked when he clicks there", got == "Filled in A1:C1." and x.sheet.raw[1, 1] == "Costs", got)
    got = x.do(put=[["Plan", "May", "June"]], at="A1"); check("  but three different ones do not", got.startswith("NO:") and "B1" in got and x.sheet.raw[1, 1] == "Costs", got); x.close()


def sort_visibility():
    rows = [["Item", "Price"], ["Rug", 120.0], ["Zebra", 250.0], ["Desk", 40.0]]
    def command(x, key):
        x.host.terppilot.past.begin()
        step = x.o.quick("sort by " + key, DEVICE)
        return step and said(lambda: x.o.serve(step, DEVICE) or x.o.told(step))

    for case, key, options in (
            ("filtered names", "item", dict(hidden=[3], FilterMode=True)),
            ("filtered prices", "price", dict(hidden=[3], FilterMode=True)),
            ("manually hidden row", "item", dict(hidden=[3])),
            ("all rows hidden", "item", dict(hidden=[2, 3, 4])),
            ("missing visibility", "item", dict(visibility="missing")),
            ("busy visibility", "item", dict(visibility="busy")),
            ("filter during setup", "item", {})):
        x = Excel(rows, **options)
        if case == "filter during setup":
            setup = x.sheet.Sort.SetRange
            def hide(area):
                setup(area)
                x.sheet.hidden, x.sheet.FilterMode = [3], True
            x.sheet.Sort.SetRange = hide
        old = dict(x.sheet.raw)
        got = command(x, key)
        check(f"{case}: no partial sort", got and got.startswith("NO:") and "filter" in got
              and not x.sheet.Sort.applied and x.sheet.raw == old, (got, x.sheet.Sort.applied, x.sheet.raw))
        x.close()

    for hidden in ([], [8]):
        x = Excel(rows, hidden=hidden, FilterMode=bool(hidden))
        if hidden: x.sheet.raw[8, 1] = "Separate table"
        old = dict(x.sheet.raw)
        got = command(x, "item")
        order = [[x.sheet.raw[r, c] for c in (1, 2)] for r in (2, 3, 4)]
        check(f"visible sort with hidden rows {hidden}", got == "Sorted 3 rows by Item"
              and x.sheet.Sort.applied == 1 and order == sorted(rows[1:]), (got, order))
        ok, message = undo.take(x.host.terppilot, {})
        check("visible sort can still be undone", ok and x.sheet.raw == old, (message, x.sheet.raw))
        x.close()


def filtered():
    rows = [["Item", "Price"], ["Lamp", 40.0], ["Desk", 250.0], ["Rug", 120.0]]
    x = Excel(rows, hidden=[3], FilterMode=True)
    got = x.do(sort="Price"); check("sorting under a filter says that the filter is in the way", "filter" in got and [x.sheet.raw[r, 2] for r in (2, 3, 4)] == [40.0, 250.0, 120.0], got)
    got = x.do(put=[[1], [2], [3]], at="B2"); check("numbers that a hidden row did not take are not said to be there", got.startswith("NO:") and "B3" in got and x.sheet.raw[2, 2] == 40.0, (got, x.sheet.raw)); x.close()
    x = Excel([["Price"], [40.0], [35.0]], hidden=[3], FilterMode=True)
    got = x.do(put=[[1], ["3,5"]], at="A2")
    check("a hidden 35 is not 3,5 and the other row is restored", got.startswith("NO:") and "A3" in got and x.sheet.raw[2, 1] == 40.0 and x.sheet.raw[3, 1] == 35.0, (got, x.sheet.raw)); x.close()
    for old, new in (("open", "done"), ("open", 5), ("=1+1", 5), (7.0, "done")):
        x = Excel([["State"], ["open"], [old]], hidden=[3], FilterMode=True); got = x.do(put=[["x"], [new]], at="A2")
        check(f"  neither is {new!r} where {old!r} still stands", got.startswith("NO:") and "A3" in got and x.sheet.raw[2, 1] == "open", got); x.close()
    lost = lambda v, old: office.Office.missing([[(v, None)]], [[old]], [[old]]); check("  a date that was there comes back as a number, and never as words", lost("2026-03-31", "open") and not lost("2026-03-31", "46112") and not lost("5", "0.05"))
    for same in ("NaN", "inf", "Two  words", "=1+1", 7, "007"):
        x = Excel([["a"], ["b"]]); x.do(put=same, at="A2"); got = x.do(put=[["c"], [same]], at="A1"); check(f"  {same!r} that was there before is no reason to take the rest back", got == "Filled in A1:A2.", got); x.close()


def forms():
    x = Excel([["Name", None], ["Hours", None]], ProtectContents=True, unlocked=[(1, 2), (2, 2)])
    got = x.do(put=[["Mia"], [8]], at="B1"); check("a protected form takes values in the cells that are open", got == "Filled in B1:B2." and x.sheet.raw.get((2, 2)) == 8, got)
    got = x.do(put="2026-03-31", at="B2"); check("  a date as well, although its look is locked", got == "Filled in B2.", got)
    got = x.do(put="x", at="A1"); check("  and the locked ones stay locked", got == "NO: this sheet is protected", got)
    got = x.do(put=[["x", "y"]], at="A1"); check("  also when only some of them are", got == "NO: this sheet is protected", got)
    got = [x.do(**s) for s in (dict(sort="Name"), dict(delete="1:1"), dict(insert="1:1"), dict(look=dict(bold=True), at="B1"))]; check("  and nothing else is done to it", set(got) == {"NO: this sheet is protected"}, got); x.close()


def sheets():
    x = Excel([["a"]]); hid = Sheet(x.book, "Archive"); hid.Visible = 0; very = Sheet(x.book, "Codes"); very.Visible = 2; x.book.Worksheets.all += [hid, very]
    got = x.do(sheet="archive"); check("a hidden sheet comes up when it is asked for, and he hears that it was hidden", got == "Showing Archive, which was hidden." and x.book.ActiveSheet is hid, got)
    got = x.do(read="A1", on="data")
    check("read a different visible sheet without switching", got == '1 ["a"]' and x.book.ActiveSheet is hid, got)
    very.raw[1, 1] = "unchanged"
    for step in (dict(read="A1"), dict(put="changed", at="A1")):
        got = x.do(on="codes", **step)
        check("a named step cannot bypass a very hidden sheet", got.startswith("NO:") and "hidden" in got and very.raw[1, 1] == "unchanged" and x.book.ActiveSheet is hid, got)
    got = x.do(sheet="Codes"); check("one that only its maker can bring back stays hidden", got.startswith("NO:") and "hidden" in got and very.Visible == 2, got); x.close()


def workbook():
    x, requests = Excel([["Q1"]]), []
    class Measured(office.Excel):
        def values(self, box):
            requests.append(box)
            if box != (0, 0, 0, 0): raise pc.Trouble("unexpected large read")
            return super().values(box)
    x.opened = lambda: Measured(x.book)
    got = x.do(read="A1:XFD1048576")
    check("a whole worksheet never becomes one array", "smaller range" in got and not requests, got)
    check("a small read still works", x.do(read="A1") == '1 ["Q1"]' and requests == [(0, 0, 0, 0)], requests)
    x.opened = lambda: None
    hint, got = x.o.around(), x.do(put="changed", at="A1")
    check("an inaccessible Excel window gives guidance instead of blind edits",
          "Do not click" in hint and "select a worksheet" in got and x.sheet.raw[1, 1] == "Q1", (hint, got))
    x.book.ActiveSheet = None
    x.opened = lambda: office.Excel(x.book)
    check("no active sheet cannot be mistaken for an empty grid", "select a worksheet" in x.do(read="A1"))
    x.book.ActiveSheet = x.sheet
    check("an accessible workbook recovers", '1 ["Q1"]' in x.o.around())
    x.close()


def picked():
    for headers, row, letter in ((["Tax", "ID", "Item"], [25, 1, "Lamp"], "A"), (["ID", "Tax", "Item"], [1, 25, "Lamp"], "B")):
        x = Excel([headers, row])
        got = x.do(read="Tax")
        check(f"read Tax under {letter} after moving columns", "Tax" in got and "25" in got, got)
        got = x.do(look={"bold": True}, at="tax")
        check(f"format the column headed Tax in {letter}", got == f"Changed how {letter}:{letter} looks.", got)
        got = x.do(read="TAX:TAX")
        check("an explicit column range stays literal", "25" not in got, got)
        x.close()
    x = Excel([["Tax", "Tax"], [5, 7]])
    got = x.do(read="Tax")
    check("ask which Tax column", got.startswith("NO:") and "letter" in got, got)
    x.close()
    x = Excel([["a", 1]], stuck=True)
    got = x.do(put=5, at="B1"); check("cells that cannot be marked are filled in all the same", got == "Filled in B1." and x.sheet.raw[1, 2] == 5, got); x.close()


def busy():
    """Another program's question, a recalculation or a save: Excel turns calls away for a moment. What was turned away did not happen."""
    for name, error in (("a refusal", lambda: Refused(BUSY)), ("a name that it does not know for a moment", lambda: AttributeError("Excel.Application.UsedRange"))):
        x, start, was = Excel([["Item", "Price"], ["Lamp", 40.0]]), time.time(), None; was = x.opened; x.book.Application.Ready = False
        def opened():
            if time.time() - start < .7: raise error()
            return was()
        x.opened = opened; got = x.do(put=5, at="B2"); check(f"busy for a moment ({name}): it waits and does it once", got == "Filled in B2.", got); x.close()
    x = Excel([["a"]]); real = time.monotonic; x.opened = lambda: (_ for _ in ()).throw(Refused(BUSY)); start = time.time(); got = x.do(put=5, at="B2")
    check("busy for longer: he is told what to do", "Finish the cell" in got and time.time() - start < 8, (got, time.time() - start)); x.close()
    x, wrote = Excel([["a"]]), []
    class Once(office.Excel):
        def write(self, box, rows): wrote.append(box); raise Refused(BUSY)
    x.opened = lambda: Once(x.book); got = x.do(put=5, at="B2"); check("turned away while it was writing: it does not begin again", len(wrote) == 1 and got.startswith("NO:"), (wrote, got)); x.close()


def slow():
    """A big file is worked out again after each change, and that can take longer than anybody would wait for an answer."""
    x, ask = Excel([["a"]]), None
    class Slow(office.Excel):
        def write(self, box, rows): time.sleep(1.2); super().write(box, rows)
    x.opened = lambda: Slow(x.book); ask = x.o.ask; x.o.ask = lambda window, f: ask(window, f, .4)
    got = x.do(put=5, at="B2"); check("a change that takes long is waited for, and not said to have failed", got == "Filled in B2.", got); x.close()


def counted():
    """The list he counts into, in an Excel that is saving at that moment, and one that was made where 8,5 is eight and a half."""
    x, turned, wrote = Excel([["Item", "Count"], ["Mugs", 4.0], ["Pens", 9.0]]), [0], []; was = x.opened; x.host.office = x.o; book = count.Book(x.host, DEVICE); book.load()
    def opened():
        turned[0] += 1
        if turned[0] in (1, 2, 4): raise Refused(BUSY)
        return was()
    x.opened = opened; got = said(lambda: book.write(1, 1, "14")); check("a number counted while Excel is busy for a moment goes in", got == "14" and x.sheet.raw[2, 2] == 14, (got, turned))
    class Once(office.Excel):
        def write(self, box, rows): wrote.append(box); raise Refused(BUSY)
    x.opened = lambda: Once(x.book); got = said(lambda: book.write(1, 1, "15")); check("  and one that was turned away while it was written is not written again", len(wrote) == 1 and got.startswith("NO:"), (got, wrote)); x.close()
    for text, n in (("8,5", 8.5), ("1.200,50", 1200.5), ("1,200", 1200), ("$1,200.50", 1200.5), ("14", 14), ("5%", None), ("ill", None), ("", None)): check(f"{text!r} in a list counts as {n}", count.amount(text) == n, count.amount(text))


def abroad():
    """A Google sheet from a country that writes 8,5. There 8.5 is the eighth of May."""
    def typed(texts, want):
        g, out = gdocs.Gdocs(Host()), []; window = types.SimpleNamespace(at=DEVICE.at, body=[], url="https://docs.google.com/spreadsheets/d/abc/edit#gid=0", chord=lambda k: None, chars=lambda text, sure=False, stay=None: out.append(text)); g.lags.append(.01)
        g.kept[77] = gdocs.Gdocs.key(window.url), time.time(), None, types.SimpleNamespace(cells={(n, 0): dict(text=x) for n, x in enumerate(texts)}); getattr(g, "note", lambda *a: None)(g.kept[77][0], g.kept[77][3])
        on = dict(name=None, bar=dict(el=types.SimpleNamespace(CurrentClassName="")), cells=types.SimpleNamespace(CurrentHasKeyboardFocus=True)); g.stay = lambda *a: None; g.type = lambda window, on, text, at: out.append(text); g.shows = lambda on, want=None: ""; g.tour = lambda window, cells, do, leave=None: {at: do(on, at) for at in cells}; g.walk = lambda window, cells, want=None: {at: want[at] for at in cells}
        g.write(window, {(2, n): x for n, x in enumerate(want)}, {(2, n): "" for n in range(len(want))}, {})
        return out
    german = ["Preis", "12,50", "1.200,00 \u20ac", "7"]
    got = typed(german, ["8.5", "-0.25", "12", "A 8.5", "2026-03-31"]); check("numbers go into a sheet that writes 8,5 the way it writes them", got == ["8,5", "-0,25", "12", "A 8.5", "2026-03-31"], got)
    for name, texts in (("one that writes 8.5", ["12.50", "1,200.00", "7"]), ("one that has both", [*german, "3.75"]), ("one with a single such word", ["Page", "3,4"]), ("one that tells nothing", ["Name", "7"]), ("one with thousands", ["1,200", "3,400"])):
        got = typed(texts, ["8.5"]); check(f"  and into {name} as they are", got == ["8.5"], got)
    g, page = gdocs.Gdocs(Host()), lambda *texts: types.SimpleNamespace(cells={(n, 0): dict(text=x) for n, x in enumerate(texts)}); key = "file", "spreadsheets", "0"
    g.note(key, page(*german)); g.note(("file", "spreadsheets", "5"), page("Name", "7")); got = g.local(key, "8.5"); check("  an empty second sheet of that file does not make it forget", got == "8,5", got)
    g.note(key, page("3.75", "2.50")); got = g.local(key, "8.5"); check("  one with points in its numbers does", got == "8.5", got)
    g = gdocs.Gdocs(Host()); window = types.SimpleNamespace(at=DEVICE.at, url="https://docs.google.com/spreadsheets/d/abc/edit#gid=0"); g.whole = lambda *a: types.SimpleNamespace(text=lambda r, c: "#ERROR!")
    plain = said(lambda: g.sums(window, [(2, 1)])); g.commas.add(g.key(window.url)[0]); got = said(lambda: g.sums(window, [(2, 1)]))
    check("a formula that fails there: it says what such a sheet wants", plain == "NO: the formula in B2 gives #ERROR!" and got.startswith(plain) and "want ;" in got, (plain, got))


def quotes():
    for start, end, want in ((0, 5, ["Alpha", "New", "Beta"]), (0, 0, ["Alpha", "Beta", "New"]), (1, 5, ["Alpha", "New", "Beta"])):
        paper = stand.Paper()
        paper.t = [[ch, False, -1] for ch in "Alpha\rBeta\r"]
        paper.Selection.SetRange(start, end)
        doc = office.Word(paper)
        _, write = office.Office(Host()).doc_add(doc, "New", {})
        write()
        check(f"first paragraph, selection {start} to {end}", doc.text() == want, doc.text())
    """Word makes curly quotes and French spaces while he types, and a model writes the plain ones."""
    for app, text in ((office.Word, "It\u2019s \u201cdone\u201d.\rIt's here.\rPrix\u00a0: 5\u00a0\u20ac\r"),):
        paper = stand.Paper(); paper.t = [[ch, False, -1] for ch in text]; host = Host(); o = office.Office(host); native.kind = lambda h: "OpusApp"; office.DOORS["OpusApp"] = lambda line, h: app(paper)
        do = lambda **s: said(lambda: o.serve(dict(do="doc", **s), DEVICE)); now = lambda: "".join(x[0] for x in paper.t)
        got = do(change="It's \"done\"", to="Finished"); check("words with plain quotes are found where curly ones stand", got == "Changed it." and now().startswith("Finished.\r"), (got, now()))
        got = do(change="Prix : 5 \u20ac", to="Prix : 6 \u20ac"); check("  and with plain spaces where they are fixed ones", got == "Changed it." and "6 \u20ac" in now(), (got, now()))
        got = do(look=dict(bold=True), on="It's here"); check("  words that stand there exactly are taken as they are", got == "Changed how it looks.", got)
        paper.t = [[ch, False, -1] for ch in "Don\u2019t. Don't.\rDon\u2019t \u2018x\u2019. don't\r"]
        got = do(change="Don't \u2018x'", to="y"); check("  mixed ones too", got == "Changed it." and "\ry. don't" in now(), (got, now()))
        got = do(change="nowhere's", to="y"); check("  what is not there is still not there", "is not in the text" in got, got); o.close()
    native.kind = lambda h: "XLMAIN"


def many_matches():
    for n in (1000, 1001):
        text = "cat " * n + "\r"
        paper = stand.Paper()
        paper.t = [[ch, False, -1] for ch in text]
        doc = office.Word(paper)
        got = said(lambda: office.Office(Host()).doc_change(doc, "cat", dict(to="dog", all=True)))
        ok = len(got) == 2 and callable(got[1]) if n == 1000 else isinstance(got, str) and "more than 1000" in got
        check(f"count all {n} matches or stop before changing anything", ok and paper.Content.Text == text)
    o = office.Office(Host())
    text = "a\u2019b " * 501 + "a\u2018b " * 500 + "\r"
    paper.t = [[ch, False, -1] for ch in text]
    got = said(lambda: o.doc_change(doc, "a'b", dict(to="dog", all=True)))
    check("count the different curly quotes together", isinstance(got, str) and "more than 1000" in got and doc.kept() == text)
    for old, text in (("a" * 201, "a" * 401), ("a" * 201, "a" * 402), ("a" * 200 + "b", "a" * 201 + "b")):
        paper.t = [[ch, False, -1] for ch in text + "\r"]
        _, change = o.doc_change(doc, old, dict(to="x", all=True))
        with doc.turn("Replace"):
            change()
        check("only whole non-overlapping matches of a long phrase", doc.kept() == text.replace(old, "x") + "\r")
        check("undo the long replacement", doc.back("Replace", doc.kept()) and doc.kept() == text + "\r")


def numbers():
    same = across.alike
    for a, b in (("1200", "1,200.00"), ("8.5", "8,5"), ("0,5", "0,50"), ("1.200,00", "1200,00"), ("1,200", "$1,200.00"), ("1.200,50 \u20ac", "1200.5"), ("1,00,000", "100000"), ("-3,5", "-3.50"), ("0,500", "0.5")): check(f"{a} is {b}", same(a, b) and same(b, a))
    for a, b in (("8,5", "85"), ("1,25", "125"), ("5%", "5"), ("1,200", "1.2"), ("1.200", "1200"), ("12.05.2024", "12.5"), ("0,5", "5"), ("0,500", "500")): check(f"{a} is not {b}", not same(a, b) and not same(b, a))
    check("0012 is not 12", not same("0012", "12"))
    for want, seen, ok in (("3,5", 35, False), ("+3,5", "35", False), ("3,5", "3.50", True), ("3,5", "'3,5", True),
                           ("3,5 €", "€3.50", True), ("3,5 €", "$3.50", False), ("1,200", "1200", True), ("1,200", "1.2", False)):
        for old in ("", seen):
            missed = office.Office.missing([[office.cooked(want)]], [[old]], [[seen]], [[want]])
            check(f"{want!r} read as {seen!r}, previously {old!r}", missed == ([] if ok else [(0, 0)]))


def fit_undo():
    widths = {2: 9., 3: 13.}

    class Columns(stand.Cells):
        @property
        def ColumnWidth(self): return widths[self.Column]
        @ColumnWidth.setter
        def ColumnWidth(self, value): widths[self.Column] = value
        def AutoFit(self):
            for i in range(self.Column, self.Column + self.Columns.Count):
                widths[i] = 17. + i

    book = stand.Book()
    sheet = book.ActiveSheet
    original = sheet.Range
    sheet.Range = lambda at: Columns(sheet, *original(at).box)
    app = office.Excel(book)
    for moved in (False, True):
        with app.turn("Fit"):
            app.look("B2:C3", {"width": "fit", "bold": True})
        kept = app.kept()
        check("each column fitted", widths == {2: 19., 3: 20.} and app.get("B2", "bold"))
        if moved:
            widths[2] = 27.
        undone = app.back("Fit", kept)
        if moved:
            check("leave the new width and bold alone", not undone and widths == {2: 27., 3: 20.} and app.get("B2", "bold"))
        else:
            check("undo both widths and bold", undone and widths == {2: 9., 3: 13.} and not app.get("B2", "bold"))


def mixed_look():
    fit_undo()
    for size, mixed, change in ((400, True, True), (401, False, True), (401, True, False)):
        x = Excel([["Item", "Quantity"], ["Apples", 2]])
        if mixed:
            x.sheet.looks[2, 2] = dict(FontBold=True)
        at = f"B2:B{size + 1}"
        got = x.do(look=dict(italic=True, bold=True), at=at)
        if change:
            check(f"can format {size} cells when undo fits", got.startswith("Changed how") and x.sheet.looks[3, 2]["FontBold"], got)
        else:
            check("no partial change when undo will not fit", "undo" in got and x.sheet.looks == {(2, 2): dict(FontBold=True)}, got)
        x.close()


def total_bounds():
    mixed_look()
    for rows in ([["Item", "Price"]], [["Item", "Price"], [None, None], ["Lamp", 40]]):
        x = Excel(rows)
        got = x.do(total="Price", **{"as": "count"})
        check("no circular count below a heading with no rows", got.startswith("NO:") and x.sheet.raw.get((2, 2)) in (None, ""), got)
        x.close()
    x = Excel([["Item", "Price"], ["Lamp", 40]])
    got = x.do(total="Price", **{"as": "count"})
    check("a single row can be counted", x.sheet.raw.get((3, 2)) in ("=COUNT(B2:B2)", "=COUNT(B2)"), got)
    x.close()
    for text in ("USD 12.50", "12.50 usd", "EUR 1.234,56", "CHF 1'123.45", "CAD 15", "12.50 €", "US$12", "15 zł"):
        x = Excel([["Item", "Price"], ["A", 10], ["B", text], ["C", 20]])
        got = x.do(total="Price")
        check(f"text price {text} is named before a total", got.startswith("NO:") and "B3" in got and "text" in got and (5, 2) not in x.sheet.raw, got)
        x.close()
    for formula in ('=SUMIF(A2:A3,"A",B2:B3)', '=SUMIFS(B2:B3,A2:A3,"B")', '=COUNTIF(B2:B3,">5")', '=MAX(B2:B3)', '=COUNT(B2:B3)'):
        x = Excel([["Item", "Price"], ["A", 10], ["B", 20], ["Group", formula], ["C", 30]])
        got = x.do(total="Price")
        check(f"no double count of {formula}", got.startswith("NO:") and "B4" in got and (6, 2) not in x.sheet.raw, got)
        x.close()
    for text in ("Item 5", "USD", "N/A"):
        check(f"ordinary text {text} is not a price", not office.NUMBER_TEXT.fullmatch(text))
    check("a conditional sum on a different sheet is not this column's total",
          not office.overlaps('=SUMIF(Other!A2:A3,"A",Other!B2:B3)', (1, 1, 4, 1), "Data"))
    for formula in ("=MAX(B2:B3)", "=COUNT(B2:B3)"):
        x = Excel([["Item", "Price"], ["A", 10], ["B", 20], ["", formula]])
        got = x.do(total="Price")
        check(f"existing {formula} stays alone", "already" in got and (5, 2) not in x.sheet.raw, got)
        x.close()
    x = Excel([["Item", "Price"], ["A", 10], ["B", 20]])
    for at in ("A2:A3", "A2:B2", "A2:A2"):
        before = dict(x.sheet.raw)
        got = x.do(put=[[1, 2], [3, 4]], at=at)
        check(f"no writes past {at}", got.startswith("NO:") and "outside" in got and x.sheet.raw == before, got)
    got = x.do(put=[[1, 2], [3, 4]], at="A4:B5")
    check("an exact rectangle still fits", got == "Filled in A4:B5." and x.sheet.raw[5, 2] == 4, got)
    x.close()


def times():
    x = Excel([[dt.datetime(1899, 12, 30, 8, 30), dt.datetime(2026, 3, 2, 8, 30), dt.datetime(2026, 3, 2)]])
    got = office.Excel(x.book).values((0, 0, 0, 2)); check("a time of day is told as a time, not as a day in 1899", got == [["08:30", "2026-03-02 08:30", "2026-03-02"]], got); x.close()


def sort_dates():
    """Dates in two orders or numbers kept as text must not be silently mis-sorted."""
    for label in ("  Total", "Totals", "Grand Total", " Grand   Totals: ", " Summe ", "Subtotal", "Total Points"):
        x = Excel([["Team", "Points"], ["Blue", 3], ["Red", 8], ["Green", 5], [label, 16]])
        got = x.do(sort="Points", down=True)
        check(f"keep {label!r} below a descending sort", [x.sheet.raw[i, 1] for i in range(2, 6)] == ["Red", "Green", "Blue", label], got)
        x.close()
    for label in ("Total Energy", "Blue Total", "Average Joe", "Totally Blue"):
        x = Excel([["Team", "Points"], ["Blue", 3], ["Red", 8], ["Green", 5], [label, 12]])
        got = x.do(sort="Points", down=True)
        check(f"sort the last team named {label!r}", [x.sheet.raw[i, 1] for i in range(2, 6)] == [label, "Red", "Green", "Blue"], got)
        x.close()
    for label, value, cases in (
            ("Date", dt.datetime(2026, 3, 4), ["March 3", "3 Mar 2026", "2026-01-01T09:30:00Z"]),
            ("Price", 10, ["1e3", "-2.5E-4", "1/2", "5+", "<5"])):
        for text in cases:
            for down in (False, True):
                x = Excel([["Item", label], ["A", value], ["B", "'" + text], ["C", value]])
                old = dict(x.sheet.raw)
                got = x.do(sort=label, down=down)
                check(f"{text} mixed with {label}, descending={down}",
                      got.startswith("NO:") and "B3" in got and not x.sheet.Sort.applied and x.sheet.raw == old, got)
                x.close()
    for label, rows, col, needle in (
            ("one text date among real dates", [["Item", "Date"], ["A", dt.datetime(2026, 3, 4)], ["B", "25/03/2026"], ["C", dt.datetime(2026, 4, 1)], ["D", dt.datetime(2026, 2, 10)]], "Date", "B3"),
            ("half real dates, half text dates", [["Item", "Date"], ["A", dt.datetime(2026, 3, 4)], ["B", "25/03/2026"]], "Date", "B3"),
            ("text dates with blank rows", [["Item", "Date"], ["A", "25/03/2026"], ["B", ""], ["C", "02/04/2026"], ["D", ""]], "Date", "text"),
            ("ISO text date among real dates", [["Item", "Date"], ["A", dt.datetime(2026, 3, 4)], ["B", "'2026-02-10"], ["C", dt.datetime(2026, 4, 1)]], "Date", "B3"),
            ("unpadded ISO text dates", [["Item", "Date"], ["A", "'2026-10-1"], ["B", "'2026-3-4"]], "Date", "text"),
            ("text number among real numbers", [["Item", "Price"], ["Desk", 250.0], ["Rug", 120.0], ["Lamp", "'40"]], "Price", "B4")):
        x = Excel(rows); old = dict(x.sheet.raw)
        got = x.do(sort=col)
        check(f"{label}: refuses before sorting", got.startswith("NO:") and needle in got and not x.sheet.Sort.applied and x.sheet.raw == old, (got, x.sheet.Sort.applied, x.sheet.raw))
        x.close()

    for label, rows, col, want in (
            ("all real dates", [["Item", "Date"], ["A", dt.datetime(2026, 3, 4)], ["B", dt.datetime(2026, 2, 10)], ["C", dt.datetime(2026, 4, 1)]], "Date", ["B", "A", "C"]),
            ("zero-padded ISO text dates", [["Item", "Date"], ["A", "'2026-03-04"], ["B", "'2026-01-15"], ["C", "'2026-02-10"]], "Date", ["B", "C", "A"]),
            ("numbers with a word like tbd", [["Item", "Price"], ["Desk", 250.0], ["Rug", "tbd"], ["Lamp", 40.0]], "Price", ["Lamp", "Desk", "Rug"]),
            ("text codes", [["Item", "Code"], ["Desk", "'007"], ["Rug", "'002"], ["Lamp", "'012"]], "Code", ["Rug", "Desk", "Lamp"])):
        x = Excel(rows)
        got = x.do(sort=col)
        order = [x.sheet.raw[r, 1] for r in range(2, len(rows) + 1)]
        check(f"{label}: still sorts", got.startswith("Sorted ") and order == want, (got, order))
        x.close()

    x = Excel([["Item", "Date"], ["A", dt.datetime(2026, 3, 4)], ["B", dt.datetime(2026, 2, 10)], ["C", dt.datetime(2026, 4, 1)]])
    x.sheet.Sort.Apply = lambda: None
    got = x.do(sort="Date")
    check("a date sort that fails to reorder rows is caught", got.startswith("NO:") and "not come out sorted" in got, got)
    x.close()


for part in (merged, filtered, sort_visibility, forms, sheets, workbook, picked, busy, slow, counted, abroad, quotes, many_matches, numbers, times, total_bounds, sort_dates):
    try: part()
    except Exception as e: check(f"{part.__name__} ran to its end", False, e)
print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); raise SystemExit(not all(good))
