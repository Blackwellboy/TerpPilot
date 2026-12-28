"""Temporary stores only. Interleave edits explicitly, independent of OS lock timing."""
import json
from pathlib import Path

import pytest

from terp.core import Trouble
from terp.services.notes import MOST, Notes
from terp.services.store import Settings, Store


@pytest.mark.parametrize("name", ["notes", "settings"])
def test_retry_after_transient_read_failure(tmp_path, monkeypatch, name):
    store = Store(tmp_path)
    value = ["older note"] if name == "notes" else {"voice_level": 42, "unknown": "kept"}
    assert store.save(name, value)
    path = store.path(name)
    real = Path.read_bytes

    def denied(p):
        if p == path:
            raise PermissionError("synthetic busy")
        return real(p)

    with monkeypatch.context() as m:
        m.setattr(Path, "read_bytes", denied)
        if name == "settings":
            state = Settings(store)
            with pytest.raises(Trouble):
                state.set(voice_level=20)
        else:
            state = Notes(store)
            assert state.all() == []
            with pytest.raises(Trouble):
                state.add("another note")
    assert json.loads(real(path)) == value
    if name == "settings":
        state.refresh()
        assert state.voice_level == 42
        state.set(voice_level=80)
        assert json.loads(real(path))["unknown"] == "kept"
    else:
        assert state.all() == value
        state.add("another note")
        assert state.all() == value + ["another note"]


def test_failed_quarantine_preserves_bytes_then_recovers(tmp_path, monkeypatch):
    store = Store(tmp_path)
    path = store.path("settings")
    path.write_bytes(b"{broken")
    with monkeypatch.context() as m:
        m.setattr(Path, "rename", lambda *a: (_ for _ in ()).throw(PermissionError("busy")))
        prefs = Settings(store)
        with pytest.raises(Trouble):
            prefs.set(voice_level=20)
        assert path.read_bytes() == b"{broken"
    prefs.set(voice_level=70)
    assert Settings(Store(tmp_path)).voice_level == 70
    assert (tmp_path / "settings.unreadable.json").read_bytes() == b"{broken"


def test_repair_during_recovery_must_survive(tmp_path, monkeypatch):
    store = Store(tmp_path)
    prefs = Settings(store)
    path = store.path("settings")
    path.write_bytes(b"{broken")
    real = Path.read_bytes
    changed = False

    def repair(p):
        nonlocal changed
        data = real(p)
        if p == path and not changed:
            changed = True
            assert Store(tmp_path).save("settings", {"voice_level": 42, "unknown": "repaired"})
        return data

    monkeypatch.setattr(Path, "read_bytes", repair)
    with pytest.raises(Trouble):
        prefs.set(voice_level=80)
    assert json.loads(real(path)) == {"voice_level": 42, "unknown": "repaired"}
    prefs.refresh()
    assert prefs.voice_level == 42


def test_read_failure_while_checking_corrupt_data(tmp_path, monkeypatch):
    store = Store(tmp_path)
    path = store.path("settings")
    path.write_bytes(b"{broken")
    real = Path.read_bytes
    count = 0

    def deny_second(p):
        nonlocal count
        if p == path:
            count += 1
            if count > 1:
                raise PermissionError("busy")
        return real(p)

    monkeypatch.setattr(Path, "read_bytes", deny_second)
    assert store.load("settings", {}) == {}
    assert not store.save("settings", {"new": True})
    assert real(path) == b"{broken"


def test_save_failure_then_another_writer_then_retry(tmp_path, monkeypatch):
    store = Store(tmp_path)
    notes = Notes(store)
    notes.add("older note")
    with monkeypatch.context() as m:
        m.setattr(store, "save", lambda *a, **k: False)
        with pytest.raises(Trouble):
            notes.forget("older note")
    Notes(Store(tmp_path)).add("newer note")
    notes.forget("older note")
    assert Notes(Store(tmp_path)).all() == ["newer note"]


@pytest.mark.parametrize("operation", ["clear", "capacity", "topic"])
def test_edit_arriving_before_change_lock(tmp_path, monkeypatch, operation):
    store = Store(tmp_path)
    other = Notes(Store(tmp_path))
    if operation == "capacity":
        initial = ["entry " + str(i) for i in range(MOST - 1)]
    elif operation == "topic":
        initial = ["My dog is called Amber"]
    else:
        initial = ["older note"]
    assert store.save("notes", initial)
    notes = Notes(store)
    change = store.change
    new = "My dog is called Blue" if operation == "topic" else "newer note"

    def interleave(*args, **kwargs):
        other.add(new)
        return change(*args, **kwargs)

    monkeypatch.setattr(store, "change", interleave)
    with pytest.raises(Trouble):
        if operation == "clear":
            notes.clear()
        else:
            notes.add("My dog is called Violet" if operation == "topic" else "another note")
    expected = [] if operation == "topic" else initial
    assert Notes(Store(tmp_path)).all() == expected + [new]


def test_stale_undo_cannot_displace_new_note(tmp_path):
    backs = []
    notes = Notes(Store(tmp_path), backs.append)
    notes.add("older note")
    notes.forget("older note")
    current = ["new note " + str(i) for i in range(MOST)]
    assert Store(tmp_path).save("notes", current)
    with pytest.raises(Trouble):
        backs[-1]()
    assert Notes(Store(tmp_path)).all() == current


@pytest.mark.parametrize("name", ["settings", "notes"])
def test_another_write_during_flush(tmp_path, monkeypatch, name):
    import os
    store = Store(tmp_path)
    initial = {"voice_level": 60} if name == "settings" else ["entry"]
    newer = {"voice_level": 70, "unknown": "repaired"} if name == "settings" else ["entry", "new"]
    assert store.save(name, initial)
    real = os.fsync
    changed = []

    def late_writer(fd):
        real(fd)
        if not changed:
            changed.append(True)
            assert Store(tmp_path).save(name, newer, sure=False)

    monkeypatch.setattr(os, "fsync", late_writer)
    with pytest.raises(Trouble):
        if name == "settings":
            Settings(store).set(voice_level=80)
        else:
            Notes(store).forget("entry")
    assert changed and store.load(name, initial) == newer
    assert not list(tmp_path.glob(f".{name}-*"))


def test_undo_must_not_restore_an_obsolete_preference(tmp_path):
    backs = []
    notes = Notes(Store(tmp_path), backs.append)
    notes.add("My dog is called Amber")
    notes.forget("My dog is called Amber")
    Notes(Store(tmp_path)).add("My dog is called Blue")
    with pytest.raises(Trouble):
        backs[-1]()
    assert Notes(Store(tmp_path)).all() == ["My dog is called Blue"]


@pytest.mark.parametrize("name", ["settings", "notes"])
def test_newer_version_arrives_during_a_valid_read(tmp_path, monkeypatch, name):
    store = Store(tmp_path)
    initial = {"voice_level": 60} if name == "settings" else ["entry"]
    newer = {"voice_level": 70, "unknown": "new"} if name == "settings" else ["entry", "new"]
    assert store.save(name, initial)
    state = Settings(store) if name == "settings" else Notes(store)
    if name == "notes":
        assert state.all() == initial
    read = Path.read_bytes
    path = store.path(name)
    changed = []

    def replace_during_read(p):
        data = read(p)
        if p == path and not changed:
            changed.append(True)
            assert Store(tmp_path).save(name, newer)
        return data

    monkeypatch.setattr(Path, "read_bytes", replace_during_read)
    try:
        if name == "settings":
            state.set(voice_level=80)
        else:
            state.forget("entry")
    except Trouble:
        pass
    assert changed and json.loads(read(path)) == newer
