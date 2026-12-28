"""A final answer to the planner is not a request to invoke a same-name routine."""
import inspect

import pytest

from test_resume_mentions import setup_local


GOAL = "How many seats did Kim book?"
QUESTION = "Which Kim?"


def question(names=("kim osei",)):
    submit, brain = setup_local(names)
    brain.answers = [dict(do="ask", say=QUESTION), dict(do="answer", say="Three seats.")]
    assert submit(GOAL) == [] and len(brain.asked) == 1
    return submit, brain


def answered(brain):
    assert len(brain.asked) == 2
    prompt = brain.asked[-1]
    assert GOAL in prompt and QUESTION in prompt
    assert any("Kim Osei" in line for line in prompt.splitlines() if line.startswith("Goal:"))


@pytest.mark.parametrize("typed", [False, True])
@pytest.mark.parametrize("answer", ["Kim Osei.", '“Kim Osei”', '"Kim Osei"', "‘Kim Osei’",
                                    "It is Kim Osei", "Kim Osei please", "The Kim Osei"])
def test_named_answer_keeps_the_request(answer, typed):
    submit, brain = question()
    assert submit(answer, typed=typed) == []
    answered(brain)


@pytest.mark.parametrize("answer", ["Kim Osei.", "“Kim Osei”"])
def test_unmatched_name_is_still_an_answer(answer):
    submit, brain = question(())
    assert submit(answer) == []
    answered(brain)


def test_answer_queued_behind_a_busy_assistant_is_not_expanded():
    submit, brain = question()
    assistant = inspect.getclosurevars(submit).nonlocals["a"]
    # Force the normal queue path while the assistant is busy.
    assistant.phase = "working"
    assistant._said("Kim Osei.")
    assert len(assistant.waiting) == 1
    assistant.phase = "listening"
    assistant._next()
    for _ in range(50):
        if not assistant.job and assistant._line.empty():
            break
        fn, args, kwargs = assistant._line.get(timeout=2)
        fn(*args, **kwargs)
    assert not assistant.job and assistant._line.empty() and not assistant.waiting
    assert not assistant.parts.desktop.did
    answered(brain)


@pytest.mark.parametrize("command", ["Run Kim Osei", "Could you start Kim Osei?", "Start my Kim Osei routine"])
def test_explicit_routine_order_still_works(command):
    submit, brain = question()
    assert submit(command) == ["open calculator"] and len(brain.asked) == 1


def test_stop_does_not_start_or_answer_a_routine():
    submit, brain = question()
    assert submit("Stop") == [] and len(brain.asked) == 1
    # A voice frame on the same monotonic tick as Stop is intentionally discarded.
    assert submit("Kim Osei.", typed=True) == []
    answered(brain)


def test_new_command_displaces_question_then_routine_is_available():
    submit, brain = question()
    assert submit("Click Back") == ["press Back"]
    assert sorted(submit("Kim Osei.")) == ["open calculator", "press Back"]
    assert len(brain.asked) == 1


@pytest.mark.parametrize("text", ["“Run Kim Osei”", "“Continue”"])
def test_quoted_orders_never_invoke_a_routine(text):
    submit, brain = question(("kim osei", "continue"))
    assert submit(text) == [] and len(brain.asked) == 1
