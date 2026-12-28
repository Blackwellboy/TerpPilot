"""Speech models that run somewhere else: on a server on this PC, or on another PC of his. Whatever answers the way OpenAI's /audio/transcriptions
and /audio/speech do can hear for TerpPilot (Hears) or talk for it (Says), each with a model of its own.

What he says, or what is to be said, goes to the address in the setup and nowhere else: no proxy, and nobody is asked where else to go.
A server can be asleep, restarted or out of reach at any moment. Then the speech on this PC takes over with that very sentence, until the server works again.
"""
import gc
import http.client
import json
import math
import os
import re
import select
import socket
import ssl
import struct
import threading
import time
from types import SimpleNamespace
from urllib.parse import urlsplit

import numpy as np

import parts

RATE = 16000                    # what the ears hear in
REACH, HERE = 3, .5             # seconds until there is a connection, to another PC and to this one: Windows takes two to say that nobody is at a port of its own
WAIT, COLD, FIRST = 10, 30, 90  # seconds until there is an answer: usually, the first time, and when nobody waits for it. Many servers only load the model then
SLOW = .6                       # seconds. One that takes longer is not asked again and again in the middle of a sentence
AGAIN = 20                      # after so many seconds a server that failed is looked at again
MOST = 40_000_000               # bytes. No sentence is that long, but the address may be that of a radio station
HEARS = re.compile(r"(?i)whisper|parakeet|canary|transcri|\basr\b|\bstt\b|moonshine|sensevoice|paraformer|voxtral")
SAYS = re.compile(r"(?i)tts|kokoro|piper|orpheus|chatterbox|\bbark\b|\bdia\b|\bcsm\b|text-to-speech|voice-?design|custom-?voice")


class Failed(RuntimeError):
    """What the server said instead of doing it. The text is for him."""


def name(address):
    """What a server is called where there is not much room."""
    u = urlsplit(address)
    return u.hostname + (f":{u.port}" if u.port else "")


# ---- the way there ------------------------------------------------------------
ENCRYPT = "Use https:// for a speech server on another PC. With http:// anyone on the way could read your key"
GROK = "https://api.grok.com/v1"


def speech_key(key, reply_to=""):
    """Start it now inherits the installer's environment, from before he set
    this variable. Read it for Grok replies without exporting it to other programs."""
    if not key:
        return ""
    token = os.environ.get(key, "")
    if key == "XAI_API_KEY" and reply_to in (GROK, GROK + "/"):
        return parts.as_meant(token) or parts.looked_up(key)
    return token


def problem(address, key, value=None):
    """A key is never sent in the clear beyond this PC, even on his home network."""
    if key:
        if not parts.web(address):
            return "Use a speech server address without a password, query or fragment"
        if urlsplit(address).scheme != "https" and not parts.at_home(dict(address=address)):
            return ENCRYPT
        if not re.fullmatch(r"[!-~]+", speech_key(key, address) if value is None else value):
            return f"Put the key in the Windows variable {key}, then start TerpPilot again"
    return ""


def returned(token, out):
    """Some services quote the key in a JSON error even on success. JSON can spell a character several ways."""
    if token.encode() in out:
        return True
    if b"\\" not in out:
        return False

    def contains(value):
        if isinstance(value, dict):
            return any(token in k or contains(v) for k, v in value.items())
        if isinstance(value, list):
            return any(map(contains, value))
        return isinstance(value, str) and token in value

    try:
        return contains(json.loads(out))
    except ValueError:                         # never used as a model name or transcript
        return False
    except RecursionError:
        raise Failed("its answer is too deeply nested") from None


class Line:
    """A connection that stays open: a new one for every sentence can cost more than the words themselves. The ears and the dictation may use it at the same moment."""

    def __init__(self, address, key="", *, halt=None):
        self.address, self.key, self.halt = address, key, halt
        u = urlsplit(address.rstrip("/"))
        self.host, self.port, self.path, self.safe = u.hostname, u.port or (443 if u.scheme == "https" else 80), u.path, u.scheme == "https"
        self.one, self.on, self.sock, self.at, self.shut = threading.Lock(), None, None, None, False

    def reach(self):
        """Where a name is gets looked up every time, for addresses move. Many names stand for several, "localhost" for two: the one that answered last comes first."""
        ways = list(dict.fromkeys(x[4][0] for x in socket.getaddrinfo(self.host, self.port, type=socket.SOCK_STREAM)))
        ways.sort(key=lambda at: at != self.at)
        for at in ways:
            here = at == "::1" or at.startswith("127.")
            if not here and parts.here(self.host):       # names as well as keys are allowed on this PC alone by default
                raise Failed("the address of this PC leads to another one")
            try:
                s = socket.create_connection((at, self.port), HERE if here else REACH)
                self.at = at
                return s
            except OSError as e:
                if at == ways[-1]:
                    raise ConnectionRefusedError() if here and isinstance(e, TimeoutError) else e

    def open(self):
        self.sock = s = self.reach()
        try:
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)         # or the sound waits for an answer to its headline
            on = http.client.HTTPSConnection(self.host, self.port) if self.safe else http.client.HTTPConnection(self.host, self.port)
            self.sock = on.sock = ssl.create_default_context().wrap_socket(s, server_hostname=self.host) if self.safe else s
            return on
        except BaseException:
            s.close()
            raise

    def ask(self, path, body=None, kind="application/json", wait=WAIT, *, halt=None):
        """Gives (status, what came back). A callable makes the body only when connected, including on a retry."""
        def stopped():
            return self.shut or self.halt and self.halt.is_set() or halt and halt.is_set()

        if stopped():
            raise OSError("closed")
        headers = {"Content-Type": kind} if body is not None else {}
        reply_to = self.address if body is not None and path == "/tts" else ""
        if why := problem(self.address, self.key, speech_key(self.key, reply_to)):
            raise Failed(why)
        until = time.monotonic() + wait
        while not self.one.acquire(timeout=min(.05, max(0, until - time.monotonic()))):
            if stopped():                       # another request owns the socket. Do not cut its connection
                raise OSError("closed")
            if time.monotonic() >= until:
                raise TimeoutError
        over = threading.Event()
        late = threading.Timer(wait, lambda: (over.set(), self.cut()))
        late.daemon = True
        late.start()
        try:
            while True:
                if stopped():
                    raise OSError("closed")
                if self.on and self.stale():
                    self.drop()
                kept = self.on
                try:
                    self.on = on = kept or self.open()
                    if stopped() or over.is_set():
                        raise OSError("closed")
                    data = body() if callable(body) else body
                    if self.key:
                        token = speech_key(self.key, reply_to)
                        if why := problem(self.address, self.key, token):
                            raise Failed(why)
                        headers["Authorization"] = "Bearer " + token
                    if stopped() or over.is_set():
                        raise OSError("closed")
                    on.sock.settimeout(wait)
                    on.request("GET" if body is None else "POST", self.path + path, data, headers)
                    r = on.getresponse()
                    out = r.read(MOST + 1)
                    if r.will_close or len(out) > MOST:
                        self.drop()
                    if len(out) > MOST:
                        raise Failed("it does not stop sending")
                    if r.length:                # read() with a number says nothing about what is missing
                        raise http.client.IncompleteRead(out, r.length)
                    if body is not None and r.status in (401, 403):
                        raise Failed("it did not accept the key in " + self.key if self.key else "it asks for a key. Put the variable's name in data/setup.toml")
                    if self.key and r.status != 200:   # some servers quote the key in their answer
                        return r.status, b""
                    if self.key and path != "/audio/speech" and returned(token, out):
                        raise Failed("it sent the key back in its answer")
                    return r.status, out
                except (OSError, http.client.HTTPException, ValueError) as e:       # the last one: a name that cannot be, or its socket was closed meanwhile
                    self.drop()
                    if over.is_set():
                        raise TimeoutError from e
                    if kept and not stopped() and not isinstance(e, TimeoutError):      # it had hung up since the last sentence, as most do after a while
                        continue
                    if isinstance(e, OSError):
                        raise
                    raise Failed("its answer was cut off" if isinstance(e, http.client.IncompleteRead) else "what is there is no web server")
        finally:
            late.cancel()
            self.one.release()

    def stale(self):
        """Did something come in while nobody asked? That is a goodbye, or an answer sent twice, and it would be read as the answer to the next sentence."""
        try:
            return bool(select.select([self.sock], [], [], 0)[0])
        except (OSError, ValueError, TypeError):        # it is closed already
            return True

    def drop(self):
        on, self.on = self.on, None
        if on:
            on.close()
        self.cut()

    def cut(self):
        """Whoever reads from it is told now. On Windows a shutdown() does not wake him up, and close() leaves it open as long as somebody reads."""
        try:
            socket.close(self.sock.detach())
        except (OSError, AttributeError):       # there is none, or it is closed already
            pass

    def close(self):
        """For good. Whoever still waits for an answer is told now, and not when his time is up."""
        self.shut = True
        if self.one.acquire(blocking=False):
            self.drop()
            return self.one.release()
        self.cut()


def told(out):
    """What a server says about a mistake, out of the many forms that has."""
    try:
        d = json.loads(out)
        for _ in range(3):
            d = next((d[k] for k in ("error", "detail", "message", "msg") if d.get(k)), "") if isinstance(d, dict) else d[0] if isinstance(d, list) and d else d
        text = d if isinstance(d, str) else ""
    except (ValueError, RecursionError):
        text = ""
    return " ".join(text.split())[:160]


def failed(status, out):
    return Failed(told(out) or ("it has no such place. Is that the whole address, with /v1?" if status == 404 else f"it answers with error {status}"))


# ---- what a server has ----------------------------------------------------------
def offers(address, key="", *, halt=None):
    """What a server says it has: dict(hears, says: its models for each; voices; ears, voice: whether it can do that, None if it does not say). Nobody has to list anything, so all of it may be empty.
    None if nothing answers there."""
    if halt and halt.is_set():
        return None
    try:
        way = Line(address, key, halt=halt)
    except ValueError:                          # a port that cannot be
        return None
    done = threading.Event()
    if halt:
        def stop():
            while not done.wait(.05):
                if halt.is_set():
                    return way.close()
        threading.Thread(target=stop, daemon=True).start()
    try:
        def read(path):
            status, out = way.ask(path, wait=4)
            try:
                return json.loads(out) if status == 200 else None
            except (ValueError, RecursionError):
                return None

        def look(path):
            got = read(path)
            got = next((got[k] for k in ("data", "voices", "models") if isinstance(got.get(k), list)), []) if isinstance(got, dict) else got
            return got if isinstance(got, list) else []

        def names(rows):
            each = (next((r[k] for k in ("id", "voice_id", "name", "voice") if isinstance(r.get(k), str)), "") if isinstance(r, dict) else r for r in rows)
            return list(dict.fromkeys(x for x in each if isinstance(x, str) and 0 < len(x) <= 200 and x.isprintable()))
        try:
            rows = look("/models")
        except Failed:                          # something is there, but it is no web server
            return None
        ids, voices = names(rows), []
        for r in rows:                          # some say with each model which voices it has
            more = r.get("voices") or r.get("speech") if isinstance(r, dict) else None
            more = more.get("voices") if isinstance(more, dict) else more
            voices += names(more) if isinstance(more, list) else []
        try:
            voices = names(look("/audio/voices")) or list(dict.fromkeys(voices))
        except (OSError, Failed):
            pass
        if not key and any(isinstance(r, dict) and r.get("owned_by") == "koboldcpp" for r in rows):         # this probe goes outside /v1, where the speech key does not belong
            way.path = way.path.removesuffix("/v1")
            try:
                has = read("/api/extra/version")
            except (OSError, Failed):
                has = None
            if isinstance(has, dict):
                if halt and halt.is_set():
                    return None
                return dict(hears=[], says=[], voices=voices if has.get("tts") else [], ears=bool(has.get("transcribe")), voice=bool(has.get("tts")))
    except OSError:
        return None
    finally:
        done.set()
        way.close()
    if halt and halt.is_set():
        return None
    hears, says = [m for m in ids if HEARS.search(m)], [m for m in ids if SAYS.search(m)]       # a server for everything lists its chat models as well
    return dict(hears=hears or [m for m in ids if m not in says], says=says or [m for m in ids if m not in hears], voices=voices, ears=True if hears else None, voice=True if says or voices else None)


# ---- while it fails ---------------------------------------------------------
def plainly(e):
    if isinstance(e, Failed):
        return str(e)[:160]
    for kind, text in ((TimeoutError, "it takes too long to answer"), (ConnectionRefusedError, "nothing is running at that address"), (socket.gaierror, "there is no PC with that name"),
                       (ssl.SSLCertVerificationError, "this PC does not trust its certificate"), (ssl.SSLError, "it does not speak https")):
        if isinstance(e, kind):
            return text
    return "it cannot be reached" if isinstance(e, OSError) else "nobody can make sense of its answer"


class Watch:
    """Whether the server works. After a failure nobody waits for it any more; it is looked at now and then, beside, until it does.
    look: asks it something small, and raises if that does not work. tell(text, bad): gets one sentence each time that changes; bad is the server that fails, or ""."""

    def __init__(self, host, look, tell=None):
        self.host, self.look, self.tell, self.why, self.one, self.end = host, look, tell or (lambda text, bad: None), "", threading.Lock(), threading.Event()

    def fell(self, e):
        with self.one:                          # two sentences can fail at the same moment
            first, self.why = not self.why, plainly(e)
            if first and not self.end.is_set():
                threading.Thread(target=self.wait, daemon=True).start()
        if first and not self.end.is_set():     # closed means nobody uses it any more
            self.say(f"Your speech server {self.host} does not work: {self.why}. This PC does it by itself meanwhile", self.host)

    def wait(self):
        while not self.end.wait(AGAIN):
            try:
                self.look()
            except Exception as e:
                self.why = plainly(e)
                continue
            if self.end.is_set():
                return
            self.why = ""
            return self.say(f"Your speech server {self.host} works again", "")

    def say(self, text, bad):
        try:
            self.tell(text, bad)
        except Exception:                       # that is no reason to hear or say nothing
            pass


# ---- hearing ----------------------------------------------------------------
TAG = re.compile(r"\s*[(\[（【]([^()\[\]（）【】]{1,60})[)\]）】]\s*([,.;:!?、。，]?)")
TAGS = re.compile(r"(?i)blank[_ ]audio|(?:background )?(?:music|silence|noise|sound|laughter|applause)|inaudible|no (?:speech|audio|sound)")
# Without one of these the rest says the opposite
NOT = re.compile(r"(?i)n['’]t\b|\b(?:not|no|never|nothing|except|without|unless|cancel|stop|wait|nicht|nie|niemals|kein\w*|ohne|pas|jamais|sans|sauf|nunca|nada|sin|não|nem|sem|non|mai|senza|niet|nooit|geen|zonder|inte|ikke|bez|не|нет|без)\b|ない|ません|不|别|別|没|안 |지 ?마|말고")
# In brackets as well, and yet his: "(415) 555", "(but not to Bob)", "(the live one)", "file(s)"
HIS = re.compile(r"(?i)\d|^\W*[a-z]{0,2}\W*$|(?:\S+\s+){4}\S|n['’]t\b|\b(?:not|no|never|only|just|except|without|unless|nicht|kein\w*|nur|ohne|pas|sans|sauf|seulement|nunca|sin|solo|sólo|não|sem|só|non|senza|mai)\b"
                 r"|^\s*(?:the|an?|my|your|his|her|our|their|this|that|these|those|for|from|to|in|on|at|of|with|by|and|or|but|if|when|as|is|it|i|we|you)\b")


def plain(text, sure=False):
    """The words without "(laughs)" or "[music]", which speech models write down for noises. sure: only those that nobody would say."""
    def tag(m):
        noise = TAGS.fullmatch(m[1].strip()) or not sure and not HIS.search(m[1]) and not NOT.search(m[1])
        return (m[2] or " ") if noise else m[0]
    out = TAG.sub(tag, text)
    return text if out == text else out.lstrip(" ,.;:!?、。，").rstrip()


def clip(sound):
    data = (np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes()
    return b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, RATE, 2 * RATE, 2, 16) + b"data" + struct.pack("<I", len(data)) + data


class Hears:
    """Stands where a WhisperModel stands. ears.take() asks it, so the calls and the dictation both do. spare: builds the model on this PC, once it is needed."""
    MARK = "TerpPilot-end-of-part"
    many = True                                 # languages. If it knows only one, it says so itself

    def __init__(self, want, spare=None, tell=None, *, halt=None):
        self.way, self.name, self.host = Line(want["address"], want.get("key"), halt=halt), want.get("model") or "whisper-1", name(want["address"])
        self.names = parts.at_home(want) or want.get("names_at") == want["address"]        # choosing a server for his voice alone did not offer it his screen
        self.sure = self.tongues = True         # it says how sure it is, and can be told the language. Until it turned that down twice
        self.less, self.took = 0, None          # how often in a row it did; how long the last answer took
        self.spare, self.mine, self.one = spare, None, threading.Lock()
        self.stays = self.lacks = False         # mine is needed beside the server, see own(); there is none on this PC
        self.watch = Watch(self.host, lambda: self.ask(np.zeros(RATE, np.float32), wait=FIRST), tell)
        self.model = self                       # the health check asks a WhisperModel for its .model.device

    @property
    def device(self):
        return "server" if not self.watch.why else self.mine.model.device if self.mine else "nowhere"

    @property
    def judge(self):
        """What mends a name with those on the screen belongs to the model on this PC. ears.read() goes without it while the server hears."""
        return (self.mine if self.watch.why else None).judge

    def close(self):
        self.watch.end.set()
        self.way.close()
        self.free()

    def free(self):
        """The model on this PC goes, and with it its memory on the graphics card. It and its judge hold each other, so somebody has to come for them."""
        had, self.mine = bool(self.mine), None
        if had:
            gc.collect()

    def send(self, sound, more, wait, likely=None):
        part = lambda field, value, about="": f'--{self.MARK}\r\nContent-Disposition: form-data; name="{field}"{about}\r\n\r\n'.encode() + value + b"\r\n"
        fields = b"".join(part(k, v.encode()) for k, v in dict(model=self.name, **more).items())
        audio = part("file", clip(sound), '; filename="said.wav"\r\nContent-Type: audio/wav') + f"--{self.MARK}--\r\n".encode()

        def body():
            more.pop("prompt", None)           # a connection may have closed while he spoke. Check the window again on the new one
            try:
                if self.names and likely and (names := likely.prompt()):
                    prompt = part("prompt", names.encode())
                    more["prompt"] = names
                    return fields + prompt + audio
            except Exception:                   # a window may have gone away
                pass
            return fields + audio
        return self.way.ask("/audio/transcriptions", body, f"multipart/form-data; boundary={self.MARK}", wait)

    @property
    def slow(self):
        return not self.watch.why and (self.took or 0) > SLOW

    def ask(self, sound, language="", wait=0, *, timed=False, likely=None):
        """The server's own answer: (the parts a WhisperModel would give, which language that was or ""). Raises what went wrong. timed: when each part was said matters more than its words."""
        wait, start = wait or (COLD if self.took is None else 6 + len(sound) / RATE), time.perf_counter()
        ways = [(s, t) for s in (True, False) for t in (True, False) if s <= self.sure and t <= (self.tongues and bool(language))]
        joined = lambda s: re.sub(r"\W", "", s.casefold())
        echo, refused = "", None
        while ways:
            sure, tongue = ways.pop(0)
            more = dict(response_format="verbose_json" if sure else "json")
            if tongue:
                more["language"] = language
            status, out = self.send(sound, more, wait, likely)
            prompt, likely = more.get("prompt"), None
            if prompt:                          # before dropping language or timing, try exactly the same sound without the names
                ways.insert(0, (sure, tongue))
                echo = joined(prompt)
                if status in (400, 422):
                    refused = sure, tongue
            if status in (429, 502, 503, 504):  # it is busy, and not hard to please
                raise failed(status, b"" if echo else out)       # its complaint can have the names in it
            try:
                got = json.loads(out) if status == 200 else None
            except (ValueError, RecursionError):
                got = None
            if isinstance(got, dict) and isinstance(got.get("text"), str):      # some say 200 to a mistake
                rows = got["segments"] if isinstance(got.get("segments"), list) else []
                rows = [r for r in rows if isinstance(r, dict) and isinstance(r.get("text"), str)]
                if not echo or echo not in joined(got["text"]) and echo not in joined(" ".join(r["text"] for r in rows)):
                    if not prompt and refused == (sure, tongue):
                        self.names = False      # the only difference was the prompt. A temporary server error never disables names
                    break
                if not prompt:                  # the retry still echoes the names. Never take those for an order
                    return [], ""
            if echo:
                out = b""
            if time.perf_counter() - start > wait:      # it takes its time to say no, and he waits for this very sentence
                raise failed(status, out)
        else:
            raise failed(status, out)
        self.took = time.perf_counter() - start
        self.less = self.less + 1 if (sure, tongue) != (self.sure, self.tongues and bool(language)) else 0
        if self.less > 1:                       # once can be bad luck
            self.sure, self.tongues, self.less = sure, tongue if language else self.tongues, 0
        for r in rows:
            if not isinstance(r.get("avg_logprob"), (int, float)) or math.isnan(r["avg_logprob"]):       # JSON from Python can say NaN, and nothing is less than that: it made an unsure sentence sure
                r["avg_logprob"] = None
        sure, parted, bare = [r["avg_logprob"] for r in rows if r["avg_logprob"] is not None], " ".join(r["text"] for r in rows), lambda text: set(re.findall(r"\w+", text.casefold()))
        if not got["text"].strip() and len(sure) < len(rows):       # all of it is nothing, and the parts are something: half of them would be worse than none
            rows = []
        elif not sure and got["text"].strip():  # no word on how sure it is
            rows = [dict(text=got["text"])]
        elif not timed and got["text"].strip() and got["text"].split() != parted.split() and not bare(got["text"]) < bare(parted):     # a part is missing, there twice or in the wrong place, or cut in the middle of a word. Only where the parts say more they count
            rows = [dict(rows[0], text=got["text"], avg_logprob=min(sure))]
        for r in rows:                          # a part that says nothing of it still counts, and is as sure as the weakest: without its "Do not", "Do not send" was "send"
            if r.get("avg_logprob") is None:
                r["avg_logprob"] = min(sure, default=0)
        if not re.search(r"\w", re.sub(r"\*[^*\d]{3,40}\*", " ", plain(" ".join(r["text"] for r in rows)))):       # whisper.cpp writes "[BLANK_AUDIO]", "(wind blowing)" or "*coughs*" when nobody talks
            rows = []
        import ears                             # it needs this file itself
        bare = lambda text: text if ears.agrees(" ".join(plain(r["text"], True) for r in rows)) else plain(text, True)          # "[Music] Yes" stays that: a yes is not made by taking something away
        rows = [r for r in rows if bare(r["text"]).strip() or not r["text"].strip()]
        number = lambda r, key: r[key] if isinstance(r.get(key), (int, float)) else 0
        # Some put every part on a line of its own. Dictated, that is a new line nobody asked for, and in some boxes the enter key
        found = [SimpleNamespace(text=re.sub(r"\s+", " ", bare(r["text"])), avg_logprob=r["avg_logprob"], tokens=[], **{k: number(r, k) for k in ("no_speech_prob", "compression_ratio", "start")}) for r in rows]
        return found, re.sub(r"^([a-z]{2,3})[-_].*", r"\1", got["language"].strip().casefold()) if isinstance(got.get("language"), str) else ""         # "de-DE" is "de"

    def write(self, sound, language, instead, **how):
        """The same, but somebody always answers. instead(model): how the one on this PC is asked."""
        if not self.watch.why:
            try:
                got = self.ask(sound, language, **how)
                if not self.stays or not self.mine:
                    self.free()                 # what stood in for it goes
                return got
            except Exception as e:
                self.watch.fell(e)
        mine = self.own()
        return instead(mine) if mine else ([], "")

    def own(self, stays=False):
        """The model on this PC, or None. stays: something listens all the time, and none of that goes to a server, so it is kept from now on."""
        with self.one:                          # it takes seconds to load, and only one is needed
            self.stays = self.stays or stays
            if self.mine is None:
                try:
                    self.mine, self.lacks = self.spare(), False
                except Exception:               # the server may come back
                    self.mine, self.lacks = False, True
                    self.watch.why and not self.watch.end.is_set() and self.watch.say(f"There is no speech model on this PC, so nobody hears you until {self.host} works again", "this PC")
            return self.mine or None

    def transcribe(self, sound, language=None, **how):
        """As a WhisperModel does it, for what this PC plays."""
        return self.write(sound, language or "", lambda mine: mine.transcribe(sound, language=language, **how), timed=True)


def shut(model):
    """Nobody hears with this one any more. A WhisperModel needs no goodbye."""
    if isinstance(model, Hears):
        model.close()


# ---- talking ----------------------------------------------------------------
def samples(data, keyed=False):
    """The sound of a WAV file: (16 bit samples, how many a second). A server that sends while it still talks cannot know how long it gets, and writes anything there."""
    if data[:4] not in (b"RIFF", b"RF64") or data[8:12] != b"WAVE":
        raise Failed((not keyed and told(data)) or ("it sent no sound" if not data else "it sent something else than a WAV file"))
    at, form = 12, None
    while at + 8 <= len(data):
        kind, size = data[at:at + 4], struct.unpack("<I", data[at + 4:at + 8])[0]
        inside = data[at + 8:] if kind == b"data" and size in (0, 0xFFFFFFFF) else data[at + 8:at + 8 + size]
        if kind == b"fmt " and len(inside) >= 16:
            code, wide, rate, _, _, bits = struct.unpack("<HHIIHH", inside[:16])
            form = (struct.unpack("<H", inside[24:26])[0] if code == 0xFFFE and len(inside) >= 26 else code, bits), wide, rate
        elif kind == b"data":
            if not form or not form[1] or not 4000 <= form[2] <= 192000:
                break
            kinds, wide, rate = form
            how = {(1, 16): ("<i2", 1), (1, 32): ("<i4", 65536), (3, 32): ("<f4", 0), (3, 64): ("<f8", 0)}.get(kinds)
            if not how:
                break
            step = kinds[1] // 8 * wide
            x = np.frombuffer(inside[:len(inside) // step * step], how[0])
            x = np.clip(np.nan_to_num(x.astype(np.float64)), -1, 1) * 32767 if not how[1] else x // how[1]
            x = (x.reshape(-1, wide).mean(axis=1) if wide > 1 else x).astype(np.int16)
            if not len(x) or not np.any(np.abs(x.astype(np.int32)) > 150):      # the same as in speech.Reader
                raise Failed("it sent only silence")
            return x, rate
        at += 8 + size + size % 2
    raise Failed("it sent a kind of WAV file that is not known here")


def grok_samples(out):
    """Decode the native /tts MP3 response with Whisper's audio dependency."""
    import io
    if len(out) > 6_000_000 or not (out.startswith(b"ID3") or (len(out) > 1 and out[0] == 255 and out[1] & 224 == 224)):
        raise Failed("Grok did not send MP3 audio")
    try:
        import av
        frames, count = [], 0
        with av.open(io.BytesIO(out), format="mp3") as audio:
            convert = av.AudioResampler(format="s16", layout="mono", rate=24000)
            for frame in audio.decode(audio=0):
                for block in convert.resample(frame):
                    count += block.samples
                    if count > 24000 * 180:
                        raise Failed("Grok sent too much audio")
                    frames.append(block.to_ndarray().reshape(-1))
            frames.extend(block.to_ndarray().reshape(-1) for block in convert.resample(None))
        samples = np.concatenate(frames)
    except (ImportError, ValueError, OSError, RuntimeError, IndexError):
        raise Failed("Grok audio could not be decoded") from None
    if not np.any(np.abs(samples.astype(np.int32)) > 150):
        raise Failed("it sent only silence")
    return samples, 24000


class Says:
    """Asks a server for the sound of one sentence."""

    def __init__(self, want, *, halt=None):
        self.way, self.want, self.host, self.wait = Line(want["address"], want.get("key"), halt=halt), want, name(want["address"]), COLD

    def close(self):
        self.way.close()

    def ask(self, text, wait=0, *, halt=None):
        w = self.want
        if w["address"].rstrip("/") == GROK:
            if not self.way.key:
                raise Failed("Grok spoken replies need an API key")
            data = json.dumps(dict(text=text, voice_id=w.get("speaker") or "eve", language="auto")).encode()
            status, out = self.way.ask("/tts", data, wait=wait or self.wait, halt=halt)
            if status != 200:
                raise failed(status, out)
            got, self.wait = grok_samples(out), WAIT
            return got
        body = dict(model=w.get("model") or "tts-1", input=text, response_format="wav", **(dict(voice=w["speaker"]) if w.get("speaker") else {}), **(dict(speed=w["speed"] / 100) if w.get("speed", 100) != 100 else {}))
        status, out = self.way.ask("/audio/speech", json.dumps(body).encode(), wait=wait or self.wait, halt=halt)
        if status != 200:
            raise failed(status, out)
        got, self.wait = samples(out, keyed=bool(self.way.key)), WAIT
        return got

