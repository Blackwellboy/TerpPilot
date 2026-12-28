"""Keys for services. TerpPilot only ever knows the NAME of a key, such as OPENROUTER_API_KEY. The key itself is in the environment, or in the desktop's own
keyring, through `secret-tool` (Debian and Ubuntu: libsecret-tools, Fedora and Arch: libsecret).

A key is never printed, never part of an error and never on a command line, where every program on the computer could read it.
"""
from __future__ import annotations

import os
import re

from .. import core
from . import program

SERVICE = "terppilot"
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")
_KEY = re.compile(r"(?i)^(?:sk|gh[pousr]|github_pat|xox[a-z]|glpat|gsk|hf|aiza|secret)[_-]?(?=.{16})[\w-]*$")
MISSING = "There is no program for the keyring on this computer. Install libsecret-tools (on Fedora and Arch: libsecret), or put the key in an environment variable."


def named(name: str) -> str:
    """The name, if it can be one. Somebody may have put the key itself there, so the text never repeats it."""
    name = (name or "").strip()
    if not _NAME.fullmatch(name) or _KEY.match(name) and not name.isupper():
        raise core.Down("That is not the name of a key. Enter a name such as OPENROUTER_API_KEY, and keep the key itself in the keyring.")
    return name


def clean(value: str) -> str:
    """A key as it can be sent. Checked here, because Python would repeat a broken one in its error."""
    value = (value or "").strip()
    if not value or len(value) > 4096 or not all("!" <= c <= "~" for c in value):
        raise core.Down("That key has characters in it that no key has. Copy it once more.")
    return value


def _tool(*args: str, said: str = "", seconds: float = 30) -> tuple[int, str] | None:
    exe = program.find("secret-tool")
    if not exe:
        raise core.Down(MISSING)
    return program.once([exe, *args], dict(os.environ), seconds, said)       # it may have to ask the user to unlock the keyring


def key_get(name: str) -> str:
    """The key, or "" if there is none. What is in the environment comes first."""
    name = named(name)
    if value := os.environ.get(name, "").strip():
        return clean(value)
    if not program.find("secret-tool"):
        return ""
    got = _tool("lookup", "service", SERVICE, "key", name)
    return clean(got[1]) if got and got[0] == 0 and got[1].strip() else ""


def key_where(name: str) -> str:
    """"environment", "keyring" or "" if there is none. For the settings, which never show the key."""
    name = named(name)
    try:
        return "environment" if os.environ.get(name, "").strip() else "keyring" if key_get(name) else ""
    except core.Down:
        return ""


def key_set(name: str, value: str) -> None:
    """Puts it in the keyring. Raises Down if that did not work."""
    name, value = named(name), clean(value)
    got = _tool("store", "--label", f"TerpPilot: {name}", "service", SERVICE, "key", name, said=value, seconds=90)
    back = _tool("lookup", "service", SERVICE, "key", name) if got and got[0] == 0 else None
    if not back or back[1].strip() != value:
        raise core.Down("The keyring did not take the key. Is it unlocked?")


def key_drop(name: str) -> None:
    """Takes it out of the keyring. One in the environment stays: that is not ours."""
    name = named(name)
    if program.find("secret-tool"):
        _tool("clear", "service", SERVICE, "key", name)
