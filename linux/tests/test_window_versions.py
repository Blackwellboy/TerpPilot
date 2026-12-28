"""Switch to the requested window, never to another version sharing its title prefix."""
from types import SimpleNamespace

import pytest

from fake import FakeScreen
from test_edition import Desk
from terp import apps, reflex


@pytest.mark.parametrize("left,right", [("42", "142"), ("2.2", "2.3"), ("2.2", "22"),
                                        ("2.2", "2.2.1"), ("42", "42.1"), ("2.2", "2.2.12")])
def test_numbered_windows(monkeypatch, left, right):
    monkeypatch.setattr(apps, "desktops", lambda: [])
    monkeypatch.setattr(apps, "_omarchy", lambda: False)
    desk = Desk(())
    wins = [SimpleNamespace(title="Studio " + right, number=1, app="Editor"),
            SimpleNamespace(title="Studio " + left + " - Notebook", number=2, app="Editor")]
    desk.windows = lambda: wins

    def switch():
        return reflex.match("Switch to Studio " + left, FakeScreen([]), desk, {"from_voice": True})

    steps = switch()
    wins.pop()
    missing = switch()
    assert not missing
    assert steps and steps[0].act == "window" and steps[0]["window"] == 2


def test_window_version_inside_title():
    desk = Desk(())
    wins = [SimpleNamespace(title="Notebook - 12.2.2", number=1, app="Editor"),
            SimpleNamespace(title="Notebook - 2.2 final", number=2, app="Editor")]
    desk.windows = lambda: wins
    assert reflex._window("2.2", desk) == 2
    wins.append(SimpleNamespace(title="Another 2.2", number=3, app="Editor"))
    assert reflex._window("2.2", desk) is None
    wins.pop()
    wins.pop()
    assert reflex._window("2.2", desk) is None
    wins[0].app = "Studio 2.2"
    assert reflex._window("Studio 2.2", desk) == 1
