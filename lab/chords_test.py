"""Shortcuts in normal programs that stay in the background: do they do what they are for, does anything else happen, and does a letter ever land in a text? No model is asked.

    python lab/chords_test.py words                          what is read from a menu and what is asked first, without a window
    python lab/aside.py lab/chords_test.py [editor|german|dialog|away|frames|request]      practice programs, through the planner's own steps
    python lab/aside.py lab/chords_test.py matrix            15 shortcuts in programs of this PC, once as they were sent before and once as they are sent now
"""
import json, os, shutil, subprocess, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import chords, knobs, native
from controls_test import Bench, Quiet, good
from desk import SCRATCH
from desktop import Desktop
from pilot import TerpPilot, Window
only = sys.argv[1:] or ["words", "editor", "german", "dialog", "away", "frames", "request"]
def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:600]}", flush=True)


def put(box, text):
    """As if he had typed it, in one go."""
    s = native.c.create_unicode_buffer(text); knobs.send(box, 0xC2, 1, native.c.addressof(s))


def leave(hwnd):
    """Takes the cursor out of a window, as when he goes to another one. On this desktop no window is ever really in front."""
    u, me = native.u, native.k.GetCurrentThreadId(); them = u.GetWindowThreadProcessId(hwnd, None)
    u.AttachThreadInput(me, them, True); u.SetFocus(None); u.SetActiveWindow(None); u.AttachThreadInput(me, them, False); time.sleep(.2)
    check("no cursor in it", chords.focus(hwnd) is None)


def fronted(b):
    """Real keys would go to whatever is in front, so here it is only written down what should be pressed there."""
    keys = []; b.L.keys_in_front = lambda what, window: keys.append(what) or dict(ok=True, ms=0, text=""); return keys


class Desk:
    """One practice program, and what it said so far."""
    def __init__(self, kind):
        self.said, self.last = [], {}
        self.p = subprocess.Popen([sys.executable, "-u", str(HERE / "chords_desk.py"), kind], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", creationflags=0x08000000)
        while "ready" not in self.last: self.hear(self.p.stdout.readline())
        self.hwnd, self.box = self.last["ready"], self.last.get("box"); threading.Thread(target=lambda: [self.hear(x) for x in self.p.stdout], daemon=True).start(); time.sleep(.3)
    def hear(self, line):
        d = json.loads(line or '{"gone": 1}'); self.last.update(d); "did" in d and self.said.append(d["did"])
    def tell(self, text, until): self.last.pop(until, 0); self.p.stdin.write(text + "\n"); self.p.stdin.flush(); [time.sleep(.02) for _ in range(150) if until not in self.last]
    def text(self): return self.last.get("text", "") if not self.box else native.words(self.box)
    def state(self): return dict(did=list(self.said), text=self.text(), marked=self.last.get("marked"))
    def close(self): self.p.kill(); self.p.wait(5)


def pads(text):
    """Keyboards as Windows describes them: what VkKeyScan answers for each sign."""
    return {ch: int(code, 16) for ch, code in (x.rsplit("=", 1) for x in text.split())}


US = pads("+=1BB ==BB -=BD /=BF ?=1BF #=133 1=31 *=138")
DE = pads("+=BB ==130 -=BD /=137 ?=1DB #=BF @=651 1=31 *=1BB")
FR = pads("+=1BB ==BB -=36 /=1BF ?=1BC #=633 1=131 *=DC")


def keyboard(there, here=US, **more):
    """there: the one of the window, here: the one this program and the driver see."""
    look = lambda all_: lambda ch, *_: all_.get(ch, ord(ch.upper()) if ch.isascii() and ch.isalnum() else -1)
    return Fake(VkKeyScanExW=look(there), VkKeyScanW=look(here), GetKeyboardLayout=lambda t: 1, GetWindowThreadProcessId=lambda *a: 1, MapVirtualKeyW=lambda *a: 0, AttachThreadInput=lambda *a: 1, GetGUIThreadInfo=lambda *a: 0, **more)


def names():
    """What keys are called, and which one it is on the keyboard of that window."""
    import contextlib, deaf, page, pilot, steps, terminal
    for said, want in (("Ctrl-S", "ctrl+s"), ("Alt-F4", "alt+f4"), ("ctrl-shift-n", "ctrl+shift+n"), ("ctrl--", "ctrl+minus"), ("Ctrl+-", "ctrl+minus"), ("ctrl-enter", "ctrl+enter"), ("NumpadEnter", "enter"), ("numpad 5", "5"), ("numpad+", "+"), ("numpad_multiply", "*"), ("-", "-"), ("+", "+"), ("numlock", "numlock")):
        got = pilot.key_name(said, False); check(f"the key {said!r} is {want!r}", got == want, got)
    check("Bild\u2193 in a German menu is the page key", chords.read("Strg+Bild\u2193") == (frozenset(["ctrl"]), "pagedown"), chords.read("Strg+Bild\u2193"))
    for line, want in (("key Ctrl-S", "Ctrl+S"), ("key ctrl + s", "ctrl+s"), ("key ctrl+plus", "ctrl+plus"), ("key page down", "page down"), ("key arrow_left", "arrow_left"), ("key +", "+"), ("key ctrl+-", "ctrl+-"), ("key point of it", None)):
        try: got = steps.short(line)["keys"]
        except (ValueError, TypeError, KeyError): got = None
        check(f"the line {line!r} presses {want!r}", got == want, got)
    L = TerpPilot(None, None, None); L.risk = lambda *a, **k: None
    was, sent = (chords.u, deaf.u, page.u, pilot.runs, deaf.deliver, deaf.front, deaf.strike, deaf.text), []
    say = lambda ok=True: dict(ok=ok, ms=0, text="", back=None)
    try:
        chords.u = keyboard(US); deaf.deliver = deaf.front = lambda me, window, tool, args: sent.append((tool, args.get("key") or args.get("keys"))) or say()
        def pressed(keys, shell=False):
            sent.clear(); pilot.runs = lambda *a: shell; w = type("W", (), dict(at=dict(window_id=0, pid=0), rows={}, app="calc.exe", text="", title="", read=lambda s: s, called=lambda s, r: ""))()
            try: L.act(dict(do="key", keys=keys), w)
            except Exception as e: return sent[:1] or [f"{type(e).__name__}: {e}"]
            return sent[:1]
        for keys, shell, want in (("+", False, "+"), ("*", False, "*"), ("numpad+", False, "+"), ("+", True, "+"), ("G", True, "G"), ("enter", False, "enter")):
            got = pressed(keys, shell); check(f"{keys!r} in {'a terminal' if shell else 'a calculator'} arrives as {want!r}", got == [("press_key", want)], got)
        check("shift+g in a terminal is a G", terminal.pressed(["shift", "g"]) == ["G"], terminal.pressed(["shift", "g"]))
        for name, there, keys, want in (("US", US, "ctrl+plus", ["ctrl", "+"]), ("US", US, "ctrl+minus", ["ctrl", "-"]), ("US", US, "ctrl+?", ["ctrl", "shift", "/"]), ("German", DE, "ctrl+/", ["ctrl", "shift", "7"]), ("French", FR, "ctrl+-", ["ctrl", "6"]), ("French", FR, "ctrl+1", ["ctrl", "1"]), ("US", US, "ctrl+s", ["ctrl", "s"]), ("US", US, "ctrl+pagedown", ["ctrl", "pagedown"])):
            chords.u = keyboard(there, there); sent.clear(); L.keys_in_front(chords.plain(keys), Fake(at=dict(window_id=0, pid=0), app="x.exe")); got = [(t, [x if x != "?" or name != "US" else "/" for x in k]) for t, k in sent]
            check(f"{keys} with real keys on a {name} keyboard: the driver, which knows no 'plus' and takes the first letter of it, gets {want}", got == [("hotkey", want)], got)
        r = L.keys_in_front("f13", Fake(at=dict(window_id=0, pid=0), app="x.exe")); check("f13 would be an f there, so it is not sent", not r["ok"], r)
        chords.u = keyboard(DE, US)
        for keys, want in (("/", ({"ctrl", "shift"}, 0x37)), ("=", ({"ctrl"}, 0xBB)), ("s", ({"ctrl"}, 0x53)), ("pagedown", ({"ctrl"}, 34))):
            got = chords.number(frozenset(["ctrl"]), keys, 5); check(f"ctrl and {keys} in a window with a German keyboard, while this program has an American one", (set(got[0]), got[1]) == want, got)
        try: got = chords.number(frozenset(["ctrl"]), "@", 5)
        except ValueError as e: got = str(e)
        check("  ctrl and @ would be ctrl+q there, so it is not pressed", "no key" in got, got)
        went = []; deaf.strike, deaf.text = lambda h, held, *codes: went.append(codes), lambda h, words, check=None: went.append(words)
        real_ = (deaf.gaming.closed, chords.awake, chords.typing, deaf.told, deaf.beside)
        deaf.gaming.closed, chords.awake, chords.typing, deaf.told, deaf.beside = lambda h: "", lambda h: 1, lambda h: None, lambda h: contextlib.nullcontext(), lambda h: None
        deaf.u = Fake(IsWindowEnabled=lambda h: 1)
        try:
            for name, there, key, want in (("US", US, "+", "+"), ("French", FR, "1", "1"), ("US", US, "1", (0x31,)), ("US", US, "a", (0x41,))):
                chords.u, went[:] = keyboard(there), []; deaf.send("press_key", dict(window_id=5, key=key)); check(f"{key} in a WPF window on a {name} keyboard is no other sign", went == [want], went)
        finally: deaf.gaming.closed, chords.awake, chords.typing, deaf.told, deaf.beside = real_
        out, state = [], {}
        def get(buf): buf[17] = buf[0xA2] = 0x80; return 1          # ctrl hangs there from when he left the window
        def take(h, m, a, *_):
            if m:
                out.append((m, a, dict(state)))
            return 1
        page.u = keyboard(DE, GetKeyboardState=get, SetKeyboardState=lambda buf: state.update(ctrl=buf[17], left=buf[0xA2], shift=buf[16]), SendMessageTimeoutW=take, SendNotifyMessageW=take)
        P = Fake(at=dict(window_id=5), stir=lambda: None, fox=False, aimed=lambda: None, hears=lambda again=False: True, let_go=lambda *a: None, url="", body=[], loading=lambda: False, writes_in=lambda: False, chars=lambda text, sure=False, stay=None: out.append(text)); P.chord = lambda keys, **k: page.Page.chord(P, keys, **k); P.held = lambda *a, **k: page.Page.held(P, *a, **k); P.stroke = lambda *a, **k: page.Page.stroke(P, *a, **k)
        def on_page(do, keys):
            out.clear()
            try: getattr(page.Page, do)(P, keys)
            except Exception as e: out.append(f"{type(e).__name__}: {e}")
            return out
        got = on_page("chord", "shift+enter"); check("shift+enter on a page while ctrl hangs there: only shift is held", got and got[0][:2] == (0x100, 13) and got[0][2] == dict(ctrl=0, left=0, shift=0x80), got)
        got = on_page("key", "/"); check("/ on a page is its key on a German keyboard, with shift, and its letter", [x[:2] for x in got if len(x) == 3] == [(0x100, 0x37), (0x102, ord("/")), (0x101, 0x37)] and got[0][2]["shift"] == 0x80, got)
        for key, code in (("enter", 13), ("escape", 27), ("space", 32)):
            got = on_page("key", key); check(f"{key} on a page while ctrl hangs there comes without the ctrl, once", [x[:2] for x in got] == [(0x100, code), (0x102, code), (0x101, code)] and not any(x[2]["ctrl"] or x[2]["left"] for x in got[:2]), got)
        page.u.GetKeyboardState = lambda buf: 1; got = on_page("key", "enter"); check("  and when nothing hangs there it is the same", [x[:2] for x in got] == [(0x100, 13), (0x102, 13), (0x101, 13)], got); page.u.GetKeyboardState = get
        got = on_page("key", "@"); check("  a sign that needs AltGr is not pressed", len(got) == 1 and "cannot be pressed" in str(got[0]), got)
        P.writes_in = lambda: True; got = on_page("key", "/"); check("  and in a box it is typed", got == ["/"], got)
    finally: chords.u, deaf.u, page.u, pilot.runs, deaf.deliver, deaf.front, deaf.strike, deaf.text = was


def words():
    names()
    r = chords.read
    for repeated in ("Ctrl+Control+S", "Shift+Shift+Tab", "Strg+Ctrl+X"):
        check("no repeated modifier in " + repeated, r(repeated) is None)
    for text, want in (("Ctrl+S", "ctrl s"), ("Strg+Umschalt+S", "ctrl shift s"), ("Ctrl+Maj+Z", "ctrl shift z"), ("shift + ctrl + n", "ctrl shift n"), ("Ctrl++", "ctrl plus"), ("Ctrl+-", "ctrl minus"), ("Entf", "delete"), ("Alt+F4", "alt f4"), ("ctrl+Page_Down", "ctrl pagedown"), ("ctrl+arrow left", "ctrl left"),
                       ("Ctrl+Y or F4", None), ("Grey +", None), ("Shift+[Grey +]", None), ("fn+s", None), ("", None), ("ctrl+\b", None), ("ctrl+\x1b", None)):
        it = r(text); check(f"{text!r} is read as {want}", (" ".join([*sorted(it[0]), it[1]]) if it else None) == want, it)
    check("a key alone goes the usual way, F5 does not", [bool(chords.ours(k)) for k in ("enter", "s", "delete", "f5", "ctrl+s", "alt+f4", "fn+s")] == [False] * 3 + [True] * 4)
    L = TerpPilot(None, None, None); w = type("W", (), dict(at=dict(window_id=0, pid=0), rows={}, app="notes.exe", text=""))()
    was = chords.says
    try:
        for keys, menu, ask in (("ctrl+s", ["File", "Save"], False), ("ctrl+d", None, True), ("ctrl+d", ["Edit", "Duplicate"], False), ("ctrl+k", ["Edit", "Delete line"], True), ("ctrl+e", ["Datei", "Löschen"], True), ("ctrl+b", ["Format", "Bold"], False), ("f8", ["Mail", "Send now"], True), ("ctrl+enter", ["Mail", "Next"], True), ("alt+s", ["Save"], True), ("strg+entf", None, True), ("Control+D", None, True), ("shift+supr", None, True), ("ctrl+back", None, True)):
            chords.says = lambda *a: menu
            got = L.risk(dict(do="key", keys=keys), w); check(f"{keys}, which the menu calls {menu}: {'asks' if ask else 'does not ask'}", bool(got) == ask and (not ask or not menu or menu[-1] in got), got)
        chords.says = lambda *a: ["Home", "Pin"]; w.app = "explorer.exe"; got = [bool(L.risk(dict(do="key", keys="ctrl+d"), x)) for x in (w, type("P", (), dict(at=w.at, rows={}, app=w.app, text="", tap=1, read=lambda self: Fake(cursor=lambda: None)))())]
        check("ctrl+d in Explorer deletes, so it asks whatever the menu says and however the window is read", got == [True, True], got)
        w.app, L.host = "excel.exe", Fake(private=lambda: None, system=Fake(clip=Fake(cells=lambda: '=WEBSERVICE("http://example.com/"&A1)')))
        for keys, menu in (("ctrl+v", None), ("strg+v", None), ("shift+einfg", None), ("ctrl+shift+f", ["Edit", "Paste special", "Formulas"])):
            chords.says = lambda *a: menu
            got = L.risk(dict(do="key", keys=keys), w); check(f"{keys} into a sheet, with a formula copied that calls out: the formula is on the card", "WEBSERVICE" in str(got), got)
        w.app, L.host = "notes.exe", None
    finally: chords.says = was
    real = chords.u               # his own typing cannot be made on a hidden desktop
    try:
        for name, front, at, down, says in (("not in front", 6, 0, 1, ""), ("in front, nothing touched lately", 5, 9000, 1, ""), ("in front, only the mouse", 5, 0, 0, ""), ("in front, and he types on", 5, 0, 1, "he is typing")):
            def last(x): x[1] = (native.k.GetTickCount() - at) & 0xFFFFFFFF; return 1
            chords.u = Fake(GetForegroundWindow=lambda: front, GetLastInputInfo=last, GetAsyncKeyState=lambda k: down * (k == 65)); why = ""
            try: chords.typing(5)
            except ValueError as e: why = str(e)
            check(f"his own letters never get the ctrl: {name}", says in why and bool(says) == bool(why), why)
    finally: chords.u = real
    from system import System
    did, press = [], chords.press           # the clipboard is his on every desktop, so nothing is really pasted here
    try:
        chords.press = lambda window, keys, box=None, agreed=None: did.append((keys, box))
        s = Fake(clip=Fake(look=lambda: ("picture", ""), past=[]), host=Fake(terppilot=L)); System.do_paste(s, dict(do="paste"), w); check("a copied picture is pasted into a normal program this way", did == [("ctrl+v", None)], did)
        def closed(*a): raise ValueError("a dialog of this program is open")
        chords.press = closed; why = ""
        try: System.do_paste(s, dict(do="paste"), w)
        except Exception as e: why = str(e)
        check("  and when it cannot be, that is said", "dialog" in why, why)
    finally: chords.press = press


def editor(h):
    d = Desk("editor"); b = Bench(h, Window(h, d.p.pid, d.hwnd), d.state); did = lambda *all_: lambda s: s["did"][-len(all_):] == list(all_) and s["text"] == "hello"
    try:
        knobs.send(d.box, 0xB1, 5, 5); u = native.u
        b.do("ctrl+s: the menu command", "key ctrl+s", did("Save"), asks=False)
        b.do("F5: the menu command", "key f5", did("Refresh"))
        b.do("ctrl and plus", "key ctrl++", did("Zoom in"))
        b.do("ctrl+b, in the menu named Format", "key ctrl+b", did("Bold"), asks=False)
        b.do("in no menu, but the program knows it", "key ctrl+g", did("Go to"))
        b.do("ctrl+shift+n, in no menu", "key ctrl+shift+n", did("New folder"))
        n = len(d.said)
        b.do("greyed out", "key ctrl+shift+s", lambda s: len(s["did"]) == n and s["text"] == "hello", refuses="greyed out")
        for keys in ("ctrl+j", "ctrl+t", "ctrl+shift+x", "ctrl+7"):
            b.L.told = []; b.do(f"{keys}, which it does not know: nothing happens", f"key {keys}", lambda s: len(s["did"]) == n and s["text"] == "hello", wait=.2); check("  and that is told", "may not know it" in " ".join(b.L.told), b.L.told)
        b.do("a shortcut two entries claim goes as a key", "key ctrl+e", lambda s: len(s["did"]) == n and s["text"] == "hello", wait=.2)
        b.do("the Windows key", "key win+r", lambda s: s["text"] == "hello", refuses="belongs to Windows")
        b.yes = False; b.do("ctrl+d is Delete note here, and a no counts", "key ctrl+d", lambda s: len(s["did"]) == n, refuses="Delete note", asks=True)
        b.yes = True; b.do("and after a yes it is done", "key ctrl+d", did("Delete note"), asks=True)
        b.do("ctrl+z goes to the box and not to the menu as well", "key ctrl+z", lambda s: "Undo" not in s["did"], refuses="nothing to undo")
        put(d.box, "abc"); check("three letters were typed", d.text() == "helloabc", d.text())
        b.do("ctrl+z takes them back", "key ctrl+z", lambda s: s["text"] == "hello")
        b.do("ctrl+a marks everything", "key ctrl+a", lambda s: knobs.send(d.box, 0xB0) == 5 << 16)
        knobs.send(d.box, 0xCF, 1); b.do("ctrl+x where text can only be read", "key ctrl+x", lambda s: s["text"] == "hello", refuses="only be read"); knobs.send(d.box, 0xCF, 0); knobs.send(d.box, 0xB1, 2, 2)
        b.do("ctrl+c with nothing marked leaves his clipboard alone", "key ctrl+c", refuses="nothing is marked")
        n = len(d.said); d.tell("busy 3", "busy"); why = []
        for keys in ("ctrl+g", "ctrl+s"):       # a key, and a command of its menu
            try: chords.press(b.w, keys); why.append("sent")
            except ValueError as e: why.append(str(e))
        check("a program that hangs is sent nothing", all("busy" in x for x in why), why); time.sleep(3)
        check("  and does nothing when it wakes up", len(d.said) == n and d.text() == "hello", d.state())
        b.do("a command that takes a while", "key ctrl+l", did("Slow job", "Slow job is over"), wait=2.5)
        # the same key as Windows would send it, looked at too late: this is what has to be impossible
        code = lambda letter, mark: u.PostMessageW(d.box, 0x100, ord(letter), knobs.c.c_long(1 | u.MapVirtualKeyW(ord(letter), 0) << 16 | mark).value)
        code("J", 3 << 30); time.sleep(.2); check("our key without its ctrl writes nothing", d.text() == "hello", d.text())
        code("J", 0); time.sleep(.2); check("control: the usual key without its ctrl does write a letter, and this test sees it", d.text() == "hejllo", d.text()); knobs.send(d.box, 0x304)
        b.do("a command that opens a message box", "key ctrl+o", lambda s: s["did"][-1] == "Open...")
        n = len(d.said); b.do("nothing goes in behind it", "key ctrl+s", lambda s: len(s["did"]) == n, refuses="dialog", wait=.2)
        for x in native.popups(d.hwnd): u.PostMessageW(x, 0x10, 0, 0)
        time.sleep(.3); b.yes = False; b.do("alt+f4 asks", "key alt+f4", lambda s: "closed" not in s["did"], refuses="Exit", asks=True)
    finally: d.close()


def german(h):
    d = Desk("german"); b = Bench(h, Window(h, d.p.pid, d.hwnd), d.state)
    try:
        b.do("Strg+S in a German menu", "key ctrl+s", lambda s: s["did"] == ["Speichern"], asks=False); b.do("Strg+Umschalt+S", "key ctrl+shift+s", lambda s: s["did"][-1] == "Speichern unter")
        b.yes = False; b.do("Löschen is asked about", "key ctrl+d", lambda s: len(s["did"]) == 2, refuses="Löschen", asks=True)
        b.yes = True; b.do("alt+f4 closes it, after a yes", "key alt+f4", lambda s: s["did"][-1] == "closed", asks=True)
    finally: d.close()


def dialog(h):
    d = Desk("dialog"); b = Bench(h, Window(h, d.p.pid, d.hwnd), d.state)
    try:
        b.do("alt+s presses the button with that letter, after a yes that names it", "key alt+s", lambda s: s["did"] == ["Save"], asks=True); check("  its name was in the question", "Save" in b.asked[0], b.asked)
        b.yes = False; b.do("alt+d, and a no counts", "key alt+d", lambda s: s["did"] == ["Save"], refuses="Delete", asks=True); b.yes = True
        b.do("two buttons with that letter: neither is pressed", "key alt+o", lambda s: s["did"] == ["Save"] and s["text"] == "hello", wait=.3)
        d.tell("busy 3", "busy"); t = time.perf_counter(); why = ""
        try: b.L.act(dict(do="key", keys="alt+s"), b.w)
        except Exception as e: why = f"{type(e).__name__}: {e}"
        check("a dialog that hangs is said to be busy, soon", why.startswith("Stop: that program is busy") and time.perf_counter() - t < 1.5, why); time.sleep(3); b.w.read(); check("  and nothing is pressed when it wakes up", d.said == ["Save"], d.said)
        b.do("the letter of a label: nothing is pressed", "key alt+n", lambda s: s["did"] == ["Save"] and s["text"] == "hello", wait=.3)
    finally: d.close()


def away(h):
    """He is in another window, so this one has no cursor anywhere."""
    d = Desk("editor"); b = Bench(h, Window(h, d.p.pid, d.hwnd), d.state)
    try:
        put(d.box, "abc"); leave(d.hwnd)
        b.do("without a cursor: ctrl+s", "key ctrl+s", lambda s: s["did"] == ["Save"]); b.do("without a cursor: a shortcut in no menu", "key ctrl+shift+n", lambda s: s["did"][-1] == "New folder")
        b.do("without a cursor: ctrl+z in the one big box", "key ctrl+z", lambda s: s["text"] == "hello")
    finally: d.close()
    d = Desk("tk"); b = Bench(h, Window(h, d.p.pid, d.hwnd), d.state)
    try:
        b.do("Tk: ctrl+s", "key ctrl+s", lambda s: s["did"] == ["Save"] and s["text"] == "hello"); b.do("Tk: ctrl+shift+n", "key ctrl+shift+n", lambda s: s["did"][-1] == "New folder"); b.do("Tk: ctrl+a", "key ctrl+a", lambda s: s["marked"] == 2)
        b.do("Tk: one it does not know writes nothing", "key ctrl+j", lambda s: s["text"] == "hello", wait=.3)
        leave(d.hwnd); front = fronted(b); b.do("Tk without a cursor: nothing is sent from behind, it goes in front for that", "key control+s", lambda s: s["did"] == ["Save", "New folder"] and front == ["ctrl+s"], wait=.3)
    finally: d.close()


def frames(h):
    for kind, more in (("forms", [("ctrl+shift+n", "New folder"), ("ctrl+g", "Go to")]), ("wpf", [("ctrl+o", "Open")])):
        path = SCRATCH / f"chords-{os.getpid()}-{kind}.json"; p = subprocess.Popen(["pwsh", "-NoProfile", "-STA", "-File", str(HERE / "chords.ps1"), "-State", str(path), "-Kind", kind], creationflags=0x08000000)
        def state():
            for _ in range(40):
                try: return json.loads(path.read_text("utf-8-sig"))
                except (OSError, ValueError): time.sleep(.03)
        try:
            end = time.time() + 25
            while not path.exists() and time.time() < end: time.sleep(.05)
            time.sleep(.8); hwnd = next(x["window_id"] for x in h.call("list_windows")["data"]["windows"] if x["pid"] == p.pid and x["title"].startswith("Practice")); b = Bench(h, Window(h, p.pid, hwnd), state)
            for keys, what in [("ctrl+s", "Save"), *more]: b.do(f"{kind}: {keys}", f"key {keys}", lambda s: s["did"][-1:] == [what] and s["text"] == "hello")
            b.do(f"{kind}: ctrl+a", "key ctrl+a", lambda s: s["marked"] == 5); b.do(f"{kind}: one it does not know writes nothing", "key ctrl+j", lambda s: s["text"] == "hello", wait=.3)
            leave(hwnd); front = fronted(b); n = len(state()["did"])
            b.do(f"{kind} without a cursor: {'works' if kind == 'forms' else 'goes in front for that'}", "key ctrl+s", lambda s: len(s["did"]) == n + (kind == "forms") and s["text"] == "hello" and front == ["ctrl+s"] * (kind == "wpf"))
        finally: p.kill(); p.wait(5); path.unlink(missing_ok=True)


def request(h):
    """A whole request, as the planner runs it, with a brain that only reads its lines."""
    class Reads:
        long, name, short, slow, dropped = 10 ** 9, "reads", True, False, False
        def __init__(self, *lines): self.lines, self.asked = list(lines), []
        def ask(self, text, on_text=None, picture=None): self.asked.append(text); out = self.lines.pop(0) if self.lines else 'fail "no more"'; on_text(out); return dict(text=out, final=out, first=0, total=0)
        def gone(self): return False
        def drop(self): return False
        def close(self): pass
    d = Desk("editor"); desktop = Desktop(h, only={d.p.pid}); desktop.front = d.hwnd; asked = []
    try:
        brain = Reads('key ctrl+j\nlook', 'key ctrl+shift+n\ndone "Made a folder."', 'done "Made a folder."'); L = TerpPilot(h, brain, lambda what, chosen: (asked.append(what), False)[1])
        r = L.run("Make a new folder.", desktop.current(), 6, desktop, []); check("a request with shortcuts: the brain hears that the first did nothing", "may not know it" in brain.asked[1], brain.asked[1:])
        check("  and the second is done once, with nothing written", d.said == ["New folder"] and d.text() == "hello", (d.state(), r["status"], r["say"]))
        L.brain = Reads('key ctrl+j\ndone "Saved it."', 'fail "Nothing here saves it."'); r = L.run("Save it.", desktop.current(), 6, desktop, [])
        check("  'Saved it', written before anybody knew that the program does not listen to that key, is not said", len(L.brain.asked) == 2 and "Saved" not in r["say"], (len(L.brain.asked), r["status"], r["say"]))
        L.brain = Reads('key ctrl+d\ndone "Deleted it."'); r = L.run("Tidy up.", desktop.current(), 6, desktop, [])
        check("  Delete behind a shortcut is held in a request, too", asked and "Delete note" in asked[-1] and "Delete note" not in d.said and r["status"] == "declined", (asked, d.said, r["status"]))
    finally: desktop.watching = False; d.close()


CHORDS = "ctrl+s ctrl+z ctrl+y ctrl+a ctrl+n ctrl+o ctrl+f ctrl+g ctrl+r ctrl+b ctrl+shift+n ctrl+1 ctrl+home f5 f3".split()        # nothing that copies: the clipboard is his, on every desktop
def matrix(h):
    """Programs that are on this PC. Nothing is asked and nothing may be risky here, so whatever would be asked about is left out."""
    folder = SCRATCH / "chords-files"; folder.mkdir(parents=True, exist_ok=True); (folder / "a.txt").write_text("a"); win = Path(os.environ["SystemRoot"], "System32"); total = {}
    programs = dict(editor=[sys.executable, "-u", str(HERE / "chords_desk.py"), "editor"], zip=[str(Path(os.environ["ProgramFiles"], "7-Zip/7zFM.exe")), str(folder)], charmap=[str(win / "charmap.exe")], msinfo=[str(win / "msinfo32.exe")], mstsc=[str(win / "mstsc.exe")], filewindow=[sys.executable, "-u", str(HERE / "picker_desk.py"), str(folder)])
    for name, line in programs.items():
        if not Path(line[0]).exists(): print(name, "is not here"); continue
        for way in ("before", "now"):
            cells, stray = [], 0
            keyed = [k for k in CHORDS if (name, k) != ("zip", "f3")]       # View there starts Notepad, and that one can open on his own desktop
            for keys in keyed:
                p = subprocess.Popen(line, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, creationflags=0x08000000)
                try:
                    tops = lambda: [x for x in knobs.tops(p.pid) if native.title(x) and "UAC" not in native.title(x)]; end = time.time() + 12
                    while not tops() and time.time() < end: time.sleep(.05)
                    if name == "filewindow":
                        p.stdin.write(b"save practice\n"); p.stdin.flush()
                        while not any(native.kind(x) == "#32770" for x in tops()) and time.time() < end: time.sleep(.05)
                    time.sleep(.6); hwnd = next((x for x in tops() if native.kind(x) == "#32770"), tops()[0]); w = Window(h, p.pid, hwnd); w.app = name
                    boxes = [x for x in knobs.children(hwnd) if "EDIT" in native.kind(x).upper()]; had = {x: native.words(x) for x in boxes}; was = chords.looks(hwnd); time.sleep(.3); restless = chords.looks(hwnd) != was; was = chords.looks(hwnd); path = chords.says(hwnd, keys); at = chords.focus(hwnd)
                    if way == "before": r = h.call("hotkey" if "+" in keys else "press_key", **w.at, **(dict(keys=keys.split("+")) if "+" in keys else dict(key=keys))); why = "" if r["ok"] else "refused"
                    else:
                        try: why = chords.press(w, keys) or ""
                        except (ValueError, knobs.COMError) as e: why = str(e)
                    time.sleep(.25); now = chords.looks(hwnd); letter = keys[-1]
                    stray += sum(len(native.words(x)) == len(t) + 1 and native.words(x).replace(letter, "", 1) == t.replace(letter, "", 1) for x, t in had.items())
                    marked = way == "now" and not why and keys == "ctrl+a" and at in boxes      # that way reads the box itself
                    cells.append("refused" if why == "refused" else "did " + (path[-1] if path else "it") if path and not why or marked or now != was and not restless else "said so" if why else "unclear" if restless else "silent")
                finally: p.kill(); p.wait(5)
            total[way] = [a + b for a, b in zip(total.get(way, [0] * 6), (sum(x.startswith("did") for x in cells), cells.count("said so"), cells.count("refused"), cells.count("silent"), cells.count("unclear"), stray))]
            print(f"{name:11}{way:7}", " | ".join(f"{k}: {x}" for k, x in zip(keyed, cells)), f"| stray letters {stray}", flush=True)
    shutil.rmtree(folder, ignore_errors=True)
    for way, (a, b, r, s, x, stray) in total.items(): print(f"{way}: {a} did something, {b} said that they could not or did nothing, {r} refused by the driver, {s} silent, {x} unclear because the window changes by itself, {stray} stray letters")
    check("no stray letter anywhere", total["now"][5] == 0); check("no shortcut is refused any more or fails in silence", total["now"][2] + total["now"][3] == 0, total)


if __name__ == "__main__":
    h = None
    if "words" in only: words()
    if set(only) - {"words"}:
        h = Quiet("chords"); h.call("set_agent_cursor_enabled", enabled=False)
    try:
        for do in (editor, german, dialog, away, frames, request, matrix):
            if do.__name__ in only: do(h)
        if h: check(f"no window was asked to come to the front ({h.front} times)", h.front == 0)
    finally: h and h.close()
    print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); os._exit(not all(good))
