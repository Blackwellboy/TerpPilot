"""A dated personal collection is a source even when the search phrase hasn't arrived yet."""
from urllib.parse import quote_plus

import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, row
from terp import gate, reflex
from terp.pilot import Pilot


SOURCES = ["meeting notes from yesterday", "yesterday's logs", "yesterday’s logs", "meeting notes from Monday",
           "meeting notes from the previous day", "yesterdays logs", "yesterday logs", "last weeks logs"]
TOPICS = [source + suffix for source in SOURCES for suffix in ("", " for Amber Finch")]
GOALS = [prefix + topic for prefix in ("Search ", "Search for ", "Search Google for ", "Find ", "Look up ") for topic in TOPICS]
ASK = {"do": "ask", "say": "Which local collection?"}
WEB = {"do": "think", "needs": "web"}
GO = {"do": "go", "url": "https://www.google.com/search?q=Amber+Finch"}


def setup_pilot(in_browser, *answers):
    screen = FakeScreen([row(1, "field", "Search", web=True)], browser=True,
                        url="https://www.google.com/") if in_browser else FakeScreen([row(1, "text", "Draft")])
    desktop = FakeDesktop(screen)
    planner = FakeBrain(*answers)
    external = []
    pilot = Pilot(desktop, None, lambda: planner, lambda web: external.append(web) or FakeBrain("Not local."),
                  reflex=reflex, gate=gate, approve=lambda q: external.append(q) or False)
    return pilot, planner, external, desktop, screen


@pytest.mark.parametrize("goal", GOALS)
@pytest.mark.parametrize("in_browser", [False, True])
def test_dated_collection_partial_never_launches_search(goal, in_browser):
    pilot, planner, external, desktop, screen = setup_pilot(in_browser, ASK)
    result = pilot.run(goal, quick=True)
    assert not (desktop.did or screen.did or screen.touched or planner.asked or external)
    assert result is None


@pytest.mark.parametrize("goal", GOALS)
@pytest.mark.parametrize("reply", [WEB, GO], ids=["think", "go"])
@pytest.mark.parametrize("clarify", [False, True], ids=["direct", "clarification"])
def test_dated_collection_restricts_planner(goal, reply, clarify):
    pilot, planner, external, desktop, screen = setup_pilot(True, *([ASK, reply] if clarify else [reply]))
    result = pilot.run(goal)
    if clarify:
        assert result.status == "ask" and not (desktop.did or screen.did or external)
        result = pilot.run("the blue one", talk=["user: " + goal, "terp: " + result.say])
    assert not (desktop.did or screen.did or screen.touched or external)
    assert result.status == "ask" and len(planner.asked) == (2 if clarify else 1)


@pytest.mark.parametrize("query,topic", [(f'"{topic}"', topic) for topic in TOPICS] + [
    ("meeting notes templates", "meeting notes templates"),
    ("notes for project alpha", "notes for project alpha"),
    ("local logs for beginners", "local logs for beginners"),
    ("piano notes for beginners", "piano notes for beginners"),
    ("news from yesterday", "news from yesterday"),
    ("NASA photos from yesterday", "NASA photos from yesterday"),
    ("today's calendar date", "today's calendar date"),
    ("today's public library hours", "today's public library hours"),
    ("today's Google Drive outage", "today's Google Drive outage"),
    ("today's piano notes", "today's piano notes"),
])
def test_explicit_public_dated_title_or_generic_topic(query, topic):
    pilot, planner, external, desktop, screen = setup_pilot(False)
    out = pilot.run("Search Google for " + query)
    assert out.status == "done" and not (planner.asked or screen.did or external)
    assert desktop.did == ["go https://www.google.com/search?q=" + quote_plus(topic)]
