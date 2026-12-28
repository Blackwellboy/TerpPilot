"""Windows that tell nothing about themselves, worked by what is drawn in them: python lab/blind_live.py

Real picture, real text recognition, the real gate, real mouse and keys, on a screen of its own (Xvfb and openbox). No model is asked."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parent.parent), str(HERE.parent.parent / "tests")]
DISPLAY = os.environ.get("TERP_LAB_DISPLAY", ":250")


def inside() -> int:
    from fake import FakeBrain, FakeServices, lines
    from terp import gate, ui
    from terp.core import Rect
    from terp.desktops import pick
    from terp.eyes import Eyes
    from terp.pilot import Pilot
    home, desk, bad = Path(tempfile.mkdtemp()), pick(), 0
    eyes, asked, events, says = Eyes(desk), [], [], [True]
    eyes.warm()
    marks = ui.Ui({}) if "marks" in sys.argv else None            # with the real bar, pointer, outline and numbers over the window
    if marks:
        threading.Thread(target=marks.run, daemon=True).start()

    def tell(what, **more):
        events.append((what, more))
        if marks:
            if what == "touch":
                marks.touch(more["frame"], more.get("amber", False))
            elif what == "released":
                marks.release()
            elif what == "mark":
                marks.mark(more["frame"], more.get("text", ""))
            elif what == "unmark":
                marks.unmark()
            elif what == "numbers":
                marks.numbers(more["frames"])

    def approve(q):
        if marks:
            marks.ask(q, lambda yes: None)
        asked.append(q)
        time.sleep(.5)
        yes = says[0]() if callable(says[0]) else says[0]
        if marks:
            marks.show("working", goal="x")
        return yes
    brain, prints = FakeBrain(name="scripted"), []

    class Gate:
        """The real one. It keeps what a yes was bound to, to show what was different."""
        def __getattr__(self, name): return getattr(gate, name)

        def fingerprint(self, *a):
            prints.append(gate.fingerprint(*a))
            return prints[-1]
    pilot = Pilot(desk, FakeServices(), lambda: brain, lambda web: brain, gate=Gate(), sight=eyes.sight, approve=approve, emit=tell)

    def start(*more):
        state = home / f"{time.time_ns()}.json"
        p = subprocess.Popen([sys.executable, str(HERE.parent / "practice_tk.py"), str(state), *more])
        end = time.time() + 10
        while time.time() < end and not (state.exists() and any(w.pid == p.pid and w.current for w in desk.windows())):
            time.sleep(.05)
        time.sleep(.4)
        return p, lambda: json.loads(state.read_text())

    def go(goal, did, asks=None, status=None, yes=True, *answers, text=None):
        nonlocal bad
        before, says[0] = seen()["log"], yes
        asked.clear(), events.clear()
        brain.answers[:] = answers
        prints.clear()
        if marks:
            marks.show("working", goal=goal)
        t = time.monotonic()
        o = pilot.run(goal, quick=not answers)
        ms = 1000 * (time.monotonic() - t)
        time.sleep(.15)
        new = seen()["log"][len(before):]
        fine = new == did and (not asked if asks is None else len(asked) == 1 and asks in asked[0]) and (status is None or (o.status if o else None) == status) and (text is None or seen()["text"] == text)
        bad += not fine
        print(f"{'ok  ' if fine else 'BAD '} {ms:6.0f} ms  {goal!r}: did {new}, asked {asked}, {(o.status, o.say) if o else None}" + ("" if fine else f"\n     rows {[(r.id, r.kind, r.label) for r in pilot.screen.rows]}\n     {type(pilot.screen).__name__} {pilot.screen.app!r} {pilot.screen.title!r} {eyes.why!r} {desk.hidden()} wrong {pilot.wrong!r}"), flush=True)
        if not fine and len(prints) > 1 and prints[0] != prints[-1]:
            print("     bound to", prints[0], "\n     and then", prints[-1])
        return o
    p, seen = start()
    try:
        s = pilot._front()
        s.read()
        print("rows", [(r.kind, r.label) for r in s.rows], flush=True)
        go("click save", ["Save"])
        go("press the export button", ["Export"])
        go("click layers", ["Layers"])                                      # flat, without a box
        go("click price", [], status=None)                                  # it says "Price 20.00 EUR": not the same words
        go("click delete picture", ["Delete picture"], "Delete picture")
        go("click delete picture", [], "Delete picture", "declined", False)
        go("click send to ada", ["Send to Ada"], "Send to Ada")

        def meanwhile():
            desk.hands.key("f9")
            time.sleep(.3)
            return True
        go("click send to ada", [], "Send to Ada", "fail", meanwhile)       # the price is another one now, so the yes does not count
        o = go("show numbers", [], status="ask")
        frames = [m["frames"] for w, m in events if w == "numbers"][-1]
        n = next(i for i, f in enumerate(frames, 1) if f.holds(*next(r.frame.middle for r in pilot.screen.rows if r.label == "Bucket")))
        if marks:
            time.sleep(.5)
            (Path(os.environ.get("TERP_LAB_TO", str(home))) / "numbers.png").write_bytes(desk.picture()[0])
        go(str(n), ["Bucket"])
        pilot.run("show numbers", quick=True)
        n = next(i for i, f in enumerate(frames, 1) if f.holds(*next(r.frame.middle for r in pilot.screen.rows if r.label == "Delete picture")))
        go(str(n), ["Delete picture"], "Delete picture")
        go("where is export", [], status="done")
        go("click save", ["Save"])
        id_ = lambda name: next(r.id for r in pilot.screen.rows if r.label == name)
        go("step back in this picture of mine", ["Undo step"], None, "done", True, lines({"do": "click", "id": id_("Undo step")}, {"do": "done", "say": "Done.", "expect": [{"shows": "Done: Undo step"}]}))
        go("delete it", ["Delete picture"], "Delete picture", "done", True, lines({"do": "click", "id": id_("Delete picture")}, {"do": "done", "say": "Gone.", "expect": [{"shows": "Done: Delete picture"}]}))
        desk.hands.click(desk.current().frame.x + 200, desk.current().frame.y + 420)
        go("write hello in it", [], None, "done", True, lines({"do": "type", "text": "hello"}, {"do": "done", "say": "Written.", "expect": [{"shows": "hello"}]}), text="hello")
        (Path(os.environ.get("TERP_LAB_TO", str(home))) / "hello.png").write_bytes(desk.picture()[0])
        # Terp's own bar over a button: neither its words nor a click on it belong to this window
        if hasattr(desk.comp, "own_frames"):
            desk.own_frames = lambda at=desk.current().frame: [Rect(at.x + 40, at.y + 80, 260, 90)]
            go("click export", ["Export"])
            pilot._paintings.clear()
            go("click save", [])
            del desk.own_frames
            pilot._paintings.clear()
    finally:
        p.kill(), p.wait()
    time.sleep(.3)
    p, seen = start("sure")
    try:
        go("click ok", ["OK"], "lost for good")
        go("click ok", [], "lost for good", "declined", False)
        go("click back", ["Back"])
    finally:
        p.kill(), p.wait()
    print("all well" if not bad else f"{bad} went wrong", flush=True)
    return bad


def outside() -> int:
    run = tempfile.mkdtemp(prefix="terp-blind-")
    os.chmod(run, 0o700)
    env = dict({k: v for k, v in os.environ.items() if k not in ("WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS")}, DISPLAY=DISPLAY, XDG_RUNTIME_DIR=run, TERPPILOT_HOME=run, XDG_SESSION_TYPE="x11", GDK_BACKEND="x11", LANG="C.UTF-8")
    kids = []
    try:
        for line, wait in ((["Xvfb", DISPLAY, "-screen", "0", "1400x1000x24", "-nolisten", "tcp"], 1), (["openbox"], .5)):
            kids.append(subprocess.Popen(line, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
            time.sleep(wait)
        return subprocess.run(["dbus-run-session", "--", sys.executable, str(HERE), "--inside", *sys.argv[1:]], env=env, timeout=170).returncode
    finally:
        for p in kids[::-1]:
            p.terminate()
            p.wait(5)


if __name__ == "__main__":
    sys.exit(min(1, inside() if "--inside" in sys.argv else outside()))
