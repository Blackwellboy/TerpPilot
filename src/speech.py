"""The voice without a voice service: Windows' own voices talk, and this PC's own ears listen. No sound leaves the PC.

It has the same few methods as the live voice in voice.py, so the rest of the program does not care which one it has. What he says comes
from ears.py straight to the session, so here is only the talking. The call window plays the sound, because only then can it keep the
microphone from hearing it. It also goes quiet by itself the moment he talks, and waits to be told whether that was anything (hush) or a cough (go_on).

A more natural voice is used as soon as it is there: Kokoro or Piper, a package and a file in data/voices. setup.example.toml says which.
Or one on a speech server of his own.
"""
import base64
import ctypes
import queue
import re
import struct
import threading
import time

import numpy as np

import aloud
import nearby
import parts
import tongue

ONECORE = r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore"
BEST = ("natural", "eva", "mark")               # the ones that sound least like a machine, best first
ONLINE = re.compile(r"(?i)\bonline\b")          # "Microsoft Aria Online (Natural)": some programs put Microsoft's web voices among Windows' own. Those send every sentence out, and are silent without internet
VOICES = parts.HERE.parent / "data" / "voices"
ASKS = re.compile(r"(?s)\bShould I\b.*\?$")       # a question that waits for his yes, see question() in app.py: read out in full
heard = lambda text, share: share >= .85 and (1 - share) * len(text) < 15       # whoever cuts in on the last word has heard the sentence. Of a very long one the last seventh is many words
OFF = "The voice is off in the setup. Type to me instead."


class Silent:
    """Typing only."""
    kind, sure, live, about = "none", True, False, ""

    def __init__(self, on_event=None, push=None):
        pass

    def start(self, sdp, voice=None, items=()):
        raise RuntimeError(OFF)

    def nothing(self, *_):
        """No connection to make, nothing to tell anybody, nothing to close."""
    connect = renew = say = know = hang_up = close = hush = go_on = spoke = paused = nothing

    def switched(self):
        return False

    def lost(self, e):
        return False


class LocalVoice(Silent):
    """Talks sentence by sentence, so it starts at once however long the answer is."""
    kind, want, engine, halt = "local", None, None, None
    pace = 0.0                                  # the seconds this voice needs to make a letter, as last measured. 0: not known yet
    quick = 0.0                                 # and how many of them it says in a second
    english = True                              # was that a voice that is given everything in English words? See Reader.wav

    def __init__(self, on_event, push, want=None):
        """want: another [voice] table than the one in force."""
        self.on_event, self.push, self.live, self.n = on_event, push, False, 0
        self.lines, self.lock, self.saying = queue.Queue(), threading.RLock(), []      # saying: [number, text, has it begun, how much of it he has heard] of what is on its way or being said
        self.want = want
        self.least, self.ahead = 0, dict(text="", at=0, cut=False)
        threading.Thread(target=self.talk, daemon=True).start()

    def start(self, sdp, voice=None, items=()):
        self.hush()
        self.live = True
        return "local"

    def say(self, text):
        text = text.removeprefix("[read] ").strip()
        with self.lock:
            a = self.ahead
            if a["at"] and text.startswith(a["text"].strip()):      # the end of what was said while it was being written
                self.ahead = dict(text="", at=0, cut=False)
                text = text[len(a["text"][:a["at"]].strip()):]
                if a["cut"]:                    # he cut it off while it was still being written: this belongs to what he has not heard
                    rest, text = aloud.pieces(text), ""
                    if rest:
                        self.on_event("cut", dict(heard="", rest=rest, more=a.get("left")))
            self.put(text, whole=bool(ASKS.search(text)) or tongue.asks(text))

    def flow(self):
        """For an answer that is still being written: gives what to call with each bit of it. Every finished sentence is said already, and say() with all of it adds the rest."""
        self.ahead = a = dict(text="", at=0, cut=False)

        def add(bit):
            a["text"] += bit
            ends = [m.end() for m in re.finditer(r"[.!?…][\"'”’)]*\s", a["text"]) if not aloud.SHORT.search(a["text"][:m.start() + 1].rsplit("\n", 1)[-1])]
            with self.lock:                     # he may cut it off this very moment
                if ends and ends[-1] > a["at"] and not a["cut"] and a["text"][:ends[-1]].count("```") % 2 == 0:
                    new, a["at"] = a["text"][a["at"]:ends[-1]], ends[-1]
                    self.put(new)
        return add

    def put(self, text, whole=False):
        if not self.live:
            return
        with self.lock:                         # all of it or nothing: a hush in between would leave its end
            lines = aloud.pieces(text, least=self.least, whole=whole)
            if lines and not whole and not self.saying:         # he waits for the first of them
                lines[:1] = aloud.opening(lines[0], self.pace, self.least, self.quick, aloud.spoken if self.english else aloud.tidy)
            for line in lines:
                if aloud.tidy(line):
                    self.n += 1
                    self.saying.append([self.n, line, False, 0])
                    self.lines.put((self.n, line, whole))

    def talk(self):
        engine = spare = None
        try:                                    # both take a moment the first time, so not when he is waiting for an answer
            engine = self.engine = choose(lambda why: self.on_event("note", why), self.want, lambda *how: self.on_event("served", how))
            self.least = engine.least
            engine.wav("Ready.")
        except Exception:                       # then it is tried again, and told, when there is something to say
            pass
        while True:
            n, line, whole = self.lines.get()
            if n is None:                       # close(): a voice like Kokoro holds hundreds of megabytes, and he may choose another one many times
                if isinstance(engine, Server):  # it may have come up only after that
                    engine.close()
                self.engine = None
                return
            with self.lock:
                before = next((self.saying[i - 1][1] if i else "" for i, s in enumerate(self.saying) if s[0] == n), None)
                halt = self.halt = threading.Event() if before is not None and isinstance(engine, Server) else None
            if before is None:                  # hushed meanwhile
                continue
            try:
                begun, was = time.perf_counter(), engine
                engine = engine or Engine((self.want or parts.now()["voice"]).get("name", ""))
                mine = engine
                if not mine.speaks(tongue.code) and isinstance(mine, (Kokoro, Piper)):         # it has one language. Windows may have a voice for his
                    mine = spare = spare or Engine()
                if isinstance(mine, Reader):    # "speak slower" holds from the next sentence on
                    mine.fit(self.want or parts.now()["voice"])
                if not mine.speaks(tongue.code):                # and an English one cannot be understood: he reads it
                    self.push(t="saying", text=" ".join(s[1] for s in list(self.saying)))
                    self.spoke(n, True)
                    continue
                try:
                    wav = mine.wav(line, whole, halt=halt) if isinstance(mine, Server) else mine.wav(line, whole)
                except Exception as e:
                    if halt and halt.is_set():
                        continue
                    if mine is not engine or isinstance(engine, Engine):
                        raise
                    self.on_event("note", f"{engine.title} failed, so Windows' own voice talks now: {e!r}"[:300])
                    engine, self.least = Engine(), 0
                    wav = engine.wav(line, whole)
                took, many = time.perf_counter() - begun, len(aloud.spoken(line, whole) if mine.english else aloud.tidy(line))
                if many >= 25 and engine is was:                # a new voice, or one that has just failed, says nothing about how fast it is
                    self.english, self.pace = mine.english, took / many
                    self.quick = many * struct.unpack("<I", wav[28:32])[0] / max(1, len(wav) - 44)         # wav[28:32]: its bytes a second
                gap = 0 if not before else .3 if before[-1] in ".!?\"'”" else .12        # for a breath, and the rest was cut off the sound
                with self.lock:                 # nothing of it may arrive after the word to stop
                    if any(s[0] == n for s in self.saying):
                        self.push(t="speak", n=n, gap=gap, wav=base64.b64encode(wav).decode())
            except Exception as e:
                engine = None                   # a new one for the next sentence
                self.on_event("note", f"could not say that: {e!r}"[:300])
                self.spoke(n, True)

    def spoke(self, n, over):
        """The window began a sentence, or finished it. What is on the screen and what counts as said goes by that."""
        with self.lock:
            at = next((i for i, s in enumerate(self.saying) if s[0] == n), None)
            if at is None:
                return
            self.saying[at][2] = True
            for s in self.saying[:at + bool(over)]:
                s[3] = 1
            text, last = " ".join(s[1] for s in self.saying if s[2]), over and at == len(self.saying) - 1
            if last:
                self.saying = []
        self.on_event("said", dict(text=text, final=last))

    def paused(self, n, share):
        """The window went quiet in the middle of a sentence. share: how much of that he has heard."""
        with self.lock:
            for s in self.saying:
                if s[0] == n and isinstance(share, (int, float)):
                    s[3] = share

    def hush(self):
        """He talks, so it does not. What he has not heard is told along with that: a sentence that broke off early is part of it."""
        with self.lock:
            was, self.saying, self.ahead["cut"] = self.saying, [], True
            if was:
                if self.halt:
                    self.halt.set()             # just this sentence, never the health check or the next one
                self.push(t="speak", stop=True)
        if was:                                 # what it had begun to say counts as said
            text, at = " ".join(s[1] for s in was if s[2]), next((i for i, s in enumerate(was) if not heard(s[1], s[3])), len(was))
            cut = dict(heard=" ".join(s[1] for s in was[:at]), rest=[s[1] for s in was[at:]])
            self.ahead["left"] = bool(cut["rest"])
            if text:
                self.on_event("said", dict(text=text, final=True, **(dict(cut=cut) if cut["rest"] else {})))
            else:
                self.on_event("cut", cut)
        return bool(was)

    def go_on(self):
        """The window went quiet because somebody seemed to talk. It was a cough."""
        with self.lock:
            if self.saying:
                self.push(t="speak", go=True)

    def hang_up(self):
        self.live = False
        self.hush()

    def close(self):
        self.hang_up()
        if isinstance(engine := self.engine, Server):
            engine.close()
        self.lines.put((None, "", False))


# ---- how fast and how loud ----------------------------------------------------
def louder(sound, percent):
    """The same samples at this loudness. What would be too loud for 16 bits is bent instead of cut off, so that it does not crackle."""
    if percent == 100:
        return sound
    x, knee = sound.astype(np.float32) / 32768 * percent / 100, .7
    over = np.abs(x) > knee
    x[over] = np.sign(x[over]) * (knee + (1 - knee) * np.tanh((np.abs(x[over]) - knee) / (1 - knee)))
    return np.clip(np.round(x * 32768), -32768, 32767).astype(np.int16)


def manner(voice):
    """How this voice talks now, in percent: dict(speed, usual, loud)."""
    usual, v = getattr(getattr(voice, "engine", None), "usual", 100), getattr(voice, "want", None) or parts.now()["voice"]
    return dict(speed=v.get("speed", usual), usual=usual, loud=v.get("loud", 100))


def wish(v):
    """The same in words, for the live voice, which has no such setting. Nothing, if he wants it as it is."""
    speed, loud = v.get("speed", 100), v.get("loud", 100)
    how = [x for x in (speed != 100 and f"{'more slowly' if speed < 100 else 'faster'} than you usually would, at about {speed} percent of your normal pace",
                       loud != 100 and ("louder and more clearly" if loud > 100 else "more quietly and softly") + " than you usually would") if x]
    return f"They asked you to talk {', and '.join(how)}. Keep to that all the time, also when you read something out." if how else ""


# ---- the voices -----------------------------------------------------------
class Reader:
    """What every voice has: sound(text) gives (16 bit samples, how many a second). least: the fewest letters that sound right by themselves."""
    title, english, language, least = "", True, "en", 0
    usual, loud = 100, 100                      # percent: how fast it talks while nobody chose anything, and how loud it is now

    def fit(self, want):
        """As fast and as loud as the setup says now. Only ever called on the thread the voice belongs to."""
        self.loud = want.get("loud", 100)
        self.pace(want.get("speed", self.usual))

    def pace(self, speed):
        """From now on this fast, in percent."""

    def speaks(self, code):
        return self.language == code

    def wav(self, line, whole=False, **how):
        """One piece, ready to play, without the silence round it: Windows' voices add a tenth of a second in front and .7 behind."""
        sound, rate = self.sound(aloud.spoken(line, whole) if self.english else aloud.tidy(line), **how)
        loud = np.flatnonzero(np.abs(sound.astype(np.int32)) > 150)
        if len(loud):
            sound = sound[max(0, loud[0] - rate // 80):loud[-1] + rate // 16]
        data = louder(sound, self.loud).astype("<i2").tobytes()
        return b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, 2 * rate, 2, 16) + b"data" + struct.pack("<I", len(data)) + data


def on_arm():
    """Is this Windows for ARM, which translates programs made for Intel and AMD, such as this Python? It tells them that they are on such a PC, unless they ask this way."""
    here, there = ctypes.c_ushort(), ctypes.c_ushort()
    try:
        ctypes.windll.kernel32.IsWow64Process2(ctypes.c_void_p(-1), ctypes.byref(here), ctypes.byref(there))
    except AttributeError:                      # an old Windows, and that one is not made for ARM
        return False
    return there.value == 0xAA64


def installed():
    """Windows' voices as [what stands for it, its name], the newer ones first. Only read from Windows' list: no voice says anything for it."""
    import comtypes
    import comtypes.client
    comtypes.CoInitialize()
    new = comtypes.client.CreateObject
    known, found = new("SAPI.SpVoice").GetVoices(), []
    # they are kept in places of their own. Cortana is gone, her voice Eva still comes with Windows. Translated on an ARM PC it crashes inside Windows, and takes the whole program with it
    for place in ("Voices",) if on_arm() else ("CortanaVoices", "Voices"):
        try:
            more = new("SAPI.SpObjectTokenCategory")
            more.SetId(f"{ONECORE}\\{place}")
            more = more.EnumerateTokens()
            found += [more.Item(i) for i in range(more.Count)]
        except comtypes.COMError:
            pass
    return [(v, v.GetDescription()) for v in found + [known.Item(i) for i in range(known.Count)]]


def names():
    """The names of Windows' voices, for the settings."""
    return [name for _, name in installed()]


class Engine(Reader):
    """Windows' speech. It belongs to the thread that made it."""
    usual = 112

    def __init__(self, name="", speed=usual):
        have = installed()
        import comtypes.client
        self.new = comtypes.client.CreateObject
        self.voice = self.new("SAPI.SpVoice")
        self.found, self.names = [v for v, _ in have], [name for _, name in have]
        self.name, self.code = name, None
        self.speaks("en")
        self.rate = None
        self.pace(speed)

    def pace(self, speed):
        if speed != self.rate:
            self.voice.Rate, self.rate = max(-10, min(10, round(10 * np.log(speed / 100) / np.log(3)))), speed       # ten steps are three times as fast

    def speaks(self, code):
        """Takes the best voice for that language, or the one he named. False if this PC has none."""
        import comtypes
        if code == self.code:
            return self.able
        rank = lambda v: next((i for i, b in enumerate(BEST) if re.search(rf"\b{b}\b", v[1].lower())), len(BEST))
        every = list(zip(self.found, self.names))

        def talks(v):
            try:
                return "english" in v[1].lower() and code == "en" or (9 if code == "en" else tongue.ALL[code]["windows"]) in tongue.spoken(v[0].GetAttribute("Language"))       # a German Windows calls it "Zira - Englisch"
            except comtypes.COMError:           # one that does not say what it speaks
                return False
        known = sorted(filter(talks, every), key=rank)
        fits = [v for v in known if not ONLINE.search(v[1])]
        named = [v for v in (every if code == "en" else known) if self.name and self.name.lower() in v[1].lower()]
        self.code, self.able = code, code == "en"
        for v, title in named + fits:
            try:
                self.voice.Voice = v
                self.sound("a")
                self.title, self.able = title, True
                break
            except comtypes.COMError:           # listed, but its files are gone
                pass
        self.english = code == "en" and any(title == self.title for _, title in fits) or "english" in self.title.lower()
        return self.able

    def sound(self, text):
        out = self.new("SAPI.SpMemoryStream")
        out.Format.Type = 22                    # 22 kHz, 16 bit, one channel
        self.voice.AudioOutputStream = out
        self.voice.Speak(text, 16)              # as plain text: nothing in it is a command for the voice
        return np.frombuffer(bytes(bytearray(out.GetData())), "<i2"), 22050


class Kokoro(Reader):
    """The package kokoro-onnx, with kokoro-*.onnx and voices-*.bin in data/voices."""
    least = 25
    TONGUES = dict(a="en-us", b="en-gb", e="es", f="fr-fr", h="hi", i="it", j="ja", p="pt-br", z="cmn")

    def __init__(self, name="", speed=100):
        model, voices = (next(iter(sorted(VOICES.glob(x))), None) for x in ("kokoro-*.onnx", "voices-*.bin"))
        if not model or not voices:
            raise FileNotFoundError("Kokoro needs kokoro-v1.0.onnx and voices-v1.0.bin in data/voices")
        from kokoro_onnx import Kokoro as Made
        self.made, self.speed = Made(str(model), str(voices)), speed / 100
        have = self.made.get_voices()
        if name and name not in have:
            raise LookupError(f"Kokoro has no voice called {name}")
        self.name = name or ("af_heart" if "af_heart" in have else have[0])
        self.title, self.english = f"Kokoro, {self.name}", self.name[0] in "ab"
        self.language = self.TONGUES.get(self.name[0], "en")[:2].replace("cm", "zh")         # "cmn" is what the voice is told, "zh" what the rest of the program calls Chinese

    def pace(self, speed):
        self.speed = max(50, min(200, speed)) / 100         # it refuses anything else

    def sound(self, text):
        sound, rate = self.made.create(text, voice=self.name, speed=self.speed, lang=self.TONGUES.get(self.name[0], "en-us"))
        return (np.clip(sound, -1, 1) * 32767).astype(np.int16), rate


class Piper(Reader):
    """The package piper-tts, with a voice from its list in data/voices: NAME.onnx and NAME.onnx.json."""
    least = 12

    def __init__(self, name="", speed=100):
        have = [p for p in sorted(VOICES.glob("*.onnx")) if p.with_name(p.name + ".json").is_file()]
        at = next((p for p in have if name.lower() in p.stem.lower()), None)
        if not at:
            raise LookupError(f"Piper has no voice called {name}") if have else FileNotFoundError("Piper needs a voice in data/voices: NAME.onnx and NAME.onnx.json")
        try:
            from piper_tts import PiperVoice, SynthesisConfig
        except ImportError:                     # it was called that before 1.9
            from piper import PiperVoice, SynthesisConfig
        self.made, self.config = PiperVoice.load(str(at)), SynthesisConfig
        self.pace(speed)
        self.title, self.english = f"Piper, {at.stem}", at.stem.startswith("en")
        self.language = at.stem[:2]

    def pace(self, speed):
        self.how = self.config(length_scale=100 / speed) if speed != 100 else None

    def sound(self, text):
        got = list(self.made.synthesize(text, syn_config=self.how))
        return np.concatenate([np.frombuffer(c.audio_int16_bytes, "<i2") for c in got]), got[0].sample_rate


class Server(Reader):
    """A voice that a speech server has, see nearby.py. While the server fails, Windows' own voice talks. It belongs to the thread that made it, as that one does."""
    least = 12

    def __init__(self, want, tell=None, *, halt=None):
        self.says, self.name = nearby.Says(want, halt=halt), want.get("name", "")
        self.title, self.spare = f"{want.get('speaker') or want.get('model') or 'a voice'} on the speech server {self.says.host}", None
        self.watch = nearby.Watch(self.says.host, lambda: self.says.ask("Ready.", nearby.FIRST), tell)
    english = property(lambda self: tongue.code == "en")       # which languages it has nobody knows. He chose it, so it has his

    def windows(self):
        self.spare = self.spare or Engine(self.name, **({"speed": self.says.want["speed"]} if "speed" in self.says.want else {}))
        if isinstance(self.spare, Reader):
            self.spare.fit(self.says.want)
        return self.spare

    def fit(self, want):
        self.loud, self.says.want = want.get("loud", 100), want

    def speaks(self, code):
        return not self.watch.why or self.windows().speaks(code)

    def sound(self, text, *, halt=None):
        return self.says.ask(text, halt=halt)

    def wav(self, line, whole=False, *, halt=None):
        if not self.watch.why:
            try:
                return super().wav(line, whole, halt=halt)
            except Exception as e:
                if halt and halt.is_set():      # the line is still good. Do not say the cancelled sentence with Windows either
                    raise
                self.watch.fell(e)
        self.windows().speaks(tongue.code)
        return self.windows().wav(line, whole)

    def close(self):
        self.watch.end.set()
        self.says.close()


def choose(tell=lambda why: None, want=None, served=None):
    """The voice that the setup names, or the best one that is on this PC. want: another [voice] table than the one in force. served(text, bad): how a speech server is doing."""
    s = want or parts.now()["voice"]
    use, name, speed = s.get("engine", "auto"), s.get("name", ""), {"speed": s["speed"]} if "speed" in s else {}
    if use == "server":
        if s.get("use") == "local":
            return Server(s, served or (lambda text, bad: tell(text)))
        use = "auto"                            # he went back to the live voice: what this PC says beside it, see count.py, is not for the server any more
    for kind in (Kokoro, Piper):
        if use in ("auto", kind.__name__.lower()):
            try:
                return kind(name, **speed)
            except (FileNotFoundError, LookupError, ImportError) as e:
                if use != "auto" or isinstance(e, ImportError):       # its files are there, so somebody wanted it
                    tell(f"Windows' own voice talks, because {e}"[:300])
            except Exception as e:
                tell(f"Windows' own voice talks, because {kind.__name__} did not start: {e!r}"[:300])
    return Engine(name if use in ("auto", "windows") else "", **speed)


def make(on_event, push, want=None):
    """The voice that the setup asks for. want: another [voice] table than the one in force."""
    want = want or parts.now()["voice"]
    use = want["use"]
    if use == "chatgpt":
        from voice import Voice
        return Voice(on_event)
    return LocalVoice(on_event, push, want) if use == "local" else Silent()
