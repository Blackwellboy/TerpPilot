"""Number boxes, dates, sliders and menus of normal programs, as they behave on a slow PC or on one that is not in English. The real knobs.py and roll.py on stand-ins for Windows: no window.

    python lab/knobs_test.py
"""
import sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import knobs, page, pickers, roll, tk
good = []
real = {n: getattr(knobs, n) for n in ("u", "send", "local", "own", "java", "uia", "text_of", "tops", "native", "press")}


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:600]}", flush=True)
def back(): [setattr(knobs, n, f) for n, f in real.items()]
def why(do):
    try: do(); return ""
    except ValueError as e: return str(e) or "?"
def num(x):
    try: return knobs.number(x)[0]
    except ValueError: return "no"


# A full-size Tk canvas and its wrapper have the same box. Only one receives messages.
def canvas_child():
    box = (10, 20, 410, 320)
    boxes = {1: box, 2: box, 3: box, 4: (10, 20, 110, 120), 5: box}
    system = Fake(IsWindowVisible=lambda h: h != 5,
                  IsChild=lambda parent, child: (parent.value, child.value) in ((1, 2), (1, 5)))
    with patch.object(knobs, "u", system), patch.object(knobs, "rect", boxes.get), patch.object(knobs, "children") as children:
        for order, want in (([1, 2], 2), ([2, 1], 2), ([1, 3], 1), ([3, 1, 2], 3), ([1, 2, 4], 4), ([1, 5], 1)):
            children.return_value = order
            check(f"innermost visible canvas {order}", knobs.under(9, 50, 60) == want)
        check("outside the right edge stays with the window", knobs.under(9, 410, 30) == 9)


canvas_child()

# ---- numbers
for said, want in (("1,234.5", 1234.5), ("1.234,5", 1234.5), ("1.234.567", 1234567), ("1\u202f500", 1500), ("1 500,25", 1500.25), ("1'500", 1500), ("0,500", .5), ("3,5", 3.5), ("1,500", 1500), ("1.500", 1.5), ("-5", -5), ("\u22125", -5), ("3,14159", 3.14159),
                   ("12 pt", 12), ("5.", 5), ("soon", "no"), ("1.2.3", "no"), (".", "no")):
    check(f"{said!r} is {want}", num(said) == want, num(said))
check("percent, also as a word", [knobs.number(x)[1] for x in ("50%", "50 %", "50 percent", "50 per cent", "50", "50 percentile")] == [True] * 4 + [False] * 2)


class Box:
    """A number box of a program, on a PC that writes numbers in one way. What it cannot read it puts back, as WinForms does."""
    def __init__(s, mark, text, most=5000, places=0, thousands=False): s.mark, s.value, s.most, s.places, s.thousands, s.typed, s.said = mark, 1.0, most, places, thousands, [], text
    def show(s):
        x = f"{s.value:{',' if s.thousands else ''}.{s.places}f}"
        return x if s.mark == "." else x.translate({44: ".", 46: ","})
    def call(s, what, **k): s.typed.append(k["value"]); s.said = k["value"]; return dict(ok=True, text="")
    def enter(s):
        plain = s.said.replace("," if s.mark == "." else ".", "").replace(s.mark, ".")
        try: s.value = min(s.most, float(plain))
        except ValueError: pass
        s.said = s.show()


def spin(box, value, pc=""):
    knobs.java = lambda h: None; knobs.own = lambda w, r, kind="": 7 if kind == "edit" else None; knobs.u = Fake(GetParent=lambda h: 1); knobs.local = lambda what: pc or box.mark
    knobs.uia = lambda: (Fake(ElementFromHandle=lambda h: Fake(CurrentControlType=knobs.SPINNER)), None)
    knobs.text_of = lambda h: box.said; knobs.send = lambda h, message, *a: message == 0x100 and box.enter()
    w = Fake(at=dict(window_id=1), hands=box, snapshot="s", rows={})
    try: return why(lambda: knobs.put(w, dict(role="Edit", element_index=1, label="Size"), value)), box.value
    finally: back()


for name, box, value, want in (("a German PC, 2.5 is not made 25", Box(",", "1,0", places=1), "2.5", 2.5), ("a German PC, a program that writes numbers in English", Box(".", "1.0", places=1), "2.5", 2.5),
                               ("the same from the other side", Box(".", "1", places=1), "2,5", 2.5), ("a box that shows 1.500 took fifteen hundred", Box(",", "1", thousands=True), "1500", 1500),
                               ("and written like that by a German", Box(",", "1", thousands=True), "1.500", 1500), ("1,500 is no one and a half there", Box(",", "1", places=1), "1,500", 1500),
                               ("a box that takes no %", Box(".", "1"), "50%", 50), ("as ever", Box(".", "1"), "42", 42)):
    r = spin(box, value); check(f"number box: {name}", r == ("", want), (r, box.typed))
for name, box, value, want in (("a German weight in thousandths", Box(",", "0,500", places=3), "1,250", 1.25), ("the same as a model writes it", Box(",", "0,500", places=3), "1.250", 1.25), ("and over one", Box(",", "2,125", places=3), "1,250", 1.25),
                               ("an English one", Box(".", "0.500", places=3), "1.250", 1.25), ("where a comma is for thousands", Box(".", "0.500", places=3), "1,250", 1250), ("a program in English on a German PC", Box(".", "0.500", places=3), "1.250", 1.25),
                               ("English thousands", Box(".", "1,500", thousands=True), "2,500", 2500), ("German thousands", Box(",", "1.500", thousands=True), "2.500", 2500)):
    r = spin(box, value, "," * ("German PC" in name)); check(f"number box with three places: {name}", r == ("", want), (r, box.typed))
for name, mark, was, value in (("two and a half", ".", 2, "2.5"), ("the same in German", ",", 2, "2.5"), ("another number", ".", 7, "2.5")):
    box = Box(mark, str(was)); box.value = was; r = spin(box, value); check(f"number box for whole numbers: {name} does not leave 25 in it", "now says" in r[0] and r[1] < 8, (r, box.typed))
r = spin(Box(".", "1", most=500), "900"); check("number box: more than it takes is still said", "500" in r[0], r); r = spin(Box(".", "1"), "many"); check("number box: a word it does not know: what it shows now is said", "now says" in r[0], r)


# ---- dates
def pc(day="M/d/yyyy", noon=("AM", "PM"), months=()):
    """Another PC: how it writes a date, and its names."""
    names = dict(enumerate(months)); knobs.local = lambda what: (day if what == 0x1F else noon[what - 0x28] if what in (0x28, 0x29) else names.get(what - 0x38, "") if 0x38 <= what < 0x44 else "").casefold()
    knobs.months.__dict__.clear()


vi = [f"Tháng {x}" for x in "Một,Hai,Ba,Tư,Năm,Sáu,Bảy,Tám,Chín,Mười,Mười Một,Mười Hai".split(",")]
hi = "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्तूबर नवंबर दिसंबर".split()
for name, how, text, want in (("Vietnamese", dict(day="dd/MM/yyyy", months=vi), "Thứ Tư, 23 Tháng Mười Hai, 2026", dict(y=2026, m=12, d=23)), ("the tenth month is not the twelfth", dict(day="dd/MM/yyyy", months=vi), "23 Tháng Mười 2026", dict(y=2026, m=10, d=23)),
                              ("Hindi", dict(day="dd-MM-yyyy", months=hi), "23 दिसंबर 2026", dict(y=2026, m=12, d=23)), ("Greek afternoon", dict(day="d/M/yyyy", noon=("π.μ.", "μ.μ.")), "03:05 μ.μ.", dict(h=3, mi=5, pm=1)),
                              ("English as ever", {}, "Wednesday, December 23, 2026 3:05 PM", dict(y=2026, m=12, d=23, h=3, mi=5, pm=1)), ("Spanish", dict(noon=("a.\xa0m.", "p.\xa0m.")), "3:05 p.\xa0m.", dict(h=3, mi=5, pm=1))):
    pc(**how); r = knobs.when(text); check(f"a date box can be read: {name}", r == want, r)


class Clock:
    """Windows' own box for a time, HH:mm:ss."""
    def __init__(s): s.at, s.v = 0, [9, 0, 47]
    def press(s, h, code):
        if code == knobs.RIGHT: s.at = (s.at + 1) % 3
        else: s.v[s.at] = (s.v[s.at] + (1 if code == knobs.UP else -1)) % (24, 60, 60)[s.at]
pc(); box = Clock(); knobs.press, knobs.text_of = box.press, lambda h: "%02d:%02d:%02d" % tuple(box.v)
r = why(lambda: knobs.date(5, "14:30")); check("half past two is not 14:30:47", not r and box.v == [14, 30, 0], (r, box.v)); box.v = [9, 0, 47]
r = why(lambda: knobs.date(5, "14:30:15")); check("seconds he said are kept", not r and box.v == [14, 30, 15], (r, box.v)); back()

class Birthday:
    def __init__(s, year, short): s.year, s.short, s.keys = year, short, []
    def text(s, h): return f"3/14/{s.year % 100:02}" if s.short else f"3/14/{s.year}"
    def press(s, h, key):
        assert key in (knobs.UP, knobs.DOWN)
        s.keys.append(key)
        s.year += 1 if key == knobs.UP else -1
pc()
for start, said, end in ((1999, "3/14/00", 2000), (2000, "3/14/99", 1999), (2026, "3/14/85", 1985), (1985, "3/14/2085", 2085), (2085, "3/14/1985", 1985)):
    for short in (False, True):
        box = Birthday(start, short)
        knobs.press, knobs.text_of = box.press, box.text
        r = why(lambda: knobs.date(5, said))
        if short:
            check(f"native date: cannot verify the century of {said} in a short display", "full year" in r and not box.keys, (r, box.year))
        else:
            check(f"native date: {said} from {start} reaches {end}", not r and box.year == end, (r, box.year))
back()

fields, typed = [("h", dict(id=1, label="Hours")), ("mi", dict(id=2, label="Minutes")), ("s", dict(id=3, label="Seconds"))], {}
class Page:
    fox = False
    def point(s, x): return x["id"], 0
    def tap(s, x, y): s.at = x
    def digits(s, text): typed[s.at] = int(text)
was = knobs.field; knobs.field = lambda p, x: typed.get(x["id"]); r = why(lambda: knobs.fill(Page(), dict(id=9, role="Edit"), fields, "14:30"))
check("page: a time box with seconds is not left half empty, which counts as empty", not r and typed == {1: 14, 2: 30, 3: 0}, (r, typed)); typed.clear()
pc(); birth = [("m", dict(id=1, label="Month")), ("d", dict(id=2, label="Day")), ("y", dict(id=3, label="Year"))]
r = why(lambda: knobs.fill(Page(), dict(id=9, role="Edit"), birth, "3/14/85")); check("page: a birthday in 85 is typed as 1985", not r and typed == {1: 3, 2: 14, 3: 1985}, (r, typed))
r = why(lambda: knobs.fill(Page(), dict(id=3, role="Spinner"), birth, "72")); check("page: and so is a year by itself", not r and typed == {1: 3, 2: 14, 3: 1972}, (r, typed)); knobs.field = was
for text, year in {"3/14/85": 1985, "March 14 85": 1985, "14 March '99": 1999, "3/14/50": 1950, "3/14/49": 2049, "3/14/26": 2026, "3/14/2085": 2085, "1985-03-14": 1985}.items(): r = knobs.wish(text); check(f"a date with a short year: {text} is in {year}", r == dict(y=year, m=3, d=14), r)
back(); knobs.months.__dict__.clear()


# ---- a program that needs a moment for each message
class Slow:
    """Answers after so many milliseconds; asked with less patience the call fails, though the program does it all the same."""
    def __init__(s, ms): s.ms, s.v = ms, 0
    def SendMessageTimeoutW(s, h, message, a, b, how, wait, out):
        if message == 0x400: out._obj.value = s.v
        elif message in (0x401, 0x402): out._obj.value = 100 * (message == 0x402)
        elif message == 0x405: s.v = b
        elif message in (0x100, 0x101, 0x114): return wait > s.ms
        return 1
    def GetWindowLongW(s, h, n): return 0
    def GetParent(s, h): return 1
knobs.u, knobs.own, knobs.java = Slow(900), lambda w, r, kind="": 7 if kind == "trackbar" else None, lambda h: None; w = Fake(at=dict(window_id=1), rows={})
r = why(lambda: knobs.put(w, dict(role="Slider", label="Volume"), "40 percent")); check("a slider in a program that works for a second after it: that is no failure", not r and knobs.u.v == 40, (r, knobs.u.v))
r = why(lambda: knobs.press(7, knobs.UP)); check("nor is a key for a box", not r, r); back()


# ---- a right-click menu that comes late, and hears its keys late
class Late:
    """A program with one of Windows' own menus. comes: after how long it is there. lag: how long a key takes until it is seen."""
    def __init__(s, names, comes=0, lag=0, gone=False, tip=False): s.names, s.comes, s.lag, s.gone, s.tip, s.lit, s.keys, s.begun, s.chose, s.open = names, comes, lag, gone, tip, None, [], 0, None, False
    def call(s, what, **k): s.begun, s.open = time.perf_counter(), True; return dict(ok=True, text="")
    def turn(s):
        while s.keys and time.perf_counter() - s.keys[0][0] >= s.lag:
            _, code = s.keys.pop(0)
            if code == knobs.DOWN: s.lit = 0 if s.lit is None else (s.lit + 1) % len(s.names)
            elif code == knobs.ENTER: s.chose, s.open = s.lit, False
            elif code == knobs.ESCAPE: s.open = False
    def tops(s, pid): return [1] + [3] * (s.tip and s.open) + [2] * (s.open and time.perf_counter() - s.begun > s.comes)
    def GetMenuItemCount(s, m): return len(s.names)
    def GetMenuItemID(s, m, i): return 100 + i
    def GetSubMenu(s, m, i): return None
    def GetMenuStringW(s, m, i, b, n, how): b.value = s.names[i]; return 1
    def GetMenuState(s, m, i, how): s.turn(); return 0xFFFFFFFF if s.gone and s.keys_seen() else 0x80 * (i == s.lit)
    def keys_seen(s): return s.began
    began = False
    def PostMessageW(s, h, message, a, b): s.keys.append((time.perf_counter(), a)); return 1
    def SendMessageTimeoutW(s, h, message, a, b, how, wait, out): out._obj.value = 50 if message == 0x1E1 else 0; s.began = s.began or message == 0x1E5; return 1
    def IsWindowVisible(s, h): s.turn(); return s.open
    def IsWindowEnabled(s, h): return 1
    def IsWindow(s, h): return 1


def pick(m, name, *rest):
    knobs.u, knobs.tops, knobs.java, knobs.native = m, m.tops, lambda h: None, Fake(kind=lambda h: knobs.POPUP if h == 2 else "tip")
    def look(*a): raise knobs.COMError(-2147220991, "gone", None)
    knobs.uia = lambda: (Fake(ElementFromHandle=look), None)
    w = Fake(at=dict(window_id=1, pid=1), hands=m, snapshot="s", rows={})
    try: r = why(lambda: knobs.menu(w, [name, *rest], dict(role="ListItem", element_index=1, label="notes.txt", frame=dict(x=0, y=0, w=9, h=9))))
    except knobs.COMError: r = "the window changed"
    finally: back()
    end = time.perf_counter() + 1.5
    while m.keys and time.perf_counter() < end: m.turn(); time.sleep(.01)
    return r, m.chose


names = ["Open", "Copy", "Rename", "Delete", "Properties"]
r = pick(Late(names), "Rename"); check("menu: the right entry", r == ("", 2), r)
r = pick(Late(names, lag=.09), "Rename"); check("menu: the right entry too when each key is late, and not the one below it", r == ("", 2), r)
r = pick(Late(names, lag=.03), "Rename"); check("menu: and when it is only a little late", r == ("", 2), r)
r = pick(Late(names, lag=.05), "Properties"); check("menu: the last entry", r == ("", 4), r)
r = pick(Late(names, comes=1.3), "Copy"); check("menu: one that takes over a second to come up is waited for", r == ("", 1), r)
r = pick(Late(names, tip=True), "Copy"); check("menu: a tip that goes away while it is looked at ends nothing", r == ("", 1), r)
r = pick(Late(names, gone=True), "Open"); check("menu: one that closed by itself was not chosen from", "could not be picked" in r[0] and r[1] is None, r)


class Changing(Late):
    def SendMessageTimeoutW(s, h, message, a, b, how, wait, out):
        if message == 0x1E5: s.names = ["Delete", "Copy"]
        return super().SendMessageTimeoutW(h, message, a, b, how, wait, out)


class SlowEscape(Late):
    escapes = 0
    def PostMessageW(s, h, message, a, b):
        s.escapes += a == knobs.ESCAPE
        return super().PostMessageW(h, message, a, b)


r = pick(Changing(["Copy", "Delete"]), "Copy")
check("menu: Copy moved, never press Delete in its place", "changed" in r[0] and r[1] is None, r)
m = SlowEscape(names, lag=.09)
r = pick(m, "Copy", "Details")
check("menu: a command is not pressed on the way to a missing submenu", "has no menu" in r[0] and r[1] is None, r)
check("menu: one Escape even when the menu closes late", not m.open and m.escapes == 1, m.escapes)
r = pick(Late(["Copy", "Copy"]), "Copy")
check("menu: ambiguous commands stay untouched", "2 entries fit" in r[0] and r[1] is None, r)


def tk_input():
    attached, keys, sent = [], [], []
    def read(state):
        state[17] = 128
        return True
    def write(state):
        keys.append((state[1], state[17]))
        return True
    api = Fake(GetWindowThreadProcessId=lambda h, p: 3 if h == 3 else 1,
               AttachThreadInput=lambda me, them, flag: attached.append(flag) or True,
               GetKeyboardState=lambda state: False, SetKeyboardState=write)
    with patch.object(tk, "u", api), patch.object(tk, "tell", lambda h, msg, *a: sent.append(msg)):
        press = lambda: tk.held(1, 2, 99)
        check("Tk: no click or blank restoration when keys cannot be read",
              why(press) and not sent and not keys and attached == [True, False])
        api.GetKeyboardState = read
        api.SetKeyboardState = lambda state: write(state) and bool(state[17])
        check("Tk: a failed key change still restores and detaches",
              why(press) and not sent and keys == [(0, 0), (0, 128)] and attached[-2:] == [True, False])
        api.SetKeyboardState = write
        press()
        check("Tk: the click runs once without Ctrl, then puts it back",
              sent == [0x200, 0x201, 0x202] and keys[-4:] == [(0, 0), (128, 0), (0, 0), (0, 128)] and attached[-2:] == [True, False])
        sent.clear(); keys.clear()
        api.SetKeyboardState = lambda state: write(state) and len(keys) != 3
        check("Tk: failure after button-down still delivers the release",
              why(press) and sent == [0x200, 0x201, 0x202] and keys[-1] == (0, 128) and attached[-2:] == [True, False])
        windows = [1, 3]
        with patch.object(tk, "owner", lambda h: 1), patch.object(knobs, "tops", lambda pid: windows), \
             patch.object(tk.native, "kind", lambda h: knobs.POPUP), patch.object(tk.chords, "focus", lambda h: 1):
            escapes = []
            api.PostMessageW = lambda h, msg, code, extra: escapes.append((h.value, code)) or False
            api.IsWindowVisible = lambda h: True
            tk.opened(1, {1})
            check("Tk: no Escape to another thread of that program", not escapes)
            windows.append(2)
            r = why(lambda: tk.opened(1, {1}))
            check("Tk: no false closure", "still open" in r and escapes == [(2, knobs.ESCAPE)], r)
            api.IsWindowVisible = lambda h: False
            check("Tk: confirmed closure", "I closed it" in why(lambda: tk.opened(1, {1})))


tk_input()
asia = ["\u958b\u304f(O)", "\u524a\u9664(D)", "\u540d\u524d\u306e\u5909\u66f4(M)...", "\u540d\u524d"]
def where(want):
    try: return knobs.one(want, asia)
    except ValueError as e: return str(e)
r = [where(x) for x in ("\u524a\u9664", "\u540d\u524d\u306e\u5909\u66f4", "\u540d\u524d", "\u958b\u304f(O)")]; check("an entry in Japanese is found without the letter behind it", r == [1, 2, 3, 0], r); check("in English what is in brackets belongs to it", why(lambda: knobs.one("Copy", ["Copy (A)", "Cut"])))


def stopped_popup():
    """Stop just after dispatch, before a delayed native menu can be found."""
    import ctypes as c
    from unittest.mock import patch
    from chords import Focus                    # Windows' GUITHREADINFO layout

    class Stopped(Exception):
        pass

    class Popup(Late):
        def tops(self, pid):
            if self.case == "already open":
                return [1, 2]
            return [1] if self.case == "no popup" else super().tops(pid)

        def call(self, what, **args):
            self.actions.append(what)
            return super().call(what, **args)

        def GetWindowThreadProcessId(self, hwnd, pid):
            if pid is not None:
                pid._obj.value = 1
            return 8 if getattr(hwnd, "value", hwnd) == 2 and self.case == "other thread" else 7

        def GetGUIThreadInfo(self, thread, out):
            if getattr(thread, "value", thread) not in (7, 8) or self.case == "unknown owner":
                return False
            g = c.cast(out, c.POINTER(Focus)).contents
            g.active = 3 if self.case == "other active window" else 1
            if 2 in self.tops(1):
                g.flags = 0 if self.case == "no menu flags" else 0x14   # INMENUMODE | POPUPMENUMODE
                if self.case not in ("active only", "other active window", "no menu flags"):
                    g.menu = 3 if self.case == "other owner" else 1
            return True

        def PostMessageW(self, hwnd, msg, code, flags):
            self.posted.append((hwnd, msg, code))
            return super().PostMessageW(hwnd, msg, code, flags)

    def run(case, dismiss):
        def advance(delay):
            clock.now += delay
            assert clock.now < 4, "cleanup must end even without a popup"

        clock = Fake(now=0., perf_counter=lambda: clock.now, monotonic=lambda: clock.now, sleep=advance)
        m = Popup(["Copy"], comes=.1, lag=.09)
        m.case, m.actions, m.posted = case, [], []
        w = Fake(at=dict(window_id=1, pid=1), hands=m, snapshot="s", rows={})
        row = dict(role="ListItem", element_index=1, label="notes.txt", frame=dict(x=0, y=0, w=9, h=9))
        api = Fake(kind=lambda h: knobs.POPUP if h == 2 and case != "new window" else "Other", home=lambda h: None)

        def stop():
            if m.actions:
                raise Stopped()

        with patch.object(sys.modules[__name__], "time", clock), \
                patch.multiple(knobs, time=clock, u=m, native=api, tops=m.tops, java=lambda h: None):
            try:
                knobs.menu(w, [], row, stop)
            except Stopped:
                pass
            else:
                raise AssertionError("the menu swallowed Stop")
            advance(.2)
            m.turn()
        expected = [(2, 0x100, knobs.ESCAPE)] if dismiss else []
        check("menu: Stop before a delayed popup, " + case,
              m.actions == ["right_click"] and m.posted == expected and not m.keys and
              m.chose is None and m.open != dismiss, (m.actions, m.posted, m.open))

    for case in ("menu owner", "active only"):
        run(case, True)
    for case in ("already open", "new window", "other owner", "other thread", "unknown owner",
                 "other active window", "no menu flags", "no popup"):
        run(case, False)


stopped_popup()


def stopped_custom():
    """WinForms opens an unowned menu and its shadow. Only File knows whether it opened."""
    class Stopped(Exception):
        pass

    def run(case):
        actions, keys, reads = [], [], []
        clock = Fake(now=0.)
        clock.perf_counter = lambda: clock.now
        clock.sleep = lambda n: setattr(clock, "now", clock.now + n)
        class File:
            open = case == "already open"

            @property
            def CurrentExpandCollapseState(self):
                if case == "gone" and actions:
                    raise knobs.COMError(-2147220991, "gone", None)
                return int(self.open)

            def Expand(self):
                actions.append("File")
                self.open = case not in ("other window", "late")

            def Collapse(self):
                actions.append("close")
                self.open = False

        file = File()

        def tops(pid):
            if file.open or actions and (case == "other window" or case == "late" and clock.now >= .1):
                return [1, 2, 3]
            return [1]

        def thread(h, pid):
            if pid is not None:
                pid._obj.value = 1
            return 7

        def stop():
            if actions:
                raise Stopped()

        api = Fake(IsWindowEnabled=lambda h: True, IsWindowVisible=lambda h: True,
                   GetWindowThreadProcessId=thread, PostMessageW=lambda *a: keys.append(a))
        native = Fake(kind=lambda h: "SysShadow" if h == 3 else "WindowsForms10.Window", home=lambda h: None)
        w = Fake(at=dict(window_id=1, pid=1), rows={5: dict(role="MenuItem", label="File")})
        with patch.multiple(knobs, time=clock, u=api, native=native,
                            tops=tops, java=lambda h: None, bar=lambda *a: None, element=lambda *a: file,
                            opener=lambda el: el, uia=lambda: (Fake(ElementFromHandle=reads.append), None)):
            try:
                knobs.menu(w, ["File", "Export", "As PDF"], check=stop)
            except Stopped:
                pass
            else:
                raise AssertionError("the menu swallowed Stop")
        expected = ["File", "close"] if case == "visible" else ["File"]
        check("menu: Stop just after File opened, " + case,
              actions == expected and not keys and not reads and file.open == (case in ("already open", "gone")),
              (actions, keys, reads, file.open))

    for case in ("visible", "already open", "late", "other window", "gone"):
        run(case)


stopped_custom()


# ---- lists and pages that scroll
class Part:
    CurrentVerticalViewSize, at, due = 10, 20.0, None
    def SetScrollPercent(s, x, y): s.due = time.perf_counter() + s.lag, y
    @property
    def CurrentVerticalScrollPercent(s):
        if s.due and time.perf_counter() > s.due[0]: s.at, s.due = s.due[1], None
        return s.at
p = Part(); p.lag = 1.2; r = why(lambda: knobs.scroll(p, "down")); check("a list that moves a second later did scroll", not r, r)
p.at = 100.0; t = time.perf_counter(); r = why(lambda: knobs.scroll(p, "down")); check("at its end that is said at once", "any further" in r and time.perf_counter() - t < 1.1, r)

was, over = (page.tabs, page.depth, page.nudge, roll.native, roll.u), []
site = lambda shown: Fake(at=dict(window_id=5), doc=Fake(CurrentBoundingRectangle=Fake(left=0, top=0, right=900, bottom=700)))
def rolls(shown):
    """The names of the tab in front at each look; the last one stays."""
    over.clear(); R = roll.Roll(over.append); R.on, R.starts = True, 1; left = list(shown)
    page.tabs = lambda h: [dict(id=x, selected=True)] if (x := left.pop(0) if len(left) > 1 else left[0]) else []
    import threading; t = threading.Thread(target=R.run, args=(site(shown), -1, 1, R.another(5), lambda: False), daemon=True); t.start(); time.sleep(1.8); on = R.on; R.stop(); t.join(2); return on, over[:]
page.depth, roll.native, roll.u = lambda d: 50, Fake(free=lambda h, b: (5, 5)), Fake(IsWindow=lambda h: 1, IsIconic=lambda h: 0, GetAsyncKeyState=lambda k: 0, PostMessageW=lambda *a: 1)
r = rolls(["a", "", "a"]); check("a page goes on scrolling when the browser tells no tabs for a moment", r == (True, []), r)
r = rolls(["", "a"]); check("and when it told none at first", r == (True, []), r); r = rolls(["", "a", "b"]); check("another tab still ends it", r[0] is False and "no longer" in r[1][0], r)
page.tabs, page.depth, page.nudge, roll.native, roll.u = was


# ---- the older window for saving, which has the same boxes as the one for opening
def window(title, button):
    was, w_ = (pickers.u, pickers.text, pickers.native), {1: button, 9: title}
    pickers.u = Fake(GetDlgItem=lambda h, n: 1, EnumChildWindows=lambda h, f, x: f(2, 0), GetDlgCtrlID=lambda x: pickers.NAME); pickers.text = lambda h: w_[h]; pickers.native = Fake(kind=lambda h: "Edit", PROC=lambda f: f)
    try: return pickers.file_window(9).kind
    finally: pickers.u, pickers.text, pickers.native = was


for title, button in (("Save As", "&Save"), ("Sichern", "S&peichern"), ("\u540d\u524d\u3092\u4ed8\u3051\u3066\u4fdd\u5b58", "\u4fdd\u5b58(&S)"), ("\u0421\u043e\u0445\u0440\u0430\u043d\u0435\u043d\u0438\u0435", "\u0421\u043e&\u0445\u0440\u0430\u043d\u0438\u0442\u044c"), ("Spara som", "&Spara"), ("Gem som", "&Gem")):
    r = window(title, button); check(f"an older window for saving is not taken for one that opens: {title}", r == "save", r)
for title, button in (("Open", "&Open"), ("\u958b\u304f", "\u958b\u304f(&O)"), ("\u00d6ffnen", "\u00d6&ffnen")):
    r = window(title, button); check(f"and one for opening is one: {title}", r == "file", r)

print(f"{sum(good)} of {len(good)} right"); sys.exit(not all(good))
