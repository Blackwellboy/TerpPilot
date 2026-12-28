"""What the parts of TerpPilot for Linux agree on. No part imports another part's insides: they meet here.

    Screen    one window: what is in it, and doing something in it          (atspi.py, and Fake in tests/fake.py)
    Desktop   everything beyond the window in front                         (desktops/)
    Hands     real keys and the real mouse, for what no control stands for  (hands.py)
    Brain     a model that writes steps. It has no tools and cannot act      (brains/)
    Services  sound, timers, memory and the like                            (services/)

All places are in real pixels, with the origin at the top left of the whole desktop. A Wayland window may not know where it stands: then its rows
have places inside the window, and `Screen.frame` is None.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, NamedTuple, Protocol, runtime_checkable

# ---- what can go wrong. Each text is a plain sentence for the user, without a capital or a full stop at its ends where it follows "because" ----


class Trouble(Exception):
    """A step did not run. The text goes back to the brain once, then to the user."""


class Failed(Exception):
    """It ran and ended with an error, so part of it may be done. What it printed is data, and never part of the reason."""
    def __init__(self, why: str, printed: str = ""):
        super().__init__(why)
        self.printed = printed


class Unsure(Exception):
    """It may have been done, or not. Nobody should do it a second time without looking."""


class TruncatedField(Unsure):
    """An acknowledged write to a blank field left this exact prefix. For guarded Undo only."""
    def __init__(self, applied: str):
        super().__init__("the field kept only part of the text I wrote")
        self.applied = applied


class Halt(Exception):
    """The user said stop."""


class Down(Exception):
    """The model cannot be used right now, or turned the request down. The text is for the user."""


# ---- one window ----

class Rect(NamedTuple):
    x: int
    y: int
    w: int
    h: int

    @property
    def middle(self) -> tuple[int, int]:
        return self.x + self.w // 2, self.y + self.h // 2

    def holds(self, x: float, y: float) -> bool:
        return self.x <= x < self.x + self.w and self.y <= y < self.y + self.h


KINDS = ("button", "link", "field", "text", "checkbox", "radio", "tab", "popup", "row", "slider", "image", "area", "menu", "progress", "other")
PRESSABLE = frozenset(("button", "link", "tab", "radio", "checkbox", "row", "menu", "popup"))


@dataclass
class Row:
    """One control in a window, as the brain sees it."""
    id: int                             # stays with the control while the same window is read again and again
    kind: str                           # one of KINDS. "area" is a text box of several lines
    label: str
    value: str = ""
    hint: str = ""
    selected: bool | None = None        # ticked, chosen or pressed in. None: that makes no sense for it
    enabled: bool = True
    frame: Rect | None = None
    url: str = ""
    web: bool = False                   # part of a page, not of the program around it
    secret: bool = False                # a password box. Its value is never read, and nothing is typed in it
    options: tuple[str, ...] = ()       # what a popup offers, as far as that can be read without opening it
    node: Any = field(default=None, repr=False, compare=False)      # for whoever made the row. Nobody else touches it

    @property
    def name(self) -> str:
        return self.label or self.hint or cut(self.value, 60)

    @property
    def pressable(self) -> bool:
        return self.kind in PRESSABLE

    @property
    def holds_text(self) -> bool:
        return self.kind in ("field", "area")

    @property
    def wording(self) -> str:
        """A button's words without its numbers: a like count may move on, "Save draft" may not turn into "Publish"."""
        return self.kind + "|" + re.sub(r"\d+", "", self.label)

    @property
    def looks(self) -> str:
        """How it looks, to tell afterwards whether anything changed."""
        return self.label if self.kind == "progress" else f"{self.label}|{self.value}|{self.selected}|{self.enabled}"

    def line(self, more: int = 300) -> str:
        """How a brain sees it. `more`: how much of a text box is shown."""
        s = f"[{self.id}] {self.kind} {quote(cut(self.label, 160))}"
        if self.secret:
            return s + " (password, stays unread)"
        if self.value:
            s += " = " + quote(cut(self.value, more if self.kind == "area" else 300))
        elif self.hint and self.hint != self.label:
            s += " hint " + quote(cut(self.hint, 80))
        if self.options:
            s += " options " + quote([cut(o, 40) for o in self.options[:30]])
        if self.selected:
            s += " (on)" if self.kind == "checkbox" else " (selected)"
        elif self.selected is False and self.kind == "checkbox":
            s += " (off)"
        return s if self.enabled else s + " (disabled)"


class Screen(Protocol):
    """One window. Everything that does something raises Trouble if it did not take, Unsure if nobody can tell."""
    app: str                            # as people call it: "Firefox"
    bundle: str                         # the desktop file id or program name, in small letters: "org.mozilla.firefox", "gnome-calculator"
    title: str
    url: str                            # of the page in it, or ""
    key: int                            # the same number for the same window as long as it lives
    pid: int
    rows: list[Row]
    is_browser: bool
    host: str                           # the site that is in it, if it is a browser
    partial: bool                       # there was more than could be read in time, so what is missing in rows may still be there
    dialog: list[str] | None            # the words of a dialog that is open here, or None
    frame: Rect | None                  # where the window stands, or None where the desktop does not say

    def read(self) -> None: ...                                     # looks again. Raises Trouble when the window is gone
    def read_all(self) -> None: ...                                 # the same with more patience: for what a yes depends on
    def press(self, row: Row) -> None: ...
    def set(self, row: Row, value: str, add: bool = False) -> None: ...     # a field, a popup by the name of its option, a slider by its number, a checkbox by on or off
    def type(self, text: str) -> None: ...                          # where the cursor is
    def key_press(self, combo: str) -> None: ...                    # "ctrl+s", "enter", "alt+left"
    def focus(self, row: Row) -> None: ...                          # puts the cursor on it without pressing it
    def scroll(self, way: str, row: Row | None = None) -> None: ...         # down, up, top, bottom
    def menu(self, path: list[str]) -> None: ...                    # ["File", "Export…"]
    def menu_commands(self) -> list[list[str]]: ...
    def shortcut(self, path: list[str]) -> str: ...                 # as it is written in the menu, or ""
    def focused(self) -> Row | None: ...
    def whole(self, row: Row) -> str: ...                           # all of the text in it. A row holds only the beginning of a long one
    def selection(self) -> str: ...                                 # what the user has selected, or ""
    def replace(self, text: str) -> Callable[[], None]: ...         # puts this in the place of the selection. Gives the way back
    def raise_(self) -> None: ...                                   # brings it to the front
    def window(self, act: str) -> None: ...                         # minimize, maximize, restore, fullscreen, leave fullscreen, close, left half, right half, other screen
    def move(self, to: Rect) -> None: ...
    def touch(self, act: dict) -> None: ...                         # {"do": "point"|"drag"|"wheel"|"hold", ...} in real pixels: see prompts.py
    def twin(self) -> "Screen": ...                                 # the same window, read apart from this one


@dataclass
class WindowInfo:
    number: int                         # what a brain calls it: 1, 2, 3 from the front to the back
    app: str
    title: str
    current: bool = False
    bundle: str = ""
    pid: int = 0
    handle: Any = field(default=None, repr=False, compare=False)    # for the desktop that made it
    frame: Rect | None = None
    minimized: bool = False


class Desktop(Protocol):
    name: str                           # "x11", "sway", "hyprland", "kwin", "gnome", "plain"

    def current(self) -> Screen | None: ...                         # the window in front, never one of TerpPilot's own
    def windows(self) -> list[WindowInfo]: ...
    def view(self, number: int) -> Screen: ...
    def open(self, app: str) -> Screen: ...                         # starts an app by the name people use, or brings it up
    def go(self, url: str, source: Screen | None = None) -> Screen: ...     # opens a page, in the browser that is meant
    def has(self, app: str) -> bool: ...
    def is_running(self, app: str) -> bool: ...
    def quit(self, app: str) -> None: ...
    def until(self, stop: Callable[[], bool]) -> None: ...          # opening something can take a while. It is given up as soon as this says so
    def picture(self, screen: Screen | None = None) -> tuple[bytes, Rect]: ...      # a PNG, and the place it shows. None: the whole desktop


class Compositor(Protocol):
    """What only the window manager can do. One class for each kind, in desktops/. What it cannot do raises Trouble with a sentence that says so."""
    name: str

    @staticmethod
    def here() -> bool: ...                                         # is this the desktop that runs now?
    def windows(self) -> list[WindowInfo]: ...                      # front to back, own windows left out. handle is its own way to name one
    def activate(self, handle: Any) -> None: ...
    def act(self, handle: Any, what: str) -> None: ...              # the same words as Screen.window
    def move(self, handle: Any, to: Rect) -> None: ...
    def screens(self) -> list[tuple[str, Rect, float]]: ...         # name, place, scale. The main one first
    def picture(self, area: Rect | None = None) -> bytes: ...       # a PNG


class Hands(Protocol):
    """Real keys and the real mouse."""
    name: str

    @staticmethod
    def here() -> bool: ...
    def key(self, combo: str) -> None: ...
    def type(self, text: str) -> None: ...                          # any text in any language, whatever the keyboard layout is
    def hold(self, keys: str, seconds: float) -> None: ...
    def move(self, x: int, y: int) -> None: ...
    def click(self, x: int, y: int, how: str = "") -> None: ...     # "", double, right, middle, hover, press
    def drag(self, path: list[tuple[int, int]], seconds: float = .4) -> None: ...
    def wheel(self, x: int | None, y: int | None, way: str, clicks: int = 3) -> None: ...
    def close(self) -> None: ...


# ---- brains ----

class Brain(Protocol):
    """Whoever writes the steps and does the thinking. It only gives text back."""
    name: str
    room: int                           # how many characters of window fit in one question
    sees: bool                          # does it take pictures?
    near: bool                          # it runs on this PC or in the user's own network
    ended: bool                         # the last answer came to its end by itself. False if it ran out of room, or nobody knows

    def ask(self, text: str, picture: bytes | None = None, on_text: Callable[[str], None] | None = None) -> str: ...
    # one question in this conversation. on_text gets each new piece as it is written. Raises Down, or Halt after stop()
    def stop(self) -> None: ...         # ends the answer that is being written, at once, from any thread
    def fresh(self) -> None: ...        # forget the conversation so far. The rules stay
    def warm(self) -> None: ...         # get ready before the first question
    def close(self) -> None: ...


# ---- steps ----

_GHOST = re.compile("[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u3164\uffa0\ufe00-\ufe0f\U000e0000-\U000e0fff]")          # drawn by nothing, though not called a format sign
_SIGN = re.compile("[\u3005-\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0003ffff]")         # Chinese and Japanese
_FLAGS = re.compile("\U0001f3f4\U000e0067\U000e0062(?:\U000e0065\U000e006e\U000e0067|\U000e0073\U000e0063\U000e0074|\U000e0077\U000e006c\U000e0073)\U000e007f")      # England, Scotland, Wales


def unseen(t: str) -> list[int]:
    """The places of the characters that nobody can see, without those that a script or an emoji needs."""
    t = str(t or "")
    if t.isascii():
        return []
    ghost = [bool(_GHOST.match(c)) or unicodedata.category(c) in ("Cf", "Co", "Cs") for c in t]
    fine = {i for m in _FLAGS.finditer(t) for i in range(*m.span())}
    for i, c in enumerate(t):
        if not ghost[i] or not i:
            continue
        before, after = t[i - 1], t[i + 1:i + 2]
        if c in "\u200c\u200d":             # between two letters of Persian or Hindi, or two emoji
            if not before.isascii() and (not ghost[i - 1] or i - 1 in fine) and after and not after.isascii() and not ghost[i + 1]:
                fine.add(i)
        elif "\ufe00" <= c <= "\ufe0f":           # one after a sign says how that is drawn
            if not ghost[i - 1] and (_SIGN.match(before) or unicodedata.category(before) in ("So", "Sm", "Sk", "Po") and not before.isascii() or after == "\u20e3"):
                fine.add(i)
        elif "\U000e0100" <= c <= "\U000e01ef":
            if _SIGN.match(before):
                fine.add(i)
        elif "\u180b" <= c <= "\u180d":
            if "\u1800" <= before <= "\u18af" and not ghost[i - 1]:
                fine.add(i)
    if t[0] == "\ufeff":
        fine.add(0)
    return [i for i, g in enumerate(ghost) if g and i not in fine]


def visible(t: str) -> str:
    """Without them."""
    gone = set(unseen(t))
    return "".join(c for i, c in enumerate(t) if i not in gone) if gone else t


class Step(dict):
    """One step, from a brain or made here: {"do": "click", "id": 5}."""

    @property
    def act(self) -> str:
        return str(self.get("do") or "")

    @property
    def say(self) -> str:
        return str(self.get("say") or "")

    @property
    def id(self) -> int | None:
        return self.number("id")

    def number(self, key: str) -> int | None:
        v = self.get(key)
        if isinstance(v, str) and re.fullmatch(r"\s*-?\d{1,9}\s*", v):
            return int(v)
        return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) < 1e9 and v == int(v) else None      # 1.9 is no control


@runtime_checkable
class Services(Protocol):
    def serve(self, step: Step, screen: Screen | None) -> str: ...  # words worth telling, or "". Reads back what it did, and raises Trouble if it did not take
    def facts(self) -> str: ...         # for the brain: timers, notes, the time
    def private(self, screen_or_name: Any) -> bool: ...             # is this on the list of what the user keeps to themselves?
    def close(self) -> None: ...


class WebLine(str):
    """In-memory history from a completed web Q&A, eligible for its next follow-up."""


@dataclass
class Outcome:
    status: str                         # done, answer, ask, fail, declined, stopped, unproven, error
    say: str = ""
    steps: list[str] = field(default_factory=list)      # what it did, in plain words
    ms: int = 0
    used_model: bool = False
    aloud: bool = True                  # worth saying out loud, or plain to see?
    undo: bool = False                  # can it be taken back?


# What a job tells the window while it runs: emit(what, **more)
EVENTS = ("thinking", "step", "hold", "released", "touch", "mark", "unmark", "numbers", "said", "watch", "unwatch")
# step: text, ok, ms      hold: question      touch: frame, amber      mark: frame, text      numbers: frames, [] takes them away      said: text


# ---- small things everybody needs ----

def cut(s: str, n: int) -> str:
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def flat(s: str) -> str:
    """One line, no doubled spaces."""
    return " ".join(s.split())


def word_space(left: str, right: str = "") -> str:
    """A space between recognized pieces, or after a dictated phrase. Leave the pieces themselves alone."""
    def compact(c: str) -> bool:
        return bool(c and (_SIGN.fullmatch(c) or "\u3041" <= c <= "\u30ff" or c in "、。，：；！？《》〈〉【】（）「」『』"))
    return "" if compact(left[-1:]) and (not right or compact(right[:1])) else " "


def quote(v: Any) -> str:
    """As JSON. Everything that comes off the screen reaches a model this way."""
    return json.dumps(v, ensure_ascii=False)


def folder(kind: str = "data") -> Path:
    """Where TerpPilot keeps its files, open to nobody else. TERPPILOT_HOME puts all of it in one place, for tests."""
    home = os.environ.get("TERPPILOT_HOME")
    var, or_ = dict(data=("XDG_DATA_HOME", ".local/share"), config=("XDG_CONFIG_HOME", ".config"), cache=("XDG_CACHE_HOME", ".cache"))[kind]
    at = Path(home) / kind if home else Path(os.environ.get(var) or Path.home() / or_) / "terppilot"
    at.mkdir(parents=True, exist_ok=True, mode=0o700)
    return at


def runtime() -> Path:
    """For the socket. It is gone after a restart."""
    base = os.environ.get("TERPPILOT_HOME") or os.environ.get("XDG_RUNTIME_DIR")
    at = Path(base) / "terppilot" if base else folder("cache") / "run"
    at.mkdir(parents=True, exist_ok=True, mode=0o700)
    return at
