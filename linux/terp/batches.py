"""Bounded planner credit for an explicit request with a visible, increasing count."""
import re

from . import fields

# Only direct, single jobs. A number in a title, search or quoted instruction
# is not a request to keep working. No inference from page or selection numbers.
_JOB = re.compile(r"(?:please )?(?:(?:can|could|would|will) you (?:please )?)?"
                  r"(?:(?:finish|continue|keep) )?(render(?:ing)?|scan(?:ning)?|review(?:ing)?) "
                  r"(?:all (?:of )?)?(?:the )?([1-9][0-9]{0,7}) (layer|frame|page|row|file|document)s?[.!?]?")
_RESULT = {"render": "rendered", "review": "reviewed", "scan": "scanned"}


class Batch:
    @classmethod
    def start(cls, goal, screen):
        match = _JOB.fullmatch(" ".join(goal.casefold().split()))
        if match and screen and not screen.partial:
            action, number, unit = match.groups()
            return cls(screen, "scan" if action == "scanning" else action.removesuffix("ing"), number, unit)

    def __init__(self, screen, action, number, unit):
        self.window, self.url = fields.target(screen), screen.url
        self.unit, self.total = unit, int(number)
        self.report = re.compile(rf"{_RESULT[action]} {unit}s? #?([0-9]{{1,8}})(?:(?: of | */ *)([0-9]{{1,8}}))?[.!]?")
        self.controls = {"adjust", "next", "advance", f"next {unit}", f"{action} next {unit}"}
        self.current = self.read(screen)
        self.high, self.last = max(0, self.current or 0), 0
        self.known = self.current is not None
        self.prompted = 0

    def same(self, screen):
        return bool(screen and fields.target(screen) == self.window and screen.url == self.url)

    def target(self, screen, row):
        if (not self.same(screen) or screen.partial or screen.dialog is not None
                or not row or row.secret or not row.enabled or sum(r.id == row.id for r in screen.rows) != 1):
            return None
        identity = screen.row_identity(row.id) if hasattr(screen, "row_identity") else None
        return row.id, row.kind, row.label, row.hint, row.value, row.url, row.selected, identity

    def read(self, screen):
        """None for no matching report. A conflicting report must never earn a turn."""
        if not self.same(screen) or screen.partial or screen.dialog is not None:
            return None
        seen = set()
        for row in screen.rows:
            if row.kind in ("text", "status") and (m := self.report.fullmatch(" ".join(row.label.casefold().split()))):
                seen.add((int(m[1]), int(m[2]) if m[2] else None))
        if not seen:
            return None
        if len(seen) == 1:
            n, total = seen.pop()
            if n <= self.total and total in (None, self.total):
                return n
        return -1

    def observe(self, screen, turn, control):
        old, self.current = self.current, self.read(screen)
        self.known |= self.current is not None
        if (control in self.controls and old is not None and old >= 0
                and self.current == old + 1 and self.current > self.high):
            self.high, self.last = self.current, turn

    def gap(self):
        if self.known and self.current != self.total:
            if self.current is None or self.current < 0:
                return "I couldn't verify a single count for the requested total in the original window."
            return f"The window shows {self.unit} {self.current} of {self.total}. I couldn't verify the rest."
