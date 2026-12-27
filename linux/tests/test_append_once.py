"""A second planner instruction cannot turn an explicit single append into two."""
import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, row
from terp.fields import AppendCounts
from terp.pilot import Pilot


def append(i, value):
    return {"do": "set", "id": i, "value": value, "add": True}


def run(goal, *plan):
    s = FakeScreen([row(i, "field", f"Caption {i}", "Draft") for i in (1, 2)])
    s.at = 1
    s.on_type = lambda s, text: s.swap(s.at, value=s.row(s.at).value + text)
    brain = FakeBrain(*plan)
    p = Pilot(FakeDesktop(s), None, lambda: brain, lambda web: brain)
    p._settle = lambda: None
    return p.run(goal), s


@pytest.mark.parametrize("later", [False, True])
@pytest.mark.parametrize("second", [append(1, "Intro"), {"do": "type", "text": " Intro"}])
def test_append_once_rejects_a_replay_even_if_a_change_is_visible(later, second):
    first = append(1, "Intro")
    end = {"do": "done", "expect": [{"changed": 1}], "say": "I added Intro once."}
    plan = [[first, {"do": "look"}], [second, end]] if later else [[first, second, end]]
    _, s = run("Append Intro to Caption 1 once.", *plan)
    assert len(s.did) == 1 and s.row(1).value == "Draft Intro"


@pytest.mark.parametrize("goal", [
    "Append Intro once to Caption 1.",
    "Add Intro to Caption 1 once, please!",
    "Append Intro to Caption 1 once .",
    "Please append Intro once into Caption 1.",
    'Append "Intro" once to Caption 1 please.',
])
@pytest.mark.parametrize("reverse", [False, True])
def test_once_counts_across_type_and_append_in_either_order(goal, reverse):
    plan = [append(1, "Intro"), {"do": "type", "text": " Intro"}]
    if reverse:
        plan.reverse()
    result, s = run(goal, [plan[0], {"do": "look"}], plan[1])
    assert result.status == "unproven" and len(s.did) == 1 and s.row(1).value == "Draft Intro"


@pytest.mark.parametrize("goal, text, times", [
    ('Append "once" to Caption 1 twice.', "once", 2),
    ("Append once to Caption 1 twice.", "once", 2),
    ("Append ‘once to go’ to Caption 1 twice.", "once to go", 2),
    ('Append "once" once to Caption 1.', "once", 1),
])
def test_literal_once_is_text_unless_there_is_a_separate_count(goal, text, times):
    end = {"do": "done", "expect": [{"id": 1, "value": "Draft" + (" " + text) * 2}]}
    result, s = run(goal, [append(1, text), append(1, text), end])
    assert len(s.did) == times and s.row(1).value == "Draft" + (" " + text) * times
    assert result.status == ("done" if times == 2 else "unproven")


@pytest.mark.parametrize("goal, second, expected", [
    ("Append Intro to Caption 1 twice.", append(1, "Intro"), ["Draft Intro Intro", "Draft"]),
    ("Append Intro to each caption once.", append(2, "Intro"), ["Draft Intro", "Draft Intro"]),
    ("Append Intro and Outro to Caption 1 once.", append(1, "Outro"), ["Draft Intro Outro", "Draft"]),
])
def test_append_once_preserves_distinct_or_requested_edits(goal, second, expected):
    end = {"do": "done", "expect": [{"id": i, "value": v} for i, v in enumerate(expected, 1)]}
    result, s = run(goal, [append(1, "Intro"), second, end])
    assert result.status == "done" and [r.value for r in s.rows] == expected


@pytest.mark.parametrize("goal", [
    "Append Ada to row 1 twice and to row 2 once",
    "Add Ada once to row 2 and twice to row 1, please.",
    "Append Ada to row 2 once and to row 1 twice, please.",
    "Append Ada once to row 2 and append Ada twice to row 1",
    "Append Ada to row 1 twice and append Ada to row 2 once",
    "Please add ‘Ada’ to row 2 once, and append Ada twice to row 1, please.",
])
@pytest.mark.parametrize("extra", [None, 1, 2])
def test_append_counts_belong_to_the_named_rows(extra, goal):
    # Native IDs are unrelated to the numbers in the labels.
    s = FakeScreen([row(8, "field", "Row 2"), row(7, "field", "Row 1", "Draft")])
    end = {"do": "done", "expect": [{"id": 8, "value": "Ada"}]}
    last = [append(7, "Ada"), *([append(6 + extra, "Ada")] if extra else []), end]
    brain = FakeBrain([append(7, "Ada"), append(8, "Ada"), {"do": "look"}], last)
    p = Pilot(FakeDesktop(s), None, lambda: brain, lambda web: brain)
    p._settle = lambda: None
    result = p.run(goal)
    assert result.status == ("unproven" if extra else "done")
    assert len(s.did) == 3 and s.row(7).value == "Draft Ada Ada" and s.row(8).value == "Ada"


def test_repeated_append_preserves_a_quoted_count_as_text():
    end = {"do": "done", "expect": [{"id": 2, "value": "Draft once once"}]}
    out, s = run('Append "once" once to Caption 1 and add "once" to Caption 2 twice.',
                 [append(1, "once"), append(2, "once"), append(2, "once"), end])
    assert out.status == "done" and [r.value for r in s.rows] == ["Draft once", "Draft once once"]


@pytest.mark.parametrize("ending", [
    {"do": "open", "app": "Calculator"}, {"do": "window", "window": 2},
    {"do": "go", "url": "https://example.org/"}, {"do": "answer"}, {"do": "think"},
    {"do": "watch", "shows": "Ready"},
], ids=["open", "window", "go", "answer", "think", "watch"])
@pytest.mark.parametrize("started", [False, True])
def test_a_terminal_claim_cannot_skip_counted_appends(ending, started):
    s = FakeScreen([row(7, "field", "Row 1", "Draft"), row(8, "field", "Row 2")])
    d = FakeDesktop(s, calculator=FakeScreen(key=2, pid=22, app="Calculator"))
    claim = "All three edits complete."
    edits = [append(7, "Ada")] if started else []
    brain = FakeBrain([*edits, dict(ending, say=claim)])
    events = []
    p = Pilot(d, None, lambda: brain, lambda web: brain, emit=lambda what, **kw: events.append(what))
    p._settle = lambda: None
    out = p.run("Append Ada to row 1 twice and to row 2 once")
    assert out.status == "unproven" and claim not in out.say
    assert not d.did and "watch" not in events and len(brain.asked) == 1
    assert [r.value for r in s.rows] == ["Draft Ada" if started else "Draft", ""]
    if started:
        assert out.undo and p.undo().status == "done" and s.row(7).value == "Draft"


def test_stop_after_the_first_append_precedes_a_queued_completion_claim():
    s = FakeScreen([row(7, "field", "Row 1"), row(8, "field", "Row 2")])
    d = FakeDesktop(s)
    brain = FakeBrain([append(7, "Ada"), {"do": "open", "app": "Calculator", "say": "Finished."}])

    def stop(what, **details):
        if what == "step":
            p.halt()

    p = Pilot(d, None, lambda: brain, lambda web: brain, emit=stop)
    out = p.run("Append Ada to row 1 twice and to row 2 once")
    assert out.status == "stopped" and not d.did and s.did == ["set Row 1=Ada"]


@pytest.mark.parametrize("middle", ["done", "look", "see", "window", "ask", "fail"])
def test_counted_appends_can_continue_or_stop_without_a_success_claim(middle):
    s = FakeScreen([row(7, "field", "Row 1"), row(8, "field", "Row 2")])
    d = FakeDesktop(s, other=FakeScreen(key=2, pid=22, app="Other"))
    first = {"do": middle}
    between = []
    if middle == "window":
        first["window"] = 2
        between.append({"do": "window", "window": 2})  # original window is second now
    elif middle == "done":
        first.update(say="Finished.", expect=[{"id": 7, "value": "Ada"}])
    elif middle in ("ask", "fail"):
        first["say"] = "Check the other row."
    end = {"do": "done", "expect": [{"id": 7, "value": "Ada Ada"}, {"id": 8, "value": "Ada"}]}
    brain = FakeBrain([append(7, "Ada"), first], *between, [append(8, "Ada"), append(7, "Ada"), end])
    p = Pilot(d, None, lambda: brain, lambda web: brain)
    p._settle = lambda: None
    out = p.run("Append Ada to row 1 twice and to row 2 once")
    if middle in ("ask", "fail"):
        assert out.status == middle and out.say == first["say"] and len(s.did) == 1
    else:
        assert out.status == "done" and [r.value for r in s.rows] == ["Ada Ada", "Ada"]
        assert len(s.did) == 3 and len(brain.asked) == 2 + len(between)
        assert d.did == (["view 2", "view 2"] if between else [])


@pytest.mark.parametrize("change", ["duplicate", "missing", "other field", "other text"])
def test_repeated_append_requires_the_named_pair(change):
    s = FakeScreen([row(i, "field", f"Caption {i}") for i in (1, 2, 3)])
    if change == "duplicate":
        s.swap(3, label="CAPTION 2")
    if change == "missing":
        s.swap(2, label="Other")
    brain = FakeBrain(append(3 if change == "other field" else 1, "intro" if change == "other text" else "Intro"))
    p = Pilot(FakeDesktop(s), None, lambda: brain, lambda web: brain)
    p._settle = lambda: None
    out = p.run("Append Intro once to Caption 1 and append Intro twice to Caption 2")
    assert out.status == "unproven" and not s.did


@pytest.mark.parametrize("other", [
    "append Outro twice to Caption 2", "add intro twice to Caption 2",
    "append Intro to Caption 1 twice", "type Intro twice to Caption 2",
    "append Intro once to Caption 2 twice", "append Intro twice to Caption 2 and save",
])
def test_no_shared_allowance_for_different_or_ambiguous_edits(other):
    assert AppendCounts.start("Append Intro once to Caption 1 and " + other) is None


@pytest.mark.parametrize("goal", [
    "Append Ada once to Summary and twice to Notes",
    "Add Ada to Notes twice and to Summary once, please.",
    'Append "Ada" to Summary once and append "Ada" twice to Notes.',
])
@pytest.mark.parametrize("extra", [None, 1, 2])
def test_named_counts_follow_unnumbered_destinations(goal, extra):
    s = FakeScreen([row(2, "field", "Notes"), row(1, "field", "Summary")])
    end = {"do": "done", "expect": [{"id": 2, "value": "Ada Ada"}]}
    brain = FakeBrain([append(1, "Ada"), append(2, "Ada"), {"do": "look"}],
                      [append(2, "Ada"), *([append(extra, "Ada")] if extra else []), end])
    p = Pilot(FakeDesktop(s), None, lambda: brain, lambda web: brain)
    p._settle = lambda: None
    out = p.run(goal)
    assert out.status == ("unproven" if extra else "done")
    assert [r.value for r in s.rows] == ["Ada Ada", "Ada"] and len(s.did) == 3
    assert out.undo and p.undo().status == "done" and not any(r.value for r in s.rows)


@pytest.mark.parametrize("goal", [
    "Append Ada once to Summary and twice to Notes", "Append Ada once to Notes",
    "Append Ada to Notes twice", 'Add "once" to Notes once',
])
def test_ambiguous_native_label_prevents_the_first_append(goal):
    s = FakeScreen([row(1, "field", "Summary"), row(2, "field", "Notes"), row(3, "field", "NOTES")])
    first = append(1 if "Summary" in goal else 2, "once" if '"once"' in goal else "Ada")
    brain = FakeBrain(first)
    p = Pilot(FakeDesktop(s), None, lambda: brain, lambda web: brain)
    p._settle = lambda: None
    assert p.run(goal).status == "unproven" and not s.did


@pytest.mark.parametrize("goal, times", [
    ("Append Ada to Summary once", 1), ("Append Ada twice to Summary", 2),
    ("Add Ada to Summary twice", 2),
])
def test_explicit_single_field_count_is_a_limit(goal, times):
    s = FakeScreen([row(1, "field", "Summary")])
    brain = FakeBrain([append(1, "Ada") for _ in range(times + 1)])
    p = Pilot(FakeDesktop(s), None, lambda: brain, lambda web: brain)
    p._settle = lambda: None
    assert p.run(goal).status == "unproven" and len(s.did) == times


@pytest.mark.parametrize("text", ["once to go", "once and twice", "Ada  Lovelace"])
def test_quoted_material_is_one_literal_with_one_limit(text):
    result, s = run(f'Append "{text}" twice to Caption 1', [append(1, text)] * 3)
    assert result.status == "unproven" and len(s.did) == 2
    assert s.row(1).value == "Draft" + (" " + text) * 2


@pytest.mark.parametrize("size", [512, 513])
def test_counted_append_must_fit_before_dispatch_and_preserve_undo(size):
    old = "x" * (size - len(" Ada Ada"))
    s = FakeScreen([row(1, "field", "Row 1", old), row(2, "field", "Row 2")])
    s.field_text = lambda r: s.whole(r) if len(s.whole(r)) <= 512 else None
    end = {"do": "done", "expect": [{"id": 2, "value": "Ada"}]}
    brain = FakeBrain([append(2, "Ada"), append(1, "Ada"), append(1, "Ada"), end])
    p = Pilot(FakeDesktop(s), None, lambda: brain, lambda web: brain)
    p._settle = lambda: None
    result = p.run("Append Ada to row 1 twice and to row 2 once")
    assert result.status == ("done" if size == 512 else "unproven")
    assert s.row(1).value == old + (" Ada Ada" if size == 512 else " Ada")
    assert len(s.did) == (3 if size == 512 else 2)
    assert result.undo and p.undo().status == "done"
    assert [r.value for r in s.rows] == [old, ""]


@pytest.mark.parametrize("change", ["unconfirmed", "changed", "replacement", "dispatch failure"])
def test_append_twice_requires_the_first_receipt(change):
    s = FakeScreen([row(i, "field", f"Row {i}") for i in (1, 2)])
    if change == "unconfirmed":
        s.field_text = lambda r: None if s.did else r.value
    if change == "dispatch failure":
        from terp.core import Trouble
        write = s.set

        def interrupted(*args):
            write(*args)
            raise Trouble("lost the response")

        s.set = interrupted

    def again(_):
        if change == "changed":
            s.swap(1, value="Personal edit")
        if change == "replacement":
            s.field_ref = lambda r: 99 if r.id == 1 else r.id
        return append(1, "Ada")

    brain = FakeBrain([append(1, "Ada"), {"do": "look"}], again)
    p = Pilot(FakeDesktop(s), None, lambda: brain, lambda web: brain)
    p._settle = lambda: None
    assert p.run("Append Ada to row 1 twice and to row 2 once").status == "unproven"
    assert s.did == ["set Row 1=Ada"]
