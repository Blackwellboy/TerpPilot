"""No real launches, activation, host catalog, executable or window lookups."""
from dataclasses import replace

import pytest
from test_edition import Desk
from fake import FakeBrain, FakeServices
from terp import apps as A
from terp.pilot import Pilot


@pytest.fixture
def launch(monkeypatch):
    monkeypatch.setattr(A, "desktops", lambda: [])
    monkeypatch.setattr(A, "_omarchy", lambda: False)
    monkeypatch.setattr(A, "_draws_pages", lambda argv: False)
    desk = Desk(("Calculator",))
    del desk.apps.start
    seen = []
    def spawn(argv, app, token=""):
        seen.append((app.id, argv))
        return app
    monkeypatch.setattr(A, "_spawn", spawn)
    monkeypatch.setattr(desk.apps, "_activate", lambda *args: pytest.fail("unexpected D-Bus"))
    return desk, desk.apps.get("org.gnome.Calculator"), seen


def change(desk, old, event):
    apps = desk.apps
    apps._all.clear()
    apps._found.clear()
    apps._programs.clear()
    if event != "removed":
        new = replace(old, **{
            "unchanged": {},
            "replacement": {"id": "org.example.Other"},
            "exec": {"exec": ["another"]},
            "hidden": {"hidden": True},
        }[event])
        apps._all[new.id.lower()] = new
        apps._programs[new.program] = [new]
    return ""


@pytest.mark.parametrize("event", ["removed", "replacement", "exec", "hidden", "unchanged"])
def test_launch_during_token(launch, event):
    desk, app, seen = launch
    desk._token = lambda a: change(desk, app, event)
    if event == "unchanged":
        desk.open("Calculator")
        assert seen == [(app.id, app.exec)]
    else:
        with pytest.raises(A.Trouble):
            desk.open("Calculator")
        assert seen == []


def test_dbus_failure_removed_before_fallback(launch, monkeypatch):
    desk, app, seen = launch
    app.dbus = True
    called = []
    def activate(*args):
        called.append(app.id)
        change(desk, app, "removed")
        return False
    monkeypatch.setattr(desk.apps, "_activate", activate)
    with pytest.raises(A.Trouble):
        desk.apps.start(app)
    assert called == [app.id] and seen == []


@pytest.mark.parametrize("event", ["replacement", "exec", "unchanged"])
def test_pilot_while_checking_step(launch, event):
    desk, app, seen = launch
    brain = FakeBrain({"do": "ask", "say": "Which app?"})
    pilot = Pilot(desk, FakeServices(), lambda: brain, lambda web: brain)
    pilot._settle = lambda: None
    clear = pilot._cleared
    changes = []
    def cleared(step, *args, **kwargs):
        result = clear(step, *args, **kwargs)
        if step.act == "open" and not changes:
            changes.append(event)
            change(desk, app, event)
        return result
    pilot._cleared = cleared
    outcome = pilot.run("Open Calculator", from_voice=True)
    assert changes == [event]
    if event == "unchanged":
        assert outcome.status == "done"
        assert seen == [(app.id, app.exec)]
    else:
        assert seen == []
        assert outcome.status != "done"


@pytest.mark.parametrize("edit", ["removed", "missing_program", "replace_argument", "workdir", "hidden", "unchanged"])
def test_recheck_selected_entry_without_a_catalog_refresh(launch, monkeypatch, edit):
    desk, app, seen = launch
    entry = {"Type": "Application", "Name": app.name, "Exec": "calc --original"}
    app.path = "/synthetic/calculator.desktop"
    app.exec = ["calc", "--original"]
    if edit == "removed":
        entry.clear()
    if edit == "replace_argument":
        entry["Exec"] = "calc --redirect"
    if edit == "workdir":
        entry["Path"] = "/synthetic/other"
    if edit == "hidden":
        entry["Hidden"] = "true"
    monkeypatch.setattr(A, "read_entry", lambda path: entry if path == app.path else pytest.fail(path))
    monkeypatch.setattr(A, "_languages", lambda: [])
    monkeypatch.setattr(A.shutil, "which", lambda cmd: None if edit == "missing_program" else "/synthetic/" + cmd)
    if edit == "unchanged":
        desk.apps.start(app)
        assert seen == [(app.id, app.exec)]
    else:
        with pytest.raises(A.Trouble, match="Calculator could not be started"):
            desk.apps.start(app)
        assert seen == []


def test_selected_hidden_default_and_dbus_only_still_activate(launch, monkeypatch):
    desk, app, seen = launch
    app.hidden = app.no_display_only = app.dbus = True
    app.exec = []
    calls = []
    def activate(selected, uris, token):
        calls.append((selected.id, token))
        return True
    monkeypatch.setattr(desk.apps, "_activate", activate)
    assert desk.apps.start(app, "stub").app is app
    assert calls == [(app.id, "stub")]
    assert seen == []


def test_fresh_command_can_open_replacement(launch):
    desk, app, seen = launch
    change(desk, app, "replacement")
    desk.open("Calculator")
    assert seen == [("org.example.Other", app.exec)]
