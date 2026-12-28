"""What all hands do alike once they can send one key, one button and one place: clicks, drags, combos, and typing any text on any keyboard layout.

A subclass has _open(), _code(code, down), _move(x, y), _button(code, down) and _wheel(across, down, clicks).

    hands.check     called again and again while something takes time. It ends it by raising (Halt). What is down always comes up again
    hands.place     (x, y) in real pixels -> the units of this desktop. Only needed where a screen is scaled; as it is, places go through unchanged
    hands.paste     the combo that pastes in the window in front: "ctrl+v", or "ctrl+shift+v" for a terminal. Used for what the keyboard cannot type
"""
from __future__ import annotations

import threading
import time
from typing import Callable

from ..core import Trouble, quote
from . import combo
from .keymap import Keymap

BUTTONS = {"": 0x110, "left": 0x110, "double": 0x110, "press": 0x110, "right": 0x111, "middle": 0x112}
HOWS = ("", "double", "right", "middle", "hover", "press")
GAP = .002                                  # between two keys. Quick, and slow enough for every toolkit tried


class KeyHands:
    name = ""

    def __init__(self):
        self.check: Callable[[], None] = lambda: None
        self.place: Callable[[int, int], tuple[float, float]] = lambda x, y: (x, y)
        self.paste = "ctrl+v"
        self._lock = threading.RLock()
        self._down: list[tuple] = []        # what is held now, so that nothing stays down
        self._map: Keymap | None = None

    # ---- for the subclass ----
    def _open(self) -> None: ...
    def _code(self, code: int, down: bool) -> None: raise NotImplementedError
    def _move(self, x: float, y: float) -> None: raise NotImplementedError
    def _button(self, code: int, down: bool) -> None: raise NotImplementedError
    def _wheel(self, dx: int, dy: int) -> None: raise NotImplementedError

    def _keys(self) -> Keymap | None:
        """The keyboard layout. None where nothing is known about it: then it is taken for a US one."""
        if self._map is None:
            try:
                self._map = Keymap.now()
            except Trouble:
                return None
        self._map.look()
        return self._map

    def _press(self, code: int, sym: int, down: bool) -> None:
        """One key. `sym` is what it stands for, for hands that can ask for that."""
        self._code(code, down)

    # ---- shared ----
    def scaled(self) -> None:
        """Places come in real pixels, as desktops/wayland.py counts them, and the desktop wants its own. Looks when the first one is needed, and again when it is a while ago."""
        from ..desktops.wayland import Wayland
        seen: list = [-99.0, None]

        def place(x: int, y: int) -> tuple[float, float]:
            if time.monotonic() - seen[0] > 5:
                way = Wayland()
                try:
                    seen[:] = time.monotonic(), way.layout()
                finally:
                    way.close()
            return seen[1].logical(x, y)
        self.place = place

    def _rest(self, seconds: float) -> None:
        end = time.monotonic() + seconds
        while True:
            self.check()
            left = end - time.monotonic()
            if left <= 0:
                return
            time.sleep(min(left, .015))

    def _hold(self, code: int, sym: int = 0) -> None:
        self._down.append((self._press, code, sym))
        self._press(code, sym, True)

    def _hold_button(self, code: int) -> None:
        self._down.append((self._button, code))
        self._button(code, True)

    def _let_go(self, count: int | None = None) -> None:
        """Lets go of the last `count`, or of everything, in the turned order."""
        for _ in range(len(self._down) if count is None else count):
            what, *args = self._down.pop()
            try:
                what(*args, False)
            except Exception:               # the desktop is gone: then nothing is down there either
                if count is not None and not self._down:
                    raise

    def _tap(self, code: int, mods: tuple[int, ...] = (), sym: int = 0) -> None:
        try:
            for m in mods:
                self._hold(m)
            self._hold(code, sym)
            time.sleep(GAP)
        finally:
            self._let_go()
        time.sleep(GAP)

    def key(self, text: str) -> None:
        mods, key = combo.parse(text)
        with self._lock:
            self._open()
            k = self._keys()
            held = [(k.code(m) if k else combo.keycode(m), combo.keysym(m)) for m in mods]
            code = k.code(key) if k else combo.keycode(key)
            for extra in k.needs(key) if k else (combo.keycode("shift"),) if combo.shifted(key) else ():      # "ctrl+?" is ctrl+shift+/ on a US keyboard
                if extra not in [c for c, _ in held]:
                    held.append((extra, 0))
            self.check()
            try:
                for c, sym in held:
                    self._hold(c, sym)
                self._hold(code, combo.keysym(key))
                time.sleep(GAP * 2)
            finally:
                self._let_go()

    def hold(self, keys: str, seconds: float) -> None:
        names = combo.keys(keys)
        with self._lock:
            self._open()
            k = self._keys()
            try:
                for n in names:
                    self.check()
                    self._hold(k.code(n) if k else combo.keycode(n), combo.keysym(n))
                self._rest(max(.05, min(20.0, seconds)))
            finally:
                self._let_go()

    def type(self, text: str) -> None:
        """Types it where the cursor is. A line break is the Enter key: whoever does not want that writes line by line."""
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        with self._lock:
            self._open()
            k = self._keys()
            for n, line in enumerate(text.split("\n")):
                if n:
                    self.key("enter")
                line = "".join(c for c in line if c == "\t" or c >= " " and c != "\x7f")
                ways = [self._way(k, c) for c in line]
                if all(ways) and (k is None or k.sure):
                    for way, c in zip(ways, line):
                        self.check()
                        self._char(way, c)
                else:
                    self._otherwise(line, ways)

    @staticmethod
    def _way(k: Keymap | None, c: str) -> list[tuple[int, tuple[int, ...]]]:
        if k:
            return k.typed(c)
        return [(combo.keycode(c), (combo.keycode("shift"),) if combo.shifted(c) else ())] if c in combo._US else []

    def _char(self, way: list[tuple[int, tuple[int, ...]]], c: str) -> None:
        for code, mods in way:
            self._tap(code, mods, combo.keysym_of_char(c) if len(way) == 1 else 0)

    def _otherwise(self, line: str, ways: list) -> None:
        """This keyboard has no keys for some of it, or nobody knows which layout is on. So it is pasted, and the user gets their clipboard back. Where that cannot be done, the codes are typed."""
        from .. import clipboard
        try:
            self.check()
            taken = clipboard.lend(line)
        except Trouble:
            for way, c in zip(ways, line):
                self.check()
                if way:
                    self._char(way, c)
                else:
                    self._by_number(c)
            return
        self.key(self.paste)
        self._rest(.12)                     # it reads the clipboard now, and more keys should come after that
        for _ in range(20):                 # a busy program takes longer
            if not taken or taken():
                return
            self._rest(.03)

    def _by_number(self, c: str) -> None:
        """Ctrl+Shift+U and the number: GTK and IBus know that."""
        self.key("ctrl+shift+u")
        self._rest(.03)
        k = self._keys()
        for d in f"{ord(c):x}":
            if not (way := self._way(k, d)):
                raise Trouble(f"this keyboard has no way to type {quote(c)}")
            self._char(way, d)
        self.key("space")
        self._rest(.03)

    def _go(self, x: float, y: float) -> None:
        self._move(*self.place(x, y))

    def move(self, x: int, y: int) -> None:
        with self._lock:
            self._open()
            self.check()
            self._go(x, y)

    def click(self, x: int, y: int, how: str = "", seconds: float | None = None) -> None:
        """`seconds`: how long the button stays down. A "press" is one second unless it says otherwise."""
        if how not in HOWS:
            raise Trouble("a click is double, right, middle, hover or press")
        with self._lock:
            self._open()
            self._go(max(0, x - 2), max(0, y - 1))          # some react only to a mouse that moves
            self._rest(.012)
            self._go(x, y)
            self._rest(.03)
            if how == "hover":
                return
            for n in range(2 if how == "double" else 1):
                try:
                    self._hold_button(BUTTONS[how])
                    self._rest(max(.03, min(10, seconds if seconds is not None else 1 if how == "press" else .04)))
                finally:
                    self._let_go()
                self._rest(.04 if how == "double" and not n else .01)

    def drag(self, path: list[tuple[int, int]], seconds: float = .4) -> None:
        if len(path) < 2:
            raise Trouble("a drag needs two places")
        with self._lock:
            self._open()
            self._go(*path[0])
            self._rest(.04)
            try:
                self._hold_button(BUTTONS[""])
                self._rest(.06)
                long = max(.15, min(10, seconds)) / (len(path) - 1)
                for (ax, ay), (bx, by) in zip(path, path[1:]):
                    n = max(6, int(long / .012))
                    for i in range(1, n + 1):
                        self._go(ax + (bx - ax) * i / n, ay + (by - ay) * i / n)
                        self._rest(long / n)
                self._rest(.08)             # some let go only of what lies still
            finally:
                self._let_go()

    def wheel(self, x: int | None, y: int | None, way: str, clicks: int = 3) -> None:
        if way not in ("up", "down", "left", "right"):
            raise Trouble("the wheel turns up, down, left or right")
        with self._lock:
            self._open()
            if x is not None and y is not None:
                self._go(x, y)
                self._rest(.02)
            for _ in range(max(1, min(60, int(clicks)))):
                self.check()
                self._wheel((way == "right") - (way == "left"), (way == "down") - (way == "up"))
                time.sleep(.008)

    def close(self) -> None:
        with self._lock:
            self._let_go()
