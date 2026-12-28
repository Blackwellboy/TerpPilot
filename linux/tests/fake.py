"""A window of plain values, a desktop with that one window, a brain that writes what the test gives it, and services that write down what they are asked.

    s = FakeScreen(form()); d = FakeDesktop(s); b = FakeBrain('{"do":"click","id":3}'); v = FakeServices()
    s.did -> ["press Save draft"]        d.did -> ["open notes"]        b.asked -> the questions        v.did -> the steps
"""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from terp.core import Halt, Rect, Row, Step, Trouble, TruncatedField, Unsure, WindowInfo  # noqa: E402


def row(id: int, kind: str, label: str = "", value: str = "", **more) -> Row:
    """A row, with a place of its own below the one before it."""
    more.setdefault("frame", Rect(10, 30 * id, 80, 24))
    return Row(id, kind, label, value, **more)


def form() -> list[Row]:
    return [row(1, "field", "Message"), row(2, "button", "Send"), row(3, "button", "Save draft"), row(4, "link", "Notifications (3 unread)")]


def lines(*steps) -> str:
    """Steps as a brain writes them: a dict, or text as it is."""
    return "\n".join(s if isinstance(s, str) else json.dumps(s, ensure_ascii=False) for s in steps)


class FakeScreen:
    """Every on_... is a function that a test puts in, to change the window when something happens in it."""

    def __init__(self, rows: list[Row] | None = None, *, app: str = "Notes", bundle: str = "test.notes", title: str = "Draft", url: str = "", key: int = 1, browser: bool = False, frame: Rect | None = Rect(0, 0, 800, 600), pid: int = 4242):
        self.rows, self.app, self.bundle, self.title, self.url, self.key, self.pid = form() if rows is None else rows, app, bundle, title, url, key, pid
        self.is_browser, self.frame, self.partial, self.dialog = browser, frame, False, None
        self.did: list[str] = []                    # what was done here, in order
        self.pressed: list[int] = []
        self.touched: list[dict] = []
        self.at: int | None = None                  # the id of the row that has the cursor
        self.selected = ""                          # what selection() gives
        self.menus: list[list[str]] = []
        self.shortcuts: dict[str, str] = {}         # "ctrl+s": "File/Save"
        self.gone: Exception | None = None          # reading raises it
        self.failing: Exception | None = None       # pressing raises it
        self.refusing: Exception | None = None      # the next replace raises it
        self.scrolling: Exception | None = None     # scrolling raises it
        self.stuck = False                          # it cannot be moved
        self.takes = True                           # does the cursor go where focus() puts it?
        self.reads = 0
        self.on_press = self.on_key = self.on_type = self.on_scroll = self.on_touch = self.on_read = self.on_menu = lambda *a: None

    @property
    def host(self) -> str:
        from urllib.parse import urlsplit
        return (urlsplit(self.url).hostname or "") if self.is_browser else ""

    def row(self, id: int | None) -> Row | None:
        return next((r for r in self.rows if r.id == id), None)

    def swap(self, id: int, **new) -> None:
        """Another row in the place of this one, as a real window does it: what was handed out before stays as it was."""
        from dataclasses import replace
        self.rows = [replace(r, **new) if r.id == id else r for r in self.rows]

    def read(self) -> None:
        self.reads += 1
        if self.gone:
            raise self.gone
        self.on_read(self)

    def read_all(self) -> None:
        self.read()

    def press(self, row: Row) -> None:
        if self.failing:
            raise self.failing
        self.did.append(f"press {row.label}")
        self.pressed.append(row.id)
        if row.kind == "checkbox":
            self.swap(row.id, selected=not row.selected)
        self.on_press(self, row)

    def set(self, row: Row, value: str, add: bool = False) -> None:
        self.did.append(f"set {row.label}={value}")
        if row.kind == "checkbox":
            return self.swap(row.id, selected=str(value).lower() in ("on", "true", "1", "yes"))
        old = self.row(row.id).value if add and self.row(row.id) else ""        # as in a real window, a space comes before what is added to a word
        self.swap(row.id, value=old + ("" if not old or old.endswith((" ", "\n")) or str(value).startswith("\n") else " ") + str(value))
        if row.holds_text:
            self.at = row.id

    def type(self, text: str) -> None:
        self.did.append(f"type {text}")
        self.on_type(self, text)

    def key_press(self, combo: str) -> None:
        self.did.append(f"key {combo}")
        self.on_key(self, combo)

    def focus(self, row: Row) -> None:
        if self.takes:
            self.at = row.id

    def scroll(self, way: str, row: Row | None = None) -> None:
        if self.scrolling:
            raise self.scrolling
        self.did.append(f"scroll {way}")
        self.on_scroll(self)

    def menu(self, path: list[str]) -> None:
        self.did.append("menu " + "/".join(path))
        self.on_menu(self, path)

    def menu_commands(self) -> list[list[str]]:
        return self.menus

    def shortcut(self, path: list[str]) -> str:
        return next((k for k, p in self.shortcuts.items() if p.split("/") == path), "")

    def command(self, combo: str) -> list[str] | None:
        """The menu command behind a shortcut."""
        want = sorted(combo.lower().replace(" ", "").split("+"))
        return next((p.split("/") for k, p in self.shortcuts.items() if sorted(k.lower().split("+")) == want), None)

    def focused(self) -> Row | None:
        return self.row(self.at)

    def field_ref(self, row: Row):
        return row.id

    def field_text(self, row: Row):
        return self.whole(row)

    def set_field(self, row, ref, expected, value, guard):
        guard()
        if self.field_ref(row) != ref or self.field_text(row) != expected:
            raise Trouble("the field changed")
        self.set(row, value)
        actual = self.field_text(row)
        if self.field_ref(row) != ref:
            raise Unsure("the field changed")
        if actual != value:
            if not expected and actual and value.startswith(actual):
                raise TruncatedField(actual)
            raise Unsure("the field did not confirm that change")

    def whole(self, row: Row) -> str:
        now = self.row(row.id)
        return now.value if now else row.value

    def selection(self) -> str:
        return self.selected

    def replace(self, text: str):
        if self.refusing:
            e, self.refusing = self.refusing, None
            raise e
        if not self.selected:
            raise Trouble("nothing is selected")
        old, self.selected = self.selected, text

        def back():
            if self.selected != text:
                raise Trouble("that text was changed since")
            self.selected = old
        return back

    def raise_(self) -> None:
        self.did.append("raise")

    def window(self, act: str) -> None:
        self.did.append(f"window {act}")
        if self.stuck:
            raise Trouble("this window stays where it is")
        if act.startswith(("left", "right")):
            self.frame = Rect(0 if act.startswith("left") else 500, 0, 500, 600)

    def move(self, to: Rect) -> None:
        self.frame = to

    def touch(self, act: dict) -> None:
        self.touched.append(act)
        self.on_touch(self, act)

    def twin(self) -> "FakeScreen":
        return self


class FakeDesktop:
    name = "fake"

    def __init__(self, screen: FakeScreen | None = None, apps=("calculator", "music"), **others: FakeScreen):
        self.s, self.front, self.apps, self.others = screen, None, set(apps), others        # front: another window that came up. others: windows by app
        self.did: list[str] = []
        self.stop = lambda: False
        self.shot = b"\x89PNG"

    def current(self):
        return self.front or self.s

    def windows(self) -> list[WindowInfo]:
        all_ = [w for w in (self.current(), self.s, *self.others.values()) if w]
        seen = {w.key: w for w in all_}
        return [WindowInfo(n, w.app, w.title, w is self.current(), w.bundle, w.pid, w, w.frame) for n, w in enumerate(seen.values(), 1)]

    def view(self, number: int):
        for w in self.windows():
            if w.number == number:
                self.did.append(f"view {number}")
                self.front = w.handle
                return w.handle
        raise Trouble(f"there is no window {number}")

    def open(self, app: str):
        self.did.append(f"open {app}")
        self.front = self.others.get(app.lower()) or self.front
        return self.current()

    def window_of(self, app: str):
        if app.lower() not in self.others:
            raise Trouble(f"{app} shows no window")
        return self.others[app.lower()]

    def go(self, url: str, source=None):
        self.did.append(f"go {url}")
        return self.current()

    def has(self, app: str) -> bool:
        return app.lower() in {a.lower() for a in self.apps}

    def is_running(self, app: str) -> bool:
        return app.lower() == "music" or app.lower() in self.others

    def quit(self, app: str) -> None:
        self.did.append(f"quit {app}")

    def until(self, stop) -> None:
        self.stop = stop

    def picture(self, screen=None) -> tuple[bytes, Rect]:
        return self.shot, (screen.frame if screen and screen.frame else Rect(0, 0, 1920, 1080))


class FakeBrain:
    """Gives one of its answers for each question, in small pieces if `by` says so. An answer may be a function: it gets the question and gives the text."""

    def __init__(self, *answers, name: str = "test", room: int = 48_000, sees: bool = False, near: bool = False, by: int = 0, pause: float = 0):
        self.answers, self.name, self.room, self.sees, self.near, self.by, self.pause = list(answers), name, room, sees, near, by, pause
        self.asked: list[str] = []
        self.pictures: list[bytes | None] = []
        self.stopped = threading.Event()
        self.freshened = self.warmed = 0
        self.closed = self.ended = False

    def ask(self, text: str, picture: bytes | None = None, on_text=None) -> str:
        self.asked.append(text)
        self.pictures.append(picture)
        self.stopped.clear()
        a = self.answers.pop(0) if self.answers else '{"do":"fail","say":"no more"}'
        if isinstance(a, Exception):
            raise a
        a = a(text) if callable(a) else a
        a = a if isinstance(a, str) else lines(*a) if isinstance(a, (list, tuple)) else lines(a)
        for i in range(0, len(a), self.by or len(a) or 1):
            if self.stopped.wait(self.pause) if self.pause else self.stopped.is_set():
                raise Halt()
            if on_text:
                on_text(a[i:i + (self.by or len(a))])
        return a

    def stop(self) -> None:
        self.stopped.set()

    def fresh(self) -> None:
        self.freshened += 1

    def warm(self) -> None:
        self.warmed += 1

    def close(self) -> None:
        self.closed = True


class DeafBrain(FakeBrain):
    """Does not answer, and does not listen to stop either."""

    def ask(self, text, picture=None, on_text=None):
        self.asked.append(text)
        time.sleep(20)
        return ""


class FakeServices:
    def __init__(self, says: dict | None = None):
        self.did: list[Step] = []
        self.says = says or {}                      # what serve gives back, by the step's "do". An exception is raised
        self.closed_to: set[str] = set()            # what is private, in small letters
        self.keep = None                            # Pilot.keep, if undo is to be tried

    def serve(self, step: Step, screen) -> str:
        self.did.append(step)
        back = self.says.get(step.act, "")
        if isinstance(back, Exception):
            raise back
        return back

    def facts(self) -> str:
        return "It is Friday, 10:30."

    def private(self, screen_or_name) -> bool:
        if screen_or_name is None:
            return False
        name = screen_or_name if isinstance(screen_or_name, str) else screen_or_name.app
        return name.lower() in self.closed_to

    def close(self) -> None:
        pass


class FakeGate:
    """As terp/gate.py, with one plain rule: what sends, deletes or buys needs a yes. For tests that are not about the gate."""
    import re as _re
    RISK = _re.compile(r"\b(?:send|post|delete|remove|buy|order now|publish|submit)\b", _re.I)

    class Context:
        def __init__(self, typed=None, known="", picked=False, playing=False, seen=(), wanted=""):
            self.typed, self.known, self.picked, self.playing, self.seen, self.wanted = typed, known, picked, playing, list(seen), wanted

    def question(self, step, screen, spoken, ctx=None):
        r = screen.row(step.id) if screen is not None and hasattr(screen, "row") else None
        if step.act == "click" and r and self.RISK.search(r.name):
            return r.name + (f": “{ctx.typed[1]}”" if ctx.typed else "")
        if step.act == "run":
            return f"Run this command:\n{step.get('command')}"
        if step.act in ("point", "drag"):
            return next((t for t in [*ctx.seen, str(step.get("on") or "")] if self.RISK.search(t)), None)
        return None

    def fingerprint(self, step, screen, ctx=None):
        return json.dumps([screen.key, screen.title, screen.url, [(r.id, r.label, r.value, r.selected) for r in screen.rows], screen.dialog])

    def off_limits(self, thing): return None
    def is_shell(self, screen, box=None): return "terminal" in screen.bundle
    def label(self, name): return bool(self.RISK.search(name))
    def address(self, url): return url if url.startswith("http") else None if ":" in url else "https://" + url


class FakeSight:
    """What a picture shows: words with their places from 0 to 1000, and a shade that stands for the rest of it."""

    def __init__(self, words=(), frame: Rect = Rect(100, 200, 800, 600), shade: int = 0, image: bytes | None = b"picture"):
        self.frame, self.shade, self.image = frame, shade, image
        self.lines = [(t, Rect(round(frame.x + x * frame.w / 1000) - 30, round(frame.y + y * frame.h / 1000) - 10, 60, 20)) for t, x, y in words]
        self.places = list(words)

    @property
    def text(self) -> str: return "\n".join(t for t, _ in self.lines)
    def told(self) -> str: return "\n".join(f'"{t}" at {x},{y}' for t, x, y in self.places) or "(no words in it)"
    def differs(self, other) -> bool: return (self.shade, self.text) != (other.shade, other.text)

    def words_at(self, x, y, now=None) -> list[str]:
        f = now or self.frame
        x, y = x - f.x + self.frame.x, y - f.y + self.frame.y
        return [t for t, r in self.lines if Rect(r.x - 8, r.y - 6, r.w + 16, r.h + 12).holds(x, y)]
