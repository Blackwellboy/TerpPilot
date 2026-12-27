"""A stand-in for Excel or Word: windows with their class names that hand out their insides the way those do, from a process of its own.

    python lab/office_stand.py excel|word

It holds one small sheet or text in memory and knows only what office.py asks for, as Microsoft documents it: Range.Formula and Value, CurrentRegion, Sort,
Insert, fonts; Word's Range, Find, UndoRecord and Undo. That office.py works with it says that the way there works and what is asked is coherent, not that
every version of Office does the same.
"""
import ctypes as c, datetime as dt, re, sys
from ctypes import wintypes as w
import pythoncom, winerror
import win32com.server.util
from win32com.server.exception import COMException
from win32com.server.policy import DynamicPolicy

GET, METHOD, PUT = pythoncom.DISPATCH_PROPERTYGET, pythoncom.DISPATCH_METHOD, pythoncom.DISPATCH_PROPERTYPUT
class State: busy = False


class Policy(DynamicPolicy):
    """Names are looked up on the object itself, and its answers are wrapped again."""
    def _getdispid_(self, name, flags):
        try: return super()._getdispid_(name, flags)
        except KeyError: raise COMException(scode=winerror.DISP_E_UNKNOWNNAME)


class Thing:
    _public_methods_ = ["_dynamic_"]
    def _dynamic_(self, name, lcid, flags, args):
        args = [a._obj_ if hasattr(a, "_obj_") else a for a in args]
        if State.busy: raise COMException("no", scode=-2146777998)
        if name == "_value_" or name == 0: got, call = self.Item, True
        elif flags & (PUT | pythoncom.DISPATCH_PROPERTYPUTREF): return setattr(self, name, args[0])
        elif not hasattr(self, name): raise COMException(name, scode=winerror.DISP_E_MEMBERNOTFOUND)
        else: got = getattr(self, name); call = callable(got)
        if call and not flags & METHOD: raise COMException(scode=winerror.DISP_E_MEMBERNOTFOUND)          # a method is not a property
        out = wrap(got(*map(unwrap, args)) if call else got)
        return (out,) if isinstance(out, tuple) else out        # pywin32 takes a bare tuple for the answer and what follows it


def wrap(v):
    if not isinstance(v, Thing): return v
    if not hasattr(v, "_com_"): v._com_ = win32com.server.util.wrap(v, usePolicy=Policy)
    return v._com_
def unwrap(v): return win32com.server.util.unwrap(v) if type(v).__name__ == "PyIDispatch" else v
def bag(**k): t = Thing(); t.__dict__.update(k); return t


# ---- Excel --------------------------------------------------------------------
def col(s): n = 0; [n := 26 * n + ord(x) - 64 for x in s]; return n
REF = re.compile(r"(?:('[^']+'|\w+)!)?\$?([A-Z]{1,3})\$?(\d+)(?::\$?([A-Z]{1,3})\$?(\d+))?(?!\()")


class Sheet(Thing):
    ProtectContents, FilterMode, Visible = False, False, -1
    ThemeError = None                         # in-memory controls for Excel's non-theme colour errors
    def __init__(self, book, name): self.book, self.Name, self.raw, self.looks, self.Sort = book, name, {}, {}, Sort(self)
    def Range(self, at):
        a = re.fullmatch(r"([A-Z]*)(\d*)(?::([A-Z]*)(\d*))?", at); x, y, x2, y2 = a.groups()
        x2, y2 = (x2, y2) if ":" in at else (x, y)
        return Cells(self, int(y or 1), col(x) if x else 1, int(y2 or 1048576), col(x2) if x2 else 16384)
    def Activate(self): self.book.ActiveSheet = self
    @property
    def UsedRange(self): ks = list(self.raw) or [(1, 1)]; return Cells(self, min(k[0] for k in ks), min(k[1] for k in ks), max(k[0] for k in ks), max(k[1] for k in ks))
    def value(self, k):
        v = self.raw.get(k)
        if not (isinstance(v, str) and v[:1] == "="): return v[1:] if isinstance(v, str) and v[:1] == "'" else v
        def one(m):
            s = self.book.sheet(m[1].strip("'")) if m[1] else self
            a, b = (int(m[3]), col(m[2])), (int(m[5] or m[3]), col(m[4] or m[2]))
            vs = [s.value((r, x)) for r in range(a[0], b[0] + 1) for x in range(a[1], b[1] + 1)]
            return repr(vs) if m[4] else repr(vs[0] if vs[0] is not None else 0)
        text = re.sub(r'"[^"]*"|' + REF.pattern, lambda m: m[0] if m[0][0] == '"' else one(m), v[1:])
        nums = lambda *a: [x for y in a for x in (y if isinstance(y, list) else [y]) if isinstance(x, (int, float))]
        def subtotal(kind, values):
            if kind != 9: raise ValueError(kind)
            return float(sum(nums(values)))
        try: return eval(text, {"__builtins__": {}}, dict(SUM=lambda *a: float(sum(nums(*a))), SUBTOTAL=subtotal, COUNT=lambda *a: float(len(nums(*a))), IF=lambda q, a, b: a if q else b))
        except ZeroDivisionError: return -2146826281
        except Exception: return -2146826259
    def shift(self, first, n, rows):
        """n rows or columns come in (or go, below 0) at first, and the formulas follow."""
        i = 0 if rows else 1
        def key(k): return k if k[i] < first else None if n < 0 and k[i] < first - n else tuple(v + n * (j == i) for j, v in enumerate(k))
        def ref(m):
            if m[1] or not rows: return m[0]
            a, b = int(m[3]), int(m[5] or m[3]); a2 = a + n * (a >= first) if n > 0 else max(first, a + n) if a >= first else a; b2 = b + n * (b >= first)
            return f"{m[2]}{a2}" + (f":{m[4]}{b2}" if m[4] else "")
        self.raw = {key(k): REF.sub(ref, v) if isinstance(v, str) and v[:1] == "=" else v for k, v in self.raw.items() if key(k)}
        self.looks = {key(k): v for k, v in self.looks.items() if key(k)}


class Look(Thing):
    """Font and Interior: one value for all cells, or nothing where they differ."""
    def __init__(self, cells, part): self.__dict__.update(cells=cells, part=part)
    def __getattr__(self, k):
        defaults = dict(Bold=False, Italic=False, Underline=-4142, Color=0, Size=11.0, ColorIndex=-4105 if self.part == "Font" else -4142, ThemeColor=0, TintAndShade=0.)
        if self.part == "Fill":
            defaults.update(Pattern=-4142, PatternColor=0, PatternColorIndex=-4105, PatternThemeColor=0, PatternTintAndShade=0.)
        if k not in defaults: raise AttributeError(k)
        value = self.cells.one(self.part + k, defaults[k])
        if k in ("ThemeColor", "PatternThemeColor") and not value and self.cells.s.ThemeError:
            raise pythoncom.com_error(*self.cells.s.ThemeError)
        return value
    def __setattr__(self, k, v):
        if k == "_com_": self.__dict__[k] = v; return
        self.cells.all(self.part + k, v)
        if self.part == "Fill":
            if k in ("Color", "ThemeColor") and self.Pattern == -4142: self.cells.all("FillPattern", 1)
            if k == "ColorIndex" and v == -4142: self.cells.all("FillPattern", -4142)
        part = self.part
        if k.startswith("Pattern"): part, k = part + "Pattern", k[7:]
        if k in ("Color", "ThemeColor"): self.cells.all(part + "ColorIndex", 3)
        if k in ("Color", "ColorIndex"): self.cells.all(part + "ThemeColor", 0)
        if k in ("Color", "ColorIndex", "ThemeColor"): self.cells.all(part + "TintAndShade", 0.)
        if k == "ThemeColor": self.cells.all(part + "Color", self.cells.s.book.Theme.ThemeColorScheme.Colors(v).RGB)


class Cells(Thing):
    def __init__(self, s, r, x, r2, x2): self.__dict__.update(s=s, box=(r, x, r2, x2))
    Row, Column = property(lambda s: s.box[0]), property(lambda s: s.box[1])
    Rows, Columns = property(lambda s: bag(Count=s.box[2] - s.box[0] + 1)), property(lambda s: bag(Count=s.box[3] - s.box[1] + 1))
    Areas, Font, Interior = property(lambda s: bag(Count=1)), property(lambda s: Look(s, "Font")), property(lambda s: Look(s, "Fill"))
    def grid(self, f):
        r, x, r2, x2 = self.box; g = lambda k: pythoncom.Empty if (v := f(k)) is None else v; out = tuple(tuple(g((a, b)) for b in range(x, x2 + 1)) for a in range(r, r2 + 1)); return out[0][0] if r == r2 and x == x2 else out
    def keys(self): r, x, r2, x2 = self.box; return [(a, b) for a in range(r, min(r2, 6000) + 1) for b in range(x, min(x2, 40) + 1)]
    def one(self, k, usual): v = {self.s.looks.get(at, {}).get(k, usual) for at in self.keys()}; return v.pop() if len(v) == 1 else None
    def all(self, k, v): [self.s.looks.setdefault(at, {}).__setitem__(k, v) for at in self.keys()]
    def formula(self, k):
        v = self.s.raw.get(k)
        if isinstance(v, dt.datetime): return str((v - dt.datetime(1899, 12, 30)).days)
        return "" if v is None else v[1:] if isinstance(v, str) and v[:1] == "'" else f"{v:g}" if isinstance(v, float) else v          # the mark is not in the formula, as in Excel
    @property
    def Formula(self): return self.grid(self.formula)
    @property
    def Value(self): return self.grid(lambda k: v.replace(tzinfo=dt.timezone.utc) if isinstance(v := self.s.value(k), dt.datetime) else v)
    @property
    def Value2(self): return self.grid(lambda k: float((v - dt.datetime(1899, 12, 30)).days) if isinstance(v := self.s.value(k), dt.datetime) else v)
    def put(self, k, v):
        if v in (None, ""): self.s.raw.pop(k, None); return
        if isinstance(v, str) and v[0] not in "='":
            if re.fullmatch(r"\d{4}-\d\d-\d\d", v): v = dt.datetime.fromisoformat(v); self.s.looks.setdefault(k, {})["as"] = "m/d/yyyy"
            elif re.fullmatch(r"-?\d+(\.\d+)?", v): v = float(v); v = dt.datetime(1899, 12, 30) + dt.timedelta(days=v) if self.s.looks.get(k, {}).get("as") == "m/d/yyyy" else v
            elif re.match(r"\d+/\d+$|(?i:jan|feb|mar) \d", v): v = dt.datetime(2026, 3, 3)          # what Excel makes of such words
        self.s.raw[k] = v
    def _set_formula(self, v):
        r, x, r2, x2 = self.box; v = v if isinstance(v, tuple) else ((v,) * (x2 - x + 1),) * (r2 - r + 1)
        for a, row in enumerate(v): [self.put((r + a, x + b), one) for b, one in enumerate(row)]
    Formula = Formula.setter(_set_formula)
    NumberFormat = property(lambda s: s.one("as", "General"), lambda s, v: s.all("as", v)); HorizontalAlignment = property(lambda s: s.one("align", 1), lambda s, v: s.all("align", v)); WrapText = property(lambda s: s.one("wrap", False), lambda s, v: s.all("wrap", v))
    @property
    def CurrentRegion(self):
        r, x, r2, x2 = self.box
        while True:
            near = [k for k in self.s.raw if r - 1 <= k[0] <= r2 + 1 and x - 1 <= k[1] <= x2 + 1]; new = (min([r] + [k[0] for k in near]), min([x] + [k[1] for k in near]), max([r2] + [k[0] for k in near]), max([x2] + [k[1] for k in near]))
            if new == (r, x, r2, x2): return Cells(self.s, *new)
            r, x, r2, x2 = new
    @property
    def EntireColumn(self): return self
    @property
    def EntireRow(self): return bag(Hidden=False)
    def AutoFit(self): return True
    def Select(self): self.s.book.RangeSelection = self; return True
    def Insert(self): r, x, r2, x2 = self.box; rows = x2 == 16384; self.s.shift(r if rows else x, (r2 - r if rows else x2 - x) + 1, rows)
    def Delete(self): r, x, r2, x2 = self.box; rows = x2 == 16384; self.s.shift(r if rows else x, -((r2 - r if rows else x2 - x) + 1), rows)


def moved_formula(formula, delta):
    """Translate relative rows of A1 references, keeping $-fixed rows and quoted text."""
    def change(m):
        ref = m[0]
        for group in (5, 3):       # the end of a range first, so offsets stay valid
            if m[group] and m.string[m.start(group) - 1] != "$":
                row = int(m[group]) + delta
                if not 1 <= row <= 1048576:
                    return "#REF!"
                ref = ref[:m.start(group) - m.start()] + str(row) + ref[m.end(group) - m.start():]
        return ref
    return re.sub(r'"(?:[^"]|"")*"|' + REF.pattern, change, formula)


class Sort(Thing):
    Header = 0
    Translate = True
    def __init__(self, s): self.__dict__.update(s=s, by=[], where=None); self.SortFields = bag(Clear=lambda: self.by.clear(), Add=lambda key, on, order: self.by.append((key, order)) or True)
    def SetRange(self, r): self.where = r
    def Apply(self):
        (key, order), (r, x, r2, x2) = self.by[0], self.where.box; assert self.Header == 2
        rank = lambda a: (lambda v: (isinstance(v, str), v))(v.timestamp() if isinstance(v := self.s.value((a, key.box[1])), dt.datetime) else v)
        rows = sorted(range(r, r2 + 1), key=rank, reverse=order == 2); old, look = dict(self.s.raw), dict(self.s.looks)
        for new, a in enumerate(rows, r):
            for b in range(x, x2 + 1):
                for store, was in ((self.s.raw, old), (self.s.looks, look)): store.pop((new, b), None); (a, b) in was and store.__setitem__((new, b), was[a, b])
                v = old.get((a, b))
                if self.Translate and new != a and isinstance(v, str) and v.startswith("="):
                    self.s.raw[new, b] = moved_formula(v, new - a)


class Sheets(Thing):
    def __init__(self, book): self.all, self.book = [], book
    Count = property(lambda s: len(s.all))
    def Item(self, i): return self.all[i - 1] if isinstance(i, int) else self.book.sheet(i)
    def Add(self, before=None, after=None): s = Sheet(self.book, f"Sheet{len(self.all) + 1}"); self.all.append(s); return s


class Book(Thing):
    """The workbook, and also its window."""
    def __init__(self):
        palette = {i: bag(RGB=0x224400 + i) for i in range(1, 13)}
        self.Theme = bag(ThemeColorScheme=bag(Colors=palette.__getitem__))
        self.Worksheets = Sheets(self); self.Parent = self; self.ActiveSheet = Sheet(self, "Data"); self.Worksheets.all.append(self.ActiveSheet); self.RangeSelection = Cells(self.ActiveSheet, 1, 1, 1, 1); self.Application = App()
    def sheet(self, name): return next(s for s in self.Worksheets.all if s.Name.casefold() == name.casefold())
class App(Thing):
    WorksheetFunction = bag(CountA=lambda r: sum(k in r.s.raw for k in r.keys()))
    def International(self, n): return "$" if n == 25 else None
    Busy = property(lambda s: State.busy, lambda s, v: setattr(State, "busy", v))


# ---- Word ---------------------------------------------------------------------
NAMES = {-1: "Normal", -2: "Heading 1", -3: "Heading 2", -4: "Heading 3", -63: "Title", -75: "Subtitle", -49: "List Bullet", -50: "List Number"}


class Paper(Thing):
    """Document and window. Every letter has its look; the mark at the end of a paragraph has its style."""
    def __init__(self):
        self.t, self.past, self.open = [["\r", False, -1]], [], False
        self.Document = self.Application = self; self.Selection = Sel(self, 0, 0)
        self.UndoRecord = bag(StartCustomRecord=lambda name: (self.keep(), setattr(self, "open", True))[0], EndCustomRecord=lambda: setattr(self, "open", False))
    def keep(self):
        if not self.open: self.past.append([list(x) for x in self.t])
    def Undo(self, n):
        for _ in range(n):
            if not self.past: return False
            self.t = self.past.pop()
        self.Selection.SetRange(*[min(x, len(self.t) - 1) for x in (self.Selection.Start, self.Selection.End)]); return True
    def Range(self, a=0, b=None): return Part(self, a, len(self.t) if b is None else b)
    Content = property(lambda s: s.Range()); Paragraphs = property(lambda s: s.Range().Paragraphs)
    def ComputeStatistics(self, n): return len("".join(x[0] for x in self.t).split())


class Part(Thing):
    def __init__(self, doc, a, b): self.doc, self.Start, self.End = doc, a, b
    Text = property(lambda s: "".join(x[0] for x in s.doc.t[s.Start:s.End]) or None, lambda s, v: s.put(v))
    def put(self, v):
        self.doc.keep(); was = self.doc.t[self.Start][1] if self.Start < self.End else False
        self.doc.t[self.Start:self.End] = [[x, was, -1] for x in v]; self.End = self.Start + len(v)
    def InsertAfter(self, v):
        self.doc.keep(); like = self.doc.t[min(max(self.End - 1, 0), len(self.doc.t) - 1)]; at = min(self.End, len(self.doc.t) - 1) if "\r" not in v else self.End
        style = next((x[2] for x in self.doc.t[max(at - 1, 0):] if x[0] == "\r"), -1)
        self.doc.t[at:at] = [[x, like[1], style] for x in v]; self.End = at + len(v)
    def InsertParagraphAfter(self): self.InsertAfter("\r")
    def InsertParagraphBefore(self): self.doc.keep(); self.doc.t.insert(self.Start, ["\r", False, -1]); self.End += 1
    def SetRange(self, a, b): self.Start, self.End = a, b
    Paragraphs = property(lambda s: Paras(s)); ParagraphFormat = property(lambda s: bag(Reset=lambda: None, Alignment=0)); Font = property(lambda s: Face(s)); Find = property(lambda s: bag(Execute=s.execute)); Shading = property(lambda s: bag(BackgroundPatternColor=0))
    def mark(self): return next(x for x in self.doc.t[self.Start:] if x[0] == "\r")
    Style = property(lambda s: bag(NameLocal=NAMES[s.mark()[2]]))
    def execute(self, what, case, *rest):
        t = "".join(x[0] for x in self.doc.t); at = t.find(what.replace("^^", "^"), self.Start, self.End)
        if at < 0: return False
        self.SetRange(at, at + len(what.replace("^^", "^"))); return True
class Sel(Part):
    Range = property(lambda s: Part(s.doc, s.Start, s.End))
class Face(Thing):
    def __init__(self, r): self.__dict__["r"] = r
    Bold = property(lambda s: {x[1] for x in s.r.doc.t[s.r.Start:s.r.End] if x[0] != "\r"} == {True}, lambda s, v: (s.r.doc.keep(), [x.__setitem__(1, bool(v)) for x in s.r.doc.t[s.r.Start:s.r.End]])[0])
    def Reset(self): self.Bold = False
class Paras(Thing):
    def __init__(self, r): self.r = r
    def every(self):
        out, a = [], 0
        for i, x in enumerate(self.r.doc.t):
            if x[0] == "\r": out.append((a, i + 1)); a = i + 1
        return [p for p in out if p[1] > self.r.Start and p[0] < max(self.r.End, self.r.Start + 1)]
    Count = property(lambda s: len(s.every()))
    def Item(self, i): return Para(self.r.doc, *self.every()[i - 1])
class Para(Thing):
    def __init__(self, doc, a, b): self.doc, self.at = doc, (a, b)
    Range = property(lambda s: Part(s.doc, *s.at))
    Style = property(lambda s: None, lambda s, v: (s.doc.keep(), s.Range.mark().__setitem__(2, v))[0])


# ---- the windows --------------------------------------------------------------
def main(kind):
    pythoncom.CoInitialize(); u, k, acc = c.WinDLL("user32"), c.WinDLL("kernel32"), c.WinDLL("oleacc")
    top = wrap(Book() if kind == "excel" else Paper()); at = int(re.search(r"obj at 0x([0-9A-Fa-f]+)", repr(top))[1], 16)
    PROC = c.WINFUNCTYPE(c.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM); u.DefWindowProcW.argtypes, u.DefWindowProcW.restype = [w.HWND, w.UINT, w.WPARAM, w.LPARAM], c.c_ssize_t
    acc.LresultFromObject.argtypes, acc.LresultFromObject.restype = [c.c_char_p, w.WPARAM, c.c_void_p], c.c_ssize_t
    def proc(h, m, a, b):
        if m == 0x3D and b & 0xFFFFFFFF == 0xFFFFFFF0: return acc.LresultFromObject(bytes(pythoncom.IID_IDispatch), a, at)
        return u.DefWindowProcW(h, m, a, b)
    inner, plain = PROC(proc), PROC(lambda *x: u.DefWindowProcW(*x))
    class Class(c.Structure): _fields_ = [("style", w.UINT), ("proc", PROC), ("a", c.c_int), ("b", c.c_int), ("inst", w.HINSTANCE), ("icon", w.HANDLE), ("cursor", w.HANDLE), ("brush", w.HANDLE), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]
    u.CreateWindowExW.restype = w.HWND; u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [c.c_int] * 4 + [w.HWND, w.HMENU, w.HINSTANCE, c.c_void_p]
    h = None
    for name in dict(excel=("XLMAIN", "XLDESK", "EXCEL7"), word=("OpusApp", "_WwF", "_WwB", "_WwG"))[kind]:
        cls = Class(proc=inner if name in ("EXCEL7", "_WwG") else plain, name=name); assert u.RegisterClassW(c.byref(cls))
        h = u.CreateWindowExW(0, name, "Practice - " + kind, 0x50000000 if h else 0x10CF0000, 0, 0, 900, 600, h, None, None, None); assert h
    pythoncom.PumpMessages()


if __name__ == "__main__":
    main(sys.argv[1])
