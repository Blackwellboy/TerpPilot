"""Exercise the actual selection and dispatch paths without a sound server or desktop."""
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from terp.core import Trouble, Unsure  # noqa: E402
from terp.services import sound  # noqa: E402
from terp.services.players import HEAD, PLAYER, Players  # noqa: E402
from terp.services.system import System  # noqa: E402


class Sessions:
    def __init__(self, *apps):
        self.sessions = {HEAD + str(i): [app, entry, state, i] for i, (app, entry, state) in enumerate(apps, 1)}
        self.calls = []

    def names(self):
        return list(self.sessions)

    def session(self, dest):
        return self.sessions[dest] if dest in self.sessions else next(x for x in self.sessions.values() if dest == f":1.{x[3]}")

    def pid(self, dest):
        return self.session(dest)[3]

    def all(self, dest, path, iface, **kw):
        app, entry, state, _ = self.session(dest)
        return dict(PlaybackStatus=state) if iface == PLAYER else dict(Identity=app, DesktopEntry=entry)

    def call(self, dest, path, method, sig="", args=(), **kw):
        if method.endswith(".GetNameOwner"):
            return f":1.{self.pid(args[0])}"
        row = self.session(dest)
        command = method.rsplit(".", 1)[1]
        self.calls.append((row[3], command))
        row[2] = "Playing" if command == "Play" else "Paused"


class Mixer:
    def __init__(self, *apps):
        self.rows = {str(i): sound.Stream(str(i), name, binary, i, 50, False, False) for i, (name, binary) in enumerate(apps, 1)}
        self.calls = []

    def streams(self):
        return list(self.rows.values())

    def stream_mute(self, stream, on):
        row = self.rows[stream.id]
        self.calls.append((row.pid, "mute", on))
        self.rows[row.id] = replace(row, muted=on)

    def stream_louder(self, stream, to):
        row = self.rows[stream.id]
        self.calls.append((row.pid, "volume", to))
        self.rows[row.id] = replace(row, volume=to)


def machine(bus, mixer, monkeypatch):
    monkeypatch.setattr(sound, "_children", lambda _: set())
    pc = object.__new__(System)
    pc.practice, pc.players, pc.speaker = False, Players(bus), sound.Sound()
    pc.speaker._back = mixer
    pc.undo = []
    pc.keep, pc._wait = pc.undo.append, lambda good, _: good()
    return pc


@pytest.mark.parametrize("verb, state, command", [
    ("pause", "Playing", "Pause"), ("resume", "Paused", "Play"), ("play", "Stopped", "Play"),
])
def test_display_name_wins_over_another_players_entry_and_focus(monkeypatch, verb, state, command):
    bus = Sessions(("YouTube Music", "org.other.music", state), ("Music", "org.gnome.rhythmbox", state))
    pc = machine(bus, Mixer(), monkeypatch)
    pc.do(verb, {"app": "Music"}, SimpleNamespace(pid=1))
    assert bus.calls == [(2, command)]


@pytest.mark.parametrize("wanted, other", [
    ("Music", "YouTube Music"), ("Ripple Audio", "Ripple Video"), ("Calculator Plus", "Calculator"),
    ("Music 2.3", "Music 2.2"), ("Player 42", "Player 142"), ("Music", "Musical"),
    ("Skylark", "Skylark Studio"), ("Music", "Music Plus"), ("Player 42", "Player 42 Beta"),
])
def test_a_missing_app_does_not_direct_another(monkeypatch, wanted, other):
    bus, mixer = Sessions((other, "org.demo.player", "Playing")), Mixer((other, "demo"))
    pc = machine(bus, mixer, monkeypatch)
    for action in ("pause", "mute"):
        with pytest.raises(Trouble):
            pc.do(action, {"app": wanted})
    assert not bus.calls and not mixer.calls


def test_silent_target_and_named_volume(monkeypatch):
    bus = Sessions(("Music", "music", "Paused"), ("YouTube Music", "youtube-music", "Playing"))
    mixer = Mixer(("YouTube Music", "youtube-music"))
    pc = machine(bus, mixer, monkeypatch)
    with pytest.raises(Trouble):
        pc.do("quieter", {"app": "Music", "by": 10})
    assert not mixer.calls
    mixer = pc.speaker._back = Mixer(("YouTube Music", "music"), ("Music", "org.gnome.Music"))
    pc.do("louder", {"app": "Music", "by": 10})
    assert mixer.calls == [(2, "volume", 60)]
    assert mixer.rows["1"].volume == 50


def test_an_entry_does_not_turn_a_different_music_app_into_the_missing_one(monkeypatch):
    bus = Sessions(("YouTube Music", "org.other.music", "Playing"))
    mixer = Mixer(("YouTube Music", "music"))
    pc = machine(bus, mixer, monkeypatch)
    for action in ("pause", "mute"):
        with pytest.raises(Trouble):
            pc.do(action, {"app": "Music"})
    assert not bus.calls and not mixer.calls


def test_cannot_claim_louder_if_unmute_did_not_work(monkeypatch):
    mixer = Mixer(("Music", "music"))
    mixer.rows["1"] = replace(mixer.rows["1"], muted=True)
    mixer.stream_mute = lambda *_: None
    pc = machine(Sessions(), mixer, monkeypatch)
    with pytest.raises(Trouble):
        pc.do("louder", {"app": "Music", "by": 10})


def test_alias_and_multiple_streams_of_one_program(monkeypatch):
    bus = Sessions(("VLC media player", "org.videolan.vlc", "Playing"), ("Music", "music", "Playing"))
    mixer = Mixer(("VLC media player", "vlc"), ("VLC media player", "vlc"), ("Music", "gnome-music"))
    pc = machine(bus, mixer, monkeypatch)
    pc.do("mute", {"app": "vlc"})
    assert mixer.calls == [(1, "mute", True), (2, "mute", True)]
    pc.do("pause", {"app": "vlc"})
    assert bus.calls == [(1, "Pause")]
    pc.do("pause", {})
    assert bus.calls[-1] == (2, "Pause")


def test_same_display_name_different_apps(monkeypatch):
    bus = Sessions(("Music", "org.gnome.Music", "Playing"), ("Music", "org.other.Music", "Playing"))
    mixer = Mixer(("Music", "gnome-music"), ("Music", "other-music"))
    pc = machine(bus, mixer, monkeypatch)
    for action in ("pause", "mute"):
        with pytest.raises(Trouble):
            pc.do(action, {"app": "Music"})
    assert not bus.calls and not mixer.calls


@pytest.mark.parametrize("replace_owner", [False, True])
def test_player_after_selection(monkeypatch, replace_owner):
    bus = Sessions(("Music", "music", "Playing"), ("YouTube Music", "youtube-music", "Playing"))
    pc = machine(bus, Mixer(), monkeypatch)
    front = SimpleNamespace(pid=1, bundle="")
    choose = pc.players.choose

    def shifted(*args):
        result = choose(*args)
        front.pid = 2
        if replace_owner:
            bus.sessions[HEAD + "1"] = ["Notes", "notes", "Playing", 3]
        return result

    monkeypatch.setattr(pc.players, "choose", shifted)
    if replace_owner:
        with pytest.raises(Trouble):
            pc.do("pause", {"app": "Music"}, front)
        assert not bus.calls
    else:
        pc.do("pause", {"app": "Music"}, front)
        assert bus.calls == [(1, "Pause")]


@pytest.mark.parametrize("action", ["mute", "quieter"])
def test_no_false_success_when_stream_disappears(monkeypatch, action):
    mixer = Mixer(("Music", "music"))
    pc = machine(Sessions(), mixer, monkeypatch)
    mixer.stream_mute = mixer.stream_louder = lambda *_: mixer.rows.clear()
    with pytest.raises(Unsure):
        pc.do(action, {"app": "Music", "by": 10})
    assert not pc.undo


@pytest.mark.parametrize("when", ["before", "undo"])
def test_stream_number_is_recycled(monkeypatch, when):
    mixer = Mixer(("Music", "music"))
    pc = machine(Sessions(), mixer, monkeypatch)
    read = mixer.streams

    def recycle():
        mixer.rows["1"] = replace(mixer.rows["1"], app="Podcast", binary="podcast", pid=4)

    if when == "before":
        def switched():
            rows = read()
            recycle()
            return rows
        mixer.streams = switched
        with pytest.raises(Trouble):
            pc.do("mute", {"app": "Music"})
        assert not mixer.calls
    else:
        pc.do("mute", {"app": "Music"})
        recycle()
        pc.undo[-1]()
        assert mixer.calls == [(1, "mute", True)]
