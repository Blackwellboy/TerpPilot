"""What the user sees of TerpPilot: the bar, the marks on top of other windows, the settings window, the icon in the panel.

Ui belongs to the main thread, but everything it offers may be called from any thread and returns at once. What the user does comes back through on_... on a worker thread."""
from __future__ import annotations

import queue
import sys
import threading
import traceback
from typing import Any, Callable

from ..core import Rect


class Ui:
    def __init__(self, settings: Any = None, look: Callable | None = None, do: Callable | None = None):
        self._main = threading.get_ident()
        self.settings, self._look, self._do = settings if settings is not None else {}, look, do
        self._mine: dict = {}                           # changed here, until the settings say the same
        self.on_submit = self.on_stop = self.on_talk = self.on_setting = self.on_quit = lambda *a, **k: None
        self.on_open = lambda: self.open_settings("home")
        self.on_require_manual = lambda saving: None
        self._jobs: queue.SimpleQueue = queue.SimpleQueue()
        self._loop, self._level, self._window, self._over = None, None, None, False
        from . import look as looks
        self.kind = looks.start()                       # "layer", "x11" or "wayland"
        from .bar import Bar
        from .overlay import Overlay
        from .tray import Tray
        self._glib = looks.GLib
        self._bar, self._overlay = Bar(self), Overlay(self)
        self._tray = Tray(self)
        threading.Thread(target=self._work, name="ui callbacks", daemon=True).start()

    # ---- for the other parts, from any thread ----

    def show(self, state: str, **more) -> None: self._soon(self._show, state, more)
    def ask(self, question: str, answer: Callable, keyboard: bool = False) -> None: self._soon(self._ask, question, answer, keyboard)
    def answered(self, yes: bool) -> None: self._soon(self._bar.reply, bool(yes), True)
    def keyboard(self) -> None: self._soon(self._bar.keyboard)
    def words(self, text: str) -> None: self._soon(self._bar.words, text)
    def step(self, text: str, ok: bool | None = True) -> None: self._soon(self._bar.step, text, ok)
    def note(self, text: str) -> None: self._soon(self._bar.note, text)
    def speaking(self, on: bool) -> None: self._soon(self._bar.speaking, bool(on))
    def touch(self, frame: Rect | None, amber: bool = False) -> None: self._soon(self._overlay.touch, frame, amber)
    def release(self) -> None: self._soon(self._overlay.release)
    def mark(self, frame: Rect | None, text: str = "") -> None: self._soon(self._overlay.mark, frame, text)
    def unmark(self) -> None: self._soon(self._overlay.unmark)
    def numbers(self, frames: list) -> None: self._soon(self._overlay.numbers, list(frames))
    def open_settings(self, page: str = "") -> None: self._soon(self._open, page)
    def first_start(self) -> None: self._soon(self._first_start)
    def refresh(self, what: str = "") -> None: self._soon(self._fresh, what)
    def quit(self) -> None: self._soon(self._quit)

    def clear(self) -> None:
        self._soon(self._overlay.clear)
        self._soon(self._bar.show, "hidden", True)

    @property
    def settings_open(self) -> bool:
        w = self._window
        return w is not None and bool(w.win.get_visible())

    @property
    def shown(self) -> str:
        """hidden, idle, listening, working, asking, done, trouble or typing."""
        return self._bar.state

    def level(self, x: float) -> None:
        """Many times a second, so only the latest one waits."""
        first, self._level = self._level is None, x
        if first:
            self._soon(self._hear)

    def run(self) -> None:
        self._loop = self._glib.MainLoop()
        if not self._over:
            self._loop.run()

    # ---- on the main thread ----

    def _soon(self, f, *a) -> None:
        def go():
            try:
                f(*a)
            except Exception:                           # a fault in drawing must not take the program along
                traceback.print_exc(file=sys.stderr)
            return False
        self._glib.idle_add(go, priority=self._glib.PRIORITY_DEFAULT)

    def _show(self, state, more):
        self._bar.show(state, **more)

    def _ask(self, question, answer, keyboard):
        self._bar.ask(question, answer, keyboard)

    def _hear(self):
        x, self._level = self._level, None
        self._bar.mark.hear(x or 0)
        if self._window:
            self._window.hear(x or 0)

    def _first_start(self):
        if not self.get("ready"):                      # Done may have been clicked since Talk
            self._open("welcome")

    def _open(self, page):
        from .settings import Window
        if not self._window:
            self._window = Window(self)
        self._window.open(page)

    def _fresh(self, what):
        self._mine.clear()
        self._bar.refresh()
        if self._window:
            self._window.refresh(what)

    def _quit(self):
        self._over = True
        self._overlay.close()
        self._bar.win.destroy()
        if self._loop:
            self._loop.quit()

    # ---- for the bar and the settings window: what the user did ----

    def _work(self):
        while True:
            f, a, k, then = self._jobs.get()
            out = None
            try:
                out = f(*a, **k)
            except Exception:
                traceback.print_exc(file=sys.stderr)
            if then:
                self._soon(then, out)

    def call(self, f, *a, **k):
        self._jobs.put((f, a, k, None))

    def get(self, key: str, default: Any = None) -> Any:
        if key in self._mine:
            return self._mine[key]
        v = self.settings.get(key, default)
        return default if v is None else v

    def setting(self, key: str, value: Any) -> None:
        self._mine[key] = value
        if key == "manual_approval" and value:
            saving = threading.Event()
            saving.set()
            self.on_require_manual(saving)

            def save():
                try:
                    self.on_setting(key, value)
                finally:
                    saving.clear()
            self.call(save)
        else:
            self.call(self.on_setting, key, value)

    def submit(self, text: str) -> None: self.call(lambda: self.on_submit(text))
    def talk(self) -> None: self.call(lambda: self.on_talk())
    def leave(self) -> None: self.call(lambda: self.on_quit())

    def stop(self) -> None:
        threading.Thread(target=lambda: self.on_stop(), name="stop", daemon=True).start()

    def look(self, what: str, then: Callable) -> None:
        """Asks the program for something to show. On its own thread: looking after a sign-in can take seconds."""
        self._aside(lambda: self._look(what) if self._look else None, then, lambda e: None)

    def do(self, what: str, then: Callable | None = None, **more) -> None:
        self._aside(lambda: self._do(what, **more) if self._do else "TerpPilot is not running.", then, lambda e: str(e) if type(e).__name__ in ("Trouble", "Failed", "Down") and str(e) else "That did not work.")

    def _aside(self, f, then, wrong) -> None:
        def go():
            try:
                out = f()
            except Exception as e:
                traceback.print_exc(file=sys.stderr)
                out = wrong(e)
            if then:
                self._soon(then, out)
        threading.Thread(target=go, name="ui", daemon=True).start()
