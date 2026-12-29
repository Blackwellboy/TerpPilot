"""Spreadsheets and documents: Excel and Word, and LibreOffice's Calc and Writer.

All four keep a door open for other programs on the same PC (COM). Through it a whole table is read or written in one call, in the window that is in
front, without the mouse, the keyboard or the clipboard. Nothing is installed or switched on for it, and no file is opened behind his back.

  Calc, Excel     cells as rows of values                  the same few methods, so everything below them exists once
  Writer, Word    paragraphs, and words found by their text
  Office          the steps, what is asked first, and what the planner is told. It is told anything only while such a window is in front.

Every step is one entry in the program's own undo list, so his ctrl+z works as well. Excel forgets its list when a program writes, so there what was
in the cells before is kept here.
"""
import collections
import contextlib
import ctypes as c
import datetime as dt
import itertools
import json
import queue
import re
import threading
import time
from ctypes import wintypes as w

import effects
import native
import page                                 # noqa: F401  it sets up COM the same way for every part
import reflex
import undo
import when
from pc import Declined, Trouble

import pythoncom                            # noqa: E402
import pywintypes                           # noqa: E402
import win32com.client.dynamic as late      # noqa: E402

LIBRE = pywintypes.IID("{82154420-0FBF-11d4-8313-005004526AB4}")        # a running LibreOffice answers to this, also the portable one
CELLS, DOC = {"put", "total", "sort", "look", "insert", "delete", "read", "sheet"}, {"add", "change", "look", "read"}
COLOURS = dict(red=0xC00000, green=0x2E7D32, blue=0x1F5FBF, yellow=0xFFF2A8, orange=0xE67700, purple=0x7048A8, pink=0xF4B6D2, grey=0xD9D9D9, gray=0xD9D9D9, black=0, white=0xFFFFFF, lime=0xB6FF3B)
SUMS = dict(sum="SUM", total="SUM", average="AVERAGE", count="COUNT", max="MAX", min="MIN")
ERRORS = {-2146826288: "#NULL!", -2146826281: "#DIV/0!", -2146826273: "#VALUE!", -2146826265: "#REF!", -2146826259: "#NAME?", -2146826252: "#NUM!", -2146826246: "#N/A", -2146826243: "#SPILL!", -2146826238: "#CALC!"}
BLANK = re.compile(r"'?\s*|=\s*\"\s*\"\s*")       # a cell with this in it is as good as empty
ADDED = re.compile(r"(?i)^(?:grand\s+|sub\s*)?(?:totals?|sum|average|gesamt|summe)\b")
COLUMN_TOTAL = re.compile(r"(?i)=\s*(?:(?:SUM|AVERAGE|COUNT|MAX|MIN)\s*\(|SUBTOTAL\s*\(\s*\d+\s*[,;])\s*([^)]+)\)\s*")
TOTAL_PARTS = re.compile(r'''(?ix)"(?:[^"]|"")*" | (?P<total>\b(?:(?:SUM|AVERAGE|COUNT)(?:IFS?)?|(?:MAX|MIN)(?:IFS)?|SUBTOTAL)\s*\() | [()] |
    (?<![\w.!]) (?:(?P<sheet>'(?:[^']|'')+'|[\w.]+)!)?
    (?P<cells>\$?[A-Z]{1,3}\$?\d+(?:\s*:\s*\$?[A-Z]{1,3}\$?\d+)?) (?![\w.(])''')
MONEY_UNIT = rf"(?:{effects.COIN}|{effects.COIN_AFTER}|NZD|MXN|ZAR|HKD|SGD|dollars?|euros?|pounds?|francs?)"
NUMBER_TEXT = re.compile(rf"(?i)\W*+(?:{MONEY_UNIT}\W*+)?\d[\d.,'’\s]*+\W*+(?:{MONEY_UNIT}\W*+)?")  # also 1 250,50 and CHF 1’250.50
ISO_DAY = re.compile(r"\d{4}-\d\d-\d\d(?: \d\d:\d\d)?")
MONTH_NAME = "(?:" + "|".join(when.MONTHS + [m[:3] for m in when.MONTHS] + ["sept"]) + r")\.?"
TEXT_DATE = re.compile(r"(?i)(?:\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}[./-]\d{1,2}[./-]\d{1,2}"
                       rf"|(?:{MONTH_NAME} \d{{1,2}}|\d{{1,2}} {MONTH_NAME})" r"(?:,? \d{2,4})?)"
                       r"(?:[ T]\d{1,2}:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)?)?")
# Only a concern when mixed with real numbers. All-text identifiers still sort as text.
SORT_NUMBER = re.compile(r"[+-]?(?:(?:\d+(?:[.,]\d*)?|[.,]\d+)[eE][+-]?\d+|\d+\s*/\s*\d+)")
UNPADDED_DATE = re.compile(r"(?:\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}[./-](?:\d[./-]\d{1,2}|\d{1,2}[./-]\d))(?: \d{1,2}:\d\d(?::\d\d)?)?")
MANY = 10                                   # replacing more filled cells than this is asked first, as a "Replace all" button is
MAX_CELLS = 200000                          # bound the range before the program builds an array of it
PIECE = 6000                                # letters of a long text the planner gets at once
PLAIN = str.maketrans("\u2018\u2019\u201a\u201c\u201d\u201e\u2010\u2011\u2013\u2014\u00a0\u202f", "'''\"\"\"----  ")      # what Word makes of plain quotes, lines and spaces, and what a model makes of those again

Ask = collections.namedtuple("Ask", "what item state")      # a question for him. state is what it was about: a yes counts only while that is still so


# ---- cells and their names ----------------------------------------------------
def letters(n):
    out = ""
    while n >= 0:
        out, n = chr(65 + n % 26) + out, n // 26 - 1
    return out


def number(col):
    n = 0
    for ch in col.upper():
        n = 26 * n + ord(ch) - 64
    return n - 1


def called(box):
    """(1, 2, 9, 2) is C2:C10."""
    a, b = (f"{letters(box[i + 1])}{box[i] + 1}" for i in (0, 2))
    return a if a == b else f"{a}:{b}"


def boxed(at):
    """C2:C10 is (1, 2, 9, 2). Rows ("3:5") and columns ("C") have None where they go on for ever. Nothing if it is no such name."""
    m = re.fullmatch(r"\$?([A-Za-z]{1,3})?\$?([1-9]\d{0,6})?(?::\$?([A-Za-z]{1,3})?\$?([1-9]\d{0,6})?)?", str(at).strip())
    if not m or not any(m.groups()):
        return None
    c0, r0, c1, r1 = m.groups()
    c1, r1 = (c1, r1) if ":" in str(at) else (c0, r0)
    if (c0 is None) != (c1 is None) or (r0 is None) != (r1 is None):
        return None
    cols = sorted(map(number, (c0, c1))) if c0 else (None, None)
    rows = sorted(int(r) - 1 for r in (r0, r1)) if r0 else (None, None)
    return rows[0], cols[0], rows[1], cols[1]


def column_total(formula, first, last, col):
    """A total of exactly these cells in its own column, including a table of one row."""
    m = COLUMN_TOTAL.fullmatch(str(formula))
    return m and boxed(m[1].replace(" ", "")) == (first, col, last, col)


def overlaps(formula, area, sheet, sorting=None):
    """An aggregate uses part of this range. For a sort, a sum across the row itself moves with it."""
    if not isinstance(formula, str) or not formula.startswith("="):
        return False
    first, left, last, right = area
    depth = 0
    for m in TOTAL_PARTS.finditer(formula):
        if m["total"] or depth and m[0] == "(":
            depth += 1
        elif depth and m[0] == ")":
            depth -= 1
        elif depth and m["cells"]:
            if m["sheet"] and m["sheet"].strip("'").replace("''", "'").casefold() != sheet.casefold():
                continue
            box = boxed("".join(m["cells"].split()))
            if not box or box[0] == box[2] == sorting:
                continue
            if box[0] <= last and first <= box[2] and box[1] <= right and left <= box[3]:
                return True
    return False


def fixed_shares(rows, area, col):
    """Every row's own amount divided by the same fixed sum, e.g. B2/SUM($B$2:$B$4)."""
    first, left, last, right = area
    m = re.match(r"(?i)=([A-Z]{1,3})\d+/", str(rows[0][col - left]))
    if not m:
        return False
    name = m[1].upper()
    source = number(name)
    if source == col or not left <= source <= right:
        return False
    total = f"SUM(${name}${first + 1}:${name}${last + 1})"
    for r, row in enumerate(rows, first + 1):
        if str(row[col - left]).upper() != f"={name}{r}/{total}":
            return False
        # A calculated amount can itself depend on the order of the rows.
        if not re.fullmatch(r"-?\d+(?:[.,]\d+)?(?:[Ee][+-]?\d+)?", str(row[source - left])):
            return False
    return True


def year_heading(top, col):
    """A year alone could be a price. Look for the month heading and two month names under it."""
    if len(top) < 3 or not re.fullmatch(r"(?:19|20)\d\d", top[0][col].strip()):
        return False
    months = {word: name for name in when.MONTHS for word in (name, name[:3])}
    for x, label in enumerate(top[0]):
        if str(label).strip().casefold() == "month":
            a, b = (months.get(str(row[x]).strip().rstrip(".").casefold()) for row in top[1:3])
            if a and b and a != b:
                return True
    return False


def lines(box):
    """Whole rows or columns, as 3:5 or C:C."""
    return f"{box[0] + 1}:{box[2] + 1}" if box[1] is None else f"{letters(box[1])}:{letters(box[3])}"


MORE = re.compile(r"(?i)[\d+\-@'.(=/\s]|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|true|false)")


def only_text(v):
    """Typed into a cell, "007", "1/2" and "Mar 3" turn into something else. The mark in front of them keeps them as they are."""
    return "'" + v if MORE.match(v) else v


def cooked(v):
    """One value the way it is typed into a cell, and how it wants to be shown. None leaves the cell as it is."""
    if v is None or isinstance(v, bool):
        return (None if v is None else f"={str(v).upper()}()"), None
    if isinstance(v, (int, float)):
        return repr(v), None
    v = str(v)
    if v == "" or v[0] == "=" and len(v) > 1:
        return v, None
    if re.fullmatch(r"\d{4}-\d\d-\d\d", v):
        with contextlib.suppress(ValueError):
            dt.date.fromisoformat(v)
            return v, "date"
    m = re.fullmatch(r"(-?)([$€£]?) ?((?:0|[1-9]\d{0,14}|[1-9]\d{0,2}(?:,\d{3})+)(?:\.\d+)?)(%?)", v)
    if m and not (m[2] and m[4]):
        n = m[1] + m[3].replace(",", "")
        return (repr(round(float(n) / 100, 12)) if m[4] else n), "percent" if m[4] else m[2] or None
    return only_text(v), None


TOKENS = re.compile(r'"(?:[^"]|"")*"|\{[^}]*\}|(?P<sheet>\'(?:[^\']|\'\')+\'|[^\W\d][\w.]*)!|\$?(?P<own>\'(?:[^\']|\'\')+\'|[^\W\d]\w*)\.(?=\$?[A-Z]{1,3}\$?\d)|[,;]')


def to_calc(f):
    """A formula the way Excel writes it, for Calc: other separators, other sheet names."""
    def one(m):
        t = m[0]
        return t if t[0] == '"' else t.replace(";", "|").replace(",", ";") if t[0] == "{" else f"${m['sheet']}." if m["sheet"] else ";" if t == "," else t
    return TOKENS.sub(one, f) if f[:1] == "=" else f


def from_calc(f):
    def one(m):
        t = m[0]
        return t if t[0] == '"' else t.replace(";", ",").replace("|", ";") if t[0] == "{" else f"{m['own']}!" if m["own"] else "," if t == ";" else t
    return TOKENS.sub(one, f) if f[:1] == "=" else f


def simple(text):
    return " ".join(re.findall(r"\w+", str(text).casefold()))


def cut(text, most=560):
    """What he is asked about. That something is missing is never left out."""
    return text if len(text) <= most else f"{text[:most]} ... and {len(text) - most} more letters"


def said(v):
    """A number the way it is spoken."""
    return f"{round(v, 2):,}".removesuffix(".0") if isinstance(v, float) else str(v)


def day(t, has_date=True, has_time=True):
    t = t.replace(microsecond=0, tzinfo=None) + dt.timedelta(seconds=t.microsecond >= 500000)
    return t.strftime("%H:%M") if not has_date else t.strftime("%Y-%m-%d %H:%M") if has_time and (t.hour or t.minute) else t.strftime("%Y-%m-%d")


def colour(name):
    if name in (None, "", "none"):
        return None
    if m := re.fullmatch(r"#?([0-9a-fA-F]{6})", str(name)):
        return int(m[1], 16)
    if str(name).casefold() not in COLOURS:
        raise Trouble(f"I do not know the colour {name!r}; use one like #1f5fbf")
    return COLOURS[str(name).casefold()]


def bgr(rgb, none):
    """Microsoft has blue first."""
    return none if rgb is None else (rgb & 255) << 16 | rgb & 0xFF00 | rgb >> 16


def looks(how, may, kinds):
    """The looks that were asked for, or what is wrong with them."""
    if not isinstance(how, dict) or not how or set(how) - may:
        raise Trouble(f"looks are {', '.join(sorted(may))}")
    if how.get("align", "left") not in ("left", "center", "right") or how.get("width", "fit") != "fit" or "as" in how and how["as"] not in kinds:
        raise Trouble(f"align is left, center or right, width is fit, and as is one of {', '.join(sorted(kinds))}")
    if "size" in how and not (isinstance(how["size"], (int, float)) and 4 <= how["size"] <= 200):
        raise Trouble("a size is a number from 4 to 200")
    for k in {"color", "fill"} & set(how):
        colour(how[k])
    return how


# ---- LibreOffice --------------------------------------------------------------
class Libre:
    """What Calc and Writer have in common."""
    app = "LibreOffice"

    def __init__(self, made, doc, ctl):
        self.made, self.doc, self.ctl = made, doc, ctl

    @staticmethod
    def raw(thing, name, *a):
        """Python cannot tell by itself that this one is a method."""
        o = thing._oleobj_
        r = o.Invoke(o.GetIDsOfNames(name), 0, pythoncom.DISPATCH_METHOD, True, *a)
        return late.Dispatch(r) if hasattr(r, "GetIDsOfNames") else r

    def struct(self, name, **fields):
        s = self.raw(self.made, "Bridge_GetStruct", "com.sun.star." + name)
        for k, v in fields.items():
            setattr(s, k, v)
        return s

    @contextlib.contextmanager
    def turn(self, title):
        """Everything in here is one entry in the undo list. If something goes wrong half way, it is taken back."""
        if self.doc.isReadonly():
            raise Trouble("this file is open for reading only")
        past, done = self.doc.getUndoManager(), False
        past.enterUndoContext(title)
        try:
            yield
            done = True
        finally:
            past.leaveUndoContext()
            if not done:
                self.back(title)

    def back(self, title, kept=None):
        past = self.doc.getUndoManager()
        if not past.isUndoPossible() or past.getCurrentUndoActionTitle() != title:
            return False
        past.undo()
        return True

    def kept(self):
        return None

    @staticmethod
    def paint(r, how, back):
        """The letters. Cells and text have the same names for this."""
        for k, name, yes, no in (("bold", "CharWeight", 150.0, 100.0), ("italic", "CharPosture", 2, 0), ("underline", "CharUnderline", 1, 0)):
            if k in how:
                setattr(r, name, yes if how[k] else no)
        if "size" in how:
            r.CharHeight = float(how["size"])
        for k, name in (("color", "CharColor"), ("fill", back)):
            if k in how:
                rgb = colour(how[k])
                setattr(r, name, -1 if rgb is None else rgb)


class Calc(Libre):
    def __init__(self, *a):
        super().__init__(*a)
        self.sheet = self.ctl.getActiveSheet()

    def title(self):
        return self.sheet.getName()

    def names(self):
        return list(self.doc.getSheets().getElementNames())

    def on(self, name):
        self.sheet = self.doc.getSheets().getByName(name)

    def bring(self, name, new):
        if new:
            self.doc.getSheets().insertNewByName(name, len(self.names()))
        self.on(name)
        if hidden := getattr(self.sheet, "IsVisible", None) is False:
            self.sheet.IsVisible = True
        self.ctl.setActiveSheet(self.sheet)
        return hidden

    def showing(self):
        return self.ctl.getActiveSheet().getName() == self.title()

    def cells(self, box):
        return self.sheet.getCellRangeByName(box if isinstance(box, str) else called(box))

    @staticmethod
    def place(r):
        a = r.getRangeAddress()
        return a.StartRow, a.StartColumn, a.EndRow, a.EndColumn

    def used(self):
        cur = self.sheet.createCursor()
        cur.gotoEndOfUsedArea(False)
        return (0, 0) + self.place(cur)[2:]

    def marked(self):
        try:
            return self.place(self.doc.getCurrentSelection()) if self.showing() else None
        except (pythoncom.com_error, AttributeError):       # several blocks, or a picture
            return None

    def region(self, r, col):
        cur = self.sheet.createCursorByRange(self.cells((r, col, r, col)))
        cur.collapseToCurrentRegion()
        return self.place(cur)

    def formulas(self, box):
        return [[from_calc(f) for f in row] for row in self.cells(box).getFormulaArray()]

    def values(self, box):
        """What is in the cells. A date is a number in there; only how the cell is shown makes it one."""
        r, first = self.cells(box), self.doc.NullDate
        rows, zero, formats = [list(x) for x in r.getDataArray()], dt.datetime(first.Year, first.Month, first.Day), self.doc.getNumberFormats()
        for y, x in [(y, x) for y, row in enumerate(rows) for x, v in enumerate(row) if v is None][:60]:         # an error
            rows[y][x] = r.getCellByPosition(x, y).getString()
        groups = r.getUniqueCellFormatRanges()
        for i in range(min(groups.getCount(), 40)):
            g = groups.getByIndex(i)
            kind = formats.getByKey(g.getByIndex(0).NumberFormat).Type
            for part in [self.place(g.getByIndex(n)) for n in range(g.getCount())] if kind & 6 else []:
                for y in range(part[0] - box[0], part[2] - box[0] + 1):
                    for x in range(part[1] - box[1], part[3] - box[1] + 1):
                        if isinstance(rows[y][x], (int, float)):
                            with contextlib.suppress(OverflowError):            # 20260331 typed into a cell for dates is the year 57371: that one stays a number, and the rest of the table can be read
                                rows[y][x] = day(zero + dt.timedelta(days=rows[y][x]), kind & 2, kind & 4)
        return rows

    def write(self, box, rows):
        r = self.cells(box)
        notes, held = self.sheet.getAnnotations(), []
        if r.queryContentCells(8).getCount():       # new values take his notes on these cells away, so they are put back
            held = [(a, n.getString()) for a, n in ((n.getPosition(), n) for n in map(notes.getByIndex, range(notes.getCount()))) if box[0] <= a.Row <= box[2] and box[1] <= a.Column <= box[3]]
        r.setArrayFormula("=1")                     # without this Calc's own undo leaves the new values in cells that were empty
        r.setFormulaArray(list(zip(*[[to_calc(f) for f in row] for row in rows])))       # one call for all of them; the bridge wants it column by column
        for at, text in held:
            notes.insertNew(at, text)

    def wrong(self, box):
        """A formula that Calc cannot read, as the error it gives, or nothing."""
        bad = self.cells(box).queryFormulaCells(4)
        for a in bad.getRangeAddresses() if bad.getCount() else ():
            cell = self.sheet.getCellByPosition(a.StartColumn, a.StartRow)
            if cell.getError() in (*range(501, 517), 524, 525):
                return cell.getString()
        return None

    def shown_as(self, box, kind, only_plain=False):
        """kind: "date", "percent", "number", "currency", "text", "general", or a money sign."""
        formats, r = self.doc.getNumberFormats(), self.cells(box)
        if only_plain and r.NumberFormat % 10000:
            return
        at = dict(date=21, percent=8, number=4, currency=13, text=49, general=0).get(kind)          # these are shown the way his country does it
        if at is not None:
            r.NumberFormat = formats.getFormatIndex(at, self.struct("lang.Locale"))
            return
        code, english = f"[${kind}]#,##0.00", self.struct("lang.Locale", Language="en", Country="US")
        key = formats.queryKey(code, english, False)
        r.NumberFormat = key if key >= 0 else formats.addNew(code, english)

    def like(self, box, other):
        self.cells(box).NumberFormat = self.cells(other).NumberFormat

    def look(self, at, how):
        r = self.cells(at)
        self.paint(r, how, "CellBackColor")
        if "align" in how:
            r.HoriJustify = dict(left=1, center=2, right=3)[how["align"]]
        if "wrap" in how:
            r.IsTextWrapped = bool(how["wrap"])
        if "as" in how:
            self.shown_as(at, how["as"])
        if "width" in how:
            r.getColumns().OptimalWidth = True

    def sort(self, box, col, down):
        """The rows of this box by one of its columns. There is no header in it."""
        by = self.raw(self.made, "Bridge_GetValueObject")
        self.raw(by, "Set", "[]com.sun.star.table.TableSortField", [self.struct("table.TableSortField", Field=col - box[1], IsAscending=not down, IsCaseSensitive=False)])
        self.cells(box).sort([self.struct("beans.PropertyValue", Name=n, Value=v) for n, v in (("SortFields", by), ("ContainsHeader", False))])

    def lines(self, act, box):
        rows = box[1] is None
        first, last = (box[0], box[2]) if rows else (box[1], box[3])
        them = self.sheet.getRows() if rows else self.sheet.getColumns()
        (them.insertByIndex if act == "insert" else them.removeByIndex)(first, last - first + 1)

    def show(self, box):
        if self.showing():
            self.ctl.select(self.cells(box))

    def shut(self):
        return self.sheet.isProtected()

    def free(self, box):
        return False                                # nobody has tried yet what Calc says about cells of both kinds

    def home(self, at):
        return at                                   # what is put under merged cells is kept there

    def filtered(self):
        return False


class Writer(Libre):
    STYLES = {"title": "Title", "subtitle": "Subtitle", "heading 1": "Heading 1", "heading 2": "Heading 2", "heading 3": "Heading 3"}
    LISTS = dict(bullet="List 1", number="Numbering 123")
    words = staticmethod(lambda r: r.getString())

    def text(self):
        return self.doc.getText().getString().replace("\r\n", "\n").split("\n")

    def before(self):
        """Which paragraph the cursor is in, None while it is in a table or a note, and whether there is anything in front of it."""
        body = self.doc.getText()
        try:
            cur = body.createTextCursorByRange(body.getStart())
            cur.gotoRange(self.ctl.getViewCursor().getStart(), True)
            return cur.getString().count("\r\n") + 1, bool(cur.getString())
        except pythoncom.com_error:
            return None, True

    def marked(self):
        got = self.doc.getCurrentSelection()
        try:
            return [x for x in (got.getByIndex(i) for i in range(got.getCount())) if x.getString()]
        except (pythoncom.com_error, AttributeError):       # a picture or a frame
            return []

    @staticmethod
    def whole(spot):
        """The paragraph that this is in."""
        cur = spot.getText().createTextCursorByRange(spot.getStart())
        cur.gotoStartOfParagraph(False)
        cur.gotoEndOfParagraph(True)
        return cur

    def here(self):
        return self.whole(self.ctl.getViewCursor())

    def add(self, text, style, where):
        """New paragraphs, with \r between them, after the one with the cursor, or in its place if that is empty. The cursor goes to their end."""
        body = self.doc.getText()
        cur = self.here() if where == "here" else self.whole(body.getEnd() if where == "end" else body.getStart())
        body = cur.getText()
        if where == "start" and cur.getString():
            body.insertControlCharacter(cur.getStart(), 0, False)
            cur = self.whole(body.getStart())
        elif cur.getString():
            cur.collapseToEnd()
            body.insertControlCharacter(cur, 0, False)
        body.insertString(cur, text, True)
        cur.setAllPropertiesToDefault()                 # not bold only because the line above is
        self.style(cur, style)
        self.ctl.getViewCursor().gotoRange(cur.getEnd(), False)

    def style(self, r, style):
        r.NumberingStyleName = self.LISTS.get(style, "")
        r.ParaStyleName = self.STYLES.get(style, "Text body")

    def find(self, words):
        ask = self.doc.createSearchDescriptor()
        ask.setSearchString(words)
        ask.SearchCaseSensitive = True
        got = self.doc.findAll(ask)
        return [got.getByIndex(i) for i in range(got.getCount())]

    def change(self, r, words):
        r.setString(words)

    def everything(self):
        body = self.doc.getText()
        cur = body.createTextCursorByRange(body.getStart())
        cur.gotoEnd(True)
        return cur

    def look(self, r, how):
        r = r.getText().createTextCursorByRange(r)
        if "as" in how:
            self.style(r, how["as"])
        self.paint(r, how, "CharBackColor")
        if "align" in how:
            r.ParaAdjust = dict(left=0, right=1, center=3)[how["align"]]

    def count(self):
        return self.doc.WordCount


# ---- Microsoft Office ---------------------------------------------------------
def rows_of(v):
    return [list(r) for r in v] if isinstance(v, tuple) else [[v]]          # a single cell comes without its row


def grid(rows):
    return rows[0][0] if len(rows) == len(rows[0]) == 1 else tuple(map(tuple, rows))


class Excel:
    app = "Excel"
    UNAVAILABLE = "I can't read a worksheet in this Excel window. Finish any open cell or dialog and select a worksheet in the workbook."
    MIXED = 400                              # maximum individual entries kept for one format
    RGB_CHECK = 1024                         # limit on checking an ambiguous range for one uniform colour
    Theme = collections.namedtuple("Theme", "slot tint")
    Pattern = collections.namedtuple("Pattern", "base style ink")
    PATTERNS = {1, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, -4121, -4124, -4125, -4126, -4128, -4162, -4166}
    LOOKS = {"bold": "Font.Bold", "italic": "Font.Italic", "underline": "Font.Underline", "color": "Font.Color", "size": "Font.Size", "fill": "Interior.Color",
             "align": "HorizontalAlignment", "wrap": "WrapText", "as": "NumberFormat", "width": "ColumnWidth"}

    def __init__(self, win):
        self.win, self.book, self.sheet, self.saved, self.way = win, win.Parent, win.ActiveSheet, [], ""
        if self.sheet is None:
            raise Trouble(self.UNAVAILABLE)

    def typed(self):
        """The name under which formulas are read and written. An Excel that fills a whole list from one formula calls it Formula2. Under the old name it puts an @ into such a formula, and only one cell comes out."""
        if not self.way:
            try:
                has = self.cells("A1").Formula2
                self.way = "Formula" if has is None or callable(has) else "Formula2"          # a name that Excel does not know can come back as something to call
            except (AttributeError, pythoncom.com_error) as e:  # 2019 and older
                if busy(e):
                    raise
                self.way = "Formula"
        return self.way

    @contextlib.contextmanager
    def turn(self, title):
        self.saved, done = [], False
        try:
            yield
            done = True
        finally:
            if not done:
                self.back(title, self.kept())

    def kept(self):
        """What takes this step back: how it was before, and how the cells are right after it. Nothing if a part of it cannot be taken back."""
        return None if None in self.saved else (self.saved, [self.now(s) for s in self.saved])

    def now(self, s):
        """What is in the cells of this change now. In new rows that is nothing, or else he wrote there and they stay."""
        what, sheet, box, _ = s
        self.on(sheet)
        if what == "lines":
            return self.win.Application.WorksheetFunction.CountA(self.cells(lines(box)))
        return self.formulas(box) if what == "cells" else self.looked(box, what)

    def back(self, title, kept):
        if not kept or None in kept[1] or [self.now(s) for s in kept[0]] != kept[1]:
            return False
        for what, sheet, box, old in reversed(kept[0]):
            self.on(sheet)
            if what == "cells":
                setattr(self.cells(box), self.typed(), grid(old))
            elif what == "lines":
                self.cells(lines(box)).Delete()
            else:
                for at, value in old:
                    if self.get(at, what) != value:       # leave unchanged formats, including defaults, alone
                        self.set(at, what, value)
        return True

    def title(self):
        return self.sheet.Name

    def names(self):
        return [self.book.Worksheets(i + 1).Name for i in range(self.book.Worksheets.Count)]

    def on(self, name):
        # A named background read or edit must respect the same boundary as showing the sheet.
        sheet = self.book.Worksheets(name)
        if (visible := sheet.Visible) == 2:       # not in the list of hidden sheets either
            raise Trouble(f"whoever made this file keeps the sheet {name} hidden")
        self.sheet = sheet
        return visible

    def bring(self, name, new):
        if new:
            self.book.Worksheets.Add(pythoncom.ArgNotFound, self.book.Worksheets(self.book.Worksheets.Count)).Name = name
        self.saved.append(None)                     # deleting a sheet is never done without asking, so this is not taken back
        if hidden := self.on(name) == 0:
            self.sheet.Visible = -1
        self.sheet.Activate()
        return hidden

    def showing(self):
        return self.win.ActiveSheet.Name == self.title()

    def cells(self, box, sheet=None):
        return (sheet or self.sheet).Range(box if isinstance(box, str) else called(box))

    @staticmethod
    def place(r):
        return r.Row - 1, r.Column - 1, r.Row + r.Rows.Count - 2, r.Column + r.Columns.Count - 2

    def used(self):
        return (0, 0) + self.place(self.sheet.UsedRange)[2:]

    def marked(self):
        try:
            r = self.win.RangeSelection
            return self.place(r) if self.showing() and r.Areas.Count == 1 else None
        except (pythoncom.com_error, AttributeError):
            return None

    def region(self, r, col):
        return self.place(self.cells((r, col, r, col)).CurrentRegion)

    def formulas(self, box, sheet=None):
        """What was typed. Excel leaves out the mark that keeps "007" a text, and written back without it that would be a 7."""
        r = self.cells(box, sheet)
        return [[only_text(f) if isinstance(v, str) and f == v else f for f, v in zip(a, b)] for a, b in zip(rows_of(getattr(r, self.typed())), rows_of(r.Value2))]

    def values(self, box):
        def one(v):
            return day(v, v.timetuple()[:3] != (1899, 12, 30)) if isinstance(v, dt.datetime) else ERRORS.get(v, v) if isinstance(v, int) else "" if v is None else float(v) if type(v).__name__ == "Decimal" else v
        return [[one(v) for v in row] for row in rows_of(self.cells(box).Value)]

    def write(self, box, rows):
        self.saved.append(("cells", self.title(), box, self.formulas(box)))
        turns = any(isinstance(v, str) and re.match(r"=|\d{4}-\d\d-\d\d$", v) for row in rows for v in row)
        was = self.looked(box, "as") if turns else None
        setattr(self.cells(box), self.typed(), grid(rows))
        if was and self.looked(box, "as") != was:       # Excel shows a cell as a date by itself once one is put in. Taken back without that, a 5 would come back as 1/5/1900
            self.saved.append(("as", self.title(), box, was))

    def wrong(self, box):
        """A formula that Excel cannot work with. One it cannot even read it refuses by itself."""
        for v in (v for row in self.values(box) for v in row if isinstance(v, str)):
            if v in ("#NAME?", "#REF!", "#SPILL!"):         # the last one: a list that has no room there
                return v
            if v[:1] == "=":
                return "only its own text, because these cells are set to text"
        return None

    def shown_as(self, box, kind, only_plain=False):
        if only_plain and self.cells(box).NumberFormat != "General":
            return
        o = self.win.Application._oleobj_
        money = o.Invoke(o.GetIDsOfNames("International"), 0, pythoncom.DISPATCH_PROPERTYGET, True, 25) if kind == "currency" else kind
        self.apply(box, "as", dict(date="m/d/yyyy", percent="0%", number="#,##0.00", text="@", general="General").get(kind) or f'"{money}"#,##0.00')      # this date is the one that follows his country

    def like(self, box, other):
        self.apply(box, "as", self.cells(other).NumberFormat)

    def rgb_box(self, at):
        box = at if isinstance(at, tuple) else boxed(at)
        if box and None not in box and (box[2] - box[0] + 1) * (box[3] - box[1] + 1) <= self.RGB_CHECK:
            return box

    def outside_theme(self, rgb):
        """A uniform untinted RGB cannot hide a theme link if no slot has that colour.
        Read the current scheme again at undo. Zero can also mean mixed colours."""
        if not rgb:
            return False
        try:
            scheme = self.book.Theme.ThemeColorScheme
            for slot in range(1, 13):
                colour = scheme.Colors(slot).RGB
                if type(colour) is not int or not 0 <= colour <= 0xffffff or colour == rgb:
                    return False
        except (AttributeError, TypeError, pythoncom.com_error) as e:
            if busy(e):
                raise
            return False
        return True

    def read_colour(self, at, k, paint=None):
        if paint is None:
            r = self.cells(at)
            paint = r.Font if k == "color" else r.Interior
        prefix = "Pattern" if k == "pattern" else ""
        index = getattr(paint, prefix + "ColorIndex")
        if k != "fill" and index == -4105:
            return "none" if k != "pattern" or paint.PatternTintAndShade == 0 else None
        if not isinstance(index, int) or index <= 0:  # a mixed range can report black for Color
            return None
        check = False
        try:
            slot = getattr(paint, prefix + "ThemeColor")
        except pythoncom.com_error as e:
            # Excel error 1004 on ThemeColor for a plain RGB. A range can
            # also mix RGB with theme colours that look exactly the same.
            if e.hresult != -2146827284 and not (e.hresult == -2147352567 and e.excepinfo and e.excepinfo[5] == -2146827284):
                raise
            slot, check = 0, True
        tint = getattr(paint, prefix + "TintAndShade")
        if not isinstance(tint, (int, float)) or not -1 <= tint <= 1:
            return None
        if slot == 0:
            rgb = getattr(paint, prefix + "Color")
            if tint != 0 or type(rgb) is not int or not 0 <= rgb <= 0xffffff:
                return None                      # the untinted RGB is unknown
            if check:
                box = self.rgb_box(at)
                if not box:
                    return rgb if self.outside_theme(rgb) else None
                a, b, c, d = box
                if (a, b) != (c, d) and any(self.read_colour((r, x, r, x), k) != rgb for r in range(a, c + 1) for x in range(b, d + 1)):
                    return None
            return rgb
        return self.Theme(slot, tint) if isinstance(slot, int) and 1 <= slot <= 12 else None

    def get(self, at, k):
        if k == "color":
            return self.read_colour(at, k)
        r = self.cells(at)
        if k == "fill":
            paint = r.Interior
            style = paint.Pattern
            if style == -4142 and paint.ColorIndex == -4142:
                return "none"
            if style not in self.PATTERNS:            # mixed, automatic, or a gradient with its own stops
                return None
            ink = self.read_colour(at, "pattern", paint)
            if ink is None:
                return None
            base = self.read_colour(at, "fill", paint)
            if base is None or style == 1 and ink == "none":
                return base
            return self.Pattern(base, style, ink)
        for name in self.LOOKS[k].split("."):
            r = getattr(r, name)
        return r

    def write_colour(self, paint, k, value):
        prefix = "Pattern" if k == "pattern" else ""
        if isinstance(value, self.Theme):
            setattr(paint, prefix + "ThemeColor", value.slot)
            setattr(paint, prefix + "TintAndShade", value.tint)
        elif value == "none":
            setattr(paint, prefix + "ColorIndex", -4142 if k == "fill" else -4105)
        else:
            setattr(paint, prefix + "Color", value)

    def set(self, at, k, value):
        r, (*way, last) = self.cells(at), self.LOOKS[k].split(".")
        for name in way:
            r = getattr(r, name)
        if k == "fill" and value != "none":
            base, style, ink = value if isinstance(value, self.Pattern) else (value, 1, "none")
            self.write_colour(r, k, base)
            r.Pattern = style
            self.write_colour(r, "pattern", ink)
            if not isinstance(ink, self.Theme):
                r.PatternTintAndShade = 0
            return
        if k in ("color", "fill"):
            self.write_colour(r, k, value)
            return
        setattr(r, last, value)

    def looked(self, at, k):
        """How cells look now, as [(cells, value)]. Where they differ, each is asked, as long as they are few. Nothing if they are too many."""
        box = at if isinstance(at, tuple) else boxed(at)
        if k == "width":
            # AutoFit can give each column a different width, even if all started equal.
            if not box or box[1] is None or box[3] - box[1] + 1 > self.MIXED:
                return None
            widths = [(a, self.get(a, k)) for a in ((0, x, 0, x) for x in range(box[1], box[3] + 1))]
            return widths if all(isinstance(v, (int, float)) and 0 < v <= 255 for _, v in widths) else None
        was = self.get(at, k)
        if was is not None:
            return [(at, was)]
        if None not in box and (box[2] - box[0] + 1) * (box[3] - box[1] + 1) <= self.MIXED:
            cells = [(a, self.get(a, k)) for a in ((r, x, r, x) for r in range(box[0], box[2] + 1) for x in range(box[1], box[3] + 1))]
            return cells if all(value is not None for _, value in cells) else None
        return None

    def before_paint(self, at, k, value):
        old = self.looked(at, k)
        if not old or value != "none" and not self.rgb_box(at) and not self.outside_theme(value):
            raise Trouble("I cannot keep the colours for undo, so I left the formatting as it was")
        return old

    def apply(self, at, k, value, old=None):
        """Change one thing about how cells look, and keep how it was."""
        if old is None:
            old = self.before_paint(at, k, value) if k in ("fill", "color") else self.looked(at, k)
        self.saved.append(old and (k, self.title(), at, old))
        self.set(at, k, value)

    def look(self, at, how):
        # Check that the old formatting can be kept before changing anything.
        paints = {k: bgr(colour(v), "none") for k, v in how.items() if k in ("fill", "color")}
        before = {k: self.before_paint(at, k, paints[k]) if k in paints else self.looked(at, k) for k in how}
        if not all(before.values()):
            raise Trouble("I cannot keep all the formatting for undo, so I left the cells as they were")
        for k, v in how.items():
            if k == "as":
                self.shown_as(at, v)
            elif k == "width":
                self.saved.append((k, self.title(), at, before[k]))
                self.cells(at).EntireColumn.AutoFit()
            elif k in paints:
                self.apply(at, k, paints[k], before[k])
            else:
                self.apply(at, k, bool(v) if k in ("bold", "italic", "wrap") else (2 if v else -4142) if k == "underline" else float(v) if k == "size" else
                           dict(left=-4131, center=-4108, right=-4152)[v], before[k])

    def sort(self, box, col, down):
        area = self.cells(box)

        def require_visible():
            # Hidden is null for mixed rows. FilterMode alone is sheet-wide
            # and misses rows hidden by hand.
            try:
                visible = area.EntireRow.Hidden is False
            except (AttributeError, pythoncom.com_error):
                visible = False
            if not visible:
                raise Trouble(f"I couldn't verify that every row in {called(box)} is visible. "
                              "Clear any filters on those rows, unhide them and try again")

        require_visible()
        # Sort moves the formats too. Keep uniform columns cheap even in a long
        # table, and refuse before changing anything if a snapshot is incomplete.
        sheet, formats = self.title(), []
        top, left, bottom, right = box
        columns = [(top, x, bottom, x) for x in range(left, right + 1)] if right - left < self.MIXED else [box]
        for k in self.LOOKS:
            if k == "width":                  # sorting moves cells, not the columns themselves
                continue
            remaining = self.MIXED
            for column in columns:
                old = self.looked(column, k) if bottom - top < remaining else [(column, self.get(column, k))]
                if not old or any(value is None for _, value in old):
                    raise Trouble(f"I cannot keep all the formatting in {called(column)} for undo, so I left the table as it was")
                if len(old) > 1:
                    remaining -= len(old)
                formats.append((k, sheet, column, old))
        before = self.formulas(box)
        s = self.sheet.Sort
        s.SortFields.Clear()
        try:
            s.SortFields.Add(self.cells((box[0], col, box[2], col)), 0, 2 if down else 1)
            s.SetRange(area)
            s.Header = 2                            # there is none in it
            require_visible()                       # a filter could change during the snapshot or setup
            self.saved.append(("cells", sheet, box, before))
            self.saved.extend(formats)
            s.Apply()
        finally:
            s.SortFields.Clear()

    def lines(self, act, box):
        self.saved.append(("lines", self.title(), box, None) if act == "insert" else None)
        r = self.cells(lines(box))
        r.Insert() if act == "insert" else r.Delete()

    def show(self, box):
        if self.showing():
            with contextlib.suppress(pythoncom.com_error):      # the work is done; that they cannot be marked is no reason to take it back
                self.cells(box).Select()

    def shut(self):
        return bool(self.sheet.ProtectContents)

    def free(self, box):
        """May these cells be filled in although the sheet is protected? That is how a form is made."""
        return self.cells(box).Locked is False      # nothing at all when only some are locked

    def home(self, at):
        """The first of the cells that this one is merged with, or itself."""
        return self.place(self.cells((*at, *at)).MergeArea)[:2]

    def filtered(self):
        return self.sheet.FilterMode is True


class Word:
    app = "Word"
    STYLES = {"title": -63, "subtitle": -75, "heading 1": -2, "heading 2": -3, "heading 3": -4, "text": -1, "bullet": -49, "number": -50}
    words = staticmethod(lambda r: r.Text)

    def __init__(self, win):
        self.win, self.doc, self.prog = win, win.Document, win.Application

    @contextlib.contextmanager
    def turn(self, title):
        past, done, was = self.prog.UndoRecord, False, self.kept()
        past.StartCustomRecord(title)
        try:
            yield
            done = True
        finally:
            past.EndCustomRecord()
            if not done and self.kept() != was:
                self.doc.Undo(1)

    def kept(self):
        return self.doc.Content.Text

    def back(self, title, kept):
        return self.kept() == kept and bool(self.doc.Undo(1))       # else he wrote something since, and that would go instead

    def text(self):
        return self.doc.Content.Text.removesuffix("\r").replace("\x07", "").split("\r")

    def before(self):
        at = self.win.Selection.Start
        return self.doc.Range(0, at).Text.count("\r") + 1 if at else 1, at > 0

    def marked(self):
        r = self.win.Selection.Range
        return [r] if r.End > r.Start else []

    def here(self):
        return self.win.Selection.Paragraphs(1).Range

    def add(self, text, style, where):
        """New paragraphs, with \r between them, after the one with the cursor, or in its place if that is empty. The cursor goes to their end."""
        r = self.here() if where == "here" else self.doc.Paragraphs(1 if where == "start" else self.doc.Paragraphs.Count).Range
        at = r.Start
        if r.Text.strip("\r\x07"):
            if where == "start":
                r.InsertParagraphBefore()
            else:
                r.InsertParagraphAfter()
                at = r.End - 1
        r = self.doc.Range(at, at)
        r.InsertAfter(text)
        self.style(r, style)
        r.ParagraphFormat.Reset()
        r.Font.Reset()                              # not bold only because the line above is
        self.win.Selection.SetRange(r.End, r.End)

    def style(self, r, style):
        for i in range(r.Paragraphs.Count):         # on each paragraph: set on the words alone, Word may take it for a look of these letters
            r.Paragraphs(i + 1).Style = self.STYLES[style]

    def find(self, words):
        """Word looks for 255 letters at most, so of anything longer the rest is compared here."""
        out, r, short = [], self.doc.Content, words[:200]
        while r.Find.Execute(short.replace("^", "^^"), True, False, False, False, False, True, 0):
            start, end = r.Start, r.End
            stop = self.doc.Content.End
            hit = self.doc.Range(start, min(stop, end + len(words) - len(short)))
            if hit.Text == words:
                if len(out) == 1000:
                    raise Trouble("those words occur more than 1000 times. Give more of the words around them")
                out.append(hit)
                end = hit.End
            elif len(words) > len(short):
                # A false prefix may overlap the beginning of a full match.
                end = start + 1
            r.SetRange(end, stop)
        return out

    def change(self, r, words):
        r.Text = words

    def everything(self):
        return self.doc.Content

    def look(self, r, how):
        if "as" in how:
            self.style(r, how["as"])
        for k, name in (("bold", "Bold"), ("italic", "Italic"), ("underline", "Underline")):
            if k in how:
                setattr(r.Font, name, int(bool(how[k])))
        if "size" in how:
            r.Font.Size = float(how["size"])
        for k, thing, name in (("color", r.Font, "Color"), ("fill", r.Shading, "BackgroundPatternColor")):
            if k in how:
                setattr(thing, name, bgr(colour(how[k]), -16777216))
        if "align" in how:
            r.ParagraphFormat.Alignment = dict(left=0, center=1, right=2)[how["align"]]

    def count(self):
        return self.doc.ComputeStatistics(0)


# ---- finding the program behind a window --------------------------------------
def libre(line, h):
    """The document in this LibreOffice window. Its other windows, such as the start page, have none."""
    for again in (False, True):
        try:
            if line.made is None:
                line.made = late.Dispatch(pythoncom.CoCreateInstance(LIBRE, None, pythoncom.CLSCTX_LOCAL_SERVER, pythoncom.IID_IDispatch))
            desk = line.made.createInstance("com.sun.star.frame.Desktop")
            first, every = desk.getCurrentComponent(), desk.getComponents().createEnumeration()
            break
        except pythoncom.com_error:                 # it was closed and started again since
            line.made = None
            if again:
                return None
    while first is not None or every.hasMoreElements():
        doc, first = first or every.nextElement(), None
        try:
            ctl = doc.getCurrentController()
            if int(ctl.getFrame().getContainerWindow().getWindowHandle([], 1)) != h:
                continue
            for service, made in (("sheet.SpreadsheetDocument", Calc), ("text.TextDocument", Writer)):
                if doc.supportsService("com.sun.star." + service):
                    return made(line.made, doc, ctl)
            return None
        except (pythoncom.com_error, AttributeError):
            continue
    return None


def microsoft(h, made, *inner):
    """Excel and Word hand out the very window that is asked, so two open files are never mixed up."""
    u, p = c.WinDLL("user32"), c.c_void_p()
    u.FindWindowExW.restype, u.FindWindowExW.argtypes = w.HWND, [w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR]
    for name in inner:
        h = h and u.FindWindowExW(h, None, name, None)
    if not h or c.WinDLL("oleacc").AccessibleObjectFromWindow(w.HWND(h), w.DWORD(0xFFFFFFF0), bytes(pythoncom.IID_IDispatch), c.byref(p)) or not p:
        return None
    try:
        return made(late.Dispatch(pythoncom.ObjectFromAddress(p.value, pythoncom.IID_IDispatch)))
    finally:
        c.WINFUNCTYPE(c.c_ulong)(2, "Release")(p)


DOORS = {"SALFRAME": libre, "XLMAIN": lambda _, h: microsoft(h, Excel, "XLDESK", "EXCEL7"), "OpusApp": lambda _, h: microsoft(h, Word, "_WwF", "_WwB", "_WwG")}
BUSY = {-2147418111, -2147417846, -2146777998}      # it is in the middle of something, or a cell is being typed in


def busy(e):
    """Was the call turned away, so that nothing came of it?"""
    return isinstance(e, pythoncom.com_error) and bool(e.hresult in BUSY or e.excepinfo and e.excepinfo[5] in BUSY)


def plainly(e, app):
    """Why it did not work, in words."""
    if not isinstance(e, pythoncom.com_error):
        return f"that did not work in {app} ({type(e).__name__}: {str(e)[:100]})" + (". A cell or a question may still be open there, or a chart is in front" if isinstance(e, AttributeError) else "")
    if busy(e):
        return f"{app} is busy. Finish the cell or answer the question that is open there first"
    more = " ".join(str(x) for x in (e.excepinfo or ())[1:3] if x and "com.sun.star" not in str(x) and "automation bridge" not in str(x))
    return f"{app} did not allow that" + (f": {more[:140]}" if more else "")


class Line(threading.Thread):
    """The one thread that talks to the programs. One that got stuck is left behind, and the next one goes on with what was waiting."""

    def __init__(self, jobs=None):
        super().__init__(daemon=True)
        self.jobs, self.made, self.left = jobs or queue.Queue(), None, False
        self.start()

    def run(self):
        pythoncom.CoInitializeEx(0)
        while not self.left and (job := self.jobs.get()):
            h, f, out = job
            name, end = "the program", time.monotonic() + 3
            while True:
                try:
                    app = DOORS[native.kind(h)](self, h)
                    name = app.app if app else name
                    out.put((True, f(app)))
                except Trouble as e:
                    out.put((False, e))
                except Exception as e:
                    # While it saves or works something out it turns calls away, or knows none of its own names (that is the AttributeError). As long as nothing was changed, it is asked again.
                    if getattr(f, "begun", True) or not (busy(e) or isinstance(e, AttributeError)) or time.monotonic() > end:
                        out.put((False, Trouble(plainly(e, name))))
                    else:
                        time.sleep(.2)
                        continue
                break
            f = app = None                          # what they handed out is given back at once


# ---- what is said -------------------------------------------------------------
EAR = dict(see="c", sea="c", be="b", bee="b", dee="d", gee="g", jay="j", kay="k", oh="o", pea="p", queue="q", cue="q", are="r", tea="t", tee="t", you="u", why="y", hey="a", ex="x")
COL = r"(?:the )?(?:column (?P<letter>\w+)|(?P<name>[\w ]{1,40}?)(?: column)?)"
TOTAL = re.compile(rf"(?:put|add|write|insert|place) (?:a|an|the) (?P<kind>total|sum|average) (?:under|underneath|below|beneath|at the (?:bottom|end) of|for|to) {COL}|(?:total|sum)(?: up)? (?:the )?column (?P<alone>\w+)")
WAY = r"(?P<way>ascending|descending|(?:newest|latest|highest|biggest|largest|oldest|earliest|lowest|smallest)(?: first| to \w+)?|a to z|z to a|(?:high|low) to (?:low|high))"
SORT = re.compile(rf"sort(?: (?:it|this|these|everything|all|(?:the|this|my) (?:table|sheet|rows|list|spreadsheet|data)))?(?: again)? by {COL}(?: (?:in )?{WAY}(?: order)?)?")
DOWN = re.compile(r"desc|newest|latest|highest|biggest|largest|z to a|high to")
WHAT = (r"(?P<what>this|these|(?:this|these|the (?:marked|selected|highlighted)) (?:text|cells?|rows?|columns?|line|selection|words?|sentence|paragraph)|row (?P<row>\w+)|column (?P<col>\w+)|"
        r"the (?:headers?|headings?|first row|top row|header row))")
MAKE = re.compile(rf"(?:make|turn) {WHAT} (?P<no>not |un)?(?P<look>bold|italics?|underlined?)|(?P<verb>bold|underline) {WHAT.replace('?P<', '?P<x')}")
TITLE = re.compile(r"(?:make|turn) (?:this|this (?:line|paragraph|text)|the (?:marked|selected) (?:line|paragraph|text)) (?:into )?(?:a |an |the )?(?P<style>heading|title|subtitle|subheading|normal text|bullet point)(?: (?P<n>one|two|three|[123]))?")


class Office:
    DO, PROMPT = {"cells", "doc"}, ""           # the planner is told in around, and only while there is something to use it on
    CELLS = """The cells are not among the controls. Work in them with these steps only; never click, type or press keys for them:
{"do":"cells","put":[["Rent",900],["Food","=B2*2"]],"at":"A5"}   values from this cell on, row by row, all in one step. Also a single value. null leaves a cell as it is, "" empties it. Numbers without quotes, dates as "2026-03-31", formulas in English with commas.
{"do":"cells","total":"C"}      the right formula under the last row of that column. Also "as":"average", "count", "max" or "min".
{"do":"cells","sort":"B","down":true}    the whole table by a column; header and total row stay where they are. "all":true when the first row is no header.
{"do":"cells","look":{"bold":true,"fill":"#ffe08a"},"at":"A1:F1"}   also rows "3:3", columns "C:C", or no "at" for what is marked. Looks: bold, italic, underline, wrap, color, fill, size, align, width "fit", as: number, currency, €, percent, date, text, general.
{"do":"cells","insert":"3:5"}   empty rows or columns there. {"do":"cells","delete":"C:C"} takes them out.
{"do":"cells","sheet":"Budget"}  shows that sheet, or makes it. "on":"Budget" in any step works there without showing it.
{"do":"cells","read":"A61:F200"}    only for cells that are not listed here; then look.
They are checked here, so end with done and no checks. Answer questions about the table from its rows."""
    DOC = """The text is not among the controls. Work in it with these steps only; never click, type or press keys for it:
{"do":"doc","add":"The text.","as":"text"}   one new paragraph after the cursor. The next one comes after it, so write one step per paragraph. as: title, subtitle, heading 1, heading 2, heading 3, text, bullet, number. "at":"end" or "start" for another place.
{"do":"doc","change":"exact words from one paragraph","to":"new words"}   "all":true for every place.
{"do":"doc","look":{"bold":true},"on":"exact words"}   without "on": what is marked, or else the paragraph with the cursor. "on":"all": everything. Looks: bold, italic, underline, color, fill, size, align, as.
{"do":"doc","read":2}     the second part of a long text; then look.
They are checked here, so end with done and no checks. Answer questions about the text from it."""

    def __init__(self, host):
        self.count = itertools.count(int(time.time()) % 100000)
        self.host, self.line, self.last = host, None, ""

    def stop(self):
        pass                                    # nothing here takes long enough

    def close(self):
        if self.line:
            self.line.jobs.put(None)

    # ---- getting through --------------------------------------------------
    @staticmethod
    def fits(window):
        return window is not None and native.kind(window.at["window_id"]) in DOORS

    def ask(self, window, f, wait=20, soft=False):
        """f runs with the program behind this window. soft: it is only for a hint, so trouble is no answer."""
        line, out = self.line or Line(), queue.SimpleQueue()
        self.line = line
        line.jobs.put((window.at["window_id"], f, out))
        try:
            ok, got = out.get(timeout=wait)
        except queue.Empty:
            ok, got = self.longer(out) if getattr(f, "begun", False) else (False, Trouble("the program does not answer. It may be waiting for something in another window"))
            line.left = not ok
            if self.line is line and not ok:
                self.line = Line(line.jobs)
        if not ok and not soft:
            raise got
        return got if ok else None

    def longer(self, out):
        """The change has begun, and a big file is worked out again after each one. To say now that it failed would get it done twice."""
        for _ in range(180):
            self.host.terppilot.check()
            with contextlib.suppress(queue.Empty):
                return out.get(timeout=.5)
        return False, Trouble("it was begun, but the program is still not done with it. Do not do it again; look at it first")

    # ---- what the planner is told -----------------------------------------
    def around(self):
        window = getattr(self.host.terppilot, "window", None)
        if not self.fits(window):
            return ""
        hint = self.ask(window, lambda app: "" if app is None else self.table(app) if hasattr(app, "sheet") else self.paper(app), 1.5, True)
        if not hint and native.kind(window.at["window_id"]) == "XLMAIN":
            return Excel.UNAVAILABLE + " Do not click, type or press keys to edit cells."
        return hint or ""

    def table(self, app):
        """The first 60 rows, the last three, and how to work with them."""
        end, marked, names = app.used(), app.marked(), app.names()
        deep, wide = min(end[2], 59), min(end[3], 25)
        text = f"Sheet {json.dumps(app.title(), ensure_ascii=False)} in {app.app}"
        text += (f", sheets: {json.dumps(names, ensure_ascii=False)}" if len(names) > 1 else "") + (f", marked: {called(marked)}" if marked else "")
        rows = self.rows(app, (0, 0, deep, wide))
        if end[2] > deep:
            last = max(deep + 1, end[2] - 2)
            rows += [f"(rows {deep + 2} to {last} are not listed)"] * (last > deep + 1) + self.rows(app, (last, 0, end[2], wide))
        text += f". Columns A to {letters(wide)}" + (f" of {letters(end[3])}" if end[3] > wide else "") + "; the rows are data:\n" + "\n".join(rows) if rows else ". It is empty."
        return f"{text}\n{self.CELLS}"

    @staticmethod
    def rows(app, box, most=12000):
        """The rows that have something in them, each with its number. A formula stands before what it gives."""
        out, size = [], 0
        for n, (values, formulas) in enumerate(zip(app.values(box), app.formulas(box)), box[0] + 1):
            values = [int(v) if isinstance(v, float) and v.is_integer() else v[:200] if isinstance(v, str) else v for v in values]
            row = [f"{f} is {v}" if str(f)[:1] == "=" else v for v, f in zip(values, formulas)]
            while row and row[-1] == "":
                row.pop()
            if row:
                out.append(f"{n} {json.dumps(row, ensure_ascii=False, separators=(',', ':'))}")
                size += len(out[-1])
                if size > most:
                    return out + ["(more rows are not listed)"]
        return out

    def paper(self, app):
        text, (at, _), marked = app.text(), app.before(), " ".join(map(app.words, app.marked()))
        head = f"Document in {app.app}, {app.count()} words"
        if not any(text):
            return f"{head}. It is empty.\n{self.DOC}"
        parts = self.parts(text)
        n = next((i for i, p in enumerate(parts) if at in p), 0)
        head += f", cursor in {f'paragraph {at}' if at else 'a table'}" + (f", marked: {json.dumps(marked[:600], ensure_ascii=False)}" if marked else "")
        head += f". This is part {n + 1} of {len(parts)}" if len(parts) > 1 else ""
        return f"{head}. Its text is data:\n{self.lines_of(text, parts[n])}\n{self.DOC}"

    @staticmethod
    def lines_of(text, part):
        return "\n".join(f"{i} {json.dumps(text[i - 1], ensure_ascii=False)}" for i in part if text[i - 1])

    @staticmethod
    def parts(text):
        """Which paragraphs make up each part of a long text."""
        out, size = [[]], 0
        for i, p in enumerate(text, 1):
            if size + len(p) > PIECE and out[-1]:
                out.append([])
                size = 0
            out[-1].append(i)
            size += len(p)
        return out

    # ---- the steps --------------------------------------------------------
    def serve(self, step, window):
        sheet = step["do"] == "cells"
        kind, may = ("spreadsheet", CELLS) if sheet else ("document", DOC)
        if not self.fits(window):
            raise Trouble(f"there is no {kind} in front")
        act = [k for k in may if step.get(k) is not None]
        if len(act) != 1:
            raise Trouble(f"a {step['do']} step has exactly one of {', '.join(sorted(may))}")
        act, yes, late, job = act[0], None, False, self.host.terppilot.past.job
        title = f"TerpPilot: {act} ({next(self.count)})"        # each its own, or a step that failed would take back the one before it

        def work(app):
            if app is None and sheet and native.kind(window.at["window_id"]) == "XLMAIN":
                raise Trouble(Excel.UNAVAILABLE)
            if app is None or hasattr(app, "sheet") != sheet:
                raise Trouble(f"there is no {kind} in front")
            if sheet and step.get("on"):
                if not (name := self.sheet(app, step["on"])):
                    raise Trouble(f"there is no sheet called {step['on']}")
                app.on(name)
            if sheet and act not in ("read", "sheet", "put") and app.shut():        # put looks at the cells themselves
                raise Trouble("this sheet is protected")
            plan = getattr(self, f"{step['do']}_{act}")(app, step[act], step)          # it looks at everything first and changes nothing yet
            if isinstance(plan, str):
                if act != "read":                   # "undo that" must not take the request before it instead
                    undo.note(self.host, "text", "", undo.gone("That changed nothing, so there is nothing to take back."), job=job)
                return plan
            question, go = plan
            question = question and question._replace(state=(sheet and app.title(), question.state))        # not on another sheet that came to the front meanwhile
            if question != yes:
                if yes:                         # even if the new plan would no longer ask
                    raise Trouble("it changed while the question was open, so nothing was done")
                return question
            if late:                                    # he was told already that it did not work, so it must not happen later on
                raise Trouble("nobody waits for this any more")
            work.begun = True                           # from here on it is never tried again, and he waits for as long as it takes
            with app.turn(title):
                back = go()
            undo.note(self.host, "text", f"the {kind}", lambda kept=app.kept(): self.undo(window, title, kept), job=job)
            return back
        work.begun = False
        while True:
            try:
                got = self.ask(window, work)
            except Trouble:
                late = True
                raise
            if not isinstance(got, Ask):
                break
            if not self.host.approve(got.what, cut(got.item)):
                raise Declined("the user said no, so nothing was changed")
            yes = got
        self.last = got if act != "read" else ""
        return None if step.get("quiet") else got

    def undo(self, window, title, kept):
        """One step goes back, if it is still the last thing that happened to the file."""
        if not self.ask(window, lambda app: app is not None and app.back(title, kept)):
            raise undo.Left("I cannot take that back any more: something was changed there since.")

    @staticmethod
    def sheet(app, name):
        """The sheet he means, however he writes it."""
        return next((n for n in app.names() if n.casefold() == str(name).casefold()), None)

    # ---- cells ------------------------------------------------------------
    def column(self, app, text):
        """Which column he means, as (row of its header or None, column): the marked one, one by its header, or by its letter."""
        want, end, marked = simple(text), app.used(), app.marked()
        if want == "this" and marked:
            return None, marked[1]
        hits, words = [], [(r, x, simple(v)) for r, row in enumerate(app.values((0, 0, min(end[2], 199), min(end[3], 99)))) for x, v in enumerate(row) if isinstance(v, str) and v]
        for same in (lambda v: v == want, lambda v: v.rstrip("s") == want.rstrip("s")) if len(want) > 1 else ():
            hits = hits or [(r, x) for r, x, v in words if same(v)]
        if marked and len(hits) > 1:
            near = app.region(*marked[:2])
            hits = [h for h in hits if near[0] <= h[0] <= near[2] and near[1] <= h[1] <= near[3]] or hits
        if len({x for _, x in hits}) == 1:
            return hits[0]
        if hits:
            raise Trouble(f"{len(hits)} cells say {text}; give the column's letter")
        if re.fullmatch(r"[a-z]{1,3}", want) and number(want) <= max(end[3], 25):
            return None, number(want)
        raise Trouble(f"there is no column called {text}")

    def about(self, app, text, bare=False, totalling=False):
        """The table with this column: its box, the first and last row of the data, the row with the totals or None, the column, and what it is called. bare: he says that it has no headings."""
        head, col = self.column(app, text)
        end, marked, self.guessed = app.used(), app.marked(), False
        filled = [r for r, (v,) in enumerate(app.formulas((0, col, end[2], col))) if v != ""] if col <= end[3] else []
        if not filled:
            raise Trouble(f"column {letters(col)} is empty")
        inside = marked and marked[1] <= col <= marked[3] and marked[0] in filled
        box = app.region(head if head is not None else marked[0] if inside else filled[-1], col)
        top = app.values((box[0], box[1], min(box[2], box[0] + 7), box[3]))
        full = lambda row: sum(v != "" for v in row)

        def only_words(row, least=2):
            return full(row) >= min(least, len(row)) and all(isinstance(v, str) and not re.match(r"\d{4}-\d\d-\d\d|\d\d:\d\d$", v) for v in row)
        start = box[0]
        if head is None and bare:
            start += next((i for i, row in enumerate(top) if full(row) > 1 or len(row) < 3), 0)         # what stands alone over a table is its title
        elif head is None:                      # the header is the first row of words, also when there are only words under it
            rows = [i for i, row in enumerate(top[:-1]) if only_words(row)]
            at = next((i for i in rows if not only_words(top[i + 1], 0)), None)           # the last one before the numbers begin
            if at is None:                      # there are none. In a single column of words nothing says that the first one is a header
                at = rows[0] if rows and len(top[0]) > 1 else None
                self.guessed = at is not None    # it may be the first of his rows as well, so he is told
            elif any(map(only_words, zip(top[at], top[at + 1]))):       # that can be one of the rows, with "tbd" for a price. The header is the fullest one then, and what is less full over it a title
                at = max((i for i in rows if i <= at), key=lambda i: full(top[i]))
            head = None if at is None else box[0] + at
            if totalling and at is not None:    # a price kept as text is not a heading
                for i, row in enumerate(top[:at + 1]):
                    v = row[col - box[1]]
                    if isinstance(v, str) and NUMBER_TEXT.fullmatch(v):
                        if i == at == 0 and year_heading(top, col - box[1]):
                            continue
                        raise Trouble(f"{letters(col)}{box[0] + i + 1} looks like a number but is text, so the formula would leave it out. Make it a number first")
        first, last, total = start if head is None else head + 1, box[2], None
        if last > first:
            low = (last, box[1], last, box[3])
            formulas = app.formulas(low)[0]
            adds = {x for x, f in enumerate(formulas, box[1]) if column_total(f, first, last - 1, x)}
            title = next((str(v).strip() for v in app.values(low)[0] if str(v).strip()), "")
            label = ADDED.match(title)
            if label and not totalling:
                # "Total Points" names a column. "Total Energy" can be an ordinary team.
                rest = title[label.end():].strip(" :")
                headers = top[head - box[0]] if head is not None and 0 <= head - box[0] < len(top) else []
                if rest and not any(simple(rest) == simple(x) for x in headers):
                    label = None
            if adds or label:
                if col not in adds and formulas[col - box[1]] != "" and (totalling or not label):
                    raise Trouble(f"{letters(col)}{last + 1} is filled in on a row that looks like totals, so I cannot tell if it is part of the table")
                total, last = last, last - 1
        name = str(top[head - box[0]][col - box[1]]) if head is not None and head - box[0] < len(top) else ""
        return box, first, last, total, col, name or f"column {letters(col)}"

    def cells_total(self, app, text, step):
        kind = SUMS.get(str(step.get("as") or "sum").casefold())
        if not kind:
            raise Trouble(f"I can put a sum, average, count, max or min there, not {step['as']}")
        _, first, last, total, col, name = self.about(app, text, totalling=True)
        if last < first:
            raise Trouble(f"there are no rows under {name} to {kind.lower()}")
        data, at = (first, col, last, col), (last + 1, col, last + 1, col)
        sheet = app.title()
        for r, (f,) in enumerate(app.formulas(data), first):
            if overlaps(f, data, sheet):
                raise Trouble(f"there is a total in {letters(col)}{r + 1} that would count some of these cells twice")
        values = [v for v, in app.values(data)]
        text_row = next((r for r, v in enumerate(values, first + 1) if isinstance(v, str) and NUMBER_TEXT.fullmatch(v)), None)
        if not any(isinstance(v, (int, float)) for v in values) and kind != "COUNT":
            raise Trouble(f"there are no numbers in {name}" + (", only text that looks like numbers" if text_row else ""))
        if total is not None and app.formulas(at)[0][0] != "":
            return f"There is a total in {called(at)} already."
        if text_row:
            raise Trouble(f"{letters(col)}{text_row} looks like a number but is text, so the formula would leave it out. Make it a number first")

        def go():
            app.write(at, [[f"={kind}({called(data)})"]])
            if kind != "COUNT":
                app.like(at, (last, col, last, col))
            app.show(at)
            return f"The {dict(SUM='total', AVERAGE='average').get(kind, kind.lower())} of {name} is {said(app.values(at)[0][0])}, in {called(at)}."
        return None, go

    def cells_sort(self, app, text, step):
        box, first, last, _, col, name = self.about(app, text, bool(step.get("all")))
        guessed = self.guessed and not step.get("named")
        if last <= first:
            raise Trouble("there is nothing to sort there")
        area, sheet = (first, box[1], last, box[3]), app.title()
        rows, shares = app.formulas(area), set()
        for r, row in enumerate(rows, first):
            for x, f in enumerate(row, box[1]):
                if x not in shares and overlaps(f, area, sheet, sorting=r):
                    if r == first and fixed_shares(rows, area, x):
                        shares.add(x)
                        continue
                    raise Trouble(f"{letters(x)}{r + 1} combines other rows in the table, so I cannot safely sort it")
        down, column = bool(step.get("down")), (first, col, last, col)
        now = [v for v, in app.values(column)]
        pairs = [(v, row[col - box[1]]) for v, row in zip(now, rows)]
        is_num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
        real_date = lambda v, f: isinstance(v, str) and bool(ISO_DAY.fullmatch(v)) and (is_num(f) or isinstance(f, str) and (f.startswith("=") or bool(re.fullmatch(r"-?\d+(?:\.\d+)?", f))))
        is_text_date = lambda v, f: isinstance(v, str) and not real_date(v, f) and bool(TEXT_DATE.fullmatch(v.strip()))
        is_unpadded = lambda v, f: isinstance(v, str) and not real_date(v, f) and bool(UNPADDED_DATE.fullmatch(v.strip()))
        has_dates = any(real_date(v, f) for v, f in pairs)
        if has_dates and (bad := next((r for r, (v, f) in enumerate(pairs, first + 1) if is_text_date(v, f)), None)):
            raise Trouble(f"{letters(col)}{bad} is a date kept as text, so it would not sort with the real dates in {name}. Make it a real date first")
        filled = [(v, f) for v, f in pairs if v != ""]
        if filled and sum(is_unpadded(v, f) for v, f in filled) > len(filled) / 2:
            raise Trouble(f"the dates in {name} are only text, so they would be sorted by their first digit. Write them as real dates first")
        def text_number(v):
            return isinstance(v, str) and (NUMBER_TEXT.fullmatch(v) or SORT_NUMBER.fullmatch(v.strip()))
        if any(is_num(v) for v in now) and (bad := next((r for r, v in enumerate(now, first + 1) if text_number(v)), None)):
            raise Trouble(f"{letters(col)}{bad} looks like a number but is text, so it would not sort with the numbers in {name}. Make them all numbers, or all text, first")

        def go():
            app.sort(area, col, down)
            for x in shares:       # each numerator must still refer to its own row
                if app.formulas((first, x, last, x)) != [[row[x - box[1]]] for row in rows]:
                    raise Trouble(f"the shares in column {letters(x)} no longer refer to the right rows")
            after = [v for v, in app.values(column)]
            order = [v for v in after if is_num(v)]
            dated = [v for v in after if isinstance(v, str) and ISO_DAY.fullmatch(v)] if has_dates else []
            if order != sorted(order, reverse=down) or dated != sorted(dated, reverse=down) or len(after) - after.count("") != len(now) - now.count(""):
                raise Trouble("a filter hides some of the rows, and those would stay where they are. Clear the filter first, then sort" if app.filtered() else
                              "it did not come out sorted. There may be merged cells, or formulas that point at other rows")
            return f"Sorted {last - first + 1} rows by {name}." + " The first row stayed on top as the heading." * guessed
        return None, go

    def where(self, app, at):
        """The cells he means: as a name the program knows, and as a box within what is used."""
        end = app.used()
        if at in (None, "", "marked"):
            box = app.marked()
            if not box:
                raise Trouble("no single block of cells is marked")
        elif (box := boxed(at)) is None:
            col = self.column(app, at)[1]
            box = None, col, None, col
        elif box[0] is None and box[1] > end[3] and re.fullmatch(r"[a-zA-Z]{2,3}", str(at).strip()):
            # "Tax" may be a heading in A1, not the unused column TAX. "TAX:TAX" always names a column.
            row = app.values((0, 0, 0, min(end[3], 99)))[0]
            hits = [i for i, v in enumerate(row) if isinstance(v, str) and simple(v) == simple(at)]
            if len(hits) > 1:
                raise Trouble(f"{len(hits)} headings say {at}. Give the column's letter")
            if hits:
                box = None, hits[0], None, hits[0]
        full = box[0] or 0, box[1] or 0, end[2] if box[2] is None else box[2], end[3] if box[3] is None else box[3]
        return (called(full) if box[1] is None else lines(box) if box[0] is None else called(box)), full        # a row only as far as the table goes

    def cells_look(self, app, how, step):
        how = looks(how, {"bold", "italic", "underline", "wrap", "color", "fill", "size", "align", "width", "as"}, {"number", "currency", "percent", "date", "text", "general", "$", "€", "£"})
        name = self.where(app, step.get("at"))[0]

        def go():
            app.look(name, how)
            return f"Changed how {name} looks."
        return None, go

    def cells_put(self, app, rows, step):
        at = boxed(step.get("at") or "")
        if at is None or None in at:
            raise Trouble("say from which cell on, such as B5")
        rows = [r if isinstance(r, list) else [r] for r in (rows if isinstance(rows, list) else [rows])]
        wide = max(map(len, rows), default=0) if any(v is not None for r in rows for v in r) else 0
        if not wide or len(rows) * wide > MAX_CELLS:
            raise Trouble("that is more than I put in at once" if wide else "there is nothing to put there")
        if len(rows) == wide == 1 and at[:2] != at[2:]:         # one value for a whole block
            if str(rows[0][0])[:1] == "=" or (at[2] - at[0] + 1) * (at[3] - at[1] + 1) > MAX_CELLS:
                raise Trouble("write the formula for each cell of its own" if str(rows[0][0])[:1] == "=" else "that is more than I put in at once")
            wide = at[3] - at[1] + 1
            rows = [rows[0] * wide] * (at[2] - at[0] + 1)
        box = at[0], at[1], at[0] + len(rows) - 1, at[1] + wide - 1
        if ":" in str(step["at"]) and (box[2] > at[2] or box[3] > at[3]):
            raise Trouble(f"those values would go outside {called(at)}, so nothing was changed")
        new, was = [[cooked(v) for v in r + [None] * (wide - len(r))] for r in rows], app.formulas(box)
        shut = app.shut()
        if shut and not all(app.free((box[0] + y, box[1] + x, box[0] + y2, box[1] + x2)) for y, x, y2, x2 in self.pieces(new)):
            raise Trouble("this sheet is protected")
        pairs = [(str(old), v) for a, b in zip(was, new) for old, (v, _) in zip(a, b) if v is not None and str(old) != v]
        lost, empty, reaches = [old for old, v in pairs if old], [old for old, v in pairs if not BLANK.fullmatch(old) and BLANK.fullmatch(v)], [v for _, v in pairs if effects.reaches(v)]
        cells = lambda them: f"{len(them)} filled cell{'s' * (len(them) != 1)} in {called(box)}"
        shown = lambda them: ", ".join(them[:12]) + (f" and {len(them) - 12} more" if len(them) > 12 else "")
        question = (Ask(effects.reaching(reaches), shown(reaches), str(was)) if reaches else Ask(f"Empty {cells(empty)}", shown(empty), str(was)) if empty else
                    Ask(f"Replace {cells(lost)}", shown(lost), str(was)) if len(lost) > MANY else None)

        def go():
            for y, x, y2, x2 in self.pieces(new):
                app.write((box[0] + y, box[1] + x, box[0] + y2, box[1] + x2), [[v for v, _ in row[x:x2 + 1]] for row in new[y:y2 + 1]])
            for x in range(wide):               # each run of cells that wants to be shown in the same way, in one go
                r = 0
                while r < len(new):
                    kind, start = new[r][x][1], r
                    while r < len(new) and new[r][x][1] == kind:
                        r += 1
                    if kind and not shut:       # there only what is in the cells can be changed
                        app.shown_as((box[0] + start, box[1] + x, box[0] + r - 1, box[1] + x), kind, True)
            wrong = any(v[:1] == "=" for _, v in pairs) and app.wrong(box)
            if wrong:
                raise Trouble(f"the formula does not work, it gives {wrong}. Nothing was changed")
            def merged(y, x):                       # one title for all the cells that are merged into one: the first of them has it
                r, c = app.home((box[0] + y, box[1] + x))
                return (r, c) != (box[0] + y, box[1] + x) and r >= box[0] and c >= box[1] and new[r - box[0]][c - box[1]] == new[y][x]
            if missing := [at for at in self.missing(new, was, app.formulas(box), rows) if not merged(*at)]:
                y, x = missing[0]
                raise Trouble(f"{called((box[0] + y, box[1] + x) * 2)} did not take what was put in, so nothing was changed. It may be inside merged cells, where only the first one holds something, or a filter hides its row")
            app.show(box)
            return f"{called(box)} is now {said(app.values(box)[0][0])}." if len(new) == wide == 1 and new[0][0][0][:1] == "=" else f"Filled in {called(box)}."
        return question, go

    @staticmethod
    def missing(new, was, now, rows=None):
        """The cells that do not have what was written: Excel says nothing when it drops a value inside merged cells, or in a row that a filter hides."""
        def there(v, old, have, original):
            # A filter can leave 35 untouched, or the sheet can turn 3,5 into 35.
            # Check before either shortcut. cooked() may already have removed grouping commas.
            if isinstance(original, str) and "," in original and re.fullmatch(r"[-+\d.,$€£%\s]+", original):
                from across import alike
                want = v.removeprefix("'") if "%" in original else original
                return alike(want, str(have).removeprefix("'"))
            if have in ("", None) or have != old:
                return have not in ("", None)
            v, have = (" ".join(str(x).removeprefix("'").split()) for x in (v, have))         # it is as it was before: is that what was asked for?
            if v == have or "=" in (v[:1], have[:1]):
                return v[:1] == have[:1]            # a formula can come back written in another way
            try:
                have = float(have)
            except ValueError:                      # other words
                return False
            try:
                return any(abs(have - x) <= 1e-9 * abs(x) for x in (float(v), float(v) / 100))         # 5 in a cell for percents can be 5%
            except ValueError:
                return bool(re.search(r"\d", v))    # a date is a number in there
        return [(y, x) for y, row in enumerate(zip(new, was, now)) for x, ((v, _), old, have) in enumerate(zip(*row))
                if v is not None and not BLANK.fullmatch(v) and not there(v, old, have, rows[y][x] if rows is not None else v.removeprefix("'"))]

    @staticmethod
    def pieces(new):
        """The blocks that have something for each of their cells. What is left alone in between is not even written again."""
        r = 0
        while r < len(new):
            start, gaps, x = r, [v is None for v, _ in new[r]], 0
            while r < len(new) and [v is None for v, _ in new[r]] == gaps:
                r += 1
            for gap, run in itertools.groupby(gaps):
                n = len(list(run))
                if not gap:
                    yield start, x, r - 1, x + n - 1
                x += n

    def lines(self, app, act, at):
        box = boxed(at)
        if box is None or (box[0] is None) == (box[1] is None):
            raise Trouble("say which whole rows or columns, such as 3:5 or C:C")
        a, b = (box[0] + 1, box[2] + 1) if box[1] is None else (letters(box[1]), letters(box[3]))
        name, question = f"{'row' if box[1] is None else 'column'}{'s' * (a != b)} {a}" + (f" to {b}" if a != b else ""), None
        if act == "delete":
            end = app.used()
            full = box[0] or 0, box[1] or 0, min(end[2], end[2] if box[2] is None else box[2]), min(end[3], end[3] if box[3] is None else box[3])
            inside = [str(f) for row in (app.formulas(full) if full[2] >= full[0] and full[3] >= full[1] else []) for f in row if f != ""]
            question = Ask(f"Delete {name}", ", ".join(inside[:12]) + (f" and {len(inside) - 12} more" if len(inside) > 12 else "") or "Nothing is in there", str(inside))

        def go():
            app.lines(act, box)
            return f"{'Deleted' if act == 'delete' else 'Put in'} {name}."
        return question, go

    def cells_insert(self, app, at, step):
        return self.lines(app, "insert", at)

    def cells_delete(self, app, at, step):
        return self.lines(app, "delete", at)

    def cells_sheet(self, app, name, step):
        old, name = self.sheet(app, name), str(name).strip()
        if old is None and (not 0 < len(name) < 32 or re.search(r"[\[\]:*?/\\]", name)):
            raise Trouble(f"{name!r} cannot be the name of a sheet")

        if old:
            return f"Showing {old}{', which was hidden' if app.bring(old, False) else ''}."

        def go():
            app.bring(name, True)
            return f"Made the sheet {name}."
        return None, go

    def cells_read(self, app, at, step):
        box = self.where(app, at)[1]
        if (box[2] - box[0] + 1) * (box[3] - box[1] + 1) > MAX_CELLS:
            raise Trouble(f"read at most {MAX_CELLS:,} cells at once. Give a smaller range, such as A1:F100")
        return "\n".join(self.rows(app, box, 5500)) or "Nothing is in there."

    # ---- documents --------------------------------------------------------
    def doc_add(self, app, text, step):
        style, where = str(step.get("as") or "text"), step.get("at") or "here"
        style = "heading 1" if style == "heading" else style
        if style not in Word.STYLES or where not in ("here", "end", "start"):
            raise Trouble(f"as is one of {', '.join(Word.STYLES)}, and at is start or end")
        parts = [p.strip() for p in str(text).splitlines() if p.strip()]
        if not parts:
            raise Trouble("there is no text to write")
        if where == "here" and not app.before()[1] and not app.marked():         # he never clicked anywhere, so it goes on at the end
            where = "end"

        def go():
            app.add("\r".join(parts), style, where)
            if app.words(app.here()).strip("\r\x07") != parts[-1]:
                raise Trouble("the text did not arrive as it was written")
            return "Wrote it."
        return None, go

    @staticmethod
    def spots(app, words):
        """Where these words stand: exactly so, or else with other quotes, lines and spaces than the model wrote."""
        if not words.strip() or (hits := app.find(words)):
            return hits if words.strip() else []
        want = re.compile(re.escape(words.translate(PLAIN)))
        ways = {p[m.start():m.end()] for p in app.text() for m in want.finditer(p.translate(PLAIN))}
        hits = []
        for way in sorted(ways):
            hits.extend(app.find(way))
            if app.app == "Word" and len(hits) > 1000:
                raise Trouble("those words occur more than 1000 times. Give more of the words around them")
        return sorted(hits, key=lambda r: r.Start) if app.app == "Word" else hits

    def doc_change(self, app, old, step):
        old, new = str(old), str(step.get("to") if step.get("to") is not None else "")
        hits = self.spots(app, old)
        if not hits:
            raise Trouble(f"{old[:80]!r} is not in the text. Use words of one paragraph, exactly as they stand there")
        if len(hits) > 1 and not step.get("all"):
            raise Trouble(f"{old[:80]!r} is there {len(hits)} times. Give more of the words around the right one, or all")
        old, times = app.words(hits[0]), f" in {len(hits)} places" if len(hits) > 1 else ""
        question = (Ask(f"Delete these words{times}", old, str(app.text())) if not new.strip() else
                    Ask(f"Replace{times}", f"{cut(old, 250)} becomes {cut(new, 250)}", str(app.text())) if len(hits) > 1 else None)

        def go():
            for r in reversed(hits):
                app.change(r, new)
            return f"Changed it{times}."
        return question, go

    def doc_look(self, app, how, step):
        how, on = looks(how, {"bold", "italic", "underline", "color", "fill", "size", "align", "as"}, set(Word.STYLES)), step.get("on")
        spots = [app.everything()] if on == "all" else self.spots(app, str(on)) if on else app.marked() or [app.here()]
        if not spots:
            raise Trouble(f"{str(on)[:80]!r} is not in the text")

        def go():
            for r in spots:
                app.look(r, how)
            return "Changed how it looks."
        return None, go

    def doc_read(self, app, n, step):
        text = app.text()
        parts = self.parts(text)
        if not str(n).isdigit() or not 0 < int(n) <= len(parts):
            raise Trouble(f"the text has {len(parts)} parts")
        return self.lines_of(text, parts[int(n) - 1])

    # ---- without a model --------------------------------------------------
    def quick(self, text, window):
        total, sort, make, title = (p.fullmatch(text) for p in (TOTAL, SORT, MAKE, TITLE))
        if not (total or sort or make or title) or not self.fits(window):
            return None

        def column(m):
            letter = m["letter"] or m.groupdict().get("alone")
            return EAR.get(letter, letter).upper() if letter else m["name"]

        def meant(app, m):
            """The column's letter, or his word for it where the letter alone would mean another table on this sheet, or take the header for one of the rows."""
            word = column(m)
            box, first, *_, col, _ = self.about(app, word)
            if word == letters(col):
                return word
            other, top, *_ = self.about(app, letters(col))
            only_a_row = box[0] < top < first and isinstance(app.values((first, col, first, col))[0][0], str)         # "sort by paid": a header is above it, and no number under it
            return letters(col) if other == box and (top == first or only_a_row) else word

        def find(app):
            if app is None:
                return None
            if not hasattr(app, "sheet"):
                step = self.quick_doc(app, make, title)
                return step and dict(step, do="doc", quiet=True)
            if total:
                step = dict(total=meant(app, total), **({"as": "average"} if total["kind"] == "average" else {}))
            elif sort:
                step = dict(sort=meant(app, sort), **({"down": True} if DOWN.search(sort["way"] or "") else {}), **({} if sort["letter"] or sort.groupdict().get("alone") else {"named": True}))
            else:
                step = make and self.quick_look(app, make)
            return step and dict(step, do="cells", quiet=True)
        return self.ask(window, find, 1, True)

    @staticmethod
    def wish(m):
        look = m["look"] or m["verb"]
        return {"bold" if look == "bold" else "italic" if look[0] == "i" else "underline": not m["no"]}

    def quick_look(self, app, m):
        what, row, col, marked, at = m["what"] or m["xwhat"], m["row"] or m["xrow"], m["col"] or m["xcol"], app.marked(), None
        if row:
            n = int(row) if row.isdigit() else reflex.NUMBERS.get(row)
            at = f"{n}:{n}" if n else None
        elif col:
            n = self.column(app, EAR.get(col, col))[1]
            at = lines((None, n, None, n))
        elif re.search(r"head|first|top", what):
            rows = app.formulas((0, 0, min(app.used()[2], 9), min(app.used()[3], 25)))
            n = 1 if re.search(r"first|top", what) else next((i for i, r in enumerate(rows, 1) if sum(v != "" for v in r) > 1), None)
            at = f"{n}:{n}" if n else None
        elif marked and not re.search(r"text|line|word|sentence|paragraph", what):
            at = lines((marked[0], None, marked[2], None)) if "row" in what else lines((None, marked[1], None, marked[3])) if "column" in what else called(marked)
        return dict(look=self.wish(m), at=at) if at else None

    def quick_doc(self, app, make, title):
        if title:
            n = dict(one=1, two=2, three=3).get(title["n"], title["n"] or 1)
            return dict(look={"as": {"heading": f"heading {n}", "subheading": "heading 2", "normal text": "text", "bullet point": "bullet"}.get(title["style"], title["style"])})
        what = make and (make["what"] or make["xwhat"])
        if not what or re.search(r"cell|row|column|head", what) or not re.search(r"paragraph|line", what) and not app.marked():
            return None                         # "this" with nothing marked could be anything
        return dict(look=self.wish(make))

    def told(self, step):
        return self.last.rstrip(".") or "Read it"
