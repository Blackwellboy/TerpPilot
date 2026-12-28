"""Local resume shortcuts with a synthetic desktop, in-memory routines and no devices."""
from types import SimpleNamespace
import time

import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, FakeServices, row
from terp.app import Assistant
from terp.pilot import Pilot
from terp.services.routines import Routines


def setup_local(names=()):
    screen = FakeScreen([row(1, "button", "Back"), row(2, "button", "Continue"), row(3, "field", "Message")])
    screen.at = 3
    screen.on_press = lambda s, r: s.swap(r.id, selected=True)
    desk, brain, services = FakeDesktop(screen), FakeBrain({"do": "ask", "say": "Which task?"}), FakeServices()
    saved = [dict(name=name, id=str(i), goals=["Open calculator"]) for i, name in enumerate(names)]
    routines = Routines(SimpleNamespace(stamp=lambda _: (1,), load=lambda *_: saved))
    pilot = Pilot(desk, services, lambda: brain, lambda web: brain)
    pilot._settle = lambda: None
    a = Assistant(SimpleNamespace(settings={}, voice=None, services=None, pilot=pilot, desktop=desk,
                                  wait_pilot=lambda _: pilot, routine=routines.find, goals=routines.expand,
                                  shut=lambda _: False, later=lambda *args: None, remember=lambda *args: None,
                                  hush=lambda: None))
    pilot.routines = lambda: [r.name for r in routines.all()] if a.job and a.job.of is None else []
    pilot.emit = a.tell
    a.phase, a.open = "listening", True

    def submit(text, typed=False):
        if typed:
            a.said(text)
        else:
            a._captured(text, True, time.monotonic())
        for _ in range(50):
            if not a.job and a._line.empty():
                break
            fn, args, kwargs = a._line.get(timeout=2)
            fn(*args, **kwargs)
        assert not a.job and not a.waiting and a._line.empty()
        return desk.did + screen.did + list(services.did)

    return submit, brain


@pytest.mark.parametrize("text", [
    '"do the rest"', "“do the rest”", "‘do the rest’", "‘do the rest’?", "Continue?", "ok go on❓",
    "Continue…", "do the rest...", "ok go on…", "“go on” please", "ok, “do the rest”",
    "Please “continue”", "Do the rest… please", "＂go on＂",
])
def test_mention_does_not_start_a_routine(text):
    submit, brain = setup_local(["do the rest", "continue", "go on"])
    assert submit(text) == []
    assert not brain.asked


@pytest.mark.parametrize("text", ["Do the rest.", "Continue!", "ok go on", "Could you start my go on routine?"])
def test_direct_routine_still_runs_once(text):
    submit, brain = setup_local(["do the rest", "continue", "go on"])
    assert submit(text) == ["open calculator"]
    assert not brain.asked


def test_question_inside_a_saved_routine_does_not_expand_another_routine():
    saved = [dict(name="go on", id="1", goals=["Open calculator"]),
             dict(name="later", id="2", goals=["Go on?", "Run go on"])]
    routines = Routines(SimpleNamespace(stamp=lambda _: (1,), load=lambda *_: saved))
    assert routines.expand("later") == ["Go on?", "Open calculator"]


@pytest.mark.parametrize("text", ["Continue?", "Resume❓", "«Continue»", "Continue...", "Resume…"])
def test_resume_question_does_not_press_or_play(text):
    submit, brain = setup_local()
    assert submit(text, typed=True) == []
    assert not brain.asked


@pytest.mark.parametrize("text,press", [("two❓", False), ("“two”", False), ("2？", False), ("two…", False), ("“two…”", False), ("two", True)])
def test_numbered_continue_needs_a_statement(text, press):
    submit, brain = setup_local()
    assert submit("Show numbers") == []
    assert submit(text) == (["press Continue"] if press else [])
    assert not brain.asked


@pytest.mark.parametrize("text,effect", [
    ("Continue!", "press Continue"), ('Type "Hold..."', "type Hold..."), ("Could you click Continue?", "press Continue"),
    ("Open Calculator!", "open calculator"), ("Could you open Calculator?", "open calculator"),
    ('Type "Continue?"', "type Continue?"),
])
def test_orders_and_literal_typing_are_unchanged(text, effect):
    submit, brain = setup_local()
    assert submit(text, typed=True) == [effect]
    assert not brain.asked


@pytest.mark.parametrize("reply", [
    "‘do the rest’", "Continue?", "ok go on❓", "Continue…", "do the rest...", "ok go on…",
    "“Continue the checklist”", "‘Resume the task’", "“Finish the rest”", "Keep going?", "Go ahead?",
    "Continue with the rest?", "Go on with it…", "“go on” please",
])
def test_asking_about_an_interrupted_checklist_cannot_dispatch_the_next_step(reply):
    goal = "Check all 2 items on this checklist."
    screen = FakeScreen([row(i, "checkbox", f"Item {i}", selected=False) for i in (1, 2)],
                        app="Tasks", title="Checklist")
    screen.row_identity = lambda i: ("org.example.Tasks", f"/item/{i}")
    brain = FakeBrain([{"do": "click", "id": 1}, {"do": "look"}],
                      {"do": "ask", "say": "Should I continue?"},
                      [{"do": "click", "id": 2}, {"do": "look"}])
    pilot = Pilot(FakeDesktop(screen), FakeServices(), lambda: brain, lambda web: brain)
    pilot._settle = lambda: None
    assert pilot.run(goal).status == "ask" and screen.pressed == [1]
    talk = ("user: " + goal, "assistant: Should I continue?")
    result = pilot.run(reply, talk=talk)
    assert screen.pressed == [1] and len(brain.asked) == 2 and result.status == "ask"
    assert pilot.run(goal, talk=talk).status == "done"
    assert screen.pressed == [1, 2]


@pytest.mark.parametrize("reply", ["‹go ahead›", "＂go ahead＂", "‹yes please›", "' yes please '"])
def test_quoted_approval_leaves_the_same_question_pending(reply):
    a = Assistant(SimpleNamespace(settings={}, voice=None, services=None, pilot=None, desktop=None,
                                  later=lambda *_: None, unnotify=lambda: None))
    answered = []
    a.phase, a.asked_at, a.answer_ = "holding", time.time() - 2, answered.append
    a.question = "The app says the file was busy and didn't save. Press Save once more?"
    a._said(reply, at=time.time(), typed=True)
    assert a.phase == "holding" and not answered
    a._said("Yes, I'm sure.", at=time.time(), typed=True)
    assert answered == [True]


@pytest.mark.parametrize("text,effect", [
    ("Could you continue?", "open calculator"),
    ("Run go on please", "open calculator"),
    ('Type "Continue the checklist?"', "type Continue the checklist?"),
    ('Type "Go ahead..."', "type Go ahead..."),
])
def test_explicit_commands_and_quoted_content_with_matching_routines(text, effect):
    submit, brain = setup_local(["go on", "continue"])
    assert submit(text, typed=True) == [effect]
    assert not brain.asked
