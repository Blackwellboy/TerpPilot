"""A numbered app button keeps its original window, destination and meaning."""
import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, FakeServices, row
from terp.pilot import Pilot


@pytest.mark.parametrize("event", ["url", "title", "value", "hint", "inplace", "newpage", "key", "label",
                                   "dialog", "bundle", "highlight", "unchanged"])
def test_numbered_launcher(event):
    screen = FakeScreen([row(1, "button", "Open", hint="Alpha"), row(2, "button", "Open", hint="Beta")], title="Launcher")
    desk = FakeDesktop(screen)
    brain = FakeBrain({"do": "ask", "say": "Which one?"})

    def emit(what, **more):
        if event == "highlight" and what == "touch":
            screen.swap(2, hint="Other")

    pilot = Pilot(desk, FakeServices(), lambda: brain, lambda web: brain, emit=emit)
    pilot._settle = lambda: None
    assert pilot.run("show numbers").status == "ask"
    assert pilot.chooses("two")
    if event == "newpage":
        screen.url = "https://example.invalid/new"
    elif event == "key":
        screen.key += 1
    elif event == "title":
        screen.title = "Other"
    elif event == "inplace":
        screen.rows[1].hint = "Other"
    elif event == "dialog":
        screen.dialog = ["Other"]
    elif event == "bundle":
        screen.bundle = "org.example.other"
    elif event in ("url", "value", "hint", "label"):
        screen.swap(2, **{event: "Other"})
    result = pilot.run("two")
    assert screen.pressed == ([2] if event == "unchanged" else [])
    assert result.status == ("done" if event == "unchanged" else "fail")
