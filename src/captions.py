"""Small white captions for whatever this PC plays: a video, a stream, a call. In the language that is spoken, or in English.

The sound is what listen.py hears of the other programs, never the microphone and never TerpPilot's own voice, and only while its switch is on.
It is turned into words on this PC. What was said stays in memory for ten minutes after the end, or until he asks to forget; only "save these captions" writes it to a file.

A word is shown once two looks at the sound, half a second apart, agree on it, and is then never changed or taken back.
"""
import collections
import ctypes
import itertools
import json
import re
import threading
import time
import unicodedata
from ctypes import wintypes as w
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np

import ears
import habits
import monitors
import native
import parts
import pc
import words
from listen import SILENT
from native import u
from pc import Trouble

RATE, FRAME = ears.RATE, ears.FRAME
STEP = .5                           # seconds of new sound between two looks
PAUSE = .4                          # quiet for so long: that sentence is over, and all of it is shown
LONGEST = 10                        # seconds: somebody who never pauses is cut at the softest moment before that
CONTEXT = 25                        # seconds of sound the translation has in front of it, the new sentence included. The model hears 30 at once
BEFORE = .4                         # kept from before the first sound of a voice, so that no first letter is missing
YIELD = 4.0                         # his own request goes first for so long; after that a look comes in between
SILENCE = 180                       # seconds without any sound: the video is over
LATE = 6                            # seconds: what is older when the model is ready is left out
WIDE, ALONE = 42, 64                # letters in a line: of two lines, and where each language has only one
READ = 30                           # letters a second: nobody has to read faster, however much comes at once
NAMES = dict(es="Spanish", fr="French", de="German", it="Italian", pt="Portuguese", nl="Dutch", pl="Polish", ru="Russian", uk="Ukrainian", ja="Japanese", ko="Korean", zh="Chinese", ar="Arabic", hi="Hindi", tr="Turkish", sv="Swedish", en="English")
CODES = {name.casefold(): code for code, name in NAMES.items()}
# What the model writes down where nobody speaks: it learned from subtitles, and these stand at the end of many
EMPTY = re.compile(r"(?i)\W*(?:thank(?:s| you)(?: (?:so|very) much)?(?: for (?:watching|listening))?|(?:please )?subscribe\b.*|subtitles by.*|untertitel\b.*|sous-titres?\b.*|subt[ií]tulos\b.*|sottotitoli\b.*|.*amara\.org.*|you|bye)?\W*")


# ---- from sound to words that stay ------------------------------------------
def key(word):
    return re.sub(r"\W", "", word).casefold()


def split(text):
    """The words of a text. Chinese and Japanese have no spaces: there every sign is one, with what stands right behind it."""
    return re.findall(r"[\u3040-\u30ff\u3400-\u9fff][^\w\s]*|(?:(?![\u3040-\u30ff\u3400-\u9fff])\S)+", text)


def join(a, b):
    return a + ("" if not a or re.match(r"[\u3040-\u30ff\u3400-\u9fff]", b) or re.search(r"[\u3040-\u30ff\u3400-\u9fff\u3001\u3002]$", a) else " ") + b


def left(shown, words):
    """What is new in this reading, behind the words that are out already. It may have changed its mind about some of those; they stay as they are."""
    a, b = [key(x) for x in shown], [key(x) for x in words]
    if a == b[:len(a)]:
        return words[len(a):]
    same = [m for m in SequenceMatcher(None, a, b, False).get_matching_blocks() if m.size]
    if not same:
        return words[len(shown):]
    m = same[-1]
    return words[m.b + m.size + len(a) - m.a - m.size:]


class Stream:
    """One voice in one language. read(sound, before) gives the text of a piece of sound; before: what was said at its beginning, if that is known.
    As it is spoken, words come out one by one. In another language (whole) they come a sentence at a time, because half a sentence cannot be translated;
    what was said before goes along, because one sentence by itself is often taken wrong."""

    def __init__(self, read, talks, whole=False):
        self.read, self.talks, self.whole = read, talks, whole
        self.rest, self.sound, self.front = np.zeros(0, np.float32), [], collections.deque(maxlen=round(BEFORE * RATE / FRAME))
        self.quiet, self.new, self.cost, self.peak = 0.0, 0.0, 0.0, 0.0         # seconds since the last voice, since the last look, and how long that look took
        self.shown, self.last, self.past = [], [], collections.deque()      # past: (sound, words) of the sentences before

    def feed(self, x):
        self.rest = np.concatenate((self.rest, x))
        while len(self.rest) >= FRAME:
            frame, self.rest = self.rest[:FRAME], self.rest[FRAME:]
            top, long = float(np.abs(frame).max()), FRAME / RATE
            self.peak = max(top, .998 * self.peak)
            voice = self.talks(frame * (.3 / self.peak) if SILENT < self.peak < .1 else frame) > .4     # a video that is turned down is understood as well
            if self.sound:
                self.sound.append(frame)
                self.quiet, self.new = 0.0 if voice else self.quiet + long, self.new + long
            else:
                self.front.append(frame)
                if voice:
                    self.sound, self.quiet, self.new = list(self.front), 0.0, 0.0
                    self.front.clear()

    def long(self):
        return sum(map(len, self.sound)) / RATE

    def due(self):
        return bool(self.sound) and (self.quiet >= PAUSE or self.new >= (LONGEST if self.whole else max(STEP, 2 * self.cost)))

    def look(self, over=False):
        """The words that are certain now. over: nothing more is coming."""
        sound, self.new, began = np.concatenate(self.sound), 0.0, time.perf_counter()
        over, cut = over or self.quiet >= PAUSE, len(sound)
        if not over and cut > LONGEST * RATE:
            n = 3 * RATE // FRAME
            level = np.convolve((sound[cut - n * FRAME:].reshape(n, FRAME) ** 2).mean(1), np.ones(4), "valid")
            cut += (int(level.argmin()) + 2 - n) * FRAME
        if self.whole:
            new = self.sentence(sound[:cut])
        else:
            new = left(self.shown, split(self.read(sound[:cut], "")))
        self.cost = time.perf_counter() - began
        if over or cut < len(sound):
            self.sound, self.shown, self.last = [] if over else [sound[cut:]], [], []
            return new
        if self.whole:
            return []
        n = next((i for i, (a, b) in enumerate(zip(new, self.last)) if key(a) != key(b)), min(len(new), len(self.last)))
        self.shown, self.last = self.shown + new[:n], new[n:]
        return new[:n]

    def sentence(self, sound):
        while self.past and sum(len(x) for x, _ in self.past) + len(sound) > CONTEXT * RATE:
            self.past.popleft()
        before = [x for _, some in self.past for x in some]
        words = split(self.read(np.concatenate([x for x, _ in self.past] + [sound]), " ".join(before)))
        new = words[len(before):] if words[:len(before)] == before else []
        if self.past and (not new or new == self.past[-1][1]):          # it went round in circles: once more, without what was before
            self.past.clear()
            new = split(self.read(sound, ""))
        if new:
            self.past.append((sound, new))
        return new


# ---- from words to two quiet lines ------------------------------------------
def room(text):
    """How much of a line that takes: a Chinese sign is as wide as two letters."""
    return sum(1 + (unicodedata.east_asian_width(x) in "WF") for x in text)


class Board:
    """The lines that are showing. A word is only ever added at the end; when the lower line is full, it moves up and a new one begins."""

    def __init__(self, rows=2, wide=WIDE):
        self.rows, self.wide = rows, wide
        self.lines, self.queue, self.since, self.fed = [], collections.deque(), 0.0, 0.0       # since: when the line on top got its place
        self.kept = []                      # [when it was said, words]: all lines since the beginning, for a file

    def put(self, words, now, said):
        self.queue.extend((x, said) for x in words)
        self.fed = now if words else self.fed

    def tick(self, now):
        """Brings the lines up to date. Gives whether anything changed."""
        changed = len(self.lines) > self.rows
        if changed:                          # "show both languages" leaves one line for each
            del self.lines[:-self.rows]
        while self.queue:
            word, said = self.queue[0]
            line = join(self.lines[-1], word) if self.lines else ""
            if self.lines and room(line) <= self.wide:
                if len(self.lines) == 1:          # only the old words could have been read by now
                    self.since = max(self.since, now - room(self.lines[0]) / READ)
                self.lines[-1] = self.kept[-1][1] = line
            else:
                if len(self.lines) == self.rows:
                    if now - self.since < room(self.lines[0]) / READ:
                        break               # nobody has read that one yet
                    self.lines.pop(0)
                    self.since = now
                elif not self.lines:
                    self.since = now
                self.lines.append(word)
                self.kept.append([max(said, self.kept[-1][0] if self.kept else 0), word])
            self.queue.popleft()
            self.fed = changed = now
        if self.lines and not self.queue and now - self.fed > 1.5 + sum(map(room, self.lines)) / 18:
            self.lines, changed = [], now
        return bool(changed)


def srt(rows):
    """The lines as a subtitle file. rows: [seconds, words], in their order."""
    at = lambda s: f"{int(s // 3600):02}:{int(s // 60 % 60):02}:{int(s % 60):02},{int(s * 1000 % 1000):03}"
    need, out, placed = lambda text: max(1.5, room(text) / 12), [], []
    said = [(start, [text for _, text in some]) for start, some in itertools.groupby(rows, key=lambda row: row[0])]
    for (start, some), (after, _) in zip(said, said[1:] + [(float("inf"), [])]):        # a translated sentence comes all at once, so its lines have one time. They share what there is until the next one, or all but the last would flash by together
        share = min(1, (after - start) / sum(map(need, some)))
        for text in some:
            placed.append((start, text))
            start += share * need(text)
    rows = placed
    for i, (start, text) in enumerate(rows):
        end = start + need(text)
        if i + 1 < len(rows):
            end = max(start + .3, min(end, rows[i + 1][0]))
        out.append(f"{i + 1}\n{at(start)} --> {at(end)}\n{text}\n")
    return "\n".join(out)


# ---- what he may call it ------------------------------------------------------
CAPS = r"(?:live )?(?:captions?|subtitles?)"
THING = r"(?:video|stream|live ?stream|call|movie|film|show|series|episode|meeting|lecture|podcast|talk|match|interview|channel)"
WHAT = rf"(?:(?:(?:this|that|the|my) )(?:\w+ )?{THING}|this|that|it|(?:whatever|what)(?:'s| is)? (?:playing|on)|everything)"
LIVE = r"(?: (?:live|now|please|for me|while (?:it|he|she|they) (?:plays?|talks?|speaks?|runs?|goes)|while (?:it's|it is|they're|he's|she's) (?:playing|running|talking|speaking|live|on)|as (?:it|he|she|they) (?:plays?|talks?|speaks?|goes?)))"
LANG = "|".join(CODES)
INTO = rf"(?: (?:in|into|to) (?P<to>{LANG}))"
FROM = rf"(?: from (?:the )?(?P<of>{LANG}))"
START = re.compile(rf"(?:(?:put|turn|switch|show|start|add|give|get|display|open)(?: me| us)?(?: on)?(?: some| the)? )?{CAPS}(?: (?:on|up|for|of|to|over|under|with|during)(?= |$))*(?: {WHAT})?{INTO}?{FROM}?{INTO.replace('to>', 'to2>')}?{LIVE}*")
CAPTION = re.compile(rf"(?:live )?(?:caption|subtitle) {WHAT}{INTO}?{LIVE}*")
TRANSLATE = re.compile(rf"translate {WHAT}{FROM}?{INTO}?{FROM.replace('of>', 'of2>')}?{LIVE}*")
SURE = re.compile(r"\b(?:video|(?:live ?)?stream|movie|film|live|while|playing)\b")          # "translate this" alone is about the page
OFF = re.compile(rf"(?:stop|turn off|switch off|hide|end|remove|close|kill|take off|get rid of|no more|no)(?: (?:the|these|those|my|all))?(?: {CAPS})(?: off)?|(?:turn |switch |take )?(?:the )?{CAPS} off|stop (?:captioning|subtitling|translating)(?: {WHAT})?")
THEM = rf"(?:(?:the |these |those |my )?{CAPS}|them|it|the (?:text|words|letters))"
LESS = r"(?:(?:just )?(?:a (?:little|bit|little bit|tad) )|much |even )?"
SIZE = re.compile(rf"(?:make {THEM} )?{LESS}(?P<how>bigger|larger|smaller)(?: {CAPS})?|{CAPS} {LESS}(?P<how2>bigger|larger|smaller)")
MOVE = re.compile(rf"(?:(?:move|put|push|bring|make) )?(?:{THEM} )?{LESS}(?P<how>higher|up|lower|down)(?: {LESS.strip()}| a (?:little|bit))?|(?:move|put) {THEM} (?:at|to) the (?P<how2>top|bottom)")
BOTH = re.compile(r"(?!both$|original$)(?:(?:and )?(?:show|keep|give|add|with|put)(?: me)?(?: also)? )?(?:the )?(?:original|both)(?: (?:one|text|words|language|languages))?(?: (?:as well|too|also))*")        # "both" alone answers a question
SINGLE = re.compile(r"(?:hide|without|remove|drop|no|not) (?:the )?original(?: (?:one|text|words|language))?(?: any ?more)?|(?:show )?(?:me )?(?:only|just) (?:the )?(?:translation|english)")
SAVE = re.compile(rf"(?:save|keep|export) (?:the |these |those |my )?{CAPS}(?: (?:as|to|in) (?:a |an )?(?:file|srt(?: file)?|subtitle file|my downloads|downloads))?")
WHERE = re.compile(rf"\b(?:on(?:to)?|to) ({monitors.NAME})")
VIDEO = r"\.(?:mp4|mkv|mov|webm|avi)"
SITES = re.compile(rf"(?i)\b(?:youtube|twitch|netflix|prime video|disney\+?|vimeo|crunchyroll|hulu|vlc|hbo|plex|jellyfin|dailymotion|bilibili|tiktok)\b|{VIDEO}\b")
CALLS = re.compile(r"(?i)\b(?:zoom|teams|meet|discord)\b")          # these are open all day, so they only count where he is
SERVICES = ("youtube.com", "youtube-nocookie.com", "youtu.be", "twitch.tv", "netflix.com", "primevideo.com", "disneyplus.com",
            "vimeo.com", "crunchyroll.com", "hulu.com", "hbo.com", "hbomax.com", "max.com", "plex.tv", "jellyfin.org",
            "dailymotion.com", "dai.ly", "bilibili.com", "tiktok.com")
MEETINGS = ("zoom.us", "zoom.com", "zoomgov.com", "teams.microsoft.com", "teams.live.com", "teams.cloud.microsoft",
            "meet.google.com", "discord.com", "discord.gg")
ADDRESS = re.compile(r"(?i)\b(?:https?|file)://\S+")


def media_window(title, url="", calls=False):
    """Use the title as words and an address as an address, even when a browser puts it in the title."""
    if not url and (address := ADDRESS.match(title)):
        url = address.group()
    title = ADDRESS.sub("", title)
    if SITES.search(title) or calls and CALLS.search(title):
        return True
    if not url:
        return False
    try:
        page = urlsplit(url)
        host = (page.hostname or "").removesuffix(".")
        if page.username is not None or re.search(r"[\\\s]", page.netloc) or page.port == 0:
            return False
    except ValueError:
        return False
    video = bool(re.search(VIDEO + "$", page.path, re.I))
    if page.scheme == "file":
        return video
    if page.scheme not in ("http", "https") or not all(host.split(".")):
        return False
    sites = SERVICES + MEETINGS if calls else SERVICES
    return video or any(host == site or host.endswith("." + site) for site in sites)


class Captions:
    DO, PAGE = {"captions"}, ("draw ready", "captions shown")        # from ui/overlay.html: it has just begun, and the first words stand there
    PROMPT = '{"do":"captions","act":"on","to":"en"}  live text of what plays; or off, bigger, higher, both, save'

    def __init__(self, host):
        self.host, self.turn, self.on, self.asked = host, 0, False, 0.0         # asked: when he last said something about them
        self.shut, self.lock = threading.Event(), threading.RLock()
        self.to, self.of, self.both, self.hears = None, None, False, None       # to: "en" when it is translated. of: the language he named. hears: the one that is spoken
        self.odd = None                         # the last language suggested by the model
        self.own, self.scout, self.streams, self.boards = None, None, {}, {}    # own: a speech model that his ears do not have
        self.after = None                       # sound already in the ring when these captions began
        self.window, self.screen, self.drawn, self.began = None, 0, None, 0.0
        self.put, self.seen = 0.0, False        # when the first words went to the screen, and whether the window there has them
        self.file = Path(host.data) / "captions.json"
        try:
            kept = json.loads(self.file.read_text("utf-8"))
            self.size, self.up = min(3.0, max(.6, float(kept["size"]))), min(.8, max(0.0, float(kept["up"])))
        except (OSError, ValueError, KeyError, TypeError):
            self.size, self.up = 1.0, 0.0

    # ---- his words ----------------------------------------------------------
    def quick(self, text, window):
        step = self.meant(text, window) if len(text) < 120 else None
        return step and dict(step, do="captions")

    def meant(self, text, window):
        if where := WHERE.search(text):
            whole = " ".join((text[:where.start()] + text[where.end():]).split())
            step = self.meant(whole, window)
            return step and step["act"] in ("on", "place") and dict(step, screen=where[1]) or None
        lately = self.on and time.monotonic() - self.asked < 60
        if self.on:
            if OFF.fullmatch(text) or words.is_stop(text) and not self.host.busy():
                return dict(act="off")
        if m := SIZE.fullmatch(text):
            if self.on and (lately or "caption" in text or "sub" in text):
                return dict(act="smaller" if "smaller" in (m["how"], m["how2"]) else "bigger")
        if m := MOVE.fullmatch(text):
            named = re.search(rf"\b{THEM}\b", text)       # "down" alone is about the page
            if self.on and (lately and (named or m["how"] in ("higher", "lower")) or "caption" in text or "sub" in text):
                return dict(act=m["how2"] or ("higher" if m["how"] in ("higher", "up") else "lower"))
        if SAVE.fullmatch(text) and (self.on or any(b.kept for b in self.boards.values())):
            return dict(act="save")
        if self.on and self.to and SINGLE.fullmatch(text):
            return dict(act="single")
        if self.on and BOTH.fullmatch(text) and (lately or "language" in text or self.to and not self.both and "original" in text):
            return dict(act="both")
        if self.on and re.fullmatch(rf"(?:move|put) {THEM}", text):         # on the left screen
            return dict(act="place")
        m = START.fullmatch(text) or CAPTION.fullmatch(text) or TRANSLATE.fullmatch(text)
        if not m or re.fullmatch(CAPS, text):   # the word alone may be all that is left of "no captions"
            return None
        said = {k: CODES[v] for k, v in m.groupdict().items() if v}
        to, of = said.get("to") or said.get("to2"), said.get("of") or said.get("of2")
        if not of and (which := re.search(rf"\b({LANG}) {THING}\b", text)):      # "this Spanish stream"
            of = CODES[which[1]]
        if m.re is TRANSLATE:
            if not (lately or SURE.search(text) or re.search(rf"\b{THING}\b", text) and self.playing(window)):
                return None                     # "translate this" is about the page
            to = to or "en"
        elif not (self.on or re.search(r"\b(?:live|while)\b", text)):
            if re.match(r"(?:put|add|give)\b", text):
                cuts = self.host.addons.get("media")
                if not self.playing(window) or not self.shows(window) and cuts and cuts.quick(text, window):
                    return None                 # that is about a recording, or a file, whatever music plays meanwhile
            elif not said and not re.search(WHAT + "$", text) and not (self.listen and self.listen.on()):
                return None                     # "turn on the captions", and these are not to be had: the brain knows the button of the site
        return dict(act="on", **{k: v for k, v in (("to", to), ("from", of)) if v}, **({} if said.get("to") or said.get("to2") else dict(more=True)))        # more: "into English" may follow

    def shows(self, window):
        """Is this the window of a video or a call?"""
        return window is not None and media_window(window.title, getattr(window, "url", ""), calls=True)

    def playing(self, window):
        ring = self.listen and self.listen.ring
        return time.perf_counter() - self.host.s.speakers.sounding < 6 or ring and time.monotonic() - ring.loud < 6 or self.shows(window)

    def serve(self, step, window):
        act, self.asked = str(step.get("act") or "on").casefold(), time.monotonic()
        if act == "off":
            return self.off()
        if act == "save":
            return self.save()
        if act not in ("on", "both") and not self.on:
            raise Trouble("there are no captions on the screen")
        if act in ("bigger", "smaller", "higher", "lower", "top", "bottom"):
            self.size = min(3.0, max(.6, self.size * dict(bigger=1.25, smaller=.8).get(act, 1)))
            self.up = dict(top=.8, bottom=0.0).get(act, min(.8, max(0.0, self.up + dict(higher=.07, lower=-.07).get(act, 0))))
            pc.keep(self.file, json.dumps(dict(size=round(self.size, 2), up=round(self.up, 2))))
            return
        if act == "single":
            self.both = False
            return
        if act not in ("on", "both", "place"):
            raise Trouble("captions can be on, off, bigger, smaller, higher, lower, both or save")
        to, of = (CODES.get(str(step.get(k) or "").casefold(), str(step.get(k) or "").casefold()[:2]) or None for k in ("to", "from"))
        said = f"{getattr(self.host, 'order', '') or ''} {getattr(self.host, 'asked', '') or ''}".casefold()
        if to and to != "en" and ((of or to) != to or "translat" in said):          # "captions in German" may just say what is spoken
            raise Trouble("on this PC I can only translate into English")
        if step.get("screen"):
            self.window, self.screen = None, self.named(str(step["screen"]))
        elif not self.on or act == "on" and not (to or of):
            self.window = self.film(window)
        if act == "place":
            return
        with self.lock:
            fresh, to = not self.on, "en" if act == "both" else to
            if fresh:
                self.can()
                self.forget()
                self.both, self.streams = False, {}
            self.to, self.both = "en" if to == "en" else None, act == "both" or self.both and to == "en"
            if fresh or of or to and to != "en":
                self.of = of or (to if to != "en" else None)            # "captions in Spanish": that is what is spoken
            if fresh:
                self.hears = self.of           # rebuilding the stream at the first pause would lose that pause
                self.put, self.seen = 0.0, False
                self.turn, self.on = self.turn + 1, True
                threading.Thread(target=self.run, args=(self.turn,), daemon=True).start()

    def film(self, window):
        """The window with the video: the one in front, or one whose title says what it is: he may be at work on one screen and watch on another."""
        if not self.shows(window):
            if found := next((h for h, _, title in native.titles() if media_window(title)), None):
                return found
        return window and window.at["window_id"]

    def can(self):
        """What has to be there before anything can be written down. The switch is his: it is never put on from here."""
        if not self.listen:
            raise Trouble("the part of me that hears what the PC plays is switched off in the settings")
        if parts.now()["ears"]["use"] == "off":
            raise Trouble("my own ears are switched off in the settings, and they write the captions")
        if not self.listen.on():
            self.host.shell("open-panel", page="settings")
            raise Trouble('I may not hear what this PC plays yet. Switch on "Hear what the PC plays" in the settings, which are open now, and ask again. The sound stays on this PC')

    def named(self, name):
        all_ = self.host.screens()
        boxes = [(s["x"], s["y"], s["x"] + s["w"], s["y"] + s["h"]) for s in all_]
        try:
            return monitors.which(boxes, 0, min(self.screen, len(all_) - 1), name)
        except ValueError as e:
            raise Trouble(str(e))

    def told(self, step):
        act = step.get("act") or "on"
        return dict(off="Captions off", save="Saved the captions in Downloads", single="Only the translation", both="Both languages", place="Moved the captions").get(act) or \
            ("Captions on" + ", in English" * bool(self.to) if act == "on" else f"Captions: {act}")

    def around(self):
        return "Live captions" + ", put into English," * bool(self.to) + " are on the screen." if self.on else ""

    def clicked(self, d):
        """Word from a drawing window."""
        self.seen = self.seen or d["t"] == "captions shown"
        if d["t"] == "draw ready":              # it was opened again and knows nothing of them
            self.drawn = None

    def off(self):
        with self.lock:
            self.on = False
            if self.listen:
                self.listen.also = False       # a model may still be busy with the last sentence
            self.paint([])

    stop = off

    def close(self):
        self.shut.set()
        self.off()

    def forget(self):
        """What was said is gone. Captions that are on go on."""
        with self.lock:
            # A stream holds the unfinished sentence, the lead-in and the recognizer's
            # last guess as well as the translation history. Start with fresh streams.
            ring = getattr(self.listen, "ring", None)
            self.after = None
            if ring is not None:
                with ring.lock:
                    self.after = ring.n
            self.streams, self.boards, self.began = {}, {}, time.monotonic()
            self.hears, self.odd = self.of, None
            self.paint([])
            self.put, self.seen = 0.0, False

    def save(self):
        """Asks, and never writes over a file that is there."""
        with self.lock:
            boards, both = self.boards, self.both
            spoken, english = ([tuple(row) for row in boards[name].kept] if name in boards else [] for name in ("spoken", "english"))
        if not spoken and not english:
            raise Trouble("there are no captions to save")
        files = [("", spoken), (" in English", english)] if both and spoken and english else [("", sorted(spoken + english, key=lambda row: row[0]))]
        folder, name = habits.Habits.downloads(), time.strftime("Captions %Y-%m-%d %H.%M")
        if not self.host.approve("Save the captions in Downloads", " and ".join(f"{name}{more}.srt" for more, _ in files)):
            raise Trouble("the captions were not saved")
        ready = [(more, srt(rows)) for more, rows in files]
        with self.lock:                         # no lock while waiting for his answer
            if boards is not self.boards:
                raise Trouble("those captions are gone, so nothing was saved")
            for more, text in ready:
                path, n = folder / f"{name}{more}.srt", 2
                while path.exists():
                    path, n = folder / f"{name}{more} ({n}).srt", n + 1
                pc.keep(path, text)
                if path.read_text("utf-8") != text:
                    raise Trouble(f"{path.name} was not written as it should be")

    # ---- the models -----------------------------------------------------------
    listen = property(lambda self: self.host.addons.get("listen"))

    def here(self):
        """The model his ears lend, and the one he wants, both on this PC. Captions listen all the time, and none of that goes to his speech server."""
        want = parts.now()["ears"]
        return ears.own(self.host.s.ears.model), dict(want, use="auto") if want["use"] == "server" else want

    def require_current(self, boards):
        """Stop ends a reading immediately. Restart and Forget each create new boards."""
        if not self.on or boards is not self.boards:
            raise Trouble("that caption reading has ended")

    def model(self, english, boards=None):
        """The one that writes this down. His own ears lend theirs where it can do that, so nothing has to be loaded."""
        if boards is None:
            boards = self.boards
        lent, want = self.here()
        self.require_current(boards)
        if lent and (self.hears == "en" or getattr(lent, "many", False) and not (english and "turbo" in (ears.many(want["use"], want["device"]) or ""))):
            return lent
        if self.hears == "en":
            raise Trouble("my ears are still starting up" if not self.host.s.ears.failed else "my ears did not start")
        if not self.own or english and self.own.many != "translate":
            kind = "translate" if english or self.to else True
            if not ears.many(want["use"], want["device"], kind == "translate"):
                raise Trouble(f"the speech model that can translate is not on this PC. For captions in {NAMES.get(self.hears, 'that language')}, ask without the translation" if kind == "translate" else
                              f"this is in {NAMES.get(self.hears, 'another language')}, and the speech model for other languages is not on this PC")
            self.require_current(boards)
            def loading():
                with self.lock:
                    if self.on and boards is self.boards:
                        self.paint([["Captions in a moment", 1]])
            soon = threading.Timer(1, loading)
            soon.start()
            try:
                loaded = ears.load(want["use"], want["device"], kind)
                with self.lock:
                    self.require_current(boards)
                    self.own = loaded
            finally:
                soon.cancel()
        return self.own

    def first(self):
        """What he says to TerpPilot goes first, and so does a brain that runs on the same graphics card."""
        s, until, local = self.host.s, time.monotonic() + YIELD, parts.now()["brain"]["use"] == "local"
        while (s.ears.talking or s.active and local) and time.monotonic() < until and self.on:
            time.sleep(.02)

    def check_listening(self):
        if not self.listen.on():
            raise Trouble("hearing what the PC plays was switched off")

    def reader(self, english):
        boards = self.boards
        def read(sound, before):
            self.first()
            self.check_listening()              # the user's own request may have taken several seconds
            self.require_current(boards)
            model, top = self.model(english, boards), max(1e-6, float(np.abs(sound).max()))
            self.check_listening()              # loading the local model can take even longer
            self.require_current(boards)
            got, _ = model.transcribe(sound * (.7 / top), language=self.hears, task="translate" if english else "transcribe", beam_size=1, condition_on_previous_text=False,
                                      without_timestamps=True, temperature=0, prefix=before or None)
            text = " ".join(p.text.strip() for p in got if p.no_speech_prob < .6 and p.avg_logprob > -1 and p.compression_ratio < 2.4).strip(" ♪")
            return "" if EMPTY.fullmatch(text) else text
        return read

    def language(self, sound):
        """Which one that is. Asked again now and then: the next video may be in another one. Two answers in a row have to say so, because one can be a name or a song."""
        boards = self.boards
        lent, want = self.here()
        if self.to and not self.own and ears.many(want["use"], want["device"], True):
            who = self.model(True, boards)      # it will be needed, and is the best judge
        else:
            who = self.own or (lent if getattr(lent, "many", False) else self.scout)
        if not who:
            if not ears.many("tiny", want["device"]):
                return "en"                     # no model here knows another one
            self.require_current(boards)
            who = ears.load("tiny", want["device"], True)
            with self.lock:
                self.require_current(boards)
                self.scout = who
        self.require_current(boards)
        *_, all_ = who.detect_language(sound[-20 * RATE:] * (.7 / max(1e-6, float(np.abs(sound).max()))))
        # Nobody asks for English to be put into English, so it has to be sure of that. And nobody talks Latin or Welsh here: that is what it takes an accent for
        found, sure = max(((x, p) for x, p in all_ if x not in ("la", "cy", "nn")), key=lambda x: x[1] * (.1 if self.to and x[0] == "en" else 1))
        with self.lock:
            change = not self.hears or found == self.odd and sure > .6
            if boards is self.boards:
                self.odd = found
            return found if change else self.hears

    # ---- at work --------------------------------------------------------------
    def run(self, turn):
        mine, why = lambda: self.on and self.turn == turn, ""
        try:
            with self.lock:
                if self.turn != turn:
                    return
                self.listen.also = self.on      # he may already have stopped this turn
            why = self.go(mine)
        except Trouble as e:
            why = str(e)
        except Exception as e:                  # the graphics card is full, or the sound card is gone
            self.host.log("note", text=f"captions: {e!r}"[:300])
            why = "something went wrong with the speech model"
        with self.lock:
            if self.turn != turn:
                return
            if self.on and why:
                self.host.push(t="note", text=f"Captions off: {why}")
            self.off()
            self.listen.also, self.own, self.scout, self.streams = False, None, None, {}        # the memory on the graphics card goes back
        if not self.shut.wait(600):              # long enough to say "save these captions"
            with self.lock:
                if self.turn == turn:
                    self.forget()

    def go(self, mine):
        """Until he stops them, or there is nothing more to write down: then it says why."""
        while mine():
            with self.lock:
                boards, at = self.boards, self.after
            current = lambda: mine() and boards is self.boards
            try:
                why = self.track(current, boards, at)
            except Exception:
                if current():
                    raise
                continue                        # only the old reading failed
            if current():
                return why
        return ""

    def track(self, current, boards, at):
        """One stretch of sound between two requests to forget. Never wait for a model
        under the lock. Only the stretch still on the screen may publish its answer."""
        ring, streams, looked, asked = self.listen.ring, {}, 0.0, 0.0
        if at is None:
            at = ring.n
        heard = came = time.monotonic()
        while current():
            now = time.monotonic()
            if now - looked > 2:
                looked, there = now, self.follow()
                self.check_listening()
                if self.listen.failed and now - came > 8:
                    return "I could not listen in to the PC's sound"
                if now - heard > SILENCE:
                    return "nothing has played for three minutes"
                if not there and now - heard > 5:
                    return "that window is closed"
                if self.put and not self.seen and now - self.put > 6:
                    return "the window that would show them did not answer"
            x, at = ring.since(at)
            if len(x):
                came, heard = now, now if float(np.abs(x).max()) > SILENT else heard
                x = x[-LATE * RATE:]            # while a model was loading, more came than anybody wants to read now
            elif now - came > 1 and any(s.sound for s in streams.values()):
                x = np.zeros(round(PAUSE * RATE) + 2 * FRAME, np.float32)           # a video that stands still sends nothing at all, not even silence
            streams = self.names(streams)
            for stream in streams.values():
                if not current():
                    break
                stream.feed(x)
                if stream.due() and (self.hears or stream.quiet >= PAUSE or stream.long() > 1.5) and (self.of or not self.hears or now - asked > 8 and stream.long() > 3):
                    if not self.of:
                        self.check_listening()
                    asked, lang = now, self.of or self.language(np.concatenate(stream.sound))
                    with self.lock:
                        if not current():
                            break
                        was, self.hears = self.hears, lang
                    if was != lang:
                        streams = self.names({}, stream)
                        break
            # Finish a sentence at this pause, before the next chunk of speech arrives.
            for name, stream in streams.items():
                if not current():
                    break
                if self.hears and stream.due():
                    said = now - self.began - stream.long()
                    words = stream.look()
                    self.check_listening()      # no late transcript in the overlay or the saved lines
                    with self.lock:
                        if not current():
                            break
                        boards.setdefault(name, Board()).put(words, time.monotonic(), max(0.0, said if stream.whole else max(said, now - self.began - 1)))
            with self.lock:
                if current():
                    self.streams = streams
                    self.show()
            self.shut.wait(.05)
        return ""

    def names(self, streams, heard=None):
        """What is written down now: the words as they are spoken, in English, or both. Before the language is known, only the sound is kept."""
        other = self.to and self.hears not in (None, "en")
        want = ["spoken"] * (not other or self.both) + ["english"] * bool(other)
        kept = {}
        for name in want:
            if name in streams:
                kept[name] = streams[name]
            else:
                kept[name] = new = Stream(self.reader(name == "english"), ears.voices() or (lambda frame: float(np.abs(frame).max()) > .02), name == "english")
                if heard:
                    new.sound, new.rest, new.peak = list(heard.sound), heard.rest, heard.peak
                    new.quiet, new.new = heard.quiet, heard.new
        return kept

    def show(self):
        two, lines, now = len(self.streams) > 1, [], time.monotonic()
        for name in self.streams:
            board = self.boards.setdefault(name, Board())
            board.rows, board.wide = (1, ALONE) if two else (2, WIDE)
            board.tick(now)
            lines += [[x, name == "spoken"] for x in board.lines[-1:] or [""]] if two else [[x, False] for x in board.lines]
        self.paint(lines if any(x for x, _ in lines) else [], ALONE if two else WIDE)

    def paint(self, lines, wide=WIDE):
        with self.lock:
            m = dict(screen=self.screen, lines=lines if self.on else [], wide=wide, size=self.size, up=self.up)
            if m != self.drawn and (m["lines"] or self.drawn and self.drawn["lines"]):
                self.drawn, self.put = m, self.put or time.monotonic()
                self.host.push(t="captions", **m)

    def follow(self):
        """The captions are on the screen where the video is. Gives whether its window is still there."""
        if not self.window:
            self.screen = min(self.screen, len(self.host.screens()) - 1)        # that screen was unplugged
            return True
        h, box = w.HWND(self.window), w.RECT()
        if u.IsWindow(h) and not u.IsIconic(h) and u.GetWindowRect(h, ctypes.byref(box)):
            self.screen = monitors.on([(s["x"], s["y"], s["x"] + s["w"], s["y"] + s["h"]) for s in self.host.screens()], (box.left, box.top, box.right, box.bottom))
        return bool(u.IsWindow(h))
