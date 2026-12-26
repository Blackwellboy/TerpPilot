"""Programs that are deaf in the background: is the right way chosen before the first press, does each key arrive once, and is what worked remembered?

    python lab/deaf_test.py plain                                       what needs no window
    TERPPILOT_LAB=deaf python lab/aside.py lab/deaf_test.py [table] [qt ...]      practice windows on the hidden desktop, the real planner and driver, a scripted brain
        table   ten keys, ten shortcuts, ten letters and ten presses for each kind of window, as it was before deaf.py and now
        GLFW_DLL=...glfw3.dll       for the window made with GLFW

A hidden desktop has no window in front and no real keyboard. What the driver does "in front" is played there by Stage below: the window gets the cursor in its own thread,
the messages, and for programs that ask Windows itself the message that stands for the hardware. That the real window comes up and goes back again needs a real desktop.
"""
import ctypes as c, json, os, subprocess, sys, tempfile, time, types
from pathlib import Path
LAB = Path(__file__).resolve().parent; sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(LAB)]; sys.stdout.reconfigure(encoding="utf-8")
import chords, deaf, gaming, native
from native import u, w
good, only = [], sys.argv[1:]
KINDS = "down char told focus front state own-state own-raw own-mouse qt sdl glfw wpf forms".split()


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:1200]}", flush=True)
def until(f, wait=3):
    end = time.time() + wait
    while not (ok := f()) and time.time() < end: time.sleep(.02)
    return ok
def error(f, *a):
    try: return f"no error: {f(*a)!r}"
    except ValueError as e: return str(e)


def stopped_delivery():
    from contextlib import nullcontext
    from unittest.mock import patch
    sent = []
    def check_stop():
        if stopped: raise PermissionError
    def told(hwnd):
        nonlocal stopped
        stopped = stop
        return nullcontext()
    with patch.multiple(deaf, u=types.SimpleNamespace(IsWindowEnabled=lambda h: True), gaming=types.SimpleNamespace(closed=lambda h: False),
                        chords=types.SimpleNamespace(awake=lambda h: True, typing=lambda h: None, settled=lambda h: None,
                                                     read=lambda k: ([], "up"), number=lambda *a: ([], 38)),
                        beside=lambda h: None, told=told, strike=lambda *a: sent.append("key"), corner=lambda h: (0, 0),
                        click=lambda *a: sent.append("click")):
        for tool, action in (("press_key", "key"), ("click", "click")):
            for stop in (True, False):
                stopped = False
                sent.clear()
                try: deaf.send(tool, dict(window_id=7, key="up", x=1, y=1), check_stop); ok = not stop and sent == [action]
                except PermissionError: ok = stop and not sent
                check(f"{tool} when waking with stop={stop}", ok, sent)


def plain():
    stopped_delivery()
    with tempfile.TemporaryDirectory() as d:
        was = deaf.path, deaf.name, deaf.suspect, deaf.itself; deaf.path, deaf.name, deaf.suspect, deaf.itself = Path(d) / "deaf.json", lambda h: f"prog{h}|Class", lambda h: True, lambda h: h == 2
        try:
            check("a new one is told first", deaf.way(1, "keys") == "told"); check("one that reads the keyboard itself is brought up from the start", deaf.way(2, "keys") == deaf.way(2, "mouse") == "front")
            deaf.learn(1, "keys", "told", False); check("nothing came of it: the next time the other way", deaf.way(1, "keys") == "front"); check("  for keys, not for presses", deaf.way(1, "mouse") == "told")
            deaf.learn(1, "keys", "front", False); check("nothing in front either: back to the one that disturbs less", deaf.way(1, "keys") == "told")
            deaf.learn(1, "keys", "front", True); check("what was seen to work stays", deaf.way(1, "keys") == "front")
            for _ in range(2): deaf.learn(1, "keys", "front", False)
            check("  also after a key that had nothing to do", deaf.way(1, "keys") == "front"); check("another program is another matter", deaf.way(3, "keys") == "told")
            check("he is told once", (deaf.first(1), deaf.first(1), deaf.first(3)) == (True, False, True)); deaf.learn(1, "keys", "front", True); check("  and still once after that", not deaf.first(1))
            for junk in ("", "[]", '{"prog1|Class": 5}', '{"prog1|Class": {"keys": [1]}}', '{"prog1|Class": {"keys": {"front": "x", "up": 9}}}', "{"):
                deaf.path.write_text(junk, "utf-8"); check(f"a damaged file is no trouble: {junk}", deaf.way(1, "keys") == "told")
                deaf.learn(1, "keys", "told", False); check("  and is written anew", deaf.way(1, "keys") == "front", deaf.path.read_text("utf-8"))
            for n in range(10, 260): deaf.learn(n, "keys", "told", True)
            check("no more than 200 programs, the newest", len(deaf.kept()) == 200 and "prog259|Class" in deaf.kept() and "prog10|Class" not in deaf.kept())
            deaf.path.unlink(); check("deleted is forgotten at once", deaf.way(259, "keys") == "told" and deaf.points(259, "keys") == {})
            held = open(deaf.path, "w"); deaf.learn(1, "keys", "told", False); held.close(); check("a file that another program holds open breaks nothing", True)
        finally: deaf.path, deaf.name, deaf.suspect, deaf.itself = was
    import privacy; check("'delete everything' covers the file", any(name == "deaf.json" and goes for name, _, goes in privacy.FILES))
    # he types
    clock, down, was = [0.0], [], (deaf.u, deaf.time)
    deaf.time = types.SimpleNamespace(perf_counter=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s))
    deaf.u = types.SimpleNamespace(GetAsyncKeyState=lambda k: 0x8001 if down and clock[0] < down[0] and k == 65 else 0)
    try:
        down[:] = [4]; deaf.quiet(lambda: None); check("it waits until he has not typed for half a second", 4.4 < clock[0] < 4.7, clock)
        clock[0], down[:] = 0, [99]; check("he goes on typing: it gives up and says why", "he is typing" in error(deaf.quiet, lambda: None) and clock[0] < 17, clock)
        clock[0], down[:] = 0, []; deaf.quiet(lambda: None); check("only the mouse moved: half a second", clock[0] < .6, clock)
        def stop(): raise PermissionError
        clock[0], down[:] = 0, [99]
        try: deaf.quiet(stop); check("stop ends the waiting", False)
        except PermissionError: check("stop ends the waiting", clock[0] < .1)
    finally: deaf.u, deaf.time = was
    # to the front, with a pretend window and driver
    names = "u name native gaming Watch quiet watched path"; was, sent, said, sees, asks = {n: getattr(deaf, n) for n in names.split()}, [], [], [False], []
    up = [True]; Focus = type("Focus", (), dict(__init__=lambda s, *a: None, ms=0, back=True, __enter__=lambda s: s, __exit__=lambda s, *a: False))
    deaf.path = None; deaf.name = lambda h: "x"; deaf.Watch = lambda h: types.SimpleNamespace(saw=lambda wait: sees[0]); deaf.quiet = lambda check: None; deaf.watched = lambda h, what, how, go: go() or True; there = [0]
    deaf.u = types.SimpleNamespace(GetCursorPos=lambda p: 1, SetCursorPos=lambda *a: 1, GetForegroundWindow=lambda: there[0]); deaf.gaming = types.SimpleNamespace(keys_free=lambda: None)
    deaf.native = types.SimpleNamespace(untouched=lambda: 0, keep_focus=Focus, title=lambda h: "It", kind=lambda h: "Own")
    def call(tool, **a): sent.append(tool); return dict(ok=up[0] or tool != "bring_to_front", text="", ms=0)
    me = types.SimpleNamespace(check=lambda: asks and asks[0](), hands=types.SimpleNamespace(call=call), emit=lambda k, **f: said.append(k), focus_ms=0)
    def knob(f, *a):
        try: return dict(ok=True, text="", back=f(*a), ms=0)
        except ValueError as e: return dict(ok=False, text=str(e), back=None, ms=0)
    me.knob = knob; it = types.SimpleNamespace(at=dict(window_id=7, pid=1), app="It.exe"); go = lambda: (sent.clear(), said.clear(), deaf.front(me, it, "press_key", dict(it.at, key="up")))[2]
    try:
        r = go(); check("to the front: up first, then the key, once", r["ok"] and sent == ["bring_to_front", "press_key"], (r, sent)); check("  and he hears why", said == ["front"], said)
        up[0] = False; r = go(); check("Windows keeps another window in front: no real key goes out", not r["ok"] and "press_key" not in sent and "nothing was sent" in r["text"], (r, sent)); up[0] = True
        sees[0] = True; r = go(); check("the window changed while he typed: nothing is sent", not r["ok"] and not sent, (r, sent)); sees[0] = "moving"; r = go(); check("  but a video in it is no change", r["ok"] and sent[-1:] == ["press_key"], (r, sent)); sees[0] = False
        there[0] = 7; go(); check("it is in front already: nothing to explain", not said, said); there[0] = 0
        # a window that takes nothing from the background: what the driver says about it, in its own words
        NO, answer, asks_way = "Background delivery is not available for target window class 'It' on this event kind (mouse_click): it broke off. Retry this action with delivery_mode:\"foreground\"", [None], deaf.way
        me.hands.call = lambda tool, **a: (sent.append(tool), answer[0] if tool == "press_key" and "delivery_mode" not in a else dict(ok=True, text="", ms=0))[1]; deaf.way = lambda h, what: None
        def tries(text, **data): sent.clear(); answer[0] = dict(ok=False, text=text, data=data, ms=0); return deaf.deliver(me, it, "press_key", dict(it.at, key="up")), sent.count("press_key")
        check("nothing was sent from the background: it is done in front", (n := tries(NO, code="background_unavailable", effect="refused"))[1] == 2 and n[0]["ok"], n); check("  also said in other words", tries("not from there", code="background_unavailable", effect="refused")[1] == 2)
        check("  also by a driver that gives no more than its words", tries(NO)[1] == 2); check("it had begun when it broke off, so it may have arrived: never a second time", (n := tries(NO, code="background_unavailable", effect="unverifiable"))[1] == 1 and not n[0]["ok"], n)
        me.hands.call, deaf.way = call, asks_way
        def stop(): raise PermissionError
        asks[:] = [stop]
        try: go(); check("stop, when it has just come up: no key", False)
        except PermissionError: check("stop, when it has just come up: no key", sent == ["bring_to_front"], sent)
    finally: vars(deaf).update(was)
    # A video can go on moving even when the key did nothing.
    from unittest.mock import patch
    with patch.multiple(deaf, suspect=lambda h: True, native=types.SimpleNamespace(kind=lambda h: "Own"), learn=lambda *a: None,
                        Watch=lambda h: types.SimpleNamespace(saw=lambda wait: seen)):
        for seen in ("moving", "hidden", False, True):
            sent.clear()
            r = deaf.outcome(knob(deaf.watched, 7, "keys", "told", lambda: sent.append("up")))
            check(f"picture {seen}: sent once, only a change counts", sent == ["up"] and r["ok"] and bool(r["back"]) == (seen is not True), (sent, r))
    # what is written, letter by letter
    was, keys, letters = {n: getattr(deaf, n) for n in ("u", "native", "chords", "strike")}, [], []
    deaf.u = types.SimpleNamespace(GetKeyboardLayout=lambda t: 0, GetWindowThreadProcessId=lambda h, p: 1, VkKeyScanExW=lambda ch, k: u.VkKeyScanW(ch), GetWindowLongW=lambda h, i: 0); kind = ["Own"]; deaf.native = types.SimpleNamespace(kind=lambda h: kind[0])
    deaf.chords = types.SimpleNamespace(focus=lambda h: None, post=lambda h, m, a, b: letters.append(chr(a)), settled=lambda h, wait=0: True); deaf.strike = lambda h, held, *codes: keys.append((held, codes))
    try:
        deaf.text(1, "aB' ^\u20ac\n"); check("letters as keys, what can wait for another letter not", [k[1] for k in keys] == [(65,), (66,), (32,), (13,)] and keys[1][0] == ("shift",) and letters == ["'", "^", "\u20ac"], (keys, letters))
        kind[0] = "HwndWrapper[x]"; letters.clear(); n = [0]
        def later(): n[0] += 1; n[0] == 2 and stop()
        try: deaf.text(1, "x" * 5000, later); check("stop ends a long text", False)
        except PermissionError: check("stop ends a long text", len(letters) == 1000, len(letters))
    finally: vars(deaf).update(was)
    def late(stuck, held, *codes):              # stuck: at which look the program does not answer in time
        sent, n, was = [], [0], (deaf.chords, deaf.u)
        def settled(h, wait=0): n[0] += 1; return n[0] != stuck
        deaf.chords = types.SimpleNamespace(focus=lambda h: None, HELD=chords.HELD, settled=settled, post=lambda h, m, a, b: sent.append((a, m)))
        deaf.u = types.SimpleNamespace(GetWindowThreadProcessId=lambda *a: 1, AttachThreadInput=lambda *a: True, GetKeyboardState=lambda t: None, SetKeyboardState=lambda t: None, MapVirtualKeyW=lambda *a: 0)
        try: deaf.strike(1, held, *codes)
        except ValueError: return sent
        finally: deaf.chords, deaf.u = was
    check("it hangs on the letter: letter and ctrl still come up again", late(2, {"ctrl"}, 83) == [(17, 0x100), (83, 0x100), (83, 0x101), (17, 0x101)], late(2, {"ctrl"}, 83)); check("  on ctrl: that comes up, and no letter goes", late(1, {"ctrl"}, 83) == [(17, 0x100), (17, 0x101)], late(1, {"ctrl"}, 83))
    check("  on letters in a row: shift comes up", late(2, ("shift",), 65, 66)[-1] == (16, 0x101) and len(late(2, ("shift",), 65, 66)) == 6, late(2, ("shift",), 65, 66))
    was = deaf.native
    try:
        for kind_ in ("Qt6111QWindowIcon", "SDL_app", "GLFW30"): deaf.native = types.SimpleNamespace(kind=lambda h: kind_); check(f"{kind_}: single keys as everywhere, shortcuts told", (deaf.way(1, "keys"), deaf.way(1, "shortcut")) == (None, "told"), deaf.way(1, "keys"))
    finally: deaf.native = was


# ---- on the hidden desktop -------------------------------------------------------------
def tool():
    """The practice program whose own file says that it reads the keyboard itself, made by the compiler that is part of Windows."""
    exe, make = OUT / "deaf_own.exe", Path(os.environ["SystemRoot"], "Microsoft.NET/Framework64/v4.0.30319/csc.exe")
    if not exe.exists() and make.exists(): subprocess.run([str(make), "-nologo", "-out:" + str(exe), str(LAB / "deaf_own.cs")], check=True, creationflags=0x08000000)
    return exe


class Win:
    def __init__(self, kind):
        self.kind, self.file = kind, OUT / f"deaf-{kind}-{os.getpid()}.json"; self.file.unlink(missing_ok=True)
        if kind.startswith("own-") and not tool().exists(): raise LookupError("no compiler")
        line = [str(tool()), kind[4:], str(self.file)] if kind.startswith("own-") else ["pwsh", "-NoProfile", "-STA", "-File", str(LAB / "deaf_net.ps1"), kind, str(self.file)] if kind in ("wpf", "forms") else [sys.executable, str(LAB / "deaf_window.py"), kind, str(self.file)]
        self.p = subprocess.Popen(line, creationflags=0x08000000, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        if not until(lambda: self.p.poll() is not None or self.file.exists() and (self.state() or {}).get("hwnd"), 25) or self.p.poll() is not None:
            self.p.kill(); raise LookupError(self.p.stderr.read().decode("utf-8", "replace")[-300:])
        time.sleep(.4); self.hwnd = self.state()["hwnd"]; self.at = dict(window_id=self.hwnd, pid=gaming.owner(self.hwnd)); left, top = deaf.corner(self.hwnd)
        at = self.state().get("spot"); self.spot = (at[0] - left, at[1] - top) if at else (60, 120)
    def state(self):
        for _ in range(60):
            try: return json.loads(self.file.read_text("utf-8-sig"))
            except (OSError, ValueError): time.sleep(.01)
    def leave(self):
        """He works somewhere else."""
        inside(self.hwnd, None); time.sleep(.03)
    def into(self, part):
        if self.kind == "qt": Path(f"{self.file}.{part}").write_text(""); time.sleep(.15)
    def close(self): self.p.kill(); self.p.wait(5); self.file.unlink(missing_ok=True); self.file.with_suffix(".new").unlink(missing_ok=True)


def inside(hwnd, to):
    me, them = native.k.GetCurrentThreadId(), u.GetWindowThreadProcessId(hwnd, None)
    u.AttachThreadInput(me, them, True); u.SetFocus(w.HWND(to)); u.AttachThreadInput(me, them, False)


def stage(h, log):
    """The driver, except that what it would do in front is played: see above."""
    real, REAL = h.call, u.RegisterWindowMessageW("TerpPilotLabHardware")
    def call(tool, **args):
        if tool == "bring_to_front": log.append(tool); return dict(ok=True, text="", data={}, ms=0, image=None)
        if args.get("delivery_mode") != "foreground": return real(tool, **args)
        log.append(tool); hwnd = args["window_id"] if "window_id" in args else args["target"]["window_id"]; hard = lambda a, b: u.SendMessageTimeoutW(hwnd, REAL, a, b, 2, 800, c.byref(c.c_size_t()))
        inside(hwnd, hwnd); hard(999, 1)
        try:
            if tool == "click": left, top = deaf.corner(hwnd); deaf.click(hwnd, left + round(args["x"]), top + round(args["y"])); hard(1000 + 0x201, 1); hard(1000 + 0x201, 0)
            else:
                for keys in [args["text"]] if tool == "type_text" else [args.get("keys") or [args["key"]]]:
                    for k in keys if tool == "type_text" else [None]:
                        held, code = chords.number(*((frozenset(), k) if k else chords.read("+".join(keys)))); deaf.strike(hwnd, held, code); codes = [chords.HELD[x][0] for x in held] + [code]
                        for x in codes: hard(x, 1)
                        for x in codes[::-1]: hard(x, 0)
            chords.settled(hwnd)
        finally: hard(999, 0); inside(hwnd, None)
        return dict(ok=True, text="", data={}, ms=0, image=None)
    h.call = call


class Brain:
    long, name, short, slow, asking, dropped = 10 ** 9, "pretend", True, False, False, False
    def __init__(self, *answers): self.answers, self.heard = list(answers), []
    def ask(self, text, on_text=None, picture=None):
        self.heard.append(text); a = self.answers.pop(0) if self.answers else 'fail "Nothing more to say."'; on_text and on_text(a); return a


def desktop():
    from hands import Hands; from pilot import TerpPilot, Window
    h, log, said = Hands("deafkeys"), [], []; h.call("set_agent_cursor_enabled", enabled=False); stage(h, log)
    L = TerpPilot(h, None, lambda what, chosen: True, lambda k, **f: said.append(f["text"]) if k == "front" else None)
    TRIES = [("key", "up", dict(do="key", keys="up")), ("shortcut", "chord", dict(do="key", keys="ctrl+s")), ("letter", "text", dict(do="type", text="a")), ("press", "click", None)]
    now, rows = deaf.way, []; deaf.path = OUT / f"deaf-{os.getpid()}.json"; kinds = [k for k in only if k in KINDS] or KINDS

    def ten(x, window, what, step, n=10):
        """n times, one after the other: how often it arrived, and how long one took."""
        x.into("line" if what == "text" else "number"); L.brain = Brain('done "Yes."'); L.run("Is it there?", window); x.leave(); was, took = x.state()[what], []
        for _ in range(n):
            h.call("get_window_state", **x.at)          # the driver presses only what it has seen
            t = time.perf_counter()
            try:
                if step: L.told, L.pressed, L.halted = [], None, False; L.act(dict(step), window)
                else: L.send(window, "click", target=dict(kind="window", **x.at), x=x.spot[0], y=x.spot[1])
            except Exception as e: "-v" in sys.argv and print("     ", x.kind, what, repr(e)[:200])
            took.append(1000 * (time.perf_counter() - t)); time.sleep(.05)
        time.sleep(.3); got = x.state()[what]
        return (len(got) - len(was) if what == "text" else got - was), sorted(took)[n // 2]
    try:
        for kind in kinds if "table" in only or not only or kinds != KINDS else []:
            try: x = Win(kind)
            except LookupError as e: print(f"{kind} is not on this PC: {str(e).strip()[-120:]}", flush=True); continue
            try:
                sort, cells = native.kind(x.hwnd), {}
                for when in ("before", "now"):
                    deaf.way = now if when == "now" else lambda *_: None; deaf.path.unlink(missing_ok=True); log.clear(); said.clear(); window = Window(h, x.at["pid"], x.hwnd)
                    for name, what, step in TRIES:
                        if when == "now" and what in ("up", "click"): log.clear()
                        cells[when, name] = ten(x, window, what, step) + (len([y for y in log if y != "bring_to_front"]),)
                rows.append((kind, sort, cells, len(said))); show = lambda when: "  ".join(f"{n} {cells[when, n][0]:>2}/10 {cells[when, n][1]:>4.0f} ms{' front' * bool(cells[when, n][2])}" for n, *_ in TRIES)
                print(f"{kind:10}{sort[:34]:35}\n    before  {show('before')}\n    now     {show('now')}   said {len(said)} times {deaf.kept()}", flush=True)
                for n, *_ in TRIES: check(f"{kind}: no {n} arrives twice", cells["now", n][0] <= 10, cells["now", n])
                for n, *_ in TRIES: check(f"{kind}: no {n} got worse", cells["now", n][0] >= cells["before", n][0], (cells["before", n], cells["now", n]))
            finally: deaf.way = now; x.close()
        x = Win("forms"); box = native.parts(x.hwnd)[0][0]; t = time.perf_counter()
        for _ in range(200): deaf.way(box, "keys")
        print(f"which way, for a window that is not deaf: {5 * (time.perf_counter() - t):.2f} ms"); x.close()
        if not only or "ask" in only: ask(L, h, log, said, Window)
    finally: deaf.path.unlink(missing_ok=True); h.close()


def ask(L, h, log, said, Window):
    """Whole requests."""
    from eyes import Eyes, Reader; from sight_test import Hand
    def run(x, goal, *answers): L.brain = Brain(*answers); L.halted = False; x.leave(); r = L.run(goal, Window(h, x.at["pid"], x.hwnd)); time.sleep(.2); return r
    deaf.path.unlink(missing_ok=True); said.clear(); log.clear()
    if tool().exists():
        x = Win("own-raw")
        try:
            r = run(x, "Press up in it", 'key up\ndone "Up."', 'done "Up."'); check("a program that reads the keyboard itself: right with the first key, once, and he is told why it came up", x.state()["up"] == 1 and len(said) == 1 and "in front" in said[0], (r["status"], r["say"], x.state(), log, said))
            r = run(x, "Press up again in it", 'key up\ndone "Up."', 'done "Up."'); check("  the second time he is not told again", x.state()["up"] == 2 and len(said) == 1, (x.state(), said))
            L.brain = Hand(True); L.brain.answers = [lambda b: f'click {next(iter(b.ids.values()))[0]}\ndone "Pressed."', 'done "Pressed."']; L.halted = False; r = L.run("Press what is written there", Window(h, x.at["pid"], x.hwnd, None, Eyes(Reader()))); time.sleep(.2)
            check("  a press on something painted takes the same way, once", x.state()["click"] == 1 and "click" in log, (r["status"], r["say"], x.state(), log, L.brain.ids))
            r = L.send(Window(h, x.at["pid"], x.hwnd), "type_text", **x.at, text="a" * 301); check("  a long text is not typed in front, which would take seconds", not r["ok"] and "nothing was typed" in r["text"] and x.state()["text"] == "", r)
            over = Win("down")
            try:
                u.SetWindowPos(over.hwnd, w.HWND(-1), 0, 0, 0, 0, 0x13); time.sleep(.2); was = over.state()["click"], x.state()["click"]
                r = L.send(Window(h, x.at["pid"], x.hwnd), "click", target=dict(kind="window", **x.at), x=60, y=120); check("a real press is not given to a window that lies over the place", not r["ok"] and "lies over" in r["text"] and (over.state()["click"], x.state()["click"]) == was, r)
            finally: over.close()
        finally: x.close()
    said.clear(); log.clear(); x = Win("state")
    try:
        r = run(x, "Press up", 'key up\ndone "Up."', 'fail "It does not take that."')
        check("one that nobody can know beforehand: sent once, and the brain hears that nothing was seen", x.state()["up"] == 0 and len(L.brain.heard) == 2 and "nothing that can be seen changed" in L.brain.heard[1] and "Up." not in r["say"], (r["status"], r["say"], x.state(), L.brain.heard[1:]))
        check("  it was not sent a second time by itself", not log, log)
        r = run(x, "Press up", 'key up\ndone "Up."', 'done "Up."'); check("  the second request goes the right way at once", x.state()["up"] == 1, (r["status"], r["say"], x.state(), log, deaf.kept()))
    finally: x.close()


if __name__ == "__main__":
    if not only or "plain" in only: plain()
    if only != ["plain"]:
        import desk; OUT = desk.SCRATCH; OUT.mkdir(parents=True, exist_ok=True); desktop()
    print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); os._exit(not all(good))
