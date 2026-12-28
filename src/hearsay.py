"""Tells him when this PC plays the words he waits for, his name in a meeting for example, and plays the last seconds again, slower or in a loop.

Only after he asked for it, and only until he ends it, it is over or the PC has been quiet for long. listen.py keeps the sound meanwhile, in memory, and lets go of it
when this ends. The bar shows it the whole time, and one click there ends it. What was heard is somebody else's talk: it is read out as it stands, is in no log, and starts nothing.
"""
import re
import struct
import threading
import time
from types import SimpleNamespace

import numpy as np

import ears
import likely
import listen
import pc
import reflex
import silent
import tongue
import words
from pc import Declined, Trouble
from privacy import Privacy, Sure

STEP, WINDOW, BACK_TO = 1.0, 5.5, 30                 # while somebody talks on and on it looks this often, at so much of the end
PAUSE = 8                               # quiet frames of 32 ms: the sentence is over, so it looks at once
REST, WHOLE = 20, .6                    # after it told him it is silent for so long; and it waits this long for the end of the sentence
QUIET, MOST = 20 * 60, 4 * 3600         # it ends by itself after so much silence, and after so long in any case
SLOW, FAST, LONGEST, KEPT = 40, 150, 60, 120       # percent; seconds of one replay; how long that stays for "again" and "slower"
MINE = ("my name", "my own name")
# Names that are words as well: "Will you come" is no call for Will. They count with a capital, and in front of a sentence only when he is spoken to: "Will, can you..."
ALSO = set("will mark may grace hope joy art bill rob pat sue drew chase frank faith dawn rose penny rich guy gene ray dale june april august summer jack max iris ivy olive miles grant dean earl duke king page wade reed".split())

WHEN = r"(?:when(?:ever)?|if|once|as soon as|the moment|every time|each time)"
WHO = r"(?:they|he|she|someone|somebody|anyone|anybody|people|you hear (?:them|him|her|someone|somebody)|the (?:teacher|professor|lecturer|speaker|host|presenter|announcer|streamer|guy|man|woman|radio|podcast|video|stream))"        # not "the page": that is a wait of habits.py
TELL = re.compile(rf"(?:(?:tell|notify|ping|alert|warn|call|get) me|let me know|give me a (?:shout|sign)) {WHEN} (?:{WHO} (?:says?|calls?(?: out)?(?= my name)|mentions?|asks? for)|you hear) (?P<a>.+)|"
                  rf"(?:(?:tell|notify|ping|alert|warn|call|get) me|let me know) {WHEN} (?P<b>my name|the (?:word|name|phrase) .+?) (?:is|gets|comes) (?:said|called(?: out)?|mentioned|up)(?P<c> .+)?|listen(?: out)? for (?P<d>my name\b.*|the (?:words?|names?|phrase) .+)")
FOR = re.compile(r"(.+?) (?:for|during|over|in) (?:the |another )?(?:next )?((?:\w+ ){0,3}?(?:minutes?|hours?))")
WHERE = re.compile(r"(?: out loud| aloud| again| anywhere| there| (?:in|on|during) (?:this|the|my|that) (?:\w+ )?(?:meeting|call|video|stream|lecture|class|podcast|show|game|background|radio|webinar|lesson|pc|computer))+$")
VAGUE = re.compile(r"(?:something|anything|that|this|it|so|hi|hello|yes|no|what|how|why|where|who|if|when|they|he|she|i|me|my|you|to|about)\b.*|.* (?:on|in|at|to) .*")
END = re.compile(r"(?:stop|quit|end|cancel) (?:listening|hearing|waiting|watching)(?:(?: out)? (?:for|to) (?P<a>.+))?|(?:stop|quit) keeping (?:the|my|this) .*(?:sound|audio)")
OURS = re.compile(r"my name|(?:what )?(?:the|this|my) (?:pc|computer|sound|audio|meeting|call|stream|lecture|video|podcast|radio|show)(?: (?:plays|is playing|sound|audio))?|them|it|that")
# How it is played again, piece by piece, whatever the order
N = rf"(?P<n>\d+|a hundred|(?:{'|'.join(reflex.TENS)})(?: (?:one|two|three|four|five|six|seven|eight|nine))?|{'|'.join(reflex.NUMBERS)})"
GROW = re.compile(rf"(?:,? ?(?:and|but))? ?(?:make it |get |go )?(?:{N} percent|a (?:little bit|little|bit)) faster (?:each|every) (?:time|loop|round|turn)")
SPEED = re.compile(rf" ?(?:(?:and|but) )?(?:(?:(?:at|to|with) {N} percent(?: (?:of the )?speed)?|at (?P<d>\d\d+)$)|(?:at |in |with |back to )?(?P<w>half|normal|full)(?: the)? speed|(?P<much>much |way |a lot |even )?(?P<bit>a (?:little bit|little|bit) )?(?P<how>slower|slowly|slowed down|in slow motion|faster))")
LOOP = re.compile(r" ?(?:(?:and|but) )?(?:then )?(?:loop (?:it|that|this)|(?:in|on) (?:a )?(?:loop|repeat)|over and over(?: again)?|again and again)")
BACK = re.compile(r"(?:(?:play|replay|loop|repeat(?! .*(?:bit|part|sentence)))(?: me)?(?: back)? )(?:the |those |these )?last (?P<span>.+? )?(?P<unit>seconds?|minute|bit|part|sentence)(?: again| back| once more| one more time)?|"      # "repeat the last sentence" means what TerpPilot said
                  r"(?P<that>(?:play|replay)(?: me)? (?:that|it|this)(?: (?:bit|part|riff|sentence|passage))?(?P<again> again| back| once more| one more time)?)")
MORE = re.compile(r"(?:make it|make that|go|(?:and )?(?:again|once more|one more time))?")
QUIETS = re.compile(r"(?:stop|end|quit) (?:(?:the |that |this )?(?:loop|looping|replay)|playing (?:it|that|this)|(?:it|that))")
MEANT = re.compile(r"(?i)\b(?:hear|listen|mention\w*|my name|sound|audio)\b|\b(?:when\w*|if|once|as|moment|time)\b.*\b(?:say|says|said|call|calls|called)\b|\b(?:play|replay|loop|repeat|slow\w*)\b")


# ---- the words he waits for ----------------------------------------------------
def meant(name):
    """What finds these words in what was heard, as whole words. Scripts without spaces have no such border."""
    said = r"[\s-]+".join(map(re.escape, name.split()))
    edge = name[-1:].upper() != name[-1:].lower() or name[-1:].isdigit()
    if name.casefold() in ALSO and name[:1].isupper():
        return re.compile(rf"(?<=[a-z,;] ){said}\b|(?<=\b[A-Z][a-z] ){said}\b|(?<!\w){said}(?=[,.!?])")
    return re.compile(rf"(?<!\w){said}(?:['\u2019]?s)?(?!\w)" if edge else said, re.I)


class Alike(likely.Likely):
    """A name that the speech model spells its own way. Stricter than for his own words: there he may well mean what is on the screen, here "Freya" is most likely Freya."""

    def far(self, heard):
        return float(self.near(likely.sound(re.sub(r"ie$", "y", " ".join(words.clean(heard))))).min())

    def mend(self, text, judge, spare=.06):
        text = re.sub(r"\b[A-Z][^\W\d_]+", lambda m: self.names[int(self.near(likely.sound(re.sub(r"ie$", "y", m[0].casefold()))).argmin())] if self.far(m[0]) < .05 else m[0], text)      # Robbie is Robby
        new, said = super().mend(text, judge, spare), text.split()
        return new if any(self.far(" ".join(said[i:i + n])) < .2 for i in range(len(said)) for n in (1, 2)) else text


def many(text):
    return int(text) if text.isdigit() else reflex.number(text)


def amount(x):
    try:
        return float(str(x or 0).strip("% "))
    except ValueError:
        raise Trouble(f"{x!r} is not a number") from None


def around(text, found, n=220):
    """The sentence with it, and what came after."""
    rows, at = listen.sentences(text), 0
    for i, row in enumerate(rows):
        at += len(row) + 1
        if at > found.start():
            text = " ".join(rows[i:])
            break
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "..."


# ---- slower, at the same pitch --------------------------------------------------
def stretch(x, speed, rate=listen.FULL):
    """The sound at this part of its speed (.7 is slower) and as high as it was. It is laid out anew in pieces of 60 ms, each one taken from where it goes on best from the one before."""
    if abs(speed - 1) < .01 or not len(x):
        return x
    size, seek = int(.03 * rate) * 2, int(.015 * rate) // 4 * 4
    hop, edge = size // 2, seek + size
    x = np.concatenate((np.zeros((edge, x.shape[1]), np.float32), x, np.zeros((2 * edge + size, x.shape[1]), np.float32)))
    one, many = x.mean(1), int((len(x) - 3 * edge - size) / speed / hop) + 1
    few = one[:len(one) // 4 * 4].reshape(-1, 4).mean(1)                # a quarter of the values is enough to find the place, then it is looked at closely
    shape = (.5 - .5 * np.cos(2 * np.pi * np.arange(size) / size)).astype(np.float32)[:, None]
    out, want = np.zeros((many * hop + size, x.shape[1]), np.float32), None

    def best(track, low, high, piece):
        near = track[low:high + len(piece)]
        power = np.cumsum(np.concatenate(([0.0], near.astype(np.float64) ** 2)))
        return low + int((np.correlate(near, piece, "valid") / np.sqrt(power[len(piece):] - power[:-len(piece)] + 1e-9)).argmax())
    for i in range(many):
        at = edge + int(i * hop * speed)
        if want is not None:
            rough = 4 * best(few, (at - seek) // 4, (at + seek) // 4, few[want // 4:(want + size) // 4])
            at = best(one, max(0, rough - 6), rough + 6, one[want:want + size])
        out[i * hop:i * hop + size] += shape * x[at:at + size]
        want = at + hop
    return out[hop:hop + round((len(x) - 3 * edge - size) / speed)]


def wav(x, rate=listen.FULL):
    ease = min(len(x) // 2, rate // 200)                               # no click where it begins, ends or starts over
    x = x.copy()
    x[:ease] *= np.linspace(0, 1, ease)[:, None]
    x[len(x) - ease:] *= np.linspace(1, 0, ease)[:, None]
    data = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    return b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, x.shape[1], rate, 2 * x.shape[1] * rate, 2 * x.shape[1], 16) + b"data" + struct.pack("<I", len(data)) + data


class Hearsay:
    DO = {"hearsay"}
    PROMPT = ""                 # what the brain needs to know stands in around(), and only when his words sound like it
    PAGE = ("hears", "draw bar")        # the second one: the bar's page has just begun

    def __init__(self, host):
        self.host, self.job, self.lock = host, None, threading.RLock()
        self.generation = 0
        self.flat = None                        # the same for speakers.py: 16 kHz, and whether it goes round
        self.clip, self.wav, self.n, self.now, self.over = None, None, 0, None, 0.0       # what is played again; now: which one, while it plays
        self.speed, self.loop, self.grow, self.paused, self.began, self.failed = 100, False, 0, False, threading.Event(), False

    on = property(lambda self: self.job is not None)

    # ---- what he can say ---------------------------------------------------
    def quick(self, text, window):
        if m := TELL.fullmatch(text):
            said = m["a"] or m["b"] or m["d"]
            said, span = WHERE.sub("", said + (m["c"] or "")), None
            if (t := FOR.fullmatch(said)) and (span := Privacy.seconds(t[2])):
                said = WHERE.sub("", t[1])
            what = self.words(said)
            return Sure(do="hearsay", **{"for": what}, **(dict(minutes=span / 60) if span else {}), more=True) if what else None
        if re.fullmatch(r"stop listening to (?:this|my|the) (?:pc|computer)", text):
            return Sure(do="hearsay", act="stop")       # answer here even when it is already off
        if (m := END.fullmatch(text)) and self.on:
            what = m["a"] and re.sub(r"^the (?:words?|names?) ", "", m["a"])
            if not what and not re.search("(?:wait|watch)ing$", text) or what and OURS.fullmatch(what) or any(what == x.casefold() for x in self.job.words):
                return Sure(do="hearsay", act="stop")
        if self.now and QUIETS.fullmatch(text):
            return Sure(do="hearsay", act="quiet")
        return self.replay(text)

    def words(self, said):
        """The words themselves, spelled as he wrote or said them."""
        said, out = re.sub(r"^the (?:words?|names?|phrase) ", "", said), []
        for x in re.split(r" or |, ", said):
            x = re.sub(r"^(?:the|an?) (?=\w)", "", x.strip())
            as_said = re.search(r"\W+".join(map(re.escape, x.split())), str(getattr(self.host, "asked", "") or ""), re.I) if x else None
            if x in MINE:
                out.append("my name")
            elif len(x) > 1 and len(x) <= 40 and len(x.split()) <= 5 and not VAGUE.fullmatch(x):
                out.append(as_said[0] if as_said else x)
            else:
                return None                     # "when he says something about the exam" is not a word to wait for: the brain has a look
        return out[:5]

    def replay(self, text):
        going, rest, step = bool(self.now or self.clip is not None and time.monotonic() - self.over < 30), text, {}
        if m := GROW.search(rest):
            by = many(m["n"]) if m["n"] else 5
            step.update(grow=by, loop=True)
            rest = rest[:m.start()] + rest[m.end():]
        if m := SPEED.search(rest):
            base = self.speed if going else 100
            if m["n"] or m["d"]:                # "70%" loses its sign on the way here
                step["speed"] = many(m["n"] or m["d"])
            elif m["w"]:
                step["speed"] = 50 if m["w"] == "half" else 100
            else:
                by = 1.15 if m["bit"] else 2 if m["much"] and not going else 1.4
                step["speed"] = round(base * by if m["how"] == "faster" else base / by, -1 if not going else 0)
            rest = rest[:m.start()] + rest[m.end():]
        if m := LOOP.search(rest):
            step["loop"] = True
            rest = rest[:m.start()] + rest[m.end():]
        rest = rest.strip()
        if None in step.values():
            return None
        if m := BACK.fullmatch(rest):
            if m["that"]:
                # "play that again" alone may be the song in his player, and "play it slower" the video
                if not (going or m["again"] and (step or "back" in m["again"])):
                    return None
                step["again"] = 0 if going else 10          # what was played again just now, else the last ten seconds
            else:
                n = dict(minute=60, second=1).get(m["unit"], 10) if not m["span"] else Privacy.seconds(m["span"] + m["unit"])
                if not n:
                    return None
                step["again"] = n
                step.setdefault("loop", text.startswith("loop"))
            return Sure(do="hearsay", **step, more=True)
        roll = getattr(getattr(self.host, "terppilot", None), "roll", None)
        if going and not (roll and roll.on) and MORE.fullmatch(rest) and (rest or step):
            return Sure(do="hearsay", again=0, **step, more=True)
        return None

    # ---- doing it -----------------------------------------------------------
    def serve(self, step, window=None):
        if getattr(self.host.terppilot, "guest", None):
            raise Trouble("what this PC plays is not for other programs")
        if not isinstance(step, Sure) and tongue.code == "en" and not MEANT.search(self.host.order or ""):
            raise Trouble("he did not ask for this himself, so it was not done")
        if step.get("act") == "stop":
            if not self.end():
                raise Trouble("I am not listening to what this PC plays")
            return None
        if step.get("act") == "quiet":
            return self.stop()
        if step.get("again") is not None:
            return self.again(step)
        what = step.get("for")
        if not what:
            raise Trouble("I need a word or a name to listen for")
        return self.begin(step, [str(x) for x in (what if isinstance(what, list) else [what])])

    def part(self):
        part = self.host.addons.get("listen")
        if not part:
            raise Trouble("the part that hears what this PC plays, Reading out loud, is switched off in the settings")
        return part

    def name(self):
        """What he is called: from what he had it remember."""
        for note in reversed(list(self.host.s.notes.all())):
            if m := re.search(r"(?i)(?:\bmy|\buser[\u2019']?s) (?:first )?name is ([^\W\d_][\w'-]+)|(?:\bcall (?:me|him|her|them|the user)|\bi(?: a|[\u2019'])m called|\buser (?:is|wants to be|likes to be|prefers to be) called) ([^\W\d_][\w'-]+)|^name: ([^\W\d_][\w'-]+)", note):
                return m[1] or m[2] or m[3]
        raise Trouble("I don't know your name yet. Say it to me like this: my name is Sam")

    def begin(self, step, want):
        """want: the words, or none when only the last minute is to be kept."""
        part, mine = self.part(), None
        if any(x.casefold() in MINE for x in want):
            mine = self.name()
            want = [mine if x.casefold() in MINE else x for x in want]
        want = list(dict.fromkeys(" ".join(words.shown(x).split())[:40] for x in want))[:5]
        if not all(len(x) > 1 for x in want):
            raise Trouble("I need a word or a name to listen for")
        hears = self.host.s.ears
        model = ears.own(hears.model) if want and hears.up.wait(20) else None       # this PC's own, for a server need not hear all that plays here
        if want and not model:
            raise Trouble("my own ears are off or could not start, so I cannot listen for words")
        minutes = step.get("minutes")
        minutes = min(max(1.0, amount(minutes)), MOST / 60) if minutes else None
        what = f"for {quoted(want)}" if want else "and keep the last minute"
        said = f"{self.host.order or ''} {self.host.asked or ''}".casefold()
        strange = [x for x in want if x.casefold() not in said and not (x == mine and re.search(r"\bmy (?:own )?name\b|\b(?:mentions?|calls?|says?|for|to) me\b", said))]        # a page may have put it there
        if (strange or not part.on()) and not self.on and not self.host.approve(f"Listen to what this PC plays, {what}", "Other people on a call are heard too. It stays in memory, and is gone when you stop it. While you talk with me, the voice you use gets the sentence with that word"):
            raise Declined("he said no, so I am not listening")
        if strange and self.on and not self.host.approve(f"Listen {what} as well"):
            raise Declined("he said no, so nothing changed")
        with self.lock:
            old, new = self.job, not self.on
            both = list(dict.fromkeys([*(old.words if old else []), *want]))[-5:]
            job = SimpleNamespace(words=both, mine=mine or (old.mine if old else None), find=[(x, meant(x)) for x in both], at=time.monotonic(), until=time.monotonic() + (60 * minutes if minutes else MOST), asked=minutes, told=-REST)
            odd = [x for x in both if x[:1].isupper() and x.casefold() not in ALSO]
            job.switch, job.look = part.on() and (not old or old.switch), 0.0      # on: he was not asked, so it ends when he turns that off
            job.likely = Alike([", ".join(odd)]) if odd else None       # a name the ears do not know comes out as something that sounds like it
            if new:
                part.failed = None
            self.job = job
        end = time.monotonic() + 8
        while not part.flows and not part.failed and self.job is job and time.monotonic() < end:
            time.sleep(.02)
        if self.job is not job:
            raise Trouble("stopped")
        if not part.flows:
            self.end()
            raise Trouble("Windows does not let me have this PC's sound right now")
        threading.Thread(target=self.follow, args=(job, part), daemon=True, name="hearsay").start()
        self.show()
        till = f" for the next {reflex.lasting(round(minutes) * 60)}" if minutes else ""
        slow = " Without a graphics card I may miss some." if want and getattr(getattr(model, "model", None), "device", "") == "cpu" else ""
        if want:
            return f"Okay, I'm listening for {quoted(both)} in what this PC plays{till or ', until you say stop listening for it'}.{slow}"
        return "I had not kept that. From now on I keep the last minute, so next time say play that again."

    def follow(self, job, part):
        """Beside everything else. His own words always go first, and nothing is read while nobody talks."""
        talks, frame = ears.voices(), ears.FRAME
        ring, step, rest, loud = part.ring, STEP, np.zeros(0, np.float32), 0.0
        generation, at = self.generation, ring.n
        seen = at
        slow, fresh, quiet, due = 0, 0, 0, None          # frames with a voice since it last looked; frames without since the last voice; found, and the sentence may go on until then
        try:
            while self.job is job:
                time.sleep(.05)
                if why := self.finished(job, part):
                    return self.end(why, job)
                if not job.words:
                    continue
                if generation != self.generation:
                    generation, at, seen = self.generation, 0, 0
                    rest, loud, fresh, quiet, due = np.zeros(0, np.float32), 0.0, 0, 0, None
                    job.told = -REST
                new, n = ring.since(at)
                if n < at:                      # it was told to forget
                    seen, fresh, due = n, 0, None
                at, rest = n, np.concatenate((rest, new))
                while len(rest) >= frame:
                    x, rest = rest[:frame], rest[frame:]
                    top = float(np.abs(x).max())
                    loud = max(top, .995 * loud)
                    voice = top > listen.SILENT and (not talks or talks(x * (.5 / loud)) > .5)
                    fresh, quiet = fresh + voice, 0 if voice else quiet + 1
                now = time.monotonic()
                over = quiet >= PAUSE or now - ring.loud > .4       # a player that stopped may send nothing at all, not even silence
                if self.host.s.ears.talking or not (due and (over or now > due[0]) or fresh > 2 and (over or at - seen > step * listen.RATE)):
                    continue
                began = time.perf_counter()
                long = min(BACK_TO, max(WINDOW, (at - seen) / listen.RATE + 1.5))
                text, took = self.read(ring.last(long), job), time.perf_counter() - began
                if generation != self.generation:
                    continue
                step = max(STEP, 2.5 * took)    # a slow PC looks less often, and one that cannot keep up at all has to say so
                slow = slow + 1 if took > long else 0
                if slow > 2:
                    return self.end("This PC is too slow right now to listen along, so I stopped waiting for that word.", job)
                seen, fresh = at, 0
                hit = next(((x, m) for x, find in job.find if (m := find.search(text))), None)
                if due:
                    self.tell(job, generation, *(due[1:] if not hit or hit[0] != due[1] else (hit[0], around(text, hit[1]))))
                    due = None
                elif hit and now - job.told > REST:
                    job.told = now
                    due = now + WHOLE, hit[0], around(text, hit[1])
                    if over:
                        self.tell(job, generation, *due[1:])
                        due = None
        except Exception as e:                  # he must not go on believing that it listens
            self.host.log("note", text=f"hearsay: {type(e).__name__}")       # nothing that was heard
            self.end("Something broke on my side, so I am not listening to this PC's sound any more.", job)

    def read(self, sound, job):
        model, out = ears.own(self.host.s.ears.model), []
        if not model:
            return ""
        for _, x in listen.pieces(sound):
            top = float(np.abs(x).max())
            if top > listen.SILENT and len(x) > listen.RATE // 4:
                out.append(ears.read(model, x * (.7 / top), job.likely if tongue.code == "en" else None))
        return " ".join(filter(None, out))

    def finished(self, job, part):
        """Why it is over, if it is."""
        now, what = time.monotonic(), f"listening for {quoted(job.words)}" if job.words else "keeping this PC's sound"
        if now > job.until:
            return f"I stopped {what}: {'the time you gave me' if job.asked else 'four hours'} {'is' if job.asked else 'are'} over."
        if now - max(job.at, part.ring.loud) > QUIET:
            return f"I stopped {what}: this PC has been quiet for 20 minutes."
        if job.words and self.host.s.ears.up.wait(0) and not self.host.s.ears.model:
            return f"I stopped {what}: my own ears are off."
        if job.switch and now > job.look:
            job.look = now + 2
            if not part.on():
                return f"I stopped {what}: you switched off hearing what the PC plays."
        if part.failed and not part.flows and now - job.at > 5:
            job.lost = getattr(job, "lost", now)
            if now - job.lost > 12:
                return f"I stopped {what}: Windows does not give me this PC's sound any more."
        else:
            job.lost = now

    def tell(self, job, generation, what, said):
        """In a call it is read out, once no question waits for his yes. Without one the bar rings and shows it."""
        if self.job is not job or generation != self.generation:
            return
        text = f'They said {"your name" if what == job.mine else quoted([what])}: "{said}"'
        self.host.log("note", text="hearsay: heard what he waits for")
        if self.host.live and not getattr(self.host.s, "mode", None):
            def speak():
                if self.job is job and generation == self.generation:
                    self.host.quote(text, secret=True)
            threading.Thread(target=speak, daemon=True).start()
        else:
            with self.lock:
                if self.job is job and generation == self.generation:
                    self.host.push(t="ring", text=text)

    def end(self, why="", job=None):
        with self.lock:
            if not self.job or job and self.job is not job:
                return False
            self.job = None
        self.forget()
        if (part := self.host.addons.get("listen")) and not part.wanted():
            part.forget()                       # now, and not when it looks the next time
        self.show()
        if why:
            self.host.say(why)
        return True

    def show(self):
        job = self.job
        self.host.push(t="hears", text="" if not job else f"Listening for {quoted(job.words)}" if job.words else "Keeping the last minute of sound")

    # ---- playing it again ------------------------------------------------------
    def again(self, step):
        """again: how many seconds, 0 for what was played again just now."""
        if silent.on:
            raise Trouble("Silent is on, so I play nothing. Ask what was said, and I write it")
        speed, grow, long = amount(step.get("speed")), amount(step.get("grow")), min(LONGEST, max(0.0, amount(step["again"])))
        before, sound = self.began, None
        if self.clip is None or long:
            part = self.part()
            sound = self.taken(part, long or 10)
            if self.began is not before:
                raise Trouble("stopped")
            if sound is None:
                if part.wanted() and part.flows:
                    raise Trouble("this PC has played nothing in the last minute")
                return self.begin({}, [])
        # One event per request. An old timeout must never stop a newer replay.
        with self.lock:
            if self.began is not before or sound is None and self.clip is None:
                raise Trouble("stopped")
            before.set()
            self.silence()
            began = self.began = threading.Event()
            if sound is not None:
                self.clip, self.speed, self.loop, self.grow = sound, 100, False, 0
            self.speed = min(FAST, max(SLOW, speed)) if speed else self.speed
            self.loop, self.grow = bool(step.get("loop", self.loop)), min(25.0, max(0.0, grow if "grow" in step else self.grow))
        if sound is not None:
            try:
                if pc.playing().get("playing") and self.began is began:
                    pc.media("pause")
                    with self.lock:
                        if self.began is began:
                            self.paused = True
            except Trouble:                     # it does not listen to Windows, a call for example: then both are heard
                pass
        self.play(began)
        ready = began.wait(5)
        with self.lock:
            if self.began is not began:
                raise Trouble("stopped")
            if ready and not self.failed:
                return
            self.silence()
        self.resume()
        raise Trouble("the bar could not play it")

    def taken(self, part, long):
        """The last seconds of sound, without those in which he asked for it, and without silence at the end."""
        hears, rate = self.host.s.ears, listen.FULL
        since = time.perf_counter() - getattr(hears, "since", 0.0)
        x = part.full.last(listen.AGAIN)
        x = x[:len(x) - int(rate * (since + .2))] if self.host.live and since < 12 else x
        loud = np.flatnonzero(np.abs(x).max(1) > listen.SILENT) if len(x) else []
        if not len(loud):
            return None
        x = x[max(0, loud[-1] - int(long * rate)):loud[-1] + 1]
        return x if len(x) > rate // 2 else None

    def play(self, began):
        """Changing speed takes time. If he stopped or had us forget meanwhile,
        none of the result may reach the bar, its sound route or the microphone."""
        with self.lock:
            if began is not self.began or self.clip is None:
                return
            clip, speed = self.clip, self.speed
        x = stretch(clip, speed / 100)
        audio, mono = wav(x), x[:len(x) // 3 * 3].reshape(-1, 6).mean(1)
        with self.lock:
            if began is not self.began or clip is not self.clip:
                return
            self.wav, self.n = audio, self.n + 1
            self.flat = mono, self.loop and not (self.grow and speed < 100)
            self.failed, self.now = False, self.n
            self.host.push(t="replay", n=self.n, loop=self.flat[1])

    def clicked(self, d):
        """From the bar: its button, its page has just begun, or how far the sound is."""
        if d["t"] == "draw bar":
            if self.now:                        # the page that played it is gone
                self.ended()
                self.resume()
            return self.on and self.show()
        if d.get("do") == "stop":
            return self.end()
        with self.lock:
            if d.get("n") != self.now or not self.now:
                return
            if d.get("do") == "began":
                self.host.s.speakers.again(*self.flat)      # the microphone hears it as well: like a video, it gives no orders and answers no question
                return self.began.set()
            if d.get("do") != "over":
                return
            self.failed = bool(d.get("failed"))
            self.began.set()
            if not self.failed and self.loop and self.grow and self.clip is not None:
                self.speed = min(100, self.speed + self.grow)
                another = self.began
                self.ended()                   # late callbacks belong to the previous pass
            else:
                self.ended()
                another = None
        if another:
            return self.play(another)
        self.resume()

    def resume(self):
        """The player goes on, if it was stopped for this."""
        if self.paused:
            self.paused = False
            try:
                pc.media("play")
            except Trouble:
                pass

    def ended(self):
        """Nothing plays now. It is kept a little longer, for "again" and "slower", and then it goes."""
        self.now, self.over = None, time.monotonic()
        self.host.s.speakers.again()

        def gone(n=self.n, over=self.over):
            with self.lock:
                if n == self.n and over == self.over and not self.now:
                    self.clip = self.wav = self.flat = None
        t = threading.Timer(KEPT, gone)
        t.daemon = True
        t.start()

    def silence(self):
        if self.now:
            self.ended()
            self.host.push(t="replay", stop=True)

    # ---- what every add-on has ----------------------------------------------
    def around(self):
        if getattr(self.host.terppilot, "guest", None):
            return ""
        out, goal = [], str(getattr(self.host.terppilot, "goal", "") or "")
        if self.on:
            out.append(f"You {'listen for ' + quoted(self.job.words) if self.job.words else 'keep the last minute'} in what this PC plays, and tell him by yourself. {{\"do\":\"hearsay\",\"act\":\"stop\"}} ends that.")
        if tongue.code != "en" or MEANT.search(goal):
            out.append('For sound this PC plays (a meeting, video, stream; not for text in a window): {"do":"hearsay","for":["my name"],"minutes":60} tells him when it is spoken; minutes only if he said how long. '
                       '{"do":"hearsay","again":10,"speed":70,"loop":true} plays the last 10 seconds again, slower. Then done, no expect.')
        return "\n".join(out)

    def told(self, step):
        if step.get("again") is not None:
            return f"Playing it again{f' at {self.speed:g} percent' if self.now and self.speed != 100 else ''}{', in a loop' if self.now and self.loop else ''}"
        return dict(stop="Stopped listening to this PC's sound", quiet="Stopped playing it").get(step.get("act"), "Listening to what this PC plays")

    def busy(self):
        return bool(self.now)

    def stop(self):
        """He said stop: that ends what is playing. What it listens for has its own words and its own button."""
        with self.lock:
            self.began.set()
            self.began, self.paused = threading.Event(), False
            self.silence()

    def forget(self):
        with self.lock:
            self.generation += 1
            self.stop()
            self.clip = self.wav = self.flat = None     # nothing of it is left

    def close(self):
        self.end()
        self.forget()


def quoted(names):
    names = [f"\u201c{x}\u201d" for x in names]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " or " + names[-1]
