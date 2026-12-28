"""How long a question may stay open after nobody waits for it any more.

A dropped question normally ends within milliseconds. A program that is alive but says nothing never ends it, and everybody who has a question for the same brain
stands behind it for good. So it gets some patience from the moment it was dropped, and then the program is ended, once. line.py looks at the clock.
"""
import threading
import time


class Lease:
    """Of one question: open -> dropped -> killed, and over from any of them. Whoever asks next has a lease of their own, so an old one can do nothing to them."""

    def __init__(self, patience, clock=time.monotonic):
        self.patience, self.clock, self.state, self.since, self.lock = patience, clock, "open", None, threading.Lock()

    def drop(self):
        """Nobody waits for it any more. Only the first time counts: saying stop again must not begin the wait anew."""
        with self.lock:
            if self.state == "open":
                self.state, self.since = "dropped", self.clock()

    @property
    def overdue(self):
        return self.state == "dropped" and self.clock() - self.since >= self.patience

    def kill(self, how):
        """Ends the program with how(), if it is time. Says whether it did. The lock is held meanwhile, so that over() waits: the next question cannot begin in between and be hit by this."""
        with self.lock:
            if not self.overdue:
                return False
            self.state = "killed"
            how()
            return True

    def over(self):
        """The question has ended, whichever way. From here on nothing is killed for it."""
        with self.lock:
            if self.state != "killed":
                self.state = "over"
