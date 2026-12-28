"""The sound check: the voice says a few short sentences, and the microphone is turned down until it no longer drowns in them. If that is not enough, the voice gets softer.

A microphone that is boosted too far cuts the loud parts off. What is left of the voice then cannot be taken out again (echo cancelling needs
the whole sound), and TerpPilot hears words that nobody said. It begins with the level that the user has, and knows nothing about the PC:
20 down until it is clean, and then once 10 up, to stay as loud as possible. Nothing that is heard is kept.
"""
from __future__ import annotations

import re
import threading
import time
from concurrent.futures import Future
from dataclasses import dataclass
from typing import Callable

from .. import core
from . import ears as ears_
from . import mic as mic_
from . import tongue as tongue_
from .talk import Cancel

DOWN, UP, LEAST = 20, 10, 20            # steps in percent, and what it never goes below: softer than that nobody is heard
SOFTER = (80, 60)                       # the voice, where the lowest microphone was still too loud, or its level cannot be changed. Never louder than the user has it
CUT, FULL = .0005, .985                 # more than this share of the samples this near to the loudest there is: the sound was cut off
LEFT = .005                             # how loud the voice may still be behind echo cancelling. On a ThinkPad words were heard in it at .007, and none at .0013
LATE = 3.0                              # seconds that a sentence may take longer than it is
SENTENCES = ("This is a short sound check.", "I am listening to my own voice.", "The microphone gets a little softer now.", "Three small steps are often enough.", "Almost there, one more sentence.", "This is how I sound from here.")


@dataclass(frozen=True)
class Heard:
    cut: float                          # share of the samples that were cut off
    left: float                         # how loud the voice was behind echo cancelling

    @property
    def clean(self) -> bool:
        return self.cut <= CUT and self.left <= LEFT


@dataclass(frozen=True)
class Result:
    before: int | None                  # None: its level cannot be changed
    level: int | None                   # where the microphone is now
    clean: bool                         # False: nothing helped, and all is as it was
    voice: int = 100                    # how loud the voice has to be from now on, and how loud it was
    spoke: int = 100

    @property
    def changed(self) -> bool:
        return (self.level, self.voice) != (self.before, self.spoke)

    @property
    def say(self) -> str:
        if not self.clean:
            return "The microphone hears my voice too loudly at every level. Turn the loudspeaker down, or use a headset."
        did = [f"turned it down from {self.before}% to {self.level}%"] * (self.level != self.before) + [f"made my voice softer, {self.voice}%"] * (self.voice < self.spoke)
        if did:
            return f"The microphone was too loud. I {' and '.join(did)}."
        return "The microphone is fine" + f" at {self.level}%" * (self.level is not None) + "."


def settle(start: int, hear: Callable[[int], Heard]) -> tuple[int | None, list[tuple[int, Heard]]]:
    """The loudest level that is clean, to within 10, and all that was tried. None if there is none."""
    tried: list[tuple[int, Heard]] = []

    def clean(level: int) -> bool:
        tried.append((level, hear(level)))
        return tried[-1][1].clean
    level = start
    while not clean(level):
        if level <= LEAST:
            return None, tried
        level = max(LEAST, level - DOWN)
    if level < start and level + UP < tried[-2][0] and clean(level + UP):
        level += UP
    return level, tried


def _volumes(kind: str, name: str) -> tuple[int, ...]:
    # pactl prints "front-left: 65536 / 100% / 0.00 dB". The percentages
    # lose enough precision to miss another app changing the channel balance.
    got = mic_.run("pactl", f"get-{kind}-volume", name, wait=.5)
    return tuple(map(int, re.findall(r"\b(\d+)\s*/\s*\d+%", got)))


def _still(stopped: Callable[[], bool]) -> None:
    if stopped():
        raise core.Halt()


class Source:
    """One Pulse source. Only undo the exact channel levels we left on it."""

    def __init__(self, name: str = ""):
        self.name = name or mic_.run("pactl", "get-default-source", wait=.5).strip()
        if not self.name or self.name.endswith(".monitor"):
            raise core.Down(mic_.NONE)
        self.index = self._index()
        self.was = self.current = _volumes("source", self.index)

    def _index(self) -> str:
        for row in mic_.run("pactl", "list", "short", "sources", wait=.5).splitlines():
            fields = row.split("\t")
            if len(fields) > 1 and fields[1] == self.name and fields[0].isdigit():
                return fields[0]
        raise core.Down(mic_.GONE)

    def _read(self) -> tuple[int, ...]:
        if self._index() != self.index:
            raise core.Down(mic_.GONE)
        return _volumes("source", self.index)

    def verify(self) -> None:
        actual = self._read()
        if len(actual) != len(self.current):
            raise core.Down("I couldn't check the microphone level. Please check your sound settings.")
        if actual != self.current:
            raise core.Down("The microphone level changed, so I left it alone.")

    @property
    def level(self) -> int | None:
        return round(max(self.was) * 100 / 65536) if self.was else None

    @property
    def changed(self) -> bool:
        return self.current != self.was

    def _write(self, target: tuple[int, ...], stopped: Callable[[], bool]) -> None:
        _still(stopped)
        self.verify()
        _still(stopped)
        if target == self.current:
            return
        previous = self.current
        mic_.run("pactl", "set-source-volume", self.index, *map(str, target), wait=.5)
        # If readback itself fails, a later Undo must still be able to check
        # the attempted levels. A failed Undo retains the original receipt.
        if target != self.was:
            self.current = target
        actual = self._read()
        if actual != target:
            if actual == previous:
                self.current = previous
            raise core.Down("I couldn't verify the new microphone level. Please check your sound settings.")
        self.current = target

    def set(self, level: int, stopped: Callable[[], bool] = lambda: False) -> None:
        if level <= 0 or not self.was or not max(self.was):
            raise core.Down(mic_.MUTED)
        factor = min(1., (65536 * level / 100) / max(self.was))
        self._write(tuple(round(channel * factor) for channel in self.was), stopped)

    def back(self) -> None:
        if self.changed:
            self._write(self.was, lambda: False)


class Own(Cancel):
    """Under names of its own: a call that begins meanwhile, and this, never take each other's away."""
    EAR, MOUTH = "terppilot_check_ear", "terppilot_check_mouth"


class Room:
    """Says a sentence and listens to it, once as the microphone has it and once behind echo cancelling, as in a call."""

    def __init__(self, engine, source: str, stopped: Callable[[], bool]):
        self.engine, self.source, self.stopped, self.n = engine, source, stopped, 0
        self.cancel, self.raw, self.left, self.speaker = Own(), [], [], tongue_.Speaker()
        self.mics: list[mic_.Mic] = []
        self.failure = ""

    def _trouble(self, kind: str, text: str) -> None:
        if kind:
            self.failure = text or mic_.GONE

    def __enter__(self) -> "Room":
        self._still()
        try:
            if not self.cancel.start(self.source):
                raise core.Down("I can't set up echo cancelling with this sound system, so there is nothing to check. A headset always helps")
            self._still()
            self.speaker.sink = Own.MOUTH
            self.mics = [mic_.Mic(self.raw.append, self._trouble, self.source, pinned=True),
                         mic_.Mic(self.left.append, self._trouble, Own.EAR, pinned=True)]
            for m in self.mics:
                self._still()
                m.start()
            self._until(lambda: self.raw and self.left, 4)
            if not self.raw or not self.left:
                raise core.Down(mic_.NONE)
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_) -> None:
        self.speaker.quiet()
        for m in self.mics:
            m.stop()
        self.cancel.stop()

    def _still(self) -> None:
        _still(self.stopped)
        if self.failure:
            raise core.Down(self.failure)

    def _until(self, good: Callable[[], object], seconds: float) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end and not good():
            self._still()
            time.sleep(.02)
        self._still()

    def _say(self, raw: bytes, rate: int) -> None:
        """In small pieces, so that a stop counts at once. A loudspeaker that takes nothing any more is not waited for."""
        self._still()
        end = time.monotonic() + len(raw) / 2 / rate + LATE
        done, expired = threading.Event(), threading.Event()
        go = lambda: "over" if self.stopped() or self.failure or expired.is_set() else ""

        def interrupt():
            # A blocked pipe write cannot poll go() until the player exits.
            while not done.wait(.03):
                if not go() and time.monotonic() >= end:
                    expired.set()
                if go():
                    self.speaker.quiet()
                    return
        guard = threading.Thread(target=interrupt, name="sound check stop", daemon=True)
        guard.start()
        try:
            self.speaker.play(raw, rate, go)
            self.speaker.drain(go)
        except core.Down:
            self._still()
            raise
        finally:
            done.set()
            guard.join()
        self._still()
        if expired.is_set():
            raise core.Down("The loudspeaker took too long to play the test.")
        self.speaker.rest()

    def hear(self, voice: int) -> Heard:
        np = ears_.np
        self._still()
        # Synthesis can be waiting on a server. It gets just the test phrase.
        # Never leave the two recording streams open waiting for it after Stop.
        sound = Future()
        engine, phrase = self.engine, SENTENCES[self.n % len(SENTENCES)]

        def render():
            try:
                sound.set_result(engine.sound(phrase, 1))
            except Exception as e:
                sound.set_exception(e)
        threading.Thread(target=render, name="sound check voice", daemon=True).start()
        self._until(sound.done, 30)
        if not sound.done():
            raise core.Down("The voice took too long to start.")
        raw, rate = sound.result()
        raw = tongue_.softer(raw, voice)
        if not any(raw):
            raise core.Down("The voice gave no sound. Please check the selected voice.")
        self.n += 1
        self._until(lambda: False, .4)                          # the new level has to arrive first
        self.raw.clear()
        self.left.clear()
        self._say(raw, rate)
        self._until(lambda: False, .5)                          # the last of it is still on its way
        x = np.abs(np.frombuffer(b"".join(self.raw), "<i2").astype(np.float32)) / 32768
        loud = sorted(tongue_.loud(f) for f in list(self.left))
        if not len(x) or not loud:
            raise core.Down(mic_.GONE)
        if not x.any():
            raise core.Down(mic_.QUIET)
        return Heard(float((x >= FULL).mean()), loud[int(.95 * len(loud))])


def run(engine, source: str | Source = "", spoke: int = 100, told: Callable[[int | None, int, Heard], None] = lambda level, voice, h: None, stopped: Callable[[], bool] = lambda: False) -> Result:
    """Leave a verified level on success. Otherwise restore only our own writes. The caller sets the voice."""
    if ears_.np is None or not engine or not engine.routed:
        raise core.Down("The sound check needs one of my own voices and the Python package numpy")
    _still(stopped)
    at = Source(source) if isinstance(source, str) else source
    if at.level == 0 or mic_.is_muted(at.name):
        raise core.Down(mic_.MUTED)
    _still(stopped)
    mute = mic_.run("pactl", "get-sink-mute", "@DEFAULT_SINK@", wait=.5)
    sink = _volumes("sink", "@DEFAULT_SINK@")
    if not mute or not sink:
        raise core.Down("I couldn't check the loudspeaker. Please check your sound settings.")
    if "yes" in mute or not any(sink):
        raise core.Down("The loudspeaker is muted, so I can't hear myself. Unmute it first")
    _still(stopped)
    at.verify()
    good = False
    try:
        with Room(engine, at.name, stopped) as room:
            now = [at.level]

            def hear(level: int | None, voice: int = spoke) -> Heard:
                _still(stopped)
                if level != now[0]:
                    at.set(level, stopped)
                    now[0] = level
                _still(stopped)
                h = room.hear(voice)
                _still(stopped)
                told(level, voice, h)
                return h
            fixed, voice = at.level is None, spoke
            level = None if fixed else settle(at.level, hear)[0]
            if not fixed and level is None or fixed and not hear(None).clean:
                level = None if fixed else min(at.level, LEAST)
                voice = next((v for v in SOFTER if v < spoke and hear(level, v).clean), 0)
            if voice and level != now[0]:
                _still(stopped)
                at.set(level, stopped)
        _still(stopped)
        at.verify()
        _still(stopped)
        good = bool(voice)
        return Result(at.level, level, True, voice, spoke) if voice else Result(at.level, at.level, False, spoke, spoke)
    finally:
        if not good:
            at.back()


if __name__ == "__main__":
    voice = tongue_.pick({}, print)
    print("The voice says a few short sentences. Please be quiet.")
    got = run(voice, told=lambda level, loud, h: print(f"  microphone {'?' if level is None else level:>3}%   voice {loud:3}%   cut off {100 * h.cut:6.2f}%   left of the voice {h.left:.4f}   {'clean' if h.clean else 'too loud'}", flush=True))
    print(got.say)
