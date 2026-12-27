"""Handing one message to a bridge that runs inside another program (bridges/): a file in a folder both can see.

Removing the letter decides who owns it. Only a receipt tells us what the bridge did with it.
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
POLL, WITHDRAW, RECEIPT = .03, .5, 5.0


class Uncertain(ConnectError):
    """The bridge may have acted. Never automatically resend this request."""

    def __init__(self, app):
        super().__init__(f"{app}: I couldn't confirm delivery. Look there before you try again")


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


def _away(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


def _withdraw(base: str, app: str, stopped: bool) -> None:
    """Return only if the bridge won the claim. A Windows reader may briefly block deletion."""
    end = time.monotonic() + WITHDRAW
    marked = False
    while True:
        try:
            os.remove(base + ".msg")
        except FileNotFoundError:
            return
        except OSError:
            if not marked:
                try:
                    write(base + ".stop", "stop")
                    marked = True
                except OSError:
                    pass
            if time.monotonic() >= end:
                # Leave the veto for a delayed reader. It also checks the letter's deadline.
                raise Uncertain(app) from None
            time.sleep(POLL)
        else:
            if marked:
                _away(base + ".stop")
            raise ConnectError(STOPPED if stopped else f"{app}: it did not take the message, so nothing was sent. It may be busy or stuck")


def hand_over(folder: str, name: str, message: dict, app: str, wait: float = 5.0, reply: bool = False, *, cancelled=None) -> dict:
    """One publication. OMP confirms acceptance with {"ok": true}. Tern returns an operation-specific reply."""
    if len(message["text"]) > LIMIT:
        raise ConnectError(f"{app}: that message is too long")
    base = os.path.join(folder, f"{name}.{secrets.token_hex(8)}")
    letter, refused, done = base + ".msg", base + ".no", base + ".yes"
    if cancelled and cancelled():
        raise ConnectError(STOPPED)
    end = time.monotonic() + wait
    now = int(time.time() * 1000)
    try:
        write(letter, json.dumps(dict(message, v=2 if app == "tern" else 1, at=now, until=now + int(wait * 1000)), ensure_ascii=False))
    except OSError as e:
        raise ConnectError(f"{app}: I could not hand the message over ({e.__class__.__name__})") from e
    while os.path.exists(letter):
        stopped = bool(cancelled and cancelled())
        if stopped or time.monotonic() >= end:
            _withdraw(base, app, stopped)
            break
        time.sleep(POLL)
    end = time.monotonic() + RECEIPT
    while time.monotonic() < end:
        # Tern writes in place. A partial receipt may still become readable.
        no, yes = os.path.exists(refused), os.path.exists(done)
        if (no or yes) and (got := load(refused if no else done)) is not None:
            if no:
                _away(refused)
            if yes:
                _away(done)
            _away(base + ".stop")
            if (no and yes) or got.get("uncertain", False) is not False:
                raise Uncertain(app)
            if no:
                why = got.get("why")
                if got.get("ok") or not isinstance(why, str) or not why.strip():
                    raise Uncertain(app)
                raise ConnectError(f"{app}: the message was not sent: {why}" if message["text"] else f"{app}: {why}")
            if not got or "why" in got or got.get("ok", reply) is not True:
                raise Uncertain(app)
            return got
        if cancelled and cancelled():
            break
        time.sleep(POLL)
    raise Uncertain(app)
