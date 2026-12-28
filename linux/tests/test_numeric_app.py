"""Numeric app names use the exact component sequence. All launches are recorded in memory."""
import pytest

from fake import FakeBrain, FakeServices
from test_edition import Desk
from terp import apps
from terp.desktops import LinuxDesktop
from terp.pilot import Pilot


class VersionDesk(Desk):
    has_numbered = LinuxDesktop.has_numbered


@pytest.fixture(autouse=True)
def synthetic(monkeypatch):
    monkeypatch.setattr(apps, "desktops", lambda: [])
    monkeypatch.setattr(apps, "_omarchy", lambda: False)


def launch(installed, request):
    desk = VersionDesk(installed)
    desk.apps.running = lambda: [next(iter(desk.apps._all.values()))]
    brain = FakeBrain({"do": "open", "app": installed[0]}, {"do": "ask", "say": "Which installed app?"})
    pilot = Pilot(desk, FakeServices(), lambda: brain, lambda web: brain)
    pilot._settle = lambda: None
    result = pilot.run("Open " + request, from_voice=True)
    return desk, result, brain


@pytest.mark.parametrize("left,right", [("2.2", "2.3"), ("2.3", "2.2"), ("42", "142"), ("142", "42"),
                                        ("2.2", "22"), ("22", "2.2"), ("2.12", "21.2"), ("21.2", "2.12")])
def test_exact_numeric_target(left, right):
    wanted, other = "Studio " + left, "Studio " + right
    desk, result, brain = launch((other, wanted), wanted)
    assert desk.did == [wanted] and result.status == "done" and not brain.asked
    single, result, brain = launch((other,), wanted)
    assert single.did == [] and result.status == "ask"
    assert single.apps.find(wanted) is None
    assert not brain.asked


@pytest.mark.parametrize("wanted,other", [("2.2", "2.3"), ("42", "142")])
def test_only_running_neighbor(wanted, other):
    desk = VersionDesk(())
    name = "Studio " + other
    desk.apps.running = lambda: [apps.App("org.example.Editor", name, names=(apps.fold(name),))]
    brain = FakeBrain({"do": "open", "app": name})
    result = Pilot(desk, FakeServices(), lambda: brain, lambda web: brain).run("Open Studio " + wanted)
    assert result.status == "ask" and not brain.asked and desk.did == []


def test_unrelated_numbered_document():
    desk = VersionDesk(("Studio 142",))
    brain = FakeBrain({"do": "ask", "say": "Which folder?"})
    result = Pilot(desk, FakeServices(), lambda: brain, lambda web: brain).run("Open report 42")
    assert brain.asked and result.status == "ask" and desk.did == []


def test_ordinary_aliases():
    for name, spoken in (("Visual Studio Code", "VS Code"), ("Café", "Cafe"), ("Calculator", "gnome-calculator")):
        desk, result, brain = launch((name,), spoken)
        assert desk.did == [name] and result.status == "done" and not brain.asked
