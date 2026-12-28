"""The whole program for real, on a screen of its own that nobody sees: python lab/app_live.py [x11|sway|labwc|kwin] [folder for pictures]

It starts terp with a brain that answers from a file, opens a practice window, and asks for things over the command line, with the key and in the window.
What happened is read from the practice window itself, not from what terp says about it. Nothing of the user's own is touched.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve()
LINUX = HERE.parent.parent
sys.path.insert(0, str(LINUX))
bad = 0
BRAIN = {"answers": [
    {"if": "fill in the form", "say": '{"do":"set","id":{Name},"value":"Ada"}\n{"do":"set","id":{Country},"value":"Spain"}\n{"do":"done","expect":[{"id":{Name},"value":"Ada"}],"say":"The form is filled in."}'},
    {"if": "write for ever", "say": '{"do":"wait","seconds":15}'},
    {"if": "how many apples", "say": '{"do":"answer","say":"There are three apples."}'},
], "else": '{"do":"fail","say":"The fake brain has no answer for that"}'}


def tried(what: str, do) -> object:
    global bad
    t = time.perf_counter()
    try:
        got, ok = do(), True
    except Exception as e:
        got, ok = f"{type(e).__name__}: {e}", False
    ok = ok and got is not False and got is not None
    bad += not ok
    print(f"{'ok  ' if ok else 'BAD '} {(time.perf_counter() - t) * 1000:7.0f} ms  {what}: {str(got)[:260]}", flush=True)
    return got if ok else None


def until(do, seconds: float = 6):
    end = time.monotonic() + seconds
    while True:
        try:
            got = do()
        except Exception:
            got = None
        if got or time.monotonic() > end:
            return got
        time.sleep(.03)


def inside(pictures: Path) -> int:
    from terp import ipc
    home = Path(tempfile.mkdtemp(prefix="terp-app-"))
    os.environ["TERPPILOT_HOME"] = str(home)
    (home / "brain.json").write_text(json.dumps(BRAIN))
    (home / "config").mkdir()
    (home / "config" / "settings.json").write_text(json.dumps(dict(ready=True, pictures=False, agents=True)))
    state = home / "practice.json"
    run = [sys.executable, "-m", "terp"]

    def terp(*a: str, wait: float = 30) -> subprocess.CompletedProcess:
        return subprocess.run([*run, *a], cwd=LINUX, capture_output=True, text=True, timeout=wait, stdin=subprocess.DEVNULL)

    def do(text: str) -> dict:
        got = terp("do", text, "--json")
        return json.loads(got.stdout or "null") or dict(ok=False, error=got.stderr)

    def outcome(text: str) -> dict:
        got = do(text)
        o = got.get("outcome") or got
        return dict(status=o.get("status"), say=o.get("say", o.get("error")), steps=o.get("steps"), ms=o.get("ms"))

    def practice() -> dict:
        return json.loads(state.read_text())

    def status() -> dict:
        return ipc.call(dict(cmd="status"))

    def picture(name: str) -> str:
        from terp.desktops import compositor
        c = compositor()
        (pictures / f"{name}.png").write_bytes(c.picture())
        return f"{pictures}/{name}.png"
    window = subprocess.Popen([sys.executable, str(HERE.parent / "practice_gtk3.py"), str(state)], stderr=subprocess.DEVNULL)
    tried("the practice window", lambda: bool(until(practice, 10)))
    began = time.monotonic()
    log = open(home / "terp.log", "w")
    program = subprocess.Popen([*run, "--fake-brain", str(home / "brain.json"), "--quiet"], cwd=LINUX, stdout=log, stderr=log)
    try:
        tried("it answers", lambda: bool(until(ipc.running, 10)) and f"after {time.monotonic() - began:.2f} s")
        tried("the key works", lambda: until(lambda: status()["state"]["shortcut"], 8))
        tried("everything has started", lambda: until(lambda: status()["parts"]["voice"] != "starting" and status()["took"], 20))
        print("          ", {k: v for k, v in status().items() if k in ("parts", "problems", "took")}, flush=True)
        tried("a second one only brings up the window", lambda: terp().returncode == 0 and program.poll() is None)
        time.sleep(1)
        tried("a picture with the window", lambda: picture("window"))
        first = subprocess.Popen([*run, "do", "how many apples are there", "--json"], cwd=LINUX, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        from agents_live import by_hand, holding
        tried("a script has to be let in first", lambda: holding("Let it look"))
        time.sleep(.7)
        by_hand("yes")
        tried("and it is, once", lambda: first.wait(10) == 0)
        tried("a question", lambda: (o := outcome("how many apples are there"))["say"] == "There are three apples." and o)
        # TerpPilot's own window is in front now. The practice window has to be found behind it.
        tried("press a button by its name", lambda: (o := outcome("click refresh")) and until(lambda: "refresh" in practice()["log"], 2) and o)
        tried("tick a box", lambda: (o := outcome("click gift wrap")) and until(lambda: practice()["gift"], 2) and o)
        tried("the menu", lambda: (o := outcome("open the preferences")) and o)
        tried("a plan of the brain", lambda: (o := outcome("fill in the form")) and until(lambda: practice()["name"] == "Ada" and practice()["country"] == "Spain", 2) and o)
        tried("undo", lambda: (o := outcome("undo that")) and (until(lambda: practice()["name"] == "" and practice()["country"] == "Germany", 2) and o or print("          ", o, practice())))
        # What needs a yes
        asking = subprocess.Popen([*run, "do", "click delete all", "--json"], cwd=LINUX, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, stdin=subprocess.DEVNULL)
        tried("deleting asks first", lambda: holding(seconds=5))
        time.sleep(.6)
        tried("a picture of the question", lambda: picture("question"))
        tried("a script cannot say yes", lambda: terp("yes").returncode == 1 and status()["state"]["phase"] == "holding")
        tried("a yes as a request is none", lambda: "does not go this way" in terp("do", "yes").stderr and status()["state"]["phase"] == "holding")
        tried("stop is a no", lambda: terp("stop").returncode == 0 and until(lambda: status()["state"]["phase"] == "asleep", 4))
        said = asking.communicate(timeout=20)[0]
        tried("nothing was deleted", lambda: "deleted" not in practice()["log"] and json.loads(said)["outcome"]["status"])
        # Stop while it works
        long = subprocess.Popen([*run, "do", "write for ever", "--json"], cwd=LINUX, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, stdin=subprocess.DEVNULL)
        tried("a long job", lambda: until(lambda: status()["state"]["phase"] == "working", 5))
        time.sleep(.6)
        tried("a picture of it at work", lambda: picture("working"))

        def stopping():
            t = time.monotonic()
            terp("stop")
            o = json.loads(long.communicate(timeout=20)[0])["outcome"]
            return o["status"] == "stopped" and f"after {time.monotonic() - t:.2f} s" or print("          ", o)
        tried("stop ends it", stopping)
        gone = subprocess.Popen([*run, "do", "write for ever", "--wait"], cwd=LINUX, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        until(lambda: status()["state"]["phase"] == "working", 5)
        gone.terminate()
        gone.wait(5)
        tried("whoever asked is gone, so the job ends", lambda: until(lambda: status()["state"]["phase"] == "asleep", 5))
        tried("the key opens the box to type in, or the microphone", lambda: press("ctrl+alt+l") and until(lambda: (s := status()["state"]) and (s["open"] or s["voice_note"] or not s["voice"]) and s["phase"], 4))
        time.sleep(.6)
        tried("a picture of that", lambda: picture("key"))
        terp("stop")
        print("          ", {k: v for k, v in status()["state"].items() if k in ("phase", "open", "voice", "voice_note", "failed")})
        tried("the status in words", lambda: terp("status").stdout.replace("\n", " | "))
        if os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY") and shutil.which("i3lock"):
            lock = subprocess.Popen(["i3lock", "-n"], stderr=log)
            time.sleep(.5)
            tried("nothing runs behind i3lock, which tells nobody", lambda: "locked" in (o := outcome("click refresh"))["say"] or print("          ", o, lock.poll()))
            tried("and it is noticed by itself", lambda: until(lambda: status()["state"]["locked"], 4))
            lock.terminate()
            lock.wait(5)
            tried("then it goes on", lambda: until(lambda: not status()["state"]["locked"], 4) and (o := outcome("click refresh"))["status"] == "done" and o)
        tried("the log keeps no words", lambda: (t := (home / "cache" / "terppilot.log").read_text()) and not any(w in t for w in ("apples", "delete", "ractice")) and f"{len(t.splitlines())} lines")
        tried("quit", lambda: terp("quit").returncode == 0 and program.wait(12) == 0 and "it is gone")
        tried("nothing stays behind", lambda: not ipc.path().exists() and not ipc.running())
    finally:
        for p in (program, window):
            if p.poll() is None:
                p.terminate()
                p.wait(10)
        log.close()
        text = (home / "terp.log").read_text().strip()
        if text:
            print("--- what it printed\n" + text[-3000:])
        errors = [l for l in (home / "cache" / "terppilot.log").read_text().splitlines() if " E " in l] if (home / "cache" / "terppilot.log").exists() else []
        if errors:
            print("--- errors in its log\n" + "\n".join(errors[:20]))
    print("all good" if not bad else f"{bad} went wrong", flush=True)
    return 1 if bad else 0


def press(combo: str) -> bool:
    """The user's key, from outside of the program."""
    from terp import hands
    from terp.desktops import compositor
    h = hands.pick(compositor().name)
    h.key(combo)
    time.sleep(.3)
    h.close()
    return True


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--inside"]:
        sys.exit(inside(Path(a[1])))
    kind = a[0] if a else "x11"
    to = Path(a[1] if len(a) > 1 else tempfile.gettempdir() + f"/terp-app-{kind}").resolve()
    to.mkdir(parents=True, exist_ok=True)
    sys.exit(subprocess.run(["bash", str(HERE.parent / "desks" / f"{kind}.sh"), *(["openbox", "--"] if kind == "x11" else []), sys.executable, str(HERE), "--inside", str(to)], timeout=300).returncode)
