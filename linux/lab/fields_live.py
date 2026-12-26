"""Twelve GTK fields in a private X11 session. Run python3 lab/fields_live.py.

A scripted planner gives one edit per reading. Check the text independently in
the practice app, undo it as one request, then interrupt a second run.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve()
TITLE = "Local address exercise"
LABELS = [f"Address {i}" for i in range(1, 13)]
VALUES = [f"Suite {i}" for i in range(101, 113)]


def practice(log):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk

    window = Gtk.Window(title=TITLE)
    window.connect("destroy", Gtk.main_quit)
    grid = Gtk.Grid(column_spacing=8, row_spacing=3)
    window.add(grid)
    inputs = []

    def record(*_):
        out = log.with_suffix(".part")
        out.write_text(json.dumps([entry.get_text() for entry in inputs]))
        out.replace(log)

    for i, name in enumerate(LABELS):
        entry = Gtk.Entry()
        entry.get_accessible().set_name(name)
        grid.attach(Gtk.Label(label=name), 0, i, 1, 1)
        grid.attach(entry, 1, i, 1, 1)
        inputs.append(entry)
        entry.connect("changed", record)
    record()
    window.show_all()
    Gtk.main()


def exercise(log):
    from fake import FakeBrain, FakeServices
    from terp.desktops import pick
    from terp.pilot import Pilot

    desk = pick()
    app = subprocess.Popen([sys.executable, "-B", str(HERE), "practice"], env=dict(os.environ, ACCESSIBILITY_ENABLED="1"))
    brain = FakeBrain(name="scripted")
    pilot = Pilot(desk, FakeServices(), lambda: brain, lambda web: brain, approve=lambda _: False)
    goal = "Fill all twelve empty fields with the supplied values"

    def plan(_):
        s = desk.current()
        assert s and TITLE in s.title
        boxes = {r.label: r for r in s.rows if r.kind == "field"}
        i = len(brain.asked) - 1
        if i == 12:
            return dict(do="done", expect=[dict(id=boxes[LABELS[-1]].id, value=VALUES[-1])])
        return [dict(do="set", id=boxes[LABELS[i]].id, value=VALUES[i]), dict(do="look")]

    def stop(text):
        pilot.halt()
        return plan(text)

    def verify(result, status, written):
        got = json.loads(log.read_text())
        print(type(desk.current()).__name__, result.status, result.say, "calls", len(brain.asked), "filled", sum(map(bool, got)), flush=True)
        if result.status == "error" and pilot.wrong:
            raise pilot.wrong
        assert result.status == status and got == VALUES[:written] + [""] * (12 - written), got

    try:
        end = time.monotonic() + 12
        while time.monotonic() < end:
            s = desk.current()
            if s and TITLE in s.title:
                s.read()
                if sum(r.kind == "field" for r in s.rows) == 12:
                    break
            time.sleep(.05)
        else:
            raise AssertionError("The practice form was not accessible")
        brain.answers = [plan] * 13
        verify(pilot.run(goal), "done", 12)
        assert len(brain.asked) == 13
        verify(pilot.undo(), "done", 0)
        brain.asked.clear()
        brain.answers = [plan] * 8 + [stop]
        verify(pilot.run(goal), "stopped", 8)
        assert len(brain.asked) == 9
    finally:
        pilot.halt()
        app.terminate()
        app.wait(5)


if __name__ == "__main__":
    sys.path[:0] = [str(HERE.parent.parent), str(HERE.parent.parent / "tests")]
    if not sys.argv[1:]:
        subprocess.run([str(HERE.parent / "desks/x11.sh"), "openbox", "--", sys.executable, "-B", str(HERE), "test"],
                       env=dict(os.environ, LONG="90"), check=True, timeout=110)
    elif not os.environ.get("HOLD") or Path(os.environ["HOLD"]) / "run" != Path(os.environ["XDG_RUNTIME_DIR"]):
        sys.exit("Run in lab/desks/x11.sh")
    elif sys.argv[1] in ("practice", "test"):
        (practice if sys.argv[1] == "practice" else exercise)(Path(os.environ["HOLD"]) / "addresses.json")
