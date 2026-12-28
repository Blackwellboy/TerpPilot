"""A missing or changed target must not cost the user a neighboring note."""
import json

import pytest

from terp.core import Trouble
from terp.reflex import kept
from terp.services import LinuxServices
from terp.services.notes import Notes
from terp.services.store import Store


@pytest.mark.parametrize("said, other", [
    ("I use C++", "I use C"), ("I use C", "I use C#"),
    ("I use C#", "I use C++"), ("I use C++", "I use C# at work"),
    ("I use C++ at work", "I use C#"), ("I use C", "I use R"),
    ("I use C++", "I use C++!"), ("I use C++!", "I use C++"),
    ("I like rose\u0301", "I like rose"), ("I like tea 🍵", "I like tea ☕"),
    ("I like 東京", "I like 京都"), ("I use ②", "I use 2"),
])
def test_forget_specific_note(tmp_path, said, other):
    undo = []
    notes = Notes(Store(tmp_path), undo.append)
    for note in (other, said, "Keep this"):
        notes.add(note)
    undo.clear()
    assert notes.forget(said) == ""
    assert Notes(Store(tmp_path)).all() == [other, "Keep this"]
    undo.pop()()
    assert sorted(Notes(Store(tmp_path)).all()) == sorted([other, said, "Keep this"])


@pytest.mark.parametrize("said, other", [
    ("I use C++", "I use C"), ("I use C", "I use C#"),
    ("I use C#", "I use C++"), ("I use C++", "I use C# at work"),
    ("I use C++ at work", "I use C#"), ("I use C", "I use R"),
    ("I use C", "I use C++"), ("I use Swift", "I use Swift++ at work"),
    ("I use .NET", "I use NET"), ("!!!", "..."), ("I use !", "I use ?"),
    ("I prefer plan B", "I prefer plan A"), ("I like tea 🍵", "I like tea ☕"),
    ("Project 42", "Project 142"), ("My offset is -3", "My offset is +3"),
    ("Build 2.3", "Build 23"), ("I use ②", "I use 2"),
    ("I work by the station in 東京", "I work by the station in 京都"),
    ("I like rosé", "I like rose"), ("I like rosè", "I like rosé"),
])
def test_forget_missing_note(tmp_path, said, other):
    undo = []
    notes = Notes(Store(tmp_path), undo.append)
    for note in (other, "Keep this"):
        notes.add(note)
    undo.clear()
    with pytest.raises(Trouble):
        notes.forget(said)
    assert not undo
    assert Notes(Store(tmp_path)).all() == [other, "Keep this"]


@pytest.mark.parametrize("said, saved", [
    ("my phone number", "My phone number is 0171 2345678"),
    ("coffee", "I like coffee at 9"),
    ("my dog", "My dog is named Jo"),
    ("I like rose\u0301", "I like rosé"),
    ("I use C++", "I use C++ at work"),
])
def test_forget_by_topic_or_equivalent_spelling(tmp_path, said, saved):
    notes = Notes(Store(tmp_path))
    notes.add(saved)
    notes.add("Keep this")
    notes.forget(said)
    assert Notes(Store(tmp_path)).all() == ["Keep this"]


@pytest.mark.parametrize("neighbors", [["I use C"], ["I use C", "I use C#"]])
def test_forget_twice_by_voice(tmp_path, neighbors):
    undo = []
    services = object.__new__(LinuxServices)
    services.guest = lambda: False
    services.notes = Notes(Store(tmp_path), undo.append)
    for note in [*neighbors, "I use C++"]:
        services.notes.add(note)
    undo.clear()
    step = kept("Forget that I use C++.")
    assert step and step.act == "forget" and step["note"] == "I use C++"
    assert services.serve(step) == ""
    saved = (tmp_path / "notes.json").read_bytes()
    assert json.loads(saved) == neighbors
    with pytest.raises(Trouble, match="several" if len(neighbors) > 1 else "no note"):
        services.serve(step)
    assert (tmp_path / "notes.json").read_bytes() == saved
    assert len(undo) == 1


def test_forget_rechecks_choice_before_saving(tmp_path, monkeypatch):
    undo = []
    notes = Notes(Store(tmp_path), undo.append)
    notes.add("I like rosé")
    undo.clear()
    change = notes.store.change

    def another_writer(*args):
        Notes(Store(tmp_path)).add("I like rose")
        return change(*args)

    monkeypatch.setattr(notes.store, "change", another_writer)
    with pytest.raises(Trouble, match="changed"):
        notes.forget("I like rose")
    assert Notes(Store(tmp_path)).all() == ["I like rosé", "I like rose"]
    assert not undo
