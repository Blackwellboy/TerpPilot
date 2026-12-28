"""What the user wants remembered: short facts, in their own words. Never a password, a key or a card number."""
from __future__ import annotations

import difflib
import re
import unicodedata
from typing import Any, Callable

from ..core import Trouble, cut, flat, quote
from .hush import secret
from .store import Store

MOST, LONG, ROOM = 200, 400, 2500               # notes, letters of one, letters of all that a brain gets
SMALL = set("the a an my your his her their our i me you he she we they user user's is are was were am be has have had that this it its to of for in on at and or with about note notes fact memory please".split())


def plain(text: str) -> str:
    text = "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c)).replace("’", "'")
    return " ".join(re.sub(r"[^\w' ]+", " ", text).split())


def same(a: str, b: str) -> bool:
    """The same with its accents and signs too, which plain() leaves out: "C" is not "C++", and "rose" is not "rosé"."""
    a, b = (unicodedata.normalize("NFKC", flat(t).casefold()).replace("’", "'").rstrip(" .!") for t in (a, b))
    return a == b


def stem(w: str) -> str:
    w = w.removesuffix("'s")
    return w[:-3] + "y" if w.endswith("ies") and len(w) > 4 else w[:-1] if w.endswith("s") and not w.endswith("ss") and len(w) > 3 else w


def about(text: str) -> set[str]:
    """The words that say what it is about."""
    return {stem(w) for w in plain(text).split() if w not in SMALL}


# Things there can only be one of: a new fact takes the place of the old one. Not "my wife is": "Ana" and "allergic to nuts" are two facts.
ONE = r"(?:name|birthday|address|phone number|number|email|city|time ?zone|handle|username)"
STATE = r"(?!(?:not|no|never|closed|open|down|broken|full|empty|gone|on|off|late|busy|too|very|so|only|also|always|usually|already|really)\b)"
TOPICS = [re.compile(x) for x in (r"my (.+?)(?:'s name is|'s called| is called| is named) ", r"(call me|my name is|i'm called|i am called) ", r"(i live) (?:in|at) (?!home\b)", r"(i work) (?:at|for) (?!home\b|least\b|\d)",
                                  rf"my ((?:[\w']+ )*{ONE}) is {STATE}", rf"my ((?:favou?rite|default|usual|main) .+?) (?:is|are) {STATE}")]


def topic(note: str) -> tuple | None:
    said = re.sub(r"^(?:the )?user (live|work)s ", r"i \1 ", re.sub(r"^(?:the )?user's ", "my ", plain(note))) + " "
    for n, rule in enumerate(TOPICS):
        if m := rule.match(said):
            return n, "" if n == 1 else m[1].removesuffix("'s name")
    return None


class Notes:
    def __init__(self, store: Store | None = None, keep: Callable = lambda back: None):
        self.store, self.keep, self.changed = store or Store(), keep, lambda: None
        self._stamp, self._kept = (), []

    @staticmethod
    def _clean(d: Any) -> list[str]:
        return [n for n in d if isinstance(n, str) and n.strip()] if isinstance(d, list) else []

    def all(self) -> list[str]:
        """The oldest first."""
        stamp = self.store.stamp("notes")
        if stamp != self._stamp or "notes" in self.store.shut:
            self._kept, self._stamp = self._clean(self.store.load("notes", [])), stamp
        return list(self._kept)

    def _change(self, do: Callable[[list[str]], list[str]]) -> None:
        self.store.change("notes", [], lambda d: do(self._clean(d)))
        self._stamp = ()
        self.changed()

    def _put(self, back: list[str], out: list[str] = []) -> None:
        def put(current):
            kept = [n for n in current if n not in out]
            incoming = [n for n in back if n not in current]
            topics = {topic(n) for n in incoming} - {None}
            if (any(n not in current for n in out) or len(kept) + len(incoming) > MOST
                    or topics and any(topic(n) in topics for n in kept)):
                raise Trouble("My notes changed in the meantime. I left the newer notes alone.")
            return kept + incoming

        self._change(put)

    def add(self, note: Any) -> str:
        n = flat("".join(c if c.isprintable() else " " for c in str(note or "")))
        if not n:
            raise Trouble("there is nothing to remember")
        if secret(n):
            raise Trouble("that looks like a password, a key or a card number, and I never keep those")
        if len(n) > LONG:
            raise Trouble(f"that is too long to remember. {LONG} letters is the most")
        had = self.all()
        if n.casefold() in [x.casefold() for x in had]:
            return ""
        of = topic(n)
        old = [x for x in had if of and topic(x) == of]
        if len(had) - len(old) >= MOST:             # quietly dropping the oldest would be forgetting what was promised to be kept
            raise Trouble(f"I know {MOST} things already. Tell me one to forget first")
        self._put([n], old)
        self.keep(lambda: self._put(old, [n]))
        return f"That takes the place of “{cut('; '.join(old), 120)}”." if old else ""

    def near(self, words: str) -> list[str]:
        """The notes that this may mean, the exact one alone if there is one."""
        had, p = self.all(), plain(words)
        if exact := [n for n in had if plain(n) == p]:
            return [n for n in exact if same(n, words)] or exact        # plain() makes "I use C" of "I use C++"
        if want := about(words):
            if hits := [n for n in had if want <= about(n)]:
                return hits
            # The other way round: a note inside a longer sentence, "that I like tea, I don't any more".
            if hits := [n for n in had if len(about(n)) > 1 and about(n) <= want]:
                return hits
        close = sorted(((difflib.SequenceMatcher(None, plain(n), p).ratio(), n) for n in had), reverse=True)
        return [n for r, n in close if r >= .8 and r > close[0][0] - .05]

    def forget(self, note: Any) -> str:
        n = flat(str(note or ""))
        if not n:
            raise Trouble("say what I should forget")
        hits = self.near(n)
        if not hits:
            raise Trouble(f"there is no note {quote(cut(n, 80))}")
        if len(hits) > 1:
            raise Trouble("there are several notes like that: " + "; ".join(quote(cut(h, 80)) for h in hits[:5]) + ". Say which one")
        self.remove(hits[0])
        self.keep(lambda: self._put(hits))
        return "" if same(hits[0], n) else f"I forgot “{cut(hits[0], 120)}”."

    def clear(self) -> str:
        had = self.all()
        if not had:
            raise Trouble("there is nothing in my memory")

        def clear(current):
            if current != had:
                raise Trouble("My notes changed in the meantime. Please check them before clearing.")
            return []

        self._change(clear)
        self.keep(lambda: self._put(had))
        return f"I forgot {'all ' + str(len(had)) + ' things' if len(had) > 1 else 'the one thing'} I knew about you."

    def remove(self, note: str) -> None:
        self._change(lambda d: [n for n in d if n != note])

    def fit(self, goal: str = "", room: int = ROOM) -> list[str]:
        """As many as there is room for: first what the request is about, then the newest."""
        had, want, out = self.all(), about(goal), []
        for i, n in sorted(enumerate(had), key=lambda x: (len(want & about(x[1])) if want else 0, x[0]), reverse=True):
            if len(n) + 4 <= room:
                room -= len(n) + 4
                out.append(i)
        return [had[i] for i in sorted(out)]

    def facts(self, goal: str = "") -> str:
        some = self.fit(goal)
        return "What you know about the user: " + ", ".join(map(quote, some)) if some else ""

    def told(self) -> str:
        had = self.all()
        return "What I know: " + "; ".join(had[-6:]) + "." + (f" And {len(had) - 6} more." if len(had) > 6 else "") if had else "Nothing yet. Say remember, and then what I should know."
