"""Was that yes his? What this PC plays itself is known (speakers.py). A second PC in the room, a phone or a television is only heard, by the same microphone.

While a call is on, three things of the latest phrases are kept, in memory only and never written down, beside its words: how loud each was, how high the voice,
and in which of 24 bands its loudness lay. No sound is kept. From that comes how he usually sounds here. Somebody clearly softer, higher or lower, or with another ring to it was not he, and then
a yes has to be another voice than that one, or much louder. This cannot prove who talks: it finds a reason to doubt, and in doubt the yes is a click. An order loses no time by it:
the phrase is looked at after it has been passed on, only a yes to an open question before.
"""
import math
import threading
import time
from collections import deque

import numpy as np

import words
from speakers import HOP, RATE, SHARE, WIDE, WINDOW

FEW = 3                                     # phrases until his voice is known, and two until it is known how loud he is
LONG = 50                                   # steps with sound in them, 0.8 s: less says little about the ring of a voice
VOICED = 12                                 # steps with a height in them, for an order; a yes has fewer
SOFTER, HIGHER, RINGS = math.log(2), math.log(1.4), 1.1         # so far from his usual is somebody else, each by itself. Of all three together it takes less of each
YES = .5                                    # how far off a yes may be, with 1 for somebody else
OVER = 2.0                                  # so many times louder than another voice of the same height is he
BEFORE = 20                                 # seconds before the question: whoever talked then may have asked for it


def ring(sound):
    """How high the voice is, in how many steps that was found, and what it sounds like: the loudness of each band, however loud all of it is."""
    sound = np.concatenate(sound)[:4 * RATE]
    n = (len(sound) - WIDE) // HOP + 1
    if n < 4:
        return 0.0, 0, None
    spectrum = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(sound, WIDE)[::HOP] * WINDOW)) ** 2
    power = spectrum @ SHARE.T
    size = power.sum(1)
    on = size > .05 * np.percentile(size, 95)
    shape = np.log(power[on] + 1e-7 * size.max() + 1e-12).mean(0)
    pieces = np.lib.stride_tricks.sliding_window_view(sound, 2 * WIDE)[::HOP] if len(sound) >= 2 * WIDE else np.zeros((0, 2 * WIDE), np.float32)
    pieces = pieces[np.square(pieces).mean(1) > .06 * np.square(sound).mean()]
    again = np.fft.irfft(np.abs(np.fft.rfft((pieces - pieces.mean(1, keepdims=True)) * np.hanning(2 * WIDE), 4 * WIDE)) ** 2)      # how alike it is to itself a moment later
    first, last = RATE // 320, RATE // 70
    at = first + again[:, first:last].argmax(1)
    at = at[again[np.arange(len(at)), at] > .45 * again[:, 0]]
    return float(RATE / np.median(at)) if len(at) else 0.0, len(at), shape - shape.mean() if on.sum() >= LONG else None


class Phrase:
    """sound: its pieces, until they have been looked at. aside: this PC was playing or talking then, so it says nothing about how he sounds."""

    def __init__(self, sound, text, began, ended, level, aside):
        self.sound, self.text, self.began, self.ended, self.level, self.aside = sound, text, began, ended, level, aside
        self.other = False                  # somebody else, as far as that can be told

    def look(self):
        sound = self.sound
        if sound is not None:
            (self.pitch, self.voiced, self.shape), self.sound = ring(sound), None


class Whose:
    def __init__(self, aside=lambda text, began: False):
        self.aside, self.phrases, self.lock = aside, deque(maxlen=24), threading.Lock()         # with the live voice the answer comes on another thread than the phrases
        self.forget()

    def forget(self):
        """How he sounds: loud, high, and with which ring. And who was heard so far."""
        self.phrases.clear()
        self.loud, self.high, self.rings = deque(maxlen=12), deque(maxlen=8), deque(maxlen=8)

    def heard(self, sound, text, began, ended, level):
        """A phrase, before anybody acts on it."""
        self.phrases.append(Phrase(sound, text, began, ended, level, self.aside(text, began)))

    def learn(self):
        """And after that: whose was it, and what does it say about how he sounds?"""
        with self.lock:
            p = next(reversed(self.phrases), None)
            if p is None:
                return                      # a click has just made it start anew
            p.look()
            if not p.aside:
                far = self.off(p)
                p.other = far > 1
                if not p.other and not (far >= YES and words.verdict(p.text)):         # a yes that is doubted teaches nothing, else saying it often enough would make it his
                    self.his(p)

    def his(self, p):
        self.loud.append(p.level)
        if p.voiced >= VOICED:
            self.high.append(p.pitch)
        if p.shape is not None:
            self.rings.append(p.shape)

    def off(self, p, least=VOICED):
        """How far this is from how he sounds. 1 is far enough for somebody else. What is not known yet counts for nothing."""
        soft = max(0, math.log(np.median(self.loud) / max(p.level, 1e-6))) / SOFTER if len(self.loud) > 1 else 0
        high = self.away(p) / HIGHER if len(self.high) >= FEW and p.voiced >= least else 0
        ring = float(np.sqrt(np.mean((p.shape - np.mean(self.rings, 0)) ** 2))) / RINGS if len(self.rings) >= FEW and p.shape is not None else 0
        return soft ** 2 + high ** 2 + ring ** 2

    def away(self, p):
        return abs(math.log(p.pitch / np.median(self.high)))

    def like(self, yes, other):
        """Could it be that other one who says yes? By the height of the voice, if theirs is another than his, and else it has to be much louder."""
        if len(self.high) >= FEW and yes.voiced and other.voiced >= VOICED and self.away(other) > HIGHER * .8:
            return self.away(yes) > self.away(other) / 2
        return yes.level < OVER * other.level

    def doubt(self, asked, began):
        with self.lock:
            return self.doubts(asked, began)

    def doubts(self, asked, began):
        """Why the yes that was just heard may not be his: "soft", "other", or nothing. asked: when the question was put; began: when the yes began, or was written down."""
        phrases = list(self.phrases)
        yes = next((p for p in reversed(phrases) if p.ended > began - 3 and words.verdict(p.text)), None)
        others = [p for p in phrases if p is not yes and p.other and p.ended > asked - BEFORE]
        if yes is None:
            return "other" if others else ""            # this PC's ears have not heard it, so all there is to go by is whether anybody else is there
        yes.look()
        far = self.off(yes, 6)
        alike = [p for p in others if self.like(yes, p)]
        if far < YES and not alike:
            return ""
        yes.aside = True                                # not known whose it was, so nothing is learned from it
        # If pitch agrees and only the distance is ambiguous, ask once for
        # a louder answer. A different voice still requires a button.
        if (alike and far < YES and len(self.high) >= FEW and len(self.loud) > 1
                and yes.voiced >= 6 and self.away(yes) <= HIGHER / 2):
            usual = np.median(self.loud)
            if yes.level < usual and all(p.voiced >= VOICED and self.away(p) <= HIGHER / 2
                                         and OVER * p.level <= usual for p in alike):
                return "soft"
        return "other" if alike or len(self.high) >= FEW and yes.voiced >= 6 and self.away(yes) > HIGHER / 2 else "soft"

    def clicked(self, goal):
        """He pressed Yes for something that a voice had asked for which did not sound like his: then it was his, and that is how he sounds now. A new microphone, another chair."""
        said = " ".join(words.clean(goal))
        p = next((p for p in reversed(list(self.phrases)) if p.other and p.sound is None and time.perf_counter() - p.ended < 120 and " ".join(words.clean(p.text)) in said), None)
        if p and p.text:
            with self.lock:
                self.forget()
                p.other = False
                self.his(p)
                self.loud.append(p.level)
