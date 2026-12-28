"""Hearing and talking, without a microphone, a loudspeaker or a model. With real sound: lab/voice.py"""
import contextlib
import hashlib
import http.server
import io
import json
import sys
import tarfile
import threading
import time
import wave
from pathlib import Path
from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")

from terp import core
from terp.voice import aloud, check, ears, mic, models, talk, tongue


# ---- when is a sentence over ----

@pytest.mark.parametrize("text", ["Stop.", "Yes.", "Undo that.", "Open Firefox.", "What time is it?", "Turn it up.", "Play the next song.", "Send it to Priya.", "What's that for?", "Log in."])
def test_done_soon(text):
    assert ears.patience(text) <= .7


def test_a_comma_after_a_short_command():
    assert ears.patience("Send it now,") >= 1.1
    assert ears.patience("Send it now.") == .7  # can authorize a pending Send
    assert ears.patience("Stop,") == .3


@pytest.mark.parametrize("text", ["Send it to the", "Open the mail and", "Remind me", "Search for", "Write a message to Priya that says", "Set a timer", "Tell Omar", "I want to,", "Rename the file"])
def test_more_to_come(text):
    assert ears.patience(text) >= 1.1


@pytest.mark.parametrize("text", ["I want you.", "Can you?", "How about?", "Could you please…", "Would you mind?",
                                  "Are you able to find?", "A specific.", "12 gig GPU instead of just doing a basic",
                                  "Play a song by.", "Can you play music by?", "Remind me tomorrow."])
def test_pause_before_a_request(text):
    assert 1.5 < ears.patience(text) <= 2


@pytest.mark.parametrize("text", ["I want you to open Notes.", "Can you open Notes?", "How about tomorrow?", "Type I want you.", "Cancel!",
                                  "Are you able to find a specific GPU?", "Remind me tomorrow to find a specific GPU.",
                                  "Remind me tomorrow to learn BASIC.", "Open Basic.", "Type a specific.",
                                  "Play.", "Play music.", "Play a song by Adele.", "Who is this song by?", "Who’s it by?", "When is it due by?",
                                  "Would you mind pausing that?", "Remind me tomorrow to call Ada.", "Type play music by."])
def test_complete_requests_stay_quick(text):
    assert ears.patience(text) <= .7


@pytest.mark.parametrize("text", ["Thank you.", "Thanks for watching!", "[Music]", "(static)", "you", "Mm-hmm.", "Uh, um.", "...", "♪ la la ♪", "Subtitles by the Amara.org community"])
def test_nothing_was_said(text):
    assert ears.tidy(text) == ""


@pytest.mark.parametrize("text", ["No.", "Yes.", "Okay.", "Thank you, now open the mail.", "Stop.", "You can close it."])
def test_something_was_said(text):
    assert ears.tidy(text) == text


def test_stuck_model():
    assert ears.tidy("go go go go go go go go") == "go"


@pytest.mark.parametrize("heard, meant", [("Top.", "Stop."), ("And do that.", "Undo that."), ("Go to git hub to morrow", "Go to GitHub tomorrow"), ("Scroll to the top.", "Scroll to the top.")])
def test_misheard(heard, meant):
    assert ears.tidy(heard) == meant


# ---- names ----

NAMES = ears.names_of(["Obsidian", "GitHub - Mozilla Firefox", "Kubek", "Claude", "Priya Nair", "Save", "KeePassXC", "12"])


@pytest.mark.parametrize("heard, meant", [("Open git hub.", "Open GitHub."), ("Open obsidean.", "Open Obsidian."), ("Click coobek.", "Click Kubek."), ("Message Prya Nair.", "Message Priya Nair."), ("open keepass xc", "open KeePassXC"),
                                          ("Close the window.", "Close the window."), ("Close it, please save the file.", "Close it, please save the file."), ("What a cloud.", "What a cloud."), ("Go to the next page.", "Go to the next page.")])
def test_names(heard, meant):
    assert ears.mend(heard, NAMES) == meant


@pytest.mark.parametrize("heard, names, meant", [
    ("open git hub", ["GitHub", "GITHUB"], "open GitHub"),
    ("open git hub", ["GITHUB", "GitHub"], "open GITHUB"),
    ("open git, hub", ["GitHub"], "open git, hub"),
    ("save", ["Save"], "save"),
    ("Open coobek.", ["Kubek"], "Open Kubek."),
    ("open git hub desktop", ["GitHub", "GitHub Desktop"], "open GitHub Desktop"),
    ("Open git hub", ["Githib", "GitHub"], "Open GitHub"),
])
def test_name_boundaries_and_ties(heard, names, meant):
    assert ears.mend(heard, names) == meant


def test_pronounce_each_span_once(monkeypatch):
    calls = []
    original = ears.sounds

    def count(word):
        calls.append(word)
        return original(word)

    monkeypatch.setattr(ears, "sounds", count)
    names = [f"ProjectModule{i}" for i in range(100)]
    heard = "switch to obsidean notes"
    assert ears.mend(heard, names) == heard
    assert len(calls) <= len(names) + 3 * len(heard.split())


# ---- the own voice in the microphone ----

SAID = "I looked through your mail. There are three new messages from Priya, and one of them is about the invoice."


@pytest.mark.parametrize("heard, left", [("I look", ""), ("There are 3 new messages from Priya", ""), ("three new messages from pre and one of them is", ""), ("Stop.", "Stop."), ("Open the calendar instead.", "Open the calendar instead."),
                                         ("new messages from Priya, and one of them stop", "stop"), ("one of them is about the invoice open the second one", "open the second one"), ("What about tomorrow?", "What about tomorrow?")])
def test_not_own(heard, left):
    assert talk.not_own(heard, SAID) == left


def _while_working(language, own, *phrases, barge=False):
    """Drive the microphone and active-job callbacks without audio devices or a planner."""
    from terp.app import Assistant
    events = []
    job = SimpleNamespace(open=True, muted=False, began=0, busy=True, _opening=None, parts=SimpleNamespace(pilot=None),
                          phase="working", watches=[], _voice=lambda *_: None, _stop=lambda: events.append("stop"),
                          _commit=events.append)

    def send(kind, *args):
        if kind == "heard":
            Assistant._heard(job, *args, 1)

    t = SimpleNamespace(tongue=SimpleNamespace(waiting=bool(own)), held=False, stop_at=0, paused=False, wary=False, doubt=None,
                        settings=dict(language=language, barge=barge), _own=lambda: own, _send=send,
                        _go_on=lambda nod=False, final=True: None, _over=lambda: None, _cut_in=lambda: events.append("cut"), _nearly_stop=lambda text, own: False)
    for text, final in phrases:
        talk.Talk._heard(t, ears.tidy(text), final)
    return events


@pytest.mark.parametrize("language,text", [("zh", "停止。"), ("zh", "請取消！"), ("", "请停止"),
                                            ("es", "Detente."), ("de", "Hör auf!"), ("fr", "Arrête!"),
                                            ("it", "Fermati"), ("pt", "Pare!"), ("es", "Para")])
def test_spoken_stop_reaches_the_job_even_over_playback(language, text):
    assert _while_working(language, "", (text, True)) == ["stop"]
    assert _while_working(language, SAID, (text, True)) == ["cut", "stop"]


def test_partial_cancel_and_conversation_do_not_stop_the_job():
    assert _while_working("zh", "", ("取消", False), ("取消订阅", True)) == ["取消订阅"]
    assert _while_working("zh", SAID, ("取消", False), ("取消订阅", True)) == []
    assert _while_working("es", SAID, ("Cancela", False), ("Cancela la suscripción", True)) == []
    assert _while_working("zh", SAID, ("停止", False), ("停止。", True)) == ["cut", "stop"]
    assert _while_working("en", SAID, ("Stop", False)) == ["cut", "stop"]
    assert _while_working("en", SAID, ("Open Firefox.", True), barge=True) == ["cut", "Open Firefox."]


@pytest.mark.parametrize("language,own,text", [
    ("zh", "按停止按钮继续。", "停止。"), ("zh", "请取消下载", "請 取 消！"), ("es", "Di detente ahora.", "Detente"),
    ("zh", SAID, "不要停止"), ("zh", SAID, "“停止”"), ("zh", SAID, "取消？"),
    ("es", SAID, "no para"), ("es", SAID, "¿detente?"), ("en", SAID, "Alt"), ("en", SAID, "Para"),
    ("pt", "Pare agora!", "Pare"), ("fr", "Arrête tout", "Arrête"), ("de", "Hör auf!", "Hör auf"),
    ("en", SAID, "Okay"), ("en", SAID, "Yes")])
def test_overheard_words_do_not_interrupt(language, own, text):
    assert _while_working(language, own, (text, True), barge=True) == []


def test_echo_or_somebody():
    e, now, rng = talk.Echo(), time.monotonic(), np.random.default_rng(2)
    loud = np.abs(np.convolve(rng.normal(0, .15, 100), np.ones(4) / 2, "same"))
    played = [(now - 2 + i * .02, float(x)) for i, x in enumerate(loud)]
    e.mic.extend((now - 2 + i * .02 + .1, .2 * float(x) + .001) for i, x in enumerate(loud[:-5]))
    assert e.alike(played) > .9 and abs(e.gain - .2) < .05
    e.mic.clear()
    e.mic.extend((now - 2 + i * .02, float(x)) for i, x in enumerate(np.abs(np.convolve(rng.normal(0, .1, 100), np.ones(4) / 2, "same"))))
    assert e.alike(played) < .6
    assert not talk.Echo().somebody(played)


def test_a_noisy_room_is_nobody(monkeypatch):
    """A fan, and a voice that begins: it takes a moment until it comes back through the microphone."""
    now = [100.0]
    monkeypatch.setattr(talk, "time", SimpleNamespace(monotonic=lambda: now[0]))
    e, rng, played = talk.Echo(), np.random.default_rng(3), []
    e.gain, e.late = .2, .1

    def moment(level):
        now[0] += .02
        e.take(level)
        return e.somebody(played)
    fan = lambda: .012 * rng.uniform(.8, 1.2)
    assert not any([moment(fan()) for _ in range(200)])
    for i in range(50):
        played.append((now[0], .1))
        assert not moment(fan() + (.02 if i > 5 else 0))
    assert any([moment(.12) for _ in range(6)])                 # and this is somebody


def test_speaking_state_returns_after_a_false_interruption():
    t = talk.Talk(dict(ears="off", echo="off"))
    held = []
    t.live, t.tongue = True, SimpleNamespace(speaking=True, speaker=SimpleNamespace(played=[]), pause=held.append)
    t.echo.alike = lambda played: 0.0
    t._begins()
    assert t.paused and t.shown != "speaking"
    t.held_at -= 2
    t._over_it()
    assert held == [True, False] and t.shown == "speaking"


def test_fooled_twice_it_talks_on():
    """Whatever keeps sounding like somebody, an answer is not begun again and again."""
    t = talk.Talk(dict(ears="off", echo="off"))
    held = []
    t.live, t.tongue = True, SimpleNamespace(speaking=True, waiting=[[1, "x", 0]], speaker=SimpleNamespace(played=[]), pause=held.append, recent=lambda seconds: "", warm=lambda: None)
    t.echo.somebody, t.echo.alike = lambda played: True, lambda played: 0.0

    def answer():
        held.clear()
        t._talks()
        for _ in range(6):
            t._over_it()
            t.held_at -= 2                                      # and nobody said anything
            t._over_it()
            t._begins()
            t._nothing()
        return held.count(True)
    assert answer() == 2 and not t.paused
    t._spotted()
    assert t.paused                                             # "stop" always counts
    t._go_on()
    assert t.wary and answer() == 0                             # the third time in a call: from now on only that
    t._spotted()
    assert t.paused
    t.live = t.paused = False                                   # hung up
    t.start()
    assert not t.wary and answer() == 2                         # the next call begins anew


@pytest.mark.parametrize("text, ended, taken", [("Check out the next one.", 0.0, False), ("Check out the next one.", 101.0, False), ("Stop.", 0.0, True), ("Open the calculator.", 99.0, True)])
def test_once_wary_only_stop_counts_over_the_voice(monkeypatch, text, ended, taken):
    """What began while it talked is nobody, also when it is read a moment later. What begins afterwards counts as always."""
    got = []
    t = talk.Talk(dict(ears="off", echo="off"))
    monkeypatch.setattr(t, "_send", lambda what, *more: got.append(more[0]) if what == "heard" else None)
    t.live, t.wary, t.ears.began = True, True, 100.0
    t.tongue = SimpleNamespace(speaking=not ended, waiting=[] if ended else [[1, SAID, 0]], spoken=[(ended, SAID)], recent=lambda seconds: SAID, hush=lambda: ("", ""), pause=lambda on: None)
    t._heard(text, True)
    assert got == ([text] if taken else [])


def over_an_answer(monkeypatch, own=SAID):
    """A call in which the voice talks, and what was heard and sent."""
    got = []
    t = talk.Talk(dict(ears="off", echo="off"))
    monkeypatch.setattr(t, "_send", lambda what, *more: got.append((what, more[0])) if what in ("heard", "note") else None)
    t.live, t.ears.began = True, 100.0
    t.tongue = SimpleNamespace(speaking=True, waiting=[[1, own, 0]], spoken=[(0.0, own)], recent=lambda seconds: own, hush=lambda: ("", ""), pause=lambda on: None, speaker=SimpleNamespace(played=[]))
    t.echo.alike = lambda played: 0.0
    return t, got


def test_a_stop_that_was_first_read_as_something_else_is_no_false_alarm(monkeypatch):
    """From a real microphone: "Start.", and a moment later "Stop." After three of them only "stop" could interrupt it."""
    t, got = over_an_answer(monkeypatch)
    for first in ("Start.", "Startup.", "Start.", "Snap."):
        t._talks()
        t._begins()
        assert t.paused
        t._heard(first, False)
        assert not t.paused                                     # it goes on at once, as before
        t._heard("Stop.", True)
        assert not t.wary and not t.alarms and not t.fooled
    assert got == [("heard", "Stop.")] * 4


def test_what_stays_nobody_counts_once(monkeypatch):
    t, got = over_an_answer(monkeypatch)
    for n in (1, 2, 3):
        assert not t.wary
        t._talks()
        t._begins()
        t._heard("Snap.", False)
        assert len(t.alarms) == n - 1                           # not before it is settled
        t._heard("Snap.", True)
        assert len(t.alarms) == n and t.fooled == 1
    assert t.wary and [what for what, _ in got] == ["note"]


def test_a_phrase_that_never_ends_still_counts(monkeypatch):
    """Its own voice in the microphone can go on and on. It must not hold still for that again and again."""
    t, _ = over_an_answer(monkeypatch)
    held = 0
    t._talks()
    for _ in range(6):
        t._begins()
        held += t.paused
        t._heard("Snap.", False)
    assert held == 2


def test_pending_echo_is_not_charged_to_the_next_answer(monkeypatch):
    t, _ = over_an_answer(monkeypatch)
    t._talks()
    t._begins()
    t._heard("Start.", False)
    t._silent()
    t._talks()
    t._heard("Snap.", True)
    assert len(t.alarms) == 1
    assert t.fooled == 0
    for _ in range(2):
        t._begins()
        assert t.paused
        t._heard("Snap.", True)
    assert t.wary


@pytest.mark.parametrize("trigger", ["_begins", "_over_it"])
def test_resolving_third_alarm_does_not_pause_again(monkeypatch, trigger):
    t, got = over_an_answer(monkeypatch)
    t.echo.somebody = lambda played: True
    for final in (True, True, False):
        t._talks()
        t._begins()
        t._heard("Snap.", final)
    assert not t.wary and not t.paused and len(t.alarms) == 2
    getattr(t, trigger)()
    assert t.wary and len(t.alarms) == 3
    assert not t.paused
    assert [event for event, _ in got] == ["note"]
    t._spotted()
    assert t.paused
    t._heard("Stop.", True)
    assert got[-1] == ("heard", "Stop.")


def test_real_stop_final_after_a_new_answer_is_still_no_alarm(monkeypatch):
    t, got = over_an_answer(monkeypatch)
    t._talks()
    t._begins()
    t._heard("Start.", False)
    t._silent()
    t._talks()
    t._heard("Stop.", True)
    assert not t.alarms and not t.fooled
    assert got == [("heard", "Stop.")]


def said_over(monkeypatch, text, loud=.12, own=SAID, talks=True, final=True, **settings):
    """Somebody says a word over the voice, which comes back at .002. Was it hushed, and what was sent?"""
    t, got = over_an_answer(monkeypatch, own)
    t.settings.update(settings)
    hushed = []
    t.tongue.hush = lambda: (hushed.append(1), ("", ""))[1]
    if not talks:
        t.tongue.speaking, t.tongue.waiting, t.tongue.spoken, t.tongue.recent = False, [], [], lambda seconds: ""
    monkeypatch.setattr(t.ears, "feed", lambda *a: None)
    monkeypatch.setattr(t.echo, "somebody", lambda played: False)
    frame = lambda level: (np.ones(320) * level * 32768).astype(np.int16).tobytes()
    for level in [.002] * 140 + [loud] * 7:
        t._frame(frame(level))
    t._begins()
    for level in [loud] * 4 + [.002] * 20:
        t._frame(frame(level))
    t._heard(text, final)
    return bool(hushed), [what for kind, what in got if kind == "heard"]


@pytest.mark.parametrize("text", ["So", "Snap.", "Tap.", "Start.", "Startup.", "Start up.", "Stab", "stuff.", "Style.", "Dump."])
def test_what_a_loud_stop_turns_into_makes_it_quiet(monkeypatch, text):
    """From a laptop's loudspeaker and microphone: one in three was read like that, or worse. It only stops talking: a job goes on, and no brain is asked what "Snap" means."""
    assert said_over(monkeypatch, text) == (True, [])
    assert said_over(monkeypatch, text, barge=False) == (True, [])


@pytest.mark.parametrize("text, how", [("Snap.", dict(loud=.02)),                            # its own voice, or a television
                                       ("Snap.", dict(final=False)),                         # it can still become "Snap the window left"
                                       ("Start.", dict(own="Press the button that says start.")),
                                       ("Start up.", dict(own="Please start up the engine.")),
                                       ("Start up.", dict(own="Your startup settings are saved.")),
                                       ("Startup.", dict(own="Please start up the engine.")),
                                       ("Start?", {}), ("So?", {}),
                                       ("So", dict(language="de")),
                                       ("Mail.", {}), ("Yeah.", {}), ("Right.", {})])
def test_what_does_not_make_it_quiet(monkeypatch, text, how):
    assert said_over(monkeypatch, text, **how) == (False, [])


def test_the_same_words_still_count_as_what_they_are(monkeypatch):
    assert said_over(monkeypatch, "Start up.", own="Which startup mode?") == (True, ["Start up."])
    assert said_over(monkeypatch, "Start.", talks=False) == (False, ["Start."])              # nobody talks over anything
    assert said_over(monkeypatch, "Start.", own="What should the timer do?") == (True, ["Start."])     # an answer
    assert said_over(monkeypatch, "Start the music.") == (True, ["Start the music."])
    assert said_over(monkeypatch, "Stop.") == (True, ["Stop."])


@pytest.mark.parametrize("prior", ["muted", "discarded", "previous", "wary", "silent onset"])
def test_only_the_present_word_supplies_a_peak(monkeypatch, prior):
    t, got = over_an_answer(monkeypatch)
    cuts = []
    t.tongue.hush = lambda: (cuts.append(1), ("", "rest"))[1]
    monkeypatch.setattr(t.ears, "feed", lambda *a: None)
    monkeypatch.setattr(t.echo, "somebody", lambda played: False)

    def frames(level, count):
        chunk = (np.ones(320) * level * 32768).astype(np.int16).tobytes()
        for _ in range(count):
            t._frame(chunk)

    frames(.002, 140)
    if prior == "muted":
        t.mute(True)
    frames(.12, 7)
    if prior == "muted":
        t.mute(False)
    elif prior == "discarded":
        t.discard()
    elif prior == "previous":
        t._begins()
        t._nothing()
    elif prior == "wary":
        t.wary = True
    elif prior == "silent onset":
        frames(0, 15)
    t._begins()
    frames(.12 if prior == "silent onset" else .002, 6)
    t._heard("Snap.", True)
    assert bool(cuts) == (prior == "silent onset")
    assert not [x for x in got if x[0] == "heard"]


# ---- the sound check ----

def loud_from(limit):
    """A microphone that cuts off above this level."""
    return lambda level: check.Heard(.01 if level > limit else 0, .001)


@pytest.mark.parametrize("start, limit, level, tried", [(100, 100, 100, [100]), (100, 55, 50, [100, 80, 60, 40, 50]), (100, 46, 40, [100, 80, 60, 40, 50]), (70, 69, 60, [70, 50, 60]), (35, 30, 30, [35, 20, 30]),
                                                         (30, 25, 20, [30, 20]), (100, 5, None, [100, 80, 60, 40, 20])])
def test_the_loudest_clean_level(start, limit, level, tried):
    got, all_ = check.settle(start, loud_from(limit))
    assert got == level and [x for x, _ in all_] == tried


class Pactl:
    """A sound server with one microphone, whose two channels differ."""

    def __init__(self, fixed=False):
        self.now, self.set, self.fixed = ["100%", "90%"], [], fixed
        self.index, self.denied, self.sink = "42", False, 65536

    @property
    def now(self):
        return [f"{round(x * 100 / 65536)}%" for x in self.raw]

    @now.setter
    def now(self, values):
        self.raw = [round(int(x[:-1]) * 65536 / 100) if x.endswith("%") else int(x) for x in values]

    def __call__(self, *cmd, wait=2):
        if cmd[1] == "get-default-source":
            return "mic\n"
        if cmd[1:4] == ("list", "short", "sources"):
            return f"{self.index}\tmic\tmodule-alsa-card.c\n"
        if cmd[1] == "get-sink-mute":
            return "Mute: no\n"
        if cmd[1] == "get-sink-volume":
            return f"Volume: mono: {self.sink} / {round(self.sink * 100 / 65536)}% / 0.00 dB"
        if cmd[1] == "get-source-volume" and self.fixed:
            return ""
        if cmd[1] == "get-source-volume":
            return "Volume: front-left: %d / %s / 0.00 dB,   front-right: %d / %s / -2.75 dB\n        balance -0.10\n" % (self.raw[0], self.now[0], self.raw[1], self.now[1])
        assert cmd[1] == "set-source-volume" and cmd[2] in (self.index, "mic")
        self.set.append(list(cmd[3:]))
        if not self.denied:
            self.now = list(cmd[3:]) * (2 if len(cmd) == 4 else 1)
        return ""


@pytest.mark.parametrize("fixed, limit, now, clean, loud", [(False, 55, ["50%", "45%"], True, 100), (False, 100, ["100%", "90%"], True, 100), (False, 17, ["20%", "18%"], True, 80), (False, 5, ["100%", "90%"], False, 100),
                                                            (False, "stop", ["100%", "90%"], None, 0), (True, 100, ["100%", "90%"], True, 100), (True, 65, ["100%", "90%"], True, 60), (True, 5, ["100%", "90%"], False, 100)])
def test_the_microphone_is_left_well(monkeypatch, fixed, limit, now, clean, loud):
    """At the level that was found, or exactly as it was: when nothing helped, and after a stop. Where the lowest is too loud, or it is fixed, the voice gets softer."""
    server = Pactl(fixed)
    monkeypatch.setattr(mic, "run", server)
    monkeypatch.setattr(mic, "is_muted", lambda device="": False)

    class Made:
        n = 0
        def __init__(self, *a): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass

        def hear(self, voice):
            self.n += 1
            if limit == "stop" and self.n == 2:
                raise core.Halt()
            return loud_from(0 if limit == "stop" else limit)(int(server.now[0][:-1]) * voice / 100)
    monkeypatch.setattr(check, "Room", Made)
    voice = SimpleNamespace(routed=True)
    if clean is None:
        with pytest.raises(core.Halt):
            check.run(voice)
    else:
        got = check.run(voice)
        assert got.clean is clean and got.voice == loud and (got.before, got.level) == ((None, None) if fixed else (100, int(now[0][:-1]))) and got.say.endswith(".")
    assert server.now == now and not (fixed and server.set)


@pytest.fixture
def sound_server(monkeypatch):
    server = Pactl()
    monkeypatch.setattr(mic, "run", server)
    monkeypatch.setattr(mic, "is_muted", lambda device="": False)
    return server


def test_sound_check_preserves_silent_channels_and_exact_undo(sound_server):
    sound_server.raw = [65367, 0]
    source = check.Source()
    source.set(60)
    assert sound_server.now == ["60%", "0%"]
    sound_server.denied = True
    with pytest.raises(core.Down):
        source.back()
    assert source.changed
    sound_server.denied = False
    source.back()
    assert sound_server.raw == [65367, 0] and not source.changed


@pytest.mark.parametrize("readback", ["manual", "unreadable", "partial"])
def test_sound_check_undo_distinguishes_a_new_level_from_a_failed_read(sound_server, monkeypatch, readback):
    sound_server.now = ["95%", "95%"]
    source = check.Source()
    source.set(55)
    sound_server.now = ["95%", "95%"]
    if readback == "unreadable":
        sound_server.fixed = True
    elif readback == "partial":
        monkeypatch.setattr(check, "_volumes", lambda kind, name: (sound_server.raw[0],))
    with pytest.raises(core.Down) as failure:
        source.back()
    if readback == "manual":
        assert str(failure.value) == "The microphone level changed, so I left it alone."
    else:
        assert "couldn't check" in str(failure.value)
    assert sound_server.now == ["95%", "95%"] and len(sound_server.set) == 1


@pytest.mark.parametrize("change", ["user", "replacement", "denied"])
def test_sound_check_requires_its_own_verified_levels(sound_server, change):
    source = check.Source()
    source.back()
    assert not sound_server.set
    if change == "denied":
        sound_server.denied = True
        with pytest.raises(core.Down):
            source.set(60)
        assert not source.changed
        return
    source.set(60)
    if change == "user":
        sound_server.raw[1] -= 1  # The rounded percentage still matches.
    else:
        sound_server.index = "43"
    with pytest.raises(core.Down):
        source.set(40)
    with pytest.raises(core.Down):
        source.back()
    assert len(sound_server.set) == 1


@pytest.mark.parametrize("stop_at", [1, 2])
def test_sound_check_stop_before_the_next_write(monkeypatch, sound_server, stop_at):
    samples = []
    def hear(voice):
        samples.append(voice)
        return check.Heard(.01, .01)
    monkeypatch.setattr(check, "Room", lambda *a: contextlib.nullcontext(SimpleNamespace(hear=hear)))
    source = check.Source()
    with pytest.raises(core.Halt):
        check.run(SimpleNamespace(routed=True), source, stopped=lambda: len(samples) >= stop_at)
    assert len(samples) == stop_at and len(sound_server.set) == 2 * (stop_at - 1)
    assert sound_server.now == ["100%", "90%"] and not source.changed


def test_sound_check_wont_assess_a_silent_speaker(monkeypatch, sound_server):
    sound_server.sink = 0
    monkeypatch.setattr(check, "Room", lambda *a: pytest.fail("opened the microphone"))
    with pytest.raises(core.Down, match="loudspeaker"):
        check.run(SimpleNamespace(routed=True))


def test_sound_check_never_retries_a_different_microphone(monkeypatch):
    seen = []
    def fail(end, how, device):
        seen.append((how, device))
        return "gone", mic.GONE
    m = mic.Mic(lambda _: None, device="chosen", pinned=True)
    monkeypatch.setattr(m, "_program", fail)
    monkeypatch.setattr(mic, "tool", lambda: "parec")
    monkeypatch.setattr(mic, "devices", lambda: [])
    monkeypatch.setattr(mic, "AGAIN", (0,))
    m._loop(threading.Event())
    assert seen == [("parec", "chosen")] and m.trouble == "gone"


@pytest.mark.parametrize("stage", ["synthesis", "playback"])
def test_sound_check_stop_closes_both_streams_during_blocked_io(monkeypatch, stage):
    stopped, release, finished = threading.Event(), threading.Event(), threading.Event()
    closed, interrupted = [], []

    def sound(*args):
        stopped.set()
        interrupted.append(release.wait(2))
        finished.set()
        return b"\1\0", 16000

    def play(*args):
        stopped.set()
        assert release.wait(2), "Stop did not interrupt the player"

    room = check.Room(SimpleNamespace(sound=sound), "mic", stopped.is_set)
    monkeypatch.setattr(room.cancel, "start", lambda _: True)
    monkeypatch.setattr(room.cancel, "stop", lambda: closed.append("echo"))
    monkeypatch.setattr(mic.Mic, "start", lambda m: m.on_frame(b"\1\0"))
    monkeypatch.setattr(mic.Mic, "stop", lambda m: closed.append(m.device))
    monkeypatch.setattr(room.speaker, "quiet", release.set)
    monkeypatch.setattr(room.speaker, "play", play)
    try:
        with pytest.raises(core.Halt), room:
            assert all(m.pinned for m in room.mics)
            if stage == "playback":
                room._say(b"\1\0" * 16000, 16000)
            else:
                room.hear(100)
        assert closed == ["mic", check.Own.EAR, "echo"]
        if stage == "synthesis":
            assert finished.wait(1) and interrupted == [True]
    finally:
        release.set()


def test_sound_check_rejects_silent_voice(monkeypatch):
    room = check.Room(SimpleNamespace(sound=lambda *a: (bytes(320), 16000)), "mic", lambda: False)
    monkeypatch.setattr(room, "_say", lambda *a: pytest.fail("played silence"))
    with pytest.raises(core.Down, match="no sound"):
        room.hear(100)


def test_sound_check_permission_error_ends_capture(monkeypatch):
    closed = []
    room = check.Room(None, "mic", lambda: False)
    monkeypatch.setattr(room.cancel, "start", lambda _: True)
    monkeypatch.setattr(room.cancel, "stop", lambda: closed.append("echo"))
    monkeypatch.setattr(mic.Mic, "start", lambda m: m._tell("none", mic.SHUT))
    monkeypatch.setattr(mic.Mic, "stop", lambda m: closed.append(m.device))
    with pytest.raises(core.Down, match=mic.SHUT):
        room.__enter__()
    assert closed == ["mic", check.Own.EAR, "echo"]


@pytest.mark.parametrize("when", ["before", "during", "rollback"])
def test_sound_check_recovery_never_overwrites_another_adjustment(monkeypatch, sound_server, when):
    source = check.Source()
    def hear(voice):
        if when == "before":
            sound_server.now = ["15%", "0%"]
        elif source.changed:
            if when == "rollback":
                sound_server.denied = True
            else:
                sound_server.now = ["15%", "0%"]
            raise core.Halt()
        return check.Heard(.01, .01)
    monkeypatch.setattr(check, "Room", lambda *a: contextlib.nullcontext(SimpleNamespace(hear=hear)))
    with pytest.raises(core.Down):
        check.run(SimpleNamespace(routed=True), source)
    if when == "rollback":
        assert source.changed and sound_server.now == ["80%", "72%"]
        sound_server.denied = False
        source.back()
        assert sound_server.now == ["100%", "90%"] and not source.changed
    else:
        assert sound_server.now == ["15%", "0%"] and len(sound_server.set) == int(when == "during")


@pytest.mark.parametrize("now, muted, why", [("0%", False, "muted"), ("100%", True, "muted")])
def test_a_microphone_that_hears_nothing_is_not_fine(monkeypatch, now, muted, why):
    server = Pactl()
    server.now = [now, now]
    monkeypatch.setattr(mic, "run", server)
    monkeypatch.setattr(mic, "is_muted", lambda device="": muted)
    with pytest.raises(core.Down, match=why):
        check.run(SimpleNamespace(routed=True))
    assert not server.set


@pytest.mark.parametrize("limit, clean, voice", [(9, True, 80), (1, False, 100)])
def test_a_soft_microphone_is_never_turned_up(monkeypatch, limit, clean, voice):
    server = Pactl()
    server.now = ["10%", "10%"]
    monkeypatch.setattr(mic, "run", server)
    monkeypatch.setattr(mic, "is_muted", lambda device="": False)
    room = SimpleNamespace(hear=lambda voice: loud_from(limit)(10 * voice / 100))
    monkeypatch.setattr(check, "Room", lambda *a: contextlib.nullcontext(room))
    got = check.run(SimpleNamespace(routed=True))
    assert (got.clean, got.voice, got.level) == (clean, voice, 10) and all(x == ["10%", "10%"] for x in server.set)


@pytest.mark.parametrize("spoke, limit, clean, voice, level, tried", [
    (40, 100, True, 40, 100, {40}), (60, 100, True, 60, 100, {60}), (60, 30, True, 60, 50, {60}),
    (80, 13, True, 60, 20, {80, 60}), (60, 5, False, 60, 100, {60}), (40, 5, False, 40, 100, {40})])
def test_the_voice_is_never_louder_than_the_user_has_it(monkeypatch, spoke, limit, clean, voice, level, tried):
    server, went = Pactl(), []
    monkeypatch.setattr(mic, "run", server)
    monkeypatch.setattr(mic, "is_muted", lambda device="": False)

    def hear(voice):
        went.append(voice)
        return loud_from(limit)(int(server.now[0][:-1]) * voice / 100)
    monkeypatch.setattr(check, "Room", lambda *a: contextlib.nullcontext(SimpleNamespace(hear=hear)))
    got = check.run(SimpleNamespace(routed=True), spoke=spoke)
    assert (got.clean, got.voice, got.level) == (clean, voice, level) and set(went) == tried
    assert got.changed is (voice != spoke or level != 100) and "back at" not in got.say


@pytest.mark.parametrize("result, said, changed", [
    (check.Result(100, 60, True), "The microphone was too loud. I turned it down from 100% to 60%.", True),
    (check.Result(100, 20, True, 60, 80), "The microphone was too loud. I turned it down from 100% to 20% and made my voice softer, 60%.", True),
    (check.Result(20, 20, True, 80, 80), "The microphone is fine at 20%.", False), (check.Result(None, None, True, 60, 100), "The microphone was too loud. I made my voice softer, 60%.", True)])
def test_it_tells_what_changed(result, said, changed):
    assert result.say == said and result.changed is changed


def test_sound_check_rejects_a_timed_out_drain_even_if_the_pipe_closes_cleanly(monkeypatch):
    room = check.Room(None, "mic", lambda: False)
    interrupted = threading.Event()
    monkeypatch.setattr(check, "LATE", .03)
    monkeypatch.setattr(room.speaker, "play", lambda *args: None)
    monkeypatch.setattr(room.speaker, "quiet", interrupted.set)
    monkeypatch.setattr(room.speaker, "drain", lambda go: interrupted.wait(2))
    with pytest.raises(core.Down, match="too long"):
        room._say(b"\1\0", 16000)
    assert interrupted.is_set()


def test_a_loudspeaker_that_takes_nothing_is_not_waited_for(monkeypatch):
    monkeypatch.setattr(tongue, "player", lambda rate, sink="": ["sleep", "30"])
    monkeypatch.setattr(check, "LATE", .3)
    began = time.monotonic()
    with pytest.raises(core.Down):
        check.Room(None, "mic", lambda: False)._say(bytes(800_000), 1_000_000)
    assert time.monotonic() - began < 3


def test_a_stop_ends_the_sound_check_at_once(monkeypatch):
    monkeypatch.setattr(tongue, "player", lambda rate, sink="": ["cat"])
    began = time.monotonic()
    room = check.Room(None, "mic", lambda: time.monotonic() - began > .2)
    with pytest.raises(core.Halt):
        room._say(bytes(10 * 2 * 16000), 16000)
    assert time.monotonic() - began < 1
    with pytest.raises(core.Halt):                              # and nothing is set up for it any more
        room.__enter__()
    assert not room.cancel.module and check.Own.EAR != talk.Cancel.EAR and talk.Cancel.EAR not in check.Own.EAR


def test_nods_alone_do_not_make_it_wary():
    t = talk.Talk(dict(ears="off", echo="off"))
    t.tongue = SimpleNamespace(speaking=True, pause=lambda on: None)

    def again(nod):
        t.paused = True
        t._go_on(nod)
    for _ in range(4):
        again(True)
    assert not t.wary
    again(False)
    assert t.wary                                               # its own voice comes back as "Yeah." as well


def test_softer():
    raw = np.array([0, 1000, -20000], "<i2").tobytes()
    assert tongue.softer(raw, 100) == raw and list(np.frombuffer(tongue.softer(raw, 80), "<i2")) == [0, 512, -10240]


# ---- a phrase from beginning to end, with a model that is only pretended ----

class Reader:
    near, name = True, "fake"

    def __init__(self, said):
        self.said, self.asked = said, 0

    def read(self, sound, language=""):
        self.asked += 1
        return self.said(len(sound) / 16000)

    def close(self):
        pass


def test_clipped_noise_cannot_command_or_approve():
    notes = []
    e = ears.Ears(lambda *_: None, note=notes.append)
    overloaded = np.zeros(16000, np.float32)
    overloaded[::6] = .999
    overloaded[::12] = -.999
    for phrase in ("Yeah.", "Open Files."):
        e.model = Reader(lambda _: phrase)
        assert e._words(overloaded) == ""
        assert e._words(overloaded * .5) == ""
    assert len(notes) == 1 and "volume" in notes[0]
    e.model = Reader(lambda _: "Stop.")
    assert e._words(overloaded) == "Stop."
    e.model = Reader(lambda _: "Yes.")
    clean = np.linspace(-.8, .8, 16000, dtype=np.float32)
    clean[::100] = 1  # occasional peaks are not sustained clipping
    assert e._words(clean) == "Yes."
    assert e._words(clean * .05) == "Yes."


def sound(seconds, loud):
    n = round(seconds * 50)
    x = np.random.default_rng(0).normal(0, 1, 320) * loud * 32767
    return [np.clip(x, -32767, 32767).astype("<i2").tobytes()] * n


@pytest.fixture
def hearing(monkeypatch):
    monkeypatch.setattr(models, "have", lambda what: False)
    made = []

    def make(said, **settings):
        monkeypatch.setattr(ears, "load", lambda s: Reader(said))
        got = []
        e = ears.Ears(lambda t, final: got.append((t, final)), settings, nothing=lambda: got.append(("", None)))
        made.append(e)
        e.warm()
        assert e.ready.wait(5)
        return e, got
    yield make
    for e in made:
        e.close()


def feed(e, frames):
    for f in frames:
        e.feed(f)
        time.sleep(.002)


def until(test, wait=5):
    end = time.monotonic() + wait
    while not test() and time.monotonic() < end:
        time.sleep(.01)
    return test()


def test_phrase(hearing):
    e, got = hearing(lambda s: "Open Firefox.")
    feed(e, sound(1, .0005) + sound(1, .1) + sound(1.5, .0005))
    assert until(lambda: [x for x in got if x[1]]) == [("Open Firefox.", True)]


@pytest.mark.parametrize("lead,complete", [
    ("Yes.", "Yes, cancel that."), ("Yeah.", "Yeah, no."), ("Sure.", "Sure, wait."),
    ("Please go ahead.", "Please go ahead, cancel that."), ("Sure please.", "Sure please, wait."),
    ("Send it now.", "Send it now, actually wait."),
    ("Delete it.", "Delete it. Cancel."), ("Go for it.", "Go for it, wait."), ("Please do.", "Please do, actually wait."),
])
def test_allow_a_correction_before_approval(hearing, lead, complete):
    e, got = hearing(lambda s: lead if s < 2 else complete)
    feed(e, sound(1, .0005) + sound(1, .1) + sound(.48, .0005) + sound(.8, .1) + sound(1.5, .0005))
    assert (lead, False) in got
    assert until(lambda: [x for x in got if x[1]]) == [(complete, True)]
    assert .48 < ears.patience(lead) <= .7
    assert ears.patience("Stop.") == ears.patience("Cancel.") == .3


def test_waits_when_it_trails_off(hearing):
    e, got = hearing(lambda s: "Send it to the" if s < 2 else "Send it to the printer.")
    feed(e, sound(1, .0005) + sound(1, .1) + sound(.9, .0005) + sound(.8, .1) + sound(1.5, .0005))
    assert until(lambda: [x for x in got if x[1]]) == [("Send it to the printer.", True)]


@pytest.mark.parametrize("lead,complete", [("Can you?", "Can you open Notes?"), ("I want you.", "I want you to open Notes."), ("How about?", "How about opening Notes?"),
                                           ("Are you able to find?", "Are you able to find a GPU?"),
                                           ("Remind me at five.", "Remind me at five to open Notes."),
                                           ("Remind me in ten minutes.", "Remind me in ten minutes to call Ada."),
                                           ("Play a song by.", "Play a song by Adele."), ("Remind me tomorrow.", "Remind me tomorrow to call Ada.")])
def test_continues_after_a_pause(hearing, lead, complete):
    e, got = hearing(lambda s: lead if s < 2 else complete)
    feed(e, sound(1, .0005) + sound(1, .1) + sound(1.1, .0005) + sound(.8, .1) + sound(1.5, .0005))
    assert (lead, False) in got
    assert until(lambda: [x for x in got if x[1]]) == [(complete, True)]


@pytest.mark.parametrize("parts", [
    ("Are you able to find", "A specific", "12 gig GPU instead of just doing a basic", "search?"),
    ("Are you able to find", "A specific", "12 gig GPU instead of just doing a", "basic search?"),
    ("Are you able to find", "a specific", "twelve gig GPU instead of doing just a", "basic search"),
    ("Can you find uh", "good pancake recipe"),
    ("Are you able to find", "A specific", "twelve gig GPU instead of doing just a", "basic search?"),
    ("Can you find uh", "good pancake recipe."),
    ("Find a GPU instead of doing just a basic uh", "search on the web"),
    ("What is the difference between a lake and a", "pond"),
])
def test_thinking_pauses_make_separate_transcripts_but_one_request(hearing, parts):
    from terp.app import Assistant

    requests = []
    a = Assistant(SimpleNamespace(settings={}, pilot=None, services=None, voice=None, routine=lambda t: None))
    a.open, a.phase, a._request = True, "listening", requests.append
    part = ""
    e, got = hearing(lambda seconds: part)
    feed(e, sound(1, .0005))
    for part, gap in zip(parts, (5, 3, 4, 2)):
        feed(e, sound(.8, .1) + sound(gap, .0005))
        assert until(lambda: [t for t, final in got if final]) == [part]
        for text, final in got:
            a._heard(text, final, time.time())
        got.clear()
        if part != parts[-1]:
            assert a.begun and not requests
    assert not a.begun and [r.goal for r in requests] == [" ".join(parts)]


def test_a_lead_in_is_eventually_final(hearing):
    e, got = hearing(lambda s: "Can you?")
    feed(e, sound(.5, .0005) + sound(.8, .1) + sound(2.5, .0005))
    assert until(lambda: [x for x in got if x[1]]) == [("Can you?", True)]


def test_search_across_separate_final_reads(hearing):
    """The recognizer still flushes on silence. Only the app joins the words."""
    from terp.app import Assistant
    app = Assistant(SimpleNamespace(settings={}, services=None, voice=None, pilot=None, routine=lambda _: None))
    app.open, app.phase = True, "listening"
    dispatched = []
    app._begin = lambda n, quick=False: dispatched.append(n.goal)
    phrase = ""
    e, got = hearing(lambda _: phrase)
    feed(e, sound(.4, .0005))
    heard = e.heard

    def deliver(text, final):
        app._heard(text, final, time.time())
        heard(text, final)

    e.heard = deliver
    for phrase in ("Are you able to find?", "A specific.", "12 gig GPU instead of just doing a basic.", "web search?"):
        got.clear()
        feed(e, sound(.6, .1) + sound(2.6, .0005))
        assert until(lambda: (phrase, True) in got)
        if phrase != "web search?":
            assert app.begun and not dispatched
    assert dispatched == ["Are you able to find A specific 12 gig GPU instead of just doing a basic web search?"]


def test_only_noise_in_it(hearing):
    e, got = hearing(lambda s: "Thanks for watching!")
    feed(e, sound(1, .0005) + sound(1, .1) + sound(2, .0005))
    assert until(lambda: ("", None) in got) and not [x for x in got if x[1]]


@pytest.mark.parametrize("detector, gesture, windows, expected", [
    ("broken", "listen", 3, ""),         # three isolated impulses formerly produced a whole command
    ("broken", "listen", 32, ""),        # no mid-phrase guesses either
    ("broken", "no keyword", 32, ""),    # installed spotter without a match
    ("broken", "tap", 16, ""),           # starts as a hold, including the release grace
    ("broken", "hold", 16, "Scroll down."),
    ("broken", "stop", 4, "Stop."),      # independent keyword spotter
    ("broken", "stop", 17, "Stop."),     # slower Stop with no sentence decoder to help
    ("broken", "late stop", 30, "Stop."),
    ("broken", "stop", 40, "Stop."),
    ("broken", "stop", 41, ""),          # a keyword in a longer sentence is not enough
    ("absent", "listen", 3, "Scroll down."),
    ("quiet", "listen", 3, ""),          # working detector says this is noise
    ("working", "tap", 4, "Yes."),
    ("working", "listen", 4, "Yes."),
])
def test_installed_detector_and_shortcut(monkeypatch, detector, gesture, windows, expected):
    def create(config):
        if detector == "broken":
            raise RuntimeError("private model location")
        return SimpleNamespace(is_speech=lambda w: detector == "working" and bool(w.any()), reset=lambda: None)

    fake = SimpleNamespace(VadModel=SimpleNamespace(create=create), VadModelConfig=dict, SileroVadModelConfig=dict)
    monkeypatch.setitem(sys.modules, "sherpa_onnx", fake)
    monkeypatch.setattr(models, "have", lambda name: name == "vad" and detector != "absent")
    monkeypatch.setattr(models, "place", lambda name: name)
    keyword = Spots() if gesture == "stop" else None
    if gesture == "late stop":
        keyword = SimpleNamespace(begin=lambda: None, hears=lambda w: len(w) == ears.RATE // 2 and not w.any())
    if gesture in ("no keyword", "hold"):
        keyword = SimpleNamespace(begin=lambda: None, hears=lambda w: False)
    monkeypatch.setattr(ears, "spot", lambda settings: keyword)
    heard, notes = [], []
    e = ears.Ears(lambda text, final: heard.append((text, final)), note=notes.append)
    e.model = Reader(lambda _: "Yes." if detector == "working" else "Scroll down.")
    e.took = .05
    e.ready.set()

    def frames():
        # Replay real 20 ms microphone chunks, one nonzero sample per 32 ms detector window.
        yield from [bytes(640)] * 32
        if detector == "broken" and gesture == "hold":
            # The Stop spotter heard this sound before the hold, including half a window.
            yield from [np.full(320, 25000, dtype="<i2").tobytes()] * 4
        if gesture in ("tap", "hold"):
            e.hold(True)
        sound = np.zeros((ears.WINDOW * windows + 319) // 320 * 320, dtype="<i2")
        sound[1:windows * ears.WINDOW:ears.WINDOW] = 10000
        for i in range(0, len(sound), 320):
            yield sound[i:i + 320].tobytes()
        if gesture in ("tap", "hold"):
            t = SimpleNamespace(ears=e, held=True, lock=threading.Lock(), settings={"ears": "local"}, _release=None)
            monkeypatch.setattr(talk.threading, "Timer", lambda delay, fn: SimpleNamespace(start=fn))
            talk.Talk.release(t, pushed=gesture == "hold")
        yield from [bytes(640)] * 120

    def replay():
        for frame in frames():
            while not e.sound.empty():
                yield e.sound.get_nowait()
            yield time.monotonic(), frame
        yield 0., None

    source = SimpleNamespace(get=replay().__next__)
    decoded = []
    def decode(job, final):
        decoded.append(job[0])
        job[1](e._words(job[0]))
    e._listen(source, SimpleNamespace(idle=True, put=decode))
    assert [text for text, final in heard if final] == ([expected] if expected else [])
    if detector == "broken" and gesture == "hold":
        assert decoded and all(np.max(np.abs(samples)) < .5 for samples in decoded)
    if not expected or expected == "Stop.":
        assert not e.model.asked and heard == ([("Stop.", True)] if expected else [])
    assert bool(notes) == (detector == "broken")
    assert not notes or "hands-free" in notes[0].lower() and "private" not in notes[0]


def test_held_key_ignores_pauses(hearing):
    e, got = hearing(lambda s: "Open Firefox.")
    e.hold(True)
    feed(e, sound(.5, .1) + sound(2, .0005) + sound(.5, .1))
    assert not [x for x in got if x[1]]
    e.hold(False)
    assert until(lambda: [x for x in got if x[1]]) == [("Open Firefox.", True)]


@pytest.mark.parametrize("stopped", [False, True])
def test_old_release_cannot_finish_a_new_hold(monkeypatch, stopped):
    alarms, edges = [], []

    class Timer:
        def __init__(self, delay, fn):
            self.fn = fn

        def start(self):
            alarms.append(self.fn)

    monkeypatch.setattr(talk.threading, "Timer", Timer)
    t = talk.Talk(dict(ears="off", voice="off", echo="off"))
    monkeypatch.setattr(t.ears, "warm", lambda: None)
    monkeypatch.setattr(t.ears, "hold", lambda on, *, tapped=False: edges.append((on, tapped)))
    try:
        t.live = True                         # no microphone
        t.press()
        t.release()
        t.release()
        assert len(alarms) == 1
        if stopped:
            t.stop()
            t.live = True
        t.press()
        alarms[0]()
        assert t.held and edges == [(True, False), (True, False)]
        t.release()
        alarms[-1]()
        assert not t.held and edges == [(True, False), (True, False), (False, True)]
    finally:
        t.close()


def test_a_very_long_one_is_whole(hearing):
    e, got = hearing(lambda s: f"part{round(s)}")
    phrase = sound(.2, .1) + sound(.1, .001)
    feed(e, sound(1, .0005) + phrase)
    assert until(lambda: e.talking)
    began = e.began
    feed(e, phrase * 94 + sound(2.5, .0005))        # with the small gaps that speech has
    final = until(lambda: [x for x in got if x[1]], 8)
    assert len(final) == 1 and len(final[0][0].split()) == 2
    assert e.began == began > 0


def test_chinese_long_phrase_keeps_the_characters_together(hearing, monkeypatch):
    monkeypatch.setattr(ears, "LONGEST", 6 * ears.RATE)
    e, got = hearing(lambda s: "你好", language="zh")
    feed(e, sound(.5, .0005) + (sound(.2, .1) + sound(.1, .001)) * 20 + sound(2, .0005))
    assert until(lambda: [x for x in got if x[1]]) == [("你好你好", True)]


def test_chinese_whisper_segments(monkeypatch):
    from terp.wiring import voice_settings
    parts = ["你好，", " 世界", "。", "Open", " Source", "2026"]
    options = []

    def transcribe(sound, **kw):
        options.append(kw)
        return [SimpleNamespace(text=x, no_speech_prob=0, avg_logprob=0) for x in parts], None

    def offline(self, name):
        self.model = SimpleNamespace(transcribe=transcribe)
    monkeypatch.setattr(ears.Whisper, "__init__", offline)
    settings = voice_settings(dict(language="ZH-Hant", ears_model="whisper:small"))
    listener = ears.Ears(lambda *_: None, settings)
    listener.model = ears.load(settings)
    assert listener._words(None) == "你好，世界。 Open Source 2026"
    assert options[0]["language"] == "zh"


@pytest.fixture
def after_install(monkeypatch):
    from terp import wiring
    from terp.app import Assistant

    present, opened = set(), []

    class Mic:
        def __init__(self, feed, *_):
            self.open, self.feed = False, feed

        def start(self):
            opened.append(self)
            self.open = True

        def stop(self):
            self.open = False

    monkeypatch.setattr(models, "have", present.__contains__)
    monkeypatch.setattr(mic, "Mic", Mic)
    monkeypatch.setattr(tongue.Tongue, "warm", lambda self: None)
    monkeypatch.setattr(wiring, "own_log", lambda: None)
    settings = dict(ready=True, ears="local", voice="off", language="en", speaks=False)
    parts = wiring.Parts(settings, tests=True)
    parts.later = lambda *_: None  # no app discovery or planner warm-up
    app = parts.app = Assistant(parts)
    try:
        parts.voice = parts._voice()
        assert parts.voice.ears.ready.wait(2) and "no speech model" in parts.voice.ears.failed
        assert until(lambda: _dispatch(app) and "no speech model" in app.voice_note, 1)
        app._key_down(None)
        app._key_up(None)
        assert not app.open and not opened

        present.add("parakeet")  # --keep installs files without changing any settings
        yield app, opened
    finally:
        parts.close()


@pytest.mark.parametrize("mode", ["installed", "stop", "broken", "typing", "locked"])
def test_talk_after_installer_adds_missing_model(monkeypatch, mode, after_install):
    """A new local model can recover on Talk. No polling, implicit listening or retry of a broken model."""
    app, opened = after_install
    parts, settings, loaded = app.parts, app.settings, []
    loading, release = threading.Event(), threading.Event()

    class Local(Reader):
        def __init__(self, name):
            loaded.append(name)
            if mode == "broken":
                raise core.Down("Broken model")
            if mode == "stop":
                loading.set()
                assert release.wait(3)
            super().__init__(lambda _: "")

    monkeypatch.setattr(ears, "Local", Local)
    try:
        if mode == "typing":
            settings["ears"] = "off"
        app.locked = mode == "locked"
        before = settings.copy()
        assert not opened and not loaded
        app._key_down(None)
        if mode in ("typing", "locked"):
            assert not app.open and not opened and not loaded and settings == before
            return
        if mode == "stop":
            assert loading.wait(2) and app.open
            app._key_up(None, cancel=True)
            release.set()
        assert parts.voice.ears.ready.wait(2) and loaded == ["parakeet"]
        if mode == "installed":
            assert app.open and until(lambda: opened) and not parts.deaf()
            assert parts.voice.ears.model.asked == 1  # real warm-up with the synthetic reader
        app._key_up(None, cancel=True)
        if mode == "broken":
            failed = parts.voice
            app._key_down(None)
            assert "Broken model" in app.line and parts.voice is failed and loaded == ["parakeet"]
        drained = threading.Event()
        parts.voice.line.put(drained.set)
        assert drained.wait(2) and not app.open and not any(m.open for m in opened)
        assert settings == before
    finally:
        release.set()


def _dispatch(app):
    """Run only the queued voice callbacks, with the clock controlled by the test."""
    while not app._line.empty():
        do, args, kwargs = app._line.get_nowait()
        do(*args, **kwargs)
    return app.voice_state


@pytest.mark.parametrize("mode", ["question", "stop", "quick", "hold", "releasing"])
def test_shortcut_through_capture_and_dispatch(monkeypatch, after_install, mode):
    """Feed the actual shortcut, voice queues and app clock. Only the device, words and action sink are simulated."""
    from fake import FakeDesktop, FakeScreen
    from terp import app as application
    from terp.pilot import Pilot

    app, opened = after_install
    sent = []
    app.parts.pilot = Pilot(FakeDesktop(FakeScreen([])), None, lambda: None, lambda web: None)
    app._begin = lambda n, quick=False: sent.append((n.goal, quick))
    phrase = ""

    class Local(Reader):
        def __init__(self, name):
            super().__init__(lambda _: phrase)

        def settle(self):
            pass

    monkeypatch.setattr(ears, "Local", Local)
    now = time.monotonic() + 1
    monkeypatch.setattr(application, "time", SimpleNamespace(monotonic=lambda: now, time=lambda: now))
    # A held phrase begins at Ears.hold(), before any frames. Date that
    # event on the same simulated clock as the key and the audio.
    monkeypatch.setattr(ears, "time", application.time)

    def play(seconds, loud):
        nonlocal now
        for frame in sound(seconds, loud):
            now += .02
            opened[0].frame_end = now
            opened[0].feed(frame)
            time.sleep(.001)
            if mode != "releasing":
                _dispatch(app)

    app._key_down(None)
    voice = app.parts.voice
    assert until(lambda: opened and voice.ears.ready.is_set())
    if mode not in ("hold", "releasing"):
        app._key_up(None)
        assert until(lambda: not voice.held)
    play(.5, .0005)
    if mode in ("question", "stop"):
        fragments = ["Are you able to find", "A specific", "12 gig GPU instead of just doing a basic", "web search?"]
        if mode == "stop":
            fragments = [fragments[0], "Stop."]
        for phrase, gap in zip(fragments, (7, 5, 5, 2)):
            start = now
            play(.8, .1)
            play(gap, .0005)
            app._tick()
            if phrase != fragments[-1]:
                assert app.begun and not sent
        assert not app.begun and app.open
        assert sent == ([] if mode == "stop" else [(" ".join(fragments), False)])
        if mode == "stop":
            assert app.discarded >= start
    else:
        phrase = "Scroll down"
        play(1.6, .1)
        if mode == "releasing":
            assert until(lambda: voice.ears.model.asked > 1)
            app._key_up(None)  # preview is still queued on the app thread
        assert until(lambda: _dispatch(app) and app.partial == phrase)
        if mode == "quick":
            assert sent == [(phrase, True)]
            play(1.5, .0005)
            assert not app.partial and sent == [(phrase, True)]
        else:
            assert not sent
            if mode == "hold":
                play(3, .0005)
                phrase = "Scroll down in the second window"
                play(.8, .1)
                app._key_up(None)
            assert until(lambda: _dispatch(app) and sent)
            assert sent == [(phrase, False)]
    assert not getattr(voice.ears, "failed_to_tell", "") and not getattr(voice, "failed", "")


@pytest.mark.parametrize("when", ["before", "during", "buffered", "after", "manual"])
def test_short_answer_dates_from_the_first_window(monkeypatch, after_install, when):
    """Five voiced windows are enough for 'yes', but too few for a hearing notification."""
    from terp import app as application
    app, opened = after_install
    reading, release = threading.Event(), threading.Event()
    replies = []

    class Local(Reader):
        def read(self, frames, language=""):
            if not np.any(frames):  # warm-up
                return ""
            reading.set()
            assert release.wait(3)
            return "Yes."

        def settle(self):
            pass

    monkeypatch.setattr(ears, "Local", Local)
    app._open()
    assert until(lambda: opened and app.parts.voice.ears.ready.is_set())
    app.job, app.phase = application.Next("practice"), "working"
    app.settings["manual_approval"] = when == "manual"
    now = time.monotonic()
    epoch = time.time() - now
    monkeypatch.setattr(application, "time", SimpleNamespace(monotonic=lambda: now, time=lambda: epoch + now))

    def play(frames):
        nonlocal now
        for frame in frames:
            now += .02
            opened[0].frame_end = now
            opened[0].feed(frame)

    try:
        play(sound(.96, .0005))
        if when in ("after", "manual"):
            app._ask("Continue the practice?", replies.append)
            play(sound(.16, .0005))
        lead = .02 if when == "buffered" else .04
        play(sound(lead, .01))
        if when in ("during", "buffered"):
            app._ask("Continue the practice?", replies.append)
            now += .2   # the rest of the first window may arrive late
        play(sound(.16 - lead, .01) + sound(.12, .0005))
        assert reading.wait(1)
        if when == "before":
            app._ask("Continue the practice?", replies.append)
        now += .2
        release.set()
        assert until(lambda: _dispatch(app) and app.partial == "Yes.")
        play(sound(.6, .0005))
        assert until(lambda: _dispatch(app) == "listening" and not app.partial)
        assert replies == ([True] if when == "after" else [])
        assert (app.phase == "holding") == (when != "after")
    finally:
        release.set()


@pytest.mark.parametrize("mode", ["soft", "held", "aged", "reset", "released", "next hold"])
def test_voice_approval_dates_the_sound_kept_before_a_phrase(monkeypatch, mode):
    from terp import app as application
    monkeypatch.setattr(models, "have", lambda name: False)
    now = time.monotonic()
    epoch = time.time() - now
    monkeypatch.setattr(application, "time", SimpleNamespace(monotonic=lambda: now, time=lambda: epoch + now))
    app = application.Assistant(SimpleNamespace(settings={}, services=None, pilot=None, voice=None))
    app.open, app.job = True, application.Next("practice")
    replies, reads, heard = [], [], []
    e = ears.Ears(lambda text, final: heard.append((text, final, e.began)))
    # Three isolated peaks fall short of a phrase. The next two voiced
    # windows will still include them unless they aged out or were dropped.
    first = ["hold"] + [5000] * 5 + ["let go"] if mode == "released" else [5000, 0] * 3
    gap = (["drop"] if mode == "reset" else []) + [0] * (16 if mode in ("aged", "next hold") else 2)
    answer = [1000] * 4
    if mode in ("held", "next hold"):
        answer = ["hold", *answer, "let go"]
    frames = iter([0] * 20 + first + ["ask"] + gap + answer + [0] * 42)

    def get():
        nonlocal now
        if not e.sound.empty():
            return e.sound.get_nowait()
        x = next(frames, None)
        if x == "ask":
            heard.clear()
            app._ask("Continue the practice?", replies.append)
            x = next(frames)
        now += ears.WINDOW / ears.RATE
        return now, np.full(ears.WINDOW, x, dtype="<i2").tobytes() if isinstance(x, int) else x

    def read(job, final):
        sound, done = job
        reads.append(float(sound.max()) > .1)   # only the older peaks
        done("Yes.")

    e._listen(SimpleNamespace(get=get), SimpleNamespace(idle=False, put=read))
    old = mode in ("soft", "held")
    assert reads[-1] == old and heard[-1][1]
    for result in heard:
        app._captured(*result)
    assert replies == ([] if old else [True])


@pytest.mark.parametrize("change", ["delay", "muted", "recovered", "speaking", "gone", "retry", "no", "stop", "partial", "at reply"])
def test_queued_voice_approval_requires_the_same_capture(monkeypatch, change):
    """A real final is in the app queue. Before the app runs, capture or the answer can change."""
    from terp import app as application
    now = 100.
    clock = SimpleNamespace(monotonic=lambda: now, time=lambda: now + 1000)
    monkeypatch.setattr(application, "time", clock)
    monkeypatch.setattr(talk, "time", clock)
    monkeypatch.setattr(models, "have", lambda name: False)
    voice = talk.Talk.__new__(talk.Talk)  # no audio or event threads
    voice.wary = False
    voice.doubt = None
    voice.echo = talk.Echo()
    voice.live, voice.closed, voice.held, voice.paused, voice.muted = True, False, False, False, False
    voice.capture_done, voice.capture_cutoff, voice.answers, voice.stop_at = False, 0., 0, 0.
    voice.trouble = voice.shown = voice.doing = ""
    voice.lock, voice.before, voice.settings = threading.RLock(), [], {"ears": "local"}
    voice.tongue = SimpleNamespace(speaking=False, waiting=False, recent=lambda _: "")
    voice.hush = voice.stop = lambda: None
    voice._new_ears()
    app = application.Assistant(SimpleNamespace(settings={}, services=None, pilot=None, voice=voice,
                                                later=lambda *_: None, hush=lambda: None))
    voice.tell = {"captured": app.captured, "state": app.voice_is}
    voice._send = lambda event, *args: voice.tell.get(event) and voice.tell[event](*args)
    app.open, app.job = True, application.Next("practice")
    replies = []
    app._ask("Continue the practice?", replies.append)

    def speak(*answers):
        nonlocal now
        frames = iter(([0] * 20 + [2000] * 5 + [0] * 28) * len(answers))
        words = iter(answers)
        def get():
            nonlocal now
            if not voice.ears.sound.empty():
                return voice.ears.sound.get_nowait()
            now += .032
            x = next(frames, None)
            return now, None if x is None else np.full(ears.WINDOW, x, dtype="<i2").tobytes()
        jobs = SimpleNamespace(idle=False, put=lambda job, final: job[1](next(words)))
        voice.ears._listen(SimpleNamespace(get=get), jobs)
        # A swallowed listener error must not look like a rejected approval.
        assert not getattr(voice.ears, "failed_to_tell", "")

    if change in ("no", "stop"):
        speak("Yes.", "No." if change == "no" else "Stop.")
    else:
        speak("Yes.")
    now += 3
    if change == "at reply":
        def during_echo(*_):
            voice._trouble("muted", "")
            voice._trouble("", "")
            return False
        app._echo = during_echo
    elif change == "partial":
        # The release timer can commit a slow preview without its final.
        app._captured("Yes.", False, voice.ears.began)
        voice._trouble("muted", "")
        voice._trouble("", "")
        app._commit(app.partial)
    elif change == "retry":
        monkeypatch.setattr(mic, "tool", lambda: "fake")
        monkeypatch.setattr(mic, "AGAIN", (0,))
        stream = mic.Mic(lambda _: None, voice._trouble)
        def capture(end, *_):
            if stream.frame_end:
                mic.Zeros(stream, "").see(bytes([1]) * mic.BYTES)
                end.set()
            stream.frame_end = now
            return "gone", mic.GONE
        stream._program = capture
        stream._loop(threading.Event())
    elif change in ("muted", "recovered", "speaking", "gone"):
        voice.tongue.speaking = change == "speaking"
        voice._trouble("gone" if change == "gone" else "muted", "")
        if change in ("recovered", "speaking"):
            voice._trouble("", "")
    _dispatch(app)
    if change == "delay":
        assert replies == [True]
    elif change in ("no", "stop"):
        assert replies == [False]
    else:
        assert not replies and app.phase == "holding"
        if change in ("recovered", "retry"):
            speak("Yes.")
            _dispatch(app)
            assert replies == [True]


def test_only_the_current_microphone_can_interrupt_a_reply(monkeypatch):
    class Stream:
        open = False
        def __init__(self, feed, trouble, device): self.report = trouble
        def start(self): self.open = True
        def stop(self): self.open = False

    monkeypatch.setattr(mic, "Mic", Stream)
    voice = talk.Talk(dict(ears="local", voice="off", echo="off"))
    try:
        voice.live = True
        voice._open()
        old = voice.mic
        first = voice.capture_cutoff + .01
        monkeypatch.setattr(talk, "time", SimpleNamespace(monotonic=lambda: first + .1))
        voice._shut_mic()
        voice._open()
        assert voice.mic is not old and not voice.current_reply(first)
        old.open = True  # stale callback crossing a replacement
        old.report("gone", "")
        assert voice.current_reply(first + .2)
        voice.mic.report("muted", "")
        assert not voice.current_reply(first + .2)
    finally:
        voice.close()


def _inert_talk(monkeypatch):
    """Run Talk's real capture initialization without starting audio workers."""
    with monkeypatch.context() as quiet:
        quiet.setattr(talk, "threading", SimpleNamespace(
            RLock=threading.RLock, Lock=threading.Lock, Thread=lambda **_: SimpleNamespace(start=lambda: None)))
        quiet.setattr(talk.Talk, "_new_tongue", lambda self: None)
        voice = talk.Talk({"ears": "local"})
    voice.warm = lambda: None
    voice.tongue = SimpleNamespace(speaking=False, waiting=False, recent=lambda _: "", hush=lambda: (None, ""))
    return voice


def _capture_call(monkeypatch, clock, ready=True):
    """Queue the real Talk callbacks. Only the desktop, model and microphone are absent."""
    from fake import FakeBrain, FakeDesktop, FakeScreen, FakeServices, row
    from terp import app as application
    from terp.pilot import Pilot

    monkeypatch.setattr(application, "time", clock)
    monkeypatch.setattr(talk, "time", clock)
    monkeypatch.setattr(ears.Ears, "warm", lambda self: None)
    voice = _inert_talk(monkeypatch)
    screen = FakeScreen([row(1, "button", "Plus")], app="Home")
    desk = FakeDesktop(screen, calculator=FakeScreen([], key=2, app="Calculator"))
    brain = FakeBrain()
    pilot = Pilot(desk, FakeServices(), lambda: brain, lambda web: brain)
    pilot._settle = lambda: None
    app = application.Assistant(SimpleNamespace(
        settings={"ready": ready}, tests=False, voice=voice, services=None,
        pilot=pilot, desktop=desk, wait_pilot=lambda _: pilot, routine=lambda _: None,
        shut=lambda _: False, later=lambda *_: None, remember=lambda *_: None, hush=lambda: None,
        brains=SimpleNamespace(warm=lambda: None), deaf=lambda: ""))
    voice.tell = {"captured": app.captured, "state": app.voice_is}
    voice._send = lambda event, *args: voice.tell.get(event) and voice.tell[event](*args)

    def drain():
        for _ in range(40):
            if not app.job and app._line.empty():
                break
            fn, args, kwargs = app._line.get(timeout=2)
            fn(*args, **kwargs)
        assert not app.job and app._line.empty()

    def say(at, text="Open Calculator", final=True):
        voice.ears.began = at
        voice.ears.heard(text, final)

    app._shows.append(lambda _: None)
    return app, voice, desk, screen, brain, drain, say


@pytest.mark.parametrize("change", [
    "closed", "setup", "before", "between", "hangup", "stop", "manual mute",
    "retrying", "recovered", "muted", "preview", "pending launch", "pending suffix",
    "held final", "held mute", "delay", "cold hold", "stop during retry",
])
def test_capture_must_belong_to_this_call(monkeypatch, change):
    from fake import FakeScreen
    now = 100.
    clock = SimpleNamespace(monotonic=lambda: now, time=lambda: now + 1000)
    app, voice, desk, screen, brain, drain, say = _capture_call(monkeypatch, clock, change != "setup")
    if change != "closed":
        app.talk()
        drain()
    now = 101.
    if change in ("between", "hangup"):
        app.hang_up()
        drain()
        now = 102.
        app.talk()
        drain()
    if change == "stop":
        app.stop()
    if change == "manual mute":
        app._mute(True)
        app._mute(False)
    if change.startswith("pending"):
        app._installed = {"calculator", "calculator plus"}
        desk.apps.add("calculator plus")
        desk.others["calculator plus"] = FakeScreen([], key=3, app="Calculator Plus")
    if change == "cold hold":
        voice.capture_done = True  # model finishes a valid hold after the mic closes
    if change == "stop during retry":
        app.watches = [SimpleNamespace(repeat=True)]
    now = 104.
    onset = {"before": 99.9, "between": 101.2}.get(change, 100.8)
    if change.startswith("held"):
        app._captured("Scroll down", False, onset)
        app._captured("Open Calculator", True, onset)
        assert app.held_final
    elif change == "preview":
        say(onset, "Scroll down", False)
    else:
        say(onset, "Stop." if change == "stop during retry" else "Open Calculator")
    if change.startswith("pending"):
        drain()
        assert app._opening and not desk.did
    if change == "held mute":
        app._mute(True)
        app._mute(False)
    if change in ("retrying", "recovered", "muted", "preview", "pending launch", "pending suffix",
                  "held final", "stop during retry"):
        voice._trouble("muted" if change in ("muted", "recovered") else "retrying", "")
        if change != "muted":
            voice._trouble("", "")
    if change == "pending suffix":
        now += .4
        say(now, "Plus")
    if change in ("delay", "cold hold"):
        now += 31
    drain()
    if change.startswith("pending"):
        now += 1
        app._tick()
        drain()
    assert not app.watches and not brain.asked and not screen.pressed
    if change == "preview":
        assert not screen.did
    if change in ("delay", "cold hold"):
        assert desk.did == ["open calculator"]
    else:
        assert not desk.did
    if change in ("retrying", "recovered", "between", "stop", "manual mute"):
        now += 1
        say(now)
        drain()
        assert desk.did == ["open calculator"]


@pytest.mark.parametrize("change", [
    "first", "first delayed", "same stop", "same hangup", "retry", "recognizer", "replacement",
])
def test_first_capture_in_the_same_clock_tick(monkeypatch, change):
    now = 100.
    clock = SimpleNamespace(monotonic=lambda: now, time=lambda: now + 1000)
    app, voice, desk, screen, brain, drain, say = _capture_call(monkeypatch, clock)
    app.talk()
    drain()
    if change == "first delayed":
        app._installed = {"calculator", "calculator plus"}
    elif change == "same stop":
        app.stop()
    elif change == "same hangup":
        app.hang_up()
        app.talk()
    drain()
    assert voice.capture_cutoff == now and not voice.current_reply(now)
    say(now)
    if change == "retry":
        voice._trouble("retrying", "")
        voice._trouble("", "")
    elif change == "recognizer":
        voice.change(ears_model="alternate")
    elif change == "replacement":
        app.parts.voice = _inert_talk(monkeypatch)
    drain()
    if change == "first delayed":
        assert app._opening and not desk.did
        now += 1.
        app._tick()
        drain()
    assert desk.did == (["open calculator"] if change.startswith("first") else [])
    assert not brain.asked
    if change in ("retry", "recognizer"):
        assert not voice.current_reply(now)
        now += .1
        say(now)
        drain()
        assert desk.did == ["open calculator"]


@pytest.mark.parametrize("lead,tail,retry,opens", [
    ("Open", "Calculator", False, True),
    ("Open", "Calculator", True, False),
    ("Open", "Open Calculator", True, True),
    ("Remind me tomorrow", "Open Calculator", True, False),
    ("Type", "Open Calculator", True, False),
])
def test_a_continuation_cannot_cross_recovery(monkeypatch, lead, tail, retry, opens):
    now = 100.
    clock = SimpleNamespace(monotonic=lambda: now, time=lambda: now + 1000)
    app, voice, desk, screen, brain, drain, say = _capture_call(monkeypatch, clock)
    app.talk()
    drain()
    now += 1.
    say(now - .1, lead)
    drain()
    assert app.begun and not desk.did
    if retry:
        now += .05
        voice._trouble("retrying", "")
        voice._trouble("", "")
        drain()
    now += .3
    say(now, tail, False)
    drain()
    assert not desk.did and not screen.did and not brain.asked
    say(now, tail)
    drain()
    assert not app.begun and not screen.did and not brain.asked
    assert desk.did == (["open calculator"] if opens else [])
    now += 1.
    say(now)
    drain()
    assert len(desk.did) == 1 + int(opens)


def test_stop_discards_queued_speech_but_keeps_listening(monkeypatch, after_install):
    from terp import app as application
    app, _ = after_install
    app.open, app.phase = True, "listening"
    accepted = []
    app._half = lambda text: accepted.append((text, False))
    app._commit = lambda text: accepted.append((text, True))
    old = now = time.monotonic()
    monkeypatch.setattr(application, "time", SimpleNamespace(monotonic=lambda: now, time=time.time))
    app.stop()
    app.captured("Old request", False, old)
    app.captured("Old request", True, old)
    _dispatch(app)
    assert app.open and not accepted
    now += .1
    fresh = now
    app.captured("New request", False, fresh)
    app.captured("New request", True, fresh)
    _dispatch(app)
    assert accepted == [("New request", False), ("New request", True)]


def test_an_undated_yes_cannot_answer(after_install):
    from terp.app import Next
    app, _ = after_install
    app.open, app.job = True, Next("practice")
    replies = []
    app._ask("Continue the practice?", replies.append)
    app.heard("Yes.", True)
    app.captured("Yes.", True, 0.0)
    app.captured("Yes.", True, app.voice_after)
    _dispatch(app)
    assert not replies and app.phase == "holding"


@pytest.mark.parametrize("mode", ["finish", "stop", "timeout", "silence"])
def test_release_during_recognizer_load(monkeypatch, after_install, mode):
    app, opened = after_install
    load, read = threading.Event(), threading.Event()
    said = []

    class Local(Reader):
        def __init__(self, name):
            assert load.wait(4)
            super().__init__(lambda _: "Open Firefox" if read.wait(4) else "")

        def read(self, frames, language=""):
            return super().read(frames) if np.any(frames) else ""  # skip the warm-up silence

        def settle(self):
            pass

    monkeypatch.setattr(ears, "Local", Local)
    app._said = lambda text, *_: said.append(text)
    try:
        app._key_down(None)
        voice = app.parts.voice
        assert until(lambda: opened and _dispatch(app) == "loading", 1)
        for frame in sound(.3, .0005) + sound(.6, .0005 if mode == "silence" else .1):
            opened[0].feed(frame)
        app.pressed -= 1
        app._key_up(None)
        assert until(lambda: voice.doing == ("" if mode == "silence" else "reading"), 1)
        assert until(lambda: not opened[0].open, 1) and not voice.ears.ready.is_set()
        captured = voice.count
        opened[0].feed(sound(.02, .2)[0])  # a final packet arriving after the cutoff
        assert voice.count == captured
        if mode == "stop":
            app._stop()
        else:
            app.released -= 65 if mode == "timeout" else .7
            app._tick()
        if mode == "finish":
            assert app.open and app.settling and not said
            drained = threading.Event()
            voice.line.put(voice._open)  # a queued reopen must not resume capture
            voice.line.put(drained.set)
            assert drained.wait(1) and len(opened) == 1 and not opened[0].open
            app.released -= 7
            load.set()
            assert until(lambda: _dispatch(app) == "reading", 1)
            app._tick()
            assert app.open and app.settling and not said and not any(m.open for m in opened)
        else:
            assert not app.open and not opened[0].open
            if mode == "timeout":
                assert app.failed and "type" in app.line
            if mode == "silence":
                assert not app.failed, app.line
        load.set()
        read.set()
        assert until(lambda: voice.ears.ready.is_set() and voice.ears.jobs.idle, 1)
        if mode == "finish":
            assert until(lambda: _dispatch(app) == "listening", 1)
            assert voice.ears.model.asked == 1
        _dispatch(app)
        app._tick()
        assert not app.open and not any(m.open for m in opened)
        assert said == (["Open Firefox"] if mode == "finish" else [])
    finally:
        load.set()
        read.set()


@pytest.mark.parametrize("mode", ["cold hold", "warm hold", "tap"])
def test_approval_after_shortcut_release(monkeypatch, after_install, mode):
    from terp.app import CLICK
    from terp.face import Face

    app, opened = after_install
    load = threading.Event()
    prompts, notes, spoken, replies = [], [], [], []
    ui = SimpleNamespace(ask=lambda question, answer: prompts.append(answer), note=notes.append,
                         quit=lambda: None, level=lambda x: None, answered=lambda yes: None)
    Face(app, ui=ui)  # exercise the actual helper text and the button bound to this question

    class Local(Reader):
        def __init__(self, name):
            assert load.wait(4)
            super().__init__(lambda _: "Send it")

        def settle(self):
            pass

    def request(job):
        app.job = job
        app._ask("Send the draft?", replies.append)

    monkeypatch.setattr(ears, "Local", Local)
    app._request = request
    try:
        app._key_down(None)
        voice = app.parts.voice
        app.settings["speaks"] = True
        voice.say = spoken.append
        assert until(lambda: opened and _dispatch(app) == "loading", 1)
        if mode == "warm hold":
            load.set()
            assert voice.ears.ready.wait(1)
        for frame in sound(.3, .0005) + sound(.6, .1):
            opened[0].feed(frame)
        app.pressed = time.monotonic() - (0 if mode == "tap" else 1)
        app._key_up(None)
        assert until(lambda: not voice.held, 1)
        load.set()
        assert until(lambda: _dispatch(app) and prompts, 1)
        assert len(prompts) == 1 and app.phase == "holding"
        if mode == "cold hold":
            assert not opened[0].open
            assert "Click Yes" in notes[-1] and "Click Yes" in spoken[-1]
            app._said("the weather is nice", app.asked_at + 1)
            app._said("yes", app.asked_at + 1)
            assert app.sub == notes[-1] and not replies
            assert until(lambda: time.time() - app.asked_at > CLICK, 1)
            prompts[0](True)
            _dispatch(app)
            assert not opened[0].open and len(opened) == 1
            assert not app.settings.get("manual_approval")
        else:
            assert opened[0].open and notes[-1] == "Say yes or no" and spoken[-1].endswith("Should I?")
            app._said("yes", app.asked_at + 1)
        assert replies == [True]
    finally:
        load.set()


@pytest.mark.parametrize("release_first", [False, True])
def test_cold_hold_cannot_end_a_new_hands_free_call(monkeypatch, after_install, release_first):
    app, opened = after_install
    load, alarms = threading.Event(), []

    class Local(Reader):
        def __init__(self, name):
            assert load.wait(4)
            super().__init__(lambda _: "")

    def timer(delay, fire):
        return SimpleNamespace(start=lambda: alarms.append(fire))

    monkeypatch.setattr(ears, "Local", Local)
    monkeypatch.setattr(talk.threading, "Timer", timer)
    try:
        app._key_down(None)
        voice = app.parts.voice
        assert until(lambda: opened and _dispatch(app) == "loading", 1)
        app.pressed -= 1
        app._key_up(None)
        assert opened[0].open  # last-word grace
        if release_first:
            alarms[0]()
            assert not opened[0].open
        app._stop()
        app._key_down(None)
        assert until(lambda: len(opened) == 2 and opened[1].open, 1)
        app.pressed = time.monotonic()  # tap, not another hold
        app._key_up(None)
        if not release_first:
            alarms[0]()
            assert voice.held and opened[1].open
        alarms[1]()
        assert app.open and not app.settling and not voice.held and opened[1].open
        frame = sound(.02, .1)[0]
        start = voice.count
        opened[0].feed(frame)
        assert voice.count == start
        opened[1].feed(frame)
        assert voice.count == start + 1
        load.set()
        assert voice.ears.ready.wait(1) and opened[1].open
    finally:
        load.set()


@pytest.mark.parametrize("stage", ["load", "warm"])
def test_async_recognizer_failure_closes_the_mic(monkeypatch, after_install, stage):
    app, opened = after_install
    release = threading.Event()

    class Local(Reader):
        def __init__(self, name):
            assert release.wait(3)
            if stage == "load":
                raise core.Down("Broken model")

        def read(self, sound, language=""):
            raise RuntimeError("sensitive file path")

    monkeypatch.setattr(ears, "Local", Local)
    try:
        app._open()
        voice = app.parts.voice
        assert until(lambda: opened and _dispatch(app) == "loading", 1)
        release.set()
        assert until(lambda: not opened[0].open, 1)  # even before the app processes events
        assert until(lambda: _dispatch(app) and not app.open, 1)
        assert voice.ears.failed and voice.ears.failed in app.line and "sensitive" not in app.line
        app._open()
        assert not app.open and app.parts.voice is voice and len(opened) == 1
    finally:
        release.set()


def test_chinese_never_uses_an_english_recognizer(monkeypatch):
    from terp.wiring import Parts
    monkeypatch.setattr(models, "have", lambda k: k in ("parakeet", "parakeet-many"))
    monkeypatch.setattr(ears, "Local", lambda name: pytest.fail("loaded " + name))
    assert ears.best("en") == "parakeet" and ears.best("") == "parakeet-many"
    voice = object.__new__(talk.Talk)
    voice.ears = SimpleNamespace(failed="")
    app = SimpleNamespace(voice=voice, settings=dict(language="zh"))
    assert "Chinese" in Parts.deaf(app)
    for name in ("", "parakeet-many", "whisper", "whisper:tiny.en"):
        with pytest.raises(core.Down, match="Chinese"):
            ears.load(dict(language="zh", ears_model=name))
    monkeypatch.setattr(models, "have", lambda k: False)
    app.settings["ears_model"] = "whisper:small"
    assert not Parts.deaf(app)                      # no Sherpa models needed


def test_chinese_speech_server_failure_does_not_guess_english(monkeypatch):
    monkeypatch.setattr(models, "have", lambda k: k == "parakeet")
    notes = []
    listener = ears.Ears(lambda *_: None, dict(language="zh", ears="server"), note=notes.append)
    listener.model = object.__new__(ears.Server)
    listener.model.name = "test"

    def unavailable(sound, language):
        assert language == "zh"
        raise core.Down("unavailable")
    listener.model.read = unavailable
    with pytest.raises(core.Down, match="Chinese"):
        listener._words(None)
    assert not notes and listener.spare is None


def test_fewer_threads_on_a_busy_pc(monkeypatch):
    load = [0.0]
    monkeypatch.setattr(ears.os, "getloadavg", lambda: (load[0],) * 3)
    monkeypatch.setattr(ears.os, "cpu_count", lambda: 4)
    monkeypatch.setattr(ears.os, "sched_getaffinity", lambda pid: range(4))
    m = ears.Local.__new__(ears.Local)
    m.model = None
    loaded = []
    monkeypatch.setattr(ears.Local, "_load", lambda self: (setattr(self, "threads", ears.threads()), loaded.append(self.threads)))
    m._load()
    for load[0], m.slow in ((12, False), (12, True), (12, True), (4, False), (1, False), (1, False)):
        m.settle()
    assert loaded == [3, 1, 3]


def test_nobody_to_ask(monkeypatch, tmp_path):
    monkeypatch.setenv("TERPPILOT_MODELS", str(tmp_path))
    with pytest.raises(core.Down, match="no speech model"):
        ears.load({})


# ---- a speech server ----

@pytest.fixture
def server():
    seen = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            seen.append((self.path, body, self.headers.get("Authorization")))
            if "speech" in self.path:
                f = io.BytesIO()
                with wave.open(f, "wb") as w:
                    w.setparams((2, 2, 24000, 0, "NONE", ""))
                    w.writeframes(np.full(4800, 1000, "<i2").tobytes())
                out = f.getvalue()
            else:
                out = json.dumps(dict(text=" Open the mail.")).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), H) as s:
        thread = threading.Thread(target=s.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{s.server_port}/v1", seen
        finally:
            s.shutdown()
            thread.join(timeout=2)


def test_server(server, monkeypatch):
    at, seen = server
    monkeypatch.setenv("MY_KEY", "abc")
    r = ears.load(dict(ears="server", ears_address=at, ears_server_model="parakeet", ears_key="MY_KEY"))
    assert r.read(np.zeros(1600, np.float32), "en").strip() == "Open the mail."
    assert seen[0][0] == "/v1/audio/transcriptions" and b"parakeet" in seen[0][1] and b"RIFF" in seen[0][1] and seen[0][2] == "Bearer abc"
    raw, rate = tongue.Server(at, "kokoro").sound("Hello.", 1)
    assert rate == 24000 and len(raw) == 4800 and set(np.frombuffer(raw, "<i2")) == {1000}


def test_speech_does_not_travel_in_the_open(monkeypatch):
    monkeypatch.setenv("MY_KEY", "geheim")
    for address, key in (("http://speech.example.com/v1", ""), ("http://192.168.1.5:8000/v1", "MY_KEY")):
        with pytest.raises(core.Down, match="without https"):
            ears.Line(address, key)
    ears.Line("https://speech.example.com/v1", "MY_KEY"), ears.Line("http://192.168.1.5:8000/v1"), ears.Line("http://127.0.0.1:8000/v1", "MY_KEY")


def test_the_words_are_not_on_a_command_line(monkeypatch, tmp_path):
    """Everybody on this PC can read those."""
    said, tool = tmp_path / "said", tmp_path / "spd-say"
    tool.write_text(f'#!/bin/sh\n[ "$1" = -O ] && printf "OUTPUT MODULES\\nespeak-ng\\n" && exit\necho "$@" >{said}.args\ncat >{said}\n')
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    assert tongue.Dispatcher().talk("!-!SET your code is 4711", 1, lambda: False)
    assert "4711" not in Path(f"{said}.args").read_text() and said.read_text() == " !-!SET your code is 4711\n"


def test_server_is_away():
    with pytest.raises(core.Down, match="nobody answers"):
        ears.Server("http://127.0.0.1:9/v1").read(np.zeros(1600, np.float32))
    with pytest.raises(core.Down, match="not a web address"):
        ears.Server("file:///etc/passwd")


# ---- talking ----

def test_clauses():
    assert tongue.clauses("Hello, Priya. It is 5.5 or so? Yes") == [("Hello", ","), ("Priya", "."), ("It is 5.5 or so", "?"), ("Yes", ".")]


@pytest.mark.skipif(not tongue.shutil.which("espeak-ng"), reason="no espeak-ng")
def test_last_letter_is_said():
    assert tongue.phonemes("Stop.", "en-us").endswith("p.") and tongue.phonemes("Play it, then stop!", "en-us").count(",") == 1


class Voice:
    routed, languages, name = True, (), "fake"

    def __init__(self):
        self.said = []

    def sound(self, text, speed):
        self.said.append(text)
        return b"\x10\x10" * 3200, 16000


@pytest.fixture
def talking(monkeypatch):
    v = Voice()
    monkeypatch.setattr(tongue, "pick", lambda settings, note=None: v)
    monkeypatch.setattr(tongue, "player", lambda rate, sink="": ["cat"])
    t = tongue.Tongue()
    yield t, v
    t.close()


def test_sentence_by_sentence(talking):
    t, v = talking
    add = t.flow()
    add("First one. Sec")
    assert until(lambda: "First one." in v.said) and not any("Sec" in x for x in v.said)
    add("ond one. And the")
    add.end("First one. Second one. And the last.")
    assert until(lambda: not t.waiting and not t.speaking) and [x for x in v.said if x != "Ready."] == ["First one.", "Second one.", "And the last."]


def test_hush(talking):
    t, v = talking
    add = t.flow()
    add("First one. Second one. Third one. ")
    assert until(lambda: t.speaking)
    start = time.monotonic()
    said, rest = t.hush()
    assert time.monotonic() - start < .05 and rest.endswith("Third one.")
    add("Fourth one. ")                                 # the rest of an answer that was cut off stays unsaid
    add.end()
    assert until(lambda: not t.speaking) and not t.waiting and not any("Fourth" in x for x in v.said)
    t.say("Something new.")
    assert until(lambda: "Something new." in v.said)


def test_pause_goes_on(talking):
    t, v = talking
    t.say("First one. Second one.")
    assert until(lambda: t.speaking)
    t.pause(True)
    time.sleep(.5)
    assert t.waiting
    t.pause(False)
    assert until(lambda: not t.waiting)


def test_read_out():
    assert aloud.spoken("It is $5.50 at 9:30.") == "It is 5 dollars and 50 cents at 9 30."


@pytest.mark.parametrize("text, said", [
    ("17 - 4 = 13.", "17 minus 4 equals 13."), ("4 - 17 = -13.", "4 minus 17 equals minus 13."), ("9.5 – 2.5 = 7.", "9.5 minus 2.5 equals 7."), ("2-8 = -6.", "2 minus 8 equals minus 6."), ("1,200-300 = 900.", "1,200 minus 300 equals 900."), ("8 -2 = 6.", "8 minus 2 equals 6."),
    ("$20 - $5 = $15.", "20 dollars minus 5 dollars equals 15 dollars."), ("10 + 5 - 3 = 12.", "10 plus 5 minus 3 equals 12."), ("3 × 4 = 12 and 100 / 4 = 25.", "3 times 4 equals 12 and 100 divided by 4 equals 25."),
    ("Pages 2-8.", "Pages 2 to 8."), ("1-10 = 5 points, 11 - 20 = 10 points.", "1 to 10 equals 5 points, 11 to 20 equals 10 points."), ("It costs $10-20.", "It costs 10 to 20 dollars."), ("Room 12 - 4 people.", "Room 12, 4 people."), ("2026-12-29 = 5.", "December 29, 2026 equals 5."),
    ("10 - 2 x 3 = 4.", "10 minus 2 times 3 equals 4."), ("100 / 3 = 33.3 and 5 / 0 = 0.", "100 divided by 3 equals 33.3 and 5 / 0 equals 0."), ("Work is 9-5 = 8 hours.", "Work is 9-5 equals 8 hours."), ("2023-24 = 58 wins.", "2023-24 equals 58 wins."), ("1-10 = -5 points.", "1 to 10 equals minus 5 points."), ("10 - 3 - 2 = 32 points.", "10, 3, 2 equals 32 points."),
    ("10 x 15 = 4 x 6 inches.", "10 by 15 equals 4 by 6 inches."), ("5 x 7 = $2.", "5 by 7 equals 2 dollars.")])
def test_a_sum_is_read_as_one(text, said):
    assert aloud.spoken(text) == said == aloud.spoken(text, True)


@pytest.mark.parametrize("text, said", [
    ("2 x 3 = 6 x 9 inches.", "2 by 3 equals 6 by 9 inches."),
    ("2 x 3 = 6×9.", "2 by 3 equals 6 by 9."),
    ("9-5 = 4-10.", "9-5 equals 4 to 10."),
    ("12-7 = 5/11.", "12-7 equals 5 out of 11."),
    ("2 x 3 = 6:30.", "2 by 3 equals 6 30."),
    ("5 / 0 = 5000.", "5 / 0 equals 5000."),
    ("0 / 0 = 0.", "0 / 0 equals 0."),
    ("2 x 3 = 6 xylophones.", "2 times 3 equals 6 xylophones."),
    ("2 x 600 = 1,200.", "2 times 600 equals 1,200."),
])
def test_only_a_single_result_makes_an_equation(text, said):
    assert aloud.spoken(text) == said == aloud.spoken(text, True)


def test_a_long_decimal_in_a_confirmation():
    text = "1 + 1 = 2." + "0" * 310
    assert aloud.spoken(text) == "1 plus 1 equals something very long"
    assert aloud.spoken(text, True) == "1 plus 1 equals 2." + "0" * 310


@pytest.mark.parametrize("text, first, second", [
    ("The closing date is 07/11.", "The closing date is July 11.", "The closing date is November 7."), ("Due date: 3/4", "Due date: March 4", "Due date: April 3"), ("The date was 5/24.", "The date was May 24.", "The date was May 24."), ("Finish by 07/11.", "Finish by July 11.", "Finish by November 7."),
    ("I answered 7/11 correctly.", *["I answered 7 out of 11 correctly."] * 2), ("Update: 3/4 are done.", *["Update: three quarters are done."] * 2),
    ("Up to date: 7/11 packages.", *["Up to date: 7 out of 11 packages."] * 2), ("Out-of-date: 2/12.", *["Out-of-date: 2 out of 12."] * 2), ("Progress to date is 3/4.", *["Progress to date is three quarters."] * 2), ("Done by the due date: 7/11.", *["Done by the due date: 7 out of 11."] * 2),
    ("The sell-by date is 07/11.", "The sell-by date is July 11.", "The sell-by date is November 7."), ("According to him the closing date is 5/24.", *["According to him the closing date is May 24."] * 2)])
def test_a_date_is_no_fraction(monkeypatch, text, first, second):
    for month_first, said in ((True, first), (False, second)):
        monkeypatch.setattr(aloud, "month_first", lambda: month_first)
        assert aloud.spoken(text) == said


# ---- "stop", heard by a model of its own ----

class Spots:
    """Hears "stop" in everything that is this loud."""

    def begin(self):
        self.n = 0

    def hears(self, sound):
        self.n += bool(np.abs(sound).max() > .2)
        return self.n == 3


@pytest.fixture
def spotting(monkeypatch):
    monkeypatch.setattr(ears, "spot", lambda settings: Spots())


def test_misheard_stop(hearing, spotting):
    e, got = hearing(lambda s: "Dump.")
    feed(e, sound(1, .0005) + sound(.4, .1) + sound(1, .0005))
    assert until(lambda: [x for x in got if x[1]]) == [("Stop.", True)]


def test_slow_stop_is_looked_at_twice(hearing, spotting):
    e, got = hearing(lambda s: "Dump.")
    feed(e, sound(1, .0005) + sound(.8, .1) + sound(1.5, .0005))
    assert until(lambda: [x for x in got if x[1]]) == [("Stop.", True)]


def test_stop_in_a_sentence(hearing, spotting):
    e, got = hearing(lambda s: "The bus stop is closed.")
    feed(e, sound(1, .0005) + sound(1.6, .1) + sound(2, .0005))
    assert until(lambda: [x for x in got if x[1]]) == [("The bus stop is closed.", True)]


@pytest.mark.parametrize("windows, decoded, final", [
    (3, "Go back.", "Stop."), (18, "Go back.", "Stop."), (30, "Go back.", "Stop."),
    (4, "Stop.", "Stop."), (55, "The bus stop is closed.", "The bus stop is closed."),
])
def test_stop_spotted_before_a_fast_decode(monkeypatch, windows, decoded, final):
    """A guess can start a quick command before the final Stop gets there."""
    heard, spotted = [], []
    e = ears.Ears(lambda t, done: heard.append((t, done)), spotted=lambda: spotted.append(True))
    e.ready.set()
    e.took = .1  # include mid-phrase guesses as well as reads during a pause
    monkeypatch.setattr(ears, "Gate", lambda: SimpleNamespace(talks=lambda frame, top: (bool(frame[0]), .1)))
    keyword = SimpleNamespace(begin=lambda: None, hears=lambda frame: not spotted and len(frame) == ears.WINDOW and bool(frame[0]))
    monkeypatch.setattr(ears, "spot", lambda settings: keyword)
    voice = np.full(ears.WINDOW, 2000, dtype="<i2").tobytes()
    frames = iter([voice] * windows + [bytes(len(voice))] * 80)
    # Deterministically return each model result before the next audio window.
    source = SimpleNamespace(get=lambda: e.sound.get_nowait() if not e.sound.empty() else (0., next(frames, None)))
    jobs = SimpleNamespace(idle=True, put=lambda job, final: job[1](decoded))
    e._listen(source, jobs)
    assert spotted and [t for t, done in heard if done] == [final]
    assert ("Go back.", False) not in heard
    if decoded == final:
        assert (decoded, False) in heard


def test_a_previous_stop_cannot_finish_held_dictation(hearing, spotting):
    e, got = hearing(lambda sound: "Some words.")
    feed(e, sound(1, .0005) + sound(.4, .1) + sound(1, .0005))
    assert until(lambda: [x for x in got if x[1]]) == [("Stop.", True)]
    e.hold(True)
    feed(e, sound(.4, .1) + sound(1, .0005))
    e.hold(False)
    assert until(lambda: len([x for x in got if x[1]]) == 2)
    assert [x for x in got if x[1]][-1] == ("Some words.", True)


@pytest.mark.parametrize("own, still, stops", [("I looked through your mail.", 9, True), ("I looked through your mail.", 0, False), ("The next stop is Hamburg.", 9, False)])
def test_stop_over_the_voice(talking, own, still, stops):
    heard = []
    t = talk.Talk(dict(ears="off", echo="off"), heard=lambda text, final: heard.append((text, final)))
    t.live = True
    t.say(own + " " + own)
    assert until(lambda: t.speaking)
    t._spotted()
    assert t.paused is ("stop" not in own)              # quiet at once, whatever comes next
    t.ears.still, t.ears.talking = still, not still
    time.sleep(.4)
    t._over_it()
    assert until(lambda: heard, 1 if stops else .2) == ([("Stop.", True)] if stops else [])
    assert "stop" in own or stops is not bool(t.tongue.waiting)
    t.close()


@pytest.mark.parametrize("own, said, counts", [("I looked through your mail.", "Later?", False), ("The next stop is Hamburg.", "Why?", False), ("I looked through your mail.", "Next.", True), ("I looked through your mail.", "Open Firefox.", True), ("Which city?", "Berlin.", True), ("I looked through your mail.", "Mister Miller called again.", True)])
def test_a_rest_of_echo_is_nobody(talking, own, said, counts):
    heard = []
    t = talk.Talk(dict(ears="off", echo="off"), heard=lambda text, final: heard.append(text))
    t.say(own)
    assert until(lambda: t.speaking)
    t._heard(said, True)
    assert until(lambda: heard, 1 if counts else .2) == ([said] if counts else [])
    t.close()


# ---- trouble is told in plain words ----

@pytest.mark.parametrize("broken", [tongue.subprocess.TimeoutExpired(["spd-say", "-C"], 2), FileNotFoundError(2, "No such file", "/x/y.onnx"), RuntimeError("ORT_FAIL 0x3"), OSError(5, "Input/output error")])
def test_no_raw_exceptions(monkeypatch, broken):
    class Broken(Voice):
        def sound(self, text, speed):
            raise broken
    notes = []
    monkeypatch.setattr(tongue, "pick", lambda settings, note=None: Broken())
    t = tongue.Tongue(note=notes.append)
    t.say("Hello.")
    assert until(lambda: notes) and not t.speaking
    assert notes[0].startswith("I cannot talk: ") and not any(x in notes[0] for x in ("Expired", "Error", "[", "/", "0x", "spd-say"))
    t.close()


def test_desktop_voice_that_hangs(monkeypatch):
    real = tongue.subprocess.Popen

    def run(cmd, **more):
        if "-O" in cmd:
            return tongue.subprocess.CompletedProcess(cmd, 0, "OUTPUT MODULES\nespeak-ng\n")
        raise tongue.subprocess.TimeoutExpired(cmd, 2)
    monkeypatch.setattr(tongue.shutil, "which", lambda x: "/usr/bin/" + x)
    monkeypatch.setattr(tongue.subprocess, "run", run)
    monkeypatch.setattr(tongue.subprocess, "Popen", lambda cmd, **more: real(["sleep", "60"], **more))
    clock = iter([0.0] + [1000.0] * 5)
    monkeypatch.setattr(tongue.time, "monotonic", lambda: next(clock, 1000.0))
    with pytest.raises(core.Down, match="does not answer"):
        tongue.Dispatcher().talk("Hello.", 1, lambda: False)


# ---- models ----

def test_fetch(monkeypatch, tmp_path):
    f = io.BytesIO()
    with tarfile.open(fileobj=f, mode="w:bz2") as t:
        for name in ("voice/a.onnx", "voice/test_wavs/x.wav", "voice/../../evil"):
            x = tarfile.TarInfo(name)
            x.size = 3
            t.addfile(x, io.BytesIO(b"abc"))
    data = f.getvalue()
    monkeypatch.setenv("TERPPILOT_MODELS", str(tmp_path / "m"))
    monkeypatch.setattr(models.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(data))
    m = models.Model("voice", "x", len(data), hashlib.sha256(data).hexdigest(), "x", "piper")
    monkeypatch.setitem(models.CATALOG, "x", m)
    monkeypatch.setitem(models.CATALOG, "bad", models.Model("voice", "x", len(data), "0" * 64, "x", "piper"))
    told = []
    at = models.fetch("x", lambda *a: told.append(a))
    assert models.have("x") and told[-1] == (len(data), len(data)) and sorted(p.name for p in at.rglob("*")) == [".whole", "a.onnx"]
    with pytest.raises(core.Trouble, match="threw it away"):
        models.fetch("bad")
    assert not models.have("bad") and [p.name for p in at.parent.iterdir()] == ["x"] and not (tmp_path / "evil").exists()


# ---- the microphone ----

def test_no_tool(monkeypatch):
    monkeypatch.setattr(mic, "tool", lambda: "")
    monkeypatch.setattr(mic, "AGAIN", (.01,))
    told = []
    m = mic.Mic(lambda f: None, lambda *a: told.append(a))
    m.start()
    assert until(lambda: told) and told[0][0] == "none" and until(lambda: not m.open)


def test_plugged_in_again(monkeypatch):
    """The sentence right after it was missed: up to two seconds passed until it was looked for again."""
    monkeypatch.setattr(mic, "tool", lambda: "arecord")
    back, opened = time.monotonic() + 1.6, []

    def program(self, end, how, device):
        if time.monotonic() < back:
            return "gone", mic.GONE
        opened.append(time.monotonic())
        end.wait(5)
        return "gone", mic.GONE
    monkeypatch.setattr(mic.Mic, "_program", program)
    m = mic.Mic(lambda f: None)
    m.start()
    assert until(lambda: opened) and opened[0] - back < .8
    m.stop()


def test_frames_and_silence(monkeypatch):
    monkeypatch.setattr(mic, "tool", lambda: "arecord")
    monkeypatch.setattr(mic, "is_muted", lambda d="": True)
    monkeypatch.setattr(mic.Mic, "command", lambda self, how, device: ["cat", "/dev/zero"])
    frames, told = [], []
    m = mic.Mic(frames.append, lambda *a: told.append(a[0]))
    m.start()
    assert until(lambda: "muted" in told) and len(frames[0]) == 640
    m.stop()
    n = len(frames)
    time.sleep(.05)
    assert len(frames) == n and not m.open


def test_call_without_ears(monkeypatch, tmp_path):
    monkeypatch.setenv("TERPPILOT_MODELS", str(tmp_path))
    opened, notes = [], []
    monkeypatch.setattr(mic.Mic, "start", lambda self: opened.append(1))
    t = talk.Talk(dict(voice="off", echo="off"), note=notes.append)
    t.start()
    assert until(lambda: notes) and "no speech model" in notes[0]
    t.close()
