"""Finds and makes the parts of TerpPilot, in the order in which they are needed, each on its own so that a slow or missing one holds up nobody else.

    at once         settings, the key to talk
    right after     services (timers, notes), windows, the pilot
    then            the voice, a warm brain, whether the screen is locked"""
from __future__ import annotations

import logging
import os
import queue
import re
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable

from . import core
from .core import Down, Outcome, Trouble

log = logging.getLogger("terp")


def own_log() -> None:
    """What happened and how long it took, never what was said or what stood in a window."""
    from logging.handlers import RotatingFileHandler
    if log.handlers:
        return

    class Own(RotatingFileHandler):
        def _open(self):                # not through umask: that holds for all threads, and a folder made under it cannot be entered
            return open(self.baseFilename, self.mode, encoding=self.encoding, opener=lambda path, flags: os.open(path, flags, 0o600))
    try:
        h: logging.Handler = Own(core.folder("cache") / "terppilot.log", maxBytes=300_000, backupCount=1, encoding="utf-8")
    except OSError:
        h = logging.NullHandler()
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname).1s %(message)s"))
    log.addHandler(h)
    log.setLevel(logging.INFO)
    log.propagate = False


def brain_choice(settings: Any) -> str:
    refresh = getattr(settings, "refresh", None)
    if refresh:
        refresh()                           # an installer choice can predate the next settings poll
    choice = settings.get("brain") or "claude"
    if choice == "none":
        raise Down("Short commands only. For longer requests, choose a brain in Settings.")
    return choice


class Brains:
    """The brains the settings ask for, kept warm between jobs."""

    def __init__(self, make: Callable[[bool, bool], Any], settings: Any = None):
        self.make = make                                    # (thinking, web) -> Brain. Raises Down if there is none
        self.settings = settings
        self.lock, self.kept, self.count = threading.Lock(), {}, 0

    def _get(self, slot: str) -> Any:
        while True:
            with self.lock:
                have, n = self.kept.get(slot), self.count
            if have:
                if self.settings is not None:
                    brain_choice(self.settings)
                    # Refresh can retire this very slot while checking the file.
                    with self.lock:
                        if self.count != n:
                            continue
                return have
            made = self.make(slot != "planner", slot == "web")           # outside of the lock: it can take a moment
            with self.lock:
                if self.count == n and self.kept.setdefault(slot, made) is made:
                    return made
            made.close()                                    # the settings changed meanwhile, or somebody else was sooner

    def planner(self) -> Any:
        return self._get("planner")

    def thinker(self, web: bool = False) -> Any:
        return self._get("web" if web else "thinker")

    def reset(self, *, later: Callable | None = None) -> None:
        """Detach all roles now. Only closing the old instances may wait."""
        with self.lock:
            self.count += 1
            old, self.kept = list(self.kept.values()), {}
        if later is not None and old:
            later(self._close, old)
        else:
            self._close(old)

    @staticmethod
    def _close(old: list[Any]) -> None:
        for b in old:
            try:
                b.close()
            except Exception as e:
                log.error("brain.close: %s", type(e).__name__)

    def warm(self) -> None:
        """The first answer takes longest, so what can be done before is done when a call opens."""
        try:
            self.planner().warm()
        except Down:
            pass                                            # it is said when it is needed

    @property
    def name(self) -> str:
        with self.lock:
            return " and ".join(dict.fromkeys(str(b.name) for b in self.kept.values()))


class FakeBrain:
    """For tests and demos: answers from a file. {"answers": [{"if": "words in the question", "say": "what it writes"}], "else": "...", "delay": 0}
    {Name} in it becomes the id of the control called Name. With "once": true it is given only once, with "each": .5 it takes that long to write every further line."""
    name, room, sees, near, ended = "fake", 48_000, False, False, True

    def __init__(self, file: str):
        import json
        self.d = json.loads(Path(file).read_text("utf-8"))
        self.halted, self.used = threading.Event(), set()

    def ask(self, text: str, picture: bytes | None = None, on_text: Callable[[str], None] | None = None) -> str:
        self.halted.clear()
        if self.halted.wait(float(self.d.get("delay", 0))):
            raise core.Halt()
        goal = re.match(r'Goal: ("(?:[^"\\]|\\.)*")', text)                # what was asked before, and the window, stand behind it
        low = (goal[1] if goal else text).lower()
        n, a = next(((n, a) for n, a in enumerate(self.d.get("answers", [])) if n not in self.used and str(a.get("if", "")).lower() in low), (0, None))
        if a:
            if a.get("once"):
                self.used.add(n)
            got = a["say"]
        else:
            got = self.d.get("else", '{"do":"fail","say":"The fake brain has no answer for that"}')
        got = got if isinstance(got, str) else "\n".join(core.quote(s) for s in got)
        got = re.sub(r"\{([A-Z][\w ]*)\}", lambda m: (re.search(r"\[(\d+)\] (?!text)\w+ \"" + re.escape(m[1]) + r"\"", text) or [0, "0"])[1], got)
        if on_text:
            for n, line in enumerate(got.splitlines(True)):
                if n and self.halted.wait(float((a or {}).get("each", 0))):
                    raise core.Halt()
                on_text(line)
        return got

    def stop(self) -> None:
        self.halted.set()

    def fresh(self) -> None: ...
    def warm(self) -> None: ...
    def close(self) -> None: ...


def voice_settings(s: Any) -> dict[str, Any]:
    """The settings as voice/talk.py calls them."""
    ears, voice = s.get("ears") or "", s.get("voice") or ""
    return dict(ears="off" if ears in ("none", "off") else "server" if ears == "server" or s.get("ears_address") else "local", ears_model=s.get("ears_model") or (ears if ears not in ("local", "server", "none", "off") else ""),
                ears_address=s.get("ears_address") or "", ears_server_model=s.get("ears_server_model") or "", ears_key=s.get("ears_key") or "",
                voice="off" if voice == "off" else "server" if s.get("voice_address") else "local", voice_name="" if voice == "off" else voice,
                voice_address=s.get("voice_address") or "", voice_server_model=s.get("voice_server_model") or "", voice_key=s.get("voice_key") or "",
                language=(s.get("language") or "").replace("-", "_").split("_")[0].lower(), speed=round(100 * float(s.get("speed") or 1)), voice_level=int(s.get("voice_level") or 100), mic=s.get("mic") or "", barge=bool(s.get("barge", True)))


USE = dict(server="local", anthropic="api")                 # as brains/ calls them


def brain_settings(s: Any) -> dict[str, dict]:
    """The settings as brains/ wants them."""
    def one(brain: str, model: str) -> dict[str, Any]:
        d: dict[str, Any] = dict(use=USE.get(brain, brain), model=s.get(f"{brain}_{model}") or (s.get("server_model") if brain == "server" else "") or "")
        if brain == "server":
            d.update(address=s.get("server_address") or "", key=s.get("server_key") or "")
            if s.get("server_sees"):
                d["sees"] = True
            if s.get("server_thinks"):
                d["thinks"] = True
        if brain == "anthropic":
            d["key"] = s.get("anthropic_key") or "ANTHROPIC_API_KEY"
        return d
    brain = brain_choice(s)
    return dict(brain=one(brain, "model"), thinker=one(s.get("thinker") or brain, "thinker"))


BRAIN = re.compile(r"brain|thinker|(?:claude|chatgpt|server|anthropic)_\w+")          # settings that make another brain
VOICE = re.compile(r"voice\w*|ears\w*|speed|mic|speaker|language|barge")


class Parts:
    """What app.py needs of the rest. Tests give `made`: {"desktop": ..., "services": ..., "brains": ..., "voice": ..., "pilot": ..., "keys": ...}, and None for what shall be missing."""

    def __init__(self, settings: Any = None, fake: str = "", made: dict[str, Any] | None = None, tests: bool = False):
        own_log()
        self.made, self.fake, self.tests = made or {}, fake, tests or bool(fake)
        if settings is None:
            from .services.store import Settings
            settings = Settings()
        self.settings = settings
        self.services: Any = None
        self.desktop: Any = None
        self.pilot: Any = None
        self.voice: Any = None
        self.keys: Any = None
        self.away: Any = None
        self.app: Any = None
        self.eyes: Any = None
        self.brains = self.made.get("brains") or Brains(self._brain, None if fake else settings)
        self.problems: dict[str, str] = {}
        self.asking = 0                                     # the notification of the question that is open
        self.events = {n: threading.Event() for n in ("services", "desktop", "pilot", "voice", "keys")}
        self.begun = time.monotonic()
        self.took: dict[str, float] = {}
        self.work: queue.SimpleQueue = queue.SimpleQueue()
        self._history_pending: deque = deque()
        self._history_lock = threading.Lock()
        self._history_active = False
        self._history_generation = 0
        self._history_clearing = False
        self.closed = False
        for n in range(3):
            threading.Thread(target=self._worker, name=f"later-{n}", daemon=True).start()

    # ---- starting ----

    def start(self, app: Any) -> None:
        self.app = app
        on = getattr(self.settings, "on_change", None)
        if on:
            on(self._changed)
        threading.Thread(target=self._part, args=("keys", self._keys), name="start-keys", daemon=True).start()
        threading.Thread(target=self._rest, name="start", daemon=True).start()

    def _rest(self) -> None:
        self._part("services", self._services)
        self._part("desktop", self._desktop)
        self._part("pilot", self._pilot)
        threading.Thread(target=self._part, args=("voice", self._voice), name="start-voice", daemon=True).start()
        from . import words
        self.later(words.warm)
        if self.fake or not self.tests:
            try:
                from .away import Away
                self.away = Away(self.app.away)
            except Exception as e:
                log.error("away: %s", type(e).__name__)
        if not self.tests:
            self.later(self.brains.warm)
        self.later(self._ready)
        if not self.tests:
            self.later(self.app_names)

    def _ready(self) -> None:
        """What the first request would wait for: rules that are read once, and the first look at the window in front."""
        from . import reflex
        if self.away:
            self.away.ready.wait(3)
        s = self.desktop.current() if self.desktop and not (self.away and self.away.now()) else None
        if s and not self.shut(s):
            s = s.twin()
            s.read()
            reflex.match("scroll down", s, self.desktop)

    def _part(self, name: str, make: Callable[[], Any]) -> None:
        from .app import trace
        try:
            got = self.made[name] if name in self.made else make()
            setattr(self, name, got)
            if got is None:
                self.problems.setdefault(name, "It is not there")
            else:
                self.problems.pop(name, None)
        except Trouble as e:
            self.problems[name] = str(e)
        except ImportError as e:
            self.problems[name] = f"a package is missing: {e.name or e}"
            log.error("%s: %s", name, trace(e))
        except Exception as e:
            self.problems[name] = f"it did not start ({type(e).__name__})"
            log.error("%s: %s", name, trace(e))
        self.took[name] = round(time.monotonic() - self.begun, 3)
        log.info("%s %s after %.2f s", name, "ready" if getattr(self, name) is not None else "missing", self.took[name])
        self.events[name].set()
        self.app.came(name)

    def _keys(self) -> Any:
        from .hotkeys import Hotkeys
        source = object()                           # distinct from a hold sent by the command line
        k = Hotkeys(lambda: self.app.key(True, source), lambda: self.app.key(False, source), self.app.escape)
        k.cancel = lambda: self.app.cancel_key(source)
        k.changed = lambda: self.app.came("keys")
        k.use(self.settings.get("hotkey") or "")
        for why in k.why:
            log.info("keys: %s", core.cut(why, 120))
        return k

    def _services(self) -> Any:
        from .services import LinuxServices
        return LinuxServices(settings=self.settings)

    def _desktop(self) -> Any:
        from . import desktops
        d = desktops.pick(closed=getattr(self.services, "closed", None))
        if self.services:
            self.services.desktop = d
        return d

    def _pilot(self) -> Any:
        from .pilot import Pilot
        if not self.desktop:
            raise Trouble(self.why("desktop"))
        p = Pilot(self.desktop, self.services, self.brains.planner, self.brains.thinker, sight=self._sight, approve=self.app.approve, emit=self.app.tell)
        p.room, p.mine = self.app.room, lambda: bool(getattr(self.app, "settings_open", lambda: False)())
        p.lang = lambda: voice_settings(self.settings)["language"].lower()
        p.routines = lambda: [r.name for r in self.services.routines.all()] if self.services and self.app.job and self.app.job.of is None else []      # one that starts another could go round for ever
        sv = self.services
        if sv:
            sv.keep, sv.stopped, sv.changed, sv.app = p.keep, lambda: p.halted, self.app.refresh, self._app
            sv.guest = lambda: bool(self.app.job and self.app.job.source != "you")
            sv.start(self.app.ring)
        return p

    def _voice(self) -> Any:
        if self.settings.get("ears") in ("none", "off") and not self.settings.get("speaks"):
            raise Trouble("it is switched off in the settings")
        from .voice.talk import Talk
        a = self.app
        v = Talk(voice_settings(self.settings), captured=a.captured, level=a.level, state=a.voice_is, note=a.voice_says, cut=a.voice_cut)
        v.warm()
        return v

    def _brain(self, thinking: bool, web: bool) -> Any:
        if self.fake:
            return FakeBrain(self.fake)
        from . import brains
        return brains.pick(brain_settings(self.settings), "thinker" if thinking else "planner", web)

    def _sight(self, screen: Any) -> Any:
        if self.eyes is None:
            try:
                from .eyes import Eyes
            except ImportError:
                return None
            self.eyes = Eyes(self.desktop, lambda: bool(self.settings.get("pictures")), getattr(self.services, "closed", None))
        return self.eyes.sight(screen)

    def _app(self, name: str) -> tuple[str, str] | None:
        apps = getattr(self.desktop, "apps", None)
        found = apps.find(name, loose=False) if apps else None
        return (found.name, found.id) if found else None

    # ---- while it runs ----

    def _worker(self) -> None:
        while True:
            fn, more = self.work.get()
            if fn is None:
                return
            try:
                fn(*more)
            except Exception as e:
                from .app import trace
                log.error("later: %s", trace(e))

    def later(self, fn: Callable, *more: Any) -> None:
        """Soon, on another thread."""
        self.work.put((fn, more))

    def loading(self, name: str) -> bool:
        return not self.events[name].is_set()

    def why(self, name: str) -> str:
        from .app import sentence
        return sentence(self.problems[name]) if name in self.problems else ""

    def wait_pilot(self, seconds: float) -> Any:
        self.events["pilot"].wait(seconds)
        return self.pilot

    def _changed(self, names: set[str]) -> None:
        if "hotkey" in names and self.keys:
            self.later(lambda: (self.keys.use(self.settings.get("hotkey") or ""), self.app.came("keys")))
        if any(BRAIN.fullmatch(n) for n in names):
            if isinstance(self.brains, Brains):
                self.brains.reset(later=self.later)
            else:
                self.later(self.brains.reset)
        if any(VOICE.fullmatch(n) for n in names):
            if self.voice:
                self.later(lambda: self.voice.change(**voice_settings(self.settings)))
            elif self.app:
                self.events["voice"].clear()
                threading.Thread(target=self._part, args=("voice", self._voice), daemon=True).start()
        if self.app:
            self.app.changed(names)

    def restart_voice(self) -> None:
        """There is a new model on this PC."""
        old, self.voice = self.voice, None
        if old:
            old.close()
        self._part("voice", self._voice)

    def deaf(self) -> str:
        """Why it cannot hear although there is a voice, or ""."""
        voice = self.voice
        if not type(voice).__module__.endswith("voice.talk"):
            return ""
        settings = voice_settings(self.settings)
        if settings["ears"] != "local":
            return ""
        from .voice import ears
        try:
            ears.local_name(settings)
        except Down as e:
            return str(e)
        # The installer can add the first model without changing any settings.
        # Only retry that failure on Talk. The caller still decides whether to listen.
        if voice.ears.failed and voice.ears.missing_local and self.voice is voice and not self.closed:
            self.restart_voice()
        current = self.voice
        return current.ears.failed if current else self.why("voice")

    def shut(self, screen: Any) -> str:
        """Why TerpPilot stays out of this window, or ""."""
        from . import gate
        if why := gate.off_limits(screen):
            return why
        if self.services and self.services.private(screen):
            from .closed import NO
            return NO
        return ""

    def app_names(self) -> list[str]:
        apps = getattr(self.desktop, "apps", None)
        try:
            return list(apps.names()) if apps else []
        except Exception:
            return []

    def routine(self, text: str) -> Any:
        try:
            return self.services.routine(text) if self.services else None
        except Exception:
            return None

    def goals(self, r: Any) -> list[str]:
        return list(self.services.routines.expand(r))

    def timers(self) -> list[dict]:
        t = self.services.timers
        return [dict(id=x.get("id"), at=t.when(x), what=x.get("for") or "") for x in t.all()]

    def history(self) -> list[dict]:
        # Keep disk I/O outside the lock. A read already in progress must
        # also lose its result if Clear starts and finishes while it waits.
        with self._history_lock:
            if self._history_clearing or not self.services:
                return []
            generation = self._history_generation
        rows = self.services.history.all()
        with self._history_lock:
            return rows if generation == self._history_generation else []

    def _queue_history(self, fn: Callable, *args: Any, clear: bool = False) -> None:
        # The general workers can overtake each other. A single writer keeps
        # any in-flight save before Clear and all new records after it.
        with self._history_lock:
            if clear:
                self._history_generation += 1
                self._history_clearing = True
                self._history_pending.clear()
            self._history_pending.append((fn, args, clear))
            if self._history_active:
                return
            self._history_active = True
        self.later(self._write_history)

    def _write_history(self) -> None:
        failed_clear = False
        while True:
            with self._history_lock:
                if not self._history_pending:
                    self._history_active = self._history_clearing = False
                    break
                fn, args, clear = self._history_pending.popleft()
            try:
                fn(*args)
                if clear:
                    failed_clear = False
            except Exception as e:
                if clear:
                    failed_clear = True
                log.error("history: %s", type(e).__name__)
        # The initial redraw may have preceded even the first disk write.
        if self.app:
            self.app.history_written(failed_clear)

    def clear_history(self) -> None:
        if self.services:
            self._queue_history(self.services.history.clear, clear=True)

    def remember(self, goal: str, o: Outcome, app: str, private: bool) -> None:
        if self.services:
            self._queue_history(self.services.history.add, goal, o, app, private)

    def sound(self, name: str, current: Callable[[], bool] | None = None) -> None:
        system = getattr(self.services, "system", None)
        if system and self.settings.get("sounds", True):
            def play():
                if current is None or current():
                    system.sound(name)
            self.later(play)

    def notify(self, title: str, text: str = "", urgent: bool = False) -> None:
        """For when nobody may see the bar. Only a question stays until it is answered."""
        system = None if getattr(self.services, "practice", True) else self.services.system
        if system:
            try:
                id_ = system.notify(title, core.cut(text, 600), urgent=urgent)
                self.asking = id_ if urgent else self.asking
            except Trouble as e:
                log.info("notify: %s", core.cut(str(e), 120))

    def unnotify(self) -> None:
        id_, self.asking = self.asking, 0
        if id_:
            self.services.system.unnotify(id_)

    def hush(self) -> None:
        """A timer that rings."""
        bell = getattr(getattr(self.services, "timers", None), "bell", None)
        if bell:
            bell.hush()

    def told(self) -> dict[str, str]:
        """Which parts are in use, for `terppilot status` and the doctor."""
        d = self.desktop
        hands = getattr(d, "hands", None)
        return dict(desktop=str(getattr(d, "name", "") or "none"), hands=str(getattr(hands, "name", "") or "none"), brain="fake" if self.fake else str(self.settings.get("brain") or ""),
                    voice="starting" if self.loading("voice") else (getattr(self.voice, "trouble", "") or "ready") if self.voice else "none", key=self.keys.name if self.keys and self.keys.name else "none")

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        for name, part in (("keys", self.keys), ("voice", self.voice), ("away", self.away), ("pilot", self.pilot), ("services", self.services), ("desktop", self.desktop)):
            end = getattr(part, "close", None)
            if not end:
                continue
            t = threading.Thread(target=self._shut, args=(name, end), daemon=True)      # one that hangs does not keep the others
            t.start()
            t.join(2)
        self.brains.reset()
        for _ in range(3):
            self.work.put((None, ()))

    @staticmethod
    def _shut(name: str, end: Callable[[], None]) -> None:
        try:
            end()
        except Exception as e:
            log.error("%s.close: %s", name, type(e).__name__)
