"""No browser, network or developer account. Inspect the actual Pilot sinks."""
import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, row
from terp.pilot import Pilot


@pytest.mark.parametrize("question,answer", [
    ("Which app should I open?", "Google Messages"),
    ("Which document?", "Google payroll.pdf"),
])
@pytest.mark.parametrize("state", ["normal", "failed", "stopped"])
@pytest.mark.parametrize("route", ["native", "google", "other"])
def test_google_answer(question, answer, state, route):
    address = {"native": "", "google": "https://www.google.com/", "other": "https://example.invalid/"}[route]
    screen = FakeScreen([row(1, "field", "Search", web=True)] if address else [],
                        browser=bool(address), url=address)
    desk = FakeDesktop(screen)
    ask = {"do": "ask", "say": question}
    planner = FakeBrain(ask)
    web = []
    pilot = Pilot(desk, None, lambda: planner, lambda online: web.append(online) or planner)
    pilot._settle = lambda: None
    goal = "Please help me choose the right one"
    assert pilot.run(goal).status == "ask"
    talk = ["user: " + goal, "terp: " + question]
    if state == "failed":
        planner.answers = [{"do": "fail", "say": "Please try again."}]
        assert pilot.run("the blue one", talk=talk).status in ("fail", "unproven", "error")
    elif state == "stopped":
        pilot.halt()
        assert pilot.run(answer, armed=True, talk=talk).status == "stopped"
    assert pilot.run("Google", quick=True, talk=talk) is None
    assert not (desk.did or screen.did or web or screen.touched)
    planner.answers = [{"do": "think", "needs": "web"}, "Should not get here"]
    result = pilot.run(answer, talk=talk)
    assert answer in planner.asked[-1] and question in planner.asked[-1]
    assert not (desk.did or screen.did or screen.touched or web)
    assert result.status == "ask"
    assert pilot.run("Search YouTube for piano lessons", talk=talk).status == "done"
    assert desk.did == ["go https://www.youtube.com/results?search_query=piano+lessons"]


@pytest.mark.parametrize("text,query", [
    ("Google coffee prices", "coffee+prices"),
    ("Google payroll.pdf", "payroll.pdf"),
    ("Search Google for piano lessons", "piano+lessons"),
])
def test_fresh_command(text, query):
    desk = FakeDesktop(FakeScreen([]))
    brain = FakeBrain()
    pilot = Pilot(desk, None, lambda: brain, lambda online: brain)
    assert pilot.run(text).status == "done"
    assert desk.did == ["go https://www.google.com/search?q=" + query]
    assert not brain.asked


@pytest.mark.parametrize("step", [
    {"do": "go", "url": "https://example.invalid/lookup?q=payroll.pdf"},
    {"do": "type", "text": "payroll.pdf"},
    {"do": "set", "id": 1, "value": "payroll.pdf"},
    {"do": "key", "keys": "enter"},
])
def test_answer_cannot_fall_back_to_a_browser(step):
    screen = FakeScreen([row(1, "field", "Search", web=True)], browser=True, url="https://www.google.com/")
    desk = FakeDesktop(screen)
    brain = FakeBrain({"do": "ask", "say": "Which document?"}, step)
    pilot = Pilot(desk, None, lambda: brain, lambda web: pytest.fail("unexpected thinker"))
    assert pilot.run("Please help me choose the right one").status == "ask"
    talk = ["user: Help me choose", "terp: Which document?"]
    assert pilot.run("Google payroll.pdf", talk=talk).status == "ask"
    assert "Google payroll.pdf" in brain.asked[-1]
    assert not (desk.did or screen.did or screen.touched)


def test_answer_can_still_choose_native_app():
    screen = FakeScreen([])
    desk = FakeDesktop(screen, apps=("Google Messages",))
    brain = FakeBrain({"do": "ask", "say": "Which app should I open?"},
                      {"do": "open", "app": "Google Messages"}, {"do": "done", "say": "Opened."})
    pilot = Pilot(desk, None, lambda: brain, lambda web: pytest.fail("unexpected thinker"))
    pilot._settle = lambda: None
    assert pilot.run("Please help me choose the right one").status == "ask"
    pilot.run("Google Messages", talk=["user: Choose", "terp: Which app should I open?"])
    assert desk.did == ["open Google Messages"]
    assert not (screen.did or screen.touched)


def test_an_explicit_search_can_replace_the_pending_request():
    desk = FakeDesktop(FakeScreen([]))
    planner = FakeBrain({"do": "ask", "say": "Which document?"})
    pilot = Pilot(desk, None, lambda: planner, lambda web: pytest.fail("unexpected thinker"))
    assert pilot.run("Help me choose the right one").status == "ask"
    result = pilot.run("Search Google for piano lessons", talk=["user: Help me choose", "terp: Which document?"])
    assert result.status == "done"
    assert desk.did == ["go https://www.google.com/search?q=piano+lessons"]
    assert len(planner.asked) == 1
