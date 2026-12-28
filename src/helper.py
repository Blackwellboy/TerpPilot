"""The helper: a small, cheap or local model for the jobs that are only about a piece of text, if he set one up as [helper] in setup.toml. See parts.py.

Without it nothing here does anything, and each job goes to the model it always went to. With it, a job goes to the helper first. The program itself looks at what
comes back, and when nothing comes, or it is no use, the usual model is asked as if there were no helper. So it can cost a moment, but never an answer.

Only these are lent, because a slip shows at once or is caught here: tidying up what he dictated, summing up a page, a document or a video, finding a place in one,
the weather in his language, what his live chat is about. Not lent: changing a letter of his, looking for its mistakes, filling in a form, choosing what gets pressed,
his notifications, and comparing or briefing agents. There a small model's slip looks like an answer.
"""
import time

import brain
import parts
from pilot import Halt

REST = 120                      # seconds in which one that did not answer is not asked again: he would wait for it each time
READS = 24_000                  # letters that a model on his own PC is given at once, as in reader.py: it needs seconds to read


def on():
    return parts.now().get("helper") or None


def room(m):
    """How many letters it gets at once. What is longer goes to the usual model, whole."""
    long, slow = brain.holds(m)
    return min(long, READS) if slow else long


def mind(host, size):
    """Its conversation, if there is a helper, it is well, and so much text fits."""
    m = on()
    if not m or size > room(m):
        return None
    x = host.brain("help")
    if getattr(x, "of", m) != m:                # he chose another one meanwhile
        with x.lock:
            old, x.real = x.real, None
        x.rests = 0
        old and old.close()
    x.of = m
    return x if getattr(x, "rests", 0) <= time.monotonic() else None


def failed(host, x, e):
    """It did not answer. That is not his trouble, so it only stands in the log."""
    x.rests = time.monotonic() + REST
    host.log("note", text=f"the helper did not answer, the usual model does it: {e!r}"[:200])


def ask(host, text, fine, kind="fast", wanted=lambda: True, **more):
    """One job. fine: may this answer be used? kind: whose job it is without a helper. wanted: does he still want it?"""
    if x := mind(host, len(text) + len(more.get("over", ""))):
        try:
            got = x.ask(text, **more)
            if fine(got["final"].strip()):
                return got
            host.log("note", text="the helper's answer was no use, the usual model does it")
        except (Halt, brain.Refused):           # what it turned down is not put to another one, see brain.py
            raise
        except Exception as e:
            if getattr(x, "dropped", False) or not wanted():        # some brains call a dropped answer an error
                raise Halt() from e
            failed(host, x, e)
        if not wanted():
            raise Halt()
    return host.brain(kind).ask(text, **more)
