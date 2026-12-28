"""Real resolver and Pilot with an in-memory catalog. No host scan or process start."""
import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, FakeServices, row
from terp import apps as A
from terp.desktops import LinuxDesktop
from terp.pilot import Pilot


class Desk(FakeDesktop):
    has = LinuxDesktop.has
    _of = LinuxDesktop._of
    _open = LinuxDesktop._open
    open = LinuxDesktop.open
    open_identified = LinuxDesktop.open_identified

    def __init__(self, names):
        super().__init__(FakeScreen([row(1, "text", "Home")], app="Desktop"))
        self.apps = A.Apps()
        self.apps.refresh = lambda *a, **kw: None
        self.apps._defaults_stamp = lambda: ()
        self.apps.places = lambda: {}
        self.apps.start = self.record
        for i, name in enumerate(names):
            key = "org.gnome.Calculator" if name == "Calculator" else f"org.example.Item{i}"
            exe = "gnome-calculator" if name == "Calculator" else f"unit{i}"
            app = A.App(key, name, names=(A.fold(name),), exec=[exe])
            self.apps._all[key.lower()] = app
            self.apps._programs[exe] = [app]

    def record(self, target, token):
        self.did.append(target.name)
        return target

    def _wait(self, target, before):
        self.front = FakeScreen([], app=target.name, title=target.name, key=2, bundle=target.id)
        return self.front

    check = lambda self: None
    stack = lambda self: []
    _ids = lambda self: set()
    _token = lambda self, app: ""


base = ("Calculator",)
variants = ("Calculator", "Calculator Plus", "Calculator Pro", "Calculator Dev")


@pytest.mark.parametrize("names,goal,expected", [
    (base, "Calculator Plus", None),
    (base, "Calculator Pro", None),
    (base, "Calculator Dev", None),
    (base, "Calculator", "Calculator"),
    (base, "Calculator+", None),
    (base, "Calculator Plus app", None),
    (base, "gnome-calculator", "Calculator"),
    ((), "Calculator Plus", None),
    (variants, "Calculator", "Calculator"),
    (variants, "Calculator+", "Calculator Plus"),
    (("Calculator", "Calculator+"), "Calculator Plus", "Calculator+"),
    (("Visual Studio",), "Visual Studio Code", None),
    (("Visual Studio Code",), "Visual Studio Code", "Visual Studio Code"),
    (variants, "Calculator Plus", "Calculator Plus"),
    (variants, "Calculator Pro", "Calculator Pro"),
    (variants, "Calculator Dev", "Calculator Dev"),
    (("Calculator Pro",), "Calculator Plus", None),
    (("Calculator Plus",), "Calculator Pro", None),
    (("Calculator Pro", "Calculator Dev"), "Calculator Plus", None),
    (("Scientific Calculator",), "Scientific Calculator Plus", None),
    (("Visual Studio Code",), "VS Code", "Visual Studio Code"),
    (("LibreOffice Calc",), "Calc", "LibreOffice Calc"),
    (("LibreOffice Calc",), "Calculator Plus", None),
    (("Calculator", "LibreOffice Calc"), "Calc", "LibreOffice Calc"),
    (("Calculator", "LibreOffice Calc"), "Calc Plus", None),
])
def test_variant(monkeypatch, names, goal, expected):
    monkeypatch.setattr(A, "desktops", lambda: [])
    monkeypatch.setattr(A, "_omarchy", lambda: False)
    desk = Desk(names)
    strict, loose = [getattr(desk.apps.find(goal, loose=x), "name", None) for x in (False, True)]
    brain = FakeBrain({"do": "ask", "say": "Which app?"})
    pilot = Pilot(desk, FakeServices(), lambda: brain, lambda web: brain)
    pilot._settle = lambda: None
    outcome = pilot.run("Open " + goal, from_voice=True)
    assert desk.did == ([expected] if expected else [])
    assert strict == loose == expected
    assert outcome.status == "done" if expected else outcome.status != "done"


@pytest.mark.parametrize("suggested", ["Calculator Plus", "Calculator", "gnome-calculator"])
def test_planner_cannot_drop_requested_suffix(monkeypatch, suggested):
    monkeypatch.setattr(A, "desktops", lambda: [])
    monkeypatch.setattr(A, "_omarchy", lambda: False)
    desk = Desk(base)
    brain = FakeBrain({"do": "open", "app": suggested}, {"do": "ask", "say": "Which app?"})
    pilot = Pilot(desk, FakeServices(), lambda: brain, lambda web: brain)
    pilot._settle = lambda: None
    outcome = pilot.run("Open Calculator Plus", from_voice=True)
    assert not brain.asked
    assert desk.did == []
    assert outcome.status != "done"


@pytest.mark.parametrize("app,utterance", [
    ("Calculator", "Calculator Plus"), ("Calculator", "Calculator Pro"),
    ("Visual Studio", "Visual Studio Code"), ("Calendar", "Calendar 2"),
    ("Google Chrome", "Google Chrome Beta"), ("Calculator", "Calculator and"),
])
def test_exact_spelling_cannot_consume_more_words(app, utterance):
    from terp.voice.ears import mend
    for text in (utterance, utterance.lower()):
        assert mend("Open " + text, [app]).casefold() == "open " + utterance.casefold()


@pytest.mark.parametrize("installed", [False, True])
def test_voice_to_dispatch_cannot_shorten_a_missing_edition(monkeypatch, installed):
    from types import SimpleNamespace
    from terp.voice.ears import Ears
    monkeypatch.setattr(A, "desktops", lambda: [])
    monkeypatch.setattr(A, "_omarchy", lambda: False)
    desk = Desk(variants if installed else base)
    brain = FakeBrain({"do": "open", "app": "Calculator"})
    pilot = Pilot(desk, FakeServices(), lambda: brain, lambda web: brain)
    pilot._settle = lambda: None
    ears = Ears(lambda *args: None)
    ears.expect(desk.apps.names())
    ears.model = SimpleNamespace(read=lambda *_: "Open Calculator Plus.")
    heard = ears._words(None)
    assert heard == "Open Calculator Plus."
    result = pilot.run(heard, from_voice=True)
    assert not brain.asked
    assert result.status == ("done" if installed else "ask")
    assert desk.did == (["Calculator Plus"] if installed else [])
