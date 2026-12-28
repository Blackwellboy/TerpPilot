"""The browser parts of real_test.py, rehearsed here: the same requests, the same pages and the whole session, with the Chrome or the Edge of this PC, a new profile and the hidden desktop.
What it cannot rehearse is what is not here: Brave, Vivaldi, Opera, Firefox.

    python lab/aside.py lab/tour_test.py [chrome] [edge]
"""
import os, shutil, subprocess, sys, tempfile, threading, time, http.server
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import app, parts, psutil           # before real_test.py, which puts lab/ first, and there is another pc.py in it
import real_test, real_parts, system
SWITCHES = ["--disable-sync", "--mute-audio", "--no-pings", "--disable-features=CalculateNativeWinOcclusion,OptimizationHints,OptimizationGuideModelDownloading", "--disable-component-update", "--window-position=60,40", "--window-size=1200,900"]
started, home = [], Path(tempfile.mkdtemp(prefix="tour-", dir=os.environ.get("TERPPILOT_OUT") or None))
real_test.run = lambda line: started.append(subprocess.Popen([line[0], *SWITCHES, *line[1:]])) or allowed.add(started[-1].pid)       # nothing else of real_test.py is let loose here
(home / "downloads").mkdir(); system.places = lambda: dict(downloads=[home / "downloads"])          # and not his own folders
real_test.powershell, real_test.picture, allowed = lambda *a, **k: "not asked here", lambda at: None, set()


class Here(real_test.Hands):
    def __init__(self, session, out): super().__init__(Fake(session=session), out)
    def front(self, hwnd):          # in a run a real key press does it; here nothing may reach the keyboard
        self.s.desktop.front = hwnd


class Rehearsal(real_test.Run):
    def __init__(self, name, session):
        self.name, self.out, self.rows, self.kept, self.asked, self.at, self.said, self.app, self.server = name, home / name, [], {}, "", time.time(), "", None, None
        self.out.mkdir(); self.hands = Here(session, self.out); real_test.Script.notes = self.out / "planner.txt"
    def call(self, wait=90, **what): return getattr(self.hands, what["do"])(dict(dict(yes=True, leave=False), **what))
    def do(self, what, command): (home / "downloads/ticket.txt").write_text("ticket")
    def home(self, name, folder=False): at = home / "files" / name; (at if folder else at.parent).mkdir(parents=True, exist_ok=True); return str(at)
    def picture(self, name): pass


serve = http.server.ThreadingHTTPServer(("127.0.0.1", 0), real_test.Script); threading.Thread(target=serve.serve_forever, daemon=True).start()
(home / "setup.toml").write_text(f'[brain]\nuse = "local"\naddress = "http://127.0.0.1:{serve.server_port}/v1"\nmodel = "script"\n[voice]\nuse = "none"\n[ears]\nuse = "off"\n[addons]\nuse = ["surf", "system", "pickers"]\n', "utf-8")
os.environ["TERPPILOT_SETUP"] = str(home / "setup.toml"); parts.NOW = parts.read(home / "setup.toml")
wrong, real_test.Script.notes = 0, home / "before.txt"
for name in [x for x in sys.argv[1:] if x in ("chrome", "edge")] or ["chrome"]:
    allowed.clear(); started.clear(); s = app.Session(lambda **m: None, allowed, home / f"calls-{name}"); s.desktop.watching = False; t = Rehearsal(name, s)
    try:
        exe = dict(chrome=r"C:\Program Files\Google\Chrome\Application\chrome.exe", edge=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")[name]
        real_parts.chromium(t, name.capitalize(), [exe], "", "", "--inprivate" if name == "edge" else "--incognito")
    except real_test.Left as e: t.row("this part", str(e), False)
    finally:
        for p in started:
            try: q = psutil.Process(p.pid); [x.kill() for x in [*q.children(recursive=True), q]]
            except psutil.Error: pass
    wrong += sum(r["ok"] is False for r in t.rows)
print(real_test.table(home)); time.sleep(1)
if not wrong: shutil.rmtree(home, ignore_errors=True)
else: print("left to look at:", home)
print(f"{wrong} wrong" if wrong else "tour: all good"); sys.stdout.flush(); os._exit(bool(wrong))
