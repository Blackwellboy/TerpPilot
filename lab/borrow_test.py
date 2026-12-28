"""His clipboard, borrowed and given back: every kind of thing he can have copied, and everything that can come in between.

    python lab/borrow_test.py            no browser and no model. Runs on the spare window station, which has a clipboard of its own: his is never touched
    python lab/borrow_test.py page       with excalidraw.com in the test Chrome, on the same station: stopped at every step, the page gone in the middle, an older text pasted into a box
"""
from here import LAB, ROOT, SCRATCH
import ctypes as c, os, subprocess, sys, threading, time
from pathlib import Path
from ctypes import wintypes as w
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
OUT = Path(SCRATCH + "/borrow"); OUT.mkdir(parents=True, exist_ok=True)
u, k, g, P = c.WinDLL("user32"), c.WinDLL("kernel32"), c.WinDLL("gdi32"), c.c_void_p
for f, args, back in ((u.CreateWindowExW, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, c.c_int, c.c_int, c.c_int, c.c_int, P, P, P, P], P), (u.OpenClipboard, [P], w.BOOL), (u.GetClipboardData, [w.UINT], P), (u.SetClipboardData, [w.UINT, P], P), (g.CreateEnhMetaFileW, [P, P, P, P], P), (g.LineTo, [P, c.c_int, c.c_int], w.BOOL), (g.CloseEnhMetaFile, [P], P), (g.GetEnhMetaFileBits, [P, w.UINT, P], w.UINT), (g.CreateBitmap, [c.c_int, c.c_int, w.UINT, w.UINT, P], P), (k.GlobalAlloc, [w.UINT, c.c_size_t], P), (k.GlobalLock, [P], P), (k.GlobalUnlock, [P], w.BOOL), (k.GlobalSize, [P], c.c_size_t)): f.argtypes, f.restype = args, back
reg = u.RegisterClipboardFormatW; T = lambda s: (13, s.encode("utf-16-le") + b"\0\0"); HTML, RTF, APP, EFFECT = reg("HTML Format"), reg("Rich Text Format"), reg("Some App"), reg("Preferred DropEffect")
MARKS = [reg(x) for x in ("ExcludeClipboardContentFromMonitorProcessing", "CanIncludeInClipboardHistory", "CanUploadToCloudClipboard")]
DIB = bytes((c.c_uint32 * 10)(40, 400, 300, 1 | 24 << 16)) + bytes(i * 7 % 251 for i in range(400 * 3)) * 300; BOARD = '{"type":"excalidraw/clipboard","elements":[%s]}'
HIS = [T("his own words"), (HTML, b"<b>his own words</b>\0"), (RTF, b"{\\rtf1 his}\0"), (8, DIB), (APP, bytes(range(256)) * 400)]
good = []


def check(what, ok, more=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", what, more, flush=True); return ok
def station():
    b = c.create_unicode_buffer(200); u.GetProcessWindowStation.restype = w.HANDLE; u.GetUserObjectInformationW(w.HANDLE(u.GetProcessWindowStation()), 2, b, 400, None); return b.value


# ---- another program: it copies, it looks, it holds the clipboard open. Nothing of borrow.py in it
def opened():
    end, me = time.time() + 5, u.CreateWindowExW(0, "STATIC", "", 0, 0, 0, 0, 0, -3, None, None, None)
    while not u.OpenClipboard(me):
        if time.time() > end: raise SystemExit("the test itself could not open the clipboard")
        time.sleep(.002)
    return me
def copies(*things):
    me = opened(); u.EmptyClipboard()
    for n, data in things:
        h = k.GlobalAlloc(2, len(data) or 1); c.memmove(k.GlobalLock(h), data, len(data)); k.GlobalUnlock(h); assert u.SetClipboardData(n, h)
    u.CloseClipboard(); u.DestroyWindow(me)
def lies():
    """All that is on it, by name."""
    me = opened(); got, n, name = {}, 0, c.create_unicode_buffer(200)
    while n := u.EnumClipboardFormats(n):
        called = name.value if n >= 0xC000 and u.GetClipboardFormatNameW(n, name, 200) else n
        if n == 14: h = u.GetClipboardData(n); size = g.GetEnhMetaFileBits(h, 0, None); b = c.create_string_buffer(size); g.GetEnhMetaFileBits(h, size, b); got[n] = b.raw; continue
        if n in (2, 3, 9) or called in ("DataObject", "Ole Private Data"): got[called] = "there"; continue
        h = u.GetClipboardData(n); at = h and k.GlobalLock(h); got[called] = c.string_at(at, k.GlobalSize(h)) if at else None; at and k.GlobalUnlock(h)
    u.CloseClipboard(); u.DestroyWindow(me); return got
def words(): return (lies().get(13) or b"").decode("utf-16-le", "replace").split("\0")[0]
def until(f, wait=5):
    end = time.time() + wait
    while not (x := f()) and time.time() < end: time.sleep(.01)
    return x


def other(kind, more="1"):
    """A program of its own, started by the test below. It says "ready" once it has done its part."""
    if kind == "hold": opened(); print("ready", flush=True); time.sleep(float(more)); u.CloseClipboard(); return
    if kind == "hang": opened(); u.EmptyClipboard(); u.SetClipboardData(13, None); u.CloseClipboard(); print("ready", flush=True); time.sleep(60); return      # says that it has a text, and never hands it out
    if kind == "die":                       # TerpPilot itself ends while a thread of it has the clipboard
        import borrow
        def go():
            with borrow.Clip() as clip: clip.put("ours"); print("ready", flush=True); time.sleep(60)
        threading.Thread(target=go, daemon=True).start(); time.sleep(1.5); return
    import pythoncom; pythoncom.OleInitialize()
    from win32com.server.util import NewEnum, wrap
    from win32com.server.exception import COMException
    if kind == "files":                     # as the file window copies them
        from win32com.shell import shell
        d = OUT / "files"; d.mkdir(exist_ok=True); names = [f"file {i:03} ü.txt" for i in range(int(more))]; [(d / n).write_text(n, "utf-8") for n in names]
        folder = shell.SHGetDesktopFolder().BindToObject(shell.SHILCreateFromPath(str(d.resolve()), 0)[0], None, shell.IID_IShellFolder); got = folder.GetUIObjectOf(0, [folder.ParseDisplayName(0, None, n)[1] for n in names], pythoncom.IID_IDataObject); got = got[1] if isinstance(got, tuple) else got
    else:                                   # "sheet": cells with the whole sheet in them, as Excel copies them. "mail": a file that is only in a mail
        name = reg("Embed Source" if kind == "sheet" else "FileContents"); ty = pythoncom.TYMED_ISTORAGE if kind == "sheet" else pythoncom.TYMED_ISTREAM
        store = pythoncom.StgCreateDocfileOnILockBytes(pythoncom.CreateILockBytesOnHGlobal(), 0x1012); s = store.CreateStream("Workbook", 0x1012); s.Write(b"cells" * 3000); s.Commit(0); store.Commit(0)
        class Data:
            _com_interfaces_, _public_methods_ = [pythoncom.IID_IDataObject], "GetData GetDataHere QueryGetData GetCanonicalFormatEtc SetData EnumFormatEtc DAdvise DUnadvise EnumDAdvise".split()
            def GetData(self, f):
                m = pythoncom.STGMEDIUM()
                if f[0] == 13 and kind == "sheet": m.set(pythoncom.TYMED_HGLOBAL, T("cells")[1]); return m
                if f[0] == name and f[4] & ty and kind == "sheet": m.set(ty, store); return m
                raise COMException(hresult=-2147221404)
            def QueryGetData(self, f):
                if f[0] not in (name, 13): raise COMException(hresult=-2147221404)
            def EnumFormatEtc(self, way): return NewEnum([(name, None, 1, -1, ty)] + [(13, None, 1, -1, 1)] * (kind == "sheet"), iid=pythoncom.IID_IEnumFORMATETC)
            def no(self, *a): raise COMException(hresult=-2147467263)
            GetDataHere = GetCanonicalFormatEtc = SetData = DAdvise = DUnadvise = EnumDAdvise = no
        got = wrap(Data(), pythoncom.IID_IDataObject)
    pythoncom.OleSetClipboard(got); print("ready", flush=True); end = time.time() + 30
    while time.time() < end: pythoncom.PumpWaitingMessages(); time.sleep(.002)


class Other:
    def __init__(self, *a): self.p = subprocess.Popen([sys.executable, "-u", __file__, "other", *map(str, a)], stdout=subprocess.PIPE, stderr=open(OUT / "other.txt", "a"), text=True, encoding="utf-8"); self.said = self.p.stdout.readline().strip(); assert self.said == "ready", self.said
    def __enter__(self): return self
    def __exit__(self, *_): self.p.kill(); self.p.wait(); self.p.stdout.close()


def plain():
    import borrow, system
    from borrow import Clip
    from pc import Trouble
    def why(f):
        try: f()
        except Trouble as e: return str(e)
        return ""
    def lend(*things):
        """Something of his, lent for one text and one question to a board."""
        copies(*things); was = lies(); t = time.perf_counter()
        with Clip() as clip: clip.put("ours"); mid = words(); got = clip.copied(lambda: copies(T(BOARD % 1)))
        ms = 1000 * (time.perf_counter() - t); return was, mid == "ours" and got == BOARD % 1 and lies() == was, f"{ms:.0f} ms"

    def go():
        with Clip() as clip: clip.put("ours")

    # what he can have copied
    _, ok, ms = lend(*HIS); check("text, web text, rich text, a picture and an app's own data", ok, ms)
    _, ok, ms = lend((8, DIB)); check("a picture alone", ok, ms)
    me = opened(); u.EmptyClipboard(); assert u.SetClipboardData(2, g.CreateBitmap(60, 40, 1, 32, bytes(range(240)) * 40)); u.CloseClipboard(); u.DestroyWindow(me); was = lies()
    with Clip() as clip: clip.put("ours")
    check("a picture that is there only as a bitmap", lies().get(8) == was[8] and was[8] and 2 in lies(), sorted(map(str, was)))
    art = g.CreateEnhMetaFileW(None, None, None, None); g.LineTo(art, 90, 60); me = opened(); u.EmptyClipboard(); assert u.SetClipboardData(14, g.CloseEnhMetaFile(art)); u.CloseClipboard(); u.DestroyWindow(me); was = lies()
    with Clip() as clip: clip.put("ours")
    check("a line drawing, as from a slide", lies() == was and len(was[14]) > 100, sorted(map(str, was)))
    _, ok, ms = lend(T("wörter 👋 " * 1_120_000)); check("a text of 20 MB", ok, ms)
    _, ok, ms = lend(); check("nothing at all: it is empty again", ok and lies() == {}, ms)
    _, ok, ms = lend(T("hunter2"), (MARKS[0], b"\0"), (reg("Clipboard Viewer Ignore"), b"")); check("a password, with the marks its manager put on it", ok, ms)
    drop = (15, bytes((c.c_uint32 * 5)(20, 0, 0, 0, 1)) + "C:\\a.txt\0C:\\b ü.txt\0\0".encode("utf-16-le")); _, ok, ms = lend(drop, (EFFECT, b"\2\0\0\0")); check("files he cut: still cut", ok, ms)
    LEFT = {"DataObject", "Ole Private Data", "FileContents", "FileGroupDescriptorW", "FileGroupDescriptor"}
    with Other("files", 200):
        was = lies(); t = time.perf_counter(); said = why(go); now = lies(); ms = 1000 * (time.perf_counter() - t); check("200 files copied in the file window", not said and {a: b for a, b in was.items() if a not in LEFT} == {a: b for a, b in now.items() if a not in LEFT} and now[15].count("ü".encode("utf-16-le")) == 200, f"{ms:.0f} ms {said}")
    with Other("sheet"): said = why(go)
    now = lies(); check("cells with the sheet they come from", not said and now.get("Embed Source", b"").count(b"cells") >= 2900 and words() == "cells" and "Ole Private Data" in now, f"{said} {[(a, len(b or '')) for a, b in now.items()]}")
    with Other("mail"): said = why(go); check("a file that is only in a mail cannot be kept: said, and left alone", "mail" in said and "FileContents" in lies(), said)
    with Other("hang"): n = u.GetClipboardSequenceNumber(); t = time.perf_counter(); said = why(go); took = time.perf_counter() - t; check("copied from a program that hangs: said after a second, nothing touched", "does not answer" in said and took < 3 and u.GetClipboardSequenceNumber() == n, f"{took:.2f} s, {said}")

    # other programs and he himself, in between
    copies(*HIS); his = lies()
    with Other("hold", 2.5): n = u.GetClipboardSequenceNumber(); t = time.perf_counter(); said = why(go); took = time.perf_counter() - t; check("another program has it open: said after half a second, nothing touched", "holding" in said and took < 2 and u.GetClipboardSequenceNumber() == n, f"{took:.2f} s, {said}")
    held = None
    def held_at_the_end():
        nonlocal held
        with Clip() as clip: clip.put("ours"); held = Other("hold", 1.5)
    said = why(held_at_the_end); check("another program has it open just when it should go back: it goes back a little later", until(lambda: lies() == his), said); held.__exit__()
    copies(*HIS); said = why(held_at_the_end); held.p.wait(); why(go); check("   also when the next one borrows it first", until(lambda: lies() == his), said); held.__exit__()
    with Clip() as clip: clip.put("ours"); copies(T("he copied this")); clip.put("ours too"); mid = words()
    check("he copies while it pastes: that is what he has afterwards", mid == "ours too" and words() == "he copied this")
    copies(*HIS)
    with Clip() as clip: clip.put("ours"); copies(T("he copied this last"))
    check("he copies at the very end: that stays", words() == "he copied this last")
    copies(*HIS)
    with Clip() as clip: clip.copied(lambda: copies(T(BOARD % 1))); mid = lies(); clip.put("ours")
    check("between two steps his things are there, for his own Ctrl+V", {a: mid.get(a) for a in his} == his and lies() == his)
    slow = lambda after, text: lambda: threading.Timer(after, copies, [T(text)]).start()
    with Clip() as clip: got = clip.copied(slow(.6, BOARD % 1), .2)
    time.sleep(.2); early = lies() == his; time.sleep(.7); check("an answer that comes after the end does not stay", got is None and early and lies() == his)
    with Clip() as clip: clip.copied(slow(.6, BOARD % 1), .2)
    copies(T("he copied this")); time.sleep(.9); check("   nor when he copied something in between: he has that", words() == "he copied this", words()[:40])
    copies(*HIS)
    with Clip() as clip: got = clip.copied(lambda: (copies(T(BOARD % 1)), copies(T(BOARD % 1))))
    check("a board that copies twice for one question", until(lambda: lies() == his, 1), words()[:40])

    # every way it can end
    class Stop(Exception): pass
    steps = [lambda x: x.put("one"), lambda x: x.copied(lambda: copies(T(BOARD % 1))), lambda x: x.put("two"), lambda x: x.copied(lambda: None, .05), lambda x: x.put("three")]; bad = []
    for n in range(len(steps) + 1):
        copies(*HIS)
        try:
            with Clip() as clip:
                for s in steps[:n]: s(clip)
                raise Stop
        except Stop: pass
        if lies() != his: bad.append(n)
    check("stopped at each of six steps", not bad, bad); clip.owed and clip.done.set(); copies(*HIS)
    def press(): raise Stop
    try:
        with Clip() as clip: clip.put("ours"); clip.copied(press)
    except Stop: pass
    check("the page is gone when it is asked", lies() == his); copies(*HIS)
    with Other("die") as x: mid = words(); x.p.wait(20)
    check("TerpPilot ends while it has it", mid == "ours" and lies() == his, words()[:40])
    copies(*HIS); on, end = threading.Event(), threading.Event(); said = []
    def going():
        try:
            with Clip() as clip: clip.put("ours"); on.set(); end.wait(5); clip.put("more of ours")
        except Trouble as e: said.append(str(e))
    t = threading.Thread(target=going); t.start(); on.wait(5); borrow.home(); mid = lies() == his; end.set(); t.join(); check("   and nothing of ours goes on it after that", mid and lies() == his and said, said)
    copies(*HIS); log = []
    def one(name):
        with Clip() as clip: clip.put(name); time.sleep(.1); log.append(words() == name)
    ts = [threading.Thread(target=one, args=(f"part {n}",)) for n in range(4)]; [t.start() for t in ts]; [t.join() for t in ts]; check("four parts of TerpPilot at once take turns", log == [True] * 4 and lies() == his, log)

    # what others get to know of it
    copies(*HIS)
    with Clip() as clip: clip.put("ours"); mid = lies()
    check("ours is marked: not for the clipboard history, not for his other devices", [bytes(mid.get(x) or b"")[:4] for x in ("ExcludeClipboardContentFromMonitorProcessing", "CanIncludeInClipboardHistory", "CanUploadToCloudClipboard")] == [b"\1", bytes(4), bytes(4)] and not {"CanIncludeInClipboardHistory"} & set(lies()))
    S = system.Clip(); until(lambda: "his own words" in S.past); copies(T("older words")); until(lambda: "older words" in S.past); copies(T("newer words")); until(lambda: "newer words" in S.past)
    with Clip() as clip: clip.copied(lambda: copies(T(BOARD % 1))); time.sleep(.1); clip.put("ours"); time.sleep(.1)
    until(lambda: borrow.free.is_set()); time.sleep(.3); one_ = list(S.past)
    with Clip() as clip: clip.put("ours"); copies(T("copied while it drew")); time.sleep(.1)
    until(lambda: "copied while it drew" in S.past); check("\"paste the one before\" knows his texts, and none of the board's or ours", one_[:2] == ["newer words", "older words"] and len(one_) == 3 and list(S.past) == ["copied while it drew", *one_] and S.now[0] == "text", [x[:30] for x in S.past])
    import pilot; from types import SimpleNamespace as Fake           # a chat program with two lines he copied earlier: typed, the first would be sent on its own
    copies(T("first line\r\nsecond line")); until(lambda: S.past[0].startswith("first")); copies(T("his own words")); until(lambda: S.past[0] == "his own words")
    app, typed, L = Fake(at=dict(window_id=0, pid=0), app="Chat", title="Ada", text="", rows={1: dict(id=1, role="Document", label="Message", value="")}, signature=lambda *a: 1), [], pilot.TerpPilot(None, None, lambda *a: True)
    app.read = lambda: app; L.shortcut = lambda keys, *a: (setattr(app, "text", app.text + words()), dict(ok=True, text=""))[1]
    L.host = H = Fake(terppilot=L, said="", approve=lambda *a: True, addons={}, hands=Fake(call=lambda what, **k: (typed.append(k.get("text")), dict(ok=True, text=""))[1])); Y = system.System.__new__(system.System); Y.host, Y.clip = H, S
    said = why(lambda: Y.do_paste(dict(do="sys", act="paste", n=2), app)); check("an older text of two lines into a chat program: in one piece, not typed line by line", app.text.splitlines() == ["first line", "second line"] and not typed and words() == "his own words" and not said, f"{app.text!r} typed {typed} then {words()!r} {said}")
    from injection_test import Native, Rig, READ         # the whole planner, and a program that is slow to read what it is to paste. The same words stand there already, so they prove nothing
    copies(T("hunter2"), (MARKS[0], b"\0")); until(lambda: S.now[0] == "private"); asked = []
    class Slow(list):
        def append(self, what):
            list.append(self, what)
            if "ctrl" in str(what): threading.Timer(2, lambda: setattr(app, "words", app.words + "\n" + words())).start()
    class Yes(Rig):
        def approve(s, what, item=""): asked.append((what, item)); return True
    app = Native(app="Chat.exe", title="Ada", text="first line\nsecond line"); app.did = Slow(); n = 1 + list(S.past).index("first line\r\nsecond line") + 1
    import chords; press, chords.press = chords.press, lambda window, keys, *a: window.did.append(keys)          # the window is made up, so nothing can really be pressed in it
    try: Yes(app, [dict(do="sys", act="paste", n=n)], READ, clip=S)
    finally: chords.press = press
    time.sleep(2.3); check("through the planner into a slow program: the older text goes in, never the password he copied last", app.words.split() == ["first", "line", "second", "line"] * 2 and words() == "hunter2" and len(asked) == 1 and len(app.did) == 1, f"{app.words!r} {app.did} asked {len(asked)} then {words()!r}"); S.close()


def page():
    """The real drawing and the real paste, in the test Chrome."""
    import strokes_test as st, strokes, board_test, borrow, system, pilot, lab_chrome as lc
    from types import SimpleNamespace as Fake
    g, tab = st.lab("https://excalidraw.com/"); strokes.picture = board_test.eyes(tab, g); S = strokes.Strokes(st.Host()); flow = {"do": "sketch", "scene": [st.FLOW]}
    try:
        copies(*HIS); his = lies(); r, ms, _ = st.run(S, flow, g); check("a drawing by hand: his things are back", r is None and lies() == his, f"{ms} ms | {r}")
        mine = []; on = threading.Event()               # he copies and pastes elsewhere while it draws
        def he(): time.sleep(1); mine.append(words()); copies(T("he copied this")); time.sleep(.3); mine.append(words()); on.set()
        threading.Thread(target=he).start(); r, ms, _ = st.run(S, flow, g); on.wait(5); check("he pastes and copies while it draws: both are his", mine == ["his own words", "he copied this"] and words() == "he copied this" and r is None, f"{mine} {words()[:40]!r} {ms} ms | {r}")
        copies(*HIS); x = strokes.Excalidraw(g, S.pen(g)); a = x.area; x.tool("t"); x.pen.press(a[0] + 300, a[3] - 60); time.sleep(.3); g.chars("an open text"); time.sleep(.2)
        with borrow.Clip(g) as clip: got = clip.copied(lambda: (x.pen.key("a", ("ctrl",)), x.pen.key("c", ("ctrl",))), 2)
        check("a text on the board was open for writing: its words do not stay", got == "an open text" and lies() == his, f"{got!r} {words()[:40]!r}"); x.pen.key("escape")
        with Other("files", 200):
            was = lies(); r, ms, _ = st.run(S, dict(flow, way="paste"), g); check("a drawing while 200 files are copied", r is None and lies()[15] == was[15], f"{ms} ms | {r}")
        for way, after in (("live", (.05, .25, .6, 1.2, 2, 2.8)), ("paste", (.1, .3, .5))):
            for at in after:
                copies(*HIS); S.halt = False; alarm = threading.Timer(at, S.stop); alarm.start(); r, ms, _ = st.run(S, dict(flow, way=way), g); alarm.cancel(); now = lies() == his; time.sleep(1.2)
                check(f"stop after {at} s, {way}", now and lies() == his, f"{ms} ms | {r} | {words()[:40]!r}")
        S.halt = False; copies(*HIS); (OUT / "box.html").write_text('<title>a box</title><textarea id=t aria-label="Note" rows=20 cols=80></textarea>', "utf-8"); tab.call("Page.navigate", url=(OUT / "box.html").as_uri()); time.sleep(2); g.read()
        old, L = "an older text, long enough to be pasted. " * 60, pilot.TerpPilot(None, None, lambda *a: True); H = Fake(terppilot=L, said="", approve=lambda *a: True, hands=None, addons={}); L.host = H
        Y = system.System.__new__(system.System); Y.host, Y.clip = H, system.Clip(); Y.clip.up.wait(2); H.addons["system"] = Y
        copies(T(old)); until(lambda: old in Y.clip.past); copies(*HIS); until(lambda: Y.clip.past[0] == "his own words"); box = next(r for r in g.body if r["label"] == "Note")
        said = ""
        try: Y.do_paste(dict(do="sys", act="paste", n=2, id=box["id"]), g)
        except Exception as e: said = repr(e)
        check("\"paste the one before\", a long one: it goes in, and what he copied last is still copied", tab.js("t.value") == old and lies() == his and not said, f"{len(tab.js('t.value') or '')} letters {words()[:40]!r} {said}"); time.sleep(.3); check("   and the order of his texts is as it was", list(Y.clip.past)[:2] == ["his own words", old]); Y.clip.close()
        tab.call("Page.navigate", url="https://excalidraw.com/"); time.sleep(5); g.read(); copies(*HIS); z = w.DWORD(); u.GetWindowThreadProcessId(P(g.at["window_id"]), c.byref(z)); import psutil; chrome = psutil.Process(z.value); assert "--user-data-dir=" + lc.PROFILE in chrome.cmdline()          # the test's own, and no other
        threading.Timer(1.2, lambda: [q.kill() for q in chrome.children(recursive=True)[::-1] + [chrome]]).start()
        try: r, ms, _ = st.run(S, flow, g)
        except Exception as e: r, ms = repr(e), 0
        check("the browser is gone in the middle of a drawing", r and until(lambda: lies() == his, 2), f"{ms} ms | {str(r)[:120]}")
    finally: lc.stop()


if __name__ == "__main__":
    if sys.argv[1:2] == ["other"]: other(*sys.argv[2:]); sys.exit()
    if sys.argv[1:2] == ["station"]:
        sys.stdout = sys.stderr = open(sys.argv[2], "w", encoding="utf-8", buffering=1); assert station() != "WinSta0", "this is his own clipboard; nothing was touched"
        try: (page if "page" in sys.argv else plain)()
        except BaseException: __import__("traceback").print_exc(); good.append(False)
        print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); os._exit(not all(good))
    import strokes_test as st; st.OUT = OUT; more = dict(most=420) if "page" in sys.argv else dict(most=140, turn=1.5)          # lab/check.py ends every test after 170 s
    sys.exit(st.apart(*sys.argv[1:], file=__file__, **more))
