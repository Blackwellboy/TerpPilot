"""Talks: sentence by sentence, so that it begins at once however long the answer is, and is silent within 50 ms when it is told to.

Who talks, best first: a voice on this PC (Piper or Kokoro, through sherpa-onnx, with espeak-ng for how words are pronounced), a speech server of
the user's own, Speech Dispatcher, which is the desktop's own voice, and at last espeak-ng by itself.
"""
from __future__ import annotations

import io
import os
import queue
import re
import shutil
import signal
import subprocess
import threading
import time
import wave
from typing import Callable

from .. import core
from . import aloud, models
from .ears import Line, threads

try:
    import numpy as np
except ImportError:                     # espeak-ng and Speech Dispatcher talk without it
    np = None

CHOICES = models.choices("voice")
AHEAD = .12                             # seconds of sound that are on their way to the loudspeaker. Less may stutter, more is said after "stop"
PIECE = .02
SILENTLY = {**os.environ, "PULSE_SERVER": "none"}      # espeak-ng knocks at the sound server even when it is to make no sound, and hangs if that one does
ESPEAK = dict(en="en-us", pt="pt-br", zh="cmn")


# ---- pronouncing ----

BREAKS = re.compile(r"([.,;:!?…—]+)[\"'”’)\]]*(?=\s|$)")


def clauses(text: str) -> list[tuple[str, str]]:
    """The text between two marks, and the mark behind it: espeak-ng leaves the marks out, and the voices need them for the melody."""
    out, at = [], 0
    for m in BREAKS.finditer(text):
        out.append((text[at:m.start()], {"…": ".", "—": ","}.get(m[1][-1], m[1][-1])))
        at = m.end()
    out.append((text[at:], "."))
    return [(core.flat(a).lstrip("-"), b) for a, b in out if re.search(r"\w", a)]


def phonemes(text: str, voice: str) -> str:
    """How it is pronounced, in the letters of the IPA."""
    parts = clauses(text)
    if not parts:
        return ""
    # The line end at the end matters: some versions swallow the last letter of what they are given
    r = subprocess.run(["espeak-ng", "-q", "--ipa", "-v", voice, "--stdin"], input="\n\n".join(a for a, _ in parts) + "\n", capture_output=True, text=True, timeout=5, env=SILENTLY)
    rows = [re.sub(r"\([a-z-]+\)", "", x).strip() for x in r.stdout.strip().split("\n")]        # "(en)": it changed the language for a word
    if len(rows) == len(parts):
        return " ".join(a + b for a, (_, b) in zip(rows, parts))
    return " ".join(x for x in rows if x) + parts[-1][1]


# ---- who talks. Each gives (samples of 16 bits as bytes, how many a second) for a sentence ----

class Neural:
    """Piper and Kokoro voices."""
    routed = True                       # its sound goes through our own player

    def __init__(self, what: str):
        import sherpa_onnx as so
        if np is None:
            raise ImportError("numpy")
        if not shutil.which("espeak-ng"):
            raise core.Down("espeak-ng is missing, and the voice needs it to pronounce words")
        m, f = models.CATALOG[what], lambda *p: models.find(what, *p)
        self.name, self.so, self.lock = what, so, threading.Lock()
        if m.kind == "kokoro":
            model = so.OfflineTtsModelConfig(kokoro=so.OfflineTtsKokoroModelConfig(model=f("model.int8.onnx", "model.onnx"), voices=f("voices.bin"), tokens=f("tokens.txt")), num_threads=threads())
        else:
            model = so.OfflineTtsModelConfig(vits=so.OfflineTtsVitsModelConfig(model=f("*.onnx"), tokens=f("tokens.txt")), num_threads=min(2, threads()))
        self.model = so.OfflineTts(so.OfflineTtsConfig(model=model))
        self.languages, self.voice = m.languages, "en-gb-scotland" if what == "alba" else ESPEAK.get(m.languages[0], m.languages[0])

    def sound(self, text: str, speed: float) -> tuple[bytes, int]:
        how = self.so.GenerationConfig()
        how.speed, how.phoneme_codepoints = speed, [[ord(c) for c in phonemes(text, self.voice)]]
        with self.lock:                     # the sound check, a timer and the next sentence may all want it at once
            got = self.model.generate("", how)
        x = np.asarray(got.samples, np.float32)
        if not len(x):
            raise core.Down("the voice gave no sound")
        return (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes(), got.sample_rate


class Server:
    """Whatever answers the way OpenAI's /audio/speech does."""
    routed, languages = True, ()

    def __init__(self, address: str, model: str = "", key: str = "", voice: str = ""):
        self.line, self.model, self.voice = Line(address, key), model or "tts-1", voice
        self.name = self.line.host

    def sound(self, text: str, speed: float) -> tuple[bytes, int]:
        body = dict(model=self.model, input=text, response_format="wav", voice=self.voice or "alloy", **(dict(speed=round(speed, 2)) if speed != 1 else {}))
        return samples(self.line.ask("/audio/speech", core.quote(body).encode(), "application/json", 20))


class Espeak:
    routed, languages, name = True, (), "espeak-ng"

    def __init__(self, language: str = "en"):
        self.program = shutil.which("espeak-ng") or shutil.which("espeak")
        if not self.program:
            raise core.Down("there is no voice on this PC. Install espeak-ng, or fetch a voice in the settings window")
        self.voice = ESPEAK.get(language, language or "en-us")

    def sound(self, text: str, speed: float) -> tuple[bytes, int]:
        r = subprocess.run([self.program, "--stdout", "-v", self.voice, "-s", str(round(170 * speed)), "--stdin"], input=(text + "\n").encode(), capture_output=True, timeout=15, env=SILENTLY)
        if r.returncode:
            raise core.Down("espeak-ng does not work")
        return samples(r.stdout)


class Dispatcher:
    """The desktop's own voice, as the user has set it up for a screen reader. It plays the sound by itself."""
    routed, languages, name = False, (), "speech-dispatcher"

    def __init__(self, language: str = "en"):
        self.language, self.job = language, None
        try:
            ok = shutil.which("spd-say") and subprocess.run(["spd-say", "-O"], capture_output=True, text=True, timeout=3, stdin=subprocess.DEVNULL)
        except subprocess.SubprocessError:
            ok = None
        if not ok or ok.returncode or not [x for x in ok.stdout.splitlines()[1:] if x.strip() and x.strip() != "dummy"]:
            raise core.Down("Speech Dispatcher has no voice")

    def talk(self, text: str, speed: float, over: Callable[[], bool]) -> bool:
        """Gives whether it got to the end of it."""
        self.job = p = subprocess.Popen(["spd-say", "-e", "-w", "-N", "TerpPilot", "-r", str(max(-100, min(100, round((speed - 1) * 100)))), *(["-l", self.language] if self.language else [])], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:                                    # not on its command line, which everybody on this PC can read
            p.stdin.write((" " + core.flat(text) + "\n").encode())             # "!-!" at the beginning would be an order to it
            p.stdin.close()
        except OSError:
            pass
        until = time.monotonic() + 10 + len(text) * .2 / speed
        while p.poll() is None:
            if over() or time.monotonic() > until:
                p.kill()
                p.wait()
                try:
                    subprocess.run(["spd-say", "-C"], capture_output=True, timeout=2, stdin=subprocess.DEVNULL)
                except (OSError, subprocess.SubprocessError):       # it hangs where no sound can be played
                    pass
                if over():
                    return False
                raise core.Down("the desktop's own voice does not answer. Look at the sound settings")
            time.sleep(.01)
        return p.returncode == 0


def plainly(e: Exception) -> str:
    """Why nobody talks, for the user. What the exception itself says is for programmers."""
    if isinstance(e, core.Down):
        return str(e)
    if isinstance(e, subprocess.TimeoutExpired):
        return "the voice does not answer"
    if isinstance(e, ImportError):
        return f"the Python package {e.name or 'for it'} is missing. Run install.sh again"
    return "a file of the voice is missing. Fetch it again in the settings window" if isinstance(e, FileNotFoundError) else "the voice stopped working"


def samples(data: bytes) -> tuple[bytes, int]:
    """One channel of 16 bits out of a WAV file. One that was written while it was made has no true length in it."""
    try:
        if data[:4] != b"RIFF":
            raise ValueError
        with wave.open(io.BytesIO(data)) as w:
            wide, rate, n = w.getnchannels(), w.getframerate(), w.getsampwidth()
            raw = w.readframes((len(data) - 44) // max(1, n * wide))
        if n != 2 or not raw or not 4000 <= rate <= 192000:
            raise ValueError
    except (wave.Error, EOFError, ValueError) as e:
        raise core.Down("it sent something else than sound") from e
    return raw if wide == 1 else np.frombuffer(raw, "<i2")[:len(raw) // 2 // wide * wide].reshape(-1, wide).mean(axis=1).astype("<i2").tobytes(), rate


def voices() -> list[str]:
    """What can talk here, the best first: names for settings["voice_name"]."""
    return models.installed("voice") + (["speech-dispatcher"] if shutil.which("spd-say") else []) + (["espeak-ng"] if shutil.which("espeak-ng") or shutil.which("espeak") else [])


def pick(settings: dict, note: Callable[[str], None] = lambda t: None):
    """Who talks with these settings, or None if nobody can."""
    want, language = settings.get("voice_name") or "", settings.get("language") or "en"
    ways = []
    if settings.get("voice") == "server":
        ways.append(lambda: Server(settings.get("voice_address") or "", settings.get("voice_server_model") or "", settings.get("voice_key") or "", want))
    here = models.installed("voice")
    local = [k for k in ([want] if want in here else []) + here if want != "espeak-ng" and want != "speech-dispatcher" and language in models.CATALOG[k].languages]
    ways += [lambda k=k: Neural(k) for k in dict.fromkeys(local)]
    other = [lambda: Dispatcher(language), lambda: Espeak(language)]
    why = ""
    for way in ways + (other[::-1] if want == "espeak-ng" else other):
        try:
            got = way()
            if why:
                note(f"{core.cut(why[:1].upper() + why[1:], 160)}. So {got.name} talks.")
            return got
        except core.Down as e:
            why = why or (str(e) if way in ways else "")
        except Exception as e:                          # a package that is missing, a file that is broken
            why = why or (plainly(e) if way in ways else "")
    return None


# ---- the loudspeaker ----

def player(rate: int, sink: str = "") -> list[str] | None:
    """The program that plays what it is given."""
    from . import mic
    if shutil.which("pacat") and mic.pulse():
        return ["pacat", "--playback", "--raw", f"--rate={rate}", "--channels=1", "--format=s16le", "--latency-msec=40", "--process-time-msec=10", "--client-name=TerpPilot", "--stream-name=Voice", "--property=media.role=assistant", *([f"--device={sink}"] if sink else [])]
    if shutil.which("pw-play") and mic.pipewire():      # with "-" older ones want a WAV file and newer ones raw sound: a pipe with a name and a headline goes with all of them
        return ["pw-play", "--latency=40ms", "--media-role=Communication", *([f"--target={sink}"] if sink else []), "-"]
    if shutil.which("aplay"):
        return ["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-r", str(rate), "-c", "1", "--buffer-time=80000", "--period-time=20000", "-D", sink or "default"]
    return None


class Speaker:
    """Plays sound and knows how far it is. The program behind it stays open from one sentence to the next."""

    def __init__(self):
        self.p, self.rate, self.sink, self.due, self.level = None, 0, "", 0.0, lambda x: None
        self.played: list[tuple[float, float]] = []     # (when, how loud) of the last seconds, to know the own voice in the microphone
        self.lock = threading.Lock()
        self.what, self.at, self.of = 0, 0, 1           # which sentence it plays, how many bytes of it are on their way, and out of how many

    @property
    def share(self) -> float:
        """How much of the sentence was heard."""
        late = max(0.0, self.due - time.monotonic()) * self.rate * 2 if self.rate else 0
        return min(1.0, max(0.0, self.at - late) / max(1, self.of))

    def _open(self, rate: int) -> None:
        if self.p and self.p.poll() is None and self.rate == rate:
            return
        self.quiet()
        cmd = player(rate, self.sink)
        if not cmd:
            raise core.Down("I cannot reach a loudspeaker here. Install pulseaudio-utils, pipewire-bin or alsa-utils")
        try:
            p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, bufsize=0, start_new_session=True)
        except OSError as e:
            raise core.Down("the sound could not be played") from e
        with self.lock:
            self.p, self.rate, self.due = p, rate, 0.0
        if cmd[0] == "pw-play":
            p.stdin.write(b"RIFF\xff\xff\xff\xffWAVEfmt " + (16).to_bytes(4, "little") + b"\x01\0\x01\0" + rate.to_bytes(4, "little") + (2 * rate).to_bytes(4, "little") + b"\x02\0\x10\0data\xff\xff\xff\xff")

    def play(self, raw: bytes, rate: int, go: Callable[[], str], what: int = 0) -> int:
        """Gives how many bytes were heard. go(): "" goes on, "wait" holds it, anything else ends it."""
        size, at = int(rate * PIECE) * 2, 0
        self.what, self.at, self.of = what, 0, len(raw)
        self._open(rate)
        while at < len(raw):
            say = go()
            if say:
                self.quiet()
                at = max(0, at - int(max(0, self.due - time.monotonic()) * rate) * 2)
                if say != "wait":
                    return at
                while (say := go()) == "wait":
                    time.sleep(.01)
                if say:
                    return at
                at = max(0, at - int(.15 * rate) * 2)       # the word it was cut in is said again
                self._open(rate)
            now = time.monotonic()
            if self.due < now:
                self.due = now
            if self.due - now > AHEAD:
                time.sleep(min(PIECE / 2, self.due - now - AHEAD))
                continue
            part = raw[at:at + size]
            try:
                p = self.p
                if p is None:
                    raise BrokenPipeError
                p.stdin.write(part)
            except (OSError, ValueError) as e:
                if go():
                    continue
                self.quiet()
                raise core.Down("the sound could not be played") from e
            x = loud(part)
            self.played.append((self.due, x))
            if len(self.played) > 1000:
                del self.played[:500]
            self.level(x)
            at, self.due = at + size, self.due + PIECE
            self.at = at
        return len(raw)

    def drain(self, go: Callable[[], str]) -> None:
        """Until the last of it is heard."""
        while self.p and time.monotonic() < self.due + .06 and not go():
            time.sleep(.01)

    def quiet(self) -> None:
        """Silent now. The sound server drops what a program had sent as soon as it is gone."""
        with self.lock:
            p, self.p = self.p, None
        if p:
            try:
                os.kill(p.pid, signal.SIGKILL)
            except OSError:
                pass
            p.wait()
            try:
                p.stdin.close()
            except OSError:
                pass

    def rest(self) -> None:
        """Nothing more to say for now: the program ends by itself behind the last sound."""
        with self.lock:
            p, self.p = self.p, None
        if p:
            try:
                p.stdin.close()
            except OSError:
                pass

            def later():
                try:
                    p.wait(2)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
            threading.Thread(target=later, daemon=True).start()


def softer(raw: bytes, percent: int) -> bytes:
    """As a volume slider does it: 60 is about half as loud to the ear."""
    if np is None or percent >= 100:
        return raw
    return (np.frombuffer(raw, "<i2") * (max(0, percent) / 100) ** 3).astype("<i2").tobytes()


def loud(raw: bytes) -> float:
    if np is not None:
        x = np.frombuffer(raw, "<i2").astype(np.float32)
        return float(np.sqrt(np.mean(x * x))) / 32768 if len(x) else 0.0
    from .mic import loudness
    return loudness(raw)


class Tongue:
    """say() queues text, hush() ends all of it. began() and done(): it starts to talk, and has nothing more to say."""

    def __init__(self, settings: dict | None = None, began: Callable[[], None] = lambda: None, done: Callable[[], None] = lambda: None, level: Callable[[float], None] = lambda x: None, note: Callable[[str], None] = lambda t: None):
        self.settings, self.began, self.done, self.note = dict(settings or {}), began, done, note
        self.speaker = Speaker()
        self.speaker.level = level
        self.lock, self.lines = threading.RLock(), queue.Queue()
        self.waiting: list[list] = []                   # [number, text, share of it that was heard]
        self.told: list[str] = []                       # the sentences before those, since it began to talk
        self.spoken: list[tuple[float, str]] = []       # what was said, and when it ended or 0 while it is said: for telling the own voice from the user's
        self.n, self.cuts, self.on, self.held, self.closed, self.first = 0, 0, False, False, False, 0.0
        self.engine, self.up, self.fell = None, threading.Event(), 0.0
        self.thread = None

    @property
    def speaking(self) -> bool:
        return self.on

    def warm(self) -> None:
        with self.lock:
            if self.thread is None and not self.closed:
                self.thread = threading.Thread(target=self._talk, name="talking", daemon=True)
                self.thread.start()

    def say(self, text: str, whole: bool = False) -> None:
        """whole: a question that waits for a yes. Nothing in it is shortened."""
        if self.settings.get("voice") == "off" or self.closed:
            return
        self.warm()
        with self.lock:
            for line in aloud.pieces(text, whole=whole):
                if aloud.tidy(line):
                    self.n += 1
                    self.waiting.append([self.n, line, 0.0])
                    self.lines.put((self.n, line, whole))

    def flow(self) -> "Flow":
        return Flow(self)

    def hush(self) -> tuple[str, str]:
        """Silent at once. Gives what was said of it and what was not."""
        with self.lock:
            had, self.waiting, self.held, self.cuts = self.waiting, [], False, self.cuts + 1
            if had and had[0][0] == self.speaker.what:
                had[0][2] = self.speaker.share
            self.speaker.quiet()
            said, self.told = self.told, []
        rest = []
        for _, text, share in had:
            ws = text.split()
            n = round(share * len(ws))
            said += ws[:n]
            rest += ws[n:]
        return " ".join(said), " ".join(rest)

    def pause(self, on: bool) -> None:
        """Holds still in the middle of a word: somebody talks, and it is not clear yet whether to the PC. It goes on with that word."""
        with self.lock:
            self.held = on and bool(self.waiting)
            if self.held:
                self.speaker.quiet()

    def recent(self, seconds: float = 6) -> str:
        """What was said out loud lately, and is said now."""
        now = time.monotonic()
        return " ".join(t for end, t in self.spoken if not end or now - end < seconds)

    def close(self) -> None:
        self.closed = True
        self.hush()
        self.lines.put(None)

    def _state(self, n: int) -> str:
        """What the player should do with the sentence of this number."""
        if not self.waiting or self.waiting[0][0] != n:
            return "over"
        return "wait" if self.held else ""

    def _talk(self) -> None:
        self.engine = pick(self.settings, self.note)
        spare = None
        if self.engine and self.engine.routed:
            try:
                self.engine.sound("Ready.", 1)          # the first time takes longer
            except Exception:                           # it is tried again, and told, when there is something to say
                pass
        self.up.set()
        ahead = {}                                      # the next sentence is made while this one is said
        while (job := self.lines.get()) is not None:
            n, line, whole = job
            if self._state(n) == "over":
                ahead.pop(n, None)
                self._rest()
                continue
            if not self.engine:
                self.note("I have no voice here. Install espeak-ng, or fetch a voice in the settings window.")
                self.hush()
                continue
            speed = max(50, min(300, int(self.settings.get("speed") or 100))) / 100
            try:
                mine = spare if spare and time.monotonic() < self.fell else self.engine
                if not mine.routed:
                    self._start(line)
                    ok = mine.talk(self._as_said(line, whole), speed, lambda: self._state(n) != "")
                    while self._state(n) == "wait":
                        time.sleep(.02)
                    if not ok and self._state(n) == "":     # it had only paused
                        ok = mine.talk(self._as_said(line, whole), speed, lambda: self._state(n) != "")
                else:
                    raw, rate = ahead.pop(n, None) or mine.sound(self._as_said(line, whole), speed)
                    with self.lock:
                        after = [(w[0], w[1]) for w in self.waiting[1:2]]
                    if after and not ahead and mine is self.engine:
                        self._prepare(ahead, mine, *after[0], speed)
                    if self._state(n) != "over":
                        self._start(line)

                        def go():
                            return self._state(n)
                        raw = softer(raw, int(self.settings.get("voice_level") or 100))
                        got = self.speaker.play(raw, rate, go, n)
                        if got < len(raw):
                            self._end()
                            self._rest()
                            continue
            except Exception as e:                      # a server that is gone, a voice that broke: somebody else says this very sentence
                why = plainly(e)
                first = spare is None or time.monotonic() >= self.fell and self.fell
                self.fell = time.monotonic() + (30 if isinstance(self.engine, Server) else 1e9)
                spare = spare or pick({**self.settings, "voice": "local", "voice_name": "" if isinstance(self.engine, Server) else "espeak-ng"})
                if spare and type(spare) is not type(mine) and self._state(n) != "over":
                    if first:
                        self.note(f"{self.engine.name} cannot talk right now: {why}. So {spare.name} talks.")
                    ahead.clear()
                    self._again(job)
                    continue
                self.note(f"I cannot talk: {why.rstrip('.')}.")
                self.hush()
                self._rest()
                continue
            with self.lock:
                if self.waiting and self.waiting[0][0] == n:
                    if not self.waiting[1:]:
                        last = True
                    else:
                        last = False
                        self.told.append(self.waiting.pop(0)[1])
                else:
                    last = None
            if last:                                    # nothing comes behind it yet, so the sound has to be out before it counts as over
                self.speaker.drain(lambda: self._state(n))
                with self.lock:
                    if self.waiting and self.waiting[0][0] == n:
                        self.told.append(self.waiting.pop(0)[1])
            self._end()
            self._rest()
        self.speaker.quiet()

    def _again(self, job) -> None:
        with self.lines.mutex:
            self.lines.queue.appendleft(job)
            self.lines.not_empty.notify()

    def _prepare(self, ahead: dict, engine, n: int, line: str, speed: float) -> None:
        """While this sentence is said the next one is made, on the same thread's time: the player only needs a moment now and then, so it gets a helper."""
        ready = threading.Event()
        box = [None]

        def make():
            try:
                box[0] = engine.sound(self._as_said(line, False), speed)
            except Exception:                           # then it is tried once more when its turn comes
                pass
            ready.set()
        threading.Thread(target=make, daemon=True).start()

        class Later:
            def __bool__(self_):
                ready.wait(20)
                return box[0] is not None

            def __iter__(self_):
                return iter(box[0])
        ahead[n] = Later()

    def _as_said(self, line: str, whole: bool) -> str:
        return aloud.spoken(line, whole) if (self.settings.get("language") or "en") == "en" else aloud.tidy(line)

    def _start(self, line: str) -> None:
        self.spoken = self.spoken[-20:] + [(0.0, line)]
        self.first = time.monotonic()
        if not self.on:
            self.on = True
            self.began()

    def _end(self) -> None:
        if self.spoken and not self.spoken[-1][0]:
            self.spoken[-1] = (time.monotonic(), self.spoken[-1][1])

    def _rest(self) -> None:
        with self.lock:
            if self.waiting or not self.on:
                return
            self.on, self.told = False, []
        self.speaker.rest()
        self.done()


class Flow:
    """An answer that is still being written. Call it with each new bit, and end() when that was all: every finished sentence is said already."""

    def __init__(self, tongue: Tongue):
        self.tongue, self.text, self.at = tongue, "", 0
        self.cuts = None

    def _live(self) -> bool:
        """Was it cut off since it began? Then the rest of this answer stays unsaid as well."""
        self.cuts = self.tongue.cuts if self.cuts is None else self.cuts
        return self.cuts == self.tongue.cuts

    def __call__(self, bit: str) -> None:
        self.text += bit
        ends = [m.end() for m in re.finditer(r"[.!?…][\"'”’)]*\s|\n\n", self.text[self.at:]) if not aloud.SHORT.search(self.text[self.at:][:m.start() + 1].rsplit("\n", 1)[-1])]
        if ends and self.text[:self.at + ends[-1]].count("```") % 2 == 0:
            new, self.at = self.text[self.at:self.at + ends[-1]], self.at + ends[-1]
            self._say(new)

    def _say(self, text: str) -> None:
        if text.strip() and self._live():
            self.tongue.say(text)

    def end(self, whole: str = "") -> None:
        """whole: all of it, if the last bits were not handed over."""
        if whole.startswith(self.text):
            self.text = whole
        rest, self.at = self.text[self.at:], len(self.text)
        self._say(rest)
