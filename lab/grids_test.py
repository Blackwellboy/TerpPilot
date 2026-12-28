"""Tables on their way in and out: what office.py reads and writes in Excel and LibreOffice, and what bulk.py makes of copied rows and files.

    python lab/grids_test.py

Nothing opens. The programs are stand-ins that hold a few cells and know only what is asked of them here; office_test.py has the whole of it, on a hidden desktop.
"""
from here import LAB, ROOT, SCRATCH
import datetime as dt, os, re, sys
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import bulk, office
failed = []


def check(name, f, want):
    try: got = f()
    except Exception as e: got = repr(e)[:300]
    print(("ok    " if got == want else "FAIL  ") + name + ("" if got == want else f"   {got!r}"), flush=True); got == want or failed.append(name)


# ---- a date over a number in Excel, and "undo that" ---------------------------------------
class Cells:
    """Cells of one sheet. Like Excel, they turn to a date format by themselves when a date, or a formula that gives one, is put into a cell without any."""
    def __init__(self, kept, box): self.__dict__.update(kept=kept, at=[(r, x) for r in range(box[0], box[2] + 1) for x in range(box[1], box[3] + 1)], wide=box[3] - box[1] + 1)
    def grid(self, one): vs = [one(*self.kept.get(at, ("", "General"))) for at in self.at]; return vs[0] if len(vs) == 1 else tuple(tuple(vs[i:i + self.wide]) for i in range(0, len(vs), self.wide))
    def put(self, v):
        for at, x in zip(self.at, [x for row in v for x in row] if isinstance(v, tuple) else [v] * len(self.at)):
            shown = self.kept.get(at, ("", "General"))[1]
            if re.fullmatch(r"\d{4}-\d\d-\d\d", x): self.kept[at] = str((dt.date.fromisoformat(x) - dt.date(1899, 12, 30)).days), "m/d/yyyy" if shown == "General" else shown
            else: self.kept[at] = x, "m/d/yyyy" if x == "=TODAY()" and shown == "General" else shown
    def look(self, v): [self.kept.__setitem__(at, (self.kept.get(at, ("",))[0], v)) for at in self.at]
    Formula2 = property(lambda s: s.grid(lambda v, f: v), put)
    Value2 = property(lambda s: s.grid(lambda v, f: float(v) if re.fullmatch(r"[\d.]+", v) else v))
    NumberFormat = property(lambda s: next(iter({s.kept.get(at, ("", "General"))[1] for at in s.at})) if len({s.kept.get(at, ("", "General"))[1] for at in s.at}) == 1 else None, look)


def excel(kept):
    sheet = Fake(Name="Data", Visible=-1, Range=lambda at: Cells(kept, office.boxed(at)))
    return office.Excel(Fake(Parent=Fake(Worksheets=lambda n: sheet), ActiveSheet=sheet))


def there_and_back(kept, box, rows):
    """What is in the cells after such a step, and once it was taken back."""
    x = excel(kept)
    with x.turn("t"): x.write(box, rows)
    then = dict(kept); return then, x.back("t", x.kept()), kept


check("a date over a 5, taken back: it is a 5 again and no day in 1900", lambda: there_and_back({(1, 1): ("5", "General")}, (1, 1, 1, 1), [["2026-03-31"]]), ({(1, 1): ("46112", "m/d/yyyy")}, True, {(1, 1): ("5", "General")}))
check("  the same for a formula that gives a date", lambda: there_and_back({(1, 1): ("5", "General")}, (1, 1, 1, 1), [["=TODAY()"]])[1:], (True, {(1, 1): ("5", "General")}))
check("  and in cells that did not look alike before, each its own", lambda: there_and_back({(1, 1): ("5", "General"), (2, 1): ("0.5", "0%")}, (1, 1, 2, 1), [["2026-03-31"], ["7"]])[1:], (True, {(1, 1): ("5", "General"), (2, 1): ("0.5", "0%")}))


def changed():
    x = excel({(1, 1): ("5", "General")})
    with x.turn("t"): x.apply("B2", "as", "0%")
    kept = x.kept(); x.cells("B2").NumberFormat = "0.00"
    return x.back("t", kept), x.cells("B2").NumberFormat


check("he gave the cell another number format since: it stays", changed, (False, "0.00"))


# ---- rows that were copied, or stand in a file ---------------------------------------------
def rows(text=None, raw=None):
    """What each makes of the clipboard, or of a file with these bytes."""
    path = Path(SCRATCH) / f"grids{os.getpid()}.txt"
    b = bulk.Bulk(Fake(private=lambda: None, system=Fake(clip=Fake(look=lambda: ("text", text)))))
    if raw is None: return b.table("clipboard")
    try: path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw); return b.table(str(path))
    finally: path.unlink(missing_ok=True)


check("copied with nothing over the first column: each heading stays over its own column", lambda: rows("\tName\tMail\r\n1\tAda\tada@x.example\r\n"), [["", "Name", "Mail"], ["1", "Ada", "ada@x.example"]])
check("  empty lines and spaces in front are still nothing", lambda: rows("\r\n \r\n  Name,Town\r\nAda,Rome\r\n\r\n"), [["Name", "Town"], ["Ada", "Rome"]])
check("one copied column: a comma in a name or a price parts nothing", lambda: rows("Name\r\nSmith, John\r\nLee, Ann\r\n"), [["Name"], ["Smith, John"], ["Lee, Ann"]])
check("  and quotes around it are still taken off", lambda: rows('Name\r\n"Smith, John"\r\n'), [["Name"], ["Smith, John"]])
check("a file that Excel saved as Unicode Text can be read", lambda: rows(raw="Name\tTown\r\nZo\u00eb\tK\u00f6ln\r\n".encode("utf-16")), [["Name", "Town"], ["Zo\u00eb", "K\u00f6ln"]])
check("  and the others as before", lambda: (rows(raw="Name;Town\r\nZo\u00eb;K\u00f6ln".encode("utf-8-sig")), rows(raw="Name;Town\r\nZo\u00eb;K\u00f6ln".encode("cp1252"))), ([["Name", "Town"], ["Zo\u00eb", "K\u00f6ln"]],) * 2)


# ---- a number that is no date, in a cell for dates --------------------------------------
def calc(rows):
    """A sheet in LibreOffice in which every cell is shown as a date."""
    block = Fake(getDataArray=lambda: rows, getUniqueCellFormatRanges=lambda: Fake(getCount=lambda: 1, getByIndex=lambda i: Fake(getCount=lambda: 1, getByIndex=lambda n: area)))
    area = Fake(NumberFormat=36, getRangeAddress=lambda: Fake(StartRow=0, StartColumn=0, EndRow=len(rows) - 1, EndColumn=len(rows[0]) - 1))
    doc = Fake(NullDate=Fake(Year=1899, Month=12, Day=30), getNumberFormats=lambda: Fake(getByKey=lambda k: Fake(Type=2)))
    return office.Calc(None, doc, Fake(getActiveSheet=lambda: Fake(getCellRangeByName=lambda at: block)))


check("20260331 typed into a cell for dates: the rest of the table can still be read", lambda: calc((("Paid",), (46112.0,), (20260331.0,), (-9e9,))).values((0, 0, 3, 0)), [["Paid"], ["2026-03-31"], [20260331.0], [-9e9]])


# ---- a sheet whose name begins with a letter that English does not have ----------------
check("a formula to the sheets \u00dcbersicht and \u042f\u043d\u0432\u0430\u0440\u044c, for LibreOffice", lambda: [office.to_calc(f) for f in ("=\u00dcbersicht!A1*2", "=SUM(\u042f\u043d\u0432\u0430\u0440\u044c!B2:B9,1)", "=Data!A1")], ["=$\u00dcbersicht.A1*2", "=SUM($\u042f\u043d\u0432\u0430\u0440\u044c.B2:B9;1)", "=$Data.A1"])
check("  and back, the way it is told", lambda: [office.from_calc(f) for f in ("=$\u00dcbersicht.A1*2", "=SUM($\u042f\u043d\u0432\u0430\u0440\u044c.B2:B9;1)", "=$Data.A1", "=1.5*A1")], ["=\u00dcbersicht!A1*2", "=SUM(\u042f\u043d\u0432\u0430\u0440\u044c!B2:B9,1)", "=Data!A1", "=1.5*A1"])


sys.stdout.flush(); print(f"{len(failed)} failed"); sys.exit(bool(failed))
