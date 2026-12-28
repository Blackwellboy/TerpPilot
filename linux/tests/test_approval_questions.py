"""Use the real Assistant hold and real Pilot gate against one fake Send control."""
import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, row
import test_app
from test_app import call, idle, say, until
from terp import gate, words
from terp.pilot import Pilot

terp = test_app.terp  # Register the shared Assistant fixture in this module.


@pytest.mark.parametrize("reply", [
    "yes?", "yes？", "yes؟", "¿yes", "yes﹖", "yes⁇", "yes‽", "yes⁉", "yes⁈",
    "yes❓", "yes❔", "yes⸮", "yes;", "yes…", "yes...", "“yes”", '"yes"', "sí？", "ja؟", "go ahead？",
])
def test_uncertain_approval_is_not_consent(reply):
    assert words.verdict(reply, "Send the message?") is None


@pytest.mark.parametrize("reply,clear,expected", [
    ("yes?", "yes", [1]), ("yes？", "yes!", [1]), ("yes؟", "no", []),
    ("yes⁉", "Yes, do it.", [1]), ("sí？", "sí", [1]), ("yes…", "no", []), ("“yes”", "yes", [1]),
])
def test_uncertain_approval_keeps_the_same_action_pending(terp, reply, clear, expected):
    call(terp)
    screen = FakeScreen([row(1, "button", "Send")])
    brain = FakeBrain({"do": "click", "id": 1}, {"do": "answer", "say": "Finished."})
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, None, reflex=None, gate=gate, approve=terp.approve)
    terp.pilot.does["send it"] = lambda _, goal: pilot.run(goal)
    terp.said("send it")
    assert until(lambda: terp.state()["phase"] == "holding")
    asked = terp.state()["asked"]
    say(terp, reply)
    assert until(lambda: terp.state()["sub"] == "Please say yes or no" or screen.pressed)
    assert not screen.pressed
    assert terp.state()["phase"] == "holding" and terp.state()["asked"] == asked
    say(terp, clear)
    assert idle(terp) and screen.pressed == expected


@pytest.mark.parametrize("text", ["yes?", "yes？", "“go ahead”", "no?", "yes…"])
def test_uncertain_answer_at_question_boundary_is_not_a_new_command(terp, text):
    answered = []
    terp.phase, terp.question, terp.answer_ = "holding", "Send the message?", answered.append
    terp.asked_at = 100.
    terp._said(text, at=terp.asked_at)
    assert terp.phase == "holding" and not answered and not terp.waiting
    assert terp.sub == "Please say yes or no"
    terp._said("Open Calculator", at=terp.asked_at - .5)
    assert [n.goal for n in terp.waiting] == ["Open Calculator"]
    assert not answered
