"""Check the final browser and planner calls, including searches already in a browser."""
from urllib.parse import quote_plus

import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, row
from terp import gate, reflex
from terp.pilot import Pilot


def route(text, quick, destination, reply=None):
    address = {"draft": "", "google": "https://www.google.com/", "other": "https://search.invalid/"}[destination]
    control = row(1, "field", "Search", web=True) if address else row(1, "text", "Draft")
    screen = FakeScreen([control], browser=bool(address), url=address)
    desktop = FakeDesktop(screen)
    planner = FakeBrain(reply or {"do": "ask", "say": "Which local source should I use?"})
    approvals, thinkers = [], []
    pilot = Pilot(desktop, None, lambda: planner, lambda web: thinkers.append(web) or planner,
                  reflex=reflex, gate=gate, approve=lambda q: approvals.append(q) or False)
    result = pilot.run(text, quick=quick)
    assert not (approvals or screen.touched or thinkers)
    return result, desktop.did, screen.did, planner.asked


@pytest.mark.parametrize("quick", [True, False])
@pytest.mark.parametrize("destination", ["draft", "google", "other"])
@pytest.mark.parametrize("text", [
    "Search for Amber Finch in the current tab",
    "Search Google for Amber Finch in this tab",
    "Search Google for Amber Finch in the downloaded PDFs",
    'Search for "Amber Finch" in my notes tab',
    "Google Amber Finch in my invoice archive",
    "Search Google for Amber Finch in my OneDrive",
    "Search Google for the PDFs I downloaded for Amber Finch",
    "Search Google for Amber Finch in the notes I jotted down",
    "Search Google for Amber Finch in Apple Notes",
    "Search Google for Amber Finch in Apple Mail",
    "Search Google for Amber Finch in Gmail",
    "Search on Google for Amber Finch in Gmail",
    "Search in Google for Amber Finch in Gmail",
    "Search Google for Amber Finch in this page",
    "Search Google for Amber Finch in saved notes in relational databases",
    "Search Google for Amber Finch in private notes",
    "Google Amber Finch in the notes I recently took",
    "Search Google for Amber Finch in the notes I typed yesterday",
    "Search Google for Amber Finch in the downloaded files",
    "Google Amber Finch in the Downloads folder",
    "Search Google for Amber Finch in the files I have just downloaded",
    "Search Google for Amber Finch in the clipboard",
    "Google Amber Finch in this folder",
    "Search for Amber Finch in my downloaded PDFs",
    "Search for Amber Finch in my saved passwords",
    "Search for Amber Finch in my photos from yesterday",
    "Search for Amber Finch in my Gmail",
    "Search for Amber Finch in my Dropbox",
    "Search for Amber Finch in this conversation",
    'Search for "Amber Finch" in my personal notes',
])
def test_scoped_search_never_enters_a_browser(text, destination, quick):
    result, navigation, edits, prompts = route(text, quick, destination)
    assert not navigation and not edits
    if quick:
        assert result is None and not prompts
    else:
        assert result.status == "ask"
        assert len(prompts) <= 1


@pytest.mark.parametrize("quick", [True, False])
@pytest.mark.parametrize("destination", ["draft", "google", "other"])
@pytest.mark.parametrize("query,expected", [
    ('"here for Amber Finch"', "here for Amber Finch"),
    ("'Amber Finch in my Dropbox'", "Amber Finch in my Dropbox"),
    ("‘Amber Finch in private notes’", "Amber Finch in private notes"),
    ('"Amber Finch in the downloaded files"', "Amber Finch in the downloaded files"),
    ("photos from the moon", "photos from the moon"),
    ("tips on Finder", "tips on Finder"),
    ('"Amber Finch in the current tab"', "Amber Finch in the current tab"),
    ("filters in Apple Mail", "filters in Apple Mail"),
    ("filters in Gmail", "filters in Gmail"),
    ("filtering in Gmail", "filtering in Gmail"),
    ("metadata in PDF files", "metadata in PDF files"),
    ("indexing in relational databases", "indexing in relational databases"),
    ("hotels in my area", "hotels in my area"),
    ("indexing in databases", "indexing in databases"),
    ("lunch in Dolphin Bay", "lunch in Dolphin Bay"),
])
def test_public_search_preserves_the_complete_topic(query, expected, destination, quick):
    result, navigation, edits, prompts = route("Search Google for " + query, quick, destination)
    assert result.status == "done" and not prompts
    if destination == "google":
        assert not navigation and edits == ["set Search=" + expected, "key enter"]
    else:
        assert navigation == ["go https://www.google.com/search?q=" + quote_plus(expected)] and not edits


@pytest.mark.parametrize("quick", [False, True])
@pytest.mark.parametrize("prefix", ["on", "in"])
def test_public_engine_before_mail_topic(prefix, quick):
    result, navigation, edits, prompts = route(f"Search {prefix} Google for filtering in Gmail", quick, "google")
    assert result.status == "done" and not navigation and not prompts
    assert edits == ["set Search=filtering in Gmail", "key enter"]


@pytest.mark.parametrize("text", [
    "Search for Amber Finch in my personal notes",
    "Search the notes I took yesterday for Project Canary",
    "Search the files I downloaded for budget",
    'Search for "Amber Finch" in this folder',
    "Search in the search box for Amber Finch in my notebooks",
    "Search Google for Amber Finch in the current tab",
    "Find Amber Finch in my notes",
    "Look up Amber Finch in my downloaded files",
])
@pytest.mark.parametrize("reply", [
    {"do": "go", "url": "https://www.google.com/search?q=Amber+Finch"},
    {"do": "think", "needs": "web"},
    [{"do": "set", "id": 1, "value": "Amber Finch"}, {"do": "key", "keys": "enter"}],
    {"do": "key", "keys": "ctrl+l"},
])
def test_scoped_search_cannot_turn_into_a_web_search_in_the_planner(text, reply):
    result, navigation, edits, prompts = route(text, False, "google", reply)
    assert not navigation and not edits and len(prompts) == 1
    assert result.status == "ask" and "local" in result.say.lower()


def test_local_search_can_still_use_a_native_search_field():
    screen = FakeScreen([row(1, "field", "Search")], app="Notes")
    desktop = FakeDesktop(screen)
    planner = FakeBrain([{"do": "set", "id": 1, "value": "Amber Finch"}, {"do": "answer", "say": "Look here."}])
    pilot = Pilot(desktop, None, lambda: planner, None, reflex=reflex, gate=gate)
    pilot.run("Search for Amber Finch in my personal notes")
    assert not desktop.did and screen.did == ["set Search=Amber Finch"]


@pytest.mark.parametrize("reply", [
    {"do": "go", "url": "https://www.google.com/search?q=Amber+Finch"},
    {"do": "think", "needs": "web"},
    {"do": "type", "text": "Amber Finch"},
    {"do": "set", "id": 2, "value": "Amber Finch"},
    [{"do": "set", "id": 1, "value": "Amber"}, {"do": "set", "id": 2, "value": "Finch"}],
    {"do": "key", "keys": "ctrl+l"},
])
def test_local_search_stays_local_after_a_clarification(reply):
    screen = FakeScreen([row(1, "field", "Search", web=True), row(2, "field", "Name", web=True)],
                        browser=True, url="https://www.google.com/")
    desktop = FakeDesktop(screen)
    ask = {"do": "ask", "say": "Which notebook?"}
    planner = FakeBrain(ask, reply)
    web, approvals = [], []
    pilot = Pilot(desktop, None, lambda: planner, lambda use_web: web.append(use_web) or planner,
                  reflex=reflex, gate=gate, approve=lambda q: approvals.append(q) or False)
    goal = "Search for Amber Finch in my notes"
    assert pilot.run(goal).status == "ask"
    talk = ["user: " + goal, "terp: Which notebook?"]
    assert pilot.run("the blue", quick=True, talk=talk) is None
    pilot.halt()
    assert pilot.run("the blue one", armed=True, talk=talk).status == "stopped"
    result = pilot.run("the blue one", talk=talk)
    assert not (desktop.did or screen.did or screen.touched or web or approvals)
    assert result.status == "ask" and "local" in result.say.lower() and len(planner.asked) == 2
    assert pilot.run("Search YouTube for piano lessons", talk=talk).status == "done"
    assert desktop.did == ["go https://www.youtube.com/results?search_query=piano+lessons"]
    # A successful new command has ended the local question.
    planner.answers = [{"do": "think", "needs": "web"}, "Public forecast."]
    pilot.run("What is the weather forecast for London?", talk=talk)
    assert web == [True]
    assert "Amber Finch" not in planner.asked[-1] and "Which notebook?" not in planner.asked[-1]


def test_web_search_gets_only_its_own_recent_conversation():
    from types import SimpleNamespace
    from fake import FakeServices
    from terp.app import Assistant, Next

    services = FakeServices()
    services.facts = lambda: "Private note: synthetic lilac"
    planner = FakeBrain(*[{"do": "think", "needs": n} for n in ("web", "web", "nothing", "web")])
    online = FakeBrain("Cloudy in London.", "Rain tomorrow.", "Clear.")
    offline = FakeBrain("Private response.")
    pilot = Pilot(FakeDesktop(FakeScreen([])), services, lambda: planner, lambda web: online if web else offline,
                  reflex=reflex, gate=gate)
    assistant = Assistant(SimpleNamespace(settings={}, pilot=pilot, voice=None, services=None, later=lambda *a: None, remember=None))
    assistant.talk_ = ["user: Search for Amber Finch in my notes", "terp: Which notebook?", "user: the blue one", "terp: Done"]

    def turn(goal):
        result = pilot.run(goal, talk=assistant.talk_)
        assert result.status == "answer"
        assistant._remember(Next(goal), result, "", False)

    turn("What is the weather forecast for London?")
    turn("And tomorrow?")
    assert "London" in online.asked[1] and "Cloudy" in online.asked[1]
    turn("What should I pack?")
    assert "synthetic lilac" in offline.asked[0] and "the blue one" in offline.asked[0]
    turn("What is the forecast for Madrid?")
    assert "London" not in online.asked[-1] and "Private response" not in online.asked[-1]
    for prompt in online.asked:
        assert all(word not in prompt for word in ("Amber Finch", "blue one", "notebook", "lilac"))
