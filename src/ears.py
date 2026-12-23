"""Hears short commands on this PC, because the voice service needs about a second to send back the words.

The microphone's sound comes in while a call is open, stays in memory, and is never written down or sent anywhere. A phrase is over after
a quarter of a second of quiet. The model starts reading halfway through that quarter, so the words are there when it ends.
"""
import collections
import ctypes
import importlib.util
import os
from pathlib import Path
import queue
import re
import threading
import time
from types import SimpleNamespace

import numpy as np

import parts
import words

RATE, FRAME = 16000, 512                # 32 ms at a time
READ, OVER = 4, 8                       # quiet frames until the model starts, and until the phrase is over
SURE = 9                                # loud frames until it is somebody talking and not a click
LONGEST = 7 * RATE                      # longer than this is not a short command
LEARN = 10                              # seconds between two looks at the names on this PC
CLEAR, VOICE = .8, .5                   # how sure the speech check is that this is a voice: words had .88 or more, also with noise as loud as they were, and no noise had more than .25


# What this model writes down for breathing, music and keyboard noise. None of it asks for anything.
NOTHING = re.compile(r"(?i)(?:(?:thank you|thanks)(?: (?:so|very) much)?(?: for watching)?|you|i'll see you (?:next time|in the next one)|please subscribe|\W*)[.!]*")


MODELS = dict(large="distil-large-v3", small="small.en", tiny="tiny.en")


GET = r"close TerpPilot and run .venv\Scripts\python src\configure.py --ears cpu"


class Parakeet:
    """NVIDIA's Parakeet TDT 0.6B v2 on the processor. Whisper always reads half a minute of sound, this one only as much as was said,
    so a short command takes it a fraction of the time. It answers in the shape faster-whisper does, so nobody who asks has to know which one it is.

    By itself it hears "yeah" and "okay" in coughs and keyboards, and a "yeah" can answer an open question. So the small voice detector that
    comes with faster-whisper listens as well, for about 5 ms, and without a voice there are no words."""
    NAME = "nemo-parakeet-tdt-0.6b-v2"
    VOICE = .8                                  # in the lab real words had .93 or more

    def __init__(self, threads=6):
        import onnx_asr
        import onnxruntime
        from faster_whisper.vad import get_vad_model
        self.voice = get_vad_model()
        how = onnxruntime.SessionOptions()
        how.intra_op_num_threads = threads
        self.reads = onnx_asr.load_model(self.NAME, quantization="int8", sess_options=how, providers=["CPUExecutionProvider"]).with_timestamps()
        self.model = SimpleNamespace(device="cpu")

    def transcribe(self, sound, **_):
        """One stretch of sound, one piece of text. How sure it was is the mean over its word pieces, as with Whisper."""
        sound = np.asarray(sound, np.float32)
        voice = np.sort(np.ravel(self.voice(np.pad(sound, (0, -len(sound) % FRAME)))))[-4:] if len(sound) >= 4 * FRAME else np.zeros(1)
        if voice.mean() < self.VOICE:           # its best eighth of a second
            return [], None
        got = self.reads.recognize(sound)
        if not got.text.strip():
            return [], None
        return [SimpleNamespace(text=got.text, start=float((got.timestamps or [0])[0]), end=len(sound) / RATE, no_speech_prob=0.0, compression_ratio=1.0,
                                avg_logprob=float(np.mean(got.logprobs)) if got.logprobs else 0.0)], None


def load(use="auto", device="auto"):
    """auto: the large model on a graphics card, a small one without. Only models that are already on this PC are used; nothing is downloaded here."""
    os.environ.setdefault("HF_HUB_OFFLINE", "1")            # only models that are already here
    if use == "parakeet":
        try:
            return Parakeet()
        except Exception as e:              # not installed, or its download never finished
            return whisper_instead("Parakeet", e, ("base.en", "small.en", "tiny.en"))
    found = importlib.util.find_spec("torch")
    lib = Path(found.submodule_search_locations[0]) / "lib" if found else None
    if lib and lib.is_dir():                                # the graphics card's libraries, without starting torch itself
        os.add_dll_directory(str(lib))
        for name in ("cudnn64_9.dll", "cublasLt64_12.dll", "cublas64_12.dll"):
            if (lib / name).is_file():
                ctypes.CDLL(str(lib / name))
    else:                                                   # or NVIDIA's own small packages, which install.cmd offers
        found = importlib.util.find_spec("nvidia")
        for place in found.submodule_search_locations if found else ():
            for lib in Path(place).glob("*/bin"):
                os.add_dll_directory(str(lib))
                os.environ["PATH"] = str(lib) + os.pathsep + os.environ["PATH"]
    from faster_whisper import WhisperModel
    try:
        if device == "cpu":
            raise RuntimeError("not on the graphics card")
        model = WhisperModel(MODELS.get(use, MODELS["large"]), device="cuda", compute_type="float16")
        read(model, np.zeros(RATE, np.float32))
        return model
    except Exception:
        if device == "gpu":
            raise
    want = MODELS.get(use, "base.en")
    try:
        return on_processor(want)
    except Exception as e:
        return whisper_instead(want, e, [n for n in ("small.en", "base.en", "tiny.en") if n != want])


def on_processor(name):
    from faster_whisper import WhisperModel
    return WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=6)


def whisper_instead(wanted, why, names):
    """Another Whisper that is on this PC, with a note for him in .instead. If there is none, the error says what to do."""
    for name in names:
        try:
            model = on_processor(name)
        except Exception:
            continue
        model.instead = f"{wanted} is not on this PC, so I listen with Whisper {name.removesuffix('.en')} instead. To get it: {GET}"
        return model
    raise RuntimeError(f"There is no speech model on this PC. To get one: {GET}") from why


def read(model, sound, hint=""):
    """hint: names he may say. A model that was told "Krita" does not write "creator"."""
    parts, _ = model.transcribe(sound, language="en", beam_size=1, without_timestamps=True, condition_on_previous_text=False, temperature=0, **(dict(hotwords=hint) if hint else {}))
    parts = list(parts)
    said = " ".join(p.text for p in parts).casefold().split()
    if hint and len(said) > 3 * len(set(said)):         # one name over and over: that was the hint and not him
        return read(model, sound)
    if not parts or parts[0].no_speech_prob > .6 or min(p.avg_logprob for p in parts) < -.8:
        return ""
    said = words.names(re.sub(r"\bOpen(X|Twitter|YouTube|Discord|Spotify|Chrome|Twitch)\b", r"Open \1", " ".join(p.text.strip() for p in parts)))
    said = re.sub(r"^Open(?=[A-Z][a-z]{2})(?!Office|Table)", "Open ", said)         # "OpenKrita": there is no pause in it
    return "" if NOTHING.fullmatch(said.strip()) or re.search(r"(\w)\1{7}", said) else said         # "Bzzzzzzzz" is a fan


def voiced(check, sound, sure=CLEAR):
    """Is somebody clearly speaking in it? A few milliseconds. In mere noise Whisper sometimes writes down the very names it was told."""
    best = np.sort(np.ravel(check(np.pad(sound, (0, -len(sound) % FRAME)))))[-4:] if len(sound) >= 4 * FRAME else np.zeros(1)
    return best.mean() >= sure                 # its best eighth of a second


class Ears:
    def __init__(self, heard, model=None, whole=False, begins=lambda: None, nothing=lambda: None, knows=None, trouble=lambda text: None):
        """whole: there is nobody else to listen, so long sentences count as well. begins: somebody is really talking now. nothing: there were no words in it.
        knows: the names on this PC right now, as one line, or None to leave them as they are.
        trouble: something he should know, because otherwise he would talk and nothing would happen."""
        self.heard, self.model, self.sound, self.failed, self.why = heard, model, queue.Queue(), None, ""        # why: for him, if it cannot start
        self.begins, self.nothing, self.trouble, self.whole = begins, nothing, trouble, whole
        self.longest = 28 * RATE if whole else LONGEST
        self.up = threading.Event()             # set once it listens, or cannot
        self.talking, self.since = False, 0.0   # is somebody speaking right now, and since when
        self.knows, self.hint, self.check, self.broke = knows, "", None, 0      # broke: how often the model failed in a row
        threading.Thread(target=self.listen, daemon=True).start()

    def feed(self, data):
        if self.model:
            self.sound.put((time.perf_counter(), np.frombuffer(data, np.int16).astype(np.float32) / 32768))

    def learn(self):
        """Keeps the names fresh beside the listening, so that no phrase ever waits for them."""
        while True:
            try:
                names = self.knows()
                self.hint = self.hint if names is None else names
            except Exception:                   # then it listens without them, as before
                self.hint = ""
            time.sleep(LEARN)

    def listen(self):
        want = parts.now()["ears"]
        try:
            if want["use"] != "off":
                self.model = self.model or load(want["use"], want["device"])
        except Exception as e:                  # then everything goes through the voice, as before
            self.failed = repr(e)[:300]
            self.why = str(e) if isinstance(e, RuntimeError) else ""
        if self.model and want["use"] == "small":           # the only one that the names and the speech check were measured with
            try:
                from faster_whisper.vad import get_vad_model
                self.check = get_vad_model()
            except Exception:                   # no way to tell speech from noise: no names then
                pass
        self.up.set()
        if not self.model:
            return
        if self.knows and self.check:
            threading.Thread(target=self.learn, daemon=True).start()
        before, phrase, rest = collections.deque(maxlen=8), [], np.zeros(0, np.float32)
        lately, loud, quiet, began, text = collections.deque(maxlen=110), 0, 0, 0.0, ""     # how loud the last 3.5 s were
        long = spoke = False                    # more than can be read at once, and whether that was somebody talking

        tell = self.told
        while True:
            at, new = self.sound.get()
            rest = np.concatenate((rest, new))
            while len(rest) >= FRAME:
                frame, rest = rest[:FRAME], rest[FRAME:]
                level = float(np.sqrt(np.mean(frame * frame)))
                lately.append(level)
                floor = sorted(lately)[len(lately) // 8]        # even while somebody talks there are gaps, so this is the room
                talking = level > max(.006, 2.5 * floor)
                if not phrase:
                    before.append(frame)
                    loud = loud + 1 if talking else 0
                    if loud >= 2:
                        self.talking, self.since = True, time.perf_counter()
                        phrase, quiet, text, began, long, spoke = list(before), 0, "", at - 2 * FRAME / RATE, False, False
                    continue
                phrase.append(frame)
                quiet = 0 if talking else quiet + 1
                loud += talking
                if talking and loud == SURE:
                    tell(self.begins)
                if quiet == READ and not long:
                    piece = np.concatenate(phrase)
                    if len(piece) <= self.longest:
                        text = self.words(piece)
                    else:
                        long, spoke = True, self.speech(piece)
                elif quiet >= OVER:
                    said, phrase, loud, self.talking = "" if long else text, [], 0, False
                    before.clear()
                    tell(*(self.heard, said, began, at - OVER * FRAME / RATE) if said else (self.nothing,))
                    if long and spoke and self.whole:
                        tell(self.trouble, "That was too long for me to hear in one go, so I did nothing. Say it in shorter pieces.")
                elif len(phrase) * FRAME > 30 * RATE:
                    if long or self.speech(np.concatenate(phrase)):         # he talks and talks. The end of it alone is never a request
                        long, spoke, phrase = True, True, phrase[-OVER:]
                    else:                       # a steady noise, not a phrase
                        phrase, loud, self.talking = [], 0, False
                        tell(self.nothing)

    def speech(self, sound):
        try:
            return self.check is None or voiced(self.check, sound)
        except Exception:
            return True

    def words(self, piece):
        """What was said in it. A model that breaks on one phrase still gets the next one."""
        try:
            hint = self.hint
            said = read(self.model, piece, hint if hint and self.check and voiced(self.check, piece) else "")
            if said and self.check and not words.is_stop(said) and not voiced(self.check, piece, CLEAR if words.verdict(said) else VOICE):
                return ""                       # nobody spoke, and a noise never says yes. A stop always counts
            self.broke = 0
            return said
        except Exception as e:
            self.failed, self.broke = repr(e)[:300], self.broke + 1
            if self.broke in (1, 5):
                self.told(self.trouble, "I could not make out what you said, because the speech recognition had a problem. " + ("Say it once more." if self.broke == 1 else "Close TerpPilot and start it again, or type to me."))
            return ""

    def told(self, who, *what):
        try:
            who(*what)
        except Exception as e:
            self.failed = repr(e)[:300]
