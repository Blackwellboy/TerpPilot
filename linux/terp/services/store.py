"""What is kept between starts: plain JSON files in the user's own folder, open to nobody else, and safe with two processes at once.

A file that cannot be understood is put aside, never written over: it may hold years of notes. One that cannot be read just now is left alone, and nothing is saved over it.
"""
from __future__ import annotations

import copy
import fcntl
import json
import math
import os
import re
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, NamedTuple
from urllib.parse import urlsplit

from ..core import Trouble, folder

FULL = "that could not be saved on this PC. Is the disk full?"
BUSY = 5.0                      # seconds to wait for another process that has the file


def fits(value: Any, default: Any) -> bool:
    """Is that the same sort of thing? A list in the place of settings is no settings."""
    return default is None or isinstance(value, type(default))


class Store:
    def __init__(self, at: Path | str | None = None, kind: str = "data"):
        self.at = Path(at) if at else folder(kind)
        try:
            self.at.mkdir(parents=True, exist_ok=True, mode=0o700)
            self.at.chmod(0o700)                    # also if it was there before
        except OSError:
            pass                                    # saving says so
        self.shut: set[str] = set()                 # these could not be read, so they are not written over

    def path(self, name: str) -> Path:
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,40}", name):
            raise ValueError(name)
        return self.at / f"{name}.json"

    def stamp(self, name: str) -> tuple | None:
        """Another one means that somebody has written the file."""
        try:
            s = self.path(name).stat()
            return s.st_mtime_ns, s.st_size, s.st_ino
        except OSError:
            return None

    @contextmanager
    def lock(self, name: str):
        """Only one at a time, in all threads and processes. The system lets go of it if its owner dies."""
        try:
            f = os.open(self.at / f".{name}.lock", os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
        except OSError:
            raise Trouble(FULL) from None
        try:
            end = time.monotonic() + BUSY
            while True:
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() > end:
                        raise Trouble("another copy of TerpPilot is busy with the same file. Try again in a moment") from None
                    time.sleep(.01)
                except OSError:
                    break                           # a file system without locks: better without than not at all
            yield
        finally:
            os.close(f)

    def load(self, name: str, default: Any) -> Any:
        """What is in the file. Settings an older version did not know get their default, and what a newer one knows is kept."""
        path, default = self.path(name), copy.deepcopy(default)
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            self.shut.discard(name)
            return default
        except OSError:
            self.shut.add(name)
            return default
        self.shut.discard(name)
        try:
            kept = json.loads(raw.decode("utf-8-sig"))
            if not fits(kept, default):
                raise ValueError(name)
        except (ValueError, RecursionError):
            # A repair or a failed second read must not turn defaults into a writable snapshot.
            try:
                if path.read_bytes() == raw:
                    self.aside(path)
                else:
                    self.shut.add(name)
            except OSError:
                self.shut.add(name)
            return default
        return {**default, **kept} if isinstance(default, dict) else kept

    def aside(self, path: Path) -> None:
        to = path.with_name(path.stem + ".unreadable.json")
        n = 1
        while to.exists():
            to, n = path.with_name(f"{path.stem}.unreadable-{int(time.time())}-{n}.json"), n + 1
        try:
            path.rename(to)
        except FileNotFoundError:
            pass
        except OSError:
            self.shut.add(path.stem)

    def save(self, name: str, value: Any, sure: bool = True, *, expected=...) -> bool:
        """False if it could not be written, such as on a full disk. The old file is whole then. sure: it is on the disk before this comes back."""
        path = self.path(name)
        if name in self.shut:
            return False
        tmp = ""
        try:
            text = json.dumps(value, ensure_ascii=False, indent=1, allow_nan=False).encode("utf-8", "replace")
            f, tmp = tempfile.mkstemp(prefix=f".{name}-", dir=self.at)          # 0600 from the start
            with os.fdopen(f, "wb") as out:
                out.write(text)
                out.flush()
                if sure:
                    os.fsync(out.fileno())
            # Another writer (such as a sync client) need not take our lock.
            if expected is not ... and self.stamp(name) != expected:
                os.unlink(tmp)
                raise Trouble("The file changed while saving. I left the newer version alone.")
            os.replace(tmp, os.path.realpath(path))                     # a link to a synced folder stays a link
            return True
        except (OSError, ValueError, TypeError):
            if tmp and os.path.exists(tmp):
                os.unlink(tmp)
            return False

    def change(self, name: str, default: Any, do: Callable[[Any], Any], sure: bool = True) -> Any:
        """Reads, lets `do` change it or give a new one, and writes. Nobody else gets in between. Raises Trouble if it cannot be kept."""
        with self.lock(name):
            before = self.stamp(name)
            was = self.load(name, default)
            if name in self.shut:
                raise Trouble("I couldn't read that file safely. I left it alone.")
            stamp = self.stamp(name)
            # A corrupt file successfully set aside leaves the default and no file.
            if before != stamp and (stamp is not None or was != default):
                raise Trouble("The file changed while reading. I left the newer version alone.")
            new = do(copy.deepcopy(was))
            if new == was and self.path(name).exists():
                return new
            if not self.save(name, new, sure, expected=stamp):
                raise Trouble(FULL)
            return new


# ---- settings ----

class Field(NamedTuple):
    default: Any
    kind: str                   # bool, choice, text, number, address, keys, name, language, places
    choices: tuple = ()         # for a number: the least and the most
    help: str = ""


BRAINS = ("claude", "chatgpt", "server", "anthropic")
FIELDS: dict[str, Field] = {
    "ready": Field(False, "bool", (), "The first setup is done"),
    "setup_step": Field(0, "number", (0, 3), "Last unfinished setup page"),
    "brain": Field("claude", "choice", BRAINS + ("none",), "Who plans the steps: your Claude plan, your ChatGPT plan, a server such as Ollama on this PC, or a key for Anthropic. Choose none for short commands only"),
    "thinker": Field("", "choice", ("",) + BRAINS, "Who answers hard questions. Empty: the same one"),
    "claude_model": Field("", "text", (), "Claude's model for steps. Empty: the one that was tested"),
    "claude_thinker": Field("", "text", (), "Claude's model for hard questions"),
    "chatgpt_model": Field("", "text", (), "ChatGPT's model for steps. Empty: what Codex uses"),
    "chatgpt_thinker": Field("", "text", (), "ChatGPT's model for hard questions"),
    "server_address": Field("http://127.0.0.1:11434/v1", "address", (), "Where a model of your own answers"),
    "server_model": Field("", "text", (), "Its name. Empty: the first one there"),
    "server_thinker": Field("", "text", (), "The model there for hard questions. Empty: the same"),
    "server_sees": Field(False, "bool", (), "It understands pictures"),
    "server_thinks": Field(False, "bool", (), "It may think before it answers. Slower"),
    "server_key": Field("", "name", (), "The name of the environment variable with the key for that server. Never the key itself"),
    "anthropic_model": Field("", "text", (), "The model for steps with a key for Anthropic"),
    "anthropic_thinker": Field("", "text", (), "The same for hard questions"),
    "anthropic_key": Field("ANTHROPIC_API_KEY", "name", (), "The name of the environment variable with that key. Never the key itself"),
    "speaks": Field(True, "bool", (), "Answers are spoken"),
    "voice": Field("", "text", (), "The voice. Empty: the best one here"),
    "voice_address": Field("", "address", (), "A speech server of your own for the voice. Empty: none"),
    "voice_server_model": Field("", "text", (), "The model there"),
    "voice_key": Field("", "name", (), "The name of the environment variable with its key"),
    "speed": Field(1.0, "number", (.5, 2.0), "How fast it speaks. 1 is normal"),
    "voice_level": Field(100, "number", (20, 100), "How loud it speaks, in percent. The sound check lowers it where the microphone alone is not enough"),
    "ears": Field("", "text", (), "What hears you. Empty: the best one here. off: you only type"),
    "ears_model": Field("", "text", (), "The model that hears. Empty: what suits this PC"),
    "ears_address": Field("", "address", (), "A speech server of your own that hears. Empty: none, your speech stays here"),
    "ears_server_model": Field("", "text", (), "The model there"),
    "ears_key": Field("", "name", (), "The name of the environment variable with its key"),
    "mic": Field("", "text", (), "The microphone. Empty: the system's"),
    "speaker": Field("", "text", (), "Where the voice comes out. Empty: the system's"),
    "language": Field("", "language", (), "What you speak, such as en or de. Empty: it tells by itself"),
    "barge": Field(True, "bool", (), "Talking over the voice stops it"),
    "manual_approval": Field(False, "bool", (), "Approve only with the Yes button or terppilot yes in your own terminal"),
    "hotkey": Field("ctrl+alt+l", "keys", (), "Tap to talk or hang up, hold for push to talk"),
    "hotkey_type": Field("", "keys", (), "Opens the box to type in. Empty: none"),
    "bar": Field(False, "bool", (), "The bar stays on the screen while nothing goes on"),
    "spots": Field({}, "places", (), "Where the bar was dragged to, for each screen"),
    "pointer": Field(True, "bool", (), "Show where something is pressed"),
    "recorded": Field(True, "bool", (), "The bar can be seen in recordings and shared screens"),
    "pictures": Field(False, "bool", (), "Pictures of a window may go to the brain"),
    "sounds": Field(True, "bool", (), "Small sounds, and the sound of a timer"),
    "history": Field(True, "bool", (), "Keep what was asked and what came of it"),
    "history_days": Field(30, "number", (0, 3650), "Days until it is deleted. 0: never"),
    "agents": Field(False, "bool", (), "Let other agents use this PC. Only you turn this on"),
    "login": Field(False, "bool", (), "Start when you sign in"),
}
# Other words for the same, so that a file or a command written by hand works too.
ALSO = {"local_address": "server_address", "local_model": "server_model", "api_model": "anthropic_model", "api_key": "anthropic_key", "shortcut": "hotkey", "microphone": "mic", "autostart": "login", "voice_name": "voice"}
WORDS = {"codex": "chatgpt", "local": "server", "ollama": "server", "api": "anthropic"}
MODS, ORDER = {"control": "ctrl", "strg": "ctrl", "win": "super", "meta": "super", "cmd": "super", "option": "alt"}, ("ctrl", "alt", "shift", "super")


def keys(text: str) -> str:
    """"Alt + Control+L" is ctrl+alt+l."""
    parts = [MODS.get(p, p) for p in (x.strip() for x in text.lower().split("+"))]
    mods, rest = [m for m in ORDER if m in parts], [p for p in parts if p not in ORDER]
    if len(rest) != 1 or not re.fullmatch(r"[^\W_]|f\d{1,2}|[a-z]{3,12}|[^\w\s]", rest[0]) or len(set(parts)) != len(parts):
        raise ValueError
    if not (set(mods) & {"ctrl", "alt", "super"} or re.fullmatch(r"f\d{1,2}|pause|scroll_?lock|insert|menu", rest[0])):
        raise ValueError                                                    # a letter alone would be gone from the keyboard
    return "+".join(mods + rest)


def fitted(name: str, value: Any) -> Any:
    """The value as it is kept. Raises Trouble with a sentence for the user."""
    name = ALSO.get(name, name)
    f = FIELDS.get(name)
    if not f:
        raise Trouble(f"there is no setting called {name}")
    if f.kind == "bool":
        if isinstance(value, str) and value.strip().lower() in ("on", "yes", "true", "1", "off", "no", "false", "0"):
            return value.strip().lower() in ("on", "yes", "true", "1")
        if isinstance(value, bool) or value in (0, 1):
            return bool(value)
        raise Trouble(f"{name} is on or off")
    if f.kind == "number":
        try:
            n = float(value)
            if name == "speed" and 50 <= n <= 200:              # in percent
                n /= 100
            if isinstance(value, bool) or not math.isfinite(n) or not f.choices[0] <= n <= f.choices[1]:
                raise ValueError
        except (TypeError, ValueError):
            raise Trouble(f"{name} is a number from {f.choices[0]:g} to {f.choices[1]:g}") from None
        return int(n) if isinstance(f.default, int) else round(n, 3)
    if f.kind == "places":
        try:
            if not isinstance(value, dict) or len(json.dumps(value, allow_nan=False)) > 5000:
                raise ValueError
        except (TypeError, ValueError):
            raise Trouble(f"{name} holds one place for each screen") from None
        return copy.deepcopy(value)
    if not isinstance(value, str) or len(value) > 300 or re.search(r"[\x00-\x1f\x7f]", value):
        raise Trouble(f"{name} is a short text")
    v = value.strip()
    if f.kind == "choice":
        v = WORDS.get(v.lower(), v.lower())
        if v not in f.choices:
            raise Trouble(f"{name} is one of: {', '.join(c or 'empty' for c in f.choices)}")
    elif f.kind == "address" and v:
        try:
            u = urlsplit(v if "//" in v else "http://" + v)
            good = u.scheme in ("http", "https") and u.hostname and not u.username and not u.password and not re.search(r"\s", v) and (u.port or 1)
        except ValueError:
            good = False
        if not good:
            raise Trouble(f"{name} is an address such as {FIELDS['server_address'].default}")
        v = u.geturl().rstrip("/")
    elif f.kind == "name":
        if v and (not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,40}", v) or re.match(r"(?i)sk[-_]|gh[pousr]_|github_pat_|AIza", v)):
            raise Trouble(f"{name} is the name of an environment variable, such as {FIELDS['anthropic_key'].default}. The key itself is never kept")       # and it is not repeated here
    elif f.kind == "language":
        v = v.replace("-", "_").split(".")[0]
        v = "" if v.lower() in ("", "auto", "system") else v
        if v and not re.fullmatch(r"[A-Za-z]{2,3}(?:_[A-Za-z]{2,4})?", v):
            raise Trouble(f"{name} is a short code such as en or de")
    elif f.kind == "keys" and v:
        try:
            v = keys(v)
        except ValueError:
            raise Trouble(f"{name} is a key with ctrl, alt or super, such as {FIELDS['hotkey'].default}") from None
    return v


class Settings:
    """s.brain, s["brain"] and s.get("brain") are the same. A value that makes no sense counts as its default, and stays in the file until somebody sets it."""
    FIELDS = FIELDS

    def __init__(self, store: Store | None = None):
        self.store = store or Store(kind="config")
        self._lock, self._told, self._stamp = threading.RLock(), [], None
        self._all: dict[str, Any] = {}
        self.wrong: dict[str, str] = {}             # what could not be used, and why, for the doctor
        self._read()

    def _read(self) -> None:
        self._stamp = self.store.stamp("settings")
        kept, good, self.wrong = self.store.load("settings", {}), {}, {}
        for name, f in FIELDS.items():
            good[name] = copy.deepcopy(f.default)
            for key in (name, *(k for k, v in ALSO.items() if v == name and name not in kept)):
                if key not in kept:
                    continue
                try:
                    good[name] = fitted(name, kept[key])
                except Trouble as e:
                    self.wrong[name] = str(e)
        self._all = good

    def __getattr__(self, name: str) -> Any:
        if name in FIELDS:
            return self._all[name]
        raise AttributeError(name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name in FIELDS:
            self.set(**{name: value})
        else:
            object.__setattr__(self, name, value)

    def __getitem__(self, name: str) -> Any:
        return self._all[ALSO.get(name, name)]

    def __contains__(self, name: str) -> bool:
        return ALSO.get(name, name) in FIELDS

    def get(self, name: str, default: Any = None) -> Any:
        return self._all.get(ALSO.get(name, name), default)

    def all(self) -> dict[str, Any]:
        return copy.deepcopy(self._all)

    def on_change(self, do: Callable[[set[str]], None]) -> None:
        self._told.append(do)

    def set(self, **new: Any) -> set[str]:
        """All of them, or none if one is wrong. Gives the names that are different now."""
        return self.set_if({}, **new)

    def set_if(self, expected: dict, **new: Any) -> set[str]:
        """An old sound check or its Undo must not overwrite a newer setting."""
        good = {ALSO.get(name, name): fitted(name, v) for name, v in new.items()}

        if good.get("ready"):
            good["setup_step"] = 0

        def change(d):
            for key, value in expected.items():
                if fitted(key, d.get(key, FIELDS[key].default)) != value:
                    raise Trouble("Your settings changed in the meantime. I left the newer choice alone.")
            return {**d, **good}

        with self._lock:
            before = self.all()
            self.store.change("settings", {}, change)
            self._read()
            changed = {n for n in FIELDS if self._all[n] != before[n]}
        self._tell(changed)
        return changed

    def reset(self, *names: str) -> set[str]:
        return self.set(**{n: FIELDS[n].default for n in names or FIELDS if n in FIELDS})

    def refresh(self) -> set[str]:
        """What another process has changed since. Costs one look at the file's date."""
        with self._lock:
            if "settings" not in self.store.shut and self.store.stamp("settings") == self._stamp:
                return set()
            before = self.all()
            self._read()
            changed = {n for n in FIELDS if self._all[n] != before[n]}
        self._tell(changed)
        return changed

    def _tell(self, changed: set[str]) -> None:
        for do in list(self._told) if changed else ():
            do(changed | {k for k, name in ALSO.items() if name in changed})
