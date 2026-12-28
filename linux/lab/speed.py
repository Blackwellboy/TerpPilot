"""How quick TerpPilot is and what it costs, with the whole program on a screen of its own: python lab/speed.py [x11|sway|kwin ...] [to=FILE.json]

Each desktop takes about 20 seconds. It prints a table and one line of JSON:
    key, ready      from the start until the key works, and until every part is there
    idle            how much of one processor it takes while nobody talks to it, and how often it wakes up a second
    memory ...      after the start, and after many short commands
    a press ...     from the request until the button in the practice window was really pressed, by the clock of that window
    first step      the same for the first line of a brain that is still writing the others
Times are only worth something on a PC with nothing else to do: "how busy" is its load, which should be below the number of its processors.

    python lab/speed.py soak [x11|sway|kwin] [seconds=300] [seed=1]
windows that open, close and freeze, jobs, stops, corrections and questions at random. It counts what hangs, what stays behind and what breaks.
Nothing of the user's own is touched.
"""
from __future__ import annotations

import json
import os
import random
import re
import signal
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve()
LINUX = HERE.parent.parent
sys.path[:0] = [str(LINUX), str(HERE.parent)]
from app_live import until          # noqa: E402

CLOCK = os.sysconf("SC_CLK_TCK")
GOOD = dict(key=1.5, ready=4, idle=.5, wakes=25, press=200, press_worst=400, first=200, work=100, grown=15, more_files=8, more_threads=6)       # the most that is still fine
WINDOW = """
import gi, sys, time
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk
w = Gtk.Window(title=sys.argv[1]); w.set_default_size(420, 300)
box = Gtk.Box(orientation=1, spacing=6); w.add(box)
said, count = Gtk.Label(label="Nothing yet"), [0]
def tell(what):
    count[0] += 1; said.set_text(f"{what}, number {count[0]}")
    with open(sys.argv[2], "a") as f: f.write(f"{time.time()} {what}\\n")
for n in ("Apple", "Banana", "Cherry", "Delete all"):
    b = Gtk.Button(label=n); b.connect("clicked", lambda _, n=n: tell(n)); box.add(b)
c = Gtk.CheckButton(label="Gift wrap"); c.connect("toggled", lambda _: tell("gift")); box.add(c)
e = Gtk.Entry(); l = Gtk.Label.new_with_mnemonic("_Name"); l.set_mnemonic_widget(e); box.add(l); box.add(e); box.add(said)
e.connect("changed", lambda _: tell("name"))
w.connect("destroy", Gtk.main_quit); w.show_all(); GLib.idle_add(lambda: tell("here") and False); Gtk.main()
"""
STREAM = '{"do":"click","id":{Apple}}\n{"do":"click","id":{Banana}}\n{"do":"done","say":"Both are pressed."}'
BRAIN = {"answers": [
    {"if": "both fruits", "say": STREAM, "each": .5},
    {"if": "write for ever", "say": '{"do":"wait","seconds":15}'},
    {"if": "how many", "say": '{"do":"answer","say":"There are three."}'},
    {"if": "slowly", "say": '{"do":"click","id":{Cherry}}\n{"do":"done","say":"Done."}', "each": .3},
], "else": '{"do":"fail","say":"The fake brain has no answer for that"}'}


class Proc:
    """What a process and those it started cost."""

    def __init__(self, pid: int):
        self.pid = pid

    def _all(self) -> list[int]:
        out, line = [], [self.pid]
        while line:
            p = line.pop()
            out.append(p)
            for t in Path(f"/proc/{p}/task").glob("*/children"):
                try:
                    line += map(int, t.read_text().split())
                except OSError:
                    pass
        return out

    def cpu(self) -> float:
        n = 0
        for p in self._all():
            try:
                n += sum(map(int, Path(f"/proc/{p}/stat").read_text().rpartition(")")[2].split()[11:13]))
            except OSError:
                pass
        return n / CLOCK

    def wakes(self) -> dict[str, int]:
        """How often each thread went to sleep by itself."""
        out: dict[str, int] = {}
        for t in Path(f"/proc/{self.pid}/task").iterdir():
            try:
                s = (t / "status").read_text()
            except OSError:
                continue
            name = f"{re.search(r'Name:.(.*)', s)[1]}/{t.name}"
            out[name] = int(re.search(r"\nvoluntary_ctxt_switches:\s*(\d+)", s)[1])
        return out

    def now(self) -> dict[str, float]:
        s = Path(f"/proc/{self.pid}/smaps_rollup").read_text()
        kids = [p for p in self._all() if p != self.pid]
        return dict(mb=round(int(re.search(r"\nPss:\s*(\d+)", s)[1]) / 1024, 1), files=len(os.listdir(f"/proc/{self.pid}/fd")), threads=len(os.listdir(f"/proc/{self.pid}/task")), children=len(kids))


def program(args: list[str]) -> int:
    """TerpPilot as it is, and somebody who types into it: other programs have to ask first, and are held to a number of requests a minute."""
    from terp import __main__, run

    class Typed(run.Assistant):
        def start(self):
            threading.Thread(target=self.typing, daemon=True).start()
            return super().start()

        def typing(self) -> None:
            for line in sys.stdin:
                how, n, text = json.loads(line)
                if how == "says":
                    self.said(text)
                else:
                    self.request(text, done=lambda o, n=n: print(json.dumps([n, o.status, o.say, o.ms]), flush=True))
    run.Assistant = Typed
    return __main__.main(args)


class Lab:
    def __init__(self):
        from terp import ipc
        self.ipc, self.home, self.opened = ipc, Path(tempfile.mkdtemp(prefix="terp-speed-")), 0
        os.environ["TERPPILOT_HOME"] = str(self.home)
        (self.home / "brain.json").write_text(json.dumps(BRAIN))
        (self.home / "config").mkdir()
        (self.home / "config" / "settings.json").write_text(json.dumps(dict(ready=True, pictures=False, speaks=False)))
        self.out = open(self.home / "terp.log", "w")
        self.windows: list[tuple[subprocess.Popen, Path]] = []
        self.asked: dict[int, tuple[threading.Event, dict]] = {}
        self.lock, self.n = threading.Lock(), 0

    def window(self, title: str = "") -> Path:
        self.opened += 1
        to = self.home / f"window{self.opened}"
        p = subprocess.Popen([sys.executable, "-c", WINDOW, title or f"Fruit {self.opened}", str(to)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.windows.append((p, to))
        if not until(to.exists, 10):
            raise SystemExit("the practice window did not open")
        return to

    def shut(self, n: int = 0) -> None:
        p, _ = self.windows.pop(n)
        p.terminate()
        p.send_signal(signal.SIGCONT)
        p.wait(5)

    def start(self) -> dict[str, float]:
        began = time.monotonic()
        self.p = subprocess.Popen([sys.executable, str(HERE), "--program", "--fake-brain", str(self.home / "brain.json"), "--quiet"], cwd=LINUX, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.out, text=True)
        threading.Thread(target=self._read, daemon=True).start()
        self.proc = Proc(self.p.pid)
        key = until(lambda: (self.status()["state"]["shortcut"] or self.status()["took"].get("keys")) and time.monotonic() - began, 15)
        ready = until(lambda: len(self.status()["took"]) == 5 and time.monotonic() - began, 30)
        s = self.status()
        return dict(key=key or 99, ready=ready or 99, took=s["took"], works=s["state"]["shortcut"], problems=s["problems"])

    def status(self) -> dict:
        return self.ipc.call(dict(cmd="status"))

    def _read(self) -> None:
        for line in self.p.stdout:
            n, *more = json.loads(line)
            over, got = self.asked.pop(n)
            got.update(zip(("status", "say", "ms"), more))
            over.set()

    def do(self, text: str, wait: float = 30) -> dict:
        """A request as the user makes it, and what came of it."""
        over, got = threading.Event(), {}
        with self.lock:
            self.n += 1
            self.asked[self.n] = over, got
            print(json.dumps(["do", self.n, text]), file=self.p.stdin, flush=True)
        if not over.wait(wait):
            raise TimeoutError(f"no end after {wait} s")
        return got

    def says(self, text: str) -> None:
        """An answer to a question, or a word in between."""
        with self.lock:
            print(json.dumps(["says", 0, text]), file=self.p.stdin, flush=True)

    def idle(self, seconds: float) -> dict:
        a, t, c = self.proc.wakes(), time.monotonic(), self.proc.cpu()
        time.sleep(seconds)
        b, t = self.proc.wakes(), time.monotonic() - t
        by = {n: round((v - a.get(n, v)) / t, 1) for n, v in b.items()}
        return dict(idle=round(100 * (self.proc.cpu() - c) / t, 2), wakes=round(sum(by.values()), 1), who=dict(sorted(((n, v) for n, v in by.items() if v >= .3), key=lambda x: -x[1])[:8]))

    def pressed(self, text: str, what: str, to: Path) -> float:
        """Milliseconds from the request to the press."""
        before, t = to.stat().st_size, time.time()
        o = self.do(text)

        def seen():
            with open(to) as f:
                f.seek(before)
                return next((float(at) for at, _, n in (x.strip().partition(" ") for x in f) if n == what), None)
        at = until(seen, 2)
        if not at:
            raise SystemExit(f"“{text}” pressed nothing: {o}")
        return (at - t) * 1000

    def errors(self) -> list[str]:
        f = self.home / "cache" / "terppilot.log"
        return [x for x in (f.read_text().splitlines() if f.exists() else []) if " E " in x] + [x for x in (self.home / "terp.log").read_text().splitlines() if x.strip() and "gtk_widget_get_scale_factor: assertion" not in x]        # that is the tray's own library, where no desktop shows a tray

    def end(self) -> bool:
        """Does it close by itself, and quickly?"""
        try:
            self.ipc.call(dict(cmd="quit"))
            self.p.wait(8)
            return True
        except Exception:
            self.p.kill()
            self.p.wait(5)
            return False
        finally:
            while self.windows:
                self.shut()


def speed(desk: str, many: int) -> dict:
    lab = Lab()
    to = lab.window("Fruit")
    got: dict = dict(desk=desk)
    try:
        s = lab.start()
        got.update(key=round(s["key"], 2), ready=round(s["ready"], 2), took=s["took"], shortcut=s["works"], problems=s["problems"])
        time.sleep(2)
        got.update(lab.idle(3))
        a = lab.proc.now()
        first = lab.pressed("click apple", "Apple", to)
        fruit = [("click apple", "Apple"), ("click banana", "Banana"), ("click cherry", "Cherry"), ("click gift wrap", "gift")]
        ms = [lab.pressed(*fruit[n % 4], to) for n in range(24)]
        stream = [lab.pressed("press both fruits please", "Apple", to) for _ in range(2)]
        warm, cpu = lab.proc.now(), lab.proc.cpu()             # connections that are kept for the next time are open now
        end, n = time.monotonic() + 4, 0
        while n < many and time.monotonic() < end:
            lab.do(fruit[n % 4][0])
            n += 1
        cpu, b = lab.proc.cpu() - cpu, lab.proc.now()
        got.update(press_first=round(first), press=round(statistics.median(ms)), press_worst=round(max(ms)), first=round(statistics.median(stream)),
                   memory=a["mb"], grown=round(b["mb"] - a["mb"], 1), files=a["files"], more_files=b["files"] - warm["files"], threads=a["threads"], more_threads=b["threads"] - warm["threads"], commands=n, work=round(1000 * cpu / max(n, 1)), load=round(os.getloadavg()[0], 1))
    finally:
        got["closed"] = lab.end()
    got["errors"] = lab.errors()[:10]
    got["over"] = [k for k, most in GOOD.items() if got.get(k, 0) > most] + ["closed"] * (not got["closed"]) + ["errors"] * bool(got["errors"])
    return got


SHOWN = (("key", "the key works after", "s"), ("ready", "everything is ready after", "s"), ("idle", "idle, of one processor", "%"), ("wakes", "wakes up while idle", "/s"), ("memory", "memory of its own", "MB"), ("grown", "  more after the commands", "MB"),
         ("commands", "  commands", ""), ("files", "open files", ""), ("more_files", "  more afterwards", ""), ("threads", "threads", ""), ("more_threads", "  more afterwards", ""), ("press_first", "the very first press", "ms"),
         ("press", "a press, half are quicker", "ms"), ("press_worst", "a press, the slowest", "ms"), ("first", "first step of a brain", "ms"),
         ("work", "processor time of a command", "ms"), ("load", "how busy this PC was", ""))


def table(all_: list[dict]) -> None:
    print(f"\n{'':30}" + "".join(f"{g['desk']:>12}" for g in all_) + f"{'at most':>12}")
    for k, name, unit in SHOWN:
        print(f"{name:30}" + "".join(f"{str(g.get(k, '-')) + ('*' if k in g.get('over', ()) else '')}{' ' + unit if unit else ''}".rjust(12) for g in all_) + (f"{GOOD[k]} {unit}" if k in GOOD else "").rjust(12))
    for g in all_:
        print(f"{g['desk']}: parts {g.get('took')}  who wakes up {g.get('who')}")
        for x in [*g.get("problems", []), *g.get("errors", [])]:
            print("   ", x)
        if g.get("over"):
            print("    too much:", ", ".join(g["over"]))


# ---- long use ----

def soak(desk: str, seconds: float, seed: int) -> dict:
    dice, lab, ipc = random.Random(seed), Lab(), None
    ipc = lab.ipc
    lab.window()
    lab.start()
    lab.do("click apple")
    time.sleep(1)
    count: dict[str, int] = {}
    said: dict[str, int] = {}                               # what it said where something was not done
    bad: list[str] = []
    jobs: list[tuple[threading.Thread, str, float]] = []
    first, marks, end, last = lab.proc.now(), [], time.monotonic() + seconds, 0.0

    def ask(text: str) -> None:
        def go() -> None:
            try:
                o = lab.do(text, 60)
                count["-> " + o["status"]] = count.get("-> " + o["status"], 0) + 1
                if o["status"] not in ("done", "stopped", "answer"):
                    say = f"{o['status']}: {str(o['say'])[:110]}"
                    said[say] = said.get(say, 0) + 1
                if "inside me" in str(o["say"]):
                    bad.append(f"{text}: {o['say']}")
            except (OSError, TimeoutError) as e:
                bad.append(f"{text}: {type(e).__name__} {e}")
        t = threading.Thread(target=go, daemon=True)
        t.start()
        jobs.append((t, text, time.monotonic()))

    def quick(cmd: str) -> None:
        t = time.monotonic()
        a = ipc.call(dict(cmd=cmd), None, 5)
        if time.monotonic() - t > 1:
            bad.append(f"{cmd} took {time.monotonic() - t:.1f} s")
        if not a["ok"] and cmd not in ("question",):
            bad.append(f"{cmd}: {a['error']}")
    does = {"click apple": 8, "click banana": 6, "click gift wrap": 6, "type hello": 3, "scroll down": 2, "undo that": 3, "click delete all": 4, "press both fruits please": 6, "write for ever": 4, "how many apples are there": 4, "click cherry slowly please": 4,
            "no, click banana": 4, "actually, press both fruits": 3, "do something nobody knows": 1, "which windows are open": 1, "+window": 4, "-window": 4, "frozen window": 2, "stop": 8, "yes": 4, "no": 3, "status": 4, "talk": 1, "type": 1, "show": 1}
    try:
        while time.monotonic() < end and len(bad) < 20:
            what = dice.choices(list(does), list(does.values()))[0]
            count[what] = count.get(what, 0) + 1
            try:
                if what == "+window" and len(lab.windows) < 5:
                    lab.window()
                elif what == "-window" and len(lab.windows) > 1:
                    lab.shut(dice.randrange(len(lab.windows)))
                elif what == "frozen window":               # an app that gives no answer for a while
                    p = dice.choice(lab.windows)[0]
                    p.send_signal(signal.SIGSTOP)
                    late = threading.Timer(dice.choice((.3, 1, 4)), p.send_signal, (signal.SIGCONT,))
                    late.daemon = True
                    late.start()
                elif what in ("stop", "talk", "type", "show", "status"):
                    quick(what)
                elif what in ("yes", "no"):                 # counts only where it asks
                    if lab.status()["state"]["phase"] == "holding":
                        lab.says(what)
                elif " " in what and len([1 for t, *_ in jobs if t.is_alive()]) < 5:
                    ask(what)
            except Exception as e:
                bad.append(f"{what}: {type(e).__name__} {e}")
                if lab.p.poll() is not None:
                    bad.append(f"it is gone, with {lab.p.returncode}")
                    break
            jobs = [j for j in jobs if j[0].is_alive()]
            bad += [f"“{t}” hangs since {time.monotonic() - at:.0f} s" for _, t, at in jobs if time.monotonic() - at > 55]
            if time.monotonic() - last > 20:
                last = time.monotonic()
                marks.append(lab.proc.now())
                print(f"  {seconds - (end - last):4.0f} s  {marks[-1]}  waiting {len(jobs)}", flush=True)
            time.sleep(dice.choice((0, .05, .1, .3, .8)))
        lab.ipc.call(dict(cmd="stop"))
        quiet = until(lambda: not lab.status()["state"]["busy"], 8)
        for t, *_ in jobs:
            t.join(6)
        if not quiet or any(t.is_alive() for t, *_ in jobs):
            bad.append("after a last stop something still goes on")
        while len(lab.windows) > 1:
            lab.shut()
        o = lab.do("click apple")
        if o["status"] != "done":
            bad.append(f"a press afterwards: {o}")
        time.sleep(6)
        rest = lab.idle(4)
        after = lab.proc.now()
    finally:
        closed = lab.end()
    half = marks[len(marks) // 2] if marks else first
    if after["mb"] - half["mb"] > 12 or after["files"] - first["files"] > 12 or after["threads"] - first["threads"] > 8 or after["children"] > first["children"] + 1:
        bad.append("something stays behind")
    if rest["idle"] > 1:
        bad.append("it does not come to rest")
    bad += ["it did not close by itself"] * (not closed) + lab.errors()[:10]
    return dict(desk=desk, seed=seed, seconds=seconds, count=count, first=first, half=half, after=after, rest=rest, said=said, bad=bad)


def outside(args: list[str]) -> int:
    named = dict(a.split("=", 1) for a in args if "=" in a)
    words = [a for a in args if "=" not in a]
    long = words[:1] == ["soak"]
    desks = words[long:] or (["x11"] if long else ["x11", "sway", "kwin"])
    all_ = []
    with tempfile.TemporaryDirectory() as d:
        for desk in desks:
            to, wait = Path(d) / desk, float(named.get("seconds", 300)) + 90 if long else 90
            inside = [sys.executable, str(HERE), "--inside", desk, str(to), *(["soak", named.get("seconds", "300"), named.get("seed", "1")] if long else [])]
            more = {"x11": ["openbox", "--"], "kwin": ["-t", str(int(wait))]}.get(desk, [])
            try:
                p = subprocess.run(["bash", str(HERE.parent / "desks" / f"{desk}.sh"), *more, *inside], timeout=wait + 20, env={**os.environ, "LONG": str(int(wait))}, stdin=subprocess.DEVNULL)
                all_.append(json.loads(to.read_text()) if to.exists() else dict(desk=desk, over=[f"ended with {p.returncode}"]))
            except subprocess.TimeoutExpired:
                all_.append(dict(desk=desk, over=["did not end"]))
    if not long:
        table(all_)
    print(json.dumps(all_ if len(all_) > 1 else all_[0], ensure_ascii=False))
    if "to" in named:
        Path(named["to"]).write_text(json.dumps(all_, ensure_ascii=False, indent=1))
    return int(any(g.get("over") or g.get("bad") for g in all_))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--inside"]:
        Path(a[2]).write_text(json.dumps(soak(a[1], float(a[4]), int(a[5])) if a[3:4] == ["soak"] else speed(a[1], 500)))
    elif a[:1] == ["--program"]:
        sys.exit(program(a[1:]))
    elif {"-h", "--help"} & set(a):
        print(__doc__)
    else:
        sys.exit(outside(a))
