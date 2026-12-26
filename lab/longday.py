"""A whole day in an hour: the real app with its real windows, on the hidden desktop, and what it takes of this PC after every hundred requests.

    TERPPILOT_LAB=longday python lab/aside.py lab/longday.py              1500 requests of all kinds, and everything that goes wrong between morning and night. "day 5": only 500
    TERPPILOT_LAB=longday python lab/aside.py lab/longday.py short        five minutes of it
    TERPPILOT_LAB=longday python lab/aside.py lab/longday.py ends         only what is left behind: after Quit, and after a crash

Real are the app, its server, its planner, its windows, this PC's own ears and voice, the driver, a practice program and a page. The microphone is computer-made clips.
Claude Code is this file (see claude below): a process like the real one, that knows a few requests, so nothing is asked and nothing costs anything.
The numbers are kept in day.json beside the picture day.png. What grows round after round, or gets slower, is a fault.
"""
from here import LAB, ROOT, SCRATCH
import json, os, re, sys, time


# ---- the stand-in for Claude Code ------------------------------------------------------
def claude():
    """The planner, the thinker and the background agents, as far as they are needed here. It knows the window from what it was sent, as the real one does."""
    sys.stdout.reconfigure(encoding="utf-8"); sys.stdin.reconfigure(encoding="utf-8"); rows, mode, agent = {}, sys.argv[2], "--permission-prompt-tool" in sys.argv
    out = lambda **m: (sys.stdout.write(json.dumps(m) + "\n"), sys.stdout.flush())
    def away():
        try: return "away" in open(mode, encoding="utf-8").read()
        except OSError: return False
    def plan(text):
        for r in re.findall(r'^\{"id":.*\}$', text, re.M): r = json.loads(r); rows[str(r.get("name"))] = r["id"]
        for n, name in re.findall(r'\[(\d+)\] [a-z ]+ "([^"]+)', text): rows[name] = int(n)
        goal = re.findall(r'(?:Goal|goal is really): ("(?:[^"\\]|\\.)*")', text); goal = json.loads(goal[-1]).casefold() if goal else ""; at = lambda name: next((i for x, i in reversed(rows.items()) if x.startswith(name)), 0); n = (re.findall(r"\d+", goal) or ["1"])[-1]
        if "pieces" in goal: return [dict(do="click", id=at("Theo Lindqvist - Cable tray")), dict(do="set", id=at("Quantity"), value=n), dict(do="click", id=at("Save order")), dict(do="done", expect=[dict(shows=f"x{n} [")], say=f"{n} pieces.")]
        if "delete" in goal: return [dict(do="click", id=at("Maya Ortiz")), dict(do="click", id=at("Delete order")), dict(do="done", expect=[dict(shows="Deleted")], say="It is deleted.")]
        if "agent" in goal: return [dict(do="work", act="start", name=f"prices {n}", ask=f"compare the prices in list {n}"), dict(do="done", say="An agent is on it.")]
        if "wake me" in goal: return [dict(do="timer", seconds=int(n), alarm=True, **{"for": f"alarm {n}"}), dict(do="done", say="It is set.")]
        if "why" in goal: return [dict(do="think", needs="nothing")]
        if "draw" in goal: return [dict(do="draw", shapes=[dict(k="flow", nodes=[["a", "Browser"], ["b", f"Server {n}"], ["c", "Database"]], edges=[["a", "b", "asks"], ["b", "c", "looks up"]], way="right"), dict(k="note", id="n", x=60, y=700, w=260, h=120, text=f"Drawing {n}")]), dict(do="done", say="")]
        if "slowly" in goal: time.sleep(2)
        return [dict(do="answer", say="The biggest one is the cable tray for Theo, with four of them." if "biggest" in goal else "Hello to you.")]
    for line in sys.stdin:
        m = json.loads(line)
        if m["type"] == "control_request": out(type="control_response", response=dict(subtype="success", request_id=m["request_id"])); continue
        if m["type"] != "user": continue
        text = m["message"]["content"][-1]["text"]
        while away() and "Warm up" not in text: out(type="system", subtype="api_retry", attempt=1, max_retries=10, error_status=None, error="unknown"); time.sleep(.3)
        if agent:                               # it reads for a moment, and ends with the tool that ends a job
            for i in range(3): out(type="assistant", message=dict(content=[dict(type="tool_use", id=f"t{i}", name="Read", input=dict(file_path="notes.txt"))])); time.sleep(.3)
            out(type="control_request", request_id="f", request=dict(subtype="mcp_message", server_name="pc", message=dict(jsonrpc="2.0", id=1, method="tools/call", params=dict(name="finish", arguments=dict(say="The second shop is cheaper by four euros.", files=[], details="Nine shops were compared. " * 20))))); continue
        said = "ok" if "Warm up" in text else "The honest answer is that it depends on how much of it you use. " * 12 if "What they want now" in text else "\n".join(map(json.dumps, plan(text)))
        out(type="stream_event", event=dict(delta=dict(type="text_delta", text=said))); out(type="stream_event", event=dict(type="message_stop")); out(type="result", is_error=False, result=said)


if sys.argv[1:2] == ["claude"]: claude(); os._exit(0)
import collections, ctypes, faulthandler, functools, gc, http.server, random, shutil, socket, statistics, subprocess, tempfile, threading, zlib
from ctypes import wintypes as w
from pathlib import Path
HERE, NAME = Path(__file__).resolve().parent, os.environ.get("TERPPILOT_LAB") or sys.exit("run this through lab/aside.py, with a name in TERPPILOT_LAB")
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
OUT = Path(SCRATCH + "/day") / NAME; MODE, WHAT = OUT / "mode.txt", (sys.argv[1:] or ["day"])[0]
if WHAT not in ("child", "picture"):
    shutil.rmtree(OUT, ignore_errors=True); [(OUT / x).mkdir(parents=True) for x in ("temp", "clips", "data")]
    (OUT / "setup.toml").write_text('[brain]\nuse = "claude"\n[voice]\nuse = "local"\n[addons]\nleave_out = ["agents", "inbox"]\n', "utf-8")
os.environ.update(TERPPILOT_SETUP=str(OUT / "setup.toml"), TEMP=str(OUT / "temp"), TMP=str(OUT / "temp")); tempfile.tempdir = None           # a temp folder of its own: what is left behind shows
import psutil
import accounts, app, dictate_say, lab_chrome as lc, line, parts, pc, speech, system, workers          # only now: the setup is read once
from desk import Desk
u, k, bad = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32"), []


def check(name, ok, seen=""): ok = bool(ok); ok or bad.append(name); print("ok   " if ok else "FAIL ", name, f"| {seen!r}"[:700] if seen != "" else "", flush=True); return ok
def until(test, wait=10):
    end = time.monotonic() + wait
    while not (r := test()) and time.monotonic() < end: time.sleep(.02)
    return r


# ---- a world that can be changed ---------------------------------------------------------
class Net:
    """The internet: a port that answers or does not, and a Claude that notices."""
    port = 0
    def on(self):
        MODE.write_text(""); self.s = socket.socket(); self.s.bind(("127.0.0.2", self.port)); self.port = self.s.getsockname()[1]; self.s.listen(50); threading.Thread(target=self.take, args=(self.s,), daemon=True).start()
    def take(self, s):
        try:
            while True: s.accept()[0].close()
        except OSError: pass
    def off(self): MODE.write_text("away"); self.s.close(); line.reaches("127.0.0.2", self.port, .3)


class Clock:
    """Everybody in here believes it, also Windows' own waiting timers."""
    off = 0.0
    real, local, text = time.time, time.localtime, time.strftime
    def start(self):
        time.time = lambda: Clock.real() + Clock.off; time.localtime = lambda t=None: Clock.local(time.time() if t is None else t); time.strftime = lambda f, t=None: Clock.text(f, time.localtime() if t is None else t)
        real = pc.Alarm.set; pc.Alarm.set = lambda a, at=None: real(a, at and at - Clock.off)
    def to(self, at, s): Clock.off = at - Clock.real(); pc.k.SetEvent(s.timers.poke); post(0x1E)           # WM_TIMECHANGE


net, clock, popen = Net(), Clock(), subprocess.Popen
def stand_in(cmd, *a, **kw):
    if isinstance(cmd, list) and cmd and cmd[0] == "fake-claude": cmd = [sys.executable, str(Path(__file__).resolve()), "claude", str(MODE), *[x for x in cmd if x == "--permission-prompt-tool"]]; kw["env"] = dict(os.environ, TERPPILOT_LAB=NAME)
    return popen(cmd, *a, **kw)


class Clip:                                         # his clipboard is his, also on the hidden desktop
    def __init__(s): s.past, s.now = [], ("nothing", 0)
    def look(s): return "nothing", ""
    def text(s, t): s.past[:] = [t]
    def files(s, x): pass
    def close(s): pass


def files(pid):
    """Open files, counted by a process of its own: psutil ends threads the hard way for that, and took the whole app with it."""
    try: return int(subprocess.run([sys.executable, "-c", f"import psutil; print(len(psutil.Process({pid}).open_files()))"], capture_output=True, text=True, timeout=40, creationflags=0x08000000).stdout)
    except (subprocess.TimeoutExpired, ValueError): return 0


def tree():
    """Our own programs, each with a name one can read. Claude's stand-ins, the practice windows and the test browser are not among them."""
    out, me = [], psutil.Process()
    for p in [me, *me.children(recursive=True)]:
        try: cmd, name = p.cmdline(), p.name().lower()
        except psutil.Error: continue
        kind = next((x[7:] for x in cmd if x.startswith("--type=")), "")
        what = "app" if p == me else "claude" if "claude" in cmd else "driver" if name == "cua-driver.exe" else "media" if any("player.ps1" in x for x in cmd) else f"window {kind or 'main'}" if name == "electron.exe" else None
        if what: out.append((what, p))
    return out


def post(message, a=0, b=0):
    """What Windows tells every window, told to ours only."""
    ours, n = {p.pid for what, p in tree() if what.startswith("window")}, [0]
    def one(h, _):
        pid = w.DWORD(); u.GetWindowThreadProcessId(w.HWND(h), ctypes.byref(pid))
        if pid.value in ours: n[0] += 1; u.PostMessageW(w.HWND(h), message, w.WPARAM(a), w.LPARAM(b))
        return True
    u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(one), 0); return n[0]


class Server(app.Server):
    """The real one. Only the answers of the window to the test are kept here."""
    answers, n, heard = {}, 0, []
    def push(self, **m):
        if m["t"] in ("ring", "result", "ended", "failed", "note", "saying"): self.heard.append(m); del self.heard[:-50]
        return super().push(**m)
    def asks(self, d): return self.answers.__setitem__(d["id"], d["out"]) if d["t"] == "test" else super().asks(d)
    def window_does(self, wait=10, **m):
        Server.n += 1; n = Server.n; self.push(t="shell", do="test", id=n, **m); until(lambda: n in self.answers, wait); return self.answers.pop(n, None)
    def js(self, code, window="capsule"): return self.window_does(window=window, js=code)


# ---- the day -------------------------------------------------------------------------------
QUICK = ["scroll down", "scroll up", "refresh the page", "click Save draft", "undo that", "click Actions", "what did you just do", "what are my agents doing", "how long is left on my timer", "which one is the biggest"]
BIG, SIDE = dict(id=1, x=0, y=0, width=1920, height=1080, taskbar=dict(bottom=48)), dict(id=2, x=1920, y=0, width=1536, height=864, scale=1.25, taskbar=dict(bottom=48))


class Day:
    def __init__(self, server):
        self.server, self.s, self.d, self.rows, self.n, self.serial, self.odd = server, server.session, server.session.desktop, [], 0, 100, []
        quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None)); self.web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=str(HERE))); threading.Thread(target=self.web.serve_forever, daemon=True).start()
        no = lambda name: (_ for _ in ()).throw(RuntimeError(f"tests do not open {name}")); self.d.open = no; self.s.host.system.os_open = no          # his own programs are not on this desktop
        self.d.front_of = lambda x: (setattr(self.d, "front", x["window_id"]), self.d.at(x))[1]
        self.desk, self.pad = Desk("day"), Desk("pad", "pad.ps1"); server.only.update((self.desk.pid, self.pad.pid)); self.browser()
        server.js("navigator.mediaDevices.getUserMedia=async()=>pretend();1")

    def leave_card(self):
        if p := self.s.pending:
            self.server.asks(dict(t="answer", yes=False, of=p["card"]["of"]))
    def browser(self):
        pid, self.page = lc.reuse(self.s.hands, f"http://127.0.0.1:{self.web.server_port}/day.html"); self.server.only.add(pid); self.d.opener = lc.tab
    def look_at(self, what): self.d.front = self.page if what == "page" else next(x["window_id"] for x in self.d.windows() if x["pid"] == getattr(self, what).pid)
    def ask(self, text, at="page", want=("done", "answer"), wait=40):
        self.look_at(at); self.n += 1; r = self.s.errand(text, wait)
        if r.get("status") not in want: self.odd.append((text, r.get("status"), str(r.get("say"))[:120]))
        return r
    def quick(self, text):
        """One short command, typed in the bar. Milliseconds until all of it is done."""
        self.look_at("desk" if "biggest" in text else "page"); t = time.perf_counter(); self.s.written(text); return 1000 * (time.perf_counter() - t)
    def calm(self): return until(lambda: not (self.s.active or self.s.pending or self.s.voice.saying) and self.s.jobs.empty(), 15)
    def play(self, name): self.server.js(f"feed('{name}');1"); time.sleep(self.long(name) + .4)
    def long(self, name):
        import wave
        with wave.open(str(OUT / "clips" / f"{name}.wav")) as f: return f.getnframes() / f.getframerate()

    # ---- what he asks for
    def short(self): self.n += 1; self.quick(random.choice(QUICK[:9]))
    def order(self): self.serial += 1; self.ask(f"make it {self.serial} pieces", "desk")
    def talk(self): self.ask("which one is the biggest", "desk")
    def think(self): self.ask("why is that so", "desk")
    def draw(self): self.serial += 1; self.ask(f"draw how it works, number {self.serial}"); time.sleep(.3); self.ask("clear the drawing")
    def agent(self): self.serial += 1; self.ask(f"start an agent that compares the prices in list {self.serial}")
    def timer(self): self.serial += 1; self.ask(f"set a timer for {self.serial} minutes for list {self.serial}"); self.ask(f"cancel the timer for list {self.serial}")
    def no(self):
        t = threading.Timer(0, lambda: until(lambda: self.s.pending, 20) and (time.sleep(.3), self.leave_card())); t.start(); self.ask("delete the first order", "desk", ("declined",)); t.join()
    def halt(self): threading.Timer(.5, self.s.stop).start(); self.ask("read it slowly", "desk", ("stopped",))
    def dictate(self):
        typed = lambda: json.dumps(self.pad.state()).count("package"); was = typed(); self.n += 1; self.look_at("pad"); self.s.key_held(True); until(lambda: self.server.js("!!mic&&!!feed"), 5); time.sleep(.1); self.play("dear"); self.s.key_held(False)
        until(lambda: not self.s.dictation.on, 8) or self.odd.append(("dictation", "did not end", "")); until(lambda: typed() > was, 3) or self.odd.append(("dictation", "nothing typed", ""))
    def call(self, drop=False):
        self.look_at("desk"); self.server.push(t="toggle"); self.n += 2
        if not until(lambda: self.s.state == "live" and self.server.js("live()"), 10): return self.odd.append(("call", "did not open", str(self.server.heard[-2:])[:200]))
        time.sleep(.3); self.play("hello"); self.calm(); self.play("read"); time.sleep(.5); self.play("stop"); self.calm()
        if drop: self.server.js("fail('The connection dropped');1"); until(lambda: self.s.state == "idle", 5); time.sleep(.5)
        if self.s.state == "live": self.server.push(t="toggle"); until(lambda: self.s.state == "idle", 8)

    # ---- what happens to him
    def asleep(self):
        post(0x218, 4); post(0x218, 0x12); post(0x218, 7)         # WM_POWERBROADCAST: it goes to sleep, it wakes up, and he is there
        old = self.s.terppilot.brain; until(lambda: self.s.tick, 5); self.s.tick -= 300; until(lambda: self.s.terppilot.brain is not old, 15) or self.odd.append(("sleep", "no new planner", ""))
        until(lambda: self.server.js("ready&&ws.readyState===1&&mood"), 8) == "idle" or self.odd.append(("sleep", "the bar did not come back", self.server.js("text.join()")))
    def asked(self):
        """The PC goes to sleep while a question is open. The question stands there again afterwards, and a yes to it still counts."""
        t = threading.Thread(target=self.ask, args=("delete the first order", "desk")); t.start(); until(lambda: self.s.pending, 20); time.sleep(1); post(0x218, 4); post(0x218, 0x12); post(0x218, 7); time.sleep(1.5)
        back = until(lambda: self.server.js("ready&&holding&&text[0]"), 8); back or self.odd.append(("a question", "was gone after a sleep", "")); time.sleep(3); self.server.js("$('yes').click();1") if back else self.leave_card(); t.join(20); "deleted" in json.dumps(self.desk.state()).lower() or self.odd.append(("a question", "his yes did nothing", ""))
    def unplug(self):
        for some in ([BIG, SIDE], [BIG]): self.server.window_does(screens=some, changed=True); post(0x7E, 32, 1080 << 16 | 1920); time.sleep(.8)            # WM_DISPLAYCHANGE
    def killed(self): [p.kill() for what, p in tree() if what == "claude"]; self.talk()
    def driver_killed(self): self.s.hands.p.kill(); self.talk()
    def crashed(self): self.server.window_does(crash="capsule"); time.sleep(1.5); self.server.js("navigator.mediaDevices.getUserMedia=async()=>pretend();1")
    def reopened(self): self.look_at("desk"); lc.stop(); self.ask("scroll down", "desk", ("done", "answer", "error", "fail")); self.browser()
    def offline(self, seconds):
        net.off(); t = threading.Thread(target=self.talk); t.start(); time.sleep(seconds); net.on(); t.join(60); t.is_alive() and self.odd.append(("offline", "never came back", ""))
    def alarms(self, n=40):
        for i in range(n): self.serial += 1; self.s.timers.add(3 + i / 20, f"alarm {self.serial}", "alarm")
        self.n += n; until(lambda: len(self.s.timers.ringing) >= n, 15) or self.odd.append(("alarms", f"{len(self.s.timers.ringing)} of {n} rang", "")); time.sleep(1); self.server.asks(dict(t="rung")) ; self.s.quieted()
        self.s.timers.ringing and self.odd.append(("alarms", "still ringing", ""))
    def midnight(self):
        """Ten seconds to twelve, and an alarm for half a minute later."""
        at = time.localtime(); clock.to(time.mktime((at.tm_year, at.tm_mon, at.tm_mday, 23, 59, 55, 0, 0, -1)), self.s); self.s.timers.add(12, "midnight", "alarm"); until(lambda: self.s.timers.ringing, 20) or self.odd.append(("midnight", "the alarm did not ring", "")); self.s.quieted()
    def summer(self):
        """The next night in which the clock is changed: from just before it to just after."""
        now = time.time(); at = next((t for t in range(int(now), int(now) + 400 * 86400, 1800) if time.localtime(t).tm_isdst != time.localtime(t + 1800).tm_isdst), None)
        if at: clock.to(at + 1795 - (at % 1800), self.s); self.s.timers.add(8, "the change of the clock", "alarm"); until(lambda: self.s.timers.ringing, 20) or self.odd.append(("clock", "the alarm did not ring", "")); self.s.quieted()

    # ---- what it takes
    def measure(self, idle=30):
        self.calm(); until(lambda: not [x for x in getattr(self.s.host.addons.get("workers"), "all", []) if x.state in workers.BUSY], 20); time.sleep(1)
        ms = {q: statistics.median(self.quick(q) for _ in range(3)) for q in QUICK}; self.calm(); self.look_at("desk"); time.sleep(17)          # the sound rests a quarter of a minute after the last of it
        def spent(): return {(what, p.pid): sum(p.cpu_times()[:2]) for what, p in tree() if what != "claude"}
        a, t = spent(), time.perf_counter(); time.sleep(idle); b, t = spent(), time.perf_counter() - t; cpu = {}
        for (what, pid), x in b.items(): cpu[what] = round(cpu.get(what, 0) + 100 * (x - a.get((what, pid), x)) / t, 2)
        row = dict(n=self.n, at=round(time.perf_counter() - self.began), ms={q: round(x) for q, x in ms.items()}, middle=round(statistics.median(ms.values())), slowest=round(max(ms.values())), cpu=cpu, claudes=0, parts={})
        for what, p in tree():
            if what == "claude": row["claudes"] += 1; continue
            try:
                h = k.OpenProcess(0x400, False, p.pid); x = dict(mb=p.memory_info().private / 2 ** 20, handles=p.num_handles(), threads=p.num_threads(), gdi=u.GetGuiResources(w.HANDLE(h), 0), user=u.GetGuiResources(w.HANDLE(h), 1), n=1); k.CloseHandle(w.HANDLE(h))
            except psutil.Error: continue
            all_ = row["parts"].setdefault(what, dict.fromkeys(x, 0)); [all_.__setitem__(i, round(all_[i] + v, 1)) for i, v in x.items()]
        row["files"] = files(os.getpid()) if len(self.rows) in (0, 5, 10, 15) else 0; row["who"] = dict(collections.Counter(re.sub(r"\d+", "", x.name) for x in threading.enumerate())); row["data"] = {str(f.relative_to(OUT / "data")): f.stat().st_size for f in (OUT / "data").rglob("*") if f.is_file() and not f.relative_to(OUT / "data").parts[0].startswith("shell-")}
        row["things"] = dict(collections.Counter(type(x).__name__ for x in gc.get_objects()).most_common(40)); row["temp"] = len(list((OUT / "temp").iterdir())); row["kb"] = round(sum(row["data"].values()) / 1024); self.rows.append(row); (OUT / "day.json").write_text(json.dumps(self.rows, indent=1), "utf-8")
        me, all_ = row["parts"]["app"], {i: round(sum(x[i] for x in row["parts"].values())) for i in ("mb", "handles", "threads", "gdi", "user")}
        print(f"{self.n:5} {row['at']:5} s | app {me['mb']:.0f} MB {me['handles']:.0f} handles {me['threads']:.0f} threads | all {all_} | {row['files']} files, logs {row['kb']} KB, temp {row['temp']}, {row['claudes']} Claudes | ten commands {row['middle']} ms, slowest {row['slowest']} | idle {cpu}", flush=True)

    def round_(self, i, many=1.0):
        mix = [f for f, n in ((self.short, 34), (self.order, 12), (self.talk, 9), (self.think, 5), (self.draw, 4), (self.agent, 3), (self.timer, 3), (self.no, 2), (self.halt, 2), (self.dictate, 3), (self.call, 2)) for _ in range(max(1, round(n * many)))]; random.Random(i).shuffle(mix)
        mix[3:3] = [self.asleep]; mix[9:9] = [self.unplug]; mix[15:15] = [self.killed]; mix[21:21] = [self.reopened]; mix[24:24] = [lambda: self.call(True), self.driver_killed, lambda: self.offline(4)]
        mix += {2: [self.alarms], 4: [self.midnight], 6: [lambda: self.offline(100)], 7: [self.crashed, self.asked], 9: [self.summer], 11: [self.alarms]}.get(i, [])
        for f in mix:
            try: f()
            except Exception as e: self.odd.append((getattr(f, "__name__", "?"), "broke", repr(e)[:300])); self.s.pending and self.leave_card()


def nothing_in_temp(when=""):
    """gen_py is one folder for good, of the library that talks to Office. Chromium's own files go a moment after the browser."""
    left = lambda: [p.name for p in (OUT / "temp").iterdir() if p.name != "gen_py"]; until(lambda: not left(), 20); check(f"{when}nothing is left in the temp folder", not left(), left()[:9])


def holds(rows, first, last):
    """What grew without end, or got slower. first, last: the rows that are compared, some of each, as one alone is luck."""
    mid = lambda rows, f: statistics.median(f(x) for x in rows); out = []
    for what, f, most in [(f"{i} of {'the app' if of == 'app' else 'its windows'}", lambda x, i=i, of=of: sum(v[i] for n, v in x["parts"].items() if (n == "app") == (of == "app")), most) for of, i, most in (
            ("app", "mb", 60), ("app", "handles", 150), ("app", "threads", 12), ("app", "gdi", 20), ("app", "user", 20), ("all", "mb", 60), ("all", "handles", 250), ("all", "threads", 20), ("all", "gdi", 20), ("all", "user", 20))]:
        a, b = mid(first, f), mid(last, f); check(f"{what}: {a:.0f}, and later {b:.0f}", b - a < most)
    a, b = (mid(x, lambda x: x["middle"]) for x in (first, last)); check(f"ten short commands: {a:.0f} ms, and later {b:.0f}", b < 1.5 * a + 100)
    a = mid(last, lambda x: sum(x["cpu"].values())); check(f"while nobody speaks: {a:.1f} % of one processor core", a < 6)


def picture(*files):
    """The curves of one day, or of two for a comparison: the first one grey, the last one lime."""
    from PIL import Image, ImageDraw, ImageFont
    days = [json.loads(Path(f).read_text("utf-8")) for f in files]; part = lambda i, mine: lambda x: sum(v[i] for n, v in x["parts"].items() if (n == "app") == mine); font = ImageFont.truetype("segoeui.ttf", 15); im = Image.new("RGB", (1500, 980), "#141512"); d = ImageDraw.Draw(im)
    panels = [("Memory of the app, MB", part("mb", True)), ("Memory of its windows and helpers, MB", part("mb", False)), ("Handles of the app", part("handles", True)), ("Handles of the others", part("handles", False)), ("Threads of the app", part("threads", True)), ("GDI and USER objects, all", lambda x: sum(v["gdi"] + v["user"] for v in x["parts"].values())),
              ("Ten short commands, median ms", lambda x: x["middle"]), ("The slowest of the ten, ms", lambda x: x["slowest"]), ("CPU while nobody speaks, % of one core", lambda x: sum(x["cpu"].values())), ("Logs and notes, KB", lambda x: x["kb"]), ("Files left in the temp folder", lambda x: x["temp"]), ("Threads of the others", part("threads", False))]
    for n, (name, f) in enumerate(panels):
        x0, y0 = 40 + n % 3 * 490, 60 + n // 3 * 235; wide, high = 420, 150; lines = [[(x["n"], f(x)) for x in day] for day in days]; top = 1.15 * max([v for l in lines for _, v in l] + [1e-9]); far = max(x for l in lines for x, _ in l)
        d.text((x0, y0 - 26), name, "#d9dcd2", font); d.line([(x0, y0), (x0, y0 + high), (x0 + wide, y0 + high)], "#4a4d45")
        for l, color in zip(lines, ["#8b8f85", "#b6ff3b"][-len(lines):]):
            at = [(x0 + wide * x / far, y0 + high * (1 - v / top)) for x, v in l]; d.line(at, color, 3, "curve"); d.text((at[-1][0] - 8, at[-1][1] - 22), f"{l[-1][1]:g}", color, font); d.text((at[0][0] + 2, at[0][1] - 22), f"{l[0][1]:g}", color, font)
        d.text((x0 + wide - 90, y0 + high + 4), f"{far} requests", "#8b8f85", font)
    im.save(OUT / "day.png"); print("picture:", OUT / "day.png")


def go(server, ready):
    """The app itself, with a stand-in for Claude. ready(server) runs once it is up."""
    subprocess.Popen = stand_in; accounts.program = lambda who: "fake-" + who; accounts.wanting = lambda: []; workers.toolbox = lambda: None; workers.WORK = OUT / "work"; system.Clip = Clip           # the toolbox is a copy of Python: 250 MB
    net.on(); parts.where = lambda m: ("Claude", "127.0.0.2", net.port); app._exit = os._exit; done = []
    class Os:                                       # main() ends the process when the window is gone, and here somebody still wants to look
        def __getattr__(self, n): return getattr(os, n)
        def _exit(self, code): done.append(code)
    app.os = Os(); app.main(server, OUT / "data", ("--test",), ready); return done


def main():
    for name in ("read", "stop", "hello"): shutil.copy(HERE / "voice" / "clips" / f"{name}.wav", OUT / "clips")
    dictate_say.clip("call-dear", text="Dear Anna, the package is here."); shutil.copy(dictate_say.OUT / "call-dear-David.wav", OUT / "clips" / "dear.wav")
    rounds, many, idle = (int((sys.argv[2:] or [15])[0]), 1, 30) if WHAT == "day" else (2, .3, 10); before = {p.pid for p in psutil.process_iter()}; clock.start(); died = []; faulthandler.enable()
    threading.excepthook = lambda a: a.exc_type is SystemExit or died.append(f"{a.thread.name}: {a.exc_value!r}")
    server = Server(port=45000 + zlib.crc32(NAME.encode()) % 2000, only=set(), clips=OUT / "clips", logs=OUT / "data" / "calls", test=False)
    def ready(server):
        try:
            print("add-ons left out:", server.session.host.failed or "none", flush=True); until(lambda: getattr(server, "windows", None), 10); day = Day(server); day.began = time.perf_counter()
            if WHAT == "try":
                if len(sys.argv) < 3 or sys.argv[2] == "quick":
                    for q in QUICK + sys.argv[3:]: print(f"{q:30}", *[f"{day.quick(q):6.0f}" for _ in range(3)], "ms", str(server.heard[-1:])[:150], flush=True)
                if sys.argv[2:3] == ["quick"]: return
                for f in "order talk think draw agent timer no halt dictate call asleep unplug killed driver_killed reopened alarms midnight summer".split() if len(sys.argv) < 3 else sys.argv[2:]: t = time.perf_counter(); getattr(day, f)(); print(f"{f:15} {time.perf_counter() - t:5.1f} s", day.odd, server.heard[-1:], flush=True); day.odd.clear()
                return
            day.round_(0, many); day.measure(idle)
            for i in range(1, rounds + 1): day.round_(i, many); day.measure(idle); day.odd and print("      odd:", *day.odd[:8], sep="\n        ", flush=True); day.all = getattr(day, "all", []) + day.odd; day.odd = []
        except Exception: import traceback; traceback.print_exc(); check("no surprises", False)
        finally: server.day = locals().get("day"); [x.close() for x in (getattr(server.day, "desk", None), getattr(server.day, "pad", None)) if x]; lc.stop(); server.push(t="shell", do="quit"); time.sleep(3); server.closed.set()
    go(server, ready); day = server.day
    if WHAT != "try": day.odd = getattr(day, "all", []) + day.odd; check(f"{day.n} requests, and each came to its end", not day.odd, day.odd[:20]); n = max(1, len(day.rows) // 4); holds(day.rows, day.rows[1:1 + n] if WHAT == "day" else day.rows[:1], day.rows[-n:]); picture(OUT / "day.json")
    left = lambda: [(p.pid, p.name()) for p in psutil.Process().children(recursive=True) if p.name() != "conhost.exe"]; until(lambda: not left(), 60); left = left(); check("no program is left behind", not left, left)
    nothing_in_temp(); check("no thread died", not died, died[:5])
    print("FAILED: " + ", ".join(bad) if bad else "longday: all good", flush=True); os._exit(bool(bad))


def child():
    """For ends(): the app with a job, a timer and a drawing, until somebody ends it."""
    def ready(server):
        day = Day(server); day.ask("set a timer for 50 minutes"); day.ask("draw how it works, number 1"); day.ask("start an agent that compares the prices in list 1"); (OUT / "up").write_text(json.dumps([p.pid for _, p in tree()]))
        until(lambda: (OUT / "quit").exists(), 60); server.push(t="shell", do="quit")
    go(Server(port=45000 + zlib.crc32(NAME.encode()) % 2000, only=set(), logs=OUT / "data" / "calls"), ready); os._exit(0)


def ends():
    """After Quit, and after its program was ended from outside, as in the Task Manager: what still runs, and what is left in the temp folder."""
    for how in ("Quit", "a crash", "Quit after that crash"):
        for x in ("up", "quit"): (OUT / x).unlink(missing_ok=True)
        p = popen([sys.executable, str(Path(__file__).resolve()), "child"]); up = until(lambda: (OUT / "up").exists() and (OUT / "up").stat().st_size, 90); check(f"it runs, before {how}", up)
        if not up: return p.kill()
        time.sleep(1); family = [psutil.Process(x) for x in json.loads((OUT / "up").read_text()) if psutil.pid_exists(x)]; names = {x.pid: " ".join(x.cmdline())[:160] for x in family}; t = time.perf_counter()
        p.kill() if how == "a crash" else (OUT / "quit").write_text("now")
        until(lambda: not any(x.is_running() for x in family), 60); left = [names[x.pid] for x in family if x.is_running()]; check(f"after {how}: {len(family)} programs of ours, and none is left {time.perf_counter() - t:.1f} s later", not left, left); [x.kill() for x in family if x.is_running()]
        for x in psutil.process_iter(["cmdline"]):              # the practice windows of the one that was ended carry its number
            if any(y.endswith(".json") and f"-{p.pid}-" in y for y in x.info["cmdline"] or []): x.kill()
        lc.stop(); nothing_in_temp(f"after {how}: ")            # the test browser is not ours, and its files go with it
    print("FAILED: " + ", ".join(bad) if bad else "longday ends: all good", flush=True); os._exit(bool(bad))


if __name__ == "__main__": dict(child=child, ends=ends, picture=lambda: picture(*sys.argv[2:])).get(WHAT, main)()
