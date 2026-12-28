"""Destructive requests must stay on their target when repeated or ambiguous."""
import pytest

from terp.core import Trouble
from terp.reflex import kept
from terp.services import LinuxServices
from terp.services.notes import Notes
from terp.services.routines import Routines
from terp.services.store import Store


def service(tmp_path, undo):
    s = object.__new__(LinuxServices)
    s.guest = lambda: False
    s.routines = Routines(Store(tmp_path), undo.append)
    s.notes = Notes(Store(tmp_path), undo.append)
    return s


@pytest.mark.parametrize("name", ["run studio", "open studio", "start my studio", "launch studio", "studio please"])
def test_repeated_routine_delete_keeps_shorter_name(tmp_path, name):
    undo = []
    s = service(tmp_path, undo)
    s.routines.add("studio", ["first"])
    s.routines.add(name, ["second"])
    undo.clear()
    request = dict(do="routine", remove=name)
    assert s.serve(request) == ""
    stored = (tmp_path / "routines.json").read_bytes()
    assert [r.name for r in Routines(Store(tmp_path)).all()] == ["studio"]
    with pytest.raises(Trouble):
        s.serve(request)
    assert (tmp_path / "routines.json").read_bytes() == stored and len(undo) == 1
    assert s.routines.find("run studio").goals == ["first"]
    undo.pop()()
    assert [r.name for r in Routines(Store(tmp_path)).all()] == ["studio", name]


@pytest.mark.parametrize("label", ["studio?", "“studio”", "studio…"])
def test_mention_cannot_remove_a_routine(tmp_path, label):
    s = service(tmp_path, [])
    s.routines.add("studio", ["first"])
    with pytest.raises(Trouble):
        s.routines.drop(label)
    assert [r.name for r in Routines(Store(tmp_path)).all()] == ["studio"]


def test_negative_note_is_still_reachable_by_topic(tmp_path):
    n = Notes(Store(tmp_path))
    n.add("I never eat shellfish")
    n.add("I like berries")
    assert "shellfish" in n.forget("shellfish")
    assert Notes(Store(tmp_path)).all() == ["I like berries"]


def test_routine_delete_uses_the_original_when_the_suffix_is_part_of_the_name(tmp_path):
    s = service(tmp_path, [])
    s.routines.add("studio", ["first"])
    s.routines.add("studio routine routine", ["second"])
    first, second = s.routines.all()
    assert second.name == "studio routine"
    s.routines.drop(second.name, original=vars(second))
    assert Routines(Store(tmp_path)).all() == [first]


def test_edit_and_replacement_do_not_inherit_old_delete(tmp_path):
    s = service(tmp_path, [])
    s.routines.add("studio", ["first"], old="")
    initial = vars(s.routines.all()[0])
    s.routines.add("studio", ["second"], old="studio", original=initial)
    changed = vars(s.routines.all()[0])
    s.routines.add("studio", ["third"])
    with pytest.raises(Trouble):
        s.routines.drop("studio", original=changed)
    current, = Routines(Store(tmp_path)).all()
    assert current.goals == ["third"] and current.id == initial["id"]
    s.routines.drop("studio", original=vars(current))
    assert not Routines(Store(tmp_path)).all()


@pytest.mark.parametrize("other", ["studio", "a12345678abc"])
def test_ambiguous_routine_delete_changes_nothing(tmp_path, other):
    undo = []
    s = service(tmp_path, undo)
    rows = [dict(name="studio", id="a12345678abc", goals=["one"]),
            dict(name=other, id="b12345678abc", goals=["two"])]
    assert Store(tmp_path).save("routines", rows)
    with pytest.raises(Trouble):
        s.serve(dict(do="routine", remove=other))
    assert Store(tmp_path).load("routines", []) == rows and not undo


@pytest.mark.parametrize("which", ["studio", "Studio routine", "id"])
def test_unambiguous_routine_delete(tmp_path, which):
    undo = []
    s = service(tmp_path, undo)
    s.routines.add("studio", ["first"])
    s.routines.add("work", ["second"])
    target, other = s.routines.all()
    undo.clear()
    s.serve(dict(do="routine", remove=target.id if which == "id" else which))
    assert Routines(Store(tmp_path)).all() == [other] and len(undo) == 1


@pytest.mark.parametrize("positive,negative", [
    ("I like tea", "I don't like tea"),
    ("I am allergic to nuts", "I am not allergic to nuts"),
    ("I eat shellfish", "I never eat shellfish"),
    ("I can eat peanuts", "I can’t eat peanuts"),
])
@pytest.mark.parametrize("reverse", [True, False])
def test_repeated_forget_keeps_opposite_note(tmp_path, positive, negative, reverse):
    undo = []
    s = service(tmp_path, undo)
    said, other = (negative, positive) if reverse else (positive, negative)
    for text in (other, said):
        s.notes.add(text)
    undo.clear()
    request = kept("Forget that " + said + ".")
    assert request and request.act == "forget"
    assert s.serve(request) == ""
    assert Notes(Store(tmp_path)).all() == [other]
    with pytest.raises(Trouble):
        s.serve(request)
    assert Notes(Store(tmp_path)).all() == [other] and len(undo) == 1
    undo.pop()()
    assert sorted(Notes(Store(tmp_path)).all()) == sorted([positive, negative])


@pytest.mark.parametrize("request_data", [
    dict(do="forget"), dict(do="forget", note="  "), dict(do="routine", remove=""),
    dict(do="routine", remove="   "), dict(do="routine", remove="missing"),
])
def test_omitted_targets_fail_closed(tmp_path, request_data):
    undo = []
    s = service(tmp_path, undo)
    s.routines.add("studio", ["first"])
    s.notes.add("I use C")
    undo.clear()
    with pytest.raises(Trouble):
        s.serve(request_data)
    assert Notes(Store(tmp_path)).all() == ["I use C"] and not undo
    assert [r.name for r in Routines(Store(tmp_path)).all()] == ["studio"]


@pytest.mark.parametrize("saved", ["not allergic to nuts", "I am not allergic to nuts", "I'm not allergic to nuts"])
def test_partial_predicate_retry_cannot_erase_negation(tmp_path, saved):
    undo = []
    s = service(tmp_path, undo)
    for text in ("allergic to nuts", saved):
        s.notes.add(text)
    undo.clear()
    step = kept("Forget the note that allergic to nuts.")
    assert step and step["note"] == "Allergic to nuts"
    s.serve(step)
    assert Notes(Store(tmp_path)).all() == [saved]
    data = (tmp_path / "notes.json").read_bytes()
    again = service(tmp_path, undo)
    with pytest.raises(Trouble):
        again.serve(step)
    assert (tmp_path / "notes.json").read_bytes() == data and len(undo) == 1
    again.serve(kept("Forget what I said about nuts."))
    assert not Notes(Store(tmp_path)).all() and len(undo) == 2


def test_partial_predicate_is_ambiguous_between_two_statements(tmp_path):
    undo = []
    s = service(tmp_path, undo)
    rows = ["I am allergic to nuts", "I am not allergic to nuts"]
    for text in rows:
        s.notes.add(text)
    undo.clear()
    with pytest.raises(Trouble, match="several"):
        s.serve(kept("Forget what I said about allergic to nuts."))
    assert Notes(Store(tmp_path)).all() == rows and not undo


def test_routine_suffix_ambiguity_and_stale_retry(tmp_path):
    undo = []
    s = service(tmp_path, undo)
    s.routines.add("studio", ["one"])
    s.routines.add("studio routine routine", ["two"])
    first, literal = s.routines.all()
    assert literal.name == "studio routine"
    undo.clear()
    for _ in range(2):
        with pytest.raises(Trouble):
            service(tmp_path, undo).serve(dict(do="routine", remove="studio routine"))
    assert Routines(Store(tmp_path)).all() == [first, literal] and not undo
    s.routines.drop(literal.name, original=vars(literal))
    with pytest.raises(Trouble):
        service(tmp_path, undo).routines.drop(literal.name, original=vars(literal))
    assert Routines(Store(tmp_path)).all() == [first] and len(undo) == 1


def test_routine_suffix_retry_does_not_fall_back_to_another_name(tmp_path):
    undo = []
    s = service(tmp_path, undo)
    s.routines.add("studio", ["one"])
    s.routines.add("work", ["two"])
    _, other = s.routines.all()
    undo.clear()
    step = dict(do="routine", remove="Studio routine")
    s.serve(step)
    with pytest.raises(Trouble):
        service(tmp_path, undo).serve(step)
    assert Routines(Store(tmp_path)).all() == [other] and len(undo) == 1
