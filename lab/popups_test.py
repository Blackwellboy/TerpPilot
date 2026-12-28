"""Something comes up in the middle of a request and waits for an answer: is it noticed, is nothing pressed behind it, and does the brain hear what it says?

    python lab/popups_test.py                         windows that are only numbers in a table: nothing on the screen
    python lab/aside.py lab/popups_test.py window     real windows and message boxes of Windows itself
"""
import ctypes as c, os, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src")); sys.stdout.reconfigure(encoding="utf-8")
import native, pilot, plain
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


W, FRAME = {}, 0xC00000        # number -> title, home, on, thread, style, says, buttons, box


class User:
    IsWindow = IsWindowVisible = staticmethod(lambda h: h in W)
    IsWindowEnabled = staticmethod(lambda h: h in W and W[h].get("on", True))
    GetWindowThreadProcessId = staticmethod(lambda h, _=None: W.get(h, {}).get("thread", 0))
    GetWindowLongW = staticmethod(lambda h, _: W[h].get("style", FRAME))
    EnumWindows = staticmethod(lambda f, _: [f(h, 0) for h in list(W)])
    def GetWindowRect(self, h, at): r = at._obj; r.left, r.top, r.right, r.bottom = W[h].get("box", (0, 0, 0, 0)); return 1
    def __getattr__(self, name): return getattr(REAL, name)


REAL = native.u
def show(**all_): W.clear(); W.update({int(k[1:]): dict(v) for k, v in all_.items()})
MAIN = dict(title="Order Desk", on=False, thread=7, box=(0, 0, 800, 600))


def found():
    show(w1=MAIN, w2=dict(title="Save as", home=1, thread=7)); check("a dialog of this window", native.popups(1) == [2], native.popups(1))
    show(w3=dict(title="Confirm", home=2, thread=7), w2=dict(title="Save as", home=1, on=False, thread=7), w1=MAIN)
    check("\"Replace it?\" over \"Save as\" is in front of both", native.popups(1) == native.popups(2) == [3], (native.popups(1), native.popups(2)))
    show(w1=MAIN, w2=dict(title="Error", thread=7), w3=dict(title="tip", thread=7, style=0x800000), w4=dict(title="Mail", thread=8))
    check("a message that belongs to no window: the one of its thread, no tooltip and no other program", native.popups(1) == [2], native.popups(1))
    show(w1=dict(MAIN, on=True), w2=dict(title="Find", home=1, thread=7), w3=dict(title="Second", thread=7)); check("nothing is in front of a window that can be used", native.popups(1) == [], native.popups(1))
    show(w5=dict(title="Other", on=False, thread=7), w6=dict(title="Its box", home=5, thread=7), w1=dict(MAIN)); check("the box of another window is not this one's", native.popups(1) == [], native.popups(1))
    show(w1=dict(MAIN, thread=0), w2=dict(title="x", thread=0)); check("a window that is gone has none", native.popups(1) == [], native.popups(1))


BEHIND = '- [0] Window "Order Desk"\n  - [1] Button "Refresh"\n  - [2] Edit "Name"\n'


def act(step, tree=BEHIND, rows=(), yes=None, later=""):
    """What reaches the program, and what the brain hears."""
    w, went, asked = pilot.Window(None, 1, 1), [], []; w.title, w.options, w.snapshot, w.tree, w.labels = "Order Desk", {}, "s", tree, []
    at = lambda x, y: dict(x=x, y=y, w=80, h=24); row = lambda role, label, x=20, y=20: dict(role=role, label=label, value="", enabled=True, frame=at(x, y))
    w.rows = {1: row("Button", "Refresh"), 2: row("Edit", "Name", y=60), 3: row("Button", "Delete order", y=500), **dict(rows)}; w.read = lambda: w.__dict__.update(text="", tree=later or w.tree) or w
    def approve(what, chosen): asked.append(what); yes and yes(); return True
    l = pilot.TerpPilot(Fake(call=lambda tool, **k: went.append((tool, k.get("element_token", "")[2:])) or dict(ok=True, ms=1, text="", data={})), Fake(), approve)
    l.steps, l.waited, l.typed, l.prior, l.meant, l.served = [], 0.0, None, {}, None, 0; l.first, l.began = None, 0.0
    try: l.act(step, w)
    except pilot.Stop as e: return went, str(e), asked
    return went, "", asked


def pressed():
    ask = dict(title="Order Desk", home=1, thread=7, says="Save changes to Maya?", buttons=["Yes", "No", "Cancel"], box=(300, 200, 600, 400))
    show(w1=dict(MAIN, on=True)); got = act(dict(do="click", id=1)); check("a window with nothing in front of it is pressed as always", got[0] == [("click", "1")], got)
    show(w1=MAIN, w2=ask)
    for step in (dict(do="click", id=1), dict(do="set", id=2, value="Theo")):
        got = act(step); check(f"{step['do']} behind a question: nothing goes there, and the brain hears the question and its buttons", not got[0] and "Save changes to Maya?" in got[1] and "Cancel" in got[1], got)
    said = plain.why(got[1]); check("he hears it as well, without an order to the brain", "Save changes to Maya?" in said and "ask him" not in said and "Answer" not in said, said)
    got = act(dict(do="point", at=[40, 30], target="the arrow")); check("a place in its picture is behind it as well", not got[0] and "Save changes" in got[1], got)
    got = act(dict(do="click", id=3)); check("he is not asked for a yes to what cannot be pressed", not got[0] and not got[2] and got[1], got)
    show(w1=dict(MAIN, on=True)); got = act(dict(do="click", id=3), yes=lambda: show(w1=MAIN, w2=dict(ask, home=None))); check("it came up while he was asked: his yes is not used behind it", got[2] and not got[0] and "Save changes" in got[1], got)
    show(w1=MAIN, w2=ask); inside = BEHIND + '  - [3] Button "Delete order"\n  - Window "Order Desk"\n    - Text "Save changes to Maya?"\n    - [4] Button "Cancel"\n'
    no = {4: dict(role="Button", label="Cancel", enabled=True, frame=dict(x=400, y=350, w=80, h=24))}
    got = act(dict(do="click", id=4), inside, no); check("the buttons of the question itself can be pressed", got[0] == [("click", "4")], got)
    got = act(dict(do="click", id=1), inside, no); check("  and what is behind it cannot", not got[0] and got[1], got)
    over = {3: dict(role="Button", label="Print", enabled=True, frame=dict(x=400, y=300, w=80, h=24))}
    got = act(dict(do="click", id=3), inside, over | no); check("  also where the question lies over it", not got[0] and got[1], got)
    show(w1=MAIN, w2=dict(title="Save as", home=1, on=False, thread=7, box=(100, 100, 700, 500)), w3=dict(ask, title="Confirm", home=2, says="a.txt already exists. Replace it?", buttons=["Yes", "No"]))
    deep = BEHIND + '  - Window "Save as"\n    - [3] Button "Save"\n    - Window "Confirm"\n      - [4] Button "No"\n'
    both = {3: dict(role="Button", label="Save", enabled=True, frame=dict(x=600, y=460, w=80, h=24)), 4: dict(no[4], label="No")}
    got = act(dict(do="click", id=3), deep, both); check("Save in \"Save as\" is not pressed again behind \"already exists\"", not got[0] and "already exists" in got[1], got)
    got = act(dict(do="click", id=4), deep, both); check("  its No can be", got[0] == [("click", "4")], got)
    named = BEHIND + '  - Window "A name of its own"\n    - [4] Button "Cancel"\n'
    show(w1=MAIN, w2=ask); got = act(dict(do="click", id=4), named, no); check("a dialog that calls itself something else to screen readers is still one", got[0] == [("click", "4")], got)
    got = act(dict(do="click", id=4), BEHIND, no); check("nor is it held against it that the driver tells of no window inside: then its place counts", got[0] == [("click", "4")], got)
    sheets = BEHIND + '  - Window "Sheet 1"\n    - [3] Button "Print"\n  - Window "Order Desk"\n    - Window ""\n      - [4] Button "Cancel"\n'
    got = act(dict(do="click", id=3), sheets, over | no); check("a document inside the window is behind the question as well", not got[0] and got[1], got)
    got = act(dict(do="click", id=4), sheets, over | no); check("  and what dropped down inside the question belongs to it", got[0] == [("click", "4")], got)
    got = act(dict(do="click", id=3), BEHIND + '  - [3] Button "Print"\n', over, later=inside); check("it came up over the button after the window was read: not pressed", not got[0] and got[1], got)
    show(w1=MAIN); got = act(dict(do="click", id=1)); check("switched off, and nothing in front that could be told: as before", got[0] == [("click", "1")], got)


def after_highlight():
    """The ownerless-dialog fallback can also find a second document on the same UI thread."""
    from unittest.mock import patch
    for change in ("none", "disabled", "minimized", "closed", "thread", "label"):
        show(w1=dict(MAIN, on=True), w2=dict(MAIN, on=True))
        posts = []

        def outline(self, row, **how):
            if how.get("hold"):
                return
            if change == "disabled": W[1]["on"] = False
            if change == "minimized": W[1]["small"] = True
            if change == "closed": del W[1]
            if change == "thread": W[1]["thread"] += 1

        def label(h):
            if change == "label": W[1]["on"] = False
            return "Delete order"

        def parts(top):
            return [(top + 10, "BUTTON", (20, 500, 100, 524))]

        with patch.object(pilot.TerpPilot, "touch", outline), patch.object(native, "kind", lambda h: "Desk"), \
             patch.object(native.keep_focus, "identity", lambda h: (W[h]["thread"], 1)), \
             patch.object(native, "parts", parts), patch.object(native, "words", label), \
             patch.multiple(User, IsIconic=staticmethod(lambda h: W[h.value].get("small", False)),
                            IsChild=staticmethod(lambda top, h: h.value == top.value + 10),
                            GetParent=staticmethod(lambda h: h - 10), GetDlgCtrlID=staticmethod(lambda h: 7),
                            IsWindowEnabled=staticmethod(lambda h: h > 10 or W.get(h, {}).get("on", False)),
                            PostMessageW=staticmethod(lambda h, *a: posts.append(h) or True),
                            SendMessageTimeoutW=staticmethod(lambda *a: 1), create=True):
            got = act(dict(do="click", id=3, careful="Delete this order"))
        check("approved click after highlight: " + change,
              len(got[2]) == 1 and not got[0] and posts == ([1] if change == "none" else []) and bool(got[1]) == (change != "none"),
              (got, posts))


def dialog_outline():
    """Both outlines belong to the confirmed dialog, even when read through its disabled owner."""
    from unittest.mock import patch
    tree = BEHIND + '  - Window "Confirm"\n    - [3] Button "Delete order"\n'
    for relation, expected in (("owned", 2), ("nested", 2), ("unowned", 1)):
        show(w1=MAIN, w2=dict(title="Confirm", thread=7, home={"owned": 1, "nested": 4}.get(relation),
                              box=(0, 0, 400, 600), says="Delete?", buttons=["Delete order"]))
        if relation == "nested":
            W[4] = dict(MAIN, home=1, title="Save")
        seen = []
        with patch.object(native, "kind", lambda h: "Desk"), patch.object(native, "press", lambda *a, **kw: True), \
             patch.object(native.keep_focus, "identity", lambda h: (7, 1)), patch.object(User, "IsIconic", staticmethod(lambda h: False), create=True), \
             patch.object(pilot.TerpPilot, "touch", lambda self, row, **k: seen.append((k.get("hold", False), k["hwnd"]))):
            got = act(dict(do="click", id=3, careful="Delete this order"), tree)
        check("outline follows only an owned dialog: " + relation,
              len(got[2]) == 1 and not got[1] and seen == [(True, expected), (False, expected)], (got, seen))


def plainly():
    was = {n: getattr(native, n) for n in "u home title message kind press".split()}
    native.u, native.home, native.title, native.message = User(), lambda h: W.get(h, {}).get("home"), lambda h: W.get(h, {}).get("title", ""), lambda h: (W[h].get("says", ""), W[h].get("buttons", []))
    native.kind, native.press = lambda h: "", lambda *_: False
    try:
        found(); pressed()
        native.press = was["press"]
        after_highlight()
        dialog_outline()
    finally:
        for n, x in was.items(): setattr(native, n, x)


def window():
    """Real ones. A thread with two windows of its own, and message boxes with and without a window they belong to."""
    from ctypes import wintypes as w
    u = c.WinDLL("user32"); u.CreateWindowExW.restype = w.HWND; u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, *[c.c_int] * 4, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
    u.MessageBoxW.argtypes, u.EnableWindow.argtypes, u.PostMessageW.argtypes = [w.HWND, w.LPCWSTR, w.LPCWSTR, w.UINT], [w.HWND, w.BOOL], [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
    def tries(name, nested, owned):
        at, up = {}, threading.Event()
        def run():
            at["main"] = top = u.CreateWindowExW(0, "STATIC", "Order Desk", 0x10CF0000, 50, 50, 500, 400, None, None, None, None)
            if nested: at["mid"] = top = u.CreateWindowExW(0, "STATIC", "Save as", 0x90C80000, 90, 90, 400, 300, top, None, None, None)
            for h in at.values(): u.EnableWindow(h, False)
            up.set(); u.MessageBoxW(top if owned else None, "Replace it?", "Question", 4)
        t = threading.Thread(target=run, daemon=True); t.start(); up.wait(5); end, got = time.time() + 5, []
        while time.time() < end and not (got := native.popups(at["main"])): time.sleep(.05)
        time.sleep(.2); check(f"real windows: {name}", len(got) == 1 and native.title(got[0]) == "Question" and "Replace it?" in native.message(got[0])[0] and len(native.message(got[0])[1]) == 2, [(native.title(h), native.message(h)) for h in got])
        for h in got: u.PostMessageW(h, 0x111, 7, 0)
        t.join(3)
    tries("a message box of a window", False, True); tries("one over a dialog", True, True); tries("one that belongs to no window", False, False)


window() if "window" in sys.argv else plainly()
print(f"{good}/{good + bad}", flush=True); os._exit(bool(bad))
