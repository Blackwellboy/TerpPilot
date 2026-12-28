"""The same time to talk for each person: a standup, an interview panel, a debate.

The time of the next person starts when they are called, never at a moment worked out before. So a voice that is slow, or a question that waits for a
yes, takes nothing away from whoever comes next. The clock is one that only goes forward. Each set of turns has a number, and a thread whose number
is no longer the running one says nothing more.

spoken.py understands short sentences without a model.
"""
import re
import threading
import time
import unicodedata

from . import spoken

READY = 5               # seconds before the first person, while "It starts in 5 seconds" is being said
LATE = 3                # so many seconds late, "30 seconds left" is no longer true and not said
ASLEEP = 5 * 60         # so long after the end of a turn nobody is waiting for the word any more: the PC slept
FORGOTTEN = 30 * 60     # seconds a pause lasts at most
QUIET = 5 * 60          # and so long a pause keeps the call open
LONGEST = 2 * 3600 - 60 # TerpPilot hangs up after two hours without a word from the user


class Clock:
    """The test has one of its own that is faster."""
    now = staticmethod(time.monotonic)

    def wait(self, bell, seconds):
        bell.wait(seconds)


def lasting(seconds):
    """90 is "1 minute 30 seconds"."""
    s = max(0, round(seconds))
    return " ".join(f"{n} {one}{'s' * (n != 1)}" for n, one in ((s // 3600, "hour"), (s % 3600 // 60, "minute"), (s % 60, "second")) if n) or "0 seconds"


def number(x, low, high, wrong):
    """What stands in a step was written by a model, so it may be anything."""
    try:
        n = float(x)
    except (TypeError, ValueError, OverflowError):
        raise RuntimeError(wrong)
    if isinstance(x, bool) or not low <= n <= high:
        raise RuntimeError(wrong)
    return n


def people(who):
    """The names as they are called. A number stands for "Person 1" and so on."""
    if isinstance(who, (int, float, str)):
        n = number(who, 2, 30, "it takes 2 to 30 people, by name or as a number")
        if n % 1:
            raise RuntimeError("it takes 2 to 30 people, by name or as a number")
        return [f"Person {i}" for i in range(1, int(n) + 1)]
    if not isinstance(who, (list, tuple)) or not 2 <= len(who) <= 30:
        raise RuntimeError("it takes 2 to 30 people, by name or as a number")
    out = []
    for name in who:
        name = " ".join(re.sub(r"[^\w'. -]|_", " ", unicodedata.normalize("NFC", name if isinstance(name, str) else "").replace("\u2019", "'")).split())
        if not re.search(r"[^\W\d]", name) or len(name) > 30:
            raise RuntimeError("one of these is not a name I can call out")
        name = "You" if name.casefold() in ("me", "myself", "i", "you") else name[:1].upper() + name[1:]
        if name.casefold() in (x.casefold() for x in out):
            raise RuntimeError(f"{name} is in there twice. Give me two different names, so both know when it is their turn")
        out.append(name)
    return out


class Addon:
    DO = {"turns"}
    WHOLE = True                # capitals and commas say what is a name
    PROMPT = """
    {"do":"turns","act":"start","who":["Anna","Ben"],"each":120}  equal time to talk, called out: standup, panel, debate. Seconds. "who" may be a number; "total" instead of "each" is split
    {"do":"turns","act":"next"}  ends a turn early. Also "more" with "seconds" and "name", "away" with "name", "pause", "go", "left", "end"
    One time that rings once is timer. Ask when they gave no time. End with done and no expect.
    """

    def __init__(self, host):
        self.host, self.clock = host, Clock()
        self.bell = threading.Condition()       # the lock around everything below, and what wakes the thread early
        self.turn, self.thread, self.held = 0, None, None
        self.wait = []                          # who is still to come: [name, seconds]
        self.now = None                         # who is talking: [name, seconds]
        self.at, self.warned, self.took, self.on = 0.0, False, [], False         # at: when this turn, or the change before the next one, began
        self.gap = 5.0                          # seconds between two people

    # ---- the turns ---------------------------------------------------------------
    def over(self):
        """Nothing runs any more. The thread finds a new number, and goes."""
        with self.bell:
            self.turn += 1
            self.wait, self.now, self.held, self.on = [], None, None, False
            self.bell.notify_all()

    def past(self):
        """Seconds since this turn, or the change, began. It stands still in a pause."""
        return (self.clock.now() if self.held is None else self.held) - self.at

    def warn(self):
        """So long before the end it says that little is left. A short turn needs no warning."""
        long = self.now[1]
        return 30 if long >= 90 else 10 if long >= 30 else 0

    def run(self, turn):
        """The thread. It holds the lock while it looks and never while it speaks, so a stop does not wait for the voice."""
        try:
            while True:
                with self.bell:
                    say = self.look(turn)
                    if say is None:
                        return
                    if not isinstance(say, str):
                        self.clock.wait(self.bell, say)
                        continue
                self.host.say(say, exact=True)
        except Exception as e:                  # nobody would see it, and the turns would seem to run for ever
            self.host.log("ended", error=repr(e))
            with self.bell:
                if turn == self.turn:
                    self.over()

    def look(self, turn):
        """What to say now, or for how many seconds there is nothing to do. None when it is over."""
        if turn != self.turn or not self.on:
            return None
        if self.held is not None:
            left = self.held + FORGOTTEN - self.clock.now()
            return left if left > 0 else self.over()
        past = self.past()
        if self.now is None:                    # between two people
            if past < self.gap:
                return self.gap - past
            if past > self.gap + ASLEEP:
                return self.over()
            if self.host.waiting:               # host.say would keep it until the question is answered. Their time has not begun, so nobody loses any
                return .2
            self.now, self.at, self.warned = self.wait.pop(0), self.clock.now(), False
            name, long = self.now
            return f"{name}, {lasting(long)}. Go."
        name, long = self.now
        if past >= long:
            if past > long + ASLEEP:
                return self.over()
            return .2 if self.host.waiting else "Time. " + self.close_turn()
        ahead = self.warn()
        if ahead and not self.warned:
            if past < long - ahead:
                return long - ahead - past
            if self.host.waiting and past < long - ahead + LATE:
                return .2
            self.warned = True
            if past < long - ahead + LATE:
                return f"{ahead} seconds left."
        return long - past

    def close_turn(self):
        """This person is done. Gives back who comes next, or how it went."""
        name, _ = self.now
        self.took.append((name, self.past()))
        self.now, self.at, self.warned = None, self.clock.now(), False
        if self.held is not None:
            self.held = self.at
        if self.wait:
            return f"{self.wait[0][0]} {'are' if self.wait[0][0] == 'You' else 'is'} next."
        took = self.took
        self.over()
        return "That was everyone. " + self.sums(took)

    @staticmethod
    def sums(took):
        return ", ".join(f"{name} {lasting(s)}" for name, s in took) + "." if took else ""

    # ---- what the user asks for ----------------------------------------------------
    def serve(self, step, window):
        act = str(step.get("act") or "start")
        if act == "start":
            return self.start(step)
        with self.bell:
            if act not in ("next", "more", "away", "pause", "go", "left", "end"):
                raise RuntimeError(f"turns cannot {act[:40]}")
            if not self.on:
                raise RuntimeError("no turns are running")
            told = getattr(self, "do_" + act)(step)
            self.bell.notify_all()
            return told

    def start(self, step):
        who, wrong = people(step.get("who")), "a turn can last 10 seconds to an hour"
        gap = number(self.host.options["change"], 3, 60, "the option change of turns has to be 3 to 60 seconds")
        if step.get("each") is None and step.get("total") is None:
            raise RuntimeError("how long should each turn be?")
        if step.get("each") is not None:
            each = number(step["each"], 10, 3600, wrong)
        else:                                   # what the changes take comes off, or twelve minutes for six would be over late
            each = (number(step["total"], 1, LONGEST, wrong) - gap * (len(who) - 1)) / len(who)
            each = number(each // 5 * 5, 10, 3600, f"that is not enough for {len(who)} people: a turn can last 10 seconds to an hour")
        if each * len(who) + gap * len(who) > LONGEST:
            raise RuntimeError("that would be longer than two hours")
        with self.bell:
            told = " This replaces the turns that were running." * self.on
            self.over()
            self.wait, self.took, self.on, self.gap = [[n, each] for n in who], [], True, gap
            self.at = self.clock.now() + READY - gap
            self.thread = threading.Thread(target=self.run, args=(self.turn,), daemon=True, name="turns")
            self.thread.start()
        first = ", ".join(who[:-1]) + " and " + who[-1] if isinstance(step["who"], (list, tuple)) else f"{len(who)} people"
        return f"{first}, {lasting(each)} each.{told} It starts in {READY} seconds." + ("" if self.host.live else " No call is open, so you may only see it and not hear it.")

    def where(self):
        if self.now is None:
            return f"{self.wait[0][0]} next"
        return f"{self.now[0]}, {lasting(self.now[1] - self.past())} left"

    def do_next(self, step):
        """While nobody talks, the next one is called at once."""
        if self.now is None:
            self.at = (self.clock.now() if self.held is None else self.held) - self.gap
            return f"Still paused: {self.where()}." if self.held is not None else None
        return self.close_turn()

    def do_more(self, step):
        n = number(step.get("seconds"), 5, 1800, "I can add 5 seconds to 30 minutes")
        one = self.find(step["name"]) if step.get("name") else self.now
        if one is None:
            raise RuntimeError("nobody is talking right now. Say who gets more")
        if self.left_all() + n > LONGEST or one[1] + n > 3600:
            raise RuntimeError("that would be too long")
        one[1] += n
        if one is self.now and one[1] - self.past() > self.warn():
            self.warned = False
        return f"{lasting(n)} more for {one[0]}" + (f", {lasting(one[1] - self.past())} left." if one is self.now else ".")

    def left_all(self):
        return sum(s for _, s in self.wait) + (self.now[1] if self.now else 0) + self.gap * len(self.wait) + sum(s for _, s in self.took)

    def find(self, name):
        name = str(name).casefold().strip()
        name = "you" if name in ("me", "myself", "i") else name
        for one in ([self.now] if self.now else []) + self.wait:
            if one[0].casefold() == name:
                return one
        raise RuntimeError(f"{str(name)[:30]} is not among those who still talk")

    def do_away(self, step):
        one = self.find(step.get("name") or "")
        if one is self.now:
            return self.close_turn()
        self.wait.remove(one)
        if not self.wait and self.now is None:
            took = self.took
            self.over()
            return f"Left out {one[0]}. That was everyone. {self.sums(took)}".strip()
        return f"Left out {one[0]}. {self.where()}."

    def do_pause(self, step):
        if self.held is None:
            self.held = self.clock.now()
        return f"Paused: {self.where()}."

    def do_go(self, step):
        if self.held is None:
            return f"It is running: {self.where()}."
        self.at += self.clock.now() - self.held
        self.held = None
        return f"Going on: {self.where()}."

    def do_left(self, step):
        return f"{self.where()}." if self.now is None and len(self.wait) == 1 else f"{self.where()}. " + (f"Then {', '.join(n for n, _ in (self.wait if self.now else self.wait[1:]))}." if self.wait else "Nobody comes after that.")

    def do_end(self, step):
        took = self.took + ([(self.now[0], self.past())] if self.now else [])
        self.over()
        return f"Ended. {self.sums(took)}".strip()

    # ---- what TerpPilot asks ----------------------------------------------------------
    def quick(self, text, window):
        names = [x[0] for x in [*list(self.wait), self.now] if x] if self.on else ()
        step = spoken.quick(text, names)
        return dict(step, do="turns") if step else None

    def way_back(self, step):
        """What only looks leaves "undo that" to what was done before it."""
        return {} if step.get("act") == "left" else None

    def told(self, step):
        return dict(next="Next person", more="Gave more time", away="Left somebody out", pause="Paused the turns", go="Going on with the turns", left="Looked who comes next", end="Ended the turns").get(step.get("act"), "Equal turns")

    def around(self):
        with self.bell:
            return f"Turns to talk {'paused' if self.held is not None else 'running'}: {self.where()}" if self.on else ""

    def busy(self):
        return self.on

    def there(self):
        held = self.held
        return self.on and (held is None or self.clock.now() - held < QUIET)

    def stop(self):
        """Also called when the call ends. It says nothing: they asked for quiet."""
        self.over()

    def close(self):
        thread = self.thread
        self.over()
        if thread and thread is not threading.current_thread():
            thread.join(2)
