"""Thirty targets, one after another at random places: how fast, how many missed, how many wrong. The page or the window counts, never the assistant. See docs/BENCHMARK.md.

    python lab/aim.py                               TerpPilot, all kinds, in a web page and in a normal window, on an invisible desktop
    python lab/aim.py web decoy odd runs=3          only the page, some kinds, several times. "window" is only the window
    python lab/aim.py hand "Its name" [kinds]       any other assistant: opens the page in your browser, tells you what to say to it, and keeps the record
    python lab/aim.py check FILE ...                do the numbers in a record follow from its single targets?

TerpPilot is only given the sentence that stands on the page. The whole program is used: its session, its planner, its hands. The model is a stand-in that fails when it is asked.
"""
from here import LAB, ROOT, SCRATCH
import functools, http.server, json, os, shutil, statistics as st, subprocess, sys, threading, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent; KINDS = "plain moving decoy odd short".split(); WINDOW = [k for k in KINDS if k != "decoy"]; PAGE = HERE / "practice" / "aim"


class Files(http.server.SimpleHTTPRequestHandler):
    """The page, and where it hands in its result."""
    got = []
    def log_message(self, *a): pass
    def do_POST(self):
        self.got.append(json.loads(self.rfile.read(int(self.headers["Content-Length"])))); self.send_response(204); self.end_headers()


def serve():
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Files, directory=str(PAGE))); threading.Thread(target=s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{s.server_address[1]}/aim.html"


def until(test, wait=10):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.01)
    return r


def line(r): return f"{r['kind']:7} hit {r['hit']} of {r['targets']}, missed {r['missed']}, wrong {r['wrong']}, beside {r['beside']} | all in {r['all_ms'] / 1000:.2f} s, middle {r['middle_ms'] or 0:.0f} ms, {r['fastest_ms'] or 0:.0f} to {r['slowest_ms'] or 0:.0f}"


class Nobody:
    """The model. It is not needed here, and if it is asked after all, that counts as not understood."""
    long, name, short, slow, asking, sees, asked = 10 ** 9, "none", False, False, False, False, 0
    def ask(self, text, on_text=None, picture=None): Nobody.asked += 1; on_text('{"do":"fail","say":"the model was needed"}\n'); return dict(final="", text="")
    def drop(self): return True
    def gone(self): return False
    def kill(self): pass
    close = kill


class Player:
    """The whole of TerpPilot in front of a test browser."""
    def __init__(self):
        import app, parts, lab_chrome as lc, page as P
        from desk import SCRATCH
        from hands import Hands
        self.lc, self.P, self.seen = lc, P, []; parts.NOW = parts.read("none")
        parts.NOW["voice"]["use"], parts.NOW["ears"]["use"] = "none", "off"
        app.Session.new_brain = app.Session.new_thinker = lambda s, *a, **k: Nobody(); app.Session.warm_search = lambda s: None
        self.at = serve(); p, self.hwnd = lc.start(Hands("aim"), "about:blank"); self.pid = p.pid
        self.tab = lc.Tab(until(lc.pages)[0]["webSocketDebuggerUrl"]); self.js = self.tab.js
        self.calls = SCRATCH / f"calls-{os.getpid()}"; self.s = app.Session(lambda **m: self.seen.append(m), {p.pid}, self.calls); self.s.desktop.front = self.hwnd; self.s.desktop.watching = False

    def mouse(self): p = self.P.w.POINT(); self.P.u.GetCursorPos(self.P.c.byref(p)); return p.x, p.y

    def window(self, kind, seed):
        """The same in a normal window."""
        from desk import SCRATCH
        import native
        file = SCRATCH / f"aim-{os.getpid()}-{time.time_ns()}.json"; go = Path(f"{file}.go")
        p = subprocess.Popen(["pwsh", "-NoProfile", "-STA", "-File", str(PAGE / "aim.ps1"), "-Kind", kind, "-Result", str(file), "-Seed", str(seed)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
        def there():
            found = []
            native.u.EnumWindows(native.PROC(lambda h, _: (native.title(h) == "Thirty targets in a window" and self.P.u.IsWindowVisible(self.P.w.HWND(h)) and found.append(h)) or True), 0)
            return found
        try:
            h = until(there, 40)[0]; time.sleep(1); self.s.desktop.only.add(p.pid); self.s.desktop.front = h
            return self.play(kind, "Press the odd numbers" if kind == "odd" else "Hit the target every time it shows up", go.touch, lambda: file.exists() and json.loads(file.read_text("utf-8")), lambda: dict(kind=kind))
        finally:
            self.s.desktop.front = self.hwnd; p.kill(); p.wait(5)
            for f in (file, go): f.unlink(missing_ok=True)

    def go(self, kind, seed, more=""):
        self.tab.call("Page.navigate", url=f"{self.at}?kind={kind}&seed={seed}{more}"); until(lambda: self.js("document.readyState") == "complete" and self.js("typeof begin") == "function"); time.sleep(.6)
        Files.got.clear(); return self.play(kind, self.js("SAY[kind]"), lambda: self.js("begin()"), lambda: Files.got and Files.got[0], lambda: self.js("({kind,rows,stray})"))

    def play(self, kind, said, begin, result, so_far):
        """He says the sentence, the targets begin a second after TerpPilot watches, and what counts is what the page or window hands in."""
        self.seen.clear(); Nobody.asked = 0; mouse, box = self.mouse(), []
        t = threading.Thread(target=lambda: box.append(self.s.errand(said, 100)), daemon=True); t.start()
        if not until(lambda: box or any(m["t"] == "step" and "Waiting" in m["text"] for m in self.seen), 15) or box: return dict(kind=kind, said=said, not_understood=box and box[0]["say"])
        time.sleep(1); begin(); got = until(result, 170); end = time.time(); t.join(8); self.s.stop(); t.join(5)
        return dict(got or so_far(), model_asked=Nobody.asked, mouse_moved=self.mouse() != mouse, say=box[0]["say"] if box else None, went_on_s=round(time.time() - end, 1))

    def close(self):
        self.s.close(); self.lc.stop(); time.sleep(1)
        for f in (self.lc.PROFILE, self.calls): shutil.rmtree(f, ignore_errors=True)


def right(r):
    """Do the sums of a result follow from its thirty targets? Gives what does not."""
    ms = sorted(x["ms"] for x in r["rows"] if "ms" in x)
    again = dict(hit=len(ms), missed=sum(bool(x.get("missed")) for x in r["rows"]), wrong=sum(x.get("wrong", 0) for x in r["rows"]), middle_ms=st.median(ms) if ms else None)
    return [f"{k} is {r[k]}, and its targets say {v}" for k, v in again.items() if r[k] != v and (v is None or r[k] is None or abs(r[k] - v) > .06)] + ([f"{len(r['rows'])} targets"] if len(r["rows"]) != r["targets"] else [])


def number(args, name, else_): return next((int(a[len(name) + 1:]) for a in args if a.startswith(name + "=")), else_)


def keep(rows, who):
    from record import record
    record("aim", rows, test="lab/aim.py", who=who, model="none" if who == "TerpPilot" else "", runs=sum(1 for r in rows if "all_ms" in r))


def hand(name, kinds, args):
    """For an assistant that somebody talks to. The targets begin when he presses Start on the page, so that nobody loses time by reading this."""
    import webbrowser
    at, out = serve(), []
    for k in kinds:
        Files.got.clear(); webbrowser.open(f"{at}?kind={k}&seed={number(args, 'seed', 1)}")
        print(f"\n{k}: tell {name} the sentence that stands at the top of the page, word for word and nothing else. As soon as it is ready, press Start there. Ctrl+C skips this one.", flush=True)
        try:
            if got := until(lambda: Files.got, 900): out.append(got[0]); print(line(got[0]), flush=True)
        except KeyboardInterrupt: print("skipped")
    if out: keep(out, name)


def main(args):
    if args[:1] == ["check"]:
        wrong = [(f, r["kind"], why) for f in args[1:] for r in json.loads(Path(f).read_text("utf-8"))["results"] if "rows" in r for why in right(r)]
        print(*wrong or ["The numbers follow from the targets."], sep="\n"); return bool(wrong)
    kinds = [a for a in args if a in KINDS] or KINDS
    if args[:1] == ["hand"]: return hand(args[1] if len(args) > 1 and args[1] not in KINDS else "it", kinds, args)
    if os.environ.get("TERPPILOT_AIM") != "inside":         # on a desktop of its own, so that nobody sees or feels anything of it
        return subprocess.run([sys.executable, str(HERE / "aside.py"), str(Path(__file__).resolve()), *args], env=dict(os.environ, TERPPILOT_AIM="inside")).returncode
    p, out = Player(), []
    try:
        for n in range(number(args, "runs", 1)):
            for k, where in [(k, p.go) for k in kinds if "window" not in args] + [(k, p.window) for k in kinds if k in WINDOW and "web" not in args]:
                r = where(k, number(args, "seed", 1) + n); out.append(r); print("window" if where == p.window else "web   ", line(r) if "all_ms" in r else r, flush=True)
    finally:
        p.close()
        if out: keep(out, "TerpPilot")
    return not all("all_ms" in r and not r["wrong"] and not r["model_asked"] and not r["mouse_moved"] for r in out)


if __name__ == "__main__":
    code = main(sys.argv[1:]); sys.stdout.flush(); os._exit(int(bool(code)))
