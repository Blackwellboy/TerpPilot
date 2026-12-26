"""A turn-taking GTK board in an isolated X11 session. Run with python3 lab/chess_live.py.

The planner follows a fixed chess line and tries to finish early. The ordinary
pilot reads real controls and delivers the actual presses. No network or account.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve()
TITLE = "Local chess exercise"
# The board follows a fixed line. This tests the pilot, not playing strength.
LINE = ("e2e4 e7e5 g1f3 d7d6 d2d4 c8g4 d4e5 g4f3 d1f3 d6e5 f1c4 g8f6 f3b3 d8e7 b1c3 c7c6 c1g5 b7b5 "
        "c3b5 c6b5 c4b5 b8d7 e1c1 a8d8 d1d7 d8d7 h1d1 e7e6 b5d7 f6d7 b3b8 d7b8 d1d8").split()
PRESSES = [m[i:i + 2] for m in LINE[::2] for i in (0, 2)]


def board(log: Path, interrupt: bool):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk

    window = Gtk.Window(title=TITLE)
    window.connect("destroy", Gtk.main_quit)
    panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    window.add(panel)
    state, last, grid = Gtk.Label(label="Move 1: Your turn"), Gtk.Label(label="Ready"), Gtk.Grid()
    for widget in (state, last, grid):
        panel.add(widget)
    accepted, waiting = 0, False

    def answer():
        nonlocal waiting
        last.set_text("Black played " + LINE[accepted - 1])
        state.set_text(f"Move {accepted // 2 + 1}: Your turn")
        waiting = False
        return False

    def square(_, name):
        nonlocal accepted, waiting
        with log.open("a") as out:
            print(name, file=out)
        if waiting or accepted >= len(PRESSES) or name != PRESSES[accepted]:
            return
        accepted += 1
        if accepted == len(PRESSES):
            state.set_text("White won by checkmate")
        elif accepted % 2:
            last.set_text("Selected " + name)
        else:
            waiting = True
            state.set_text("Opponent is thinking")
            if interrupt and accepted == 6:
                log.with_suffix(".waiting").touch()
            else:
                GLib.timeout_add(1100, answer)

    for y, rank in enumerate("87654321"):
        for x, file in enumerate("abcdefgh"):
            name = file + rank
            button = Gtk.Button(label=name)
            button.connect("clicked", square, name)
            grid.attach(button, x, y, 1, 1)
    window.show_all()
    Gtk.main()


def play(interrupt: bool):
    from fake import FakeBrain, FakeServices
    from terp.desktops import pick
    from terp.pilot import Pilot

    log = Path(os.environ["HOLD"]) / "squares.txt"
    desk = pick()
    app = subprocess.Popen([sys.executable, "-B", str(HERE), "board", str(log), str(int(interrupt))],
                           env=dict(os.environ, ACCESSIBILITY_ENABLED="1"))
    calls, premature, finished = [], False, threading.Event()

    def plan(prompt):
        nonlocal premature
        s = desk.current()
        assert s and TITLE in s.title
        labels = [r.label for r in s.rows if r.kind == "text"]
        assert "Opponent is thinking" not in labels, labels
        if len(calls) == 6 and not premature:
            premature = True
            return dict(do="done", expect=[dict(changed=0)], say="Already finished.")
        name = PRESSES[len(calls)]
        row = next(r for r in s.rows if r.kind == "button" and r.label == name)
        calls.append(name)
        return [dict(do="click", id=row.id), dict(do="look")]

    brain = FakeBrain(*([plan] * (len(PRESSES) + 1)), name="scripted")
    pilot = Pilot(desk, FakeServices(), lambda: brain, lambda web: brain, approve=lambda _: False)
    def stop_after_reply_begins():
        while not finished.wait(.03):
            if log.with_suffix(".waiting").exists():
                if not finished.wait(.9):
                    pilot.halt()
                return
    started = time.monotonic()
    try:
        while time.monotonic() - started < 12:
            s = desk.current()
            if s and TITLE in s.title:
                s.read()
                if sum(r.kind == "button" for r in s.rows) >= 64:
                    break
            time.sleep(.05)
        else:
            raise AssertionError("The GTK board was not accessible")
        if interrupt:
            threading.Thread(target=stop_after_reply_begins, daemon=True).start()
        result = pilot.run("Play a game of chess until I say stop")
        actual = log.read_text().splitlines() if log.exists() else []
        print(type(s).__name__, result.status, result.say, "presses", len(actual), "calls", len(brain.asked),
              "seconds", round(time.monotonic() - started, 1), flush=True)
        if result.status == "error" and pilot.wrong:
            raise pilot.wrong
        if interrupt:
            assert result.status == "stopped" and actual == calls == PRESSES[:6] and len(brain.asked) == 6
        else:
            assert result.status == "done" and "checkmate" in result.say and premature
            assert actual == calls == PRESSES and len(brain.asked) == len(PRESSES) + 1
    finally:
        finished.set()
        pilot.halt()
        app.terminate()
        app.wait(5)


if __name__ == "__main__":
    sys.path[:0] = [str(HERE.parent.parent), str(HERE.parent.parent / "tests")]
    if not sys.argv[1:]:
        for mode in ("stop", "game"):
            subprocess.run([str(HERE.parent / "desks/x11.sh"), "openbox", "--", sys.executable, "-B", str(HERE), mode],
                           env=dict(os.environ, LONG="90"), check=True, timeout=110)
    elif not os.environ.get("HOLD") or Path(os.environ["HOLD"]) / "run" != Path(os.environ["XDG_RUNTIME_DIR"]):
        sys.exit("Run in lab/desks/x11.sh")
    elif sys.argv[1] == "board":
        board(Path(sys.argv[2]), bool(int(sys.argv[3])))
    elif sys.argv[1] in ("stop", "game"):
        play(sys.argv[1] == "stop")
