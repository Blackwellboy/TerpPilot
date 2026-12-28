"""Only synthetic desktop entries and windows. No real app activation."""
from types import SimpleNamespace
import unicodedata

import pytest

from fake import FakeScreen
from test_edition import Desk
from terp import apps, reflex


PAIRS = [("Всё", "Все"), ("Πότε", "Ποτέ"), ("かくよ", "がくよ"),
         ("कला", "काला"), ("工作笔记测试一", "工作笔记测试二")]


@pytest.fixture(autouse=True)
def synthetic(monkeypatch):
    monkeypatch.setattr(apps, "desktops", lambda: [])
    monkeypatch.setattr(apps, "_omarchy", lambda: False)


@pytest.mark.parametrize("left,right", PAIRS)
def test_exact_and_removed(left, right):
    desk = Desk((right, left))
    other = list(desk.apps._all.values())[0]
    desk.apps.running = lambda: [other]
    for label in (left, unicodedata.normalize("NFD", left)):
        assert desk.apps.find(label).name == left
        desk.open(label)
    assert desk.did == [left, left]
    single = Desk((right,))
    assert single.apps.find(left) is None


@pytest.mark.parametrize("left,right", PAIRS)
def test_spoken_launch(left, right):
    desk = Desk((right, left))
    desk.apps.running = lambda: [list(desk.apps._all.values())[0]]
    steps = reflex.match("Open " + left, desk.s, desk, {"from_voice": True})
    assert steps and steps[0].act == "open"
    desk.open(steps[0]["app"])
    assert desk.did == [left]


@pytest.mark.parametrize("left,right", PAIRS)
def test_window_switch(left, right):
    desk = Desk(())
    wins = [SimpleNamespace(title=right, number=1, app="Editor"),
            SimpleNamespace(title=left, number=2, app="Editor")]
    desk.windows = lambda: wins
    steps = reflex.match("Switch to " + left, FakeScreen([]), desk, {"from_voice": True})
    assert steps and steps[0].act == "window" and steps[0]["window"] == 2
    wins.pop()
    assert not reflex.match("Switch to " + left, FakeScreen([]), desk, {"from_voice": True})
    wins.append(SimpleNamespace(title=right, number=3, app="Editor"))
    assert not reflex.match("Switch to " + right, FakeScreen([]), desk, {"from_voice": True})


def test_keep_ambiguity_and_latin_aliases():
    with pytest.raises(apps.Ambiguous):
        Desk(("工作笔记", "工作笔记")).apps.find("工作笔记")
    assert Desk(("Café",)).apps.find("Cafe").name == "Café"
    assert Desk(("Visual Studio Code",)).apps.find("VS Code").name == "Visual Studio Code"


def test_short_title_requires_exact_non_latin_match():
    desk = Desk(())
    wins = [SimpleNamespace(title="工作台", number=1, app="Editor"),
            SimpleNamespace(title="工作", number=2, app="Editor")]
    desk.windows = lambda: wins
    steps = reflex.match("Switch to 工作", FakeScreen([]), desk, {"from_voice": True})
    assert steps and steps[0].act == "window" and steps[0]["window"] == 2
    wins.pop()
    assert not reflex.match("Switch to 工作", FakeScreen([]), desk, {"from_voice": True})
    wins[0].title = "工作 甲"
    assert not reflex.match("Switch to 工作", FakeScreen([]), desk, {"from_voice": True})
    wins[0].title = "go"
    assert not reflex.match("Switch to go", FakeScreen([]), desk, {"from_voice": True})
