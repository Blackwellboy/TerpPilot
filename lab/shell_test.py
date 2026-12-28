"""The windows' program, src/shell/main.js, and its line to TerpPilot, when something goes wrong: a file that is held, a page that crashes, a PC that stood still.
No window, no model, nothing of his: main.js runs in plain node, and shell_stand.js takes the place of Electron, with made-up monitors.

    python lab/shell_test.py
"""
import asyncio, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB.parent / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import stage
NODE = shutil.which("node") or stage.ELECTRON.is_file() and str(stage.ELECTRON)         # Electron is a node as well, if it is asked to be
TMP = tempfile.TemporaryDirectory(prefix="shell-", ignore_cleanup_errors=True); OUT = Path(TMP.name)
bad = 0


def check(name, ok, seen=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


def play(name, js, kept=None):
    """main.js with its bar up, then this. What it puts into `out` comes back, and what is in shell.json afterwards."""
    folder = OUT / name; folder.mkdir(); (folder / "do.js").write_text(js, "utf-8")
    if kept is not None: (folder / "shell.json").write_text(json.dumps(kept), "utf-8")
    r = subprocess.run([NODE, str(LAB / "shell_stand.js"), f"--data={folder}"], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, "ELECTRON_RUN_AS_NODE": "1"}, creationflags=0x08000000)
    try: return json.loads(r.stdout.splitlines()[-1]), json.loads((folder / "shell.json").read_text("utf-8")) if (folder / "shell.json").exists() else {}
    except (IndexError, ValueError): return dict(error=r.stdout[-300:] + r.stderr[-900:]), {}


DRAG = "x.tell(bar, 'drag'); x.S.mouse = { x: 700, y: 500 }; await x.later(60); x.tell(bar, 'drop');"


def held_file():
    """A virus scanner or a backup has shell.json open in the moment TerpPilot starts."""
    kept = {"last": {"capsule": {"screen": 1, "x": .25, "up": 300}}, "0,0,1920x1080@1": {"capsule": {"x": 480, "y": 740}, "panel": {"x": 9, "y": 9, "width": 900, "height": 600}}, "at the office": {"capsule": {"x": 7, "y": 700}}}
    out, now = play("free", "out.at = x.middle(bar)", kept)
    check("the bar stands where he put it", out.get("at") == [480, 740], out)
    out, now = play("moment", "out.at = x.middle(bar)", dict(kept, hold=0))
    check("shell.json held for a moment at the start: the bar still stands there", out.get("at") == [480, 740], out)
    out, now = play("longer", DRAG, dict(kept, hold=1))
    check("held for longer, and then he moves the bar: the places with other monitors are still kept", now.get("at the office") == kept["at the office"], (out, now))
    mine = now.get("0,0,1920x1080@1", {})
    check("and so is that of the panel, beside the new one of the bar", mine.get("panel") == kept["0,0,1920x1080@1"]["panel"] and mine.get("capsule", dict(x=480))["x"] != 480, (out, now))
    out, now = play("never", DRAG, dict(kept, hold=2))
    check("held all the time: nothing is written over what could not be read", now.get("at the office") == kept["at the office"], (out, now))


def crashed():
    """The page of the bar dies while he has the mouse on it."""
    die = "bar.webContents.emit('render-process-gone', {}, { reason: 'crashed' }); await x.later(150);"
    out, _ = play("crash", "x.S.mouse = { x: 960, y: 1000 }; await x.later(150); out.before = bar.through; x.tell(bar, 'held', true); x.tell(bar, 'drag'); await x.later(30);" + die +
                  "x.S.mouse = { x: 960, y: 700 }; await x.later(150); out.moved = x.middle(bar); out.through = bar.through; x.S.mouse = { x: x.middle(bar)[0], y: x.middle(bar)[1] - 20 }; await x.later(150); out.there = bar.through;"
                  "x.tell(bar, 'rects', [{ x: 275, y: 642, w: 210, h: 54 }]); await x.later(150); out.again = bar.through; out.loads = bar.loads.length")
    check("before that it takes his clicks", out.get("before") is False, out)
    check("the page crashed while he dragged the bar: it does not run after the mouse any more", out.get("moved") == [960, 1018], out)
    check("while nothing is to be seen of it, clicks go to what lies under it", out.get("through") is True and out.get("there") is True, out)
    check("and once the page is back, it takes them again", out.get("again") is False and out.get("loads") == 2, out)


def stood_still():
    """The windows' program does not answer for half a minute: the PC was waking up, or had no memory left. Its line is cut, and it comes back by itself."""
    import aiohttp, socket
    import app
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    real, beat = app.web.WebSocketResponse, [.4]
    app.web.WebSocketResponse = lambda **k: real(**dict(k, heartbeat=beat.pop() if beat else 20))          # only the first line: 20 seconds are too long for a test
    server = app.Server(port=port, logs=OUT / "calls"); server.shelled = True; server.run()

    async def go():
        async with aiohttp.ClientSession() as web:
            line = lambda **k: web.ws_connect(f"http://127.0.0.1:{port}/live?k={server.key}&role=shell", headers={"Origin": f"http://127.0.0.1:{port}"}, **k)
            still = await line(autoping=False)              # hears that it is asked, and says nothing
            for _ in range(100):
                await asyncio.sleep(.1)
                if not server.others: break
            check("a line that does not answer is cut", not server.others, server.others)
            check("TerpPilot does not end for it", not server.closed.is_set())
            back = await line(); await asyncio.sleep(.6)
            check("the windows are back, and it goes on", not server.closed.is_set() and list(server.others.values()) == ["shell"], server.others)
            await still.close(); await back.close()
            check("windows that really go still end it at once", await asyncio.to_thread(server.closed.wait, 5))
    asyncio.run(go()); app.web.WebSocketResponse = real


if NODE: held_file(); crashed()
else: print("skip  there is no node here to run main.js in")
stood_still()
print(f"{bad} wrong", flush=True); os._exit(bool(bad))
