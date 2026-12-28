"""Hears on this PC. The sound stays in memory, is never written down, and leaves the PC only if the user chose a speech server.

A phrase begins when somebody talks and is over after some quiet: a third of a second behind a clear order, much more behind "send it to the".
The model reads already after 160 ms of quiet, so the words are there when the wait ends. If the user goes on, they are read anew.
"""
from __future__ import annotations

import collections
import difflib
import http.client
import io
import json
import os
import queue
import re
import ssl
import tempfile
import threading
import time
import unicodedata
import wave
from typing import Callable, Iterable
from urllib.parse import urlsplit

from .. import core
from ..words import is_stop, verdict, waiting_for_more
from . import models

RATE, WINDOW = 16000, 512               # the model that tells voices looks at 32 ms at a time
EARLY, READ = 2, 5                      # quiet windows until the model starts reading, and until it counts as quiet. One sentence in five has a gap that is longer than the first, and is read again
STOPS = 16, 40                          # loud windows in a phrase that is nothing but "stop", and in one that may be, if the model for sentences cannot read it either
SURE = 7                                # loud windows until it is somebody talking and not a click
BEFORE = 12                             # windows kept from before it was loud: soft beginnings
LONGEST = 22 * RATE                     # after so much it is read in parts
CHOICES = models.choices("ears")

try:
    import numpy as np
except ImportError:                     # then there is nobody to hear, and load() says so
    np = None


# ---- words ----

# What speech models write down for breathing, music and keyboard noise. None of it asks for anything.
NOTHING = re.compile(r"(?i)\W*(?:[\[(*♪].*[\])*♪]|(?:(?:thank you|thanks)(?: (?:so|very) much)?(?: for (?:watching|listening))?|you|bye bye|i'll see you (?:next time|in the next (?:one|video))|(?:please )?(?:like and )?subscribe.*|"
                     r"subtitles? (?:by|from) .*|(?:transcri(?:bed|ption)|captions?) by .*|untertitel.*|sous-titr.*|(?:m+|h+m+|mhm+|mm-?hmm?|u+h+|u+m+|a+h+|e+r+m*)(?:\W+(?:m+|h+m+|u+h+|u+m+))*))?\W*")
LOOP = re.compile(r"(?i)\b(.{2,40}?)(?:\W+\1\b){4,}")               # "so so so so so so": it got stuck
SHORT = re.compile(r"(?:(?:no|okay|ok|hey|please|just|wait|terp) )*(?:stop|cancel|yes|yeah|yep|no|nope|okay|ok|wait|undo|undo that|never ?mind|pause|play|next|back|mute|quiet|go ahead|do it|send it|sure)(?: (?:it|that|now|please))*")
HANGS = re.compile(r"(?:^|\s)(?:a|an|the|to|and|or|but|because|if|my|your|our|their|his|says|saying|called|named|titled|uh|um|uhm|like|with|from|of|for|at|is|are|was|that says|which|every|about|between|into|then|so|also|i|we|he|she|they|und|oder|der|die|das|mit|y|o|el|la|con|et|ou|le|les|avec)$")
ENDS = re.compile(r"\b(?:what|who|where|which)\b.*\b(?:for|from|of|at|to|like|with|about|is|are|was)$|\b(?:is|are|do|does|was) (?:that|this|it|he|she|they|you|i)\b.*\b(?:for|from|of|with|about|like)$|\blog(?:ged)? in$|^(?:i think|so do|yes) (?:so|i)$|\bwhat (?:it|that|this|time it) (?:is|was)$")
LEAD = r"^(?:(?:please|and|then|also|now|so|just|okay|ok|hey|terp|actually|no|sorry|can you|could you|would you|will you|i want you to|i need you to|go ahead and|let's) )*"
LACKS = re.compile(LEAD + r"(?:(?:send|forward|email|text|message) (?:the |an? |this |my )?\w+|(?:set|start) (?:a|an|the) (?:timer|alarm|reminder)|(?:open|close|play|search(?: for)?|look up|find|go(?: to)?|type|write|click(?: on)?|press|tell|ask|remind(?: me)?|call|say|google|show me|switch(?: to)?|scroll|turn|set|move|rename|change|make|add|read|take)"
                   r"|(?:move|rename|change|turn|set|switch) (?:the|my|this|that|it)(?: \w+){0,2}|tell \w+|ask \w+)$")
WHOLE = re.compile(r"\b(?:it|that|this|them|to|off|on|up|down|by|for|back|now|again|\d+)$")
ORDER = re.compile(LEAD + r"(?:open|close|play|pause|resume|search|look|find|go|type|write|click|press|tell|ask|remind|call|say|google|show|switch|scroll|turn|set|start|stop|move|rename|change|make|add|read|take|send|reply|copy|paste|cut|undo|redo|save|delete|remove|skip|mute|unmute|minimi[sz]e|maximi[sz]e|lock|restart|reload|refresh|cancel|select|create|summari[sz]e|translate|explain|give|put|bring|download|print|quit|zoom)\b")
ASKS = re.compile(LEAD + r"(?:what|what's|who|who's|where|where's|when|why|how|which|is|are|do|does|did|can|could|will|would|should|was|were)\b")


# What the models make of short commands, where it makes no sense as it stands.
MISHEARD = [(re.compile(p), r) for p, r in ((r"(?i)^(?:s?top+|stopped)\W*$", "Stop."), (r"(?i)^and do (that|it|this)\b", r"Undo \1"), (r"(?i)\bto[ -]morrow\b", "tomorrow"), (r"(?i)\b(?:git|get|gith?) ?hub\b", "GitHub"), (r"(?i)\bfire fox\b", "Firefox"), (r"(?i)\byou tube\b", "YouTube"))]


def words(text: str) -> list[str]:
    text = unicodedata.normalize("NFC", text.casefold().replace("’", "'"))
    return "".join(c if c == "'" or unicodedata.category(c)[0] in "LMN" else " " for c in text).split()


def patience(text: str) -> float:
    """How many seconds of quiet after these words close the sentence."""
    said = " ".join(words(text))
    if not said:
        return .6
    if SHORT.fullmatch(said) and (not text.rstrip().endswith(",") or is_stop(text)):
        # A first read of "Yeah, cancel that" can be just "Yeah.".
        # Include polite forms and commands like "Send it now" that can
        # answer a pending question. Stop and Cancel still take priority.
        return .7 if verdict(text) == "yes" else .3
    if waiting_for_more(text):
        return 2.0
    if re.search(r"(?:…|\.\.\.|[-–])\s*$", text) and not said.endswith("dot"):
        return 1.6
    if HANGS.search(said) and not ENDS.search(said) and not text.rstrip().endswith("?"):
        return 2.0
    if text.rstrip().endswith((",", ":")):
        return 1.4
    if LACKS.match(said) and not WHOLE.search(said):
        return 1.2
    parts = [" ".join(words(p)) for p in re.split(r"(?<=[.!?])\s+", text) if words(p)]
    if ORDER.match(parts[-1]) or ORDER.match(parts[0]) or ASKS.match(parts[-1]) or "?" in text:
        # "Delete it" can approve a pending action even though it misses SHORT.
        if verdict(text) == "yes":
            return .7
        return .4 if len(said.split()) > 1 else .6
    return .7 if len(said.split()) < 4 else 1.0             # somebody tells something: more is likely to come


def tidy(text: str) -> str:
    """What the model wrote, or "" if that is one of the things it writes when nobody said anything."""
    text = core.flat(text)
    text = LOOP.sub(r"\1", text)
    for wrong, right in MISHEARD:
        text = wrong.sub(right, text)
    return "" if NOTHING.fullmatch(text) or not re.search(r"\w", text) else text


def joined(parts: Iterable[str]) -> str:
    """Segment boundaries are pauses, not necessarily spaces."""
    out = []
    for part in parts:
        if text := part.strip():
            if out:
                out.append(core.word_space(out[-1], text))
            out.append(text)
    return "".join(out)


def sounds(word: str) -> str:
    """Words that sound alike look alike this way: "Obsidian" and "obsidean", "Kubek" and "coubec"."""
    w = "".join(c for c in unicodedata.normalize("NFKD", word.casefold()) if c.isalnum())
    for a, b in (("tch", "ch"), ("sch", "sh"), ("ph", "f"), ("ght", "t"), ("gh", "g"), ("ck", "k"), ("qu", "kw"), ("x", "ks"), ("wr", "r"), ("kn", "n"), ("ce", "se"), ("ci", "si"), ("cy", "sy"), ("ch", "C"), ("c", "k"), ("q", "k"), ("z", "s"), ("ee", "i"), ("ea", "i"), ("ie", "i"), ("oo", "u"), ("ou", "u"), ("y", "i"), ("v", "f"), ("dg", "j")):
        w = w.replace(a, b)
    w = re.sub(r"(.)\1+", r"\1", w)
    return w[:1] + re.sub(r"[aeiou]+", "a", w[1:]).rstrip("a")


# Ordinary words that are never turned into a name, unless nothing but the spelling differs.
PLAIN = frozenset("""a able about above add after again all also always am an and any app apps are around as ask at away back bad be because been before begin below best better big bit book both bring button but buy by call came can cancel chat check
clear click clip close cloud code come copy could cut day delete did do does done down drop each edit email end enter even every file files find first fix folder for from full get give go good got great had has have he hear hello help her here hi high him his home how
i if image in into is it just keep key know last late later least left less let like line link list little live load long look low made mail make many map me menu message mind minute minutes more most move much music mute my name near need never new next nice no not
note notes now of off old on once one only open or other our out over page paste pause person photo picture place play please point post press print put question quick quit read real right run said same save say screen search second see select send set share she
short should show side sign so some song soon sound start stay stop store such sure tab take talk tell text than thank that the their them then there these they thing think this time timer to today told tomorrow too top turn two type under undo up us use very video
view volume wait want was watch way we web week well went were what when where which while who why will window windows with word words work would write yes yet you your zoom three four five six seven eight nine ten table paint word signal cursor steam slack discord files""".split())
BEFORE_NAME = re.compile(r"(?:open|close|start|launch|quit|switch to|go to|back to|play|show|click|click on|press|in|on|to|tell|ask|message|call|find|search|by|with|from|app|folder|named|called)$")


def names_of(labels: Iterable[str]) -> list[str]:
    """The words worth knowing out of window labels and app names: names, not sentences."""
    out: dict[str, None] = {}
    for label in labels:
        for part in re.split(r"[|•·:;,()\[\]\"“”\n]| [-–—] ", str(label)[:200]):
            part = core.flat(part).strip(" .!?…*")
            ws = part.split()
            if 0 < len(ws) <= 3 and 3 <= len(part) <= 40 and not part.isdigit() and not all(w.casefold() in PLAIN for w in ws) and re.search(r"[^\W\d]{3}", part) and any(c.isupper() for c in part):
                out.setdefault(part)
    return list(out)[:120]


def mend(text: str, names: list[str]) -> str:
    """Puts the names on the screen in the place of what sounds the same: "open git hub" gives GitHub. Ordinary words stay what they are."""
    if not names or not text:
        return text
    toks = [(m[0], m.start(), m.end()) for m in re.finditer(r"[^\W_]+(?:['’-][^\W_]+)*", text)]
    keys = []
    for name in names:
        letters = "".join(words(name))
        keys.append((name, letters, sounds(letters), len(name.split())))
    out, at, i = [], 0, 0
    while i < len(toks):
        best = (0.0, "", 0)
        led = BEFORE_NAME.search(" ".join(words(text[:toks[i][1]])))
        threshold = .76 if led else .86
        for size in (3, 2, 1):
            if i + size > len(toks):
                continue
            span = text[toks[i][1]:toks[i + size - 1][2]]
            if size > 1 and re.search(r"[.!?,;]", span):
                continue
            heard = "".join(words(span))
            plain = all(w in PLAIN for t in toks[i:i + size] for w in words(t[0]))
            pronounced = "" if plain else sounds(heard)
            for name, letters, key, n in keys:
                if heard == letters:
                    # An exact spelling must still beat a longer fuzzy span.
                    # Otherwise "Calculator Plus" can lose its last word.
                    if plain and size == 1:
                        name = span
                    score = 2.0
                elif plain or abs(n - size) > 1 or len(letters) < 4 or heard[:1] != letters[:1] and pronounced[:1] != key[:1]:
                    continue
                else:
                    score = .5 * difflib.SequenceMatcher(None, heard, letters).ratio() + .5 * difflib.SequenceMatcher(None, pronounced, key).ratio()
                    score = score if score >= threshold else 0
                if score > best[0]:
                    best = (score, name, size)
                    if score == 2:                 # exact, longest span first, first name wins ties
                        break
            if best[0] == 2:
                break
        if best[2]:
            out += [text[at:toks[i][1]], best[1]]
            i += best[2]
            at = toks[i - 1][2]
        else:
            i += 1
    return "".join(out) + text[at:]


# ---- who reads ----

def busy() -> float:
    """How many programs want each core."""
    try:
        return os.getloadavg()[0] / (os.cpu_count() or 1)
    except OSError:
        return 0.0


def threads() -> int:
    """On a busy PC only one: several wait for each other all the time then, and it took four times as long."""
    if busy() > 1.5:
        return 1
    try:
        n = len(os.sched_getaffinity(0))
    except AttributeError:
        n = os.cpu_count() or 2
    return max(1, min(4, n - 1 if n > 2 else n))


class Local:
    """A model on this PC, through sherpa-onnx. It is fed whole phrases."""
    near = True

    def __init__(self, what: str):
        self.name, self.boosts, self.slow = what, False, False
        self._load()

    def _load(self) -> None:
        import sherpa_onnx as so
        what, self.threads = self.name, threads()
        kind, f = models.CATALOG[what].kind, lambda *p: models.find(what, *p)
        if kind == "nemo":
            common = dict(encoder=f("encoder*.onnx"), decoder=f("decoder*.onnx"), joiner=f("joiner*.onnx"), tokens=f("tokens.txt"), num_threads=self.threads, model_type="nemo_transducer")
            self.model = so.OfflineRecognizer.from_transducer(**common)
        else:
            self.model = so.OfflineRecognizer.from_moonshine(preprocessor=f("preprocess*.onnx"), encoder=f("encode.int8.onnx"), uncached_decoder=f("uncached*.onnx"), cached_decoder=f("cached*.onnx"), tokens=f("tokens.txt"), num_threads=self.threads)

    def read(self, sound, language: str = "") -> str:
        s = self.model.create_stream()
        s.accept_waveform(RATE, np.concatenate((sound, np.zeros(RATE // 5, np.float32))))      # a word that ends with the sound loses its end
        start = time.monotonic()
        self.model.decode_stream(s)
        self.slow = time.monotonic() - start > .8
        return s.result.text

    def settle(self) -> None:
        """Between two sentences: the PC became busy, or calm again, so it is loaded anew with as many threads as suit that."""
        n = threads()
        if n < self.threads and self.slow or n > self.threads and busy() < .5:
            old = self.model
            try:
                self._load()
            except Exception:           # no room for it: then as it was
                self.model = old

    def close(self) -> None:
        self.model = None


class Whisper:
    """faster-whisper, for a PC that has it already: "whisper:small.en", or a folder. The one way here to use an NVIDIA card. Nothing is downloaded."""
    near = True
    default = "small.en"

    def __init__(self, what: str):
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        from faster_whisper import WhisperModel
        self.name, which = what, what.partition(":")[2] or self.default
        try:
            self.model = WhisperModel(which, device="cuda", compute_type="float16", local_files_only=True)
            self.read(np.zeros(RATE, np.float32))
        except Exception:               # no card, or not enough room on it
            self.model = WhisperModel(which, device="cpu", compute_type="int8", cpu_threads=threads(), local_files_only=True)

    def read(self, sound, language: str = "en") -> str:
        got = list(self.model.transcribe(sound, language=language or None, beam_size=1, without_timestamps=True, condition_on_previous_text=False, temperature=0)[0])
        return "" if not got or got[0].no_speech_prob > .6 or min(p.avg_logprob for p in got) < -1 else joined(p.text for p in got)

    def close(self) -> None:
        self.model = None


class Line:
    """A connection to a speech server that stays open. No proxy, and it does not follow to another address."""

    def __init__(self, address: str, key: str = ""):
        u = urlsplit(address.rstrip("/"))
        if u.scheme not in ("http", "https") or not u.hostname:
            raise core.Down("The address of the speech server is not a web address")
        from ..brains.web import is_home, is_here                        # the same rule as for a brain
        near = is_here(address)
        if u.scheme == "http" and not is_home(address):
            raise core.Down(f"I will not send your voice or my answers to {u.hostname} without https")
        if u.scheme == "http" and not near and key and os.environ.get(key):
            raise core.Down(f"I will not send your key to {u.hostname} without https")
        self.make = (lambda: http.client.HTTPSConnection(u.hostname, u.port, timeout=10, context=ssl.create_default_context())) if u.scheme == "https" else (lambda: http.client.HTTPConnection(u.hostname, u.port, timeout=1 if near else 4))
        self.host, self.path, self.key, self.on, self.lock = u.netloc.rpartition("@")[2], u.path, key, None, threading.Lock()

    def ask(self, path: str, body: bytes, kind: str, wait: float = 12) -> bytes:
        head = {"Content-Type": kind, "User-Agent": "TerpPilot", **({"Authorization": "Bearer " + token} if (token := os.environ.get(self.key, "") if self.key else "") else {})}
        with self.lock:
            for again in (True, False):
                fresh = self.on is None
                try:
                    self.on = self.on or self.make()
                    if self.on.sock is None:
                        self.on.connect()
                    self.on.sock.settimeout(wait)
                    self.on.request("POST", self.path + path, body, head)
                    r = self.on.getresponse()
                    out = r.read(40_000_001)
                    if r.status != 200:
                        raise core.Down(f"it answers with error {r.status}")
                    if len(out) > 40_000_000:
                        raise core.Down("it does not stop sending")
                    return out
                except (OSError, http.client.HTTPException, core.Down) as e:
                    self.drop()
                    if fresh or not again or isinstance(e, (TimeoutError, core.Down)):      # a kept connection may have been hung up: that is worth a second try
                        raise core.Down(str(e) if isinstance(e, core.Down) else "it takes too long" if isinstance(e, TimeoutError) else "nobody answers at that address") from e
        raise core.Down("nobody answers at that address")

    def drop(self) -> None:
        on, self.on = self.on, None
        if on:
            on.close()

    close = drop


class Server:
    """Whatever answers the way OpenAI's /audio/transcriptions does."""
    near = False

    def __init__(self, address: str, model: str = "", key: str = ""):
        self.line, self.model = Line(address, key), model or "whisper-1"
        self.name = self.line.host

    def read(self, sound, language: str = "") -> str:
        out = io.BytesIO()
        with wave.open(out, "wb") as w:
            w.setparams((1, 2, RATE, 0, "NONE", ""))
            w.writeframes((np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes())
        mark = "TerpPilot-end-of-part"
        part = lambda field, value, more="": f'--{mark}\r\nContent-Disposition: form-data; name="{field}"{more}\r\n\r\n'.encode() + value + b"\r\n"
        body = b"".join(part(k, v.encode()) for k, v in dict(model=self.model, response_format="json", **(dict(language=language) if language else {})).items())
        body += part("file", out.getvalue(), '; filename="said.wav"\r\nContent-Type: audio/wav') + f"--{mark}--\r\n".encode()
        try:
            return str(json.loads(self.line.ask("/audio/transcriptions", body, f"multipart/form-data; boundary={mark}"))["text"])
        except (ValueError, KeyError, TypeError) as e:
            raise core.Down("nobody can make sense of its answer") from e

    def close(self) -> None:
        self.line.close()


def installed() -> list[str]:
    return models.installed("ears")


def best(language: str = "en") -> str:
    """The model for this language that is on this PC, the best first."""
    here = installed()
    fits = [k for k in here if (language or "de") in models.CATALOG[k].languages]           # "": any language, so the one that knows many
    if language == "zh" and not fits:
        return ""
    return (fits or here or [""])[0]


class NoLocalModel(core.Down):
    """A download can resolve this without a settings change."""


def local_name(settings: dict) -> str:
    """Check before opening the microphone, and again if a speech server needs a fallback."""
    want, language = settings.get("ears_model") or "", settings.get("language", "en")
    if want.startswith("whisper"):
        name = want
        chinese = not (want.partition(":")[2] or Whisper.default).endswith(".en")
    else:
        name = want if want in CHOICES and models.have(want) else best(language)
        chinese = name and "zh" in models.CATALOG[name].languages
    if language == "zh" and not chinese:
        raise core.Down("To hear Chinese, I need a multilingual Whisper model already on this PC or a speech server that understands Chinese. You can type meanwhile")
    if not name:
        raise NoLocalModel("I cannot hear yet: there is no speech model on this PC. The settings window can fetch one")
    return name


def load(settings: dict):
    """The reader for these settings. Raises core.Down with a sentence for the user."""
    if np is None:
        raise core.Down("I cannot hear yet: the Python package numpy is missing. Run install.sh again")
    if settings.get("ears") == "server":
        return Server(settings.get("ears_address") or "", settings.get("ears_server_model") or "", settings.get("ears_key") or "")
    try:
        name = local_name(settings)
        return Whisper(name) if name.startswith("whisper") else Local(name)
    except ImportError as e:
        raise core.Down(f"I cannot hear yet: the Python package {e.name} is missing. Run install.sh again") from e
    except core.Down:
        raise
    except Exception as e:
        raise core.Down("The speech model did not load. Fetch it again in the settings window") from e


# ---- when somebody talks ----

DETECTOR_FAILURE = "The installed speech detector could not start. Hands-free commands are off."
DETECTOR_HELP = "Hold the Talk shortcut while speaking or type. Check sherpa-onnx and vad.onnx, then restart TerpPilot."


def clipped(sound) -> bool:
    """Sustained saturation, including a clipped signal turned down by the mixer."""
    if sound is None or not len(sound):
        return False
    if np.count_nonzero(np.abs(sound) >= .995) * 10 >= len(sound):
        return True
    # Reduced gain moves both flat rails inwards. Require a pile-up at
    # both signed extrema, not just a quiet recording or a single peak.
    low, high = sound.min(), sound.max()
    if not low < 0 < high:
        return False
    below, above = np.count_nonzero(sound == low), np.count_nonzero(sound == high)
    return min(below, above) * 50 >= len(sound) and (below + above) * 10 >= len(sound)


class Gate:
    """Use Silero and the room level. Loudness alone is intentional only when no detector is installed."""

    def __init__(self):
        self.lately, self.vad, self.calm = collections.deque(maxlen=110), None, 0         # how loud the last 3.5 s were
        self.failed = False
        try:
            if not models.have("vad"):
                return
            import sherpa_onnx as so
            config = so.SileroVadModelConfig(model=str(models.place("vad")), threshold=.45,
                                             min_silence_duration=.01, min_speech_duration=.01, window_size=WINDOW)
            vad = so.VadModel.create(so.VadModelConfig(silero_vad=config, sample_rate=RATE))
            if callable(vad.is_speech) and callable(vad.reset):
                self.vad = vad
        except Exception:               # the package or model can be incompatible
            pass
        self.failed = self.vad is None

    def talks(self, window, top: float) -> tuple[bool, float]:
        """top: how loud the phrase is that goes on right now, or 0. Far below that is somebody else, or a television."""
        level = float(np.sqrt(np.mean(window * window)))
        self.lately.append(level)
        floor = sorted(self.lately)[len(self.lately) // 8]          # even while somebody talks there are gaps, so this is the room
        if self.vad is None:
            return level > max(.006, 2.5 * floor, .2 * top), level
        voice = self.vad.is_speech(window)
        self.calm = 0 if voice else self.calm + 1
        if self.calm == 60:             # it remembers a long quiet, and then needs a while to believe that somebody talks
            self.vad.reset()
            self.calm = 0
        return voice and level > max(.0015, 1.3 * floor if not top and len(self.lately) > 60 else 0, .15 * top), level


class Spot:
    """Knows one word, "stop", and hears it where the model for sentences writes "Dump" or "Sup". A small model of its own, 5 MB."""

    def __init__(self):
        import sherpa_onnx as so
        f = lambda what: models.find("stop", what + "*.int8.onnx")
        with tempfile.NamedTemporaryFile("w", suffix=".txt") as t:
            t.write("▁ST O P\n")
            t.flush()
            self.model = so.KeywordSpotter(tokens=models.find("stop", "tokens.txt"), encoder=f("encoder"), decoder=f("decoder"), joiner=f("joiner"), num_threads=1, keywords_file=t.name, keywords_score=1.0, keywords_threshold=.25)
        self.begin()

    def begin(self) -> None:
        self.stream = self.model.create_stream()

    def hears(self, sound) -> bool:
        self.stream.accept_waveform(RATE, sound)
        got = False
        while self.model.is_ready(self.stream):
            self.model.decode_stream(self.stream)
            if self.model.get_result(self.stream):
                got = True
                self.model.reset_stream(self.stream)
        return got


def spot(settings: dict) -> Spot | None:
    """Only for who speaks English, and has fetched it."""
    try:
        return Spot() if settings.get("language", "en") in ("en", "") and models.have("stop") else None
    except Exception:                   # another version of sherpa-onnx, a file that is missing: the big model hears "stop" too, only not as well
        return None


class Ears:
    """feed() gets 20 ms at a time. heard(text, final), begins(): somebody is really talking now. nothing(): there were no words in it. note(text): for the user."""

    def __init__(self, heard: Callable[[str, bool], None], settings: dict | None = None, begins: Callable[[], None] = lambda: None, nothing: Callable[[], None] = lambda: None, note: Callable[[str], None] = lambda t: None, reading: Callable[[], None] = lambda: None, spotted: Callable[[], None] = lambda: None):
        self.heard, self.begins, self.nothing, self.note, self.reading, self.settings = heard, begins, nothing, note, reading, dict(settings or {})
        self.spotted = spotted          # the word "stop" was in it, alone or in a sentence: comes while somebody still talks
        self.names: list[str] = []
        self.soon = False               # is the voice talking? Then begins() comes earlier: it only holds its breath
        self.sound: queue.Queue = queue.Queue(maxsize=1500)         # half a minute
        self.jobs, self.model, self.spare, self.failed, self.fell = Latest(), None, None, "", 0.0
        self.missing_local = False
        self.detector_failed = False
        self.clip_notice_after = 0.0
        self.ready, self.lock, self.up, self.holding, self.took = threading.Event(), threading.Lock(), False, False, .3
        self.talking, self.level, self.began, self.still = False, 0.0, 0.0, 0          # still: quiet windows since somebody talked
        self.last: dict = {}            # of the latest sentence: ended, told (monotonic seconds), took: for the tests and the doctor

    def warm(self) -> None:
        """Loads the model beside. It stays until close()."""
        with self.lock:
            if self.up:
                return
            self.up = True
            self.failed = ""
            self.missing_local = False
            self.ready.clear()
        self.sound, self.jobs = queue.Queue(maxsize=1500), Latest()
        threading.Thread(target=self._read, args=(self.jobs,), name="reading", daemon=True).start()
        threading.Thread(target=self._listen, args=(self.sound, self.jobs), name="listening", daemon=True).start()

    def close(self) -> None:
        with self.lock:
            if not self.up:
                return
            self.up = False
        self.reset(None)
        self.jobs.put(None)

    def _put(self, what) -> None:
        try:
            self.sound.put_nowait(what)
        except queue.Full:              # the PC cannot keep up: the newest counts
            pass

    def feed(self, frame: bytes, at: float | None = None) -> None:
        if self.up:
            self._put((time.monotonic() if at is None else at, frame))

    def reset(self, what: str | None = "drop") -> None:
        """Forget what is being said right now."""
        # Putting a reset behind old audio still decodes it, and a full queue
        # drops the reset itself. Do not lose a pending close on a second reset.
        with self.lock:
            for _ in range(self.sound.qsize()):
                try:
                    _, queued = self.sound.get_nowait()
                except queue.Empty:
                    break
                if queued is None:
                    what = None
                    break
            self.jobs.discard()
            self._put((0.0, what))

    def hold(self, on: bool, *, tapped: bool = False) -> None:
        """While a key is held everything counts, and the sentence is over when it is let go."""
        self._put((time.monotonic(), "hold" if on else "tap" if tapped else "let go"))

    def expect(self, names: Iterable[str]) -> None:
        self.names = names_of(names)

    # ---- the model, on its own thread

    def _words(self, sound) -> str:
        """Reads it, with the server or without it."""
        language, start = self.settings.get("language", "en"), time.monotonic()
        try:
            if isinstance(self.model, Server) and time.monotonic() < self.fell:
                raise core.Down("")
            said = self.model.read(sound, language)
            if self.fell:
                self.fell = 0.0
                self.note(f"The speech server {self.model.name} works again.")
        except core.Down as e:
            first = not self.fell
            self.fell = time.monotonic() + 20 if str(e) else self.fell
            self.spare = self.spare or load({**self.settings, "ears": "local"})
            if first:
                self.note(f"The speech server {self.model.name} does not work: {e}. This PC listens by itself meanwhile.")
            said = self.spare.read(sound, language)
        self.took = .7 * self.took + .3 * (time.monotonic() - start)
        text = mend(tidy(said), self.names)
        # Severely overloaded input can decode as a fluent "Yeah" even
        # with no speech. Reject previews as well as finals, but keep Stop.
        if text and clipped(sound) and not is_stop(text):
            if start >= self.clip_notice_after:
                self.clip_notice_after = start + 15
                self.note("The microphone is clipping. Lower the input volume or use the keyboard.")
            return ""
        return text

    def _read(self, jobs: Latest) -> None:
        try:
            self.model = load(self.settings)
            if self.model.near:
                self.model.read(np.zeros(RATE, np.float32), self.settings.get("language", "en"))         # the first time takes longer
        except core.Down as e:
            self.missing_local = isinstance(e, NoLocalModel)
            self.failed = str(e)
        except Exception:  # a local runtime can fail on its first, silent read
            self.failed = "The speech model did not load. Fetch it again in the settings window"
        if self.failed:
            self._tell(self.note, self.failed + ".")
        self.ready.set()
        while (job := jobs.get()) is not None:
            sound, done = job
            try:
                done(self._words(sound) if not self.failed else "")
            except core.Down as e:      # the server is away and there is no model here
                self.note(str(e) + ".")
                done("")
            except Exception as e:
                self.failed_to_tell = repr(e)[:300]
                self.note("The speech model stopped in the middle of that. Say it again, please.")
                done("")
            if jobs.empty and not self.talking and isinstance(self.model, Local):
                self.model.settle()
        for m in (self.model, self.spare):
            if m:
                m.close()
        self.model = self.spare = None

    # ---- when it begins and ends, on another

    def _listen(self, sound: queue.Queue, jobs: Latest) -> None:
        if np is None:
            return
        gate, rest, spots, stop = Gate(), np.zeros(0, np.float32), spot(self.settings), False
        before, phrase = collections.deque(maxlen=BEFORE), []
        loud, quiet, begun, buffered_at = 0, 0, False, 0.0
        top, held, turn, kept, text, read_at, asked, last = 0.0, False, 0, "", None, -1, 0, 0.0
        tell = self._tell
        self.detector_failed = broken = getattr(gate, "failed", False)
        if broken:
            tell(self.note, DETECTOR_FAILURE + " " + DETECTOR_HELP)
        # Normally the sentence decoder double-checks a slower Stop. When it is
        # disabled, give the independent spotter that same bounded window.
        stop_limit = STOPS[1] if broken else STOPS[0]

        def ask(final: bool, sound_) -> None:
            nonlocal asked
            asked = len(phrase)
            mine = turn
            jobs.put((np.concatenate(sound_), lambda words_: self._put((time.monotonic(), ("read" if final else "part", mine, len(sound_), words_)))), final)

        def preview(said: str) -> None:
            # A preview can run a quick command. When the keyword model
            # already heard Stop, wait for the final before doing anything else.
            if stop and not held and not kept and loud <= STOPS[1] and not is_stop(said):
                return
            tell(self.heard, joined((kept, said)), False)

        def lead_in(at: float) -> list:
            # A soft start can alternate speech and quiet. Date the words from
            # the first speech still in the sound we are sending to the model.
            self.began = next((start for _, start in before if start), at)
            return [window for window, _ in before]

        def over(said: str) -> None:
            nonlocal phrase, loud, quiet, top, kept, text, read_at, turn, asked
            said, turn = joined((kept, said)), turn + 1
            before.clear()
            if quiet:                   # a released key can end on the word itself
                before.extend((w, 0.0) for w in phrase[-min(4, quiet):])
            phrase, loud, quiet, top, kept, text, read_at, asked, self.talking = [], 0, 0, 0.0, "", None, -1, 0, False
            self.last.update(told=time.monotonic(), ended=last)
            tell(self.heard, said, True) if said else tell(self.nothing)
        while True:
            at, got = sound.get()
            if got is None:
                return
            if isinstance(got, tuple):                  # words from the model
                kind, which, size, said = got
                if which != turn:
                    continue
                if kind == "part":
                    if said and text is None:
                        preview(said)
                elif size < 0:                          # the first part of a long one
                    kept = joined((kept, said))
                elif size == read_at:
                    text = said
                    if held is None:                    # the key was let go: that was all of it
                        held = False
                        over(text)
                    elif said:
                        preview(said)
                continue
            if isinstance(got, str):
                if got == "hold":
                    if broken:
                        # Audio heard only by the Stop spotter must not become
                        # part of a held request, even across a partial window.
                        before.clear()
                        rest = np.zeros(0, np.float32)
                    held, phrase, loud, quiet, turn, kept, text, asked = True, lead_in(at), 0, 0, turn + 1, "", None, 0
                    self.talking, top, stop = True, 0.0, False
                elif got in ("let go", "tap"):
                    if held:
                        held, last = None, at
                        rest = np.zeros(0, np.float32)   # no fragment of the hold belongs to the next sentence
                        # A tap starts out just like a hold, but opens hands-free listening.
                        if phrase and loud > 2 and not (broken and got == "tap"):
                            read_at = len(phrase)
                            tell(self.reading)
                            ask(True, list(phrase))
                        else:
                            held = False
                            over("")
                else:
                    before.clear()
                    rest, read_at, self.began = np.zeros(0, np.float32), -1, 0.0
                    phrase, loud, quiet, top, kept, text, turn, asked, held, self.talking = [], 0, 0, 0.0, "", None, turn + 1, 0, False, False
                continue
            if held is None:                            # it is being read
                continue
            if not len(rest):
                buffered_at = at - len(got) / (2 * RATE)
            rest = np.concatenate((rest, np.frombuffer(got, np.int16).astype(np.float32) / 32768))
            while len(rest) >= WINDOW:
                window, rest = rest[:WINDOW], rest[WINDOW:]
                start, buffered_at = buffered_at, at - len(rest) / RATE
                talking, level = gate.talks(window, top)
                self.level, self.still = level, 0 if talking else self.still + 1
                if broken and not held and not spots:
                    continue
                if not phrase and not held:
                    before.append((window, start if talking else 0.0))
                    loud = loud + 1 if talking else 0
                    if loud >= 2:
                        phrase, quiet, self.talking, last = lead_in(start), 0, True, at
                        turn, begun, stop = turn + 1, False, False
                        if spots:
                            spots.begin()
                            spots.hears(np.concatenate(phrase))
                    continue
                phrase.append(window)
                top = max(top * .998, level if talking else 0)
                if talking:
                    loud, quiet, last = loud + 1, 0, at
                    if text is not None or read_at >= 0:        # he goes on: what was read is not all of it
                        text, read_at = None, -1
                    if loud >= (4 if self.soon else SURE) and not begun and not held and not broken:
                        begun = True
                        tell(self.begins)
                else:
                    quiet += 1
                if spots and not held and (spots.hears(window) or quiet == READ and loud <= stop_limit
                                            and spots.hears(np.zeros(RATE // 2, np.float32))):
                    stop = True
                    tell(self.spotted)
                if stop and quiet >= READ and not kept and 2 < loud <= stop_limit:
                    over("Stop.")
                    continue
                # The independent Stop spotter can still cancel. Never send hands-free
                # audio to the recognizer, or preview a hold that may turn out to be a tap.
                if broken and not held:
                    if quiet >= READ or len(phrase) * WINDOW > LONGEST:
                        over("")
                    continue
                gap = max(12, int(3 * self.took / .032))        # as often as the PC can take
                if not broken and loud >= SURE and not quiet and len(phrase) - max(asked, BEFORE) >= gap and jobs.idle and self.ready.is_set():
                    ask(False, list(phrase))
                if len(phrase) * WINDOW > LONGEST:              # cut where it is quietest
                    n = len(phrase)
                    i = min(range(n - 94, n - 6), key=lambda k: float(sum(np.abs(w).mean() for w in phrase[k:k + 3]))) + 1
                    head, phrase, mine, asked = phrase[:i], phrase[i:], turn, 0
                    jobs.put((np.concatenate(head), lambda words_, mine=mine: self._put((time.monotonic(), ("read", mine, -1, words_)))), "keep")
                if held:
                    continue
                if quiet == READ and loud < 3:                  # a click
                    over("")
                    continue
                if quiet >= EARLY and loud > 2 and read_at < 0:
                    read_at = len(phrase)
                    tell(self.reading)
                    ask(True, list(phrase))
                if stop and text is not None and not kept and loud <= STOPS[1] and len(words(text)) < 3 and "stop" not in words(text):
                    text = "Stop."                              # it wrote "Dump"
                if text is not None and quiet * .032 >= patience(joined((kept, text))):
                    over(text)

    def _tell(self, who, *what) -> None:
        try:
            who(*what)
        except Exception as e:                          # whoever listens may fail, the ears go on
            self.failed_to_tell = repr(e)[:300]


class Latest:
    """Jobs for the model. A new guess at what is being said takes the place of an older one that has not begun. Those marked "keep" all count."""

    def __init__(self):
        self.jobs, self.cond, self.busy = [], threading.Condition(), False

    @property
    def idle(self) -> bool:
        return not self.busy and not self.jobs

    @property
    def empty(self) -> bool:
        return not self.jobs

    def discard(self) -> None:
        """Cancel unread audio including long-phrase fragments, never shutdown."""
        with self.cond:
            self.jobs = [j for j in self.jobs if j[0] is None]

    def put(self, job, final: bool | str = True) -> None:
        with self.cond:
            self.jobs = [] if job is None else [j for j in self.jobs if j[1] == "keep"]
            self.jobs.append((job, final))
            self.cond.notify()

    def get(self):
        with self.cond:
            self.busy = False
            while not self.jobs:
                self.cond.wait()
            self.busy = True
            return self.jobs.pop(0)[0]
