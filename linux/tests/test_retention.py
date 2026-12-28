"""Synthetic end-to-end check of rejected actions and the persisted history."""
from types import SimpleNamespace

import pytest

from fake import FakeScreen, row
from terp.app import Assistant, Next
from terp.core import Outcome
from terp.services.history import History
from terp.services.store import Store
from test_pilot import CLICK, SET, make


@pytest.mark.parametrize("case", ["no", "partial", "secret_set", "secret_type", "secret_replace", "secret_paste", "secret_insert"])
def test_refused_action_text_is_not_retained(tmp_path, case):
    marker = "LavenderFinch851"
    goal = "Handle the " + marker + " example"
    screen = FakeScreen([row(1, "field", "Label", secret=case.startswith("secret")), row(2, "button", "Send")])
    screen.at = 1
    actions = {"no": CLICK(2), "partial": [SET(1, marker), CLICK(2)],
               "secret_set": SET(1, marker), "secret_type": {"do": "type", "text": marker},
               "secret_replace": {"do": "replace", "text": marker}, "secret_paste": {"do": "key", "keys": "ctrl+v"},
               "secret_insert": {"do": "key", "keys": "shift+insert"}}
    pilot, brain = make(screen, actions[case], {"do": "fail", "say": "Can't do that."}, yes=False)
    outcome = pilot.run(goal)
    if case.startswith("secret"):
        assert outcome.status == "fail" and "password" in brain.asked[-1]
    else:
        assert outcome.status == "declined" and len(pilot.asked) == 1
    assert screen.did == (["set Label=" + marker] if case == "partial" else [])

    history = History(Store(tmp_path))
    a = Assistant(SimpleNamespace(settings={}, pilot=pilot, services=None, voice=None,
                                  later=lambda fn, *args: fn(*args), remember=history.add))
    a._remember(Next(goal), outcome, "Editor", False)
    assert marker not in (tmp_path / "history.json").read_text()
    assert marker not in repr(a.talk_) and not history.search(marker)
    record, = History(Store(tmp_path)).all()
    assert record["status"] == outcome.status and record["goal"] == "(private)"
    assert not record["steps"] and not record["say"] and not record["app"]


def test_history_keeps_ordinary_failures_and_paste_keys(tmp_path):
    history = History(Store(tmp_path))
    history.add("Find the window", Outcome("fail", "No such window"), "Editor")
    assert history.search("window")[0]["say"] == "No such window"
    screen = FakeScreen([row(1, "field", "Label")])
    screen.at = 1
    pilot, _ = make(screen, {"do": "key", "keys": "ctrl+v"}, {"do": "answer", "say": "Pasted."})
    outcome = pilot.run("Paste here")
    assert screen.did == ["key ctrl+v"]
    record = history.add("Paste here", outcome)
    assert record["steps"] == ["Pressed ctrl+v"]
