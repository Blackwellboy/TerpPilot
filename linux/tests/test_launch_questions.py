"""Bare confirmation questions should not launch apps. A polite request remains a command."""
import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, row
from terp import gate, reflex
from terp.pilot import Pilot


def run_launch(text, *, quick=False, halted=False, installed=True):
    screen = FakeScreen([row(1, "text", "Draft")])
    desktop = FakeDesktop(screen, apps=("calculator",) if installed else ())
    planner = FakeBrain({"do": "open", "app": "calculator"}, {"do": "ask", "say": "Which app?"})
    approvals = []
    pilot = Pilot(desktop, None, lambda: planner, lambda web: planner, reflex=reflex, gate=gate,
                  approve=lambda question: approvals.append(question) or False)
    if halted:
        pilot.arm()
        pilot.halt()
    result = pilot.run(text, quick=quick, armed=halted)
    assert not (screen.did or screen.touched or approvals)
    return result, desktop.did, planner.asked


@pytest.mark.parametrize("text", [
    "Open calculator？ then open Music", "Launch calculator⁉", "Start calculator﹖", "“Open calculator?”",
    "Switch to calculator？", "Go to calculator؟", "Abre Calculator?", "Öffne Calculator？", "Ouvre Calculator？",
])
def test_launch_question_cannot_be_the_first_step_of_a_plan(text):
    assert reflex.launch_question(text)
    result, actions, prompts = run_launch(text)
    assert result.status == "ask" and not actions and not prompts


@pytest.mark.parametrize("text", [
    'Open Notes and type "Why?"', "Open Notes and tell me what time it is?", "Open https://example.org/?x=5",
])
def test_a_question_elsewhere_does_not_cancel_an_app_request(text):
    assert not reflex.launch_question(text)


@pytest.mark.parametrize("mark", ["?", "？", "؟"])
@pytest.mark.parametrize("quick,installed", [(True, True), (False, True), (False, False)])
def test_bare_launch_question_never_opens_an_app(mark, quick, installed):
    result, actions, prompts = run_launch("Open calculator" + mark, quick=quick, installed=installed)
    assert not actions
    if quick:
        assert result is None and not prompts
    else:
        assert result.status == "ask"


@pytest.mark.parametrize("text", [
    "Open calculator", "Open calculator!", "Open the calculator.",
    "Could you open calculator?", "Can you open calculator？", "Could you open calculator؟",
    "Can you open calculator for me, please?",
    "¿Puedes abrir Calculator?", "Kannst du Calculator öffnen？",
])
@pytest.mark.parametrize("quick", [True, False])
def test_plain_or_polite_request_launches_once(text, quick):
    result, actions, prompts = run_launch(text, quick=quick)
    assert result.status == "done" and actions == ["open calculator"] and not prompts


@pytest.mark.parametrize("text", ["Open calculator", "Open calculator？", "Could you open calculator?"])
@pytest.mark.parametrize("quick", [True, False])
def test_previously_stopped_launch_stays_stopped(text, quick):
    result, actions, prompts = run_launch(text, quick=quick, halted=True)
    assert result.status == "stopped" and not actions and not prompts
