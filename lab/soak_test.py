"""A long day in a few minutes: everything that goes wrong between morning and night, done to stand-ins. No model, no window, no sound, no internet.
    python lab/soak_test.py [part ...]        parts: forgets net brain limit driver without disk files sleep call lock ears start over leak"""
import builtins, json, os, socket, subprocess, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
os.environ.setdefault("TERPPILOT_LAB", "soak")          # or a video that plays meanwhile keeps a spoken yes from counting
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import psutil
import accounts, app, chatgpt, ears, habits, hands, line, native, parts, pc
OUT = Path(tempfile.mkdtemp(prefix="soak-", dir=os.environ.get("TERPPILOT_OUT") or None)); MODE = OUT / "mode.json"; failed, died, seen = [], [], []
threading.excepthook = lambda a: a.exc_type is SystemExit or died.append(f"{a.thread.name}: {a.exc_value!r}")
real = subprocess.Popen


def popen(cmd, *a, **k):
    kind = {"fake-claude": "claude", "fake-codex": "codex", str(hands.DRIVER): "driver"}.get(str(cmd[0])) if isinstance(cmd, list) else None
    if not kind:
        return real(cmd, *a, **k)
    command = [sys.executable, str(Path(__file__).with_name("standin.py")), kind, str(MODE)]
    k["cwd"] = os.getcwd()
    if sys.platform != "win32":
        return real(command, *a, **k)
    # Give just this stand-in a wait-only handle to this test, even through a venv launcher.
    import _winapi as win
    me = win.GetCurrentProcess()
    owner = win.DuplicateHandle(me, me, me, win.SYNCHRONIZE, True, 0)
    try:
        command.insert(2, str(owner))
        k["startupinfo"] = subprocess.STARTUPINFO(lpAttributeList={"handle_list": [owner]})
        return real(command, *a, **k)
    finally:
        win.CloseHandle(owner)
subprocess.Popen = popen
accounts.program = lambda who: "fake-" + dict(claude="claude", chatgpt="codex")[who]
chatgpt.shutil = Fake(which=lambda n: "fake-codex"); chatgpt.servers = lambda: []
chatgpt.planner_overrides = lambda *a: ([], frozenset())
pc.playing, pc.volume = lambda: {}, lambda: None
LOCKED = [False]; native.locked = lambda: LOCKED[0]


class Net:
    """The internet: a port that answers or does not."""
    def __init__(self): self.s = None; self.port = 0; self.on()
    def on(self):
        self.s = socket.socket(); self.s.bind(("127.0.0.2", self.port)); self.port = self.s.getsockname()[1]; self.s.listen(50)
        threading.Thread(target=self.take, args=(self.s,), daemon=True).start()
    def take(self, s):
        try:
            while True: s.accept()[0].close()
        except OSError: pass
    def off(self): s, self.s = self.s, None; s.close(); [line.reaches("127.0.0.2", self.port, .3) for _ in range(2)]
net = Net(); parts.VOICE = ("ChatGPT", "127.0.0.2", net.port); parts.where = lambda m: ("Claude", "127.0.0.2", net.port)


def check(name, ok, more=""): print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if more != "" else ""), flush=True); ok or failed.append(name)
def how(**k):
    MODE.with_suffix(".t").write_text(json.dumps(k), "utf-8")
    for _ in range(100):
        try: return os.replace(MODE.with_suffix(".t"), MODE)
        except PermissionError: time.sleep(.01)          # a stand-in is just reading it
def free():
    """A port nobody has: several lanes run this test at the same time on one PC."""
    with socket.socket() as x: x.bind(("127.0.0.1", 0)); return x.getsockname()[1]
def begins():
    """How long a small program needs to start: 0.05 s on a quiet PC, a second and more on a full one."""
    t = time.time(); real([sys.executable, "-c", ""]).wait(); return time.time() - t
SLOW = min(5, max(1, sorted(begins() for _ in range(3))[1] / .15))         # what waits for a program waits longer on a full PC
def clear_up():
    """Ends what this test still has running. One that ended by itself just now is fine as well."""
    for p in psutil.Process().children(recursive=True):
        try: p.kill()
        except psutil.NoSuchProcess: pass

def until(test, wait=10):
    end = time.time() + wait * SLOW
    while not (r := test()) and time.time() < end: time.sleep(.02)
    return r
def push(**m): seen.append(m)
def texts(kind): return [m.get("text") or m.get("why") or "" for m in seen if m["t"] == kind]
def command(p):
    try: return p.cmdline()
    except psutil.Error: return []              # it ended while it was looked at
def kids(kind): return [p for p in psutil.Process().children() if kind in " ".join(command(p)[-2:-1])]
def got(kind):
    for left in range(50, -1, -1):
        try: return [m for l in open(f"{MODE}.log", encoding="utf-8") if (m := json.loads(l))["kind"] == kind]
        except ValueError:                              # a stand-in is just writing the last line
            if not left: raise
            time.sleep(.02)
def session(voice="none"):
    how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = voice, "off", ["none"]
    seen.clear(); return app.Session(push, set(), OUT / "data/calls")
def ask(s, text="do it", wait=30): t = time.time(); r = s.errand(text, wait); return r.get("status"), r.get("say") or "", round(time.time() - t, 1)
def later(s, *a): box = []; t = threading.Thread(target=lambda: box.append(ask(s, *a)), daemon=True); t.start(); return lambda wait=30: (t.join(wait), box and box[0])[1]
TWO = [dict(do="remember", note="one"), dict(do="remember", note="two"), dict(do="answer", say="Both are written down.")]


def net_():
    s = session(); check("a normal request", ask(s)[1] == "Fine."); how(steps=TWO, claude="half"); net.off(); t = time.time(); r = later(s, "remember one and two")
    said = until(lambda: any("cannot be reached" in x for x in texts("step")), 20); check("the internet goes away after the first step: he is told within seconds", said and time.time() - t < 12 * SLOW, f"{time.time() - t:.1f} s, {texts('step')}")
    time.sleep(1); how(steps=TWO); net.on(); t = time.time(); r = r(20); check("it comes back: the request goes on by itself", r and r[1] == "Both are written down.", (r, f"{time.time() - t:.1f} s after"))
    check("and no step ran twice", s.notes.all() == ["one", "two"], s.notes.all()); check("he was told once", sum("cannot be reached" in x for x in texts("step")) == 1)
    seen.clear(); how(claude="offline"); net.off(); r = later(s, "wait"); until(lambda: any("cannot be reached" in x for x in texts("step")), 20); t = time.time(); s.stop(); r = r(10); check("Stop ends the waiting at once", r and r[0] == "stopped" and time.time() - t < 2, (r, round(time.time() - t, 2)))
    n = len(got("claude")); r = ask(s, "set a timer for ten minutes for the pasta", 10); check("a short command needs no internet, as docs/OFFLINE.md says", r[0] == "done" and len(got("claude")) == n, r)
    app.LATE, was = 3, app.LATE; r = ask(s, "too long"); app.LATE = was; check("it does not wait for ever", r[0] == "error" and "Ask me again" in r[1], r); net.on(); how(); check("and the next one works", ask(s)[1] == "Fine.")
    how(claude="drops"); threading.Timer(1, how).start(); r = ask(s); check("a connection that broke for a moment costs nothing", r[1] == "Fine.", r)
    n = {m["pid"] for m in got("claude")}; seen.clear(); how(claude="drops"); app.LATE, was = 8, app.LATE; r = ask(s, "hotel"); app.LATE = was; n = len({m["pid"] for m in got("claude")} - n)
    check("something answers there, but it is no use: told once, few tries, and an end", r[0] == "error" and "Ask me again" in r[1] and n <= 6 and sum("cannot be reached" in x for x in texts("step")) == 1, (r, n, texts("step"))); how(); check("and the next one works", ask(s)[1] == "Fine.")
    r = line.socket.getaddrinfo; line.socket.getaddrinfo = lambda *a, **k: time.sleep(6) or r(*a, **k); t = time.time(); up = line.reaches("nowhere.invalid", 443, 1); line.socket.getaddrinfo = r; check("a name that is looked up in vain holds nothing up", not up and time.time() - t < 2, round(time.time() - t, 1))
    real, on = line.socket.create_connection, []
    def busy(*a, **k): raise TimeoutError("the model has the whole PC")
    def empty(*a, **k): raise ConnectionRefusedError("nobody listens there")
    for way, host, asking in ((empty, "localhost", True), (busy, "127.0.0.1", True), (busy, "192.0.2.1", True), (busy, "127.0.0.1", False)): line.socket.create_connection = way; on.append(line.reaches(host, 443, asking=asking))
    looked, line.socket.getaddrinfo = line.socket.getaddrinfo, lambda *a, **k: [(0, 0, 0, "", ("2001:db8::1", 443, 0, 0)), (0, 0, 0, "", ("192.0.2.1", 443))]
    def one(at, wait): return Fake(close=lambda: None) if at[0] == "192.0.2.1" else time.sleep(wait) or busy()
    line.socket.create_connection = one; t = time.time(); up = line.reaches("api.anthropic.com", 443, 2); line.socket.getaddrinfo = looked; check("an address of the new kind that leads nowhere does not hide the old one", up and time.time() - t < 1, (up, round(time.time() - t, 1)))
    line.socket.create_connection = real; check("an empty port on this PC is a missing model, and a PC too busy to answer is not", on == [False, True, False, False], on); return s


def brain():
    s = session(); how(steps=TWO, claude="half"); r = later(s, "remember one and two"); until(lambda: s.notes.all()[-1:] == ["one"]); how(steps=TWO); [p.kill() for p in kids("claude")]; r = r(20)
    check("the brain dies in the middle: the request is finished by a new one", r and r[1] == "Both are written down.", r); check("and no step ran twice", s.notes.all()[-2:] == ["one", "two"] and s.notes.all().count("one") <= 1, s.notes.all())
    how(claude="dies once"); r = ask(s); check("it dies on the first word", r[1] == "Fine.", r)
    how(claude="dies"); r = ask(s); check("it dies every time: one plain sentence, no loop", r[0] == "error" and len(r[1]) < 120, r); how(); check("and then works again", ask(s)[1] == "Fine.")
    how(claude="out"); r = ask(s); check("signed out: it says so", r[0] == "error" and "sign" in r[1].lower() and "Something broke" not in r[1], r); how(); check("signed in again: works", ask(s)[1] == "Fine.")
    until(lambda: s.goals >= 0)         # the planner that takes over after "signed out" must not be the one that dies
    n, new = len(kids("claude")), s.new_brain; begun = threading.Event(); s.new_brain = lambda: begun.set() or (time.sleep(1), new())[1]; how(claude="dies once"); r = later(s); begun.wait(5); s.stop(); r = r(10); s.new_brain = new; until(lambda: len(kids("claude")) <= n and not s.terppilot.brain.gone(), 5)
    check("Stop while a new brain starts: stopped, and no brain is left over", r and r[0] == "stopped" and len(kids("claude")) <= n and not s.terppilot.brain.gone(), (r, n, len(kids("claude")))); return s


def limit():
    s = session(); time.sleep(.5); n = len(kids("claude")); how(claude="limit"); r = [ask(s) for _ in range(12)][-1]; time.sleep(1.5)
    check("the plan is used up: it says until when", "resets 3pm" in r[1], r); check("and nothing piles up meanwhile", len(kids("claude")) <= n, (n, len(kids("claude")))); how(); check("works again after that", ask(s)[1] == "Fine."); return s


def driver():
    s = session(); [p.kill() for p in kids("driver")]; r = ask(s); check("the driver died: nobody notices", r[1] == "Fine.", r); check("one driver, not two", len(kids("driver")) == 1)
    time.sleep(1.1); how(driver="dies"); r = ask(s); how(); time.sleep(1.1); check("it keeps dying: an answer all the same, and works once it lives", r[0] and ask(s)[1] == "Fine.", r)
    n = len(got("driver")); time.sleep(1.1); how(driver="click"); r = s.hands.call("click", x=1, y=1); check("a click that may have happened is never done again by itself", not r["ok"] and [m["what"] for m in got("driver")[n:]].count("click") == 1, r["text"])
    hands.STUCK, was = 1, hands.STUCK; time.sleep(1.1); how(driver="hangs"); threading.Timer(.5, how).start(); t = time.time(); r = s.hands.call("list_windows"); hands.STUCK = was; check("it hangs: a new one takes over", r["ok"] and time.time() - t < 8, f"{time.time() - t:.1f} s"); return s



def without():
    """Cua Driver is not on this PC: he said no to it, or his virus scanner took it away."""
    import pilot
    at, usual, listed = OUT / "gone/cua-driver.exe", hands.DRIVER, (native.titles, native.shape); app.Hands = lambda *a: hands.Ready(*a, driver=at)
    try:
        try: hands.Hands("strict", driver=at); check("who cannot do without it is told", False)
        except OSError: check("who cannot do without it is told", True)
        s = session(); r = ask(s); check("no driver: it starts, and answers", r[:2] == ("answer", "Fine."), r); check("every line fits where it is cut", max(map(len, (hands.MISSING, hands.BROKEN))) <= 200)
        native.titles, native.shape = lambda: [(7, os.getpid(), "Order Desk"), (8, os.getpid(), "Behind")], lambda h: (10, 20, 810, 620, h == 8, 0); s.desktop.only = None; s.desktop.own = None; s.desktop.mine = lambda pid: False
        found = [(x["window_id"], x["title"], x["minimized"], bool(x["app_name"])) for x in s.desktop.windows()]; check("Windows itself says which windows are open", found == [(7, "Order Desk", False, True), (8, "Behind", True, True)], found)
        s.desktop.current = lambda: pilot.Window(s.hands, os.getpid(), 7)
        asked = lambda: [m for m in got("claude") if not str(m.get("what")).startswith("Warm up")]          # the next conversation is warmed up in the background, at any moment
        for step in dict(do="click", id=5), dict(do="set", name="City", value="Rome"), dict(do="key", keys="ctrl+s"), dict(do="open", app="Paint the town"):
            n = len(asked()); how(steps=[step, dict(do="done", say="Done.")]); r = ask(s, "press the button"); check(f"{step['do']}: says what is missing and how to get it, at once", r[0] == "fail" and r[1].startswith(hands.MISSING) and len(asked()) == n + 1, r)
        how(); r = ask(s); check("and the next question is answered", r[1] == "Fine.", r)
        at.parent.mkdir(); at.write_text(""); os.chmod(at, 0o600); s.hands.started = -99; check("it is there and does not start: that is something else", s.hands.call("click", x=1, y=1)["text"] == hands.BROKEN, s.hands.lack)
        hands.DRIVER = at; check("one that failed just now is not started over and over", not s.hands.call("click", x=1, y=1)["ok"]); s.hands.started = -99; r = s.hands.call("click", x=1, y=1); check("installed meanwhile: it works without a new start", r["ok"] and not s.hands.lack, r)
        [p.kill() for p in kids("driver")]; hands.DRIVER = usual; at.unlink(); time.sleep(.2); r = s.hands.call("click", x=1, y=1); check("taken away while TerpPilot runs: said the same way", r["text"] == hands.MISSING, r)
        gone = hands.Ready("gone", at); gone.close()
        try: gone.call("click", x=1, y=1); why = None
        except Exception as e: why = e
        check("a step that is still under way when it closes ends as it does with a driver", type(why) is RuntimeError, repr(why)); return s
    finally: app.Hands, hands.DRIVER, (native.titles, native.shape) = hands.Ready, usual, listed


def handless():
    """Setup lets him leave Cua Driver out: "TerpPilot can talk, but not press"."""
    # Ready checks the file it was given. A real installation on this PC
    # would make a mocked launch failure look like a broken driver.
    was, app.Hands = app.Hands, lambda session: hands.Ready(session, driver=OUT / "no-such-driver.exe")
    try: s = session(); r = ask(s); check("without Cua Driver it starts, and a question gets its answer", r[1] == "Fine.", r); check("he is told once what is missing", len(x := [t for t in texts("note") if hands.MISSING in t]) == 1 and x[0] in s.host.unsaid, texts("note")); return s
    finally: app.Hands = was


def disk():
    s = session(); no = lambda: (_ for _ in ()).throw(OSError(28, "No space left on device")); op, wt = builtins.open, Path.write_text
    builtins.open = lambda f, mode="r", *a, **k: no() if any(c in mode for c in "wa") and "data" in str(f) else op(f, mode, *a, **k); Path.write_text = lambda self, *a, **k: no() if "data" in str(self) else wt(self, *a, **k)
    try:
        r = ask(s, wait=10); check("a full disk: requests work", r[1] == "Fine.", r); how(steps=[dict(do="timer", seconds=1, **{"for": "tea"}), dict(do="answer", say="ok")]); r = ask(s, "timer", 10); check("a timer rings although it cannot be written down", until(lambda: texts("ring"), 5), (r, texts("ring")))
        how(steps=TWO[:1] + TWO[2:]); r = ask(s, "remember one", 10); check("the brain is told that a note could not be kept", "disk is full" in got("claude")[-1]["what"] and s.notes.all() == [], got("claude")[-1]["what"][:200])
        x = dict(id=1); h = Fake(lock=threading.Lock(), state=dict(schedules=[x], routines={}, watchers=[], course={}), path=OUT / "data/habits.json", host=s.host, unread=False); h.save = lambda: habits.Habits.save(h); h.jot = lambda: habits.Habits.jot(h)
        try: habits.Habits.take(h, "schedules", [x], True); why = None
        except (OSError, pc.Trouble) as e: why = str(e)
        check("he takes something off the list and the file cannot follow: that is said", "disk is full" in str(why), why); h.state["schedules"] = [x]; check("what ends by itself ends all the same", habits.Habits.take(h, "schedules", [x]) == [x]); check("he is told once", until(lambda: texts("note"), 6) and texts("note") == ["The disk is full. I keep working, but I cannot write anything down."], texts("note"))
    finally: builtins.open, Path.write_text = op, wt
    how(); check("room again: works", ask(s)[1] == "Fine."); return s


def files():
    d = OUT / "data"; d.mkdir(exist_ok=True); (d / "timers.json").write_text('{"at": 3}'); (d / "memory.md").write_bytes("- likes Käse\n".encode("cp1252")); (d / "habits.json").write_text("[1]"); s = session(); r = ask(s)
    check("broken timers and habits, and notes saved the old way: works", r[1] == "Fine." and s.notes.all() == ["likes Käse"], (r, s.notes.all())); check("the broken file is kept", (d / "timers.unreadable.json").exists())
    x = OUT / "x"; x.mkdir(exist_ok=True); (x / "settings.json").write_text("{oops"); sv = app.Server(port=free(), logs=x / "calls"); check("broken settings: the first day's, and it says so", sv.settings["record"] is True and "could not be read" in sv.lost and (x / "settings.unreadable.json").exists())
    end = time.monotonic() + min(10, 5 * SLOW)        # both still use the setup that the next test clears
    for name in ("waking", "warming"):
        worker = getattr(s, name, None)
        if worker is not None:
            worker.join(max(0, end - time.monotonic()))
        if worker is None or worker.is_alive():
            check("the setup is free to change", False, f"{name} did not start" if worker is None else f"{name} did not finish")
            return s
    keep, was = parts.NOW, parts.FILE; parts.NOW, parts.FILE = None, x / "setup.toml"; parts.FILE.write_text("[brain\nuse="); told = []; sv.push = lambda **m: told.append(m); t = threading.Thread(target=lambda: sv.prepare(), daemon=True); made, app.Session = app.Session, lambda *a, **k: no_more(); t.start()
    until(lambda: any(m["t"] == "broken" for m in told)); m = [m for m in told if m["t"] == "broken"][:1]; check("a slip in the setup file: it says where", m and "line 1" in m[0]["why"] and "setup.toml" in m[0]["why"], m); began = []
    def no_more(): began.append(1); raise SystemExit
    parts.FILE.write_text("[voice]\nuse=\"none\"\n"); check("put right: it goes on by itself", until(lambda: began, 8)); sv.closed.set(); app.Session, parts.NOW, parts.FILE = made, keep, was; return s


def sleep_():
    s = session(); time.sleep(.5); old = {p.pid for p in kids("claude")}; s.state, s.opened = "live", time.monotonic(); how(steps=TWO, claude="half"); r = later(s, "remember one and two"); until(lambda: "one" in s.notes.all()); how(steps=TWO); s.slept(120); r = r(20)
    check("a short sleep in the middle of a request: it is finished", r and r[1] == "Both are written down.", r); check("the call ended and says why, the microphone stays off", s.state == "idle" and app.ASLEEP in texts("ended") and not [m for m in seen if m["t"] == "again"], texts("ended"))
    how(claude="offline"); r = later(s, "old"); time.sleep(1); s.slept(9 * 3600); r = r(10); how(); check("a whole night: what was running is let go", r and r[0] == "stopped", r); r = until(lambda: s.terppilot.brain.p.pid not in old and not s.terppilot.brain.gone()) and ask(s); check("the brain is fresh in the morning", r and r[1] == "Fine.", r); return s


def call():
    s = session("chatgpt"); s.speakers.others = lambda back=8.0: False          # what is playing on this PC right now is no part of this
    check("a call opens", s.start("v=0", None) and s.state == "live"); s.opened -= 60; how(steps=TWO, claude="half", codex="ok"); r = later(s, "remember one and two"); until(lambda: "one" in s.notes.all())
    net.off(); how(steps=TWO, claude="offline", codex="drops"); until(lambda: s.state == "idle"); check("the call drops: he is told", until(lambda: any("call back" in x for x in texts("ended"))), texts("ended")); time.sleep(2); check("it does not ring while nothing is there", not [m for m in seen if m["t"] == "again"])
    how(steps=TWO); net.on(); check("the internet is back: the call comes back by itself", until(lambda: [m for m in seen if m["t"] == "again" and m.get("back")], 8)); check("a new call opens", s.start("v=0", None) and s.state == "live"); r = r(30); check("and the request from before was finished", r and r[1] == "Both are written down.", r)
    seen.clear(); s.end("", s.call); check("he hangs up himself: it stays off", s.state == "idle" and time.sleep(1.5) is None and not [m for m in seen if m["t"] == "again"])
    # it drops with two things under way, and the first try to call again fails: the second one is done all the same
    s.start("v=0", None); s.opened -= 60; how(steps=TWO, claude="half"); seen.clear(); n = len(s.notes.all()); s.jobs.put((s.epoch, "remember one and two", [], None)); until(lambda: any(m["t"] == "step" for m in seen)); s.jobs.put((s.epoch, "what is new", [], None)); s.dropped("x", s.call, False); how(steps=TWO, claude="offline", codex="refuses")
    try: s.start("v=0", None); came = True
    except RuntimeError: came = False
    how(steps=TWO); worked = lambda: [m["text"] for m in seen if m["t"] == "working"]; check("the first try to call again fails: what waited behind the running request is still done", not came and until(lambda: "what is new" in worked(), 8), worked()); until(lambda: not s.active and s.jobs.empty()); how(); s.start("v=0", None); s.end("", s.call)
    s.start("v=0", None); s.on_voice("heard", dict(text="My sister is called Ada.", final=True)); s.end("", s.call); time.sleep(.05); ask(s); talk = [("user", "My sister is called Ada.")]; check("something typed after a call: the next one still knows what the last was about", s.earlier() == talk, s.earlier())
    time.sleep(.05); (s.logs / "cut.jsonl").write_bytes(b'{"kind": "start"}\n{"kind": "heard", "text": "K\xc3'); check("  also when a call that said nothing came after it, and the PC went off in the middle of a line", s.earlier() == talk, s.earlier()); (s.logs / "cut.jsonl").unlink()
    was, s.voice.start = s.voice.start, lambda *a: (_ for _ in ()).throw(PermissionError(5, "Access is denied"))
    try: s.start("v=0", None)
    except Exception: pass
    s.voice.start = was; check("Codex cannot even be started: no log stays open, and nothing goes on as if a call were", not s.file and not s.desktop.eager and s.state == "idle", (s.file, s.desktop.eager))
    s.start("v=0", None); s.opened -= 60; s.mode = "hold"; s.dropped("x", s.call); check("on hold it does not call by itself", not [m for m in seen if m["t"] == "again"], texts("ended")); s.mode = None
    def drop(): seen.clear(); s.start("v=0", None); s.opened -= 60; threading.Thread(target=s.dropped, args=("x", s.call), daemon=True).start(); return until(lambda: s.ringing, 3)
    rang = lambda: [m for m in seen if m["t"] == "again"]
    net.off(); check("it wants to call back", drop()); s.stop(); net.on(); time.sleep(2.5); check("Stop: it does not call back any more", not rang() and "do not call back" in texts("ended")[-1], texts("ended"))
    LOCKED[0] = True; drop(); time.sleep(2.5); check("the microphone does not open behind the lock screen", not rang()); LOCKED[0] = False; check("but once he is back", until(rang, 4))
    looks, back, ahead = line.reaches, app.BACK, [0]; app.time = Fake(**vars(time)); app.time.monotonic = lambda: time.monotonic() + ahead[0]          # this clock runs on while the PC sleeps
    def looked(look): line.reaches = lambda *a, asking=False: looks(*a, asking=True) if asking else look(*a)            # the thread that watches the line asks as before
    def nap(there): ahead[0] += 30; looked(lambda *a: True); return there
    def falls(look, first=lambda: None):
        """first: what happens while the call is put away."""
        line.reaches = looks; until(lambda: s.tick and app.time.monotonic() - s.tick < 5); seen.clear(); s.start("v=0", None); s.opened -= 60; looked(look); ends = s.finish; s.finish = lambda *a, **k: (first(), ends(*a, **k))
        try: s.dropped("x", s.call)
        finally: del s.finish
        return rang(), texts("ended")[-1]
    r = falls(lambda *a: True); check("the internet is there at once: it calls back", r[0], r)
    r = falls(lambda *a: nap(True)); check("the PC sleeps while it looks for the internet: the microphone stays off", not r[0] and "do not call back" in r[1], r)
    r = falls(lambda *a: nap(False)); check("  also when only the look after that finds it", not r[0] and "do not call back" in r[1], r)
    r = falls(lambda *a: True, lambda: nap(True)); check("  and when it slept before the first look, while the call was put away", not r[0] and "do not call back" in r[1], r)
    app.BACK = .5; r = falls(lambda *a: time.sleep(1) or True); check("it is found when the two minutes are over: too late", not r[0] and "did not come back" in r[1], r)
    def locks(*a):
        LOCKED[0] = True
        return True
    try:
        r = falls(locks)
        check("the PC locks while the line is checked: it does not call back", not r[0], r)
    finally:
        LOCKED[0] = False
    r = falls(lambda *a: True, lambda: time.sleep(1)); check("  they begin when the call drops, and not once it is put away", not r[0] and "did not come back" in r[1], r); line.reaches, app.BACK, app.time = looks, back, time
    s.start("v=0", None); s.opened -= 60; box = []; threading.Thread(target=lambda: box.append(s.approve("Post", "Hello")), daemon=True).start(); until(lambda: s.pending); s.on_voice("said", dict(text="Post: Hello. Should I?", final=True)); check("the question was heard", s.pending["put"])
    s.dropped("x", s.call); s.start("v=0", None); s.settled("yes", time.perf_counter()); time.sleep(.3); check("a yes in the next call, before the question was asked there, is no yes", not box and s.pending, box)
    n = len(got("codex")); check("it is asked again there", until(lambda: any("Should I" in m["what"] for m in got("codex")[n:]), 5)); s.on_voice("said", dict(text="Post: Hello. Should I?", final=True)); s.settled("yes", time.perf_counter()); check("and then a yes counts", until(lambda: box, 2) == [True], box); return s


def lock():
    s = session(); w = threading.Event.wait; threading.Event.wait = lambda self, t=None: w(self, t / 100 if t and t > 5 else t); LOCKED[0] = True       # the minutes go by quickly
    def held(): box = []; t = threading.Thread(target=lambda: box.append(s.approve("Post", "Hello")), daemon=True); t.start(); return t, box
    try:
        t, box = held(); t.join(5); check("a question behind the lock screen stays open", t.is_alive() and s.pending); LOCKED[0] = False; t.join(6 * SLOW); check("nobody answers after that either: it is a no", box == [False], box)
        t, box = held(); t.join(5 * SLOW); check("without a lock screen it is a no after the usual time", box == [False], box); LOCKED[0] = True; t, box = held(); t.join(4); s.answer(True, "test"); t.join(2 * SLOW); check("his yes counts when he is back", box == [True], box)
        s.state = "live"; t, box = held(); t.join(3 * SLOW); check("with a call open the lock screen changes nothing: a no after the usual time", box == [False], box); s.state = "idle"
    finally: threading.Event.wait = w; LOCKED[0] = False
    return s


def ears_():
    import numpy as np
    keep, parts.NOW = parts.NOW, parts.read("none"); parts.NOW["ears"]["use"] = "stand-in"; load, read, n = ears.load, ears.read, [0]; loud = (np.sin(np.arange(16000) / 5) * 9000).astype(np.int16).tobytes(); still = bytes(2 * 16000 * 2)
    def breaks(model, sound, *names): n[0] += 1; assert model == "new", "the graphics card forgot it"; return "hello there"
    ears.voices = lambda: None; ears.load, ears.read, got = lambda *a: "new", breaks, []; e = ears.Ears(lambda text, *t: got.append(text), "old"); e.up.wait(5); e.feed(still); e.feed(loud); e.feed(still)
    check("the model for hearing is lost: it is loaded again, and nothing is missed", until(lambda: got, 5) == ["hello there"], (got, n)); ears.read = lambda *a: 1 / 0
    for _ in range(5): e.feed(loud); e.feed(still); time.sleep(.2)
    check("it never works again: the voice takes over, and no sound piles up", until(lambda: e.model is None, 5) is True and (e.feed(loud), e.sound.qsize())[1] == 0, e.failed); ears.load, ears.read, parts.NOW = load, read, keep


def start():
    x = OUT / "y"; one, two = free(), free(); a = app.Server(port=one, logs=x / "calls"); a.run(); check("it knows itself on the port", app.another(one)); other = socket.socket(); other.bind(("127.0.0.1", two)); other.listen(); check("and a stranger", not app.another(two)); c = app.Server(port=two, logs=x / "calls")
    try: c.run(); taken = False
    except OSError: taken = True
    other.close(); c.run(); check("the port gets free a moment later: the same start goes on", taken and app.another(two))
    b = app.Server(port=one, logs=x / "calls")
    try: b.run(); check("the second start is refused", False)
    except OSError: check("the second start is refused", True)


def leak():
    s = session("chatgpt"); me = psutil.Process(); [ask(s) for _ in range(20)]
    def round_():
        for _ in range(60): ask(s)
        for _ in range(15): s.start("v=0", None); s.end("", s.call)
        until(lambda: not [t for t in threading.enumerate() if isinstance(t, threading.Timer)], 30)          # these wait a few seconds and end by themselves
    round_(); now = lambda: (threading.active_count(), me.num_handles(), round(me.memory_info().rss / 1e6, 1), len(me.children())); a = now(); t = time.time(); round_(); round_(); b = now(); t = time.time() - t
    print(f"      120 requests and 30 calls in {t:.0f} s: threads {a[0]} -> {b[0]}, handles {a[1]} -> {b[1]}, memory {a[2]} -> {b[2]} MB, processes {a[3]} -> {b[3]}")
    check("nothing piles up", b[0] <= a[0] + 2 and b[1] <= a[1] + 30 and b[2] <= a[2] + 5 and b[3] <= a[3], (a, b)); return s


def over():
    """What he or a routine was told is over never runs after that, and what runs is not called over."""
    s = session("chatgpt"); did, gate = [], threading.Event(); note = lambda n, **k: dict(do="remember", note=n, **k); end = dict(do="answer", say="ok"); told = []
    def serve(step, _):
        if step.get("stops"): s.stop()
        if step.get("asks"): did.append("asked"); did.append(step["note"] if s.approve("Post", step["note"]) else "no"); return
        did.append(step["note"]); gate.wait(step.get("holds", 0))
    s.terppilot.services["remember"] = serve; put = lambda what: (did.clear(), told.clear(), gate.clear(), how(steps=what))
    def given_up(text, wait): r = ask(s, text, wait); told.append(list(did)); return r

    put([note("first", holds=20), end]); a = later(s, "the first"); until(lambda: did == ["first"]); r = given_up("the second", 1); how(steps=[note("second"), end]); gate.set(); a(); time.sleep(1)
    check("told it is over while it still waited in line: it never runs", r[0] == "error" and did == ["first"], (r, did))
    put([note("one", holds=2.5), note("two"), end]); r = given_up("one and two", 1); time.sleep(3)
    check("told it is over in the middle: not one step after that", r[0] == "error" and "too long" in r[1] and told == [did] == [["one"]], (r, told, did)); how(); check("and the next request works", ask(s)[1] == "Fine.")
    put([note("post", asks=1), end]); a = later(s, "post it", 1); until(lambda: s.pending); time.sleep(2.5); s.answer(True, "test"); r = a(10); time.sleep(.5)
    check("a question that stays open costs it no time: his yes counts, once", r and r[0] == "answer" and did == ["asked", "post"], (r, did))
    w = threading.Event.wait; threading.Event.wait = lambda self, t=None: w(self, t / 100 if t and t > 5 else t)
    try: put([note("post", asks=1), note("after"), end]); r = given_up("post it", 1); s.answer(True, "too late"); time.sleep(1)
    finally: threading.Event.wait = w
    check("nobody answered: it is a no, and a late yes does nothing", "post" not in did and told == [did], (r, told, did))
    put([note(f"{i}", holds=.7) for i in range(4)] + [end]); r = ask(s, "four slow steps", 1.5); check("what gets on step by step is not cut off", r[0] == "answer" and len(did) == 4, (r, did))
    put([note("first", holds=1.4), end]); a = later(s, "the first"); until(lambda: did); how(steps=[note("second", holds=1.4), end]); r = ask(s, "the second", 2); a(); check("a long wait in line is not held against it once it has begun", r[0] == "answer" and did == ["first", "second"], (r, did))
    seen.clear(); put([note("post", stops=1, asks=1), end]); r = ask(s, "post it", 5); check("stopped just before it asks: the question does not come up any more", r[0] == "stopped" and r[2] < 2 and "post" not in did and not s.pending and not [m for m in seen if m["t"] == "hold"], (r, did))
    net.off(); how(steps=[note("later"), end], claude="offline"); did.clear(); seen.clear(); a = later(s, "wait for the internet", 11); until(lambda: any("cannot be reached" in x for x in texts("step")), 20); time.sleep(6); how(steps=[note("later"), end]); net.on(); r = a(20)
    check("the time without internet costs it nothing either", r and r[0] == "answer" and did == ["later"], (r, did))

    put([note("typed", holds=2), end]); a = later(s, "typed"); until(lambda: did); s.start("v=0", None); gate.set(); r = a(10); check("he presses Talk while it works on what he typed: it goes on, and is not called stopped", r and r[0] == "answer", (r, did)); s.end("", s.call)
    put([note("no"), end]); look = s.desktop.current; begun = threading.Event(); s.desktop.current = lambda: (begun.set(), time.sleep(.5), look())[2]; a = later(s, "open it"); begun.wait(5); s.stop(); r = a(10); s.desktop.current = look; time.sleep(.5)
    check("Stop in the first moment, while the window is still being found: nothing runs", r and r[0] == "stopped" and did == [], (r, did))

    halt = threading.Event(); s.host.addons["crawl"] = Fake(DO={"crawl"}, serve=lambda step, w: did.append("crawl") or halt.wait(20) and None, stop=halt.set, told=lambda s: "Crawling", around=lambda: "", quick=lambda *a: None, PROMPT="", close=lambda: None)
    put([dict(do="crawl"), note("after"), end]); t = time.time(); r = given_up("crawl", 1); s.host.addons.pop("crawl"); time.sleep(.5); check("an add-on that hangs in one step is told to stop, and that is the end of it", r[0] == "error" and "too long" in r[1] and told == [did] == [["crawl"]] and time.time() - t < 6, (r, did))
    ends = []; s.host.addons["workers"] = Fake(DO={"crew"}, serve=lambda step, w: did.append("crew") or time.sleep(2.5), stop=lambda: ends.append(1), told=lambda s: "Asking", around=lambda: "", quick=lambda *a: None, PROMPT="", close=lambda: None)
    put([dict(do="crew"), note("after"), end]); r = given_up("ask the crew", 1); s.host.addons.pop("workers"); check("what works on in the background is not ended with it, as with Stop", r[0] == "error" and did == ["crew"] and not ends, (r, did, ends))
    put([note("no"), end]); s.desktop.current = lambda: (time.sleep(2.4), look())[1]; r = given_up("open it", 1); s.desktop.current = look; time.sleep(1.5); check("it is given up while the window is still being found: nothing runs", r[0] == "error" and "too long" in r[1] and did == [], (r, did))
    h = habits.Habits(s.host); s.host.addons["habits"] = h; put([note("post", asks=1), end]); a = later(s, "post it"); until(lambda: s.pending); x = dict(id=1, request="add the numbers", every=5, next=0); h.state["schedules"] = [x]; n = len(told)
    for _ in range(7): x["next"] = time.time(); h.due(); time.sleep(.1)
    how(steps=[note("numbers"), end]); s.answer(True, "test"); a(); time.sleep(2.5); check("every five minutes, behind one open question for half an hour: it runs once, not seven times", did == ["asked", "post", "numbers"], did); said = [t for t in texts("saying") if "6 times" in t]
    check("and he hears once that the others were left out", len(said) == 1, texts("saying")); x["next"] = time.time(); h.due(); time.sleep(1.5); check("the next one runs as always", did.count("numbers") == 2, did)
    put([note("post", asks=1), end]); a = later(s, "post it"); until(lambda: s.pending); x["next"] = time.time(); h.due(); time.sleep(.3); h.clicked(dict(t="habit", do="remove", id=1)); how(steps=[note("numbers"), end]); s.answer(True, "test"); a(); time.sleep(1.5)
    check("he takes it off the list while it still waits in line: it does not run any more", did == ["asked", "post"] and not h.going, (did, h.going))
    spoken = []; how(); s.voice.say, s.state, s.asked = lambda t, *a, **k: spoken.append(t), "live", (time.perf_counter(),) * 2
    for talk in ([], [("user", "what is a haiku?"), ("assistant", "A short poem.")]):
        s.host.timers.add(600, "pasta"); spoken.clear(); seen.clear(); s.recent = [*talk, ("user", "cancel the pasta timer")]; s.jobs.put((s.epoch, "cancel the pasta timer", s.recent[-8:], None)); until(lambda: texts("result")); time.sleep(.3)
        check(f"a timer is cancelled, after {len(talk)} lines of talk: he hears it once", spoken == ["Okay, I cancelled the pasta timer."] and not s.host.timers.list, spoken)
    h.close(); s.host.addons.pop("habits"); return s


def forgets():
    """What nobody needs any more goes, also in an app that nobody ever restarts."""
    import page, workers
    real, app.Server = app.Server, lambda **k: (_ for _ in ()).throw(RuntimeError(json.dumps(k))); argv, sys.argv = sys.argv, ["app.py"]
    try: app.main(); made = {}
    except RuntimeError as e: made = json.loads(str(e))
    finally: app.Server, sys.argv = real, argv
    a, b = app.Server(port=47814, logs=OUT / "z/calls", **made), app.Server(port=47814, logs=OUT / "z/calls"); [x.push(t="step", text="private") for x in (a, b) for _ in range(500)]
    check("the app itself keeps no copy of what it tells its windows, only a test does", (a.seen.qsize(), b.seen.qsize()) == (0, 500), (made, a.seen.qsize(), b.seen.qsize()))
    here, gone = native.u.GetDesktopWindow(), 0x7FFF0002; [setattr(x.of(h), "last", "his text") for x in (page.Kept, page.Known) for h in (here, gone)]; page.changes.count.update({here: 1, gone: 1, 0: 1}); page.Kept.forget()
    check("what was read in a window that is closed is forgotten, and in an open one it stays", [sorted(x.windows) for x in (page.Kept, page.Known)] == [[here]] * 2 and sorted(page.changes.count) == [0, here], (page.Known.windows, page.changes.count)); [x.windows.clear() for x in (page.Kept, page.Known)]
    known, got, always = page.Known(), set(), set()
    for i in range(3 * page.MANY): got.add(known.number((1, i))); always.add(known.number("reload")) if i % 100 == 0 else None
    check("a browser that is open for days: the numbers of its controls have an end, none is used twice, and what is always there keeps its own", len(known.ids) <= page.MANY and len(got) == 3 * page.MANY and len(always) == 1 and not always & got, (len(known.ids), len(got), always))
    n, job, team = threading.active_count(), Fake(most=dict(minutes=60, steps=300), begun=1, state="working", clocks=[]), Fake(host=Fake(data=OUT)); team.unwatch = lambda x: workers.Workers.unwatch(team, x)
    for _ in range(20): workers.Workers.watch(team, job)
    m = threading.active_count(); team.unwatch(job); check("an agent that is done leaves no thread waiting for the end of its hour", m <= n + 2 and until(lambda: threading.active_count() <= n, 5), (n, m, threading.active_count()))


def barred():
    """It is there, but security software does not let it start. That is another error than a file that is missing."""
    def no(*a, **k): raise OSError(22, "Operation did not complete successfully because the file contains a virus or potentially unwanted software")
    was, hands.subprocess = hands.subprocess, Fake(PIPE=-1, DEVNULL=-3, Popen=no); s = None
    try: s = session(); r = ask(s); check("a driver that is not allowed to start: a question gets its answer all the same", r[1] == "Fine.", r); check("and he is told why nothing can be pressed", [t for t in texts("note") if "Cua Driver" in t], texts("note")); return s
    finally: hands.subprocess = was


ALL = dict(forgets=forgets, net=net_, brain=brain, limit=limit, driver=driver, without=without, handless=handless, barred=barred, disk=disk, files=files, sleep=sleep_, call=call, lock=lock, ears=ears_, start=start, over=over, leak=leak)
if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        print("==", name, flush=True); how(); s = None
        try: s = ALL[name]()
        except Exception as e: import traceback; traceback.print_exc(); check(f"{name} ran", False, repr(e))
        if net.s is None: net.on()
        s and s.close(); (OUT / "data/memory.md").unlink(missing_ok=True)
    check("no thread died", not died, died)
    for p in psutil.Process().children(recursive=True):
        try: p.kill()
        except psutil.Error: pass                  # it ended by itself just now
    print("FAILED: " + ", ".join(failed) if failed else "soak: all good", flush=True); os._exit(bool(failed))
