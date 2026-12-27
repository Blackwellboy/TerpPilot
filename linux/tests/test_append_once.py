"""A second planner instruction cannot turn an explicit single append into two."""
import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, row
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


@pytest.mark.parametrize("goal, second, expected", [
    ("Append Intro to Caption 1 twice.", append(1, "Intro"), ["Draft Intro Intro", "Draft"]),
    ("Append Intro to each caption once.", append(2, "Intro"), ["Draft Intro", "Draft Intro"]),
    ("Append Intro and Outro to Caption 1 once.", append(1, "Outro"), ["Draft Intro Outro", "Draft"]),
])
def test_append_once_preserves_distinct_or_requested_edits(goal, second, expected):
    end = {"do": "done", "expect": [{"id": i, "value": v} for i, v in enumerate(expected, 1)]}
    result, s = run(goal, [append(1, "Intro"), second, end])
    assert result.status == "done" and [r.value for r in s.rows] == expected
