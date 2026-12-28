"""The pilot in real windows, with a brain that reads its answers from a list: python lab/pilot_live.py [checklist|captions|gtk3|gtk4|qt|followup]

It gets a screen of its own (lab/desks/x11.sh). Nothing of the user's own is touched, and no model is asked.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parent.parent), str(HERE.parent.parent / "tests")]
bad = 0


def followup() -> int:
    """Open a private GTK app by name. A different window must never inherit the close."""
    root = Path(os.environ.get("HOLD", ""))
    if (not root.is_absolute() or root / "run" != Path(os.environ.get("XDG_RUNTIME_DIR", ""))
            or root / "home/data" != Path(os.environ.get("XDG_DATA_HOME", "")) or not __debug__):
        sys.exit("Run python3 lab/pilot_live.py followup in the private lab desktop, with assertions enabled")
    os.environ.update(HOME=str(root / "home"), ACCESSIBILITY_ENABLED="1", TERPPILOT_APPS_ONLY="1",
                      XDG_DATA_DIRS=str(root / "home/data"), GSETTINGS_SCHEMA_DIR="/usr/share/glib-2.0/schemas")
    os.environ.pop("AT_SPI_BUS_ADDRESS", None)
    os.environ.pop("NO_AT_BRIDGE", None)
    from fake import FakeServices
    from terp.desktops import pick
    from terp.pilot import Pilot

    entry = root / "home/data/applications/practice-gtk3.desktop"
    entry.parent.mkdir(parents=True, exist_ok=True)
    # The launcher index stays private. The GTK child needs the system icon and image loaders.
    argv = ["/usr/bin/env", "XDG_DATA_DIRS=/usr/share", sys.executable, "-B",
            str(HERE.with_name("practice_gtk3.py")), str(root / "order.json")]
    entry.write_text("[Desktop Entry]\nType=Application\nName=Practice Player\nStartupWMClass=practice-gtk3\n"
                     "Exec=" + " ".join(json.dumps(a) for a in argv) + "\n")
    desk = pick()
    app = desk.apps.find("Practice Player", loose=False)
    assert desk.name == "x11" and app and app.path == str(entry) and app.exec == argv, (
        desk.name, desk.apps.names(), (app.path, app.exec) if app else None, str(entry), argv)

    class CloseOnly(FakeServices):
        def serve(self, step, screen):
            super().serve(step, screen)
            assert step == {"do": "pc", "act": "close"}
            assert screen.key == target.key == desk.current().key and screen.pid == target.pid
            screen.window("close")  # real polite window close, no power or other system services
            return ""

    def unexpected(*_):
        raise AssertionError("The app follow-up reached a planner or an unexpected approval")

    services = CloseOnly()
    events = []
    pilot = Pilot(desk, services, unexpected, unexpected, approve=unexpected, emit=lambda what, **more: events.append((what, more)))
    other = subprocess.Popen([sys.executable, "-B", str(HERE.with_name("fields_live.py")), "practice"])
    try:
        end = time.monotonic() + 12
        while not (behind := next((w for w in desk.stack() if w.pid == other.pid and w.current), None)):
            assert other.poll() is None and time.monotonic() < end, "The second GTK window did not appear"
            time.sleep(.05)

        # The continuation of a paused Type may itself sound like a window
        # command. Verify the real entry contents outside the accessibility tree.
        log = root / "addresses.json"
        end = time.monotonic() + 8
        while True:
            entry_screen = desk.current()
            if entry_screen and entry_screen.pid == other.pid:
                entry_screen.read()
                if entry_screen.focused() and entry_screen.focused().holds_text and log.exists():
                    break
            assert other.poll() is None and time.monotonic() < end, "The practice entry was not ready"
            time.sleep(.05)
        original = pilot.typing_target()
        assert original and original[0] == other.pid
        sentence = "Close the window after work"
        typed = pilot.run("Write " + sentence, typing=(original, "Write", sentence))
        assert typed.status == "done" and not services.did, (typed, pilot.wrong, events[-6:])
        end = time.monotonic() + 3
        wanted = [sentence] + [""] * 11
        while json.loads(log.read_text()) != wanted:
            assert other.poll() is None and time.monotonic() < end, log.read_text()
            time.sleep(.04)
        print("ok  a command-shaped continuation reached only the first GTK entry as text", flush=True)

        opened = pilot.run("Open Practice Player")
        assert opened.status == "done" and pilot._last_open, (opened, pilot.wrong, events[-6:])
        target = desk.current()
        assert target.app == app.name and target.pid > 0 and target.pid != other.pid and target.key > 0
        target.read()
        assert target.tied and any("Gift wrap" in r.name for r in target.rows)
        player = next(w for w in desk.stack() if w.pid == target.pid and w.current)
        assert player.handle and player.handle != behind.handle

        desk.front(desk.same(behind))
        assert desk.current().pid == other.pid
        stale = pilot.run("and shut it down")
        assert stale.status == "ask" and not services.did and desk.same(player) and desk.same(behind).current, stale
        print("ok  switching windows asks which app and leaves both open", flush=True)

        desk.front(desk.same(player))
        refused = pilot.run("Type in Close the window", typing=(original, "Type in", "Close the window"))
        assert refused.status == "ask" and not services.did and desk.same(player).current, (refused, pilot.wrong)
        assert other.poll() is None and json.loads(log.read_text()) == wanted
        print("ok  changing windows after Type leaves both GTK windows and the text intact", flush=True)
        desk.front(desk.same(behind))
        # A partial transcript while a question is pending must not act.
        assert pilot.run("Open Practice Player", quick=True, direct=False) is None
        assert desk.same(behind).current and not services.did
        # The final command can resolve the question. With no question
        # pending, a subsequent quick launch must still work on its own.
        final = pilot.run("Open Practice Player")
        assert final and final.status == "done" and desk.same(player).current, (final, pilot.wrong)
        desk.front(desk.same(behind))
        again = pilot.run("Open Practice Player", quick=True, direct=False)
        assert again and again.status == "done" and desk.same(player).current, (again, pilot.wrong)
        closed = pilot.run("and shut it down")
        assert closed.status == "done" and services.did == [{"do": "pc", "act": "close"}], (closed, pilot.wrong)
        assert not desk.same(player) and desk.same(behind) and other.poll() is None
        print("ok  the follow-up closes only the reopened GTK window", flush=True)
        return 0
    finally:
        pilot.halt()
        other.terminate()
        other.wait(5)


def checklist(child=False) -> int:
    """A dozen real GTK boxes on the isolated X11 desktop, with an early false finish."""
    root = Path(os.environ.get("HOLD", ""))
    if not (root.is_absolute() and root / "run" == Path(os.environ.get("XDG_RUNTIME_DIR", "")) and __debug__):
        sys.exit("Run python3 lab/pilot_live.py checklist on the private lab desktop")
    state = root / "checks"
    sample, reading = root / "sample-box", root / "box-state"
    os.environ["ACCESSIBILITY_ENABLED"] = "1"
    os.environ.pop("NO_AT_BRIDGE", None)
    if child:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import GLib, Gtk
        window = Gtk.Window(title="Practice checklist")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        window.add(box)

        def record(button):
            with state.open("a") as log:
                print(button.get_label(), button.get_active(), file=log)

        for i in range(1, 13):
            button = Gtk.CheckButton(label=f"Item {i}")
            button.connect("toggled", record)
            box.add(button)
        first = box.get_children()[0]

        def inspect():
            if sample.exists():
                # Arm once, after the twelve successful toggles. Never restore
                # either bit when sampling the effects of a later action.
                if not reading.exists():
                    first.set_inconsistent(True)
                    first.grab_focus()
                reading.write_text(json.dumps([first.get_active(), first.get_inconsistent(),
                                               first.get_sensitive(), first.has_focus()]))
                sample.unlink()  # acknowledge only after GTK has written both bits
            return True
        GLib.timeout_add(50, inspect)
        window.show_all()
        Gtk.main()
        return 0

    from fake import FakeBrain, FakeServices
    from terp import gate, reflex
    from terp.desktops import pick
    from terp.pilot import Pilot
    desk = pick()
    brain = FakeBrain(name="scripted")
    app = subprocess.Popen([sys.executable, "-B", str(HERE), "--checklist-window"])
    pilot = Pilot(desk, FakeServices(), lambda: brain, lambda web: brain, gate=gate, reflex=reflex, approve=lambda q: False)
    try:
        end = time.monotonic() + 12
        while time.monotonic() < end:
            s = desk.current()
            if s and s.pid == app.pid and s.title == "Practice checklist":
                s.read()
                ids = {r.label: r.id for r in s.rows if r.kind == "checkbox"}
                if len(ids) == 12:
                    break
            time.sleep(.1)
        else:
            raise AssertionError("GTK did not expose twelve boxes")
        brain.answers[:] = [[{"do": "click", "id": ids[f"Item {i}"]}, {"do": "look"}] for i in range(1, 13)]
        brain.answers.insert(3, {"do": "done", "expect": [{"id": ids["Item 3"], "value": "on"}]})
        result = pilot.run("Check all 12 items on this checklist.")
        clicks = state.read_text().splitlines() if state.exists() else []
        print(desk.name, type(s).__name__, len(brain.asked), "calls", result.status, result.say, clicks)
        assert result.status == "done" and len(brain.asked) == 13
        assert clicks == [f"Item {i} True" for i in range(1, 13)]
        s.read()
        assert {r.id for r in s.rows if r.kind == "checkbox" and r.selected} == set(ids.values())

        def unchanged():
            # A mixed glyph can hide a toggle. Check the widget on GTK's main
            # loop, and the event log too, so a second toggle cannot hide it.
            sample.touch()
            end = time.monotonic() + 3
            while sample.exists():
                assert app.poll() is None and time.monotonic() < end, "GTK did not report the checkbox state"
                time.sleep(.02)
            assert json.loads(reading.read_text()) == [True, True, True, True], reading.read_text()
            assert state.read_text().splitlines() == clicks
            assert desk.current().pid == app.pid
            s.read()
            at = s.focused()
            assert at and at.id == ids["Item 1"] and at.kind == "checkbox" and at.selected is None, at

        unchanged()
        brain.asked.clear()
        result = pilot.run("Check all 12 items on this checklist.")
        assert result.status == "ask" and not brain.asked, result
        unchanged()
        result = pilot.run("Press space")
        assert result.status == "unproven" and not brain.asked, result
        unchanged()
        for step in ({"do": "key", "keys": "SpaceBar"}, {"do": "hold", "keys": "space"},
                     {"do": "click", "id": ids["Item 1"]}):
            brain.asked.clear()
            brain.answers[:] = [[step, {"do": "answer", "say": "Changed."}]]
            result = pilot.run("Click Item 1\n(Corrected by the user: No, Item 1?)", final_correction=True)
            assert result.status == "unproven" and len(brain.asked) == 1, (step, result)
            unchanged()
        print("ok  mixed GTK checkbox stayed active and inconsistent through shortcuts and planner fallback", flush=True)
        return 0
    finally:
        pilot.halt()
        app.terminate()
        app.wait(5)


def captions(child=False, long_draft=False) -> int:
    """Compare a scripted planner's claims with both GTK changes and accessible text."""
    root = Path(os.environ.get("HOLD", ""))
    if not (root.is_absolute() and root / "run" == Path(os.environ.get("XDG_RUNTIME_DIR", "")) and __debug__):
        sys.exit("Run python3 lab/pilot_live.py captions on the private lab desktop")
    os.environ["ACCESSIBILITY_ENABLED"] = "1"
    os.environ.pop("NO_AT_BRIDGE", None)
    title = "Practice captions"
    def fields(extended):
        names = [f"Caption {i + 1}" for i in range(13 if extended else 3)]
        return names, ["draft" * 302 if extended and i == 8 else "Draft" for i in range(len(names))]

    if child:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
        window = Gtk.Window(title=title)
        grid = Gtk.Grid(column_spacing=8, row_spacing=4)
        window.add(grid)

        def record(entry, index):
            with (root / f"captions-{os.getpid()}").open("a") as log:
                print(json.dumps([index, entry.get_text()]), file=log)

        names, original = fields(long_draft)
        for i, name in enumerate(names):
            entry = Gtk.Entry()
            entry.set_text(original[i])
            entry.get_accessible().set_name(name)
            entry.connect("changed", record, i)
            grid.attach(Gtk.Label(label=name), 0, i, 1, 1)
            grid.attach(entry, 1, i, 1, 1)
        window.show_all()
        Gtk.main()
        return 0

    from fake import FakeBrain, FakeServices
    from terp.desktops import pick
    from terp.pilot import Pilot
    desk = pick()
    assert desk.name == "x11"
    for case in ("repeat", "typed replay", "other field", "other text", "mixed counts",
                 "subset", "complete", "already correct", "switch early", "long draft"):
        brain = FakeBrain(name="scripted")
        long_draft = case == "long draft"
        names, original = fields(long_draft)
        approvals = []
        pilot = Pilot(desk, FakeServices(), lambda: brain, lambda web: brain, approve=lambda q: approvals.append(q) or long_draft)
        app = subprocess.Popen([sys.executable, "-B", str(HERE), "--captions-window", *(["long"] if long_draft else [])])
        try:
            end = time.monotonic() + 12
            while time.monotonic() < end and app.poll() is None:
                s = desk.current()
                if s and s.pid == app.pid and s.title == title:
                    s.read()
                    boxes = {r.label: r for r in s.rows if r.kind == "field"}
                    if boxes.keys() == set(names) and s.focused() and s.focused().id == boxes[names[0]].id:
                        break
                time.sleep(.05)
            else:
                raise AssertionError("GTK did not expose the captions with the first focused")
            ids = [boxes[name].id for name in names]
            first, second, third = ids[:3]
            assert [s.field_text(boxes[name]) for name in names] == original
            expected = list(original)
            goal = "Append Intro to Caption 1 once."
            intro = dict(do="set", id=first, value="Intro", add=True)
            done = dict(do="done", expect=[{"changed": first}], say="I added Intro once.")
            expected[0] = "Draft Intro"
            if long_draft:
                # Cross the old seven-turn cutoff before asking to replace a long draft.
                # The unrequested thirteenth field must survive both the edits and Undo.
                values = ["Blue", 15, "Red"] + [f"Line {i}" for i in range(4, 13)]
                expected[:12] = list(map(str, values))
                goal = "Update fields: " + "; ".join(f"{n} = {v}" for n, v in zip(names, values))
                brain.answers = [[dict(do="set", id=i, value=v), dict(do="look")] for i, v in zip(ids, values)]
                brain.answers.append(dict(do="done", expect=[dict(id=ids[11], value=expected[11])]))
            elif case == "mixed counts":
                goal = "Append Intro once to Caption 1 and append Intro twice to Caption 2."
                expected[1] = "Draft Intro Intro"
                other = dict(intro, id=second)
                brain.answers = [[intro, other, dict(other), dict(do="done", expect=[dict(id=second, value=expected[1])])]]
            elif case in ("repeat", "other field"):
                if case == "other field":
                    goal = "Append Intro to Caption 1 and Caption 2 once."
                    expected[1] = "Draft Intro"
                    done = dict(do="done", expect=[dict(id=i, value="Draft Intro") for i in (first, second)])
                brain.answers = [[intro, dict(intro, id=first if case == "repeat" else second), done]]
            elif case in ("typed replay", "other text"):
                text = " Intro"
                if case == "typed replay":
                    goal = "Append Intro once to Caption 1, please."
                if case == "other text":
                    goal, text = "Append Intro and Outro to Caption 1 once.", " Outro"
                    expected[0] += text
                    done = dict(do="done", expect=[dict(id=first, value=expected[0])])
                brain.answers = [[intro, dict(do="key", keys="end"), dict(do="look")], [dict(do="type", text=text), done]]
            else:
                goal = "Update fields: Caption 1 = Blue; Caption 2 = Green; Caption 3 = Red"
                expected = ["Blue", "Draft" if case in ("subset", "switch early") else "Green", "Red"]
                if case == "already correct":
                    goal = "Update fields: Caption 1 = Blue; Caption 2 = Green; Caption 3 = Draft"
                    expected[2] = "Draft"
                writes = [dict(do="set", id=i, value=v) for i, v in zip((first, second, third), expected) if v != "Draft"]
                finish = dict(do="done", expect=[dict(id=third, value=expected[2])], say="All updated and sent.")
                if case == "switch early":
                    finish = dict(do="window", window=2, say="All updated and sent.")
                brain.answers = [[*writes, finish]]
            result = pilot.run(goal)
            assert desk.current().pid == app.pid
            s.read()
            actual = [s.field_text(next(r for r in s.rows if r.id == i)) for i in ids]
            changes = [json.loads(line) for line in (root / f"captions-{app.pid}").read_text().splitlines()]
            shown = list(original)
            for i, value in changes:
                shown[i] = value
            print(case, result.status, result.say, actual, changes, flush=True)
            assert actual == shown == expected and "sent" not in result.say.lower()
            if case in ("repeat", "typed replay"):
                assert result.status == "unproven" and changes == [[0, "Draft Intro"]]
                assert len(brain.asked) == (2 if case == "typed replay" else 1)
            else:
                assert result.status == ("unproven" if case in ("subset", "switch early") else "done")
            if long_draft:
                assert len(approvals) == 1 and len(brain.asked) == 13
                assert changes == [[i, value] for i, value in enumerate(expected[:12])]
                assert pilot.undo().status == "done"
                s.read()
                assert [s.field_text(next(r for r in s.rows if r.id == i)) for i in ids] == original
                print("Undo restored all 12 edits, including the 1510-character draft", flush=True)
        finally:
            pilot.halt()
            app.terminate()
            app.wait(5)
    return 0


def inside(kind: str) -> int:
    from fake import FakeBrain, FakeServices, lines
    from terp.desktops import pick
    from terp.pilot import Pilot

    state = Path(tempfile.mkdtemp()) / "state.json"
    desk = pick()                       # before the app: it switches on what apps tell about themselves
    app = subprocess.Popen([sys.executable, str(HERE.parent / f"practice_{kind}.py"), str(state)], env=dict(os.environ, ACCESSIBILITY_ENABLED="1", QT_LINUX_ACCESSIBILITY_ALWAYS_ON="1"), stderr=subprocess.DEVNULL)      # as install.sh sets it
    services, asked, events, says = FakeServices(), [], [], [True]
    brain = FakeBrain(name="scripted")

    def approve(q):
        asked.append(q)
        a = says[0]
        return a() if callable(a) else a
    pilot = Pilot(desk, services, lambda: brain, lambda web: brain, approve=approve, emit=lambda what, **more: events.append((what, more)))
    services.keep = pilot.keep
    seen = lambda: json.loads(state.read_text())

    def until(f, seconds=1.5):
        end = time.monotonic() + seconds
        while True:
            try:
                if f():
                    return True
            except (OSError, ValueError, KeyError):
                pass
            if time.monotonic() > end:
                return False
            time.sleep(.03)

    def at(name):
        """The number that a control has now, as the brain would read it from the list."""
        s = desk.current()
        r = next((r for r in s.rows if name.lower() in r.name.lower() and r.kind not in ("text", "menu")), None)
        if r is None:
            raise LookupError(f"no {name!r} in " + ", ".join(f"{r.id} {r.kind} {r.name!r}" for r in s.rows)[:900])
        return r.id

    def go(what, goal, *answers, want=lambda o: True, status=None, by=0, pause=0.0, none=False, **how):
        global bad
        brain.answers[:] = answers
        brain.by, brain.pause = by, pause
        brain.asked.clear(), asked.clear(), events.clear()
        t = time.perf_counter()
        try:
            o = pilot.run(goal, **how)
        except Exception as e:
            o = e
        ms = (time.perf_counter() - t) * 1000
        if getattr(o, "status", "") == "error" and pilot.wrong:
            print("       ", "".join(traceback.format_exception(pilot.wrong))[-500:])
        fine = o is None if none else o is not None and not isinstance(o, Exception) and getattr(o, "status", None) != "error" and (status is None or getattr(o, "status", None) == status) and until(lambda: want(o))
        bad += not fine
        print(f"{'ok  ' if fine else 'BAD '} {ms:7.0f} ms  {what}: " + (f"{o.status} | {o.say[:110]!r} | {'; '.join(o.steps)[:140]}" if hasattr(o, "status") else repr(o)), flush=True)
        if not fine:
            print("        state", {k: v for k, v in seen().items() if k not in ("password", "notes")}, "\n        asked", asked, "\n        events", [e[0] for e in events][-12:], "\n        last question", repr("".join(brain.asked[-1:])[-300:]), flush=True)
        return o

    try:
        if not until(state.exists, 15) or not until(lambda: desk.current() is not None and len(desk.current().rows or (desk.current().read(), desk.current().rows)[1]) > 8, 15):
            print("BAD  the practice window did not come")
            return 1
        print("session:", desk.name, getattr(desk.hands, "name", None), type(desk.current()).__name__, [w.title for w in desk.windows()], flush=True)
        done = {"do": "done", "say": "Done."}
        ends = lambda *checks: {"do": "done", "say": "Done.", "expect": list(checks)}

        go("fill a field", "write Ada in the name field", lambda t: lines({"do": "set", "id": at("name"), "value": "Ada Lovelace"}, ends({"id": at("name"), "value": "Ada Lovelace"})), status="done", want=lambda o: seen()["name"] == "Ada Lovelace")
        go("take it back", "undo that", want=lambda o: seen()["name"] == "" and not brain.asked, quick=True)
        go("several steps in one answer", "fill the form", lambda t: lines(
            {"do": "set", "id": at("name"), "value": "Grace"}, {"do": "set", "id": at("country"), "value": "Spain"}, {"do": "click", "id": at("gift wrap")}, ends({"id": at("country"), "value": "Spain"}, {"id": at("gift wrap"), "selected": True})),
            status="done", want=lambda o: (seen()["name"], seen()["country"], seen()["gift"]) == ("Grace", "Spain", True))
        go("all of it back with one undo", "undo", want=lambda o: (seen()["name"], seen()["country"], seen()["gift"]) == ("", "Germany", False), quick=True)
        letter = "Dear all,\nthe lamp has come. It is blue, and it says “hello”.\n" + "It works very well. " * 12 + "\nYours, Ada"
        go("a long text, poured", "write a letter in the notes", lambda t: lines({"do": "set", "id": at("notes"), "value": letter}, ends({"shows": "Yours, Ada"})), by=12, pause=.02, status="done", want=lambda o: seen()["notes"].strip() == letter)
        if kind == "gtk4":              # it tells its menus only while they are open, so "save" is for the brain
            go("a menu, short", "save", quick=True, none=True)
        else:
            go("a menu, short", "save", quick=True, want=lambda o: "menu Save" in seen()["log"])
        go("a menu by its path", "export as plain text", lambda t: lines({"do": "menu", "path": ["File", "Export As", "Plain Text…"]}, done), done, done, status="unproven", want=lambda o: any("Plain Text" in x or x == "menu text" for x in seen()["log"]))
        go("click by its name, short", "click gift wrap", quick=True, want=lambda o: seen()["gift"] and not brain.asked)
        go("another tab, short", "click stock", quick=True, want=lambda o: seen()["tab"] == 1)
        go("scroll, short", "scroll down", quick=True, want=lambda o: seen()["scroll"] > 0)
        go("and back", "click order", quick=True, want=lambda o: seen()["tab"] == 0)

        says[0] = False
        go("a no stops it", "place the order", lambda t: lines({"do": "click", "id": at("place order")}, done), status="declined", want=lambda o: len(asked) == 1 and "order" not in seen()["log"])
        says[0] = True
        go("a yes does it", "place the order", lambda t: lines({"do": "click", "id": at("place order")}, ends({"shows": "Ordered for"})), status="done", want=lambda o: len(asked) == 1 and "order" in seen()["log"])

        def changed():
            subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(HERE.parent.parent)!r}); from terp.desktops import pick; s = pick().current(); s.read(); s.set(next(r for r in s.rows if 'name' in r.name.lower() and r.kind != 'text'), 'Somebody else')"], timeout=20, check=True)
            return True
        says[0], n = changed, seen()["log"].count("order")
        go("the window changed while it asked", "place the order", lambda t: lines({"do": "click", "id": at("place order")}, done), want=lambda o: o.status != "done" and seen()["name"] == "Somebody else" and seen()["log"].count("order") == n)

        says[0] = True
        go("a greyed button", "click refund", lambda t: lines({"do": "click", "id": at("refund")}, done), {"do": "fail", "say": "Refund is greyed out."}, status="fail", want=lambda o: len(brain.asked) == 2)
        go("done without proof", "place the order", {"do": "done", "say": "Ordered.", "expect": [{"shows": "Ordered for the queen"}]}, {"do": "done", "say": "Ordered.", "expect": [{"shows": "Ordered for the queen"}]}, {"do": "fail", "say": "I could not see it."}, want=lambda o: o.status != "done")
        go("a question to answer", "what does the window say?", lambda t: {"do": "answer", "say": "It says Ordered." if "Ordered for" in t else "?"}, status="answer", want=lambda o: "Ordered" in o.say)
        go("the password is not in what the brain reads", "fill it in", {"do": "fail", "say": "x"}, want=lambda o: "hunter2" not in "".join(brain.asked) and "Practice" in brain.asked[0])

        go("numbers over the controls", "show numbers", quick=True, want=lambda o: pilot.chooses("twenty one") and not pilot.chooses("two") and any(e[0] == "numbers" and e[1].get("frames") for e in events))
        gift, n = seen()["gift"], next((i for i, r in enumerate(pilot._choice[0], 1) if r.label == "Gift wrap"), 0) if pilot._choice else 0
        go("the number of one of them", str(n), want=lambda o: seen()["gift"] != gift and not brain.asked)
        go("one of two with the same letters", "click express", quick=True, want=lambda o: seen()["way"] == "Express")
        go("an option by its name, short", "click standard", quick=True, want=lambda o: seen()["way"] == "Standard")
        says[0] = True
        go("a dialog that comes up", "delete all orders", lambda t: lines({"do": "click", "id": at("delete all")}, {"do": "look"}),
           lambda t: lines({"do": "click", "id": at("cancel")}, done), done, done, want=lambda o: "Delete all orders?" in brain.asked[1] and "kept" in seen()["log"] and len(asked) == 1)
        go("a box by its name, typed", "write lamp in the name field", lambda t: lines({"do": "click", "id": at("name")}, {"do": "key", "keys": "ctrl+a"}, {"do": "type", "text": "Käse & Äpfel"}, ends({"shows": "Käse & Äpfel"})), status="done", want=lambda o: seen()["name"] == "Käse & Äpfel")
        go("the other tab", "click stock", quick=True)
        go("scrolling on and on", "keep scrolling down", quick=True, want=lambda o: pilot.rolling)
        time.sleep(1)
        go("until told to stop", "stop scrolling", quick=True, want=lambda o: not pilot.rolling)
        time.sleep(.3)                  # the window may still draw the last bit
        rolled = seen()["scroll"]
        time.sleep(.6)
        note(rolled > 0 and seen()["scroll"] == rolled, "it rolled, and stands still", rolled)
        go("back to the form", "click order", quick=True)
        was = desk.current().frame
        try:
            pilot.arm(), pilot._arrange([("", "left half")])
            f = until(lambda: desk.windows()[0].frame.x < 20 and 700 < desk.windows()[0].frame.w < 860) and desk.windows()[0].frame
            note(f, "the window on the left half", f)
            o = pilot.undo()
            note(until(lambda: abs(desk.windows()[0].frame.w - was.w) < 20), "and back again", (o.say, was, desk.windows()[0].frame))
        except Exception as e:
            note(False, "the window on the left half", repr(e))

        import threading
        threading.Timer(.4, pilot.halt).start()
        go("stop, in the middle of an answer", "write something long", lambda t: lines({"do": "set", "id": at("notes"), "value": "word " * 400}, done), by=10, pause=.05, status="stopped")
        gift = seen()["gift"]
        go("and it works again afterwards", "click gift wrap", quick=True, want=lambda o: seen()["gift"] != gift)

        go("watch each occurrence without a planner", "Tell me every time this window says Ordered for Tom",
           status="done", want=lambda o: not brain.asked and any(e[0] == "watch" for e in events))
        repeat = next((m["watch"] for e, m in events if e == "watch"), None)
        go("wait for something", "tell me when it says Ordered for Tom", lambda t: lines({"do": "watch", "shows": "Ordered for Tom"}, done), status="done", want=lambda o: any(e[0] == "watch" for e in events))
        w = next((m["watch"] for e, m in events if e == "watch"), None)
        first = w and w.look()
        go("meanwhile it happens", "order it for Tom", lambda t: lines({"do": "set", "id": at("name"), "value": "Tom"}, {"do": "click", "id": at("place order")}, ends({"shows": "Ordered for Tom"})), status="done")
        looks = [w.look()[0] for _ in range(3)] if w else []
        note(first == ("nothing", "") and "happened" in looks, "the watch sees it", (first, looks))

        if repeat:
            def poll():
                return [repeat.look()[0] for _ in range(3)]
            first_alert = poll()
            note(first_alert.count("happened") == 1, "one alert while the words stay up", first_alert)
            for name in ("Ada", "Tom"):
                go("new state", "order it for " + name, lambda t: lines(
                   {"do": "set", "id": at("name"), "value": name}, {"do": "click", "id": at("place order")},
                   ends({"shows": "Ordered for " + name})), status="done")
                alerts = poll()
                note(alerts.count("happened") == int(name == "Tom"), "only a new occurrence counts", alerts)

        services.closed_to |= {desk.current().app.lower()}
        go("a closed window is not read", "what is in here?", {"do": "fail", "say": "x"}, want=lambda o: not any("Ordered" in a or "Gift wrap" in a for a in brain.asked))
        gift = seen()["gift"]
        go("nor clicked", "click gift wrap", {"do": "click", "id": 1}, {"do": "fail", "say": "x"}, want=lambda o: o.status != "done" and seen()["gift"] == gift)
        services.closed_to.clear()

        slow = []
        for _ in range(6):
            t = time.perf_counter()
            pilot.run("click gift wrap", quick=True)
            slow.append((time.perf_counter() - t) * 1000)
        busy = os.getloadavg()[0] / (os.cpu_count() or 1)
        note(sorted(slow)[2] < 200 or busy > 1.5, "a short click, under 200 ms on a PC that is not busy", ([round(x) for x in slow], f"load {busy:.1f} for each core"))
    finally:
        pilot.halt()
        app.terminate()
        app.wait(5)
    print("all good" if not bad else f"{bad} went wrong", flush=True)
    return 1 if bad else 0


def note(ok, what, got):
    global bad
    bad += not ok
    print(f"{'ok  ' if ok else 'BAD '}             {what}: {got}", flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--checklist-window"]:
        sys.exit(checklist(child=True))
    if a[:1] == ["--captions-window"]:
        sys.exit(captions(child=True, long_draft=a[1:] == ["long"]))
    if a[:1] == ["--inside"]:
        if a[1] == "checklist":
            code = checklist()
        elif a[1] == "captions":
            code = captions()
        else:
            code = followup() if a[1] == "followup" else inside(a[1])
        sys.stdout.flush()
        os._exit(code)
    sys.exit(subprocess.run(["bash", str(HERE.parent / "desks" / "x11.sh"), "openbox", "--", sys.executable, str(HERE), "--inside", a[0] if a else "gtk3"], timeout=200).returncode)
