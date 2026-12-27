"""Handing one message to a bridge that runs inside another program (bridges/): a file in a folder both can see.

Whoever deletes the file owns the message. So it is never delivered twice, and when nobody took it this side
knows for certain that it did not go out.
"""
from __future__ import annotations

import json
import os
import secrets
import time
from typing import Optional

from .core import ConnectError

LIMIT = 200_000     # letters
STOPPED = "Stopped, so nothing was sent."


def load(path: str) -> Optional[dict]:
    """A small JSON file that the other side may be replacing just now, or nothing."""
    try:
        with open(path, encoding="utf-8") as f:
            got = json.loads(f.read(1_000_000))
        return got if isinstance(got, dict) else None
    except (OSError, ValueError):
        return None


def write(path: str, text: str) -> None:
    """All of it or nothing."""
    tmp = f"{path}.{secrets.token_hex(4)}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def hand_over(folder: str, name: str, message: dict, app: str, wait: float = 5.0, reply: bool = False, *, cancelled=None) -> dict:
    """Returns once the bridge has it, with what it answered if there is to be a reply. Raises when it certainly did not take it."""
    if len(message["text"]) > LIMIT:
        raise ConnectError(f"{app}: that message is too long")
    base = os.path.join(folder, f"{name}.{secrets.token_hex(8)}")
    letter, refused, done = base + ".msg", base + ".no", base + ".yes"
    if cancelled and cancelled():
        raise ConnectError(STOPPED)
    try:
        write(letter, json.dumps(dict(message, v=1, at=int(time.time() * 1000)), ensure_ascii=False))
    except OSError as e:
        raise ConnectError(f"{app}: I could not hand the message over ({e.__class__.__name__})") from e
    end = time.monotonic() + wait
    while os.path.exists(letter):
        stopped = cancelled and cancelled()         # it can still be taken back until the other side has it
        if stopped or time.monotonic() > end:
            try:
                os.remove(letter)
            except FileNotFoundError:
                break                               # taken in this very moment
            except OSError:                         # being read right now: it decides within moments
                end += .5
                continue
            raise ConnectError(STOPPED if stopped else f"{app}: it did not take the message, so nothing was sent. It may be busy or stuck")
        time.sleep(.03)
    end = time.monotonic() + (5 if reply else .3)   # a refusal is written right behind it
    while time.monotonic() < end:
        if reply and (got := load(done)) is not None:
            _away(done)
            return got
        if os.path.exists(refused):
            time.sleep(.03)                         # one that is written in place may not be whole yet
            why = (load(refused) or {}).get("why") or "it was refused"
            _away(refused)
            raise ConnectError(f"{app}: the message was not sent: {why}" if message["text"] else f"{app}: {why}")
        time.sleep(.03)
    if reply:
        raise ConnectError(f"{app}: it took that, but did not say what came of it. Look there before you try again")
    return {}


def _away(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass
