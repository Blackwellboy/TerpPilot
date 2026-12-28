"""How heavy TerpPilot is: how long it takes to load, what it holds, what it costs while nothing happens, and how big it is on the disk.
No model, no window, no sound: the same stand-ins as in soak_test.py.

    python lab/weigh.py                 all of it, about two minutes
    python lab/weigh.py load idle       only these parts: load first idle disk shell
    python lab/weigh.py shell           the windows, which needs Electron and shows them for half a minute, so on a desktop of its own: python lab/aside.py lab/weigh.py shell
    python lab/weigh.py out=FILE        and as JSON into that file
"""
import contextlib, importlib.metadata, json, os, re, shutil, subprocess, sys, tempfile, threading, time
from collections import Counter
from pathlib import Path
from statistics import median
LAB = Path(__file__).resolve().parent; SRC = LAB.parent / "src"
sys.stdout.reconfigure(encoding="utf-8"); sys.path[:0] = [str(SRC)]
ALL = "import app, importlib, parts\nfor n in app.ADDONS: importlib.import_module(n)\n"
SAYS = "import json, psutil, sys, threading, time\nm = psutil.Process().memory_info()\nprint(json.dumps(dict(s=round(time.perf_counter() - T, 3), mb=round(m.private / 2**20, 1), rss=round(m.rss / 2**20, 1), modules=len(sys.modules), threads=threading.active_count())))"


def python(code, *flags, src=SRC, **env):
    r = subprocess.run([sys.executable, *flags, "-c", code], capture_output=True, text=True, encoding="utf-8", cwd=src, env={**os.environ, "PYTHONPATH": str(src), "PYTHONUTF8": "1", **env})
    if r.returncode: sys.exit(r.stderr[-3000:])
    return r


def measure(code, times=7, **k):
    rows = [json.loads(python("import time; T = time.perf_counter()\n" + code + SAYS, **k).stdout.splitlines()[-1]) for _ in range(times)]
    return {key: median(r[key] for r in rows) for key in rows[0]}


def slowest(code, n=45):
    """What each module takes by itself, and with all that it brings, in ms."""
    rows = [(int(a), int(b), c) for a, b, c in re.findall(r"import time:\s+(\d+) \|\s+(\d+) \|\s*(\S+)", python(code, "-X", "importtime").stderr)]
    return dict(own=[(c, round(a / 1000, 1)) for a, _, c in sorted(rows, reverse=True)[:n]], whole=[(c, round(b / 1000, 1)) for _, b, c in sorted(rows, key=lambda r: -r[1])[:n]])


def load():
    python(ALL)             # the first one writes what Python keeps of them
    return dict(python=measure(""), app=measure("import app\n"), all=measure(ALL), slowest=slowest(ALL))


def first():
    """The very first start: nothing of src/ is compiled yet."""
    with tempfile.TemporaryDirectory(prefix="weigh-") as d:
        new = Path(d) / "src"; rows = []
        for _ in range(3):
            shutil.rmtree(new, ignore_errors=True); shutil.copytree(SRC, new, ignore=shutil.ignore_patterns("__pycache__", "node_modules"))
            rows.append(measure(ALL, 1, src=new)["s"])
        return dict(s=median(rows))


def idle(seconds=40):
    """A session with every add-on, and nobody there."""
    import soak_test as soak, psutil
    from soak_test import app, parts
    soak.how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["leave_out"] = "none", "off", ["agents"]
    t = time.perf_counter(); app.Session(soak.push, set(), soak.OUT / "data/calls"); up = time.perf_counter() - t
    time.sleep(15); me = psutil.Process(); woken, nap, wait = Counter(), time.sleep, threading.Condition.wait

    def where(depth):
        f = sys._getframe(depth)
        while f and Path(f.f_code.co_filename).name in ("threading.py", "queue.py", "weigh.py"): f = f.f_back
        return f"{Path(f.f_code.co_filename).name}:{f.f_lineno} {f.f_code.co_name}" if f else "?"

    def sleep(n): woken[where(2)] += 1; nap(n)

    def waits(self, timeout=None):
        if timeout is not None: woken[where(2)] += 1
        return wait(self, timeout)
    def each(): return {t.id: t.user_time + t.system_time for t in me.threads()}
    before, cpu, t = each(), sum(me.cpu_times()[:2]), time.perf_counter()
    nap(seconds)
    took, cpu, after = time.perf_counter() - t, sum(me.cpu_times()[:2]) - cpu, each()
    names = {t.native_id: t.name for t in threading.enumerate()}
    time.sleep, threading.Condition.wait = sleep, waits; nap(10); time.sleep, threading.Condition.wait = nap, wait
    m = me.memory_info()
    return dict(up=round(up, 2), cpu_percent=round(100 * cpu / took, 2), mb=round(m.private / 2**20, 1), rss=round(m.rss / 2**20, 1), threads=len(after), python_threads=len(names), handles=me.num_handles(), modules=len(sys.modules),
                busy=[(names.get(i, str(i)), round(100 * (x - before.get(i, 0)) / took, 2)) for i, x in sorted(after.items(), key=lambda kv: before.get(kv[0], 0) - kv[1])[:12] if x > before.get(i, 0)],
                wakes_per_second=round(sum(woken.values()) / 10, 1), wakes=[(w, n / 10) for w, n in woken.most_common(30)])


def disk():
    size = lambda p: sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
    mb = lambda n: round(n / 2**20, 1); out, big = {}, []
    for d in importlib.metadata.distributions():
        n = 0
        for f in d.files or []:
            try: b = d.locate_file(f).stat().st_size
            except OSError: continue
            n += b; b > 3 * 2**20 and big.append((str(f), mb(b)))
        out[d.name] = mb(n)
    e = SRC / "shell/node_modules/electron/dist"
    return dict(packages=round(sum(out.values()), 1), each=sorted(out.items(), key=lambda x: -x[1])[:35], files=sorted(big, key=lambda x: -x[1]),
                electron=e.is_dir() and dict(all=mb(size(e)), files=sorted(((str(f.relative_to(e)), mb(f.stat().st_size)) for f in e.rglob("*") if f.is_file()), key=lambda x: -x[1])[:15], locales=mb(size(e / "locales"))))


def shell():
    """The windows' program, with nothing behind it: at rest, with the settings open, and after they were closed."""
    import app, psutil
    out = Path(tempfile.mkdtemp(prefix="weigh-shell-")); server = app.Server(port=46990); server.run(); t = time.perf_counter()
    p = app.shell(server.port, server.key, out / "shell.json", "--test", "--spare=6", captured=True); got = {}

    def until(ok, wait=30):
        end = time.perf_counter() + wait
        while time.perf_counter() < end and not ok(): time.sleep(.005)
        return bool(ok())
    panel = lambda: (getattr(server, "windows", None) or {}).get("panel")

    def now(seconds=5):
        cpu, rows = {}, []
        for q in [psutil.Process(p.pid)] + psutil.Process(p.pid).children(recursive=True):
            with contextlib.suppress(psutil.Error): cpu[q] = sum(q.cpu_times()[:2])
        time.sleep(seconds)
        for q, was in cpu.items():
            with contextlib.suppress(psutil.Error):         # one that has just ended
                rows.append((next((a[7:] for a in q.cmdline() if a.startswith("--type=")), "main"), round(q.memory_info().private / 2**20, 1), round(100 * (sum(q.cpu_times()[:2]) - was) / seconds, 1)))
        return dict(mb=round(sum(r[1] for r in rows), 1), cpu_percent=round(sum(r[2] for r in rows), 1), each=rows)

    def opened(page):
        t = time.perf_counter(); server.push(t="shell", do="open-panel", page=page); return until(panel) and round(time.perf_counter() - t, 3)
    try:
        got["there"] = until(lambda: getattr(server, "windows", None)) and round(time.perf_counter() - t, 2); time.sleep(6); got["at rest"] = now()
        got["settings open after"] = opened("settings"); time.sleep(2); got["open"] = now(); server.push(t="shell", do="close-panel"); time.sleep(.5)
        got["just closed"] = now(3); got["given back"] = until(lambda: not panel(), 15); time.sleep(2); got["later"] = now(); got["open again after"] = opened(""); time.sleep(1); got["and open"] = now(3)
    finally: server.push(t="shell", do="quit"); time.sleep(1); p.poll() is None and p.kill()
    return got


if __name__ == "__main__":
    asked = [a for a in sys.argv[1:] if "=" not in a] or ["load", "first", "disk", "idle"]; got = {}
    for name in asked:
        got[name] = globals()[name](); print(f"\n== {name}"); [print(f"{k}: {json.dumps(v)}") for k, v in got[name].items()]; sys.stdout.flush()
    for a in sys.argv[1:]:
        if a.startswith("out="): Path(a[4:]).write_text(json.dumps(got, indent=1), "utf-8")
    os._exit(0)
