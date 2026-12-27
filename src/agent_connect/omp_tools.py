"""Connect TerpPilot and OMP, both ways, and undo it: the bridge for messages, and TerpPilot's five tools for OMP.

Only these two places in OMP's own folder are touched: extensions/terppilot.ts, and the entry "terppilot" in mcp.json.
What is there and not ours stays as it is, and is said.
"""
from __future__ import annotations

import json
import os
import re
import secrets
from pathlib import Path
from typing import List

from .adapters.omp import agent_dir, program
from .core import ConnectError
from .mailbox import write

BRIDGE = Path(__file__).with_name("bridges") / "omp.ts"
_PLACEHOLDER = "__TERPPILOT_CONNECTION__"


def installed(text: str) -> str:
    """Only a verbatim copy with our installation ID is ours to remove."""
    match = re.search(r'^const CONNECTION = "([0-9a-f]{32})";$', text, re.M)
    if match and text == BRIDGE.read_text("utf-8").replace(_PLACEHOLDER, match[1]):
        return match[1]
    return ""


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return f.read()
    except FileNotFoundError:
        return ""
    except (OSError, ValueError) as e:
        raise ConnectError(f"omp: I could not read {path}") from e


def configure(text: str, command: str, args: List[str], *, remove: bool = False) -> tuple:
    """State (absent, ready, previous or conflict) and updated text. Never log configuration values."""
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate configuration key")
        return obj

    try:
        data = json.loads(text.removeprefix("\ufeff"), object_pairs_hook=unique) if text.strip("\ufeff \t\r\n") else {}
    except ValueError:
        return "conflict", text
    servers = data.get("mcpServers", {}) if isinstance(data, dict) else None
    if not isinstance(servers, dict):
        return "conflict", text
    entry, there = {"type": "stdio", "command": command, "args": args}, servers.get("terppilot")
    if "terppilot" in servers and there != entry:
        # The same script somewhere else is an older copy of TerpPilot, which this one may replace.
        old = isinstance(there, dict) and set(there) == set(entry) and there["type"] == "stdio" and isinstance(there["args"], list) \
            and len(there["args"]) == 2 and re.search(r"[\\/]terppilot\.py$", str(there["args"][0])) and there["args"][1] == "mcp"
        if remove or not old:
            return "conflict", text
    state = "ready" if there == entry else "previous" if there else "absent"
    if there is None if remove else state == "ready":
        return state, text
    servers = {k: v for k, v in servers.items() if k != "terppilot"} | ({} if remove else {"terppilot": entry})
    data = dict(data, mcpServers=servers)
    indent = re.search(r"\n([ \t]+)\S", text)
    new = json.dumps(data, ensure_ascii=False, indent=indent[1] if indent else 2) + "\n"
    return state, ("\ufeff" if text.startswith("\ufeff") else "") + (new.replace("\n", "\r\n") if "\r\n" in text else new)


def change(command: str, args: List[str], *, remove: bool = False) -> List[str]:
    """Does it, and says what it did, a line for each."""
    home = agent_dir()
    if not remove and not program() and not os.path.isdir(home):
        raise ConnectError("omp: I could not find OMP on this PC")
    bridge, tools = os.path.join(home, "extensions", "terppilot.ts"), os.path.join(home, "mcp.json")
    there, before = _read(bridge), _read(tools)
    if os.path.lexists(bridge) and (os.path.islink(bridge) or not installed(there)):
        raise ConnectError("omp: the extension is different or from an older release. Check extensions/terppilot.ts first. I changed nothing")
    ours = there or BRIDGE.read_text("utf-8").replace(_PLACEHOLDER, secrets.token_hex(16))
    state, after = configure(before, command, args, remove=remove)
    if os.path.islink(tools) or state == "conflict" or state == "previous" and not there:
        raise ConnectError(f"omp: {tools} already has another \"terppilot\", or I cannot read it safely, so I changed nothing")
    try:
        if _read(bridge) != there or os.path.lexists(bridge) != bool(there):
            raise ConnectError("omp: the extension changed meanwhile. Run this again")
        if remove:
            if there:
                os.remove(bridge)
        elif not there:
            os.makedirs(os.path.dirname(bridge), exist_ok=True)
            with open(bridge, "x", encoding="utf-8", newline="") as f:
                f.write(ours)
        if after != before:
            if _read(tools) != before:
                raise ConnectError(f"omp: {tools} changed while I was at it. Run this again")
            write(tools, after)
    except OSError as e:
        raise ConnectError(f"omp: I could not write there ({e.__class__.__name__})") from e
    if remove:
        return ["OMP is disconnected. Open sessions stop accepting messages. Restart OMP to remove the tools from those sessions." if there or after != before else "OMP was not connected."]
    return [f"Messages to OMP: {'ready' if there else 'connected'}.",
            f"TerpPilot's tools in OMP: {'ready' if after == before else 'connected'}. They stay off until you switch on \"Let other agents use this PC\" in TerpPilot's settings.",
            "Sessions that are open now join in when you open them again."]
