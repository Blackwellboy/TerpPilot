"""Presses that are more than a click: held for a while, double, middle, several rows, a key that stays down until he says stop. The first question is always
the same one: is it let go again, also when this program is ended the hard way in the middle?

    python lab/held_test.py plain                      no window that can be seen, no browser
    python lab/aside.py lab/held_test.py window page   a practice window (held.ps1) and a practice page (held.html)
"""
import ctypes as c, http.server, json, os, subprocess, sys, tempfile, threading, time
from ctypes import wintypes as w
from pathlib import Path
from types import SimpleNamespace as Fake
from urllib.request import Request, urlopen
LAB = Path(__file__).resolve().parent; SRC = LAB.parent / "src" if (LAB.parent / "src").is_dir() else LAB.parent; sys.path[:0] = [str(SRC), str(LAB)]; sys.stdout.reconfigure(encoding="utf-8")
import page  # first: it sets up Windows' accessibility
import held, reflex, strokes, words
from native import u
from pc import Trouble

good = []


def check(what, ok, more=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", what, "" if ok and not more else f"| {more}"[:700], flush=True)


def until(test, wait=2.0):
    end = time.perf_counter() + wait
    while not (ok := test()) and time.perf_counter() < end: time.sleep(.02)
    return ok


# ---- without a window that can be seen --------------------------------------------------
class Box:
    """A window of this process that is never shown, and every message that was put to it."""
    def __init__(self):
        self.got, up = [], threading.Event(); threading.Thread(target=self.run, args=(up,), daemon=True).start(); up.wait(5)

    def run(self, up):
        make = c.WinDLL("user32").CreateWindowExW; make.restype = w.HWND; make.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [c.c_int] * 4 + [w.HWND, w.HANDLE, w.HINSTANCE, c.c_void_p]
        self.hwnd, m, get = make(0, "Static", "held", 0, 0, 0, 10, 10, w.HWND(-3), None, None, None), w.MSG(), c.WinDLL("user32").GetMessageW; get.argtypes = [c.POINTER(w.MSG), w.HWND, w.UINT, w.UINT]
        up.set()
        while get(c.byref(m), None, 0, 0) > 0: self.got.append((time.perf_counter(), m.message))

    def has(self, message): return sum(x == message for _, x in self.got)


DIES = """import sys, time; sys.path.insert(0, sys.argv[1]); import held
from native import u
h = int(sys.argv[2]); post = lambda ms, **_: [u.PostMessageW(h, *m) for m in ms]
held.Held(h, h, "space", post, [(0x100, 32, 1)], [(0x101, 32, 1)], [(0x100, 32, 1)]); print("down", flush=True); time.sleep(30)"""


def plain():
    b = Box(); send = lambda ms, unless=None: unless and unless.is_set() or [u.PostMessageW(b.hwnd, *m) for m in ms]
    hold = lambda **more: (b.got.clear(), held.Held(b.hwnd, b.hwnd, "space", **{**dict(send=send, down=[(0x100, 32, 1)], up=[(0x101, 32, 1)], again=[(0x100, 32, 1)]), **more}))[1]
    p = subprocess.Popen([sys.executable, "-c", DIES, str(SRC), str(b.hwnd)], stdout=subprocess.PIPE, creationflags=0x08000000)
    p.stdout.readline(); was = until(lambda: b.has(0x100)) and not b.has(0x101); p.kill(); p.wait(); t = time.perf_counter()
    check("the program is ended in the middle: the key is let go", was and until(lambda: b.has(0x101) == 1), f"{1000 * (time.perf_counter() - t):.0f} ms later, {b.got[-3:]}")
    n = b.has(0x100); time.sleep(.2); check("and nothing more is sent", b.has(0x100) == n and b.got[-1][1] == 0x101)
    h = hold(seconds=1.0); check("it says at once that it holds", held.on() and until(lambda: b.has(0x100) == 1)); h.thread.join(3)
    until(lambda: b.has(0x101)); long = b.got[-1][0] - b.got[0][0]
    check("one second is one second, and it repeats like a keyboard", .97 < long < 1.15 and 8 < b.has(0x100) < 20 and b.has(0x101) == 1 and not held.on(), f"{long:.2f} s, {b.has(0x100)} times")
    h = hold(); time.sleep(.1); check("until he says stop", held.on() and held.let_go() == "space" and not held.on() and until(lambda: b.has(0x101) == 1)); check("the helper has gone too", h.helper.poll() == 0)
    h = hold(); h2 = hold(); check("a second one lets the first go", not h.thread.is_alive() and held.now is h2); held.let_go()
    check("another window's does not", (hold(), held.let_go(b.hwnd + 1), held.on())[1:] == ("", True)); held.let_go()
    def broken(ms, n=[0], **_):
        n[0] += 1
        if n[0] > 1: raise Trouble("gone")
        send(ms)
    h = hold(send=broken); h.thread.join(3); check("something fails in the middle: let go, and it is known why", until(lambda: b.has(0x101) == 1) and str(h.wrong) == "gone")
    why = []; h = hold(same=lambda: False, over=why.append); h.thread.join(3); check("another tab is showing: let go, and he is told", until(lambda: b.has(0x101) == 1) and why == ["that is no longer showing"], why)
    why, t = [], time.perf_counter(); h = hold(gone=lambda: time.perf_counter() - t > .62, over=why.append); h.thread.join(3); check("  where that can be asked quicker, not one more is sent to it", until(lambda: b.has(0x101) == 1) and b.got[-1][0] - t < .75 and why == ["that is no longer showing"], (b.got[-1][0] - t, why))
    S = strokes.Strokes(host()); hold(); check("it counts as busy, so Escape twice and a typed stop reach it", S.busy()); S.stop(); check("and stop lets go", not held.on())
    import gaming; closed, gaming.closed, S.poke = gaming.closed, lambda h: "", lambda window, act, at, step: S.careful
    try: here = Fake(at=dict(window_id=1), url="", title="", rows={}); one = S.serve(dict(do="drag", act="double", at=[1, 1], careful="Drop that on number 12"), here); check("what an add-on wants asked is about that step alone", S.careful is None and S.serve(dict(do="drag", act="double", at=[1, 1]), here) is None, one)
    finally: gaming.closed = closed
    hold(); S.close(); check("so does closing the program", not held.on())
    try: held.subprocess = Fake(Popen=lambda *a, **k: (_ for _ in ()).throw(OSError("no")), PIPE=-1, DEVNULL=-3); b.got.clear(); hold(); ok = False
    except OSError: ok = not b.got and not held.on()
    finally: held.subprocess = subprocess
    check("no helper, no press", ok)
    pen, real = strokes.Pen(b.hwnd), strokes.Pen.send; b.got.clear()
    def fails(ms, hold=()):
        if ms[0][0] == 0x202: raise Trouble("no")
        real(pen, ms, hold)
    pen.look(); b.got.clear(); over = threading.Event(); pen.gone = lambda: time.sleep(.05) or over.set(); real(pen, [(0x100, 32, 1)], unless=over); time.sleep(.05); n = b.has(0x100); pen.gone = lambda: False; real(pen, [(0x100, 32, 1)], unless=threading.Event())
    check("he says stop while the window is looked at, just before it repeats: that one is not sent", n == 0 and until(lambda: b.has(0x100) == 1), b.got); b.got.clear()
    pen.send = fails
    try: pen.press(1, 1); ok = False
    except Trouble: ok = until(lambda: [m for _, m in b.got if m != 0x200] == [0x201, 0x202])
    check("a plain click that fails in the middle: the button is let go too", ok, b.got)
    said(S, hold); corners(S, b, hold)


def corners(S, b, hold):
    """Said while it is only beginning, gone before it began, and a double click that would start a program."""
    same, win = (lambda: False), Fake(at=dict(window_id=b.hwnd))
    def tried(what):
        try: return what() or ""
        except Trouble as e: return f"! {e}"
    S.halt = True; got = tried(lambda: S.keep(hold(), "space", same)); check("stop just before the key goes down: it does not stay down", "you said stop" in got and not held.on(), got); S.halt = False
    got = tried(lambda: S.keep(hold(same=lambda: (_ for _ in ()).throw(Trouble("gone"))), "space", lambda: time.sleep(.8))); check("it ended by itself at once: not told as being held", got.startswith("!") and "gone" in got, got)
    h = hold(seconds=5); threading.Timer(.2, held.let_go).start(); got = tried(lambda: S.keep(h, "space", same)); check("he says it is enough: the planner is told not to begin again", "Do not hold it again" in got, got)
    row, kind, folders = (lambda label: [dict(role="ListItem", label=label)]), strokes.kind, strokes.carry.shows
    with tempfile.TemporaryDirectory() as d:
        for n in ("setup.exe", "notes.txt"): Path(d, n).write_text("")
        Path(d, "Trips").mkdir()
        try:
            strokes.carry.shows = lambda h, name: (d, []) if h == b.hwnd else ("", [])
            for where, label, want in (("CabinetWClass", "setup", "Run setup"), ("CabinetWClass", "setup.exe", "Run setup.exe"), ("CabinetWClass", "notes", None), ("CabinetWClass", "Trips", None), ("CabinetWClass", "Some program", "Open Some program"), ("Progman", "Bin", "Open Bin"), ("Tool", "tool.exe", "Run tool.exe"), ("Tool", "Ada", None), ("Tool", "notes.txt", None)):
                strokes.kind = lambda h: where
                got = S.opens(win, row(label)); check(f"a double click on {label} in {where}: {want or 'nothing to ask'}", got == want, got)
            for real, want in (([os.path.join(d, "setup.exe")], "Run setup"), ([os.path.join(d, "notes.txt")], None), ([], "Open setup")):
                strokes.kind, strokes.carry.shows = lambda h: "CabinetWClass", lambda h, name: ("", real); got = S.opens(win, row("setup")); check(f"in search results, on what is {os.path.basename(real[0]) if real else 'not certain'}: {want or 'nothing to ask'}", got == want, got)
        finally: strokes.kind, strokes.carry.shows = kind, folders
    from app import Session
    ends = lambda text, **s: Session.ends(Fake(**{**dict(terppilot=Fake(roll=Fake(on=False)), pending=None, active=None, his_part=lambda: "", routine=lambda: False), **s}), text)
    check("nothing held: these words are not spent", not ends("stop")); hold()
    check("held, nothing else going on: stop and enough let go", ends("stop") and ends("that's enough")); check("held in the middle of a job: stop ends the job as well", not ends("stop", active="a job") and ends("that's enough", active="a job"))
    check("a page scrolls by itself: stop ends that, and with a routine beside it all of it", ends("stop", terppilot=Fake(roll=Fake(on=True))) and not ends("stop", terppilot=Fake(roll=Fake(on=True)), routine=lambda: True) and ends("that's enough", terppilot=Fake(roll=Fake(on=True)), routine=lambda: True))
    check("held while a question is open: his word is the answer", not ends("good", pending=dict(yes=None)) and not ends("stop", pending=dict(yes=None))); held.let_go()


def host(yes=True, terppilot=None):
    h = Fake(asked=[], seen=[], said="", push=lambda **d: None, log=lambda *a, **d: None, brain=lambda k: Fake(), data=LAB)
    h.approve = lambda what, item="": (h.asked.append((what, item)), h.yes)[1]; h.yes = yes
    if not terppilot: from pilot import TerpPilot; terppilot = TerpPilot(None, None, h.approve)
    h.terppilot = terppilot; return h


def said(S, hold):
    row = lambda role, label: dict(role=role, label=label); win = Fake(rows={1: row("Button", "Record"), 2: row("ListItem", "Ada"), 3: row("Text", "Ada"), 4: row("Button", "Edit"), 5: row("Button", "Edit"), 6: row("Button", "This week")}, url="", at=dict(window_id=1))
    quick = lambda text: S.quick(reflex.plain(text), win)
    key = lambda k, **more: dict(do="drag", act="hold", key=k, **more)
    for text, want in {"Hold space until I say stop.": key("space"), "hold down the space bar for five seconds": key("space", seconds=5), "press and hold W": None, "hold the W key for 2 seconds": key("w", seconds=2), "hold down W": key("w", more=True),
                       "keep the left arrow pressed until I tell you to stop": key("left"), "hold shift": key("shift", more=True), "please hold space for half a second": key("space", seconds=.5), "hold the record button for 3 seconds": dict(do="drag", act="hold", at=1, seconds=3),
                       "press and hold record for two seconds": dict(do="drag", act="hold", at=1, seconds=2), "long press Ada": dict(do="drag", act="hold", at=2, seconds=1), "double click Ada": dict(do="drag", act="double", at=2), "double-click on Ada": dict(do="drag", act="double", at=2),
                       "middle click record": dict(do="drag", act="middle", at=1), "double click edit": None, "double click this": None, "double click it": None, "hold record": None, "hold on a second": None, "hold on": None, "hold up": None, "hold it": None, "hold the meeting for 5 minutes": None,
                       "hold the door for 5 seconds": None, "hold a second": None, "let go": None, "hold my calls until I say stop": None, "hold space until friday": None}.items():
        got = quick(text); check(f"he says: {text}", got == want, got if got != want else "")
    check("none of these words is a stop, or puts him on hold", not any(words.is_stop(x) or words.is_enough(x) or words.mode(x) or words.called_off(x) is not None for x in ("hold space until I say stop", "hold down the space bar for five seconds", "hold shift")))
    hold(); go = dict(do="drag", act="let go"); check("while it is held: let go, release it, that's enough", all(quick(x) == go for x in ("let go", "okay let go of space", "release it", "stop holding space", "that's enough")) and quick("double click Ada") != go)
    check("the planner knows that it is held", "space is held down" in S.around()); S.serve(go, Fake(at=dict(window_id=1))); check("and let go", not held.on() and not S.around())


# ---- the practice window and the practice page ----------------------------------------------
def tries(S, window, truth):
    """Runs a step the way the planner's steps run, and gives what went wrong, what came back, the time it took, and the truth."""
    def go(step, right=lambda s: True, why=None, asks=False, name="", wait=1.0):
        S.host.asked.clear(); t = time.perf_counter()
        try: back, bad = S.serve(dict(do="drag", **step), window), ""
        except Trouble as e: back, bad = None, str(e)
        ms = 1000 * (time.perf_counter() - t); ok = until(lambda: right(truth()), wait)
        ok = ok and (why.casefold() in bad.casefold() if why else not bad) and bool(S.host.asked) == asks
        check(name or str(step), ok, f"{ms:.0f} ms" if ok else f"{ms:.0f} ms | {bad or back} | asked {S.host.asked} | {truth()}"); return back
    return go


def id_of(window, role, name):
    window.read(); return next(i for i, r in window.rows.items() if r["role"] == role and (r.get("label") or "").startswith(name))


def windows(h):
    from desk import Desk; from pilot import Window
    d = Desk("held", "held.ps1"); front = u.GetForegroundWindow()
    try:
        found = next(x for x in h.call("list_windows", pid=d.pid)["data"]["windows"] if x.get("title") == "Held Room")
        win = Window(h, d.pid, found["window_id"]); win.read(); S = strokes.Strokes(host()); go = tries(S, win, d.state); last = lambda *x: lambda s: s["did"][-1:] == [*x]
        row = lambda n: id_of(win, "ListItem" if any(r["role"] == "ListItem" and (r.get("label") or "") == n for r in win.rows.values()) else "DataItem", n)
        print("rows:", [(i, r["role"], r.get("label"), r.get("selected")) for i, r in win.rows.items()][:60])
        go(dict(act="hold", at=id_of(win, "Button", "Record"), seconds=2), lambda s: s["did"][-1].startswith("Record held 2."), name="window: a button held for two seconds")
        go(dict(act="hold", at="Record", seconds=.5), lambda s: s["did"][-1].startswith("Record held 0."), name="window: half a second")
        back = go(dict(act="hold", at="Quiet button", seconds=.3), name="window: a hold that only gives a button the keyboard"); check("window: is not called done", "nothing else changed" in (back or ""), back)
        S.host.yes = False; n = len(d.state()["did"]); go(dict(act="hold", at="Hold to delete everything", seconds=1), lambda s: len(s["did"]) == n, why="did not say yes", asks=True, name="window: hold to delete asks, and his no counts"); S.host.yes = True
        go(dict(act="hold", at="Hold to delete everything", seconds=1), lambda s: s["did"][-1].startswith("Hold to delete everything held 1."), asks=True, name="window: with his yes it is held")
        go(dict(act="pick", rows=["Ada", "Cleo", "Edda"]), lambda s: s["orders"] == ["Ada", "Cleo", "Edda"], name="window: three rows of a table")
        go(dict(act="pick", rows=["Bo", "Dan"]), lambda s: s["orders"] == ["Bo", "Dan"], name="window: exactly those, not what was selected before")
        go(dict(act="pick", rows=["Finn"], hold="ctrl"), lambda s: s["orders"] == ["Bo", "Dan", "Finn"], name="window: one more"); go(dict(act="pick", rows=["Dan"], hold="ctrl"), lambda s: s["orders"] == ["Bo", "Finn"], name="window: one less")
        go(dict(act="pick", rows=["Bo", "Edda"], hold="shift"), lambda s: s["orders"] == ["Bo", "Cleo", "Dan", "Edda"], name="window: from one to another")
        go(dict(act="pick", rows=["Ada", "Otto"]), lambda s: s["orders"] == ["Ada", "Otto"], name="window: one that was out of view")
        go(dict(act="pick", rows=["b.txt", "d.txt"]), lambda s: s["files"] == ["b.txt", "d.txt"], name="window: a plain list")
        go(dict(act="double", at="c.txt"), last("Opened c.txt"), name="window: a double click opens"); go(dict(act="middle", at=[252, 726]), last("Pad Middle"), name="window: a middle click")
        go(dict(act="double", at="Otto"), lambda s: s["orders"] == ["Otto"], why="nothing", name="window: a table that asks where the real mouse is does not open, and that is said")
        go(dict(act="double", at="Quiet button"), name="window: a double click on a button that does nothing", why="nothing")
        n = len(d.state()["keys"]); go(dict(act="hold", key="w", seconds=1), lambda s: s["keys"][-1] == "up W" and s["keys"][n:].count("down W") > 8, name="window: a key held for one second")
        n = len(d.state()["keys"]); go(dict(act="hold", key="space"), lambda s: s["keys"][n:].count("down Space") > 3, name="window: a key until he says stop", asks=True, wait=2); S.stop(); check("window: let go at stop", until(lambda: d.state()["keys"][-1] == "up Space"), d.state()["keys"][-2:])
        s = d.state(); check("window: nothing stays held", s["down"] == "None" and s["mods"] == "None" and not held.on(), (s["down"], s["mods"])); check("window: the one in front stayed", u.GetForegroundWindow() == front)
        S.serve(dict(do="drag", act="hold", key="d"), win); on = held.on(); u.ShowWindow(found["window_id"], 7); check("window: put away while a key is held: let go", on and until(lambda: not held.on(), 3) and until(lambda: d.state()["keys"][-1] == "up D"), d.state()["keys"][-2:])
        n = len(d.state()["did"])
        try: S.serve(dict(do="drag", act="hold", at="Record", seconds=.3), win); bad = ""
        except Trouble as e: bad = str(e)
        check("window: a press while it is put away arrives, or he hears why not", bad or until(lambda: len(d.state()["did"]) > n), bad); u.ShowWindow(found["window_id"], 4); time.sleep(.3); win.read()
        S.serve(dict(do="drag", act="hold", key="d"), win); on = held.on(); d.p.kill(); check("window: its program ends while a key is held: let go", on and until(lambda: not held.on(), 3))
        for step in (dict(act="hold", key="d"), dict(act="double", at="c.txt"), dict(act="pick", rows=["Ada"])):
            try: S.serve(dict(do="drag", **step), win); bad = ""
            except Exception as e: bad = f"{type(e).__name__}: {e}"
            check(f"window: gone: {step} fails and nothing is held", bad and not held.on(), bad)
    finally:
        d.close()


def through(js, p, hwnd):
    """The way through the app itself: its queue, the planner with steps that are written down here, what he types, and the end of the program."""
    import soak_test as soak
    soak.how(); soak.parts.NOW = soak.parts.read("none"); now = soak.parts.NOW; now["voice"]["use"], now["ears"]["use"], now["addons"]["use"] = "none", "off", ["strokes"]
    s = soak.app.Session(soak.push, {p.pid}, soak.OUT / "data/calls"); down = lambda n: sum(k[:2] == ["down", "Space"] for k in js("keys")[n:])
    here = [dict(window_id=hwnd, pid=p.pid, app_name="chrome.exe", title="Held practice", is_on_screen=True, minimized=False, z_index=1, bounds=dict(width=900, height=700))]; soak.how(windows=here)
    calls = lambda: len([m for m in soak.got("claude") if "Warm up" not in m["what"]]); until(s.desktop.current); was, n = calls(), len(js("keys")); r = soak.ask(s, "Hold space until I say stop")
    check("the app: hold space until I say stop, without a model", r[0] == "done" and until(lambda: down(n) > 3) and held.on() and calls() == was, (r, calls() - was)); s.written("stop")
    check("the app: he types stop", until(lambda: js("keys")[-1] == ["up", "Space"]) and not held.on() and any("Let go of space" in x for x in soak.texts("note")), soak.texts("note"))
    r = soak.ask(s, "hold space until I say stop"); s.state = "live"; s.finish("dropped", kept=True); check("the app: the call ends, also when it only broke off", until(lambda: js("keys")[-1] == ["up", "Space"]) and not held.on(), r)
    soak.how(windows=here, steps=[dict(do="drag", act="pick", rows=["Ada", "Edda"]), dict(do="done", say="Ada and Edda are selected.")]); r = soak.ask(s, "select the two orders I told you about")
    check("the app: rows through the planner", r[0] == "done" and js("[...$('list').children].filter(x=>x.getAttribute('aria-selected')=='true').map(x=>x.textContent)") == ["Ada", "Edda"], r)
    soak.how(windows=here, steps=[dict(do="drag", act="hold", at="Quiet button", seconds=.3), dict(do="done", say="It is held.")]); r = soak.ask(s, "press that quiet one for a moment"); check("the app: a hold that did nothing: the planner reads that before its word counts", any("nothing else changed" in m["what"] or "nothing in the window changed" in m["what"] for m in soak.got("claude")), r)
    soak.how(windows=here, steps=[dict(do="drag", act="hold", key="w", seconds=8), dict(do="done", say="Held.")]); asked = len(soak.got("claude")); out = []; t = threading.Thread(target=lambda: out.append(soak.ask(s, "walk forward for a while"))); t.start()
    on = until(held.on, 8); s.written("stop"); t.join(8); time.sleep(.5); check("the app: stop in the middle of a job lets go and ends the job", on and js("keys")[-1] == ["up", "KeyW"] and out and out[0][0] == "stopped" and not held.on(), (on, out, js("keys")[-2:], len(soak.got("claude")) - asked))
    soak.how(windows=here); soak.ask(s, "hold space until I say stop"); on = held.on(); s.close(); check("the app is closed: let go", on and until(lambda: js("keys")[-1] == ["up", "Space"]) and not held.on(), js("keys")[-2:]); check("no thread died", not soak.died, soak.died)


def standing(hwnd, do):
    """Presses there while Windows says that the left button is down already, as after a click of his somewhere else that this window did not see the end of."""
    ready, end, k = threading.Event(), threading.Event(), c.WinDLL("kernel32")
    def run():
        them, me, keys = u.GetWindowThreadProcessId(hwnd, None), k.GetCurrentThreadId(), (c.c_ubyte * 256)(); u.AttachThreadInput(me, them, True); u.GetKeyboardState(keys); keys[1] = 0x80; u.SetKeyboardState(keys); ready.set(); end.wait(10); u.AttachThreadInput(me, them, False)
    t = threading.Thread(target=run, daemon=True); t.start(); ready.wait(3)
    try: do()
    except Trouble: pass
    finally: end.set(); t.join(3)


def raise_(hwnd):
    k, other = c.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(w.HWND(u.GetForegroundWindow()), None); u.AttachThreadInput(k, other, True); u.SetWindowPos(w.HWND(hwnd), w.HWND(0), 0, 0, 0, 0, 0x13); u.SetForegroundWindow(w.HWND(hwnd)); u.AttachThreadInput(k, other, False)


def roams(tab, js, S, g, go, where):
    """A browser gives each key to whatever has the cursor. He goes somewhere else while one is held: it ends there."""
    his, hwnd = "All of this is his, and none of it may go.", g.at["window_id"]
    tab.js("""document.body.insertAdjacentHTML('beforeend',`<div id=more><textarea id=his></textarea><input id=combo role=combobox aria-expanded=false aria-label=Town><div id=free contenteditable aria-label=Free>free</div><button id=buy onclick="window.bought=(window.bought||0)+1">Buy</button>
        <div role=listbox aria-label=Songs id=songs>${[...Array(40)].map((_,i)=>`<span role=option tabindex=-1>Song ${i}</span> `).join('')}</div></div>`);$('songs').onkeydown=e=>{const n=e.target.nextElementSibling;if(e.code=='ArrowDown'&&n){n.focus();e.preventDefault()}}""")
    to = lambda id: f"(e=>{{e.focus();if(e.setSelectionRange)e.setSelectionRange(9999,9999)}})($('{id}'))"
    def field(): page.field(hwnd).SetFocus()
    lost, gone = lambda: len(his) - len(js("$('his').value")), 0          # A browser tells a moment late that the cursor is elsewhere, so a letter that was on its way can still arrive there. Not a third one
    for name, begin, then, key in (("from one box into another", "note", "his", "backspace"), ("from a box with a list into another", "combo", "his", "backspace"), ("from no box into one", "", "his", "backspace"), ("from an editor into a box", "free", "his", "backspace"),
                                   ("from a box to a button", "note", "buy", "space"), ("from a row of a list into a box", "songs", "his", "down"), ("from a box into the address field", "note", field, "backspace")):
        if then is field and where != "in front": continue          # he can only click there when it is
        tab.js(f"document.activeElement.blur();window.bought=0;$('his').value='{his}';$('note').value=$('combo').value='x'.repeat(300);$('free').textContent='x'.repeat(300);" + ("$('songs').children[0].focus()" if begin == "songs" else begin and to(begin))); time.sleep(.4); g.read()
        n = len(js("keys")); threading.Timer(1.5, then if then is field else lambda: tab.js(to(then))).start()
        go(dict(act="hold", key=key, seconds=4), lambda s: his.startswith(js("$('his').value")) and lost() < 3 and js("window.bought") < 2 and 8 < sum(k[0] == "down" for k in s["keys"][n:]) < 100, why="somewhere else", asks=key == "backspace", name=f"page, {where}: a key is held, and he goes {name}: it ends there")
        gone += lost()
        if then is field: bar = page.clean(page.field(hwnd).GetCurrentPropertyValue(page.VALUE)); check("page:   and the address is as it was", bar.startswith("127.0.0.1") or "://" in bar, bar)
    print("   ", gone, "of his letters went, in all of them"); tab.js("$('songs').children[0].focus()"); time.sleep(.4); g.read(); go(dict(act="hold", key="down", seconds=1.2), lambda s: int((js("document.activeElement.textContent") or "Song 0").split()[-1]) > 8, name=f"page, {where}: an arrow that is held goes on from row to row"); print("   ", js("document.activeElement.textContent"))
    tab.js(f"$('note').value='x'.repeat(300);{to('note')}"); time.sleep(.4); g.read(); was = u.GetForegroundWindow()
    if where == "in front":
        threading.Timer(.8, lambda: raise_(HIS_WINDOW[0])).start(); threading.Timer(1.6, lambda: raise_(hwnd)).start()
        go(dict(act="hold", key="backspace", seconds=2.6), lambda s: 30 < 300 - len(js("$('note').value")) < 100, asks=True, name="page, in front: he looks at another window for a moment and comes back: it goes on"); print("   ", 300 - len(js("$('note').value")), "letters gone")
    tab.js("$('more').remove();$('note').value='';document.activeElement.blur()"); time.sleep(.3); g.read()


HIS_WINDOW = [None]             # what is in front while the page is worked behind it


def pages(h):
    import lab_chrome as lc
    class Serve(http.server.BaseHTTPRequestHandler):
        def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write((LAB / "held.html").read_bytes() if self.path == "/" else b"<title>Second</title><p>" + (b"Press &amp; Hold to confirm you are a human (and not a bot).<button>Press &amp; Hold</button>" if "human" in self.path else b"the second page"))
        def log_message(self, *a): pass
    port = lc.port(); web = http.server.ThreadingHTTPServer(("127.0.0.1", port), Serve); threading.Thread(target=web.serve_forever, daemon=True).start(); at = f"http://127.0.0.1:{port}/"
    try:
        p, hwnd = lc.start(h, at); time.sleep(3); tab = lc.Tab(next(x for x in lc.pages() if at in x["url"])["webSocketDebuggerUrl"]); front = HIS_WINDOW[0] = u.GetForegroundWindow()
        g = page.Page(h, p.pid, hwnd); g.app = "chrome.exe"; g.read()
        js = lambda x: json.loads(tab.js(f"JSON.stringify({x})") or "null"); S = strokes.Strokes(host()); go = tries(S, g, lambda: js("{log,keys,said:$('said').textContent,sel:[...$('list').children].filter(x=>x.getAttribute('aria-selected')=='true').map(x=>x.textContent)}"))
        go(dict(act="hold", at=id_of(g, "Button", "Record"), seconds=2), lambda s: s["said"].startswith("rec held 2."), name="page: a button held for two seconds"); print("   ", js("log"))
        go(dict(act="hold", at="Quiet button", seconds=.3), name="page: a hold that only gives a button the keyboard"); go(dict(act="hold", at="Off button", seconds=.3), why="disabled", name="page: a disabled one")
        tab.js("window.ev=[];for(const t of ['pointerdown','pointerup'])addEventListener(t,e=>ev.push(t.slice(7)+e.buttons),true);1"); x, y = g.point(g.rows[id_of(g, "Button", "Record")])
        for name, do in (("a click", lambda: g.tap(x, y)), ("a click of the pen", lambda: S.pen(g).press(x, y)), ("a hold", lambda: S.serve(dict(do="drag", act="hold", at="Record", seconds=.4), g))):
            for how, run in (("", lambda _, do: do()), (", with one of his own clicks left standing there", standing)): tab.js("ev.length=0;1"); run(hwnd, do); check(f"page: {name} goes down and up{how}", until(lambda: js("ev") == ["down1", "up0"], 1), js("ev"))
        S.host.yes = False
        for name in ("Hold to delete everything", "Hold to confirm"): n = len(js("log")); go(dict(act="hold", at=name, seconds=.5), lambda s: len(s["log"]) == n, why="did not say yes", asks=True, name=f"page: {name} asks")
        S.host.yes = True; go(dict(act="hold", at="Hold to confirm", seconds=1), lambda s: s["said"].startswith("conf held 1."), asks=True, name="page: and with his yes it is held")
        go(dict(act="pick", rows=["Ada", "Cleo", "Finn"]), lambda s: s["sel"] == ["Ada", "Cleo", "Finn"], name="page: three rows"); go(dict(act="pick", rows=["Bo", "Dan"]), lambda s: s["sel"] == ["Bo", "Dan"], name="page: exactly those")
        go(dict(act="pick", rows=["Bo"], hold="ctrl"), lambda s: s["sel"] == ["Dan"], name="page: one less"); go(dict(act="pick", rows=["Bo", "Edda"], hold="shift"), lambda s: s["sel"] == ["Bo", "Cleo", "Dan", "Edda"], name="page: from one to another")
        go(dict(act="double", at="Cleo"), lambda s: s["said"] == "Opened Cleo", name="page: a double click opens"); go(dict(act="middle", at="Pad"), lambda s: s["said"] == "Pad pulled", name="page: a middle click")
        n = len(lc.pages()); go(dict(act="middle", at="Second page"), lambda s: len(lc.pages()) == n + 1, name="page: a middle click opens a link in a new tab"); check("page: and this one is still showing", g.read().url.startswith(at) and "second" not in g.url, g.url)
        n = len(js("keys")); go(dict(act="hold", key="w", seconds=1), lambda s: s["keys"][-1] == ["up", "KeyW"] and sum(k[:2] == ["down", "KeyW"] for k in s["keys"][n:]) > 8, name="page: a key held for one second"); print("   ", js("keys")[n:n + 3])
        n = len(js("keys")); go(dict(act="hold", key="space"), lambda s: sum(k[:2] == ["down", "Space"] for k in s["keys"][n:]) > 3, name="page: a key until he says stop", wait=2); S.stop(); check("page: let go at stop", until(lambda: js("keys")[-1] == ["up", "Space"]), js("keys")[-2:]); print("   ", js("keys")[n:n + 4])
        S.host.asked.clear(); S.host.yes = False; n = len(js("keys")); go(dict(act="hold", key="enter", seconds=1), lambda s: len(s["keys"]) == n, asks=True, why="did not say yes", name="page: enter again and again asks"); S.host.yes = True
        check("page: nothing stays held", js("log").count("down rec") == js("log").count("up rec") and not held.on()); check("page: the window in front stayed", u.GetForegroundWindow() == front)
        tab.js("document.body.insertAdjacentHTML('beforeend','<div style=height:3000px></div>');log.length=0"); time.sleep(.3); go(dict(act="middle", at="Practice"), lambda s: True, name="page: a middle click on plain text does not leave the page scrolling", wait=.2)
        go(dict(act="hold", at="Record", seconds=.5), lambda s: s["said"].startswith("rec held 0."), name="page: and the next press arrives")
        tab.js("document.body.lastChild.remove();scrollTo(0,0)"); time.sleep(.3); through(js, p, hwnd); g.read()
        roams(tab, js, S, g, go, "behind")
        if g.fox:
            if front:   # a desktop that nobody sees has no window in front
                raise_(hwnd); time.sleep(.5); check("page: its window is in front now", u.GetForegroundWindow() == hwnd); roams(tab, js, S, g, go, "in front"); raise_(front); time.sleep(.5)
            lc.tab(at + "second"); time.sleep(1); other = lc.Tab(next(x for x in lc.pages() if "second" in x["url"])["webSocketDebuggerUrl"]); other.js("window.got=[];addEventListener('keydown',e=>got.push(e.code),true)"); tab.call("Page.bringToFront"); time.sleep(.6); g.read()
            real = S.unchanged; S.unchanged = lambda *a, **k: (other.call("Page.bringToFront"), time.sleep(.6), real(*a, **k))[-1]
            try: go(dict(act="hold", key="d", seconds=.5), why="another tab", asks=True, name="page: he goes to another tab just before a key is held: it is not pressed there")
            finally: S.unchanged = real
            check("page:   and that one got nothing", other.js("got.length") == 0, other.js("got.length")); tab.call("Page.bringToFront"); time.sleep(.6); g.read()
        lc.tab(at + "human"); time.sleep(1); S.serve(dict(do="drag", act="hold", key="d"), g); on = held.on(); urlopen(Request(f"http://127.0.0.1:{lc.PORT}/json/activate/" + next(x["id"] for x in lc.pages() if "human" in x["url"]), method="PUT"), timeout=5).read(); check("page: another tab came to the front: let go", on and until(lambda: not held.on(), 3)); time.sleep(1); g.read()
        go(dict(act="hold", at="Press & Hold", seconds=1), why="is his to give", name="page: proving that he is human stays his"); go(dict(act="hold", key="enter", seconds=1), why="is his to give", name="page: also with a key"); tab.close()
    finally:
        lc.stop(); web.shutdown()


if __name__ == "__main__":
    only = sys.argv[1:] or ["plain"]
    if "plain" in only: plain()
    if {"window", "page"} & set(only):
        from hands import Hands
        h = Hands("held"); h.call("set_agent_cursor_enabled", enabled=False)
        try:
            for name, do in (("window", windows), ("page", pages)):
                try: name in only and do(h)
                except Exception: import traceback; check(f"{name}: to the end", False, traceback.format_exc()[-600:])
        finally: held.let_go(); h.close()
    print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
