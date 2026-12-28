"""Reflexes may defer a named media request, but never erase its target."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from terp import reflex  # noqa: E402
from test_reflex import Desk, Screen  # noqa: E402


class Players(Desk):
    def has(self, app):
        return app in {"music", "youtube music", "vlc", "calculator plus"} or super().has(app)

    def is_running(self, app):
        return self.has(app)


@pytest.mark.parametrize("text", [
    "pause in Firefox", "resume in Chrome", "mute in the VLC tab", "play the song in the Music tab",
    "volume up ten in Chromium", "set volume to 40 in Chrome", "turn the volume down in the VLC tab",
    "pause VLC, actually resume it", "mute YouTube Music, actually unmute it",
    "mute System Monitor, actually unmute it",
    "set Calculator PLUS volume to 40, no, turn it to 24", "pause VLC, no, pause it",
    "pause VLC", "mute YouTube Music", "set Calculator PLUS volume to 40",
])
def test_no_global_action_for_a_named_player_or_tab(text):
    assert reflex.match(text, Screen(), Players()) is None


@pytest.mark.parametrize("last,text", [
    ("pause VLC", "no, resume it"), ("mute YouTube Music", "unmute it"),
    ("set Calculator PLUS volume to 40", "no, turn it to 24"), ("set VLC volume to 40", "turn it down"),
    ("set volume to 40 in the VLC tab", "no, 24"), ("set volume to 40 in Chrome", "change it to 24"),
    ("pause Music", "no, resume it"),
])
def test_no_global_action_for_a_named_correction(last, text):
    assert reflex.match(text, Screen(), Players(), {"last": last}) is None


@pytest.mark.parametrize("text,action", [
    ("pause Music", "pause"), ("play Music", "play"), ("resume Music", "play"),
    ("mute Music", "mute"), ("unmute Music", "unmute"), ("turn Music down", "quieter"),
    ("turn Music up a bit", "louder"),
])
def test_music_as_an_app(text, action):
    scoped = [dict(do="pc", act=action, app="music")]
    assert reflex.match(text, Screen(), Players()) == scoped
    assert reflex.match(text, Screen(app="Music"), Desk()) == scoped
    assert reflex.match(text, Screen(app="YouTube Music"), Desk()) == [dict(do="pc", act=action)]


def test_repeated_change_keeps_the_app_on_both_steps():
    assert reflex.match("turn Music down twice", Screen(), Players()) == [dict(do="pc", act="quieter", app="music")] * 2


@pytest.mark.parametrize("text,last,step", [
    ("pause", "play VLC", dict(do="pc", act="pause")),
    ("play the music", "", dict(do="pc", act="play")),
    ("turn the music down", "", dict(do="pc", act="quieter")),
    ("set system volume to 24", "set VLC volume to 40", dict(do="pc", act="volume", to=24)),
    ("no, unmute the computer", "mute YouTube Music", dict(do="pc", act="unmute")),
    ("no, turn it to 24", "volume up 5", dict(do="pc", act="volume", to=24)),
    ("open Calculator Plus", "pause VLC", dict(do="open", app="calculator plus")),
])
def test_unrelated_or_fresh_commands(text, last, step):
    assert reflex.match(text, Screen(), Players(), {"last": last}) == [step]
