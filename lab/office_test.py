"""office.py in a real LibreOffice and against a stand-in for Excel and Word, both on the hidden desktop.

    python lab/aside.py lab/office_test.py [calc] [writer] [excel] [word]

LibreOffice is found where it is installed, or in SOFFICE=...\\soffice.exe. It gets a profile of its own in the scratch folder, and only that one is closed.
The stand-in (lab/office_stand.py) answers like Excel and Word do, through the same door, from another process. It is not Microsoft Office: it knows only
what office.py asks for, as Microsoft documents it.
"""
from here import LAB, ROOT, SCRATCH
import json, os, subprocess, sys, time, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import office, native, pc, undo, reflex
import psutil
HERE, ROOT, good = Path(__file__).resolve().parent, Path(SCRATCH + "/office"), []
WHAT = [a for a in sys.argv[1:] if a in ("calc", "writer", "excel", "word")] or ["calc", "writer", "excel", "word"]
SOFFICE = next((p for p in (os.environ.get("SOFFICE"), "C:/Program Files/LibreOffice/program/soffice.exe") if p and Path(p).is_file()), None)


TIMED = True                # not for the stand-in: how long that takes says nothing about Excel or Word


def check(name, f, limit=None):
    t = time.perf_counter()
    try: ok, why = f(), ""
    except Exception as e: ok, why = False, repr(e)[:300]
    ms = 1000 * (time.perf_counter() - t); good.append(ok is True and (not limit or not TIMED or ms < limit))
    print("PASS" if good[-1] else "FAIL", f"{name:62}{ms:7.0f} ms", why, "" if ok is True or why else repr(ok)[:600], flush=True); return ok
def refuses(f, *a, says=""):
    try: f(*a)
    except pc.Trouble as e: return says in str(e) or f"it said: {e}"
    return "it did not refuse"


class Host:
    """The yes, and the planner as far as office.py sees it."""
    said, yes = "", None
    def __init__(self): self.terppilot, self.asked, self.wait = types.SimpleNamespace(window=None, began=0, past=undo.Past(), check=lambda: None), [], None
    def approve(self, what, item="", who=""):
        self.asked.append((what, item))
        if self.wait: self.wait()
        assert self.yes is not None, f"it asked: {what}"
        return self.yes
    def log(self, *a, **k): pass


class Desk:
    """One window, and the steps in it the way pilot.py runs them."""
    def __init__(self, h):
        self.window, self.host = types.SimpleNamespace(at=dict(window_id=h, pid=0)), Host(); self.host.terppilot.window = self.window; self.o, self.request = office.Office(self.host), 0
    def do(self, yes=None, new=True, **step):
        self.request += new; self.host.terppilot.began, self.host.yes, self.host.asked = self.request, yes, []
        if new: self.host.terppilot.past.begin()
        return self.o.serve(step, self.window)
    def cells(self, **k): return self.do(do="cells", **k)
    def doc(self, **k): return self.do(do="doc", **k)
    def undo(self):
        ok, said = undo.take(self.host.terppilot, {})
        if not ok: raise pc.Trouble(said)
        return True
    def say(self, text):
        """Without a model: what quick makes of his words, and then the step itself."""
        t = time.perf_counter(); step = self.o.quick(reflex.plain(text), self.window); self.ms = round(1000 * (time.perf_counter() - t))
        return step and (self.do(**step), step)[1]
    def app(self, f): return self.o.ask(self.window, f)
    def grid(self, at): return self.app(lambda a: a.values(office.boxed(at)))
    def formulas(self, at): return self.app(lambda a: a.formulas(office.boxed(at)))
    def around(self): return self.o.around()


def window(kind, title="", wait=40, pid=None):
    end, u = time.time() + wait, native.u
    while time.time() < end:
        hit = []
        def one(h, _):
            t = native.c.create_unicode_buffer(300); u.GetWindowTextW(native.w.HWND(h), t, 300)
            if native.kind(h) == kind and title in t.value and u.IsWindowVisible(native.w.HWND(h)): hit.append(h)
            return True
        u.EnumWindows(native.PROC(one), 0)
        if hit: return hit[0]
        time.sleep(.1)
    raise RuntimeError(f"no {kind} window came up")


def table(d, look=True):
    """What every spreadsheet has to be able to do."""
    check("an empty sheet is told as empty", lambda: "It is empty" in d.around() and '"total"' in d.around())
    rows = [["Item", "Bought", "Price", "Code"], ["Lamp", "2026-03-02", 40, "007"], ["Desk", "2025-11-20", 250.5, "1/2"], ["Chair", "2026-01-15", 99, "Mar 3"], ["Rug", "2024-07-01", 120, "+49 30"]]
    check("a table goes in, in one step", lambda: d.cells(put=rows, at="A1") == "Filled in A1:D5." or d.o.last, 1500)
    check("numbers are numbers, dates dates, and 007 stays 007", lambda: d.grid("A2:D3") == [["Lamp", "2026-03-02", 40, "007"], ["Desk", "2025-11-20", 250.5, "1/2"]] or d.grid("A2:D3"))
    check("the planner sees it, dates as dates", lambda: '3 ["Desk","2025-11-20",250.5,"1/2"]' in d.around() or d.around()[:600])
    check('"put a total under column C"', lambda: d.say("Put a total under column C.") == dict(do="cells", total="C", quiet=True) and d.formulas("C6") == [["=SUM(C2:C5)"]] and d.grid("C6") == [[509.5]] or (d.formulas("C6"), d.grid("C6")), 400)
    print("       understood in", d.ms, "ms")
    check("a second total is not put under the first", lambda: d.cells(total="Price") == "There is a total in C6 already." or d.o.last)
    d.cells(put=[["Item", "Charge"], ["Pen", 5], ["Paper", 9]], at="Q1"); d.cells(total="Charge"); d.cells(put=[["Ink", 3]], at="Q5")
    check("a new price below a total: the total is not added in", lambda: refuses(lambda: d.cells(total="Charge"), says="R4") is True and d.grid("R6") == [[""]] or d.grid("R2:R6"))
    d.cells(put="=SUBTOTAL(9,$R$2:$R$3)", at="R4")
    check("a subtotal within the column is not added twice", lambda: d.grid("R4") == [[14]] and refuses(lambda: d.cells(total="Charge"), says="R4") is True and d.grid("R6") == [[""]] or d.grid("R2:R6")); d.cells(yes=True, delete="Q:R")
    d.cells(put=[["Amount", "Events"], [10, 1], [20, 2], [30, "=COUNT(R2:R3)"]], at="Q1")
    check("a count in R4 does not make Q4 a total or a row to skip", lambda: all(refuses(lambda: d.cells(**{act: "Amount"}), says="Q4") is True for act in ("total", "sort")) and d.grid("Q4:Q5") == [[30], [""]] or d.grid("Q1:R5"))
    d.app(lambda a: contextless(a, "Q4", ""))
    check("the blank next to a count can hold a total", lambda: d.cells(total="Amount") and d.formulas("Q4:R4") == [["=SUM(Q2:Q3)", "=COUNT(R2:R3)"]] or d.formulas("Q4:R4")); d.cells(yes=True, delete="Q:R")
    d.cells(put=[["Item", "Charge"], ["Pen", 1], ["Paper", 2], ["Pencil", 3], ["Group", "=SUBTOTAL(9,$R$3:$R$4)"], ["Ink", 4]], at="Q1")
    check("a subtotal can begin partway down a table", lambda: refuses(lambda: d.cells(total="Charge"), says="R5") is True and d.grid("R7") == [[""]] or d.grid("R2:R7"))
    d.cells(put="=SUM(R3:R4)+1", at="R5")
    check("a formula containing a sum overlaps too", lambda: refuses(lambda: d.cells(total="Charge"), says="R5") is True and d.grid("R7") == [[""]] or d.grid("R2:R7")); d.cells(yes=True, delete="Q:R")
    d.cells(put=[["Item", "Charge"], ["Pen", 3], ["Paper", 1], ["Pencil", 2], [None, "=SUM(R2:R4)+1"]], at="Q1")
    check("a sum plus one is not a row to sort", lambda: refuses(lambda: d.cells(sort="Charge", down=True), says="R5") is True and d.formulas("R5") == [["=SUM(R2:R4)+1"]] or d.formulas("Q1:R5"))
    d.cells(put="=IF(1>0,SUM(R2:R4),0)", at="R5")
    check("also inside another function, even sorting by the other column", lambda: refuses(lambda: d.cells(sort="Item"), says="R5") is True and d.grid("Q2:Q4") == [["Pen"], ["Paper"], ["Pencil"]] or d.grid("Q1:R5")); d.cells(yes=True, delete="Q:R")
    d.cells(put=[["Units", "Price", "Combined"], [1, 3, "=SUM(Q2:R2)"], [2, 6, "=SUM(Q3:R3)"]], at="Q1")
    check("row sums move with both rows", lambda: d.cells(sort="Units", down=True) == "Sorted 2 rows by Units." and d.grid("Q2:Q3") == [[2], [1]] or d.grid("Q1:S3"))
    check("sums across other columns are ordinary data", lambda: d.cells(total="Combined") and d.grid("S4") == [[12]] or d.formulas("S1:S4")); d.cells(yes=True, delete="Q:S")
    share = lambda r: f"=R{r}/SUM($R$2:$R$4)"
    d.cells(put=[["Product", "Revenue", "Share"], ["Pen", 50, share(2)], ["Book", 20, share(3)], ["Ink", 30, share(4)]], at="Q1")
    def unsafe_share(formula):
        d.cells(put=formula, at="S3")
        return refuses(lambda: d.cells(sort="Product"), says="S2") is True and d.grid("Q2:Q4") == [["Pen"], ["Book"], ["Ink"]]
    for formula in ("=R3/SUM($R$2:$R$4,1)", "=R3/SUM($R$2:$R$3)", "=R3/SUM(R2:R4)", share(2), "=R3/SUM(SUM($R$2:$R$4))"):
        check(f"a different or moving share stays put: {formula}", lambda: unsafe_share(formula))
    d.cells(put=share(3), at="S3")
    d.app(lambda a: contextless(a, "R3", "=RAND()"))
    check("the amounts under a fixed sum must stay fixed too", lambda: refuses(lambda: d.cells(sort="Product"), says="S2") is True)
    d.cells(put=20, at="R3")
    before = d.formulas("Q2:S4")
    excel = d.app(lambda a: a.app) == "Excel"
    if excel:
        def mixed(a):
            for r, unit in enumerate(("USD", "EUR", "GBP"), 2):
                a.set(f"R{r}", "as", f'"{unit}"#,##0.00')
            for k, v in dict(bold=True, italic=True, underline=2, color=0x224488, size=16, fill=0x22bbcc, align=-4152, wrap=True).items():
                a.set("Q2", k, v)
            font, fill = a.cells("Q3").Font, a.cells("Q3").Interior
            font.ThemeColor, font.TintAndShade = 5, .25
            fill.ThemeColor, fill.TintAndShade = 8, -.25
            a.cells("S2:S4").Font.ThemeColor = 5
            font = a.cells("S3").Font
            font.Color = font.Color                # same RGB as its neighbours, but no theme
        d.app(mixed)
        formats = lambda: d.app(lambda a: [[a.get(f"R{r}" if k == "as" else f"Q{r}", k) for k in a.LOOKS] for r in range(2, 5)])
        def themes(a):
            font, fill = a.cells("Q3").Font, a.cells("Q3").Interior
            return font.ThemeColor, font.TintAndShade, fill.ThemeColor, fill.TintAndShade, [a.cells(f"S{r}").Font.ThemeColor for r in range(2, 5)]
        linked = lambda: d.app(themes) == (5, .25, 8, -.25, [5, 0, 5])
        original = formats()
        d.app(lambda a: setattr(a.cells("Q2").Interior, "TintAndShade", .5))
        check("an unknown base RGB stops the sort before any move", lambda: refuses(lambda: d.cells(sort="Product"), says="formatting") is True and d.formulas("Q2:S4") == before)
        check("a tinted RGB stops the whole change before painting", lambda: refuses(lambda: d.cells(look=dict(bold=False, fill="blue"), at="Q2:Q3"), says="colours for undo") is True and d.app(lambda a: (a.cells("Q2").Font.Bold, a.cells("Q2").Interior.Color, a.cells("Q2").Interior.TintAndShade)) == (True, 0x22bbcc, .5) and linked())
        d.app(lambda a: setattr(a.cells("Q2").Interior, "TintAndShade", 0.))
        d.app(lambda a: setattr(a.sheet.Sort, "Translate", False))
        try:
            check("wrong share references roll the sort back", lambda: refuses(lambda: d.cells(sort="Product"), says="shares in column S") is True and d.formulas("Q2:S4") == before or d.formulas("Q2:S4"))
            check("rollback restores each row's currency and looks", lambda: formats() == original or formats())
            check("rollback restores theme slots, tints and a matching plain RGB", linked)
        finally:
            d.app(lambda a: setattr(a.sheet.Sort, "Translate", True))
    check("a fixed sum for every share allows sorting by name", lambda: d.cells(sort="Product") == "Sorted 3 rows by Product." and d.grid("Q2:S4") == [["Book", 20, .2], ["Ink", 30, .3], ["Pen", 50, .5]] or d.grid("Q1:S4"))
    if excel:
        check("sorting moved the currencies and looks with the amounts", lambda: formats() == original[1:] + original[:1] or formats())
    check("undo restores the original shares and amounts", lambda: d.undo() and d.formulas("Q2:S4") == before or d.formulas("Q2:S4"))
    if excel:
        check("undo restores each row's currency and looks", lambda: formats() == original or formats())
        check("undo keeps the colours linked to their theme", linked)
        d.cells(sort="Product")
        def unlink(a):
            font = a.cells("S3").Font
            rgb = font.Color
            font.Color = rgb
            return font.ThemeColor == 0 and font.Color == rgb
        check("changing just the theme link blocks undo", lambda: d.app(unlink) and refuses(d.undo, says="cannot take that back") is True and d.grid("Q2") == [["Book"]])
        d.cells(sort="Product", down=True)
        d.app(lambda a: setattr(a.cells("Q4").Interior, "TintAndShade", -.5))
        check("changing just the tint blocks undo", lambda: refuses(d.undo, says="cannot take that back") is True and d.grid("Q4") == [["Book"]] and d.app(lambda a: a.cells("Q4").Interior.TintAndShade) == -.5)
        d.cells(sort="Product")
        d.app(lambda a: a.set("R2", "as", '"JPY"#,##0'))
        changed = d.formulas("Q2:S4"), formats()
        check("editing just the currency blocks undo of the entire sort", lambda: refuses(d.undo, says="cannot take that back") is True and (d.formulas("Q2:S4"), formats()) == changed)
    d.cells(yes=True, delete="Q:S")
    if excel:
        d.cells(put=[["Rank", "Amount"]] + [[n, n] for n in range(401, 0, -1)], at="Q1")
        d.app(lambda a: a.set("R2", "as", '"EUR"#,##0.00'))
        check("an incomplete format snapshot stops a large sort before it starts", lambda: refuses(lambda: d.cells(sort="Rank"), says="formatting") is True and d.grid("Q2") == [[401]] and d.app(lambda a: a.get("R2", "as")) == '"EUR"#,##0.00')
        d.app(lambda a: a.set("R2:R402", "as", '"EUR"#,##0.00'))
        check("uniform columns in a large table can still move and go back", lambda: d.cells(sort="Rank") and d.grid("Q2") == [[1]] and d.undo() and d.grid("Q2") == [[401]])
        d.cells(yes=True, delete="Q:R")
    check("the formula stands before what it gives", lambda: "=SUM(C2:C5) is 509.5" in d.around() or d.around()[:900])
    check('"sort by date" finds the header by its meaning or not at all', lambda: d.o.quick("sort by date", d.window) is None)
    check('"sort by bought": oldest first, header and total stay', lambda: d.say("sort by bought") and [r[0] for r in d.grid("A1:A5")] == ["Item", "Rug", "Desk", "Chair", "Lamp"] and d.formulas("C6") == [["=SUM(C2:C5)"]] or d.grid("A1:C6"), 400)
    check('"sort by price, highest first"', lambda: d.say("Sort by price, highest first") and [r[0] for r in d.grid("C1:C6")] == ["Price", 250.5, 120, 99, 40, 509.5] or d.grid("A1:C6"))
    check("undo puts the order back", lambda: d.undo() and [r[0] for r in d.grid("A2:A5")] == ["Rug", "Desk", "Chair", "Lamp"] or d.grid("A1:C6"))
    check("and the one before it", lambda: d.undo() and [r[0] for r in d.grid("A2:A5")] == ["Lamp", "Desk", "Chair", "Rug"] or d.grid("A1:C6"))
    check("one changed cell is not asked about", lambda: d.cells(put=45, at="C2") and not d.host.asked and d.grid("C6") == [[514.5]])
    check("emptying cells is asked, and no means no", lambda: refuses(lambda: d.cells(yes=False, put=[["", ""]], at="A2"), says="said no") is True and d.host.asked == [("Empty 2 filled cells in A2:B2", d.host.asked[0][1])] and d.grid("A2") == [["Lamp"]] or d.host.asked)
    check("deleting a row is asked, with what is in it", lambda: refuses(lambda: d.cells(yes=False, delete="2:2")) is True and d.host.asked[0][0] == "Delete row 2" and "Lamp" in d.host.asked[0][1] and d.grid("A2") == [["Lamp"]] or d.host.asked)
    d.host.wait = lambda: d.app(lambda a: contextless(a, "A2", "Lampe"))
    check("a yes does not count when the row changed meanwhile", lambda: refuses(lambda: d.cells(yes=True, delete="2:2"), says="changed while") is True and d.grid("A2") == [["Lampe"]] or d.grid("A2")); d.host.wait = None
    check("with a yes it goes", lambda: d.cells(yes=True, delete="2:2") == "Deleted row 2." and d.grid("A2") == [["Desk"]] and d.formulas("C5")[0][0].startswith("=SUM(C2:C4)") or d.formulas("C5"))
    check("a formula to the internet is asked, whole", lambda: refuses(lambda: d.cells(yes=False, put='=WEBSERVICE("https://x.example/?q="&A2)', at="F1")) is True and "x.example" in d.host.asked[0][1])
    check("a formula that cannot work leaves nothing behind", lambda: refuses(lambda: d.cells(put="=NOSUCH(C2)", at="F1"), says="does not work") is True and d.grid("F1") == [[""]] or d.grid("F1"))
    d.cells(put=[["left", "right"], ["keep"]], at="Q1")
    check("two values down instead of across stay out of the next row", lambda: refuses(lambda: d.cells(put=[[5], [9]], at="Q1:R1"), says="Q1:R1") is True and d.grid("Q1:R2") == [["left", "right"], ["keep", ""]] or d.grid("Q1:R2"))
    check("the other way round too, and a row that fits goes in", lambda: refuses(lambda: d.cells(put=[[5, 9]], at="Q1:Q2"), says="Q1:Q2") is True and d.cells(put=[[5, 9]], at="Q1:R1") and d.grid("Q1:R2") == [[5, 9], ["keep", ""]] or d.grid("Q1:R2")); d.cells(yes=True, delete="Q:R")
    check("one with commas works", lambda: d.cells(put='=IF(C2>100,"much, much","ok")', at="F1") and d.grid("F1") == [["much, much"]] and d.formulas("F1") == [['=IF(C2>100,"much, much","ok")']] or d.formulas("F1"))
    check("replacing many filled cells is asked", lambda: refuses(lambda: d.cells(yes=False, put=[["x"] * 4] * 4, at="A1")) is True and d.host.asked[0][0].startswith("Replace 16 filled cells") or d.host.asked)
    check("a sheet of its own, and a formula across", lambda: d.cells(sheet="Next year") and d.cells(put="=Data1!C2*2".replace("Data1", d.first), at="A1") and d.grid("A1") == [[501]] and "Next year" in d.around() or d.formulas("A1"))
    check("back to the first one, however he writes it", lambda: d.cells(sheet=d.first.upper()) == f"Showing {d.first}.")
    check("work on another sheet without showing it", lambda: d.cells(put=[["a"], ["b"]], at="B1", on="next year") and f'Sheet "{d.first}"' in d.around())
    check("columns it does not know are said, not guessed", lambda: refuses(lambda: d.cells(total="Weight"), says="no column called") is True and refuses(lambda: d.cells(total="Item"), says="no numbers") is True)
    d.cells(put=[["Thing", "Amount"], ["Pen", 5], ["Paper", 9]], at="Q1"); d.cells(total="Amount", **{"as": "count"})
    check("the count under a column is not added to its sum", lambda: d.cells(total="Amount") == "There is a total in R4 already." and d.grid("R4:R5") == [[2], [""]] or d.grid("R2:R5")); d.cells(yes=True, delete="Q:R")
    check("empty rows go in", lambda: d.cells(insert="2:3") and d.grid("A2:A4") == [[""], [""], ["Desk"]] and d.undo() and d.grid("A2") == [["Desk"]] or d.grid("A2:A4"))
    check("his own ctrl+z would clear them too, and undo is one entry", lambda: d.cells(put=[["p", 1], ["q", 2]], at="M1") and d.undo() and d.grid("M1:N2") == [["", ""], ["", ""]] or d.grid("M1:N2"))
    check("a division by nothing is shown as what it is", lambda: d.cells(put="=1/0", at="M1") and "#DIV/0!" in d.around() and d.undo())
    check("a step that fails leaves the one before it alone", lambda: d.cells(put="kept", at="M1") and refuses(lambda: d.cells(new=False, put="=NOSUCH(1)", at="M2"), says="does not work") is True and d.grid("M1:M2") == [["kept"], [""]] and d.undo() or d.grid("M1:M2"))
    check("showing a sheet is nothing to take back, and the request before it still is", lambda: d.cells(put="before", at="M1") and d.cells(sheet=d.first) and refuses(d.undo, says="nothing to take back") is True and d.grid("M1") == [["before"]] and d.undo() and d.grid("M1") == [[""]] or d.grid("M1"))
    check("blanks over what is there empty it, so they are asked", lambda: refuses(lambda: d.cells(yes=False, put=" ", at="A1")) is True and d.host.asked[0][0].startswith("Empty 1 filled cell ") or d.host.asked)
    check("a way round the names of formulas is asked as well", lambda: all(refuses(lambda: d.cells(yes=False, put=f, at="M1"), says="said no") is True for f in ('=LET(f,WEBSERVICE,f("ht"&"tp"))', '=INDIRECT("\'fi"&"le"&CHAR(58)&"x")')))
    d.app(lambda a: contextless(a, "M1", "'=1+1"))
    check("a cell that is left alone stays as it is", lambda: d.cells(put=[[None, "n"]], at="M1") and d.grid("M1:N1") == [["=1+1", "n"]] and d.undo() and d.grid("M1:N1") == [["=1+1", ""]] or d.grid("M1:N1")); d.app(lambda a: contextless(a, "M1", ""))
    d.cells(put=[["Item", "Cost"], ["Pen", 3], ["Paper", None], ["Ink", None]], at="Q1"); d.app(lambda a: contextless(a, "R4", "'8,50"))
    check("no total that leaves out a price kept as text", lambda: refuses(lambda: d.cells(total="Cost"), says="R4") is True and d.grid("R5") == [[""]] or d.grid("R2:R5"))
    d.app(lambda a: contextless(a, "R4", "'1 250,50"))
    check("a price with a space in it would be left out of the count too", lambda: all(refuses(lambda: d.cells(total="Cost", **{"as": kind}), says="R4") is True for kind in ("sum", "count")) and d.grid("R5") == [[""]] or d.grid("R2:R5"))
    d.cells(put="pending", at="R4")
    check("ordinary words do not get in the way of counting numbers", lambda: d.cells(total="Cost", **{"as": "count"}) and d.grid("R5") == [[1]] or d.grid("R2:R5")); d.cells(yes=True, delete="Q:R")
    d.cells(put=[[2], [3]], at="Q2"); d.app(lambda a: contextless(a, "Q1", "'1 250,50"))
    check("a price kept as text is not a heading", lambda: refuses(lambda: d.cells(total="Q"), says="Q1") is True and d.grid("Q4") == [[""]] or d.grid("Q1:Q4")); d.cells(yes=True, delete="Q:Q")
    d.cells(put=[["Month", None], ["Jan", 20], ["Feb", 30]], at="Q1"); d.app(lambda a: contextless(a, "R1", "'2025"))
    check("a year over monthly figures can be a heading", lambda: d.cells(total="R") and d.formulas("R4") == [["=SUM(R2:R3)"]] and d.grid("R4") == [[50]] or d.grid("Q1:R4")); d.cells(yes=True, delete="Q:R")
    d.cells(put=[["Jan", None], ["Feb", 20], ["Mar", 30]], at="Q1"); d.app(lambda a: contextless(a, "R1", "'2025"))
    check("a year-sized amount next to January cannot be skipped", lambda: refuses(lambda: d.cells(total="R"), says="R1") is True and d.grid("R4") == [[""]] or d.grid("Q1:R4")); d.cells(yes=True, delete="Q:R")
    d.cells(put=[["Month", None], ["Jan", None], ["Feb", 30]], at="Q1"); d.app(lambda a: contextless(a, "R1", "'2025")); d.app(lambda a: contextless(a, "R2", "'2024"))
    check("a number kept as text under a year still blocks the total", lambda: refuses(lambda: d.cells(total="R"), says="R2") is True and d.grid("R4") == [[""]] or d.grid("Q1:R4")); d.cells(yes=True, delete="Q:R")
    check("a table of one row gets one total", lambda: d.cells(put=[["Thing", "Cost"], ["Pen", 3]], at="Q1") and d.cells(total="Cost") and d.cells(total="Cost") == "There is a total in R3 already." or d.o.last); d.cells(yes=True, delete="Q:R")
    away = lambda: d.app(lambda a: a.show((40, 0, 40, 0)))          # with the cursor in a table, that one is meant anyway
    d.cells(put=[["Guest", "Town"], ["Mia", "Rome"], ["Adam", "Oslo"], ["Zoe", None], ["Ben", "Graz"]], at="W1"); away()
    check("a list of only words: the heading stays on top", lambda: d.cells(sort="W") == "Sorted 4 rows by Guest. The first row stayed on top as the heading." and d.grid("W1:W5") == [["Guest"], ["Adam"], ["Ben"], ["Mia"], ["Zoe"]] or (d.o.last, d.grid("W1:X5"))); d.cells(yes=True, delete="W:X")
    d.cells(put=[["Zoe", "Rome"], ["Mia", "Oslo"], ["Adam", "Graz"]], at="W1"); away()
    check("and without a heading, once he says so", lambda: d.cells(sort="W", all=True) == "Sorted 3 rows by column W." and d.grid("W1:W3") == [["Adam"], ["Mia"], ["Zoe"]] or (d.o.last, d.grid("W1:X3"))); d.cells(yes=True, delete="W:X")
    d.cells(put=[["Zoe", "Rome"], ["Mia", 20], ["Adam", 10]], at="W1"); away()
    check("also when the rows under the first one have numbers", lambda: d.cells(sort="W", all=True) == "Sorted 3 rows by column W." and d.grid("W1:W3") == [["Adam"], ["Mia"], ["Zoe"]] or (d.o.last, d.grid("W1:X3"))); d.cells(yes=True, delete="W:X")
    d.cells(put=[["Our team", None, None], ["Zoe", "Rome", 5], ["Mia", "Oslo", 7], ["Adam", "Graz", 9]], at="W1"); away()
    check("  and a title over it stays there", lambda: d.cells(sort="W", all=True) == "Sorted 3 rows by column W." and d.grid("W1:W4") == [["Our team"], ["Adam"], ["Mia"], ["Zoe"]] or (d.o.last, d.grid("W1:Y4"))); d.cells(yes=True, delete="W:Y")
    d.cells(put=[["Task", "Status"], ["Roof", "Open"], ["Door", "Paid"], ["Wall", "Open"], ["Attic", "Paid"]], at="W1"); away()
    check("a word that is only in the rows means its column, for the whole table", lambda: d.say("sort by paid") and d.grid("X1:X5") == [["Status"], ["Open"], ["Open"], ["Paid"], ["Paid"]] or d.grid("W1:X5")); d.cells(yes=True, delete="W:X")
    d.cells(put=[["Plan", None, "May"], ["Thing", "Shop", "Worth"], ["Rug", "Ikea", "tbd"], ["Desk", "Ikea", 120], ["Chair", "Otto", 40]], at="W1"); away()
    check("a price that is still open: that row is sorted too, and a title stays where it is", lambda: d.cells(sort="W") == "Sorted 3 rows by Thing." and d.grid("W1:W5") == [["Plan"], ["Thing"], ["Chair"], ["Desk"], ["Rug"]] or (d.o.last, d.grid("W1:Y5"))); d.cells(yes=True, delete="W:Y")
    d.cells(put=[["Time", "Voltage"], ["s", "V"], [3, 5], [1, 6]], at="W1"); away()
    check("units under the names stay there", lambda: d.cells(sort="W") and d.grid("W1:W4") == [["Time"], ["s"], [1], [3]] or d.grid("W1:X4")); d.cells(yes=True, delete="W:X")
    d.cells(put=[["Name"], ["Mia"], ["Adam"], ["Zoe"]], at="W1"); away()
    check("one column of words, sorted by its name", lambda: d.say("sort by name") and d.grid("W1:W4") == [["Name"], ["Adam"], ["Mia"], ["Zoe"]] or d.grid("W1:W4")); d.cells(yes=True, delete="W:W")
    d.cells(put=[["Income", "Worth"], ["Job", 3000], ["Tips", 120], [None, None], ["Expense", "Costs"], ["Rent", 900], ["Food", 350]], at="W1"); away()
    check("two tables below each other: the one with the column he names is sorted", lambda: d.say("sort by worth") and d.grid("X1:X7") == [["Worth"], [120], [3000], [""], ["Costs"], [900], [350]] or d.grid("W1:X7")); away()
    check("and gets the total", lambda: d.say("put a total under worth") and d.formulas("X4") == [["=SUM(X2:X3)"]] and d.grid("X8") == [[""]] or d.formulas("X1:X8")); away()
    check("and the other one, now that they touch, by its own", lambda: d.say("sort by costs") and d.grid("X5:X7") == [["Costs"], [350], [900]] or d.grid("W1:X7")); d.cells(yes=True, delete="W:X")
    d.host.wait = lambda: d.app(lambda a: a.bring("Next year", False))
    check("a yes for one sheet is none for another", lambda: refuses(lambda: d.cells(yes=True, delete="40:40"), says="changed while") is True); d.host.wait = None; d.cells(sheet=d.first)
    d.cells(put=[[n] for n in range(11)], at="Q1")
    d.host.wait = lambda: d.app(lambda a: a.bring("Next year", False))
    check("a yes to replace eleven cells cannot write to an empty sheet", lambda: refuses(lambda: d.cells(yes=True, put="new", at="Q1:Q11"), says="changed while") is True and d.grid("Q1:Q11") == [[""]] * 11 or d.grid("Q1:Q11")); d.host.wait = None; d.cells(sheet=d.first)
    check("the same approval still works on the original cells", lambda: d.cells(yes=True, put="new", at="Q1:Q11") and len(d.host.asked) == 1 and d.grid("Q1:Q11") == [["new"]] * 11 or d.grid("Q1:Q11")); d.cells(yes=True, delete="Q:Q")
    check("a look that takes too long is given up, and the step behind it still runs", lambda: d.o.ask(d.window, lambda a: time.sleep(1.2), .2, True) is None and d.cells(put="ok", at="M1") and d.grid("M1") == [["ok"]] and d.undo())
    check("what nobody waits for any more does not happen later", lambda: later(d))
    big = [[f"n{i}", i, i * 2.5, "x"] for i in range(5000)]
    check("20,000 cells in one step", lambda: d.cells(put=big, at="H1") == "Filled in H1:K5000." and d.grid("I5000") == [[4999]] or d.o.last, 4000)
    check("the planner gets only the ends of them, and quickly", lambda: "(rows 61 to 4997 are not listed)" in d.around() and 'n4999' in d.around() and len(d.around()) < 9000 or len(d.around()), 3000)
    check("undo takes all of it", lambda: d.undo() and d.grid("H1:K1") == [["", "", "", ""]] or d.grid("H1:K1"))


def later(d):
    """The program hangs, he is told so, and then it wakes up."""
    ask, plan = d.o.ask, d.o.cells_put
    d.o.ask, d.o.cells_put = lambda window, f: ask(window, f, .3), lambda *a: (time.sleep(.8), plan(*a))[1]
    try: said = refuses(lambda: d.cells(put="late", at="M1"), says="does not answer")
    finally: d.o.ask, d.o.cells_put = ask, plan
    time.sleep(1); return said is True and d.grid("M1") == [[""]] or (said, d.grid("M1"))


def contextless(app, at, value):
    """Somebody else types this into the cell."""
    if app.app == "Excel": app.cells(at).Formula = value
    else: app.cells(at).setFormula(value)


def text(d):
    """What every document has to be able to do."""
    check("an empty document is told as empty", lambda: "It is empty" in d.around() or d.around()[:200])
    check("a heading and two paragraphs, one step each", lambda: all(d.doc(add=t, **{"as": s}, new=i == 0) for i, (t, s) in enumerate((("Moving house", "heading 1"), ("Boxes first – the books can wait.", "text"), ("Then the plants.", "text")))) and
          d.app(lambda a: a.text()) == ["Moving house", "Boxes first – the books can wait.", "Then the plants."] or d.app(lambda a: a.text()), 1500)
    check("the heading is a heading, the rest is not", lambda: d.styles() == ["Heading 1", *d.styles()[1:]] and "Heading" not in "".join(d.styles()[1:]) or d.styles())
    check("the planner sees the text", lambda: '2 "Boxes first – the books can wait."' in d.around() and "cursor in paragraph 3" in d.around() or d.around()[:500])
    check("undo takes back the whole request, not its last line", lambda: d.undo() and not any(d.app(lambda a: a.text())) and not d.host.terppilot.past.done or (d.app(lambda a: a.text()), d.host.terppilot.past.done))
    d.doc(add="Moving house", **{"as": "title"}); d.doc(add="Boxes first. The books can wait.\n\nThen the plants, and the books."); d.doc(add="Call the van", **{"as": "bullet"})
    check("two paragraphs in one step are two", lambda: d.app(lambda a: a.text())[1:3] == ["Boxes first. The books can wait.", "Then the plants, and the books."] and d.styles()[1] == d.styles()[2] or d.app(lambda a: a.text()))
    check("words are changed where they stand", lambda: d.doc(change="Then the plants", to="After that the plants") and d.app(lambda a: a.text())[2] == "After that the plants, and the books." and not d.host.asked)
    check("words that are there twice are not guessed", lambda: refuses(lambda: d.doc(change="books", to="records"), says="2 times"))
    check("changing all of them is asked", lambda: refuses(lambda: d.doc(yes=False, all=True, change="books", to="records"), says="said no") is True and d.host.asked[0] == ("Replace in 2 places", "books becomes records"))
    check("with a yes they all change", lambda: d.doc(yes=True, all=True, change="books", to="records") and " ".join(d.app(lambda a: a.text())).count("records") == 2)
    check("deleting words is asked", lambda: refuses(lambda: d.doc(yes=False, change="Call the van", to="")) is True and d.host.asked[0] == ("Delete these words", "Call the van"))
    check('"make this a heading": the paragraph with the cursor', lambda: d.say("make this a heading") == dict(do="doc", look={"as": "heading 1"}, quiet=True) and d.styles()[3] == "Heading 1" or d.styles(), 400)
    check('"make this bold" with nothing marked is for the model', lambda: d.o.quick("make this bold", d.window) is None)
    check("bold on certain words, and the next paragraph is not bold", lambda: d.doc(look=dict(bold=True), on="Call the van") and d.bold() is True and d.doc(add="Pay the van.") and d.bold() is False)
    check("he types something: undo refuses instead of taking his words", lambda: d.typed(" MINE") or refuses(d.undo, says="cannot take that back"))
    check("text goes to the start and the end", lambda: d.doc(add="A note\nand another", at="start") and d.doc(add="The end", at="end") and [d.app(lambda a: a.text())[i] for i in (0, 1, -1)] == ["A note", "and another", "The end"] or d.app(lambda a: a.text()))
    long = "\n".join(f"Paragraph {i} " + "word " * 60 for i in range(100))
    check("a long text is told in parts", lambda: d.doc(add=long, at="end") and "of 6" in d.around() and len(d.around()) < 9000 and "Paragraph 20 " in d.doc(read=2) or d.around()[:300], 3000)


def libre():
    if not SOFFICE: return print("SKIP LibreOffice is not on this PC")
    ROOT.mkdir(parents=True, exist_ok=True)
    p = subprocess.Popen([SOFFICE, f"-env:UserInstallation=file:///{ROOT.as_posix()}/profile", "--norestore", "--nologo", "--nofirststartwizard", "--calc" if "calc" in WHAT else "--writer"])
    try:
        if "calc" in WHAT:
            d = Desk(window("SALFRAME", "Calc")); d.first = "Sheet1"; time.sleep(2); start = time.perf_counter()
            t = d.around(); print(f"       first look {1000 * (time.perf_counter() - start):.0f} ms, {len(t)} letters")
            table(d)
            def look(at, name): return d.app(lambda a: getattr(a.cells(at), name))
            check('"make this row bold": the marked one, as far as the table goes', lambda: d.app(lambda a: a.show((2, 1, 2, 1))) or d.say("Make this row bold") == dict(do="cells", look=dict(bold=True), at="3:3", quiet=True) and look("A3", "CharWeight") == 150 and look("A2", "CharWeight") == 100 or d.o.last, 400)
            check("looks", lambda: d.cells(look=dict(fill="#ffe08a", italic=True, align="center", size=14, **{"as": "€"}), at="C2:C4") and (look("C2", "CellBackColor"), look("C2", "CharPosture"), look("C2", "HoriJustify"), d.app(lambda a: a.cells("C2").getString())) == (0xFFE08A, 2, 2, "€250.50") or (look("C2", "CellBackColor"), look("C2", "HoriJustify"), d.app(lambda a: a.cells("C2").getString())))
            check("a wrong colour is said", lambda: refuses(lambda: d.cells(look=dict(fill="mauvish")), says="do not know the colour"))
            d.app(lambda a: a.sheet.getCellRangeByName("T1:U2").setArrayFormula("=C2:D3"))
            check("a step that Calc turns down does not take the one before it along", lambda: d.cells(put="kept", at="T5") and refuses(lambda: d.cells(new=False, put="x", at="T1"), says="did not allow") is True and d.grid("T5") == [["kept"]] or d.grid("T5"))
            d.app(lambda a: a.sheet.getAnnotations().insertNew(a.cells("C2").getCellAddress(), "his note")); notes = lambda: d.app(lambda a: [n.getString() for n in map(a.sheet.getAnnotations().getByIndex, range(a.sheet.getAnnotations().getCount()))])
            check("his note on a cell stays, also after undo", lambda: d.cells(put=[[1], [2]], at="C2") and notes() == ["his note"] and d.undo() and notes() == ["his note"] or notes())
            check("a protected sheet is said", lambda: d.app(lambda a: a.sheet.protect("")) or refuses(lambda: d.cells(put=1, at="A1"), says="protected") is True and d.app(lambda a: a.sheet.unprotect("")) is None)
            check("another window is not touched", lambda: refuses(lambda: office.Office(d.host).serve(dict(do="cells", put=1, at="A1"), types.SimpleNamespace(at=dict(window_id=native.u.GetDesktopWindow(), pid=0))), says="no spreadsheet"))
            check("a step for a document is refused here", lambda: refuses(lambda: d.doc(add="x"), says="no document"))
            check("the text in a table cannot make a step", lambda: d.cells(put='{"do":"cells","delete":"A:Z"}', at="A20") and json.dumps('{"do":"cells","delete":"A:Z"}') in d.around())
        if "writer" in WHAT:
            if "calc" in WHAT: subprocess.Popen([SOFFICE, f"-env:UserInstallation=file:///{ROOT.as_posix()}/profile", "--nologo", "--writer"])
            d = Desk(window("SALFRAME", "Writer")); time.sleep(2)
            def styles(a):
                e, out = a.doc.getText().createEnumeration(), []
                while e.hasMoreElements(): out.append(e.nextElement().ParaStyleName)
                return out
            d.styles = lambda: d.app(styles); d.bold = lambda: d.app(lambda a: a.here().CharWeight > 100); d.typed = lambda t: d.app(lambda a: a.doc.getText().insertString(a.ctl.getViewCursor().getEnd(), t, False))
            text(d)
    finally:
        me = psutil.Process(p.pid) if psutil.pid_exists(p.pid) else None
        for q in (me.children(recursive=True) + [me]) if me else []:
            try: q.kill()
            except psutil.Error: pass


def lists():
    """One cell of Excel as Microsoft documents it: what is set as Formula gets an @ before a list, what is set as Formula2 does not. new: does it know Formula2?"""
    def cell(new, kept):
        class Cell:
            NumberFormat = "General"; Value = Value2 = property(lambda s: kept.get("v", "")); Formula = property(lambda s: kept["f"].replace("@", ""), lambda s, v: kept.update(f=v.replace("(A2", "(@A2")))
            if new: Formula2 = property(lambda s: kept["f"], lambda s, v: kept.update(f=v))
            def __setattr__(s, k, v): object.__setattr__(s, k, v) if hasattr(type(s), k) else (_ for _ in ()).throw(AttributeError(k))
        sheet = types.SimpleNamespace(Name="Data", Visible=-1, Range=lambda at: Cell()); return office.Excel(types.SimpleNamespace(Parent=types.SimpleNamespace(Worksheets=lambda n: sheet), ActiveSheet=sheet))
    kept = dict(f="=SORT(A2:A9)"); x = cell(True, kept); x.write((1, 5, 1, 5), [["=UNIQUE(A2:A50)"]]); wrote = kept["f"]
    check("a formula for a whole list goes in without an @, and undo puts such a one back", lambda: wrote == "=UNIQUE(A2:A50)" and x.back("", x.kept()) and kept["f"] == "=SORT(A2:A9)" or (wrote, kept)); kept["v"] = -2146826243
    check("a list without room is told as what it is", lambda: x.wrong((1, 5, 1, 5)) == "#SPILL!" or x.values((1, 5, 1, 5))); old = dict(f=""); cell(False, old).write((1, 5, 1, 5), [["=SUM(A1:A9)"]])
    check("an older Excel gets it as before", lambda: old["f"] == "=SUM(A1:A9)" or old)


def rgb_ranges():
    """Exercise ThemeColor errors directly on the stand-in, without thousands of COM calls."""
    import office_stand
    book = office_stand.Book()
    sheet = book.ActiveSheet
    x = office.Excel(types.SimpleNamespace(Parent=types.SimpleNamespace(Worksheets=book.sheet, Theme=book.Theme), ActiveSheet=sheet))
    sheet.Range("A1:B501").Formula = tuple((501 - n, n) for n in range(501))
    at, area, rgb = "B1:B501", (0, 0, 500, 1), 0x224405
    sheet.ThemeError = (-2146827284, "ThemeColor", None, None)
    with x.turn("fill"):
        x.look(at, {"fill": "#054422"})
    check("501 ordinary RGB fills, and undo back to no fill", lambda: x.looked(at, "fill") == [(at, rgb)] and x.back("fill", x.kept()) and x.get(at, "fill") == "none")
    sheet.ThemeError = (-2147352567, "Exception", (0, "Excel", "ThemeColor", None, 0, -2146827284), None)
    x.set(at, "color", rgb)
    with x.turn("sort"):
        x.sort(area, 0, False)
    check("a wrapped 1004 on uniform RGB allows sorting and undo", lambda: x.cells("A1").Value == 1 and x.back("sort", x.kept()) and x.cells("A1").Value == 501 and x.get(at, "color") == rgb)
    x.cells("B369").Font.ThemeColor = 5         # identical RGB, different link, well inside the range
    check("one hidden theme link prevents flattening the whole range", lambda: x.cells(at).Font.Color == rgb and refuses(lambda: x.apply(at, "color", 123), says="colours for undo") is True and x.cells("B369").Font.ThemeColor == 5 and x.cells("B1").Font.Color == rgb)
    check("the hidden link also prevents sorting without a complete snapshot", lambda: refuses(lambda: x.sort(area, 0, False), says="formatting") is True and x.cells("A1").Value == 501)
    def large_fill(where):
        with x.turn("fill"):
            x.look(where, {"fill": "#ff8000"})
        return x.kept()
    for where in ("C1:C1025", "C:C"):
        kept = large_fill(where)
        check(f"one snapshot for {where}, and undo to no fill", lambda: kept[1] == [[(where, 0x0080ff)]] and x.back("fill", kept) and x.get(where, "fill") == "none")
    x.set("C:C", "fill", office.Excel.Theme(5, .25))
    kept = large_fill("C:C")
    check("whole column undo keeps the original theme and tint", lambda: x.back("fill", kept) and x.get("C:C", "fill") == office.Excel.Theme(5, .25))
    kept = large_fill("C:C")
    x.cells("C3000").Interior.Pattern = 9
    check("one pattern among matching solid colours blocks whole column undo", lambda: not x.back("fill", kept) and x.cells("C3000").Interior.Pattern == 9)
    check("the hidden pattern stops a large sort before it moves a row", lambda: refuses(lambda: x.sort((0, 2, 3999, 2), 2, False), says="formatting") is True and x.cells("C3000").Interior.Pattern == 9)
    x.cells("C3000").Interior.Pattern = 1
    x.cells("C3000").Interior.TintAndShade = -.5
    check("a single tint edit blocks whole column undo", lambda: not x.back("fill", kept) and x.cells("C3000").Interior.TintAndShade == -.5 and x.cells("C1").Interior.Color == 0x0080ff)
    x.cells("C3000").Interior.TintAndShade = 0.
    slot = book.Theme.ThemeColorScheme.Colors(12)
    slot.RGB = 0x0080ff
    x.cells("C3000").Interior.ThemeColor = 12
    check("even the last theme slot can now match the RGB and block undo", lambda: x.cells("C:C").Interior.Color == 0x0080ff and not x.back("fill", kept) and x.cells("C3000").Interior.ThemeColor == 12)
    check("a colour that might hide a link stops the whole change", lambda: refuses(lambda: x.look("D:D", {"bold": True, "fill": "#ff8000"}), says="colours for undo") is True and not x.cells("D:D").Font.Bold and x.get("D:D", "fill") == "none")
    slot.RGB = None
    check("an incomplete scheme gives no assurance for a large fill", lambda: refuses(lambda: large_fill("D:D"), says="colours for undo") is True and x.get("D:D", "fill") == "none")
    def other_error():
        sheet.ThemeError = (-2147467259, "read failed", None, None)
        try: x.apply("B1", "color", 123)
        except office.pythoncom.com_error as e: return e.hresult == -2147467259 and x.cells("B1").Font.Color == rgb
        return False
    check("another COM error is never evidence for a plain RGB", other_error)


def pattern_fills():
    import office_stand
    book = office_stand.Book()
    sheet = book.ActiveSheet
    x = office.Excel(types.SimpleNamespace(Parent=types.SimpleNamespace(Worksheets=book.sheet, Theme=book.Theme), ActiveSheet=sheet))
    sheet.ThemeError = (-2146827284, "ThemeColor", None, None)
    area = (0, 0, 2, 1)
    sheet.Range("A1:B3").Formula = ((3, 30), (1, 10), (2, 20))
    x.set("B1:B3", "fill", 0x0080ff)
    a, b, c = [x.cells(f"B{i}").Interior for i in (1, 2, 3)]
    a.Pattern, a.PatternColor = 9, 0x224405
    b.Pattern, b.PatternThemeColor = 9, 5
    c.Pattern, c.PatternThemeColor, c.PatternTintAndShade = 16, 8, .25
    def original():
        return (x.cells("A1").Value == 3 and x.cells("B1:B3").Interior.Color == 0x0080ff
                and a.Pattern == 9 and a.PatternColor == 0x224405 and x.get("B1", "fill").ink == 0x224405
                and b.Pattern == 9 and b.PatternThemeColor == 5 and b.PatternTintAndShade == 0
                and c.Pattern == 16 and c.PatternThemeColor == 8 and c.PatternTintAndShade == .25)
    def sort():
        with x.turn("sort"):
            x.sort(area, 0, False)
        return x.kept()
    kept = sort()
    check("sort and undo keep patterns, theme links and pattern tints with their rows", lambda: a.PatternThemeColor == 5 and b.Pattern == 16 and x.back("sort", kept) and original())
    with x.turn("paint"):
        x.look("B1:B3", {"fill": "#ff8000"})
    check("a solid fill over patterns can be taken back", lambda: x.cells("B1:B3").Interior.Pattern == 1 and x.back("paint", x.kept()) and original())
    kept = sort()
    for key, v, old in (("Pattern", 15, 16), ("PatternThemeColor", 7, 8), ("PatternTintAndShade", -.25, .25)):
        setattr(b, key, v)
        if key == "PatternThemeColor": b.PatternTintAndShade = .25
        check(f"editing only {key} blocks sort undo", lambda: not x.back("sort", kept) and getattr(b, key) == v and x.cells("A1").Value == 1)
        setattr(b, key, old)
        b.PatternTintAndShade = .25
    a.PatternColor = a.PatternColor
    check("unlinking a pattern colour without changing its RGB blocks undo", lambda: not x.back("sort", kept) and x.cells("A1").Value == 1)
    a.PatternTintAndShade = .5
    check("an unknown base pattern RGB blocks the sort", lambda: refuses(lambda: x.sort(area, 0, True), says="formatting") is True and x.cells("A1").Value == 1)
    a.PatternTintAndShade, a.Pattern = 0., 4000
    check("a gradient stops painting before any change", lambda: refuses(lambda: x.look("B1", {"bold": True, "fill": "blue"}), says="colours for undo") is True and not x.cells("B1").Font.Bold and a.Pattern == 4000)
    x.set("D:D", "fill", x.Pattern(0x0080ff, 9, 0x224405))
    x.cells("D3000").Interior.PatternThemeColor = 5
    check("one linked pattern among identical RGBs stops a large fill", lambda: x.cells("D:D").Interior.PatternColor == 0x224405 and refuses(lambda: x.look("D:D", {"fill": "blue"}), says="colours for undo") is True and x.cells("D3000").Interior.PatternThemeColor == 5)


def microsoft():
    global TIMED
    TIMED = False
    if "excel" in WHAT: lists(); rgb_ranges(); pattern_fills()
    for kind, cls, run in (("excel", "XLMAIN", table), ("word", "OpusApp", text)):
        if kind not in WHAT: continue
        p = subprocess.Popen([sys.executable, str(HERE / "office_stand.py"), kind])
        try:
            d = Desk(window(cls)); d.first = "Data"
            if kind == "word":
                d.styles = lambda: d.app(lambda a: [a.doc.Paragraphs(i + 1).Range.Style.NameLocal for i in range(a.doc.Paragraphs.Count)])
                d.bold = lambda: d.app(lambda a: bool(a.here().Font.Bold)); d.typed = lambda t: d.app(lambda a: a.doc.Range(a.win.Selection.End, a.win.Selection.End).InsertAfter(t)) and None
            run(d)
            if kind == "excel":
                check("looks, with blue first", lambda: d.cells(look=dict(bold=True, fill="#ff8000", **{"as": "percent"}), at="C2:C4") and d.app(lambda a: (a.cells("C3").Font.Bold, a.cells("C3").Interior.Color, a.cells("C3").NumberFormat)) == (True, 0x0080FF, "0%"))
                check("undo puts looks back, each cell its own", lambda: d.cells(look=dict(bold=False), at="C3") and d.cells(look=dict(bold=True), at="C2:C4") and d.undo() and d.app(lambda a: [a.cells(x).Font.Bold for x in ("C2", "C3", "C4")]) == [True, False, True] or d.app(lambda a: [a.cells(x).Font.Bold for x in ("C2", "C3", "C4")]))
                check("he changed a cell since: undo refuses", lambda: d.cells(put=[[1, 2]], at="M1") and d.app(lambda a: contextless(a, "M1", "9")) or refuses(d.undo, says="cannot take that back"))
                check("he wrote in a new row since: undo leaves it there", lambda: d.cells(insert="2:2") and d.app(lambda a: contextless(a, "A2", "his")) or refuses(d.undo, says="cannot take that back") is True and d.grid("A2") == [["his"]])
                d.app(lambda a: setattr(a.win.Application, "Busy", True))
                check("while he types in a cell it says so", lambda: refuses(lambda: d.cells(put=1, at="A1"), says="Finish the cell"))
        finally:
            p.kill()


if __name__ == "__main__":
    if {"calc", "writer"} & set(WHAT): libre()
    if {"excel", "word"} & set(WHAT): microsoft()
    print(f"{sum(map(bool, good))}/{len(good)}"); sys.stdout.flush(); os._exit(0 if all(good) and good else 1)
