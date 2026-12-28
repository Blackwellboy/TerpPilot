"""An interval timer that talks, and the example for an add-on that speaks up by itself, on time, and ends when it is told to.

    plan.py     what is said and when, for the whole set at once
    here        a thread that waits for the next moment, says it, and is gone when the set is over

Three things keep it honest. Every moment is counted from one start on a clock that nobody can set, so nothing adds up. What comes too late is dropped.
And each set has a number: a thread whose number is no longer the running one says nothing more, whatever it was about to do.
"""
import re
import threading
import time

from . import plan

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
NUMBERS = {w: n for n, w in enumerate(ONES)} | TENS | {f"{t} {ONES[i]}": n + i for t, n in TENS.items() for i in range(1, 10)} | dict(a=1, an=1)
N = rf"\d{{1,3}}|{'|'.join(sorted(NUMBERS, key=len, reverse=True))}|half a"
UNIT = "seconds?|secs?|minutes?|mins?"
HEAD = re.compile(r"^(?:(?:hey|ok|okay|alright|all right|now|and|then|so|please|just|terp ?pilot|terp|can you|could you|would you|will you|let's|lets|let us|i want to|i want|i'd like) )+")
TAIL = re.compile(r"(?: (?:please|now|right now|for me|thanks|thank you|terp ?pilot|terp))+$")
GO = r"(?:(?:start|do|begin|give me|set up|run) )?(?:me )?"
WORK, REST = rf"(?P<work>{N}) (?P<unit>{UNIT})(?: (?:of )?(?:work|on))?", rf"(?: and| with)? (?P<rest>{N})(?: (?P<per>{UNIT}))?(?: of)? (?:rest|off|break|between)"
SETS = [re.compile(GO + x) for x in (rf"(?P<n>{N}) rounds?(?: of)? {WORK}(?:{REST})?", rf"{WORK}{REST}(?: for)? (?P<n>{N}) (?:rounds?|times)")]
TABATA = re.compile(GO + r"(?:a |the )?tabata(?: (?:timer|workout|session|set|rounds))?")
BOX = re.compile(GO + rf"(?:some |a )?box breathing(?: with me)?(?: for (?P<long>{N}) (?P<unit>{UNIT}))?")
THESE = r"(?: (?:the|this|my))? (?:rounds?|workout|tabata|breathing|interval timer|intervals)"
SAYS = [(act, re.compile(x)) for act, x in (
    ("pause", rf"pause(?:{THESE})?"),
    ("go", rf"(?:resume|unpause|continue)(?:{THESE})?|go on|carry on|keep going"),
    ("skip", r"skip (?:this|the|that) round|(?:go to the )?next round"),
    ("left", r"how many(?: more)?(?: rounds)?(?: are(?: there)?| do i have| have i got)?(?: left| to go)|(?:what|which) round (?:is (?:this|it)|am i (?:on|in)|are we (?:on|in))"),
    ("end", rf"(?:stop|end|cancel|quit){THESE}"))]
FORGOTTEN = 30 * 60     # seconds a set stays paused. After that nobody is coming back to it
QUIET = 5 * 60          # and so long a pause keeps the call open. If that call then ends, TerpPilot stops the set with it
LONGEST = 2 * 3600 - 60 # TerpPilot hangs up after two hours without a word from the user, and that ends the set


class Clock:
    """The time that only goes forward, also when Windows sets its clock or the summer ends. The test has one of its own that is faster."""
    now = staticmethod(time.monotonic)

    def wait(self, bell, seconds):
        bell.wait(seconds)


def number(step, key, low, high, wrong, other=None):
    """What stands in a step was written by a model, so it may be anything."""
    try:
        n = float(other if step.get(key) is None else step[key])
    except (TypeError, ValueError, OverflowError):
        raise RuntimeError(wrong)
    if not low <= n <= high:                    # not a number at all is not in between either
        raise RuntimeError(wrong)
    return n


def seconds(said, unit):
    n = .5 if said == "half a" else int(said) if said.isdigit() else NUMBERS[said]
    return n * (60 if unit[0] == "m" else 1)


class Addon:
    DO = {"rounds"}
    WHOLE = True                # the words as they were said. Shortened by TerpPilot, "stop the video" would come as "pause", and that is not about the rounds
    PROMPT = """
    {"do":"rounds","act":"start","rounds":8,"work":40,"rest":20}  interval timer that says each start and end out loud; work and rest in seconds. A tabata is 8 rounds, 20 and 10
    {"do":"rounds","act":"breathe","minutes":3,"counts":[4,4,4,4]}  paced breathing: seconds to breathe in, hold, breathe out, hold. The one shown is box breathing
    {"do":"rounds","act":"pause"}  the running one. Also "go" on after a pause, "skip" this round, "left" for how many are left, "end"
    One time that rings once is timer, not this. Ask when they gave no length. Say nothing about what it does for their health. End with done and no expect.
    """

    def __init__(self, host):
        self.host, self.clock = host, Clock()
        self.bell = threading.Condition()       # the lock around everything below, and what wakes the thread early
        self.turn, self.parts, self.cues, self.thread = 0, [], [], None
        self.zero, self.held = 0.0, None        # when the set began on that clock; when it was paused

    # ---- the set ----------------------------------------------------------
    def begin(self, parts):
        with self.bell:
            self.over()
            self.parts, self.cues, self.zero = parts, plan.cues(parts), self.clock.now()
            self.thread = threading.Thread(target=self.run, args=(self.turn,), daemon=True, name="rounds")
            self.thread.start()

    def over(self):
        """Nothing runs any more. The thread finds a new number, and goes."""
        with self.bell:
            self.turn += 1
            self.parts, self.cues, self.held = [], [], None
            self.bell.notify_all()

    def at(self):
        """How far into the set they are, in seconds. It stands still in a pause."""
        return (self.clock.now() if self.held is None else self.held) - self.zero

    def part(self):
        at = self.at() + .001           # a computer's 10 seconds are sometimes 9.9999999, and a skip to the next part would still be in the old one
        return next((p for p in self.parts if at < p.end), self.parts[-1])

    def run(self, turn):
        """The thread. It holds the lock while it looks and never while it speaks, so a stop does not wait for the voice."""
        try:
            while True:
                with self.bell:                 # from looking to waiting in one go, or a word in between would find nobody waiting
                    say = self.look(turn)
                    if say is None:
                        return
                    if not isinstance(say, str):
                        self.clock.wait(self.bell, say)
                        continue
                self.host.say(say, exact=True)  # word for word: "Rest" in the voice's own words takes too long
        except Exception as e:                  # nobody would see it, and the set would seem to run for ever
            self.host.log("ended", error=repr(e))
            with self.bell:
                if turn == self.turn:
                    self.over()

    def look(self, turn):
        """What to say now, or for how many seconds there is nothing to do. None when this set is over."""
        with self.bell:
            if turn != self.turn:
                return None
            if self.held is not None:
                left = self.held + FORGOTTEN - self.clock.now()
                return left if left > 0 else self.over()
            at = self.at()
            text, n = plan.due(self.cues, at)
            if text and self.host.waiting:      # a question waits for their yes. host.say would keep these words until it is answered, and they would all come then. So look again soon: by then it is still time for them or it is not
                return .2
            self.cues = self.cues[n:]
            if text:
                text = text.format(left=plan.lasting(self.part().end - at))
            if not self.cues:                   # nothing comes after this, so there is nothing left for "stop" to end
                self.over()
                return text or None
            return text or self.cues[0].at - at

    def move(self, to):
        """The set goes on from there."""
        with self.bell:
            self.zero = (self.clock.now() if self.held is None else self.held) - to
            self.cues = [c for c in plan.cues(self.parts) if c.at >= to]
            self.bell.notify_all()

    # ---- what the user asks for -------------------------------------------
    def serve(self, step, window):
        act = str(step.get("act") or "start")
        if act == "start":
            return self.start(step)
        if act == "breathe":
            return self.breathe(step)
        with self.bell:
            if act not in ("pause", "go", "skip", "left", "end"):
                raise RuntimeError(f"rounds cannot {act[:40]}")
            if not self.parts:
                raise RuntimeError("no rounds are running")
            return getattr(self, "do_" + act)()

    def start(self, step):
        n = number(step, "rounds", 1, 50, "it can be 1 to 50 rounds")
        work = number(step, "work", 5, 1800, "a round can last 5 seconds to 30 minutes")
        rest = number(step, "rest", 0, 1800, "a rest can be 5 seconds to 30 minutes, or none", 0)
        if n % 1:
            raise RuntimeError("it can be 1 to 50 rounds")
        if 0 < rest < 5:
            raise RuntimeError("a rest can be 5 seconds to 30 minutes, or none")
        parts = plan.rounds(int(n), work, rest)
        if parts[-1].end > LONGEST:
            raise RuntimeError("that would be longer than two hours")
        return self.first(parts, f"{int(n)} round{'s' * (n != 1)}, {plan.lasting(work)} on, {plan.lasting(rest) + ' off' if rest else 'no rest'}.")

    def breathe(self, step):
        minutes = number(step, "minutes", .5, 20, "paced breathing can last half a minute to 20 minutes", 3)
        counts, wrong = step.get("counts") or [4, 4, 4, 4], "breathing needs seconds to breathe in, hold, breathe out and hold: 2 to 10 each, and a hold can be left out with 0"
        if not isinstance(counts, list) or not 3 <= len(counts) <= 4:
            raise RuntimeError(wrong)
        counts = [number({"n": c}, "n", 0, 10, wrong) for c in counts]
        if any(c < 2 and (c or i in (0, 2)) for i, c in enumerate(counts)):
            raise RuntimeError(wrong)
        n = max(1, round(60 * minutes / sum(counts)))       # whole rounds, so it does not end in the middle of a breath
        return self.first(plan.breaths(n, counts), f"{'Box breathing' if len({*counts}) == 1 and len(counts) == 4 else 'Paced breathing'}, {n} round{'s' * (n != 1)}, about {plan.lasting(60 * minutes)}.")

    def first(self, parts, told):
        told += " This replaces the rounds that were running." * bool(self.parts)
        self.begin(parts)
        return told + f" It starts in {plan.READY} seconds." + ("" if self.host.live else " No call is open, so you may only see the cues and not hear them.")

    def where(self):
        p, n = self.part(), self.parts[-1].round
        left = plan.lasting(p.end - self.at())
        return f"the first round starts in {left}" if p.kind == "ready" else f"rest after round {p.round} of {n}, {left} left" if p.kind == "rest" else f"round {p.round} of {n}" + f", {left} left" * (p.kind == "work")

    def do_pause(self):
        if self.held is None:
            self.held = self.clock.now()
            self.bell.notify_all()
        return f"Paused: {self.where()}."

    def do_go(self):
        if self.held is None:
            return f"It is running: {self.where()}."
        self.zero += self.clock.now() - self.held
        self.held = None
        self.bell.notify_all()
        return f"Going on: {self.where()}."

    def do_skip(self):
        """A round that is skipped still gives the rest before the next one. In a rest, or before the first round, it goes straight on."""
        p = self.part()
        after = next((x for x in self.parts if x.at >= p.end and (x.kind != "breath" or x.round != p.round or p.kind == "ready")), None)
        if after is None:
            self.over()
            return "Skipped. That was the last round, so it is over."
        self.move(after.at)
        return None if self.held is None else f"Skipped, and still paused: {self.where()}."         # else the cue itself is the answer

    def do_left(self):
        p, n = self.part(), self.parts[-1].round
        more = n - p.round + (p.kind == "ready")
        return f"{self.where().capitalize()}. " + (f"{more} more round{'s' * (more != 1)} after this" if p.kind != "ready" else f"{more} round{'s' * (more != 1)}") + f", {plan.lasting(self.parts[-1].end - self.at())} to go."

    def do_end(self):
        told = f"Ended: {self.where()}."
        self.over()
        return told

    # ---- what TerpPilot asks ----------------------------------------------
    def quick(self, text, window):
        """Its words for a set that runs belong to it only while one runs. "Pause it" and "skip" stay with the music."""
        text = " ".join(re.sub(r"[^\w' ]", " ", text.casefold().replace("\u2019", "'")).split())
        text = TAIL.sub("", HEAD.sub("", text))
        if self.parts:
            act = next((act for act, rule in SAYS if rule.fullmatch(text)), None)
            if act and (act not in ("pause", "go") or (act == "go") == (self.held is not None)):
                return dict(do="rounds", act=act)
        if TABATA.fullmatch(text):
            return dict(do="rounds", act="start", rounds=8, work=20, rest=10)
        if m := BOX.fullmatch(text):            # more: the sentence may go on, "for three minutes". Then it is not begun while they take a breath
            return dict(do="rounds", act="breathe", **(dict(minutes=seconds(m["long"], m["unit"]) / 60) if m["long"] else dict(minutes=3, more=True)))
        if m := next((m for rule in SETS if (m := rule.fullmatch(text))), None):
            n, work, rest = seconds(m["n"], "s"), seconds(m["work"], m["unit"]), seconds(m["rest"] or "0", m["per"] or "s")
            if m["rest"] and not m["per"] and m["unit"][0] == "m" or m["rest"] and rest < 5 or n % 1:
                return None                     # "three minutes on and one off", "forty seconds and a rest": how long is that?
            return dict(do="rounds", act="start", rounds=int(n), work=work, rest=rest, **({} if m["rest"] else dict(more=True)))
        return None

    def way_back(self, step):
        """What only looks leaves "undo that" to what was done before it."""
        return {} if step.get("act") == "left" else None

    def told(self, step):
        return dict(breathe="Breathing", pause="Paused the rounds", go="Going on with the rounds", skip="Skipped this round", left="Looked at the rounds", end="Ended the rounds").get(step.get("act"), "Rounds")

    def around(self):
        with self.bell:
            return f"Rounds {'paused' if self.held is not None else 'running'}: {self.where()}" if self.parts else ""

    def busy(self):
        """A paused set counts as well: "stop" ends it."""
        return bool(self.parts)

    def there(self):
        """The user listens to it without talking, so the call stays open, though not for a pause that they forgot."""
        held = self.held
        return bool(self.parts) and (held is None or self.clock.now() - held < QUIET)

    def stop(self):
        """Also called when something else is stopped, and when the call ends. It says nothing: they asked for quiet."""
        self.over()

    def close(self):
        thread = self.thread
        self.over()
        if thread and thread is not threading.current_thread():
            thread.join(2)
