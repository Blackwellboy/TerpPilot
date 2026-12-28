"""Looking at a window before and after. Press: what came of the last thing that was pressed. Watch: waits until something in a window has happened.
Both only compare and pass on. What they find can never approve anything."""
from __future__ import annotations

import re
import time
from collections.abc import Callable
from itertools import count

from .core import Halt, Row, Screen, Step, Trouble, cut, flat, quote


def clean(text: str) -> str:
    from . import words
    return words.clean(text)


def row_of(s: Screen, id: int | None) -> Row | None:
    return None if id is None else next((r for r in s.rows if r.id == id), None)


def text_of(s: Screen) -> str:
    """Everything that can be read in it, a line for each control."""
    return "\n".join(f"{r.label} {r.value}".strip() for r in s.rows if r.label or r.value)


def looks_of(s: Screen) -> dict[int, str]:
    return {r.id: r.looks for r in s.rows}


# Words that say no, in what came up. A wrong guess costs one more look, never a wrong step.
WRONG = re.compile(r"""\b(?:errors?|invalid|incorrect|wrong|fail(?:ed|ure|s)?|denied|expired|rejected|declined|unavailable|unable to|required|mandatory|missing|cannot|(?:can|could|did|does|do|is|was|were|has|have|must|may|should)(?:n['’]t| not)|not (?:yet |been )?(?:\w+ed|sent|found|possible|valid|a valid)|too (?:long|short|large|big|small|many|few|weak)|already (?:taken|exists?|in use|used|booked)|must (?:be|have|contain|match)|has to be|try again|(?:log|sign) in (?:again|to|first)|please (?:enter|select|choose|fill|check|provide|correct|add|pick|tick|specify|complete)|no longer|no such|not permitted|fehler\w*|ungültig\w*|erforderlich|fehlgeschlagen|bitte (?:geben|wählen|füllen)|pflichtfeld|obligatori[oa]s?|inválid[oa]s?|erreurs?|invalides?|obligatoires?|échoué\w*|errore|obbligatori[oa]|verplicht|ongeldig\w*|obrigatóri[oa])\b""", re.I)
FINE = re.compile(r"\b(?:no|0|zero|without(?: any)?)\s+(?:\w+\s+)?(?:errors?|problems?|failures?|issues?)\b", re.I)
WAITS = re.compile(r"\W*(?:please wait|one moment|(?:loading|saving|sending|submitting|uploading|processing|working|verifying|checking|posting|updating|deleting|creating|connecting|publishing|signing in|placing)(?: (?!was|is|done)[\w'’]+){0,4})\s*(?:\.{2,3}|…)\W*", re.I)
# Twice is not the same as once, even when the first press can be seen to have done something.
COMMITS = re.compile(r"\b(?:save|add|create|send|submit|post|publish|book|order|pay|buy|confirm|register|sign up|upload|import|apply|insert|duplicate|delete|remove|invite|reply|share)\b", re.I)
HARMLESS = re.compile(r"\b(?:more|next|previous|back|forward|open|show|view|expand|collapse|menu|refresh|reload|search|close|dismiss|cancel|play|pause|zoom|scroll)\b", re.I)
SILENT = re.compile(r"\b(?:copy|play|pause|mute|unmute|next|previous|volume|print|refresh|reload|bold|italic|underline)\b", re.I)
FILE_BUSY = re.compile(r"not saved[.:!] (?:the )?file (?:is|was) (?:busy|locked|in use)[.!]?(?: (?:please )?(?:press save|try) again[.!]?)?", re.I)


def bad(t: str) -> bool:
    """Does it read like a no?"""
    return bool(WRONG.search(FINE.sub(" ", t)))


class Press:
    """The last thing that was pressed, and the window right before it. A press can go nowhere without a word: something lies over the button, the form says
    no, a message comes up, the page is not ready. This is found by comparing, and costs no question to a brain. What came up is passed on word for word."""

    def __init__(self, step: Step, row: Row | None, s: Screen):
        self.step, self.kind, self.key, self.title, self.url, self.asked = step, row.kind if row else None, s.key, s.title, s.url, s.dialog is not None
        path = step.get("path")
        self.name = cut(flat(row.name if row else str(path[-1]) if step.act == "menu" and isinstance(path, list) and path else str(step.get("keys") or "")), 60)
        self.looks, self.words = looks_of(s), {t.lower() for t in self._texts(s)}
        self.written = [w for r in s.rows if r.holds_text and len(w := flat(r.value).lower()) > 2]
        self.edited = False             # something was written since, so the same press again is a new one
        self.doubt = False              # the brain said it was done, and the window did not show it
        self.told: set[str] = set()     # what was passed on already
        self.no: str | None = None      # the last thing that read like a no
        self.silent, self.commits = bool(SILENT.search(self.name)), bool(COMMITS.search(self.name))
        self.save = self._save_target(s, row) if step.act == "click" and row and self.kind == "button" else None
        self.busy_status: tuple | None = None

    @staticmethod
    def _shape(r: Row) -> tuple:
        # Keep fields separate: "Name|ID" + "Kim" must not equal "Name" + "ID|Kim".
        if r.kind == "progress":
            return (r.id, r.kind, r.label)
        return (r.id, r.kind, r.label, r.value, r.selected, r.enabled,
                r.hint, r.secret, r.web, r.url, r.options)

    @classmethod
    def _save_target(cls, s: Screen, row: Row) -> tuple | None:
        if (not re.fullmatch(r"save(?: changes| file| sign-up)?", flat(row.name), re.I)
                or s.is_browser or s.url or row.web or row.secret or not row.enabled or s.dialog is not None
                or s.partial or hasattr(s, "bare")):
            return None
        return (s.key, s.pid, s.app, s.title, row.id,
                tuple(cls._shape(r) for r in s.rows))

    def reported_busy_file(self) -> bool:
        return any(FILE_BUSY.fullmatch(message) for message in self.told)

    def refused_save(self, s: Screen, row: Row | None) -> bool:
        """A new, still visible status, not a field value or another page."""
        current = self._save_target(s, row) if row else None
        if not (self.save and current and self.no and FILE_BUSY.fullmatch(self.no)
                and self._fresh(s) == [self.no] and self.complaint(s) == self.no
                and current[:5] == self.save[:5]):
            return False
        # Exactly one status row may have become the complaint. Every other
        # row, including account text, must keep its identity and exact fields.
        statuses = [r for r in s.rows
                    if r.kind == "text" and flat(r.label or r.value) == self.no]
        if len(statuses) != 1:
            return False
        shape = self._shape(statuses[0])
        initial = {x[0]: x for x in self.save[5]}
        if shape[0] in initial and initial[shape[0]][1] != "text":
            return False
        if self.busy_status is not None and shape != self.busy_status:
            return False
        status = shape[0]
        if (tuple(x for x in current[5] if x[0] != status)
                != tuple(x for x in self.save[5] if x[0] != status)):
            return False
        self.busy_status = shape
        return True

    @staticmethod
    def _texts(s: Screen) -> list[str]:
        return [t for r in s.rows if r.kind == "text" and (t := flat(r.label or r.value))]

    def _fresh(self, s: Screen) -> list[str]:
        seen, out = set(self.words), []
        for t in self._texts(s):
            if t.lower() not in seen:
                seen.add(t.lower())
                out.append(t)
        return out

    def moved(self, s: Screen) -> bool:
        """Did anything in the window become different?"""
        return s.key != self.key or s.title != self.title or s.url != self.url or (s.dialog is not None) != self.asked or looks_of(s) != self.looks or bool(self._fresh(s))

    def busy(self, s: Screen) -> bool:
        """Does it say itself that it is not finished yet?"""
        return s.key == self.key and any(WAITS.fullmatch(t) for t in self._fresh(s))

    def dialog(self, s: Screen) -> str | None:
        """A dialog that was not there before, in its own words."""
        if s.dialog is None or s.key == self.key and self.asked:
            return None
        return cut(flat(" ".join(s.dialog)) or flat(s.title), 300)

    def complaint(self, s: Screen) -> str | None:
        """What came up and reads like a no, or like a question. None if there is so much new that it is another page."""
        if d := self.dialog(s):
            return d if bad(d) or "?" in d else None
        new = self._fresh(s)
        if s.key != self.key or s.url != self.url or len(new) > 14:
            return None

        def hit(t: str) -> bool:
            k = t.lower()               # the user's own words, now shown as a message or in a list, can say "wrong" as well
            if len(t) > 240 or any(k in w and (2 * len(k) > len(w) or len(k) > 11) for w in self.written):
                return False
            for w in self.written:
                k = k.replace(w, " ")
            return bad(k)
        hits = [t for t in new if hit(t)]
        return cut(" / ".join(hits[:2]), 300) if hits else None

    def again(self, step: Step, row: Row | None, s: Screen) -> bool:
        """The same control once more, although nobody knows what came of the first time?"""
        if self.edited or s.key != self.key or step.act != self.step.act or HARMLESS.search(self.name):
            return False
        if step.act == "click":
            return self.kind == "button" and row is not None and row.kind == "button" and cut(flat(row.name), 60) == self.name and step.id == self.step.id
        return step.act == "menu" and step.get("path") == self.step.get("path")


# Only a request from the user can set up a repeating notification. A model
# reply or a guest may still ask for a normal one-time watch.
_LEAD = r"(?:please |could you |can you |would you |i want you to |i need you to )*"
_UNTIL = r"(?:until|till) i (?:tell you to |ask you to |say |press )?(?:stop|quit|pause|enough)"
_EACH = re.compile(_LEAD + r"(?:(?:tell me|notify me|let me know) (?:every time|whenever) this window (?:says|shows|reads) (.+?)(?: " + _UNTIL + r")?"
                   r"|keep (?:watching|checking|monitoring) this window for (.+?) " + _UNTIL + r")[.!?]*", re.I)
_SUSTAINED = re.compile(_LEAD + r"(?:keep (?:on )?(?:watching|checking|monitoring|handling|managing|an eye on)"
                        r"|check|watch|monitor|handle|manage|look after|supervise|take care of|run)\b", re.I)
_DURATION = re.compile(r"\b(?:" + _UNTIL + r"|while i(?:'m| am) (?:away|gone|out|asleep)|continuously|indefinitely|forever)\b", re.I)


def ongoing(text: str) -> str | None:
    """A literal phrase to watch, an empty string to ask for one, or a different request."""
    text = flat(text).replace("’", "'")
    if m := _EACH.fullmatch(text):
        words = (m[1] or m[2]).strip()
        if (words[:1], words[-1:]) in (('"', '"'), ("“", "”"), ("'", "'")):
            words = words[1:-1].strip()
        elif re.search(r"\b(?:then|and (?:click|play|run|open|send|close|press)|until|till|while|for (?:the next )?(?:\d+|a|an|one|two|three|five|ten) (?:seconds?|minutes?|hours?))\b", words, re.I):
            return ""
        return words if 0 < len(words) <= 100 and clean(words) else ""
    if _SUSTAINED.match(text) and _DURATION.search(text) and re.search(r"\b(?:sessions?|agents?|chats?|threads?|windows?|screen|errors?|alerts?)\b", text, re.I):
        return ""
    return None


class Watch:
    """Looks at one window now and then until something in it has happened. It only looks: nothing is ever pressed.

    look() -> ("nothing", ""), ("happened", "Firefox now says “Ready”") or ("lost", why). Call it every few seconds, never on the thread of the window.
    A repeat watch can report another occurrence after the text clears. All watches end on "lost"."""
    PAUSE = 10.0                        # seconds between two long looks at a window too large for a short one
    MOST = 6 * 3600
    _ids = count(1)

    def __init__(self, s: Screen, shows: str | None = None, gone: str | None = None, *, repeat: bool = False):
        """`shows`, `gone`: words that will be there, or not be there any more. Neither: the one progress bar in this window that is still moving."""
        # An already read window identifies the requested tab. An unread
        # window first gets its identity from the short registration read.
        known = repeat and bool(s.rows)
        self.tab = self._tab(s) if known else None
        self.screen, self.app, self.key, self.shows, self.gone = s.twin(), s.app, s.key, shows, gone
        if restrict := getattr(self.screen, "watch_only", None):
            restrict()
        self.acc = getattr(s, "acc", None)
        self.repeat, self.pid, self.bundle = repeat, s.pid, s.bundle
        if repeat and (not shows or gone is not None or not self._same_window()):
            raise Trouble("For repeated alerts, choose words in one app window outside the browser")
        self.id, self.since, self.whole = next(self._ids), time.monotonic(), time.monotonic()
        self.missed = self.sure = 0
        self.bar: int | None = None
        self.progress = ""
        s = self.screen
        s.read()
        if repeat:
            if not known:
                self.tab = self._tab(s)
            self._check_start()
        if s.partial:
            s.read_all()
            if repeat:
                self._check_start()
        if shows is not None:
            if not clean(shows):
                raise Trouble("say which words will show up")
            self.present = self.there(shows, s)
            if repeat:
                if s.partial and not self.present:
                    raise Trouble("I can't read the whole window to start watching")
                self.what = f"Each time “{cut(shows, 40)}” appears in {self.app}"
                return
            if self.present:
                raise Trouble(f"the window already says {quote(shows)}")
            self.what = f"“{cut(shows, 40)}” in {self.app}"
        elif gone is not None:
            if not clean(gone) or not self.there(gone, s):
                raise Trouble(f"the window does not say {quote(gone)} now")
            self.what = f"“{cut(gone, 40)}” to go from {self.app}"
        else:
            bars = [r for r in s.rows if r.kind == "progress" and r.value != "100%"]
            if len(bars) != 1:
                raise Trouble(f"there are {len(bars)} progress bars in {self.app}" if bars else f"I see no progress bar in {self.app}")
            self.bar, self.progress = bars[0].id, bars[0].value
            self.what = f"{cut(bars[0].label, 40) or 'the progress bar'} in {self.app}"

    def there(self, want: str, s: Screen, current: Callable[[], bool] | None = None) -> bool:
        """One-time watches compare consecutive words. Recurring alerts keep literal punctuation."""
        def literal(text: str) -> str:
            return flat(text).replace("’", "'").casefold()

        if self.repeat:
            phrase = re.compile(r"(?<!\w)" + re.escape(literal(want)) + r"(?!\w)")
        else:
            words = f" {clean(want)} "
        for r in s.rows:                # of a long text, such as the log in a terminal, the end counts. What stands in a field was written by the user
            if r.secret:
                continue
            if r.kind == "area" and current and not current():
                raise Halt()
            value = "" if r.kind == "field" else s.whole(r)[-6000:] if r.kind == "area" else r.value
            if self.repeat:
                if phrase.search(literal(f"{r.label} {value}")):
                    return True
            elif words in f" {clean(r.label)} {clean(value)} ":
                return True
        return False

    def same(self, o: "Watch") -> bool:
        return (self.key, self.shows, self.gone, self.bar, self.repeat) == (o.key, o.shows, o.gone, o.bar, o.repeat)

    def withheld(self, present: bool = False) -> None:
        """The lock screen came up before this notification could be shown.
        Require fresh confirmation on unlock instead of delivering stale text."""
        self.present, self.sure = present, 0

    @staticmethod
    def _tab(s: Screen) -> object | None:
        # Native windows can host multiple terminal sessions. AT-SPI's
        # accessible survives reordering. Row numbers need not.
        tabs = [r for r in s.rows if r.kind == "tab"]
        selected = [r for r in tabs if r.selected]
        if not tabs:
            return None
        if len(selected) != 1:
            raise Trouble("I can't tell which tab to watch")
        identify = getattr(s, "tab_identity", None)
        tab = identify() if identify else selected[0].id
        if tab is None:
            raise Trouble("I can't identify the selected tab")
        return tab

    def _same_tab(self) -> bool:
        try:
            return self.tab == self._tab(self.screen)
        except Trouble:
            return False

    def _same_window(self) -> bool:
        s = self.screen
        return (not s.is_browser and not s.url and s.pid > 0
                and getattr(s, "acc", None) == self.acc
                and (s.key, s.pid, s.bundle) == (self.key, self.pid, self.bundle))

    def _check_start(self) -> None:
        if not self._same_window() or not self._same_tab():
            raise Trouble("The original window or tab changed before I could start watching")

    def _again(self, current: Callable[[], bool] | None) -> tuple[str, str]:
        """Two clear readings to rearm, two positive readings to notify.
        Missing text in a partial reading never proves the old alert cleared."""
        s = self.screen
        if not self._same_window():
            return "lost", "I stopped watching because the original window changed"
        if not self._same_tab():
            return "lost", "I stopped watching because the original tab changed"
        present = self.there(self.shows, s, current)
        if present == self.present or not present and s.partial:
            self.sure = 0
        else:
            self.sure += 1
            if self.sure >= 2:
                self.present, self.sure = present, 0
                if present:
                    return "happened", f"{self.app} now says “{cut(self.shows, 60)}”"
        return "nothing", ""

    def _open(self, s: Screen, current: Callable[[], bool] | None) -> bool:
        """Is it still undecided after a short look?"""
        return not self.there(self.shows, s, current) if self.shows is not None else not self.there(self.gone, s) if self.gone is not None else row_of(s, self.bar) is None

    def look(self, current: Callable[[], bool] | None = None) -> tuple[str, str]:
        s = self.screen
        if self.repeat and not self._same_window():
            return "lost", "I stopped watching because the original window changed"
        if not self.repeat and time.monotonic() - self.since > self.MOST:
            return "lost", f"I stopped waiting for {self.what} after six hours"
        try:
            if current and not current():
                raise Halt()
            s.read()
            if current and not current():
                raise Halt()
            if self.repeat and (not self._same_window() or not self._same_tab()):
                return "lost", "I stopped watching because the original window or tab changed"
            # In a large window the ordinary look ends before all of it was read. Then a long one now and then, and at once to be sure of something.
            if s.partial and self._open(s, current):
                if not self.sure and time.monotonic() - self.whole < self.PAUSE:
                    return "nothing", ""
                if current and not current():
                    raise Halt()
                self.whole = time.monotonic()           # also after one that failed, the next waits its turn
                s.read_all()
                if current and not current():
                    raise Halt()
            if self.repeat:
                result = self._again(current)
                self.missed = 0
                return result
            self.missed = 0
        except Halt:
            self.sure = 0
            return "nothing", ""
        except Exception:                               # whatever a window does while it closes
            if getattr(s, "private_now", False):
                return "lost", "I stopped watching because the window became private"
            self.missed, self.sure = self.missed + 1, 0
            return ("lost", f"I can't see {self.app} any more, so I don't know whether it finished") if self.missed > 4 else ("nothing", "")
        done = None
        if self.shows is not None:
            if self.there(self.shows, s):
                done = f"{self.app} now says “{cut(self.shows, 60)}”"
        elif s.partial and (self.gone is not None or row_of(s, self.bar) is None):      # what is missing may only not have been read
            self.sure = 0
            return "nothing", ""
        elif self.gone is not None:
            if not self.there(self.gone, s):
                done = f"“{cut(self.gone, 60)}” is gone from {self.app}"
        elif b := row_of(s, self.bar):
            self.progress = b.value
            if b.value == "100%":
                done = f"It's done in {self.app}"
        else:                                           # cancelled looks the same
            n = re.match(r"\d+", self.progress)
            done = f"The progress bar in {self.app} is gone" + (f". It was at {self.progress}" if self.progress else "") + (". That looks finished, but have a look" if not n or int(n[0]) > 80 else ". Please check it")
        self.sure = self.sure + 1 if done else 0        # twice in a row, or a window that is just being drawn anew would count
        return ("happened", done) if done and self.sure > 1 else ("nothing", "")
