"""Synthetic recognizer finals. Exercises the production command path without devices."""
from types import SimpleNamespace

import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, FakeServices, row
from terp import app
from terp.pilot import Pilot


class Installed(set):
    def names(self):
        return sorted(self)


def replay(monkeypatch, case):
    clock = SimpleNamespace(now=100.)
    monkeypatch.setattr(app, "time", SimpleNamespace(monotonic=lambda: clock.now, time=lambda: 1000 + clock.now))
    home = FakeScreen([row(1, "text", "Home")], app="Desktop")
    small = FakeScreen([row(1, "button", "Plus" if case != "no-button" else "Add")], key=2, app="Calculator")
    small.on_press = lambda s, r: s.swap(r.id, selected=True)
    large = FakeScreen([row(1, "text", "Ready")], key=3, app="Calculator Plus")
    desk = FakeDesktop(home, **{"calculator": small, "calculator plus": large})
    desk.apps = Installed(["Calculator", "Calculator Plus"] if case != "unique" else ["Calculator"])
    brain = FakeBrain({"do": "ask", "say": "Which one?"})
    pilot = Pilot(desk, FakeServices(), lambda: brain, lambda web: brain)
    pilot._settle = lambda: None
    a = app.Assistant(SimpleNamespace(settings={}, voice=None, services=None, pilot=pilot, desktop=desk,
                                      wait_pilot=lambda _: pilot, routine=lambda _: None, shut=lambda _: False,
                                      app_names=desk.apps.names, later=lambda *args: None,
                                      remember=lambda *args: None, hush=lambda: None))
    a.open, a.phase = True, "listening"
    a._names()
    a.last_word = clock.now
    events = []

    def drain():
        # Use the real worker. Finish its queued callbacks before advancing the fake clock.
        for _ in range(20):
            if not a.job and a._line.empty():
                break
            fn, args, kwargs = a._line.get(timeout=3)
            fn(*args, **kwargs)
        assert not a.job and a._line.empty()
        events.append((clock.now, desk.did + small.did + large.did + home.did, len(brain.asked)))

    if case == "typed":
        a.said("Open Calculator")
    else:
        a._captured("Open Calculator Plus" if case == "long" else "Open Calculator", True, 99.)
    drain()
    if case in ("split", "no-button", "slow-final"):
        clock.now = 100.4
        if case == "slow-final":
            a._voice_is("hearing", clock.now + 1000)
            a._captured("Pl", False, 100.4)
            clock.now = 101.6
            a._tick()
            drain()
        a._captured("Plus", True, 100.4)
        drain()
    elif case in ("mute", "supersede", "stop-preview", "unfinished"):
        clock.now = 100.2
        if case == "mute":
            a._mute(True)
            a._mute(False)
        elif case == "supersede":
            a.said("Open Calculator Plus")
        elif case == "stop-preview":
            a._captured("Stop.", False, clock.now)
        else:
            a._captured("Pl", False, clock.now)
            clock.now = 107.
            a._tick()
            a._voice_is("listening", 1107.)
            a._captured("", True, 100.2)
        drain()
    elif case == "stop":
        clock.now = 100.01
        a._captured("Stop.", True, clock.now)
        drain()
    clock.now = max(103., clock.now + 1.)
    a._tick()
    drain()
    clock.now += 1.
    a._tick()
    drain()
    return events


@pytest.mark.parametrize("case", ["split", "no-button", "slow-final", "stop", "short", "long", "unique", "typed",
                                  "mute", "supersede", "stop-preview", "unfinished"])
def test_only_the_intended_installed_name_opens(monkeypatch, case):
    events = replay(monkeypatch, case)
    if case in ("unique", "typed", "long"):
        assert events[0][1] == ["open calculator plus" if case == "long" else "open calculator"]
    else:
        assert events[0][1] == []
    if case == "slow-final":
        assert events[1][1] == []
    expected = [] if case in ("stop", "mute", "stop-preview", "unfinished") else [
        "open calculator" if case in ("short", "unique", "typed") else "open calculator plus"
    ]
    assert events[-1][1] == expected
    assert all(not asked for _, _, asked in events)
