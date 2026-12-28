"""Starts a call without a hand on the bar: he says a phrase, or he holds the call key down while he talks. Both are off until he switches them on.

While it waits for the phrase the microphone is open, and the bar shows the phrase the whole time. The sound stays in memory on this PC for the
length of one breath, is looked at by the speech model that is here anyway, and is gone. Nothing of it is written down, logged or sent, and behind
the lock screen it does not listen. What he says in the same breath, or before the call is up, is done like something he typed: so it can never be a yes.
"""
import collections
import os
import queue
import re
import threading
import time

import numpy as np

import ears
import likely
import native
import tongue
import words
from ears import FRAME, RATE

REST = 10               # quiet frames, a third of a second, after which a breath is over: "Pilot, wake up" has a pause in it
DONE = 22               # and after which he has said what he wanted
EARLY = 6               # and after which it is read already, so that the words are there when he is done
LONG = 28 * RATE // FRAME       # frames the speech model can read in one go
PATIENCE = 8            # seconds he has to go on after the phrase, if no call comes up
SHARE = .015            # of the whole processor, at most, for looking at what is said while a television is on
FITS = -6.8             # how much less likely than the first words the phrase may be, as a logarithm. "Hey the user" came out at -6.1 or better, but for one voice that swallows it, and "Hey Trip" at -7.6

HISS = np.random.default_rng(1).normal(0, .001, 30 * RATE).astype(np.float32)


def usable(phrase):
    """Why this cannot be the phrase, or nothing. A short one is said all day, and a stop or a yes has to stay what it is."""
    if len(likely.sound(phrase)) < 5 or len(phrase.split()) < 2:
        return "Too short to be safe. Take two or three words"
    if len(phrase) > 40 or len(phrase.split()) > 6:
        return "Too long. Take two or three words"
    if likely.short(phrase) and not set(words.clean(phrase)) <= words.FILLER:         # "Hey the user" is nothing by itself
        return "That already means something. Take other words"


VERB = re.compile(r"(?i)(?:turn|type|tap|tell|try|take|play|open|close|put)$")      # "Hey, turn it up" is his phrase with half of it lost, and what he wants begins at "turn"
TURNS = re.compile(r"(?i)(?!turn\b)|turn (?:(?:it|this|that|these|those|them|the|my|off|on|up|down|left|right|to|back|around|over|everything|all)\b|(?!(?:turn|scroll|put|pile|page|tell|what)\b).*\b(?:on|off|up|down)(?:,? please)?\W*$)")     # "Hey, turn open Discord" and "Hey, turn stop" is the whole phrase, written down wrong
AGAIN = .2              # how far the phrase may be off where it is only looked for a second time: "Hey Terp! Hey Turb, what time is it?"


def behind(text, phrase):
    """What he said after the phrase, however the model wrote the phrase down."""
    one, said = likely.Sounds([phrase]), text.split()
    for most in (.45, AGAIN):                   # some say it twice. But the first time it is known to be there, and "heat up the soup" behind it is a request
        far, n = min(((float(one.near(likely.sound(" ".join(said[:k])))[0]), k) for k in range(1, min(len(said), len(phrase.split()) + 2) + 1) if not words.is_stop(" ".join(said[:k]))), default=(1, 0))       # a stop is never part of it: "Hey Stella, hey, stop"
        if far > most:
            break
        tail = said[n:]
        last = said[n - 1]
        if last.lower() == "turn," and tail and not VERB.match(tail[0]) and TURNS.match("turn " + tail[0]):
            last = last[:-1]
        if far > AGAIN and tail and VERB.match(last) and TURNS.match(" ".join([last] + tail)):
            tail.insert(0, last)
        said = tail
    rest = re.sub(r"^\W+", "", " ".join(said))
    return rest[:1].upper() + rest[1:]


class Phrase:
    """The speech model, asked one thing: does this sound begin with his phrase?"""

    def __init__(self, model, phrase):
        from faster_whisper.tokenizer import Tokenizer
        self.model, self.phrase, self.names, said = model, phrase, likely.Sounds([phrase]), phrase.split()
        self.starts = likely.Sounds([" ".join(said[:k]) for k in range(1, len(said))])
        self.code = tongue.code
        self.tokens = Tokenizer(model.hf_tokenizer, model.model.is_multilingual, task="transcribe", language=tongue.code if getattr(model, "many", False) else "en")
        self.start = self.tokens.sot_sequence + [self.tokens.no_timestamps]
        self.slow = model.model.device == "cpu"
        self.wide = 500 if self.slow else 3000          # without a graphics card it gets five seconds instead of the usual thirty: a fifth of the work, and the first words are the same

    def hears(self, sound):
        """True, False, or None: that may be the start of it, and he paused. "Pilot, wake up" is said like that."""
        from faster_whisper.audio import pad_or_trim
        if self.slow:                           # after perfect silence, which only noise suppression makes, the small model loses the first words
            sound = sound + HISS[:len(sound)]
        taken = self.model.encode(pad_or_trim(self.model.feature_extractor(sound)[:, :-1], self.wide))
        got = self.model.model.generate(taken, [self.start], beam_size=1, max_length=len(self.start) + 4 * len(self.phrase.split()) + 6)[0]
        said = self.tokens.decode(got.sequences_ids[0]).split()
        said = said[:1] if len(set(words.clean(" ".join(said)))) == 1 else said         # the small model writes a single word twice
        far, n = min(((float(self.names.near(likely.sound(" ".join(said[:k])))[0]), k) for k in range(1, min(len(said), len(self.phrase.split()) + 1) + 1)), default=(1, 0))
        if n == len(said) < len(self.phrase.split()) and self.starts.near(likely.sound(" ".join(said))).min() < min(.45, far):       # "Pilot, wakeup" is two words and yet all of it
            return None
        if far > .45:
            return False
        heard = " ".join(said[:n])                      # it sounds alike. How well does the phrase itself fit the sound, beside these words?
        return self.weigh(taken, self.phrase + re.search(r"\W*$", heard)[0]) - self.weigh(taken, heard) > FITS

    def weigh(self, taken, text):
        got = self.model.model.align(taken, self.tokens.sot_sequence, [self.tokens.encode(" " + text)], [min(self.wide // 2, 2 * taken.shape[1])])[0].text_token_probs         # ears.brisk() may have left filling out, and it refuses to look further than the sound goes
        return float(np.log(np.maximum(got, 1e-9)).sum())


class Wake:
    """One thread takes in the sound, so that what he does and what he says come in the order in which they happened."""

    hung_up = -1.0

    def __init__(self, session):
        self.s, self.sound, self.phrase, self.told = session, queue.Queue(), "", None
        self.spoken = False                     # what the program is given now he has said, and not typed
        self.request = threading.local()        # a delayed spoken request must not cancel an unrelated typed one
        self.mode = ""                          # "said": the phrase was heard, "held": the key is down. Until that is over, no other ears get the sound
        self.judge, self.spare, self.looked, self.renewed = None, 1.0, time.monotonic(), -999
        self.at = self.began = self.pressed = 0.0          # when the newest sound came in, the first of what was read last, and when the key went down
        self.fresh()
        threading.Thread(target=self.run, daemon=True).start()

    # ---- from outside ------------------------------------------------------
    def use(self, on, phrase):
        self.phrase = phrase if on else ""
        self.look()

    def look(self):
        """Should it wait for the phrase now? Asked every two seconds; the bar opens and closes the microphone."""
        model = getattr(self.s.ears, "model", None)
        want = self.phrase if self.phrase and model and not getattr(model, "lacks", False) and not native.locked() else ""
        if not want and not self.mode:
            self.judge = None                   # it holds on to the model, and with it to the memory on the graphics card
        if want != self.told:
            self.told = want
            self.s.push(t="wait", phrase=want, on=bool(self.phrase))
            if want:
                self.sound.put("ready")

    def listens(self):
        return bool(self.mode or self.told)

    def takes(self, data):
        """The microphone. True when the sound is for here and for nobody else."""
        if self.mode or self.told and self.s.state != "live":
            self.sound.put((time.perf_counter(), data))
            return True

    def press(self):
        """The key went down. Without a call his words are kept here until he lets go, because the call needs a second or two to come up."""
        if self.s.state != "live" and getattr(self.s.ears, "model", None) and not self.mode:
            self.pressed = time.perf_counter()
            self.catch("held", "Let go when done")
            self.sound.put("press")
            self.s.names.look()

    def release(self, held):
        if self.mode == "held":
            self.sound.put("release" if held else "tap")

    def hang_up(self):
        """He hung up in the middle of the request behind his phrase. What comes next needs a phrase of its own."""
        # It can still be looking for the start phrase, before mode is set.
        self.hung_up = time.perf_counter()
        self.sound.put((self.hung_up, b""))

    def close(self):
        self.sound.put(None)

    # ---- in the thread -----------------------------------------------------
    def run(self):
        while (x := self.sound.get()) is not None:
            try:
                self.take(x)
            except Exception as e:              # it goes on listening, and a call that is waiting for this gets its sound
                self.s.survive("wake", e)
                self.over()
                if self.s.state != "live" and time.monotonic() - self.renewed > 600 and getattr(self.s.ears, "model", None):
                    self.renewed, self.judge = time.monotonic(), None        # after a sleep the graphics card may have forgotten the model, and without a call nobody else would notice
                    self.s.ears.anew()

    def fresh(self):
        self.before, self.kept, self.rest = collections.deque(maxlen=8), [], np.zeros(0, np.float32)
        self.loud, self.quiet, self.usual, self.close_by, self.deaf, self.said = 0, 0, 0.0, 0, False, []
        self.guess, self.ahead, self.voiced = None, False, False      # what he has said up to this pause; was it read ahead in this one; was the last frame a voice, however soft
        self.talks, self.top, self.lately = None, 0.0, collections.deque(maxlen=4)       # the loudest moment of this breath, as in ears.py

    def catch(self, mode, sub=""):
        self.mode = mode
        self.s.push(t="catch", on=True, sub=sub)

    def over(self):
        """The usual ears take it from here, with everything that came in meanwhile."""
        self.fresh()
        live = self.s.state == "live"
        for self.mode in (self.mode, ""):       # once more after the door is shut, for what came in between
            while live and not self.sound.empty():
                x = self.sound.get()
                if x is None:                   # the end of it all
                    return self.sound.put(x)
                if isinstance(x, tuple) and x[0] > self.hung_up:
                    self.s.ears.feed(x[1])
        self.s.push(t="catch", on=False)

    def take(self, x):
        if x == "ready":                        # with a speech server as his ears, this PC's own model is loaded only now
            if self.s.ears.model and not ears.own(self.s.ears.model):
                self.s.push(t="note", text="The start phrase needs a speech model on this PC, and there is none")
            return
        if x == "press":
            return self.fresh()
        if x in ("release", "tap"):
            if self.mode == "held":
                if x == "release" and (text := self.read()):
                    self.hand(text)
                self.over()
            return
        was, (self.at, x) = self.at, x
        if self.at <= self.hung_up:
            if self.at == self.hung_up and self.pressed <= self.hung_up:
                self.over() if self.mode else self.fresh()
            return
        if not self.mode and self.kept and self.at - was > 1:       # a call or a dictation had the microphone meanwhile: what he began before it is no part of what he says now
            self.fresh()
        if self.mode == "held" and self.at < self.pressed:      # from before the key, and still here because this PC's own model took long to load. Read in one go, it would reach his speech server
            return
        self.rest = np.concatenate((self.rest, np.frombuffer(x, np.int16).astype(np.float32) / 32768))
        while len(self.rest) >= FRAME and self.at > self.hung_up:
            frame, self.rest = self.rest[:FRAME], self.rest[FRAME:]
            if self.mode == "held":
                self.holds(frame)
            elif self.mode == "said":
                self.goes_on(frame)
            elif self.told and self.s.state != "live":
                self.waits(frame)

    def read(self):
        """Everything he has said since the key went down or the phrase began."""
        self.began = self.since_first()
        if self.guess is not None:
            self.said.append(self.guess)
        elif self.kept:
            self.said.append(ears.read(self.s.ears.model, np.concatenate(self.kept), self.s.names))
        return " ".join(x for x in self.said if x)

    def holds(self, frame):
        """While the key is down. People stop talking a moment before they let go: that moment is enough to read what he said, and if nothing more comes it need not be read again."""
        self.kept.append(frame)
        on, level = self.talking(frame)
        self.loud, self.quiet = self.loud + on, 0 if on else self.quiet + 1
        if on or self.voiced or level > .25 * self.top:         # anything that may be a word, or is only a bump: then all of it is read when he lets go
            self.guess = None
        self.ahead = self.ahead and not on      # once for each pause
        if len(self.kept) >= LONG:
            self.said = [self.read()]
            self.kept, self.guess, self.ahead, self.loud = [], None, False, 0
        elif not self.ahead and self.quiet >= EARLY and self.loud > 3:
            self.ahead = True
            self.guess = ears.read(self.s.ears.model, np.concatenate(self.kept), self.s.names)

    def since_first(self):
        return self.at - len(self.kept) * FRAME / RATE

    def talking(self, frame):
        if not self.talks:                      # only now: at the start of the program everybody would wait for it, up to seven seconds
            self.talks = ears.voices() or (lambda frame: float(np.sqrt(np.mean(frame * frame)) > .01))
        level = float(np.sqrt(np.mean(frame * frame)))
        self.lately.append(level)
        # Far behind this voice a video or a television goes on: that does not keep his request open. Nor the breath before it, but of the phrase itself every sound counts
        sure = self.talks(frame)
        self.voiced = sure > .35
        on = sure > (.35 if self.kept else .5) and level > max(.002, .25 * self.top if self.mode or self.deaf else 0)
        self.top = max(self.top if self.kept or self.deaf else 0.0, min(self.lately)) if on else self.top
        return on, level

    def waits(self, frame):
        """Only the first moment of every breath is looked at, once. So a television costs a look at each sentence, and a quiet room nothing."""
        on, level = self.talking(frame)
        if not self.kept:
            self.before.append(frame)
            if self.deaf:                       # the rest of a breath that did not begin with it. Somebody much closer may talk over that
                self.quiet = 0 if on else self.quiet + 1
                self.close_by = self.close_by + 1 if on and level > 3 * self.usual else 0
                if self.quiet < REST and self.close_by < 3:
                    return
                self.deaf, self.loud = False, 0
            self.loud = self.loud + 1 if on else 0
            if self.loud >= 2:
                self.kept, self.quiet, self.levels, self.close_by = list(self.before), 0, [], 0
            return
        self.kept.append(frame)
        self.loud, self.quiet = self.loud + on, 0 if on else self.quiet + 1
        self.close_by = self.close_by + 1 if on and len(self.levels) > 8 and level > 3.5 * ears.usual(self.levels) else 0
        if self.close_by == 4:                  # somebody much closer talks over what was going on behind: the breath is his, from here. In one voice, too, a word is louder than the last, but not so much
            self.kept, self.levels, self.loud, self.close_by = self.kept[-9:], [], 4, 0
        if on:
            self.levels.append(level)
        full = len(self.kept) > 24 + 3.5 * len(self.phrase) + self.more()         # longer than anybody needs for it
        if self.quiet == REST or full:
            # A video on this PC does not begin a call. That is asked before the look, which can take seconds on a busy PC: what was playing is only remembered for eight. And where nobody can tell, he says it again
            heard = self.loud > 7 and self.s.speakers.theirs(self.since_first(), self.at) is False and self.affords() and self.hears(np.concatenate(self.kept))
            if self.at <= self.hung_up or self.s.state == "live" or self.mode:
                return                          # Talk, Stop or hang-up while the model was looking
            if heard:
                return self.woke()
            if heard is None and not full:
                return
            self.usual, self.deaf, self.close_by = max(.7 * self.usual, ears.usual(self.levels) if self.levels else 0.0), True, 0       # the loudest of the last few
            self.kept = []
            self.before.clear()

    def affords(self):
        """Without a graphics card a look costs the processor half a second, so there are only so many of them. Somebody clearly louder than the television always gets one."""
        now = time.monotonic()
        self.spare, self.looked = min(1.0, self.spare + SHARE * (now - self.looked)), now
        return self.spare > 0 or bool(self.levels) and ears.usual(self.levels) > 1.5 * self.usual

    def hears(self, sound):
        model, start = ears.own(self.s.ears.model), time.process_time()
        if not model:
            return False
        judge = self.judge
        if not judge or judge.model is not model or (judge.phrase, judge.code) != (self.told, tongue.code):
            judge = self.judge = Phrase(model, self.told)
        yes = judge.hears(sound)
        self.spare = max(-.5, self.spare - (time.process_time() - start) / (os.cpu_count() or 4))      # one slow look on a busy PC does not make it deaf for minutes
        return yes

    def woke(self):
        self.catch("said")
        self.called = self.told
        self.since, self.first, self.quiet, self.loud = time.monotonic(), True, min(self.quiet, REST), 0
        self.guess, self.ahead = None, False
        self.s.brief()
        self.s.push(t="woke")

    def more(self):
        """Quiet frames that he gets on top, if he asked for more time to speak."""
        return round(words.extra() * RATE / FRAME)

    def stops(self):
        """A stop does not wait for his longer pause to be over. The words are looked at once more then, and dropped here."""
        self.said, text = [], self.read()
        self.said = []
        return words.is_stop(behind(text, self.called) if self.first else text)

    def goes_on(self, frame):
        """After the phrase: what he wants, in the same breath or the next one, until the call is up and he is quiet."""
        self.kept.append(frame)
        on = self.talking(frame)[0]
        self.loud, self.quiet = self.loud + on, 0 if on else self.quiet + 1
        if on or self.voiced:                   # he goes on, or says a last word softly: then all of it is read once more
            self.guess = None
        self.ahead = self.ahead and not on      # once for each pause, or a television would have it read all the time
        if not self.ahead and self.quiet >= EARLY and (self.first or self.loud > 3):      # what comes in meanwhile waits in the queue
            self.ahead = True
            self.guess = ears.read(self.s.ears.model, np.concatenate(self.kept), self.s.names)
        if self.quiet >= DONE + self.more() and (self.first or self.loud > 3) or len(self.kept) >= LONG or self.more() and self.quiet == DONE and self.loud > 3 and self.stops():
            self.said = []
            text = self.read()
            text = behind(text, self.called) if self.first else text
            self.first, self.kept, self.loud, self.guess = False, self.kept[-8:], 0, None
            if text and self.hand(text):
                self.since = time.monotonic()
                if self.s.voice.kind == "none":         # no call will come: that was it
                    return self.over()
        if not self.first and not self.loud and self.quiet >= DONE:
            if self.s.state == "live" or time.monotonic() - self.since > PATIENCE + 2 * words.extra():
                return self.over()
            self.kept = self.kept[-8:]

    def hand(self, text):
        """His words go the way of what he types. An answer is no request: the question is put again, and only what he says after that counts."""
        s, at = self.s, self.at
        def still():
            return at > self.hung_up
        if not still() or not words.clean(text) or words.is_um(text) or words.is_goodbye(text) and s.state != "live" or s.played(text, self.began, at) or not still():
            return False
        p = s.pending
        if p and words.only_answer(text) and not words.is_stop(text):
            s.speak(p["question"])
            return True
        s.log("woke", how=self.mode)

        def does():
            if not still():
                return
            self.request.still = still          # checked again when it gets its turn in the queue
            self.spoken = True
            try:
                s.written(text[:4000])
            finally:
                self.spoken = False
            s.moved = time.time()               # quiet begins after his work: he hears first how it went
        threading.Thread(target=does, daemon=True).start()
        return True
