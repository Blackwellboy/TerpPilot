"""Bounded planner credit for an explicit request with a visible, increasing count."""
import re

from . import fields

# Only direct, single jobs. A number in a title, search or quoted instruction
# is not a request to keep working. No inference from page or selection numbers.
_JOB = re.compile(r"(?:please )?(?:(?:can|could|would|will) you (?:please )?)?"
                  r"(?:(?:finish|continue|keep) )?(render(?:ing)?|scan(?:ning)?|review(?:ing)?) "
                  r"(?:(another |(?:the )?next )|(?:all (?:of )?)?(?:the )?)([1-9][0-9]{0,7}) "
                  r"(more )?(layer|frame|page|row|file|document)s?[.!?]?")
_RESULT = {"render": "rendered", "review": "reviewed", "scan": "scanned"}


class Batch:
    @classmethod
    def start(cls, goal, screen):
        match = _JOB.fullmatch(" ".join(goal.casefold().split()))
        if match and screen:
            action, relative, number, more, unit = match.groups()
            return cls(screen, "scan" if action == "scanning" else action.removesuffix("ing"), number, unit, bool(relative or more))

    def __init__(self, screen, action, number, unit, relative=False):
        self.window, self.url = fields.target(screen), screen.url
        self.browser, self.tab = screen.is_browser, self.selected_tab(screen)
        self.unit, self.total = unit, int(number)
        self.report = re.compile(rf"{_RESULT[action]} {unit}s? #?([0-9]{{1,8}})(?:(?: of | */ *)([0-9]{{1,8}}))?[.!]?")
        self.amount_first = re.compile(rf"{_RESULT[action]} ([0-9]{{1,8}})(?: of | */ *)([0-9]{{1,8}}) {unit}s?[.!]?")
        self.source = None
        self.controls = {"adjust", "next", "advance", f"next {unit}", f"{action} next {unit}"}
        # A relative request has one starting point. Neither a later redraw
        # nor a second press can establish a different baseline or capacity.
        first = self._report(screen)
        self.starting = (first or (-1, None)) if relative else None
        if self.starting and self.starting[0] >= 0:
            self.total += self.starting[0]
        self.current = self._checked(first)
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

    def _report(self, screen):
        """None for no matching report. A conflicting report must never earn a turn."""
        if not self.same(screen):
            return None
        # A chat message elsewhere can say exactly "Rendered layer 12".
        # Keep the accessible that reported progress, not its changing text.
        seen = []
        identify = getattr(screen, "row_identity", None)
        for row in screen.rows:
            if row.kind not in ("text", "status"):
                continue
            label = " ".join(row.label.casefold().split())
            if m := self.report.fullmatch(label) or self.amount_first.fullmatch(label):
                identity = identify(row.id) if identify else row.id
                if identity is None:
                    return -1, None
                seen.append(((identity, row.kind, row.hint), int(m[1]), int(m[2]) if m[2] else None))
        if not seen:
            return None
        # An incomplete view can expose a counter but may hide a conflicting one.
        if len(seen) == 1 and not screen.partial and screen.dialog is None:
            source, n, capacity = seen[0]
            if self.source is None:
                self.source = source
            if self.source == source:
                return n, capacity
        return -1, None

    def _checked(self, report):
        if self.starting and self.starting[0] < 0:
            return -1
        if report is None:
            return None
        n, capacity = report
        if self.starting:
            start, original = self.starting
            if n < start or capacity != original or capacity is not None and capacity < self.total:
                return -1
        elif capacity not in (None, self.total):
            return -1
        return n if n <= self.total else -1

    def read(self, screen):
        return self._checked(self._report(screen))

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
