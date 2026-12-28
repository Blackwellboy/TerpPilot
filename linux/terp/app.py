"""TerpPilot, from the moment you press the key until the job is done. The window, the socket and the command line only show and pass on what is in here.

Everything in it happens on one thread of its own, "the loop": every public method only puts something in its line, so all of them may be called from anywhere and return at once.
The parts (voice, windows, brains, keys) come from wiring.py, some of them later than others. Any of them may be missing: without a voice, typing still works."""
from __future__ import annotations

import logging
import math
import queue
import re
import threading
import time
from collections import deque
from dataclasses import dataclass, field, replace
from typing import Any, Callable

from . import chess_game, core
from .core import Halt, Outcome, Step, Trouble, cut, flat

log = logging.getLogger("terp")
PUSH = .4                   # seconds: held longer, it is push to talk
COLD_PUSH = 30              # maximum wait for the first local model and its first result
MISSED_FINAL = "I couldn't finish hearing that. Please try again or type it."
CONTINUE = 12               # maximum gap between parts of a request
APP_SUFFIX = .8             # a second spoken chunk can finish an installed name
STALE = 180                 # an old question is not answered by accident, and a microphone nobody talks to is closed
CLICK = .6                  # an answer that was on its way when the question came up is not one to it
BY_HAND = "Click Yes or run terppilot yes in your terminal."
LONG = 4000                 # milliseconds: who waited so long may have looked away
LOCKED = "The screen is locked, so I do nothing"
MANY = 12                   # watches at once, and requests that wait

Prefix = tuple[str, float, bool, tuple | None]   # request, time, typed, typing target


@dataclass(eq=False)
class Next:
    """Something to do. `of`: the run of a routine it belongs to. `source`: "you", or the program that asked."""
    goal: str
    of: int | None = None
    source: str = "you"
    shown: str = ""                                         # what the history calls it, if not `goal`
    told: Callable[[str, dict], None] | None = None
    done: Callable[[Outcome], None] | None = None
    enter: Callable[[Any], Outcome | None] | None = None    # asked before it begins: is this program let in? An Outcome ends it there
    work: Callable[[Any], Outcome] | None = None            # done with the pilot instead of a goal: a look or steps of another program
    first: str = ""                                         # short words to try before the goal: a correction may be a request of its own
    direct: bool = False                                # a final phrase or the owner typing into this window
    began: float = 0.0                                  # a reply must have begun after the side question
    typing: tuple[tuple, str, str] | None = None         # original window (() if unknown), prefix, literal
    admitted: bool = False                              # no guest goal in history until entry succeeds
    from_voice: bool = False                            # a final transcript, including a queued correction

    keep_talk: bool = field(default=True, init=False, repr=False)
    keep_history: bool = field(default=True, init=False, repr=False)

    def tell(self, what: str, **more: Any) -> None:
        if self.told:
            self.told(what, more)

    def over(self, o: Outcome) -> None:
        done, self.done, self.told = self.done, None, None
        if done:
            done(o)


@dataclass
class Trial:
    """A short command that runs while the sentence may still go on."""
    goal: str
    since: float = field(default_factory=time.monotonic)
    shown: bool = False                                     # it takes longer, so it is shown like any other job


def sentence(e: BaseException | str) -> str:
    s = flat(str(e)) or "That did not work"
    return s[:1].upper() + s[1:] + ("" if s[-1:] in ".!?…" else ".")


def trace(e: BaseException) -> str:
    """Where it went wrong, without the words: those may be somebody's letters."""
    at, t = [], e.__traceback__
    while t:
        at.append(f"{t.tb_frame.f_code.co_filename.rpartition('/')[2]}:{t.tb_lineno}")
        t = t.tb_next
    return f"{type(e).__name__} at {' > '.join(at[-6:])}"


CORRECTS = re.compile(r"(?:(?:oh|hey|terp|terppilot|sorry|wait|no|nope|hold on|hang on|stop) )*(?:(?:no|nope|sorry|wait|actually|hold on|hang on)\b|i (?:mean|meant|said)\b|(?:make|do) (?:it|that|them)\b.*\b(?:instead|rather)$|not (?:that|this|the|those)\b|rather\b|instead\b|the other\b|wrong )")
LEAD = re.compile(r"^\W*(?:(?:oh|hey|terp|terppilot|sorry|wait|no|nope|hold on|hang on|actually|i mean|i meant|i said|rather|stop|instead)\b\W*)+", re.I)


def corrects(text: str) -> bool:
    """While a job runs: is this about that job? "No, the blue one", "actually, make it four". Anything else waits its turn."""
    from . import words
    t = words.clean(text)
    return bool(CORRECTS.match(t)) or t.endswith((" instead", " i meant"))


class Assistant:
    def __init__(self, parts: Any = None):
        if parts is None:
            from .wiring import Parts
            parts = Parts()
        self.parts = parts
        self.settings = parts.settings
        # what is shown
        self.phase, self.line, self.sub, self.took, self.question = "asleep", "", "", "", ""
        self.yours = self.muted = self.quiet = self.dictating = self.failed = self.undoable = self.speaking = self.open = False
        self.since = self.shown_at = self.asked_at = self.undo_at = time.time()
        self.loudness = 0.0
        self.waiting: deque[Next] = deque()
        self.watches: list[Any] = []
        self._watch_epoch = 0
        self._visit = 0
        self._sound_guard = threading.Lock()
        self._sound_check: threading.Event | None = None
        self._sound_idle = threading.Event()
        self._sound_idle.set()
        # what goes on
        self.job: Next | None = None
        self.trial: Trial | None = None
        self.chess_report = ""                          # only the latest requested return, in memory
        self._report_job: Next | None = None             # Clear History can withdraw it before the game finishes
        self.talk_: list[str] = []                          # the conversation so far, for the brain
        self._reply_attempts: int | None = None
        self._mind_changed = threading.Event()
        self._clear_requested = threading.Event()
        self.partial, self.began, self.tried, self.held_final = "", 0.0, "", None
        self.begun: Prefix | None = None
        self._installed: frozenset[str] = frozenset()
        self._opening: tuple[Next, float, str, float] | None = None  # request, delivery, name, capture
        self.partial_prefix: Prefix | None = None
        self.voice_state, self.quiet_since = "off", 0.0
        self.discarded = self.voice_after = 0.0       # monotonic capture times, not delivery times
        self._capture_origin = None
        self.voice_onset = 0.0
        self.retired_before = 0.0                     # speech belonging to a superseded continuation
        self.pressed = self.released = 0.0
        self.key_source: object | None = None
        self.is_down = self.pushing = self.end_after = self.settling = False
        self.spoke = -99.0
        self.halting = self.instead = self.locked = self.looking = self.numbered = self.closing = self.cut_off = False
        self.amend: Next | None = None                      # what to do as soon as the job that it corrects has ended
        self.answer_: Callable[[bool], None] | None = None
        self.manual_approval = threading.Event()            # once required, stays required for this question
        self._manual_saving = threading.Event()            # covers new questions before the worker saves the switch
        self.chain: int | None = None
        self.runs = self.sheet = self.book = 0
        self.written: list[tuple[int, int | None, str]] = []
        self.escaped = self.looked_at = self.looked_again = self.settings_at = self.last_word = 0.0
        self.late: list[tuple[str, Callable[[], bool] | None]] = []
        self.streamed = ""
        self.did: list[str] = []                            # the steps of this job so far
        self.writer: threading.Thread | None = None
        self.shortcut = self.shortcut_note = self.voice_note = ""
        # the loop
        self._line: queue.SimpleQueue = queue.SimpleQueue()
        self._watchers: list[Callable[[], None]] = []
        self._events: list[Callable[[str, dict], None]] = []
        self._shows: list[Callable[[str], None]] = []
        self._quits: list[Callable[[], None]] = []
        self._levels: list[Callable[[float], None]] = []
        self.unseen: Callable[[], bool] = lambda: False     # is there no bar, or may it stand behind another window? Then a notification says what matters
        self.settings_open: Callable[[], bool] = lambda: False      # is the window with TerpPilot's own switches on the screen? A job never presses there
        self.over = threading.Event()
        self._state: dict[str, Any] = {}
        self._snap()
        self._thread = threading.Thread(target=self._loop, name="terp", daemon=True)

    # ---- the loop ----

    def start(self) -> "Assistant":
        self._thread.start()
        self.parts.start(self)
        return self

    def _do(self, what: Callable, *more: Any, **named: Any) -> None:
        self._line.put((what, more, named))

    def _loop(self) -> None:
        tick = 0.0
        while not self.over.is_set():
            active = self.phase != "asleep" or self.open or self.speaking or self.line or self.job or self.waiting
            try:
                what, more, named = self._line.get(timeout=.08 if active else .5)
            except queue.Empty:
                what, more, named = None, (), {}
            for do, a, k in ((what, more, named), (self._tick, (), {})):
                if do is None or do == self._tick and time.monotonic() - tick < .04:
                    continue
                if do == self._tick:
                    tick = time.monotonic()
                try:
                    do(*a, **k)
                except Exception as e:                      # one mistake never ends the program
                    log.error("loop: %s", trace(e))
            if self._line.empty():
                self._snap()

    def _snap(self) -> None:
        sv = self.parts.services
        now = dict(phase=self.phase, line=self.line, sub=self.sub, yours=self.yours, question=self.question, asked=self.asked_at, source=self.job.source if self.job else "you",
                   open=self.open, muted=self.muted, quiet=self.quiet, speaking=self.speaking, dictating=self.dictating, failed=self.failed, undoable=self.undoable, busy=self.busy,
                   mood="ask" if self.phase == "holding" else "working" if self.phase == "working" else "broken" if self.failed else "on" if self.open and not self.muted else "off",
                   took=self.took, since=self.since, next=[n.shown or n.goal for n in self.waiting], shortcut=self.shortcut, shortcut_note=self.shortcut_note,
                   voice=bool(self.parts.voice), voice_note=self.voice_note, watches=[dict(id=str(id(w)), what=str(getattr(w, "what", ""))) for w in self.watches],
                   ready=bool(self.settings.get("ready")), locked=self.locked)
        for name, get in (("notes", lambda: [str(getattr(n, "text", n)) for n in sv.notes.all()]), ("private", lambda: list(sv.closed.list())),
                          ("routines", lambda: [dict(name=r.name, goals=list(r.goals)) for r in sv.routines.all()]), ("timers", lambda: self.parts.timers())) if sv else ():
            now[name] = self._cached(name, get)
        if now != self._state:
            self._state = now
            for fn in list(self._watchers):
                self._call(fn)

    def _cached(self, name: str, get: Callable[[], Any]) -> Any:
        """These come from files, so they are read again only when something changed, or after a while."""
        kept = self.__dict__.setdefault("_kept", {})
        at, value = kept.get(name, (0, None))
        if time.monotonic() - at > 20 or value is None:
            try:
                value = get()
            except Exception:
                value = value or []
            kept[name] = (time.monotonic(), value)
        return value

    def refresh(self) -> None:
        """Notes, routines, timers or the private list are different now."""
        def go() -> None:
            old = self.__dict__.get("_kept", {}).get("private")
            self.__dict__["_kept"] = {}
            if old and self.parts.services and list(self.parts.services.closed.list()) != old[1]:
                # A brain may still have such a window in its conversation. It begins a new one.
                self._forget_talk()
                self.parts.brains.reset()
        self._do(go)

    def _call(self, fn: Callable, *more: Any) -> None:
        try:
            fn(*more)
        except Exception as e:
            log.error("listener: %s", trace(e))

    def _emit(self, what: str, **more: Any) -> None:
        for fn in list(self._events):
            self._call(fn, what, more)

    # ---- for the window, the socket and tests ----

    def state(self) -> dict[str, Any]:
        return dict(self._state)

    def watch(self, fn: Callable[[], None]) -> None:
        self._watchers.append(fn)

    def on_event(self, fn: Callable[[str, dict], None]) -> None:
        self._events.append(fn)

    def on_show(self, fn: Callable[[str], None]) -> None:
        self._shows.append(fn)

    def on_level(self, fn: Callable[[float], None]) -> None:
        self._levels.append(fn)

    def on_quit(self, fn: Callable[[], None]) -> None:
        self._quits.append(fn)

    def history(self) -> list[dict]:
        # The UI worker can finish before the app thread takes the clear.
        if self._clear_requested.is_set():
            return []
        rows = self.parts.history()
        return [] if self._clear_requested.is_set() else rows

    def history_written(self, failed_clear: bool) -> None:
        self._do(self._emit, "history", failed_clear=failed_clear)

    def levels(self) -> list[float]:
        return [self.loudness] if self.open or self.speaking else []

    @property
    def busy(self) -> bool:
        return self.phase in ("working", "holding")

    @property
    def needs_setup(self) -> bool:
        return not self.settings.get("ready") and not self.parts.tests

    def show(self, page: str) -> None:
        """Opens this page of the window, or the box to type in."""
        self._do(self._show, page)

    def _show(self, page: str) -> None:
        for fn in list(self._shows):
            self._call(fn, page)

    def toggle(self) -> None:
        during_setup = bool(self._shows and self.needs_setup)
        self._do(lambda: self._end() if self.open else self._open(during_setup))

    def talk(self) -> None:
        self._do(self._open, bool(self._shows and self.needs_setup))

    def hang_up(self) -> None:
        self._do(self._hang_up)

    def key(self, down: bool, source: object | None = None) -> None:
        if down:
            self._do(self._key_down, source, bool(self._shows and self.needs_setup))
        else:
            self._do(self._key_up, source)

    def cancel_key(self, source: object) -> None:
        """A shortcut went away while held. Discard only the call that press opened."""
        self._do(self._key_up, source, cancel=True)

    def mute(self, on: bool | None = None) -> None:
        self._do(self._mute, on)

    def hush(self, on: bool | None = None) -> None:
        self._do(self._quiet, on)

    def begin_sound_check(self) -> threading.Event:
        """One cancellation ticket per check, even if a call starts and ends between samples."""
        with self._sound_guard:
            if self._sound_check is not None:
                raise Trouble("A sound check is already running.")
            if self.open or self.closing or self.over.is_set() or self.locked:
                raise Halt()
            self._sound_idle.clear()
            self._sound_check = threading.Event()
            return self._sound_check

    def _cancel_sound_check(self) -> None:
        with self._sound_guard:
            if self._sound_check is not None:
                self._sound_check.set()

    def end_sound_check(self, ticket: threading.Event, *, commit=False) -> None:
        with self._sound_guard:
            if self._sound_check is ticket:
                if commit and ticket.is_set():
                    raise Halt()       # keep the ticket until rollback has finished
                self._sound_check = None
                self._sound_idle.set()

    def stop(self) -> None:
        self._cancel_sound_check()
        self._do(self._stop)

    def escape(self) -> None:
        """An Escape that the user pressed, in any app. The second one within a moment ends everything."""
        self._do(self._escape)

    def undo(self) -> None:
        self._do(lambda: None if self.job or self.busy else self._begin(Next("undo that")))

    def said(self, text: str) -> None:
        """Typed by the user in TerpPilot's own box. It may also be an answer, or "stop"."""
        at = time.time()
        self._do(lambda: self._said(text, at, typed=True))

    def request(self, text: str, source: str = "you", told: Callable[[str, dict], None] | None = None, done: Callable[[Outcome], None] | None = None,
                enter: Callable[[Any], Outcome | None] | None = None, work: Callable[[Any], Outcome] | None = None) -> Next:
        """Always a new request. It never answers a question, and is never written down as dictation."""
        n = Next(flat(text)[:4000] if source != "you" else text.strip()[:20000], source=source, told=told, done=done, enter=enter, work=work)
        self._do(self._request, n)
        return n

    def cancel(self, n: Next) -> None:
        """Whoever asked for this is gone, or does not want it any more."""
        def go() -> None:
            if n in self.waiting or self.amend is n:
                self.amend = None if self.amend is n else self.amend
                self.waiting = deque(o for o in self.waiting if o is not n)
                n.over(Outcome("stopped", "Stopped"))
            elif self.job is n and n.source != "you":                           # only that one: others that wait are somebody else's
                self.instead = True
                self._halt()
            elif self.job is n:
                self._stop()
        self._do(go)

    def answer(self, yes: bool, asked: float | None = None) -> None:
        """By the mouse or the keyboard. `asked`: when the question came up that was shown. Another one may have taken its place."""
        at = time.time()
        self._do(self._answer, yes, asked, at)

    def _answer(self, yes: bool, asked: float | None, at: float) -> None:
        if (yes or asked is not None) and asked != self.asked_at:
            return
        if not yes or at - self.asked_at > CLICK:
            self._reply(yes, by_hand=True)

    def run_routine(self, name: str) -> None:
        def go() -> None:
            r = self.parts.routine(name)
            if r and not self.busy and not self.job:
                self._run(r)
        self._do(go)

    def remove_watch(self, id_: str) -> None:
        self._do(lambda: self.watches.__setitem__(slice(None), [w for w in self.watches if str(id(w)) != id_]))

    def _forget_talk(self, *, history: bool = False) -> None:
        """The current job can still finish for its caller, outside the new conversation."""
        self.talk_ = []
        self._reply_attempts = None
        self._retire_reply()
        if self.job:
            self.job.keep_talk = False
            if history:
                self.job.keep_history = False

    def _sync_conversation(self) -> None:
        # Run on the app thread, including when a completion already in the
        # queue would otherwise start the next job ahead of a reset.
        if self._mind_changed.is_set():
            self._mind_changed.clear()
            self._forget_talk()
        if self._clear_requested.is_set():
            self._forget_talk(history=True)
            self.chess_report = ""
            self._report_job = None
            if self.parts.pilot:
                self.parts.pilot.drop_side()
            self.parts.clear_history()
            self._clear_requested.clear()  # the writer now guards reads
            self.parts.brains.reset()

    def clear_history(self) -> None:
        self._clear_requested.set()
        self._do(self._sync_conversation)

    def set(self, **new: Any) -> str:
        """Saves these settings and applies them. "" or why not. It writes a file, so it is not for the GTK thread."""
        try:
            self.settings.set(**new)
            return ""
        except Trouble as e:
            return sentence(e)

    def quit(self) -> None:
        self._cancel_sound_check()
        self._do(self._quit)

    def _quit(self) -> None:
        if self.closing:
            return
        self.closing = True
        self._cancel_sound_check()
        gone = [n for n in (self.job, *self.waiting) if n]
        if self.job:
            self._stop()
        for n in gone:                                                         # nobody comes back to them after this
            n.over(Outcome("stopped", "TerpPilot was closed"))
        if self.open:
            self._hang_up()
        for fn in list(self._quits):
            self._call(fn)
        self.over.set()

    def close(self, wait: float = 3) -> None:
        """Ends the program's parts. After this nothing that TerpPilot started stays behind."""
        self.quit()
        if threading.current_thread() is not self._thread and self._thread.is_alive():
            self._thread.join(wait)
        self.over.set()
        self._sound_idle.wait(wait)
        self.parts.close()

    # ---- parts that come up later, and changes ----

    def came(self, name: str) -> None:
        """A part is ready now."""
        def go() -> None:
            if name == "voice":
                self.voice_note = ""
            if name == "keys" and self.parts.keys:
                k = self.parts.keys
                self.shortcut, self.shortcut_note = k.shown, k.note
        self._do(go)

    def require_manual(self, saving: threading.Event) -> None:
        # Settings are saved in order. An earlier write finishing must never
        # release a later request to require the button (on, off, on).
        self._manual_saving = saving
        self.changed({"manual_approval"})

    def changed(self, names: set[str]) -> None:
        """Settings are different now."""
        from .wiring import BRAIN
        if any(BRAIN.fullmatch(n) for n in names):
            self._mind_changed.set()
        if "manual_approval" in names:
            # Either direction means this question was subject to manual approval.
            # Close the voice route now, before an already queued transcript runs.
            self.manual_approval.set()

        def go() -> None:
            if "manual_approval" in names and self.phase == "holding" and self.manual_approval.is_set():
                self.sub = BY_HAND
            self._sync_conversation()
            if "speaks" in names and not self.settings.get("speaks"):
                self._voice("hush")
        self._do(go)

    def away(self, gone: bool) -> None:
        """The screen is locked, or the PC goes to sleep. Nobody is there to talk to: the microphone closes, and nothing waits for a yes."""
        if gone:
            self._cancel_sound_check()

        def go() -> None:
            if self.locked != gone:
                self._visit += 1
                self._watch_epoch += 1
            self.locked = gone
            if gone:
                self._cancel_sound_check()
                if not self.looking:
                    for w in self.watches:
                        if getattr(w, "repeat", False):
                            w.withheld(w.present)
                if self.job or self.speaking or self.dictating:
                    self._stop(end_watches=False)
                self._forget()
                self._hang_up()
        self._do(go)

    def _nobody(self) -> bool:
        """Is the screen locked, as far as anybody can tell right now?"""
        away = getattr(self.parts, "away", None)
        return self.locked or bool(away and away.now())

    # ---- the call ----

    def _voice(self, what: str, *more: Any) -> Any:
        v = self.parts.voice
        if v:
            try:
                return getattr(v, what)(*more)
            except Exception as e:
                log.error("voice.%s: %s", what, trace(e))
        return None

    def _key_down(self, source: object | None, during_setup: bool = False) -> None:
        if self.is_down and time.monotonic() - self.pressed < .5:              # the keyboard repeats it
            return
        self.pressed, self.is_down, self.key_source = time.monotonic(), True, source
        if self.open:
            return self._end()
        self._open(during_setup)
        if self.open:
            self.pushing = True
            self._voice("press")                                               # as long as it is held, a pause does not end the sentence

    def _key_up(self, source: object | None, cancel: bool = False) -> None:
        if not self.is_down or source is not self.key_source:
            return
        self.is_down, self.key_source = False, None
        if not self.open or not self.pushing:
            return
        self.pushing = False
        if cancel:
            return self._hang_up()              # no release timer and no final transcription
        pushed = time.monotonic() - self.pressed > PUSH
        # Only voices that distinguish a hold from a tap need a separate release.
        held = pushed and callable(getattr(self.parts.voice, "release_hold", None))
        self._voice("release_hold" if held else "release")
        if not pushed:
            return
        self.end_after = self.settling = True                                  # the last word may still be on its way
        self.released = time.monotonic()

    def _end(self) -> None:
        """By the user. What was dictated up to here still counts, but never a yes that was only half said."""
        if self.dictating and not self.busy and self.partial:
            self._commit(self.partial)
        self._hang_up()

    def _open(self, during_setup: bool = False) -> None:
        if self.open or self.closing:
            return
        if self._shows and self.needs_setup:
            return self._show("home")                                          # resume setup before listening
        if during_setup:                                                       # Done was saved while this press was queued
            return
        if self._nobody():
            return
        deaf = self.parts.deaf()
        if not self.parts.voice or deaf or self.settings.get("ears") in ("none", "off"):
            self._show("type")
            if self.parts.voice and not deaf:
                return
            self.voice_note = deaf or self.voice_note                          # so that the settings and `terppilot status` say it, too
            why = self.voice_note or ("My ears are still starting. You can type meanwhile." if self.parts.loading("voice") else "I can't hear you here, so type to me.")
            return self._tell(why, aloud=False)
        self.end_after = self.settling = self.failed = False
        self.partial = self.tried = ""
        self.partial_prefix = None
        self.held_final = None
        self.open, self.last_word = True, time.monotonic()
        # The first sample may share the start tick. Stop and hang-up, by
        # contrast, also discard speech stamped at their exact boundary.
        self.discarded = max(self.discarded, math.nextafter(self.last_word, -math.inf))
        self._capture_origin = getattr(self.parts.voice, "capture_origin", None)
        self._cancel_sound_check()
        if self.phase == "asleep":
            self.phase = "listening"
        if not self.busy:
            self._put("Listening")
        self._voice("start")
        self.parts.later(self._names)
        self.parts.later(self.parts.brains.warm)

    def _names(self) -> None:
        """Names that may be said next, so that they are written as they are spelled: routines, and what the buttons in front are called. Never what stands in a box."""
        try:
            s = self.parts.desktop.current()
            if s and not self.parts.shut(s):
                s = s.twin()                                                    # a job may be reading the same window
                s.read()
        except Exception:
            s = None
        there = [flat(r.label) for r in (s.rows if s and not self.parts.shut(s) else []) if not r.holds_text and r.kind != "text"]
        from .words import clean
        apps = self.parts.app_names()
        self._installed = frozenset(clean(a) for a in apps)
        own = [r["name"] for r in self._state.get("routines") or []]
        names = dict.fromkeys(own + [n for n in there if 3 <= len(n) <= 40 and len(n.split()) <= 4][:80] + apps)
        self._voice("expect", list(names)[:160])

    def _hang_up(self, keep: bool = False) -> None:
        """`keep`: the numbers on the screen, for the next time the key is held down."""
        self._opening = None
        self.discarded, self.began = time.monotonic(), 0.0
        if self.open:
            self._voice("stop")
        if not keep and self.job:
            self.sheet += 1                     # what should be written after this job is not any more: nobody knows where the cursor is then
        self.open = self.dictating = self.muted = self.end_after = self.settling = self.pushing = False
        self.partial, self.loudness, self.held_final = "", 0.0, None
        self.partial_prefix = None
        self.begun = None
        if not self.busy:
            self.phase = "asleep"
            self._put("")
        p = self.parts.pilot
        if p:
            p.stop_rolling()
            if not keep:
                self._drop()

    def _drop(self) -> None:
        self.numbered = False
        self.parts.pilot.drop_choice()
        self.parts.pilot.drop_side()

    def _mute(self, on: bool | None = None) -> None:
        if not self.open or on == self.muted:
            return
        self.muted = not self.muted
        self._opening = None
        self.discarded, self.began = time.monotonic(), 0.0
        self.begun = None
        self.partial = self.tried = ""
        self.partial_prefix = None
        self._voice("mute", self.muted)
        self._put("Muted" if self.muted else "Listening")

    def _quiet(self, on: bool | None) -> None:
        self.quiet = not self.quiet if on is None else on
        if self.quiet:
            self._voice("hush")

    # ---- hearing: these come from the voice's own threads ----

    def heard(self, text: str, final: bool = False) -> None:
        self._do(self._heard, text, final, 0.0)     # only an earlier hearing event can date these words

    def captured(self, text: str, final: bool, began: float) -> None:
        """One microphone phrase. Its first speech window dates every preview and the final read."""
        self._do(self._captured, text, final, began)

    def _retire_reply(self) -> None:
        # The recognizer may still deliver a preview and a final for the old
        # request. Neither may become a new command after its prefix is gone.
        if self.begun and not self.begun[2]:
            # An explicit interruption includes an already heard preview with
            # this timestamp. At natural expiry the exact boundary is new speech.
            until = min(math.nextafter(time.monotonic(), math.inf), self.begun[1] + CONTINUE)
            self.retired_before = max(self.retired_before, until)
            self.partial, self.began = "", 0.0
        self.partial_prefix = None
        self.begun = None

    def _current_capture(self, began: float, text: str) -> bool:
        """A reconnect can retire queued audio without hanging up. Keep Stop effective within this call."""
        from . import words
        if not self.open or self.muted or not self.discarded < began:
            return False
        voice = self.parts.voice
        cutoff = getattr(voice, "capture_cutoff", None)
        if not isinstance(cutoff, (int, float)) or began > cutoff:
            return True
        # On coarse clocks a new Talk and the first word can share a tick.
        # A reset or replacement must stay strict even on that very tick.
        return (began == cutoff and self._capture_origin is not None
                and self._capture_origin is getattr(voice, "capture_origin", None)) or words.is_stop(text)

    def _captured(self, text: str, final: bool, began: float) -> None:
        from . import words
        now = time.monotonic()
        if not began <= now or not self._current_capture(began, text):
            return
        if self.begun and not self.begun[2] and now >= self.begun[1] + CONTINUE + COLD_PUSH:
            self._retire_reply()
        if began < self.retired_before and not words.is_stop(text):
            return
        # A new phrase can start after the deadline even before the next tick.
        if self.begun and not self.begun[2] and began >= self.begun[1] + CONTINUE:
            self._retire_reply()
        if self.begun and not self.begun[2] and not self._current_capture(self.begun[1], self.begun[0]):
            # Recovery split this request. Its tail isn't an independent
            # order, even if it sounds like one ("Type" ... "Open Files").
            if not final and not words.is_stop(text):
                return
            lead = self.begun[0]
            self._retire_reply()
            if not words.is_stop(text) and words.whole(lead, text) != text:
                return
        # The other inputs use wall time. A clock change still cannot turn old speech into an answer.
        at = time.time() - (now - began)
        self.began = min(at, self.asked_at) if self.phase == "holding" and began <= self.voice_after else at
        # Decide once on the capture clock. Crossing the timeout while handling
        # this event must never turn an accepted reply into a standalone command.
        prefix = self.begun if self.begun and not self.begun[2] else None
        self._heard(text, final, self.began, began, prefix)
        if not final and self._current_capture(began, text):
            self._half(text)

    def level(self, x: float) -> None:
        self.loudness = x                       # no need to wake the loop twenty times a second
        for fn in self._levels:
            self._call(fn, x)

    def voice_is(self, s: str) -> None:
        self._do(self._voice_is, s, time.time())

    def voice_says(self, text: str) -> None:
        """A note from the voice: the microphone is gone, or silent."""
        def go() -> None:
            self.voice_note = text
            if self.open and not self.busy:
                self._tell(text, bad=True, aloud=False)
        self._do(go)

    def voice_cut(self, said: str = "", rest: str = "") -> None:
        """The user talks over the voice: nothing more of that answer."""
        self.cut_off = True

    def half(self, text: str) -> None:
        self._do(self._half, text)

    def _voice_is(self, s: str, at: float) -> None:
        was, self.voice_state = self.voice_state, s
        # The previous final can arrive before the voice leaves hearing.
        # A new onset is valid then, but a repeated update cannot redate an active phrase.
        if s == "hearing" and (was != "hearing" or not self.began):
            self.began = at
            self.last_word = time.monotonic()
        speaking = s == "speaking"
        if self.speaking and not speaking:
            self.last_word, self.quiet_since = time.monotonic(), at
        self.speaking = speaking
        if s == "trouble" and self.open:                                       # why is said already. Typing still works
            kept = self.line, self.failed
            self._hang_up()
            if not self.busy:
                self.line, self.failed = kept
                self.shown_at = time.time()
        if s in ("listening", "off") and not self.partial:
            self.began = 0.0

    def _heard(self, text: str, final: bool, at: float, onset: float = 0.0, prefix: Prefix | None = None) -> None:
        from . import words
        if not self.open or self.muted:
            return
        text = words.mend(text)
        if not words.clean(text):
            if final:
                self.partial, self.began = "", 0.0
                self.partial_prefix = None
            return
        self.partial_prefix = prefix
        self.last_word = time.monotonic()
        self.began = self.began or at
        self.voice_onset = onset
        rolling = bool(self.parts.pilot and self.parts.pilot.rolling)
        # "Stop" never waits for a pause.
        monitoring = any(getattr(w, "repeat", False) for w in self.watches)
        if words.is_stop(text) and (self._opening or self.busy or self.trial or rolling or self.speaking or monitoring) or rolling and words.is_enough(text):
            if prefix is not None:
                self._retire_reply()
            self.partial, self.begun, self.began = "", None, 0.0
            self._voice("hush")
            if self.parts.pilot:
                self.parts.pilot.drop_side()
            return self._stop() if self._opening or self.busy or self.trial or rolling or monitoring else None
        if not final:
            self.partial = text
            if self.phase == "holding" and words.verdict(text, self.question) == "no" and words.only_answer(text) and len(words.clean(text).split()) > 1:
                pass                                                            # a clear no is short: the voice ends the sentence soon
            if self.phase == "listening":
                self.line, self.sub, self.yours, self.took, self.shown_at = text, "", True, "", time.time()
            return
        self._commit(text)

    def _half(self, text: str) -> None:
        """A finished short command does not have to wait for the pause after it."""
        from . import reflex, words
        # A held request is one sentence through release. Even a queued
        # preview can still change before its final read. Stop runs in _heard.
        if self._opening or self.pushing or self.settling:
            return
        text = words.mend(text)
        if not self.open or self.muted or self.job or self.busy or self.dictating or self.waiting or self.phase != "listening" or words.clean(text) == words.clean(self.tried) or words.stump(text) or self._begun(text, prefix=self.partial_prefix) != text:
            return
        p = self.parts.pilot
        if not p or words.mode(text) or words.is_goodbye(text) or self.parts.routine(text):
            return
        # A preview can revise a numbered choice just like a named button.
        if not p.may_choose(text) and reflex.shaped(text, preview=True):
            self.begun = None
            self.tried = text
            self._begin(Next(text), quick=True)

    def _commit(self, text: str) -> None:
        """A whole sentence was heard."""
        began, onset = self.began, self.voice_onset
        self.began, self.voice_onset, self.partial = 0.0, 0.0, ""
        prefix, self.partial_prefix = self.partial_prefix, None
        if self.trial and not self.trial.shown:
            self.held_final = (text, began, onset, prefix)                              # the short command decides first, or it would be done twice
            return
        if self.tried:
            text = self._rest(text)
            if not text:
                return
        self._said(text, began, False, onset, prefix)
        self.last_word = time.monotonic()

    def _rest(self, text: str) -> str:
        """What was said after the short command that is done already."""
        from . import words
        did, now, self.tried = words.clean(self.tried).split(), text.split(), ""
        for n in range(1, len(now) + 1):
            if words.clean(" ".join(now[:n])).split() == did:
                return re.sub(r"^\W*(?:(?:and|then|also)\b\W*)*", "", " ".join(now[n:]), flags=re.I)
        return text

    def _begun(self, text: str, typed: bool = False, at: float = 0.0, prefix: Prefix | None = None) -> str:
        """ "Open", a pause, "the browser": one request."""
        from . import words
        if self.begun and typed == self.begun[2]:
            if prefix is self.begun:
                return words.whole(prefix[0], text)
            elapsed = time.monotonic() - self.begun[1]
            if elapsed >= CONTINUE + COLD_PUSH:
                return text
            # Count the pause, not time spent speaking or transcribing the reply.
            if not typed and (start := at or self.began):
                elapsed -= max(0, time.time() - start)
            if elapsed < CONTINUE:
                return words.whole(self.begun[0], text)
        return text

    # ---- something was said or typed ----

    def _said(self, text: str, at: float = 0.0, typed: bool = False, onset: float = 0.0, prefix: Prefix | None = None) -> None:
        from . import words
        # A final may have waited for a quick command to finish.
        if onset and not self._current_capture(onset, text):
            return
        t = text.strip() if typed else words.mend(text)
        if not words.clean(t):                                                 # a breath is sometimes written down as "."
            return
        opening, self._opening = self._opening, None
        if prefix is not None and prefix is not self.begun and not words.is_stop(t):
            return  # a deferred final lost its original request
        if typed and self.begun and not self.begun[2]:
            self._retire_reply()
        if self.phase == "holding":
            v = words.verdict(t, self.question)
            late = at and at <= self.asked_at + (CLICK if typed else 0)         # it must have begun after the question was there
            # A question or quotation that sounds like an answer must not
            # become a queued command, even on the prompt's exact clock tick.
            if v is None and late and words.verdict(words.clean(t)) is None:
                return self._wait(Next(t, direct=True, from_voice=not typed))
            if v is None or v == "yes" and (not at or late or not typed and self._echo(t, at)):
                self.sub = BY_HAND if self.manual_approval.is_set() else "Please say yes or no" if v is None else "Say yes or no"
                return
            if v == "no" and not words.only_answer(t) and not words.is_stop(t):
                self.instead = True                                            # "no, send it to Ada instead"
                self._forget()
                self.waiting.append(Next(self._corrected(t), shown=t, first=LEAD.sub("", t), from_voice=not typed))
            return self._reply(v == "yes", onset=onset)
        if words.is_stop(t):
            return self._stop()
        if (not typed and self.parts.pilot and self.parts.pilot.answering_chess_side(t)
                and (self._talks() or 0 < at <= self.quiet_since)):
            return  # part of our own question, not a choice
        if self.dictating:
            if words.ends_dictation(t):
                self.dictating = False
                return self._tell("Dictation is off", aloud=False)
            return self._write(t)
        if self.open and words.is_goodbye(t):
            self._voice("hush")
            return self._hang_up()
        mode = words.mode(t)
        if mode and self.begun and words.reminder_start(self.begun[0]) and self._begun(t, typed, at, prefix) != t:
            mode = None  # "Remind me tomorrow" ... "stop talking" names a future action.
        if mode:
            self.begun = None
        if mode and self.parts.pilot:
            self.parts.pilot.drop_side()
        if mode == "hush":
            self._quiet(True)
            return self._tell("Quiet mode is on", aloud=False)
        if mode == "loud":
            self.quiet = False
            return self._tell("I can talk again")
        if mode == "dictate":
            if not self.open:
                return self._tell("Dictation needs the microphone. Start talking first", aloud=False)
            if self.end_after or self.is_down and self.pushing:                # the microphone is only open while the key is held
                return self._tell("Tap the key instead of holding it, then say “dictation”", aloud=False)
            self.dictating, self.written = True, []
            self.book += 1
            return self._put("Dictating", "Say “done” to end")
        if self.begun and words.typing_start(self.begun[0]) and (joined := self._begun(t, typed, at, prefix)) != t:
            lead, _, _, target = self.begun
            self.begun = None
            return self._request(Next(joined, direct=True, began=at or time.time(), typing=(target or (), lead, t)))
        if opening and not typed and onset and onset < opening[1] + APP_SUFFIX:
            # Join only a known suffix. Never interpret another command as an app.
            pending, _, name, first = opening
            full = name + " " + words.clean(t)
            if full in self._installed and not words.bare_question(t):
                if not self._current_capture(first, pending.goal):
                    return  # the suffix identifies no command on its own
                t = pending.goal.rstrip(" .!…") + " " + t
        n = Next(t, direct=True, began=at or time.time(), from_voice=not typed)
        # Join only the owner's words from the same input. A routine, the
        # private return phrase and other programs each stand on their own.
        if not (self.locked or self.closing or self._returning(n) or self.parts.routine(t)):
            n.goal = self._begun(t, typed, at, prefix)
            pending = words.continuable(n.goal)
            target = None
            if pending and words.typing_start(n.goal):
                target = self.parts.pilot.typing_target() if self.parts.pilot else ()
            self.begun = (n.goal, time.monotonic(), typed, target) if pending else None
            if pending and not typed and self.open and not self.end_after:
                # Keep listening. No history entry, speech or speculative action.
                if not self.job and not self.busy:
                    self._put(n.goal, "Listening…")
                    self.yours = True
                return
        else:
            self.begun = None
        if (not typed and self.open and not (self.job or self.busy or self.waiting or self.locked
                or self.pushing or self.settling or self.end_after or self.closing or self.dictating)
                and self.phase == "listening" and not getattr(self.parts.pilot, "_open_question", False)
                and not words.bare_question(n.goal)
                and (m := re.fullmatch(r"(?:open|launch|start) (.+)", words.clean(n.goal)))
                and m[1] in self._installed and any(a.startswith(m[1] + " ") for a in self._installed)):
            received = time.monotonic()
            self._opening = n, received, m[1], onset or received
            self._put(n.goal, "Listening…")
            self.yours = True
            return
        self._request(n)

    def _echo(self, t: str, at: float = 0.0) -> bool:
        """Terp may hear itself read the question out. A yes that stands in the question counts only once it is quiet."""
        from . import words
        ours = set(words.clean(self.question).split())
        return (self.speaking or time.time() - self.quiet_since < .4 or 0 < at < self.quiet_since) and set(words.clean(t).split()) <= ours

    def _routine_for(self, n: Next) -> Any:
        if n.source != "you" or n.typing is not None or n.of is not None:
            return None
        r = self.parts.routine(n.goal)
        p = self.parts.pilot
        if r and n.direct and self.talk_ and getattr(p, "_open_question", False) and p.routine_answer(n.goal, r.name):
            return None
        return r

    def _request(self, n: Next) -> None:
        self._opening = None
        if not n.direct:
            self._retire_reply()
        if self.phase == "holding" and n.source == "you" and not n.done:
            return
        if self.dictating and n.source == "you":
            self.dictating = False
        if self.closing:
            return n.over(Outcome("stopped", "TerpPilot is closing"))
        if self.locked:
            return n.over(Outcome("error", LOCKED))
        mine = n.source == "you"
        if self.job and mine and self.job.source != "you" and not self.halting:         # the user comes first
            self.instead = True
            self._halt()
            self.waiting.appendleft(n)
            return
        if self.job and mine and n.typing is None and self.job.source == "you" and not self.trial and not self.amend and not self.halting and corrects(n.goal) and self.job.goal != "undo that":
            # It ends where it is and goes on from there with the correction.
            n.goal, n.shown, n.first = self._corrected(n.goal), n.goal, LEAD.sub("", n.goal)
            self.amend = n
            self.sub = f"Changing it: {cut(flat(self.amend.shown), 44)}"
            return self._halt()
        if self.job or self.busy or self.waiting:
            return self._wait(n)
        if self._returning(n):
            return self._begin(n)
        r = self._routine_for(n)
        if r:
            return self._run(r)
        self._begin(n)

    def _corrected(self, t: str) -> str:
        """The request as it stands after the correction. How far the first try got is in the talk: those words may come from a window, so they are not the user's."""
        n = self.job
        if not n or n.source != "you":                                         # what another program asked for never becomes the user's own words
            return t
        return f"{n.goal}\n(Corrected by the user: {t})"

    def _wait(self, n: Next) -> None:
        if len(self.waiting) >= (MANY if n.source == "you" else MANY // 2):         # programs leave room for the user
            self.sub = "That is too much at once. Tell me again when I am done"
            return n.over(Outcome("error", "Too many requests are waiting already"))
        self.waiting.append(n)
        n.tell("waiting")
        self.sub = f"Next: {cut(flat(n.shown or n.goal), 44)}"

    # ---- dictation ----

    def _write(self, t: str) -> None:
        from . import words
        before, job, sheet, book, text = self.writer, self.job, self.sheet, self.book, words.dictated(t)
        if not self.parts.pilot:
            return self._tell("My hands are still starting. Say that again in a moment", aloud=False)

        def go() -> None:
            if before:
                before.join(20)                                                # in the order they were said
            while job and self.job is job:                                      # and never into the middle of a job. One that begins later waits for this
                time.sleep(.03)
            if self.sheet != sheet or self.book != book:
                return
            try:
                self._write_now(text)
            except (Halt, core.Unsure):
                pass
            except Trouble as e:
                self._do(self._no_dictation, sentence(e), book)
            except Exception as e:
                log.error("dictation: %s", trace(e))
                self._do(self._no_dictation, "I could not write that.", book)
        self.writer = threading.Thread(target=go, name="writer", daemon=True)
        self.writer.start()
        self.shown_at, self.line, self.yours = time.time(), t, True

    def _write_now(self, text: str | None) -> None:
        from . import gate
        s = self.parts.desktop.current()
        if not s:
            raise Trouble("there is no window to write in")
        if why := self.parts.shut(s):
            raise Trouble(why)
        box = s.focused()
        if box is not None and box.secret:
            raise Trouble("that is a password box, so I write nothing there")
        if text is None:
            # Only what was dictated last, and only if it still stands there. Ctrl+Z could take back something else.
            last = self.written[-1] if self.written else None
            if not last or box is None or last[:2] != (s.key, box.id):
                raise Trouble("I can only take back what I wrote last, where I wrote it")
            now = s.whole(box)
            if not now.rstrip("\n").endswith(last[2]) and not now.rstrip().endswith(last[2].rstrip()):
                raise Trouble("that text was changed since, so I left it alone")
            at = now.rfind(last[2].rstrip())
            s.set(box, now[:at])
            self.written.pop()
            return
        if box is not None and box.kind == "field":
            text = flat(text)                                                  # a new line would send it off
        if gate.is_shell(s, box):                                              # typed words can run there
            raise Trouble("I don't dictate into a terminal")
        if gate.question(Step(do="type", text=text), s, text, gate.Context()):
            raise Trouble("I don't dictate into that box")
        written = text + core.word_space(text)
        s.type(written)
        self.written.append((s.key, box.id if box is not None else None, written))

    def _no_dictation(self, why: str, book: int) -> None:
        """This dictation cannot go on. A newer one can."""
        if book == self.book:
            self.dictating = False
            self.book += 1
        self._tell(why, bad=True)

    # ---- a job ----

    def _returning(self, n: Next) -> bool:
        if not self.chess_report or not n.direct or n.source != "you" or n.of is not None or n.done or n.told:
            return False
        words = flat(n.goal).lower().replace("’", "'").rstrip(".!?")
        return words in {"i'm back", "im back", "i am back", "we're back", "we are back", "i've returned", "i have returned",
                         "what was the chess result", "what was the chess score", "tell me the chess score", "tell me the chess result"}

    def _begin(self, n: Next, quick: bool = False) -> None:
        self._sync_conversation()
        if self._nobody():                                                      # every way to a job leads through here: undo, a routine, one that waited
            self._rested()
            return n.over(Outcome("error", LOCKED))
        more, self.chain = n.of is not None and n.of == self.chain, n.of
        self._voice("hush")
        self.halting, self.cut_off, self.streamed, self.did, self.job = False, False, "", [], n
        self.trial = Trial(n.goal) if quick else None
        p = self.parts.pilot
        answering = (not quick and n.direct and n.source == "you" and p
                     and p.answering_chess_side(n.goal, n.began))
        # A new direct request consumes any question inside Pilot.run, including
        # an ambiguous answer. Reject callers and early replies before that.
        if p and not quick and (not n.direct or not answering and p.answering_chess_side(n.goal) or self._returning(n)):
            p.drop_side()
        if not quick and self._returning(n):
            # The owner sees and hears this once. Normal job completion would
            # copy it into history, the next model prompt and event callbacks.
            report, self.chess_report = self.chess_report, ""
            self.job = None
            self._rested()
            self._tell(report)
            return self._finish_push()
        if not quick and n.source == "you" and n.of is None and not n.work and not n.enter and n.typing is None:
            current = chess_game.current_report(n.goal) if n.direct else None
            after = chess_game.after_report(current or n.goal) if n.direct else None
            if answering or after or (not current and chess_game.requested(n.goal)):
                self._report_job = n
                # “This game” reserves publication. Keep the previous report
                # until Pilot verifies a side question or publishes the result.
                if not current:
                    self.chess_report = ""
        if self.parts.pilot:
            self.parts.pilot.arm()
        if not quick:
            self.undoable = self.failed = False
            self.phase, self.since, self.line, self.sub, self.yours, self.took = "working", time.time(), n.shown or n.goal, "", True, ""
            if n.source != "you":
                self.line, self.yours = f"{cut(n.source, 30)}: {self.line}", False
                self._snap()                  # name the guest before its worker can act, even with more events queued
        talk = tuple(self.talk_) if n.source == "you" else ()                  # what the user said is not told to another program
        threading.Thread(target=self._work, args=(n, quick, more, talk, self.writer), name="job", daemon=True).start()

    def _work(self, n: Next, quick: bool, more: bool, talk: tuple, pen: threading.Thread | None) -> None:
        """On a thread of its own."""
        app, private, o = "", False, None
        started = time.monotonic()
        try:
            p = self.parts.wait_pilot(20)
            if not p:
                raise Trouble(self.parts.why("pilot") or "I can't reach the windows on this desktop")
            if pen:
                pen.join(20)                                                    # what was dictated before is written first
            if self.halting:
                raise Halt()
            try:
                s = self.parts.desktop.current()
                app, private = (s.app, bool(self.parts.shut(s))) if s else ("", False)
            except Exception:
                pass
            theirs = dict(guest=True) if n.source != "you" else {}
            if n.from_voice:
                theirs["from_voice"] = True
            if n.typing is not None:
                theirs["typing"] = n.typing
            if n.first and n.first != n.goal:
                # Try the correction locally. Unlike a microphone preview it
                # can be final, but only the full request goes to a planner.
                theirs["final_correction"] = not quick and n.source == "you" and n.of is None and not n.enter and not n.work
                o = p.run(n.first, quick=True, armed=True, more=more, talk=talk, direct=n.direct,
                          final_correction=theirs["final_correction"], from_voice=n.from_voice)
            if o is None and n.enter:
                o = n.enter(p)
                n.admitted = o is None
            if o is None and n.work:
                theirs["work"] = lambda: n.work(p)
            if o is None:
                o = p.run(n.goal, quick=quick, armed=True, more=more, talk=talk, direct=n.direct, **theirs)
        except Halt:
            o = Outcome("stopped", "Stopped")
        except (Trouble, core.Down, core.Failed, core.Unsure) as e:
            o = Outcome("error", sentence(e))
        except Exception as e:
            log.error("job: %s", trace(e))
            o = Outcome("error", "Something went wrong inside me, so I stopped. Look at what is done before you ask again")
        log.info("job %s quick=%s ms=%d", o.status if o else "none", quick, (time.monotonic() - started) * 1000)
        self._do(self._ended, n, o, quick, app, private)

    def _ended(self, n: Next, o: Outcome | None, quick: bool, app: str, private: bool) -> None:
        if self.job is not n:
            return
        self._sync_conversation()
        shown = bool(self.trial and self.trial.shown)
        self.job = self.trial = None
        self.answer_ = None                                                    # nobody waits for one any more
        reporting, self._report_job = self._report_job is n, None
        if (reporting and self.chess_report and o and o.status == "ask" and self.parts.pilot
                and self.parts.pilot.answering_chess_side("White")):
            # Only a pinned position accepts a side. “Which game?” does not.
            self.chess_report = ""
        if o and (report := getattr(o, "on_return", "")):
            # Separate the deferred reply before history, callbacks or a
            # correction can copy the outcome. A guest cannot replace it.
            o = replace(o, on_return="")
            if reporting and not self.amend and not self.halting and not private and o.status in ("done", "unproven"):
                self.chess_report = report
            elif not o.aloud:
                o = replace(o, say="The chess game ended." if o.status == "done" else "I couldn't verify the result.")
        if self.amend:
            a, self.amend, self.halting = self.amend, None, False
            did = "; ".join(cut(d, 80) for d in self.did[-6:])
            o = replace(o or Outcome("stopped"), say="Stopped, because the user corrected it. " + (f"Done until then: {did}" if did else "Nothing was done until then"))
            self._remember(n, o, app, private)
            n.over(o)
            return self._begin(a)
        if o is None:                                                          # not a short command after all: the pause decides
            if self.halting:
                self.halting = False
                self.tried, self.held_final = "", None
                self._rested()
                self._emit("clear")
                self._put("Stopped" if self.open else "")
                self._finish_push()
            elif shown:
                self._begin(n)
            else:
                self.tried = ""
                if self.held_final:
                    (text, began, onset, prefix), self.held_final = self.held_final, None
                    self._said(text, began, False, onset, prefix)
            return
        self._finish(n, o, app, private)
        if quick and self.held_final:                                           # what was said after the short command
            (text, began, onset, prefix), self.held_final = self.held_final, None
            text = self._rest(text)
            if text:
                self._said(text, began, False, onset, prefix)

    def _rested(self) -> None:
        if self.busy:
            self.phase = "listening" if self.open else "asleep"

    def _remember(self, n: Next, o: Outcome, app: str, private: bool) -> str:
        words_ = o.say or ("Stopped" if o.status == "stopped" else o.steps[-1] if o.steps else "Done")
        if n.source == "you" and n.keep_talk:
            if o.status == "ask":
                self._reply_attempts = 0
            elif self.talk_ and self._reply_attempts is not None and o.status in ("stopped", "error", "unproven", "fail"):
                # The planner sees four pairs. Keep the question and its request
                # in that window, even after repeated interrupted answers.
                if self._reply_attempts == 3:
                    self.talk_ = self.talk_[-8:-6] + self.talk_[-4:]
                else:
                    self._reply_attempts += 1
            else:
                self._reply_attempts = None
            pair = [f"user: {n.shown or n.goal}", f"terp: {words_}"]
            if o.status == "declined" or getattr(o, "withheld", False):
                pair = ["user: (private)", f"terp: {o.status}"]
            elif getattr(o, "web", False) and not private and (not n.shown or n.shown == n.goal):
                pair = [core.WebLine(line) for line in pair]
            self.talk_ = (self.talk_ + pair)[-12:]
        if n.keep_history and not n.work and (n.enter is None or n.admitted) and self.parts.remember:
            self.parts.remember(n.shown or n.goal, replace(o, say=words_), app, private)
        return words_

    def _finish(self, n: Next, o: Outcome, app: str, private: bool) -> None:
        self._rested()
        halted, self.halting = self.halting, False
        said = self._remember(n, o, app, private)
        self.took = "" if o.status == "ask" or o.ms < 50 else f"{o.ms / 1000:.1f} s"
        self.failed = o.status == "error"
        self.line, self.sub, self.yours, self.shown_at = said, "", False, time.time()
        self.undoable, self.undo_at = o.undo and o.status != "stopped", time.time()
        self._emit("rest", outcome=o)
        spoken, self.streamed = self.streamed.strip(), ""
        if self.unseen() and not self.open and not halted and (o.ms > LONG or o.status in ("ask", "unproven")):
            self.parts.later(self.parts.notify, "Done" if o.status in ("done", "answer") else "Look at this", "" if private else said)
        voice = getattr(o, "voice", None)                                       # "" if all of it was said already
        if (o.aloud or voice) and not halted and not self.cut_off:
            rest = voice if voice is not None else o.say[len(spoken):].strip() if o.say.startswith(spoken) else "" if spoken else o.say
            if rest:
                self._speak(rest)
        n.over(o)
        # The steps of a routine build on each other, so nothing goes on after one that did not work.
        if halted and o.status == "stopped":                                    # _stop() has cleared the line already. What stands there now was asked for afterwards
            pass
        elif o.status in ("stopped", "declined", "error", "ask") and not self.instead and (o.status == "stopped" or n.of is not None):
            self._forget(all_=n.of is None, of=n.of)
        elif self.chain is not None and o.status not in ("done", "answer"):
            self._forget(all_=False, of=self.chain)
        self.instead = False
        if self.waiting:
            self._next()
        else:
            self._finish_push()
            if self.open:
                self.parts.later(self._names)

    def _forget(self, all_: bool = True, of: int | None = None) -> None:
        """Requests that are not done any more. Those of other programs only wait for their turn, unless the user said stop to all."""
        gone = [n for n in self.waiting if all_ or n.of is not None and n.of == of]
        self.waiting = deque(n for n in self.waiting if n not in gone)
        for n in gone:
            n.over(Outcome("stopped", "Stopped"))

    def _finish_push(self) -> None:
        """The key was let go, and everything said has been dealt with: the microphone closes."""
        if not (self.end_after and not self.settling and not self.job and not self.busy and not self._talks() and not self.waiting):
            return
        kept = self.line if self.line != "Listening" else "", self.took, self.undoable, self.yours, self.failed
        self._hang_up(keep=True)
        self.line, self.took, self.undoable, self.yours, self.failed = kept
        self.shown_at = time.time()

    def _next(self) -> None:
        """An answer is spoken to its end before the next thing begins."""
        if not self.waiting or self.job or self._talks() or self.busy:
            return
        n = self.waiting.popleft()
        if not self._returning(n) and (r := self._routine_for(n)):
            self.waiting.extendleft(reversed(self._steps(r)))
            n.over(Outcome("done", "Started"))
            return self._next()
        self._begin(n)

    def _steps(self, r: Any) -> list[Next]:
        self.runs += 1
        return [Next(g, of=self.runs) for g in self.parts.goals(r)]

    def _run(self, r: Any) -> None:
        self._voice("hush")
        self._put(r.name[:1].upper() + r.name[1:])
        self.waiting.extend(self._steps(r))
        self._next()

    def _halt(self) -> None:
        self.halting = True
        self._voice("hush")
        p = self.parts.pilot
        if p:
            p.halt()
        self._watch_epoch += 1
        if self.answer_:
            self._reply(False)

    def _stop(self, *, end_watches: bool = True) -> None:
        self._opening = None
        self._cancel_sound_check()
        if self.pushing or self.settling:
            self._hang_up()  # discard the held recording, including a queued final read
        elif self.open:
            self.discarded, self.began = time.monotonic(), 0.0
            self._voice("discard")
        self.chess_report = ""
        self._report_job = None
        self._forget()
        if end_watches:
            self.watches = [w for w in self.watches if not getattr(w, "repeat", False)]
        if not self.job:
            self._watch_epoch += 1
        a, self.amend = self.amend, None
        if a:
            a.over(Outcome("stopped", "Stopped"))                               # or whoever asked for the correction waits for ever
        self.instead, self.chain, self.dictating, self.written, self.held_final = False, None, False, [], None
        self.partial = self.tried = ""
        self.partial_prefix = None
        self.begun = None
        self.sheet += 1
        self.book += 1
        self._voice("hush")
        self.parts.later(self.parts.hush)
        p = self.parts.pilot
        if p:
            p.stop_rolling()
        if self.job:
            self._halt()
            self.line, self.sub, self.yours = "Stopping", "", False
            self.shown_at = time.time()
        else:
            self._emit("clear")
            self._put("Stopped" if self.open else "")
        if p:
            self._drop()

    def _escape(self) -> None:
        now = time.monotonic()
        if now - self.escaped < .7 and self.parts.pilot:
            self.parts.pilot.drop_side()
        if now - self.escaped < .7 and (self._sound_check is not None or self.job or self.speaking or self.dictating or self.parts.pilot and self.parts.pilot.rolling
                                       or any(getattr(w, "repeat", False) for w in self.watches)):
            self._stop()
        self.escaped = now

    # ---- what the pilot tells while it works ----

    def tell(self, what: str, **more: Any) -> bool | None:
        """The pilot's `emit`, from any thread. In this order, and all of it before the job counts as over."""
        if what == "said" and more.pop("before_open", False):
            # The worker cannot race ahead of the UI queue and take focus
            # before the owner sees the result. A withdrawn report stays private.
            job, done, shown = self.job, threading.Event(), False

            def publish() -> None:
                nonlocal shown
                try:
                    if (job is None or job is not self.job or job is not self._report_job or not job.direct
                            or self.phase != "working" or self.halting or self.locked or self.closing):
                        return
                    self.chess_report = ""
                    self._on(what, more, self._watch_epoch)
                    self._snap()
                    shown = True
                finally:
                    done.set()

            if threading.current_thread() is self._thread:
                publish()
            else:
                self._do(publish)
                while not done.wait(.25):
                    if self.over.is_set() or self.closing or self.halting or self.job is not job:
                        return False
            return shown
        self._do(self._on, what, more, self._watch_epoch)

    def _on(self, what: str, more: dict[str, Any], watch_epoch: int) -> None:
        # A Stop can already be queued when the pilot reports a new watch.
        if what in ("watch", "unwatch") and (watch_epoch != self._watch_epoch or self.halting or self.closing or self._nobody()):
            return
        if what == "thinking":
            if self.phase == "working":
                self.sub = "Thinking"
        elif what == "step":
            text = str(more.get("text") or "")
            if more.get("ok", True):
                self.line, self.sub, self.yours, self.shown_at, self.took = text, "", False, time.time(), ""
                self.did.append(text)
            if self.job:
                self.job.tell("step", text=text, ok=bool(more.get("ok", True)))
        elif what == "said":
            if self.phase == "working" and not self.halting:
                s = str(more.get("text") or "")
                self.streamed = (self.streamed + " " + s).strip()
                self.line, self.sub, self.yours, self.shown_at = self.streamed, "", False, time.time()
                if not self.cut_off:
                    self._speak(s)
        elif what == "watch":
            w = more.get("watch")
            if w is not None:
                if getattr(w, "repeat", False) and self.parts.shut(w.screen):
                    return
                same = getattr(w, "same", None)
                self.watches = [o for o in self.watches if not (same and same(o))] + [w]
        elif what == "unwatch":
            self.watches = []
        elif what == "routine":                                                 # "open Files and start work mode": it comes right after this job
            r = self.parts.routine(str(more.get("name") or "")) if self.job and self.job.source == "you" and self.job.of is None else None
            if r:
                rest = [Next(more["then"], of=self.runs + 1)] if more.get("then") else []
                self.waiting.extendleft(reversed(self._steps(r) + rest))
        elif what == "numbers":
            self.numbered = bool(more.get("frames"))
        self._emit(what, **more)

    def room(self, w: Any) -> bool:
        same = getattr(w, "same", None)
        return len(self.watches) < MANY or any(same and same(o) for o in list(self.watches))

    # ---- asking ----

    def approve(self, question: str) -> bool:
        """On the job's thread. Waits for the user, and for nobody else: what is not answered is a no."""
        got, said = threading.Event(), [False]

        def reply(yes: bool) -> None:
            said[0] = yes
            got.set()
        self._do(self._ask, question, reply)
        while not got.wait(.25):
            if self.over.is_set() or self.closing:
                return False
        return said[0]

    def _ask(self, question: str, reply: Callable[[bool], None]) -> None:
        if self.halting or self.closing or self.locked or not self.job:
            return reply(False)
        self._retire_reply()
        if self.job.source != "you":
            question = f"Another program on this PC ({cut(flat(self.job.source), 30)}) asked for this. {question}"
        if self.trial:
            self.trial.shown = True
        self.manual_approval = threading.Event()
        # A held request can still finish with capture closed or hands-free recognition disabled.
        voice = self.parts.voice
        if (self._manual_saving.is_set() or self.settings.get("manual_approval")
                or getattr(voice, "capture_done", False) is True or getattr(voice, "can_hear_reply", True) is False):
            self.manual_approval.set()
        self.answer_, self.phase, self.question = reply, "holding", question
        # The terminal and the bar send this timestamp back as the question's identity.
        self.asked_at = self.shown_at = max(time.time(), math.nextafter(self.asked_at, math.inf))
        self.line, self.yours = "Should I do this?", False
        self.sub = BY_HAND if self.manual_approval.is_set() else "Say yes or no" if self.open and not self.muted else ""
        self.partial = ""                                                      # a yes from before the question does not count
        self.partial_prefix = None
        self.job.tell("hold", question=question)
        self._emit("hold", question=question, asked=self.asked_at)
        self._snap()                                                           # shown before it is spoken
        self.voice_after = time.monotonic()
        if self.unseen():
            self.parts.later(self.parts.notify, "TerpPilot needs your yes", question + "\nNothing happens until you answer in the bar, or with “terppilot yes” or “terppilot no” in a terminal.", True)
        if self.open and not self.quiet and self.settings.get("speaks"):
            q = flat(question)
            prompt = cut(q, 200) + " There is more on the screen." if len(q) > 240 else q.rstrip(".?") + "."
            self._voice("say", prompt + " " + (BY_HAND if self.manual_approval.is_set() else "Should I?"))

    def _reply(self, yes: bool, *, by_hand: bool = False, onset: float = 0.0) -> None:
        if yes and not by_hand and (self.settings.get("manual_approval") or self.manual_approval.is_set()):
            self.manual_approval.set()
            self.sub = BY_HAND
            return
        if yes and onset:
            # The final may have waited behind a preview, another utterance or a reconnect.
            current = getattr(self.parts.voice, "current_reply", None)
            if (not max(self.discarded, self.voice_after) < onset <= time.monotonic()
                    or current and current(onset) is False):
                return
        reply, self.answer_ = self.answer_, None
        if not reply:
            return
        self.question, self.phase, self.line, self.sub, self.yours = "", "working", "On it" if yes else "Leaving it", "", False
        self._voice("hush")
        self._emit("answered", yes=yes)
        if self.unseen():
            self.parts.later(self.parts.unnotify)
        reply(yes)

    # ---- now and then ----

    def _tick(self) -> None:
        now, wall = time.monotonic(), time.time()
        if self._opening and (age := now - self._opening[1]) >= APP_SUFFIX:
            if (not self.open or self.phase != "listening" or self.muted or self.busy or self.job or self.locked
                    or self.closing or self.pushing or self.settling or self.end_after or age >= 6
                    or not self._current_capture(self._opening[3], self._opening[0].goal)):
                self._opening = None
            elif not (self.partial or self.began or self.voice_state in ("hearing", "reading")):
                pending, self._opening = self._opening[0], None
                self._request(pending)
        if self.begun and (age := now - self.begun[1]) >= CONTINUE:
            # Speech can start on time but take many noisy windows to reach
            # "hearing". Only the capture clock can settle that boundary.
            if self.begun[2] or not self.open or age >= CONTINUE + COLD_PUSH:
                self._retire_reply()
        if self.watches and not self.looking and not self.locked and now - self.looked_at > 2:
            self._look_out()
        if self.undoable and wall - self.undo_at > 9:
            self.undoable = False
        t = self.trial
        if t and not t.shown and self.phase == "listening" and now - t.since > .3:      # it takes longer: it gets the Stop button like any other job
            t.shown = True
            self.undoable = self.failed = False
            self.phase, self.since, self.took, self.line, self.sub, self.yours = "working", wall, "", t.goal, "", True
            if self.held_final:                                                 # from here on, what is said waits its turn
                (text, began, onset, prefix), self.held_final = self.held_final, None
                text = self._rest(text)
                if text:
                    self._said(text, began, False, onset, prefix)
        if self.settling and self.open:
            still = not self.partial and self.voice_state not in ("hearing", "reading")
            elapsed = now - self.released
            if getattr(self.parts.voice, "cold_hold", False) and self.voice_state in ("loading", "hearing", "reading"):
                if elapsed > COLD_PUSH:
                    self._hang_up()
                    if not self.busy:
                        self._tell(MISSED_FINAL, bad=True, aloud=False)
            elif elapsed > (.38 if still else 6):
                self.settling = False
                if self.partial:
                    # A timeout isn't a final read. Keep an open question available for
                    # the actual answer, even if the preview already sounded like "yes".
                    self.partial, self.began, self.voice_onset, self.partial_prefix = "", 0.0, 0.0, None
                    if not self.busy and not self.job and not self.tried and not self._talks():
                        self._tell(MISSED_FINAL, bad=True, aloud=False)
                self._finish_push()
        elif self.end_after:
            self._finish_push()
        if self.waiting and not self.job and not self.busy and not self.speaking:
            self._next()
        if self.phase == "holding" and wall - self.asked_at > STALE:
            self._reply(False)
        if self.late and not self.busy and not self._talks() and not self.locked:
            waiting, self.late = self.late, []
            messages = [text for text, current in waiting if current is None or current()]
            if messages:
                self._tell(". ".join(messages))
        # What was said or done stays for a moment, then only the mark is left.
        idle = self.line and not self.speaking and not self.partial
        if idle and self.phase == "listening" and self.line not in ("Muted", "Listening") and not self.dictating and wall - self.shown_at > max(2.6, 1.2 + len(self.line) * .055):
            self._put("Listening")
        if idle and self.phase == "asleep" and wall - self.shown_at > max(4, 1.4 + len(self.line) * .06):
            self._put("")
            self.failed = False
        if self.open and not self.busy and not self.speaking and not (self.parts.pilot and self.parts.pilot.rolling) and now - self.last_word > STALE:
            self._hang_up()
        if self.numbered and self.parts.pilot and now - self.looked_again > .7:         # the numbers belong to the window they were made for
            self.looked_again = now
            self.parts.later(self.parts.pilot.look_again)
        if now - self.settings_at > 3:
            self.settings_at = now
            refresh = getattr(self.settings, "refresh", None)
            if refresh:
                refresh()

    def _look_out(self) -> None:
        self.looking, self.looked_at, all_ = True, time.monotonic(), list(self.watches)
        visit = self._visit
        previous = {id(w): w.present for w in all_ if getattr(w, "repeat", False)}

        def go() -> None:
            news = []
            for w in all_:
                try:
                    if not self._watch_current(w, visit):
                        # Still return a result so a lock clears any pending confirmation.
                        news.append((w, "nothing", ""))
                        continue
                    s = getattr(w, "screen", None)
                    if s is not None and self.parts.shut(s):                    # it was not when the watch began
                        news.append((w, "lost", f"I stopped waiting for {w.what}, because that window is private now"))
                    else:
                        result = w.look(lambda w=w: self._watch_live(w, visit)) if getattr(w, "repeat", False) else w.look()
                        if s is not None and self.parts.shut(s):
                            result = "lost", "I stopped watching because the window became private"
                        news.append((w, *result))
                except Exception as e:
                    log.error("watch: %s", trace(e))
                    news.append((w, "lost", f"I can't watch {getattr(w, 'what', 'that')} any more"))
            self._do(self._seen, news, visit, previous)
        self.parts.later(go)

    def _watch_current(self, watch: Any, visit: int) -> bool:
        # Stop/removal and screen changes can happen while a notification
        # is in the worker queue or the voice is waiting for a quiet moment.
        return (not self.closing and visit == self._visit and not self._nobody()
                and any(w is watch for w in self.watches))

    def _watch_live(self, watch: Any, visit: int) -> bool:
        return (self._watch_current(watch, visit) and not getattr(watch.screen, "private_now", False)
                and not self.parts.shut(watch.screen))

    def _seen(self, news: list, visit: int | None = None, previous: dict[int, bool] | None = None) -> None:
        self.looking = False
        if visit is None:
            visit = self._visit
        for w, kind, text in news:
            if w not in self.watches:
                continue
            repeating = getattr(w, "repeat", False)
            if self.closing or self.locked or repeating and not self._watch_live(w, visit):
                if kind == "lost":
                    self.watches.remove(w)
                elif repeating:
                    # A read that straddled a lock must not count, even
                    # if the owner returned before this callback ran.
                    w.withheld((previous or {}).get(id(w), False))
                continue
            if kind == "nothing":
                continue
            current = None
            if kind != "happened" or not repeating:
                self.watches.remove(w)
            else:
                current = lambda w=w: self._watch_live(w, visit)
            if kind == "happened":
                self.parts.sound("complete", current)
            if self.unseen():
                def notify(message=sentence(text), live=current):
                    if live is None or live():
                        self.parts.notify("TerpPilot", message)
                self.parts.later(notify)
            self._announce(sentence(text), current)

    # ---- telling ----

    def _put(self, line: str, sub: str = "") -> None:
        self.line, self.sub, self.yours, self.took, self.shown_at = line, sub, False, "", time.time()

    def _tell(self, text: str, bad: bool = False, aloud: bool = True) -> None:
        self.failed = bad
        self._put(text)
        if aloud:
            self._speak(text)

    def _speak(self, text: str) -> None:
        if self.settings.get("speaks") and not self.quiet and not self.locked:
            self.spoke = time.monotonic()
            self._voice("say", text)

    def _talks(self) -> bool:
        """Is something being said, or about to be? The sound begins a moment after say(), and never where no voice works."""
        return self.speaking or time.monotonic() - self.spoke < 10 and getattr(self.parts.voice, "pending", False) is True

    def ring(self, rung: Any) -> None:
        """A timer is due. The sound and the notification are done already."""
        self._do(lambda: self._announce(str(getattr(rung, "words", "") or "Your timer is done")))

    def _announce(self, text: str, current: Callable[[], bool] | None = None) -> None:
        """After the question, or the job."""
        if self.busy or self.job or self._talks() or self.locked:
            self.late.append((text.rstrip("."), current))
        elif current is None or current():
            self._tell(text)
        self.refresh()
