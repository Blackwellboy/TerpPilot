"""What is said and when, worked out before the first second runs. No clock and no voice in here, so all of it can be tested in no time.

Every moment is counted from the start of the whole set, never from the cue before it. So a voice that takes its time moves nothing, and round 30 is as punctual as round 1.
"""
from typing import NamedTuple

READY = 10              # seconds before the first round: "It starts in 10 seconds" is being said in them
COUNT = 3.5             # "Three, two, one." begins so long before the end, because saying it takes that long
SHORT, LONG = 10, 30    # a part shorter than SHORT gets no countdown, and work shorter than LONG no "Halfway": the cues would talk over each other
LATE = 1.5              # so many seconds late, "Go" is no longer true, and it says where they are instead
BREATH = ("Breathe in.", "Hold.", "Breathe out.", "Hold.")


class Part(NamedTuple):
    """One stretch of the set."""
    kind: str           # "ready", "work", "rest" or "breath"
    round: int
    at: float           # when it begins, in seconds from the start of the set
    long: float
    says: str = ""

    @property
    def end(self):
        return self.at + self.long


class Cue(NamedTuple):
    at: float           # when it is said
    until: float        # and after this it is not said any more
    text: str
    late: str = ""      # what is said instead when it comes more than LATE seconds late. {left} is how long the part still is


def lasting(seconds):
    """90 is "1 minute 30 seconds"."""
    s = max(1, round(seconds))
    return " ".join(f"{n} {one}{'s' * (n != 1)}" for n, one in ((s // 3600, "hour"), (s % 3600 // 60, "minute"), (s % 60, "second")) if n)


def line(pieces):
    """(kind, round, long, says) one after the other, each with the moment it begins."""
    out, at = [], 0.0
    for kind, n, long, says in pieces:
        if long:
            out.append(Part(kind, n, at, long, says))
            at += long
    return out


def rounds(n, work, rest):
    """Nobody needs the rest after the last round."""
    out = [("ready", 1, READY, "")]
    for i in range(1, n + 1):
        out += [("work", i, work, "Last round. Go." if i == n > 1 else f"Round {i} of {n}. Go."), ("rest", i, rest if i < n else 0, f"Rest, {lasting(rest)}.")]
    return line(out)


def breaths(n, counts):
    return line([("ready", 1, READY, "")] + [("breath", i, long, says) for i in range(1, n + 1) for long, says in zip(counts, BREATH)])


def cues(parts):
    """Everything that is said, in order."""
    out, last = [], parts[-1]
    for p in parts:
        if p.kind == "breath":
            out.append(Cue(p.at, p.at + 1, p.says))         # late, it would only confuse: the next one is seconds away
        elif p.says:
            out.append(Cue(p.at, p.at + p.long / 2, p.says, f"{'Rest' if p.kind == 'rest' else f'Round {p.round} of {last.round}'}, {{left}} left."))
        if p.kind == "work" and p.long >= LONG:
            out.append(Cue(p.at + p.long / 2, p.at + p.long / 2 + LATE, "Halfway."))
        if p.kind != "breath" and p.long >= SHORT:
            out.append(Cue(p.end - COUNT, p.end - COUNT + 1, "Three, two, one."))
    return out + [Cue(last.end, last.end + 60, "Done. That was the last round.")]


def due(cues, at):
    """What to say at this moment, how many cues are over with it, and how long until there is something to do again (0: now).
    Of several that are due only the newest counts: a voice that was held up says where they are, and not everything it missed."""
    n = sum(c.at <= at for c in cues)
    if n and at <= cues[n - 1].until:
        c = cues[n - 1]
        if at - c.at <= LATE or not c.late:
            return c.text, n
        return c.late, n
    return "", n
