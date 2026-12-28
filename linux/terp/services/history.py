"""What was asked and what came of it, for the user to look up. Nothing of a private window stands in it, and no password, key or card number."""
from __future__ import annotations

import math
import time
import uuid
from typing import Any, Callable

from ..core import Outcome, cut, flat
from .hush import scrub
from .notes import plain
from .store import Store

MOST, PRIVATE = 500, "(private)"


class History:
    """`days`: how long it is kept, 0 for ever. `on`: does the user want one at all? Both are asked each time."""

    def __init__(self, store: Store | None = None, days: Callable[[], float] = lambda: 30, on: Callable[[], bool] = lambda: True, now: Callable[[], float] = time.time):
        self.store, self.days, self.on, self.now, self.changed = store or Store(), days, on, now, lambda: None
        self._stamp, self._kept = (), []

    def _clean(self, d: Any) -> list[dict]:
        since = self.now() - self.days() * 86400 if self.days() else -math.inf
        return [r for r in d if isinstance(r, dict) and isinstance(r.get("at"), (int, float)) and r["at"] >= since and all(isinstance(r.get(k), str) for k in ("id", "goal", "say", "status")) and isinstance(r.get("steps"), list)][:MOST] if isinstance(d, list) else []

    def all(self) -> list[dict]:
        """The newest first."""
        stamp = self.store.stamp("history")
        if stamp != self._stamp:
            self._kept, self._stamp = self.store.load("history", []), stamp
        return self._clean(self._kept)

    def _change(self, do: Callable[[list[dict]], list[dict]]) -> None:
        self.store.change("history", [], lambda d: do(self._clean(d)), sure=False)
        self._stamp = ()
        self.changed()

    def add(self, goal: str, outcome: Outcome, app: str = "", private: bool = False) -> dict | None:
        """`private`: a window that the user keeps to themselves was in front or was meant. Then only that something was asked is kept, and when. Raises Trouble if the disk is full."""
        if not self.on():
            return None
        # An earlier step or the approval question itself can quote the rejected payload.
        private = private or outcome.status == "declined" or getattr(outcome, "withheld", False)
        line = lambda s, n: cut(scrub(str(s or "")).strip(), n)
        r = dict(id=uuid.uuid4().hex[:12], at=self.now(), goal=PRIVATE if private else line(flat(goal), 1000), say="" if private else line(outcome.say, 4000), status=outcome.status,
                 steps=[] if private else [line(flat(str(s)), 300) for s in outcome.steps[:40]], ms=int(outcome.ms), used_model=bool(outcome.used_model), app="" if private else cut(flat(app), 80))
        self._change(lambda d: [r, *d][:MOST])
        return r

    def search(self, words: str, most: int = 50) -> list[dict]:
        """Every word has to be in it, wherever."""
        want = plain(words).split()
        return [r for r in self.all() if all(w in plain(" ".join([r["goal"], r["say"], str(r.get("app") or ""), *map(str, r["steps"])])) for w in want)][:most] if want else self.all()[:most]

    def clear(self, minutes: float | None = None) -> int:
        """All of it, or only the last so many minutes. For good: nothing brings it back. Gives how many went."""
        since, n = self.now() - minutes * 60 if minutes is not None else -math.inf, len(self.all())
        self._change(lambda d: [r for r in d if r["at"] < since])
        for old in self.store.at.glob("history.unreadable*.json") if minutes is None else ():
            old.unlink(missing_ok=True)
        return n - len(self.all())

    def remove(self, id: str) -> None:
        self._change(lambda d: [r for r in d if r["id"] != id])
