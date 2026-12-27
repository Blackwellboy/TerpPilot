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
        if match and screen:
            action, number, unit = match.groups()
            return cls(screen, "scan" if action == "scanning" else action.removesuffix("ing"), number, unit)

    def __init__(self, screen, action, number, unit):
        self.window, self.url = fields.target(screen), screen.url
        self.browser, self.tab = screen.is_browser, self.selected_tab(screen)
        self.unit, self.total = unit, int(number)
        self.report = re.compile(rf"{_RESULT[action]} {unit}s? #?([0-9]{{1,8}})(?:(?: of | */ *)([0-9]{{1,8}}))?[.!]?")
        self.controls = {"adjust", "next", "advance", f"next {unit}", f"{action} next {unit}"}
        self.current = self.read(screen)
        self.high, self.last = max(0, self.current or 0), 0
        self.known = self.current is not None
        self.prompted = 0

    @staticmethod
    def selected_tab(screen):
        if screen.is_browser and sum(r.kind == "tab" and not r.web and r.selected is True for r in screen.rows) == 1:
            identify = getattr(screen, "tab_identity", None)
            return identify() if identify else None

    def same(self, screen):
        # A different tab may have the very same title, URL and row numbers.
        return bool(screen and fields.target(screen) == self.window and screen.url == self.url
                    and screen.is_browser == self.browser
                    and (not self.browser or self.url and self.tab is not None and self.selected_tab(screen) == self.tab))

    def target(self, screen, row):
        if (not self.same(screen) or screen.partial or screen.dialog is not None
                or not row or row.secret or not row.enabled or sum(r.id == row.id for r in screen.rows) != 1):
            return None
        identify = getattr(screen, "row_identity", None)
        identity = identify(row.id) if identify else None
        if identify and identity is None:
            return None
        return row.id, row.kind, row.label, row.hint, row.value, row.url, row.selected, identity

    def read(self, screen):
        """None for no matching report. A conflicting report must never earn a turn."""
        if not self.same(screen):
            return None
        seen = set()
        for row in screen.rows:
            if row.kind in ("text", "status") and (m := self.report.fullmatch(" ".join(row.label.casefold().split()))):
                seen.add((int(m[1]), int(m[2]) if m[2] else None))
        if not seen:
            return None
        # An incomplete view can expose a counter but may hide a conflicting one.
        if len(seen) == 1 and not screen.partial and screen.dialog is None:
            n, total = seen.pop()
            if n <= self.total and total in (None, self.total):
                return n
        return -1

    def observe(self, screen, turn, control):
        old, self.current = self.current, self.read(screen)
        self.known |= self.current is not None
        if (control in self.controls and old is not None and old >= 0
                and self.current == old + 1 and self.current > self.high):
            self.last = turn
        # A jump is evidence of where we have been, even when it earns no turn.
        if self.current is not None:
            self.high = max(self.high, self.current)

    def gap(self):
        if self.known and self.current != self.total:
            if self.current is None or self.current < 0:
                return "I couldn't verify a single count for the requested total in the original window."
            return f"The window shows {self.unit} {self.current} of {self.total}. I couldn't verify the rest."
