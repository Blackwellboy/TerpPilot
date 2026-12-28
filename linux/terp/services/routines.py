"""Phrases of the user's own: "stream mode" does each of its goals in order. One may name another, but never go round in a circle."""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from .. import words
from ..core import Trouble, cut, flat, quote
from .hush import secret
from .notes import plain
from .store import Store

MOST, GOALS, LONG, ALL = 100, 12, 300, 30        # routines, goals of one, letters of a goal, goals of one run with everything it names
TAKEN = set("stop cancel yes no okay ok yeah yep nope sure undo never mind nevermind wait done bye goodbye quit help mute unmute dictation dictate quiet mode".split()) | {"never mind", "quiet mode", "start dictation"}
RUN = re.compile(r"^(?:please )?(?:(?:run|start|do|begin|launch|activate) (?:the |my )?|(?:it's|its|it is) )|(?: routine)?(?: please)?$")


@dataclass
class Routine:
    name: str
    goals: list[str]
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])


def taken(name: str) -> bool:
    """Does it mean something else already?"""
    if name in TAKEN:
        return True
    try:
        return bool(words.is_stop(name) or words.verdict(name) or words.is_goodbye(name) or words.mode(name))
    except (ImportError, AttributeError):
        return False


class Routines:
    def __init__(self, store: Store | None = None, keep: Callable = lambda back: None):
        self.store, self.keep, self.changed = store or Store(), keep, lambda: None
        self._stamp, self._kept = (), []

    @staticmethod
    def _clean(d: Any) -> list[dict]:
        return [r for r in d if isinstance(r, dict) and isinstance(r.get("name"), str) and r["name"] and isinstance(r.get("goals"), list) and r["goals"] and all(isinstance(g, str) for g in r["goals"]) and isinstance(r.get("id"), str)] if isinstance(d, list) else []

    def all(self) -> list[Routine]:
        stamp = self.store.stamp("routines")
        if stamp != self._stamp:
            self._kept, self._stamp = [Routine(r["name"], r["goals"], r["id"]) for r in self._clean(self.store.load("routines", []))], stamp
        return list(self._kept)

    def _change(self, do: Callable[[list[dict]], list[dict]]) -> None:
        self.store.change("routines", [], lambda d: do(self._clean(d)))
        self._stamp = ()
        self.changed()

    def find(self, text: str) -> Routine | None:
        """The one that goes by these words: "stream mode", "start my stream mode"."""
        if words.mentioned(text):
            return None
        said = plain(text)
        bare = RUN.sub("", said)
        return next((r for w in (said, bare) if w for r in self.all() if r.name == w), None)

    def expand(self, routine: Routine | str) -> list[str]:
        """Its goals, with those of the routines that they name in their place. Raises Trouble rather than going round for ever."""
        r = self.find(routine) if isinstance(routine, str) else routine
        if not r:
            raise Trouble(f"there is no routine {quote(cut(str(routine), 60))}")
        return self._expand(r, {x.name: x for x in self.all()} | {r.name: r}, ())

    def _expand(self, r: Routine, known: dict[str, Routine], inside: tuple[str, ...]) -> list[str]:
        if r.name in inside:
            raise Trouble(f"{quote(r.name)} would start itself again and again")
        out: list[str] = []
        for g in r.goals:
            said = plain(g)
            other = None if words.mentioned(g) else known.get(said) or known.get(RUN.sub("", said))
            out += self._expand(other, known, (*inside, r.name)) if other else [g]
            if len(out) > ALL:
                raise Trouble(f"that would be more than {ALL} things in a row")
        return out

    def add(self, name: Any, goals: Any, old: str | None = None, *, original: dict | None = None) -> str:
        """`old`: the name or id it had before, "" for a new one from the window. Without it, the one with this name is replaced."""
        name = plain(str(name or ""))
        name = re.sub(r" routine$", "", name) or name
        goals = [flat(str(g)) for g in ([goals] if isinstance(goals, str) else goals if isinstance(goals, (list, tuple)) else [])]
        goals = [g for g in goals if g]
        if not name or not goals:
            raise Trouble("a routine needs a name and at least one goal")
        if len(name) > 60 or len(goals) > GOALS or any(len(g) > LONG for g in goals):
            raise Trouble(f"that is too long for a routine. {GOALS} goals of {LONG} letters are the most")
        if taken(name):
            raise Trouble(f"{quote(name)} already means something else. A routine needs another name")
        if any(secret(g) for g in goals):
            raise Trouble("there is a password, a key or a card number in it, and I never keep those")
        before = self.all()
        if old is not None and any(r.name == name and old not in (r.id, r.name) for r in before):
            raise Trouble(f"there is already a routine {quote(name)}. This one needs another name")
        if old:
            matches = [r for r in before if old in (r.id, r.name)]
            if len(matches) != 1:
                raise Trouble("that routine changed. Open it again before saving")
            was = matches[0]
        else:
            was = next((r for r in before if r.name == name), None) if old is None else None
        if original is not None and (not was or vars(was) != original):
            raise Trouble("that routine changed. Open it again before saving")
        made = Routine(name, goals, was.id) if was else Routine(name, goals)
        self._put(made, was)
        self.keep(lambda: self._put(was, made) if was else self.remove(made.id, expected=made))
        return ""

    def _put(self, r: Routine, was: Routine | None = None) -> None:
        def do(d: list[dict]) -> list[dict]:
            # A second editor may have saved since all(). Undo must obey the
            # same checks, against the rows read under the store lock.
            rows = [Routine(x["name"], x["goals"], x["id"]) for x in d]
            if [x for x in rows if x.id == r.id] != ([was] if was else []):
                raise Trouble("that routine changed. Open it again before saving")
            if any(x.name == r.name and x.id != r.id for x in rows):
                raise Trouble(f"there is already a routine {quote(r.name)}. This one needs another name")
            if not was and len(rows) >= MOST:
                raise Trouble(f"there are {MOST} routines already. Remove one first")
            rest = {x.name: x for x in rows if x.id != r.id} | {r.name: r}
            for other in rest.values():
                self._expand(other, rest, ())
            new = dict(name=r.name, goals=r.goals, id=r.id)
            return [new if x["id"] == r.id else x for x in d] if was else d + [new]
        self._change(do)

    def drop(self, name: Any, *, original: dict | None = None) -> str:
        # Invocation shortcuts are not deletion aliases. After deleting
        # "run studio", a retry must not also remove "studio".
        text = str(name or "")
        key = plain(text)
        names = {key} if original is not None else {key, key.removesuffix(" routine")}
        matches = [] if not key or words.mentioned(text) else [
            r for r in self.all() if r.name in names or r.id == name]
        if not matches:
            raise Trouble(f"there is no routine {quote(cut(str(name), 60))}")
        if len(matches) != 1:
            raise Trouble("there is more than one routine like that. I left them alone")
        r = matches[0]
        if original is not None and vars(r) != original:
            raise Trouble("that routine changed. Open it again before deleting")
        self.remove(r.id, expected=r)
        self.keep(lambda: self._put(r))
        return ""

    def remove(self, id: str, *, expected: Routine | None = None) -> None:
        def do(d: list[dict]) -> list[dict]:
            if expected and [Routine(x["name"], x["goals"], id) for x in d if x["id"] == id] != [expected]:
                raise Trouble("that routine changed. I left it alone")
            return [x for x in d if x["id"] != id]
        self._change(do)

    def facts(self) -> str:
        return "Routines: " + ", ".join(quote(r.name) for r in self.all()) if self.all() else ""

    def told(self) -> str:
        some = self.all()
        return " ".join(f"“{r.name}”: {', then '.join(r.goals)}." for r in some[:6]) + (f" And {len(some) - 6} more." if len(some) > 6 else "") if some else "There is no routine yet."
