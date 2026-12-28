"""The start: the windows' program is woken before anything heavy is loaded, waits for its key, and goes when this program goes; and the libraries come without what nobody uses.
No window, no model, nothing of his: a stand-in takes the place of the windows.

    python lab/start_test.py
"""
import importlib.util, json, os, subprocess, sys, tempfile, time, urllib.request, zlib
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
HOME, TMP = Path(importlib.util.find_spec("app").origin).parent, tempfile.TemporaryDirectory(prefix="start-", ignore_cleanup_errors=True); OUT = Path(TMP.name)
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


def until(ok, wait=20):
    end = time.time() + wait
    while time.time() < end and not ok(): time.sleep(.01)
    return ok()


def fresh(code, path="", **env):
    """What a new Python prints, as JSON."""
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", cwd=HOME, env={**os.environ, "PYTHONPATH": os.pathsep.join(x for x in (str(path), str(HOME)) if x), **env}, creationflags=0x08000000)
    try: return json.loads(r.stdout.splitlines()[-1])
    except (IndexError, ValueError): return r.stdout[-300:] + r.stderr[-600:]


def libraries():
    env = {k: "" for k in ("OPENBLAS_NUM_THREADS",) if k in os.environ}; [os.environ.pop(k) for k in env]
    got = fresh("""import json, os, sys, threading
import app, mimetypes, psutil
heavy = [m for m in ("torch", "transformers", "faster_whisper", "cv2", "openai", "anthropic") if m in sys.modules]
had = mimetypes.inited; mimetypes.init()
print(json.dumps(dict(heavy=heavy, room=os.environ.get("OPENBLAS_NUM_THREADS"), mb=psutil.Process().memory_info().private >> 20, asked=had, wav=mimetypes.guess_type("a.wav")[0])))""")
    check("the program itself loads nothing heavy", isinstance(got, dict) and got["heavy"] == [], got)
    check("and holds less than 200 MB then: numpy sets aside no room for threads", isinstance(got, dict) and got["mb"] < 200, got)
    check("programs started from here do not get that setting", isinstance(got, dict) and got["room"] is None, got)
    check("Windows was not asked for its file types, and can still be", isinstance(got, dict) and got["asked"] is False and got["wav"], got)
    check("his own setting stays", fresh("import json, os, light; print(json.dumps(os.environ['OPENBLAS_NUM_THREADS']))", OPENBLAS_NUM_THREADS="3") == "3")
    lib = OUT / "lib"; (lib / "faster_whisper").mkdir(parents=True); (lib / "torch.py").write_text("REAL = True\n"); (lib / "transformers.py").write_text(""); (lib / "av.py").write_text("open = 1\n")
    (lib / "faster_whisper/__init__.py").write_text("import time, av\nPLAYS = hasattr(av, 'open')\ntry:\n    import torch\n    HAS = True\nexcept ImportError:\n    HAS = False\ntime.sleep(.5)\n"); (lib / "faster_whisper/vad.py").write_text("get_vad_model = 1\n")
    got = fresh("""import json, sys, threading, time, light
box = []; t = threading.Thread(target=lambda: box.append(light.whisper(".vad").get_vad_model)); t.start(); time.sleep(.2)
with light.LOCK:
    import torch                # his eyes wake up in that very moment
t.join(); import transformers
print(json.dumps([box, light.whisper().HAS, torch.REAL, None in sys.modules.values()]))""", lib)
    check("the speech library comes without torch, and whoever wants torch still gets it", got == [[1], False, True, False], got)
    got = fresh("import json, light; w = light.whisper(); import av; print(json.dumps([w.PLAYS, hasattr(av, 'open')]))", lib); check("nor what opens sound files, which is there for whoever wants it", got == [False, True], got)
    got = fresh("import json, torch, light; print(json.dumps(light.whisper().HAS))", lib); check("torch that is there already stays", got is True, got)
    (lib / "faster_whisper/__init__.py").write_text("raise ImportError('broken')\n")
    got = fresh("""import json, sys, light
try: light.whisper()
except ImportError as e: said = str(e)
print(json.dumps([said, "torch" in sys.modules]))""", lib); check("a broken one says so and leaves torch alone", got == ["broken", False], got)


STUB = """import sys, time, json
sys.path[:0] = []; say = lambda **m: (open(sys.argv[1], "a").write(json.dumps(dict(m, at=time.time())) + "\\n"))
say(t="up", args=sys.argv[2:])
if left := int(open(sys.argv[1] + ".busy").read() or 0): open(sys.argv[1] + ".busy", "w").write(str(left - 1)); sys.exit()        # an older one is still there
say(t="key", line=sys.stdin.readline().strip()); sys.stdin.read(); say(t="gone")
"""


def door():
    """The real start of app.py, with a stand-in for the windows."""
    (OUT / "stub.py").write_text(STUB); (OUT / "stub.cmd").write_text(f'@chcp 65001 >nul\n@"{sys.executable}" "{OUT / "stub.py"}" "{OUT / "seen"}" %*\n', "utf-8"); (OUT / "data").mkdir()
    (OUT / "data/settings.json").write_text('{"record": false}'); (OUT / "setup.toml").write_text('[brain]\nuse = "local"\nmodel = "none"\naddress = "http://127.0.0.1:9/v1"\n[voice]\nuse = "none"\n[ears]\nuse = "off"\n[addons]\nuse = ["none"]\n')
    port = 43000 + zlib.crc32(OUT.name.encode()) % 2000          # another lane, or the public copy, may be running this at the same moment: check.py gives no test the name of its lane
    env = {**os.environ, "TERPPILOT_ELECTRON": str(OUT / "stub.cmd"), "TERPPILOT_PORT": str(port), "TERPPILOT_DATA": str(OUT / "data"), "TERPPILOT_SETUP": str(OUT / "setup.toml")}
    (OUT / "seen.busy").write_text("0")
    begin = lambda: subprocess.Popen([sys.executable, "-c", """import ctypes, os, runpy, sys, time
ctypes.windll.user32.MessageBoxW = lambda *a: print(a, flush=True)          # never a box on somebody's screen
ctypes.windll.user32.EnumWindows = lambda *a: 1                 # and never his own TerpPilot
sys.path.insert(0, ""); real = __import__
import builtins
def look(name, *a, **k):
    if name.split(".")[0] in ("aiohttp", "numpy", "comtypes") and not hasattr(sys, "first"): sys.first = open(os.environ["TERPPILOT_DATA"] + "/first", "w").write(str(time.time()))
    return real(name, *a, **k)
builtins.__import__ = look; sys.argv = ["app.py"]; runpy.run_path("app.py", run_name="__main__")"""], cwd=HOME, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=0x08000000); p = begin()
    seen = lambda kind: next((m for l in (OUT / "seen").read_text().splitlines() if (m := json.loads(l))["t"] == kind), None) if (OUT / "seen").exists() else None
    try:
        key = until(lambda: p.poll() is not None or seen("key")) and seen("key") or {}
        check("the windows' program is started and gets a key", len(key.get("line", "")) > 20, (key, p.poll()))
        key, _, shown = key.get("line", "").partition(" "); check("and what he chose about screenshots", shown == "0", shown)
        check("one is started, not two", (OUT / "seen").read_text().count('"up"') == 1)
        up, first = (OUT / "seen").stat() and seen("up"), OUT / "data/first"; check("the port and the place are the ones in force", f"--port={port}" in up["args"] and f"--data={OUT / 'data/shell.json'}" in up["args"], up["args"])
        check("the page is there as soon as the key is", "TerpPilot" in urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{port}/?k={key}", timeout=5).read().decode())
        check("it was woken before the first heavy library", up["at"] < float(first.read_text()) + .5, up["at"] - float(first.read_text()))
    finally: p.kill(); out = p.communicate()[0].decode("utf-8", "replace")
    check("when this program ends, so does the one behind the windows", until(lambda: seen("gone"), 5), out[-300:])
    count = lambda kind: (OUT / "seen").read_text().count(f'"t": "{kind}"') if (OUT / "seen").exists() else 0
    (OUT / "seen").unlink(); (OUT / "seen.busy").write_text("3"); p = begin(); q = None
    try:
        check("three times an older one is still in the way: it tries again", until(lambda: p.poll() is not None or count("key")) and (count("up"), count("key")) == (4, 1), (count("up"), count("key"), p.poll()))
        q = begin(); check("a second start sees that it is not needed, and its windows go without a key", until(lambda: q.poll() is not None or count("gone")) and (count("up"), len([1 for l in (OUT / "seen").read_text().splitlines() if json.loads(l).get("line")])) == (5, 1), (OUT / "seen").read_text()[-600:])
        check("the first one goes on", p.poll() is None and count("gone") == 1, (p.poll(), count("gone")))
    finally: [(x.kill(), x.communicate()) for x in (p, q) if x]


def parts_():
    import app, stage
    real, stage.ELECTRON, made = subprocess.Popen, HOME / "app.py", []
    class Stand:
        def __init__(s, cmd, **k): s.cmd, s.over, s.got = cmd, None, b""; s.stdin = Fake(write=lambda b: setattr(s, "got", s.got + b), flush=lambda: None); made.append(s)
        def poll(s): return s.over
    stage.subprocess = Fake(Popen=Stand, PIPE=-1, DEVNULL=-3)
    try:
        stage.wake(1, OUT / "a.json"); p = stage.shell(1, "KEY", OUT / "a.json", captured=True); check("the woken one is used", made == [p] and p.got == b"KEY 1\n", (len(made), p.got))
        q = stage.shell(1, "KEY", OUT / "a.json", "--test"); check("not woken: it is started then, and the key alone is enough", made == [p, q] and q.got == b"KEY\n" and q.cmd[-1] == "--test", q.got)
        stage.wake(1, OUT / "a.json"); made[-1].over = 0; r = stage.shell(1, "KEY", OUT / "a.json"); check("the woken one made room for an older one that was just closing: a new one", len(made) == 4 and r is made[-1] and r.got, len(made))
        stage.ELECTRON = OUT / "none.exe"; stage.wake(1, OUT / "a.json"); check("no Electron: nothing, and Edge takes over", stage.shell(1, "KEY", OUT / "a.json") is None and len(made) == 4)
        stage.ELECTRON = HOME / "app.py"; stage.wake(1, OUT / "a.json"); made[-1].stdin.write = lambda b: (_ for _ in ()).throw(BrokenPipeError()); check("it goes away just as it is given the key: no error, whoever waits starts another", stage.shell(1, "KEY", OUT / "a.json") is made[-1])
    finally: stage.subprocess = subprocess; subprocess.Popen = real
    s, n = app.Server(port=1, logs=OUT / "x/calls"), []
    ask = lambda: n.append(1) or len(n); s.first = {ask: s.callers.submit(ask)}; until(lambda: n)
    check("what was asked ahead is used once, then it is asked anew", (s.answer(ask), s.answer(ask)) == (1, 2), n)
    def bad_(): n.append(1); raise OSError("no")
    s.first = {bad_: s.callers.submit(bad_)}
    try: s.answer(bad_); told = False
    except OSError: told = True
    check("trouble on the way ahead is not the last word", told and len(n) == 4, n)
    lost, signed, told, was = [[("model", "127.0.0.1", 1)]], [[("claude", "out")], []], [], (app.missing, app.accounts.wanting, app.accounts.words, app.Session)
    def built(*a): raise KeyError(f"built without {a[-1][0][0]}")
    app.missing, app.accounts.wanting, app.accounts.words, app.Session = lambda: lost.pop(0), lambda: signed.pop(0), lambda *a: told.append(a) or ("", "", ""), built
    s.closed = Fake(is_set=lambda: False, wait=lambda t: None); s.ahead(); until(lambda: all(x.done() for x in s.first.values()))
    try: s.prepare()
    except KeyError as e: told.append(str(e))
    finally: app.missing, app.accounts.wanting, app.accounts.words, app.Session = was
    check("a model that does not answer holds nothing up, a sign-in that can be done now does, and is asked about anew", told == [("claude", "out"), "'built without model'"] and not signed and not lost, (told, signed, lost))


libraries(); door(); parts_()
print(f"{good} good, {bad} bad"); sys.stdout.flush(); os._exit(bool(bad))
