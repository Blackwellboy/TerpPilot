"""Sound, power, files, timers, memory, routines and what is private: everything a step can ask for that is no window."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from ..core import Outcome, Screen, Step, Trouble, flat

# What another program that asked for a job may do with the PC itself: windows and pages, and nothing about sound, power or the user's own things.
GUEST = frozenset("minimize|maximize|restore|full screen|leave full screen|left half|right half|other screen|back|forward|reload|new tab|next tab|previous tab|zoom in|zoom out|zoom reset".split("|"))
HOSTED = ("pc", "timer", "remember", "forget", "routine", "private", "find", "run")


def on(step: dict, key: str) -> bool:
    """A model writes true, "true" or 1."""
    v = step.get(key)
    return v is True or str(v).strip().lower() in ("true", "yes", "1")


class LinuxServices:
    """core.Services. The attributes below are for whoever runs the program to set."""

    def __init__(self, store: Any = None, settings: Any = None, system: Any = None, practice: bool = False, closed: Any = None, clock: Any = None, bell: Any = None):
        from ..closed import Closed
        from .history import History
        from .notes import Notes
        from .routines import Routines
        from .store import Settings, Store
        from .timers import Bell, Later, Timers
        self.store, self.practice = store or Store(), practice                  # practice: nothing outside of this program is touched
        self.settings = settings if settings is not None else Settings()
        self.keep: Callable[[Callable[[], None]], None] | None = None           # where "undo" is kept
        self.stopped: Callable[[], bool] = lambda: False                        # asked while something takes long
        self.app: Callable[[str], tuple[str, str] | None] = lambda name: None   # the app of exactly this name, and its id
        self.changed: Callable[[], None] = lambda: None                         # something that the window shows is different now
        self.guest: Callable[[], bool] = lambda: False                          # does the job that runs now belong to another program, and not to the user?
        self.desktop: Any = None
        self._system = system
        back = lambda do: self.keep(do) if self.keep else None
        self.closed = closed if closed is not None else Closed(self.store.at / "private.json")
        later = Later(self.store.at, run=lambda args: (1, "")) if practice else None
        self.timers = Timers(self.store, clock, later, bell or Bell(lambda: not practice and bool(self.settings.get("sounds", True))), back)
        self.notes, self.routines = Notes(self.store, back), Routines(self.store, back)
        self.history = History(self.store, lambda: self.settings.get("history_days", 30), lambda: bool(self.settings.get("history", True)), self.timers.clock.now)
        for part in (self.timers, self.notes, self.routines, self.history):
            part.changed = lambda: self.changed()

    @property
    def system(self) -> Any:
        if self._system is None:
            from .system import System
            self._system = System(keep=lambda do: self.keep(do) if self.keep else None, stopped=lambda: self.stopped(), practice=self.practice)
        return self._system

    # ---- what a step asks for ----

    def serve(self, step: Step, screen: Screen | None = None) -> str:
        step = step if isinstance(step, Step) else Step(step)
        act = step.act
        if self.guest() and not (act in ("find", "run") or act == "pc" and flat(str(step.get("act") or "")).lower() in GUEST):
            raise Trouble("that is only for the user, not for other programs")
        if act == "pc":
            return self.system.do(flat(str(step.get("act") or "")).lower(), step, screen, self.desktop)
        if act == "find":
            return self.system.find(step, self.desktop)
        if act == "run":
            if self.practice:
                raise Trouble("run is not available here")
            return self.system.run(str(step.get("command") or ""))
        if act == "timer":
            return self.timers.serve(step)
        if act == "remember":
            return self.notes.told() if on(step, "list") else self.notes.add(step.get("note"))
        if act == "forget":
            return self.notes.clear() if on(step, "all") else self.notes.forget(step.get("note"))
        if act == "routine":
            return self.routines.told() if on(step, "list") else self.routines.drop(step["remove"]) if step.get("remove") else self.routines.add(step.get("name"), step.get("goals"))
        if act == "private":
            return self._hush(step, screen)
        raise Trouble(f"{act or 'that'} is not available here")

    def _hush(self, step: Step, screen: Screen | None) -> str:
        name = flat(str(step.get("name") or ""))
        this = name.lower() in ("this", "this app", "this window", "this site", "this page", "this one")
        if on(step, "list"):
            return self.closed.told()
        if not name:
            raise Trouble("say the name of an app or a site")
        if on(step, "off"):
            if not this:
                if not self.closed.entry(name) and (a := self.app(name)) and a[1] and self.closed.entry(a[1]):
                    name = a[1]                     # by another name of the same app
                said = self.closed.remove(name)
            else:
                e = self.closed.cover(screen) if screen is not None else None
                if e is None:
                    raise Trouble("this window is not on the list of what is private")
                if self.closed.entry(e.name) is None:
                    raise Trouble("I always stay out of password managers")
                said = self.closed.remove(e.name)
        else:
            said = self.closed.add_this(screen, name.lower() == "this app") if this else self.closed.add(name, self.app)
        self.changed()
        return said

    # ---- for everybody else ----

    def facts(self, goal: str = "") -> str:
        """For the brain: the time, the sound, timers, notes and the names of routines. `goal`: with many notes, those about it come first."""
        now = self.timers.local(self.timers.clock.now())
        out = [f"Now: {self._day(now)}."]
        if self.guest():
            return out[0]                           # what is known about the user is not told to other programs
        for get in (lambda: "" if self.practice and self._system is None else self.system.facts(), self.timers.facts, lambda: self.notes.facts(goal), self.routines.facts):
            try:
                out.append(get())
            except Exception:                       # one part that is broken takes nothing from the others
                pass
        return "\n".join(x for x in out if x)

    @staticmethod
    def _day(d: datetime) -> str:
        """In English whatever the PC speaks: the rules for the brain are in English too."""
        from .timers import DAYS, MONTHS
        return f"{DAYS[d.weekday()].capitalize()} {d.day} {MONTHS[d.month - 1]} {d.year}, {d:%H:%M}"

    def private(self, screen_or_name: Any) -> bool:
        return screen_or_name is not None and bool(self.closed.is_private(screen_or_name))

    def routine(self, text: str) -> Any:
        """The routine that goes by these words, or None."""
        return self.routines.find(text)

    def record(self, goal: str, outcome: Outcome, *windows: Any) -> dict | None:
        """One line for the history. `windows`: those that were in front while it ran. One private one among them, and no words are kept."""
        there = [w for w in windows if w is not None]
        return self.history.add(goal, outcome, getattr(there[-1], "app", "") if there else "", any(self.private(w) for w in there))

    def start(self, ring: Callable[[Any], None] | None = None) -> None:
        """This is the program that runs: from now on it rings, and calls `ring` in a thread with what is due."""
        self.timers.start(ring)

    def close(self) -> None:
        self.timers.close()
        if self._system is not None:
            self._system.close()


__all__ = ["LinuxServices", "HOSTED"]
