"""A start that goes wrong, or is asked for twice: what he is told, what a Yes sets off, what a second click on the icon does, and how long a slow PC gets for the window.
No window, no installer, nothing of his: stand-ins take the place of Windows and Electron.

    python lab/mend_test.py
"""
import ast, importlib.util, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
HOME, TMP = Path(importlib.util.find_spec("app").origin).parent, tempfile.TemporaryDirectory(prefix="mend-", ignore_cleanup_errors=True); OUT = Path(TMP.name)
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


BOX = """import ctypes, json, runpy, subprocess, sys
ctypes.windll.user32.MessageBoxW = lambda *a: print(json.dumps(["box", a[1], a[3]]), flush=True) or int(sys.argv[2])
subprocess.Popen = lambda cmd, **k: print(json.dumps(["run", cmd, str(k.get("cwd")), k.get("creationflags")]), flush=True)
runpy.run_path(sys.argv[1], run_name="__main__"); print(json.dumps(["over"]))"""


def boxes():
    src = OUT / "a & b 100% (1)/src"; src.mkdir(parents=True); shutil.copy(HOME / "start.py", src); (src / "app.py").write_text("import a_package_that_is_missing\n")
    def start(answer, **more): return [json.loads(l) for l in subprocess.run([sys.executable, "-c", BOX, str(src / "start.py"), str(answer)], env=dict(os.environ, **more), capture_output=True, text=True, encoding="utf-8", creationflags=0x08000000).stdout.splitlines()]
    yes = start(6); box = yes[0]
    check("a missing package: said, with a question", "a_package_that_is_missing" in box[1] and "Repair it now?" in box[1] and "install.cmd" in box[1] and box[2] & 0xF == 4, yes)
    check("Yes: the repair runs in a window he sees, from TerpPilot's own folder", len(yes) == 2 and yes[1][1][-3:] == ["/c", ".\\start.cmd", "-Repair"] and Path(yes[1][2]).resolve() == src.parent.resolve() and yes[1][3] == 0x10, yes)
    check("  and nothing with & or % in it reaches cmd", "&" not in str(yes[1][1]) and "%" not in str(yes[1][1]), yes)
    no = start(7); check("No: nothing is run", [x[0] for x in no] == ["box", "over"], no)
    again = start(6, TERPPILOT_REPAIRED="1"); check("the repair ran and did not help: it is not offered over and over, and he reads what does help", [x[0] for x in again] == ["box", "over"] and "did not help" in again[0][1] and "doctor.py" in again[0][1] and again[0][2] & 0xF == 0, again)
    (src / "app.py").write_text("import os\nprint(__import__('json').dumps(['at', os.getcwd()]))\n"); at = start(7); check("called from another folder, one full of downloads: it works in its own, where Python looks first for the programs it starts", Path(at[0][1]).resolve() == src.parent.resolve(), at)
    (src / "app.py").write_text("import os, start\nprint(__import__('json').dumps(['env', 'TERPPILOT_REPAIRED' in os.environ, start.REPAIRED]))\nstart.sorry('x')\n"); late = start(6, TERPPILOT_REPAIRED="1")
    check("  the same for trouble later in the start, and what TerpPilot opens does not inherit it", late[0] == ["env", False, "1"] and "did not help" in late[1][1] and late[-1] == ["over"], late)
    (src.parent / ".update").mkdir(); half = src.parent / ".update/half"; half.write_text("1.3.0")
    for name, more in ("an update broke off half way: finishing it is offered, not install.cmd", {}), ("  also right after a repair, which cannot help there", dict(TERPPILOT_REPAIRED="1")):
        got = start(6, **more); check(name, len(got) == 2 and "broke off half way" in got[0][1] and "install.cmd" not in got[0][1] and got[-1][1][-2:] == ["/c", ".\\update.cmd"] and got[0][2] & 0xF == 4, got)
    got = start(7); check("  before anything of the mixed files runs. After a no he can still work with it", got[0][0] == "box" and got[1][0] == "env", got)
    got = start(6, TERPPILOT_TRYING="1"); check("  a new version that is being tried does not stop at that question", "one version and some of another" not in str(got[0]), got)
    import _winapi; held = _winapi.CreateFile(str(half), 0x80000000, 1, 0, 3, 0, 0); got = start(6); check("  while the files are still being copied, get.ps1 holds that mark: he is told to wait, and no second update begins", len(got) == 1 and "being updated this minute" in got[0][1] and got[0][2] & 0xF == 0, got); _winapi.CloseHandle(held)
    half.unlink(); (src.parent / ".update/plan.json").write_text("{}"); got = start(6)
    check("  the same where its own update was cut off and cannot be taken back: swap.py is gone", "broke off half way" in got[0][1] and got[-1][1][-1] == ".\\update.cmd", got)
    shutil.copy(HOME / "swap.py", src.parent / ".update"); (src.parent / ".update/plan.json").write_text('{"state": "back"}'); got = start(6, TERPPILOT_REPAIRED="")
    check("  one that was taken back is no reason", got[0][0] == "env" and "Repair it now?" in got[1][1] and got[-1][1][-1] == "-Repair", got)
    import app, start as begin
    last = ast.parse((HOME / "app.py").read_text("utf-8")).body[-1]; told = []; was, begin.sorry = begin.sorry, lambda text, repair=True: told.append((text, repair))
    try:
        for e in app.Taken("port 1 is taken"), RuntimeError("its window is missing"):
            def main(): raise e
            exec(compile(ast.Module([last], []), "app.py", "exec"), dict(vars(app), __name__="__main__", main=main, os=Fake(environ=os.environ, _exit=lambda n: None)))
    finally: begin.sorry = was
    check("trouble later in the start is offered the same", len(told) == 2 and "its window is missing" in told[1][0] and told[1][1] is True, told)
    check("another program at the port: no repair is offered, there is nothing to repair", told[0][1] is False, told)


def twice():
    """The second start: the port is taken, and TerpPilot answers there."""
    import app, native, stage
    def run(noted=None, bar=True):
        got, data = [], OUT / f"data {noted} {bar}"; data.mkdir()
        if noted: (data / "port").write_text(str(noted))
        def taken(): raise OSError(10048, "in use")
        server, was = Fake(port=app.PORT, run=taken), (app.find_window, app.another, native.u, stage.wake)
        app.find_window, app.another, stage.wake = lambda pid=None: 77, lambda port: True, lambda *a: got.append(("knock", a[0]))
        native.u = Fake(GetWindowLongW=lambda h, n: 0x08000088 if bar else 8, SetForegroundWindow=lambda h: got.append("front"))
        try: app.main(server, data=data)
        finally: app.find_window, app.another, native.u, stage.wake = was
        return got
    check("the bar is not given the keyboard: it would take it from the window that opens", run() == [], "")
    check("the window in Edge comes to the front", run(bar=False) == ["front"])
    check("it runs at another port: its windows are told there", (got := run(noted=app.SPARE[0])) == [("knock", app.SPARE[0])], got)
    if not shutil.which("node"): return print("LOOK  no Node.js here, so the windows' side of a second click was not tried")
    (OUT / "twice.cjs").write_text(TWICE, "utf-8")
    r = subprocess.run(["node", str(OUT / "twice.cjs"), str(HOME / "shell/main.js"), str(OUT / "shell.json")], input="KEY 1\n", capture_output=True, text=True, encoding="utf-8", timeout=60, creationflags=0x08000000)
    try: got = json.loads(r.stdout.splitlines()[-1])
    except (IndexError, ValueError): got = {}
    check("a second click before the bar is there: no error, nothing opens", got.get("early") == 0, got or r.stderr)
    check("while it has just come: impatience, the bar is enough", got.get("soon") == 0, got or r.stderr)
    check("later: its window opens, and the bar comes on top of the others", got.get("later") == 1 and got.get("top"), got or r.stderr)
    check("  the third time it is that same window, shown again", got.get("again") == 1 and got.get("shown"), got or r.stderr)


def slow():
    """The windows need long to come up. The clock is a stand-in, so nobody waits for it."""
    import app
    def start(comes=None, dies=None):
        clock, began, ups = [1000.0], 1000.0, []
        window = Fake(pid=1, poll=lambda: 0 if dies is not None and clock[0] - began >= dies else None)
        class Server:
            port, key, settings, session, shelled, phones = 1, "KEY", dict(record=True), None, False, None
            run = ahead = push = closed = lambda s: None
            socket = property(lambda s: comes is not None and clock[0] - began >= comes or None)
        def sleep(n): clock[0] += n
        def opened(*a): raise KeyError("open")
        put = dict(taken=lambda data: False, time=Fake(time=lambda: clock[0], monotonic=lambda: clock[0], sleep=sleep), native=Fake(ahead=lambda: None), shell=lambda *a, **k: ups.append(1) or window, access=Fake(Watch=opened), subprocess=Fake(run=lambda *a, **k: None))
        was = {k: getattr(app, k) for k in put}; [setattr(app, k, v) for k, v in put.items()]
        data = OUT / f"slow {comes} {dies}"
        try: app.main(Server(), data=data)
        except (KeyError, RuntimeError) as e: return str(e), round(clock[0] - began), len(ups)
        finally: [setattr(app, k, v) for k, v in was.items()]
    got = start(comes=30); check("a slow PC gets the time it needs for the window", got[0] == "'open'" and got[1] == 30, got)
    got = start(); check("one that never comes is given up at last", "did not open" in got[0] and 55 < got[1] < 65, got)
    got = start(dies=0); check("one that ends at once is tried again a few times, and nobody waits long for it", "did not open" in got[0] and got[1] < 5 and got[2] == 7, got)


# main.js in Node, with an Electron that does nothing and remembers. Its clock is set forward by hand.
TWICE = """const Module = require('module'), { EventEmitter } = require('events'), load = Module._load, made = []
const any = () => new Proxy(function () {}, { get: (t, k) => k === Symbol.toPrimitive ? () => 0 : k === 'then' ? undefined : any(), apply: () => any(), construct: () => any(), set: () => true })
const quiet = (o, more) => new Proxy(Object.assign(o, more), { get: (t, k) => k in t ? t[k] : any() })
const box = { x: 0, y: 0, width: 1920, height: 1080 }, display = { id: 1, scaleFactor: 1, bounds: box, workArea: box }
class Win extends EventEmitter {
  constructor(o) {
    super(); this.o = o; this.did = []; made.push(this)
    this.webContents = quiet(new EventEmitter(), { loadURL: () => {} })
    return new Proxy(this, { get: (t, k) => k in t ? t[k] : k === 'isDestroyed' ? () => false : k === 'getBounds' ? () => box : k === 'getNativeWindowHandle' ? () => Buffer.alloc(8) : (...a) => { t.did.push(k) }, set: (t, k, v) => { t[k] = v; return true } })
  }
  loadURL(u) { this.url = u }
}
const app = quiet(new EventEmitter(), { requestSingleInstanceLock: () => true, whenReady: () => Promise.resolve() })
const screen = quiet(new EventEmitter(), { getAllDisplays: () => [display], getPrimaryDisplay: () => display, getDisplayNearestPoint: () => display, getDisplayMatching: () => display, dipToScreenRect: (w, b) => b, getCursorScreenPoint: () => ({ x: 5, y: 5 }) })
Module._load = (name, ...a) => name === 'electron' ? { app, screen, BrowserWindow: Win, Menu: any(), Tray: any(), ipcMain: any(), nativeImage: any(), nativeTheme: {}, session: any(), systemPreferences: any() } : load(name, ...a)
global.WebSocket = class { }
const now = Date.now, born = now(); let ahead = 0; Date.now = () => now() + ahead
process.getCreationTime = () => born; process.argv.push('--port=1', '--key-stdin', '--data=' + process.argv[3])
require(process.argv[2])
const panels = () => made.filter(w => /[/]panel/.test(w.url)), click = () => app.emit('second-instance')
const end = Date.now() + 20000, out = {}
click(); out.early = panels().length
const wait = setInterval(() => {
  const bar = made.find(w => !/panel|overlay/.test(w.url))
  if (!bar && Date.now() < end) return
  clearInterval(wait); click(); bar.emit('ready-to-show'); click(); out.soon = panels().length
  ahead = 60000; bar.did.length = 0; click(); out.later = panels().length; out.top = bar.did.includes('moveTop')
  panels()[0]?.did.splice(0); click(); out.again = panels().length; out.shown = !!panels()[0]?.did.includes('show')
  console.log(JSON.stringify(out)); process.exit(0)
}, 20)
"""


boxes(); twice(); slow()
print(f"{good} good, {bad} bad"); sys.stdout.flush(); os._exit(bool(bad))
