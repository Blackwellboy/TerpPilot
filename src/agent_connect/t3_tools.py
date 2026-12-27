"""Plan a local T3 Code settings.json edit. No file, session or approval access.

The caller verifies the project id and local launcher, reviews the change, and
checks the original bytes again before saving. Neither returned string is a log.
See pingdotgg/t3code v0.1.18, docs/user/tools.md and serverSettings.ts.
"""
import json
import re
from pathlib import PureWindowsPath

_NAME = "terppilot"
_SPACE = re.compile(r"\s*")
_COLON = re.compile(r"\s*:\s*")


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def _invalid_number(_):
    raise ValueError


def _members(text, start):
    """Offsets for one already validated JSON object. Keep unrelated text verbatim."""
    decoder = json.JSONDecoder()
    at = _SPACE.match(text, start + 1).end()
    fields = {}
    while text[at] != "}":
        key, colon = decoder.raw_decode(text, at)
        value = _COLON.match(text, colon).end()
        _, end = decoder.raw_decode(text, value)
        fields[key] = at, value, end
        at = _SPACE.match(text, end).end()
        if text[at] == ",":
            at = _SPACE.match(text, at + 1).end()
    return fields


def existing_depth(text, project):
    """Count the parents in a validated project path that predate this link."""
    node = json.loads(text or "{}")
    for depth, key in enumerate(("projectSettingsOverrides", project, "mcpServers")):
        if key not in node:
            return depth
        node = node[key]
    return 3


def _edit(text, path, entry, keep=0):
    # Add one member at the first missing level. On removal, prune only
    # containers emptied by this deletion, stopping before any sibling.
    start = len(text) - len(text.lstrip())
    for depth, key in enumerate(path):
        fields = _members(text, start)
        if key not in fields:
            for part in reversed(path[depth + 1:]):
                entry = {part: entry}
            prefix = text[start + 1:next(iter(fields.values()))[0]] if fields else ""
            member = json.dumps({key: entry}, ensure_ascii=False)[1:-1]
            pos = next(reversed(fields.values()))[2] if fields else start + 1
            return text[:pos] + ("," + prefix if fields else "") + member + text[pos:]
        begin, start, end = fields[key]
        if depth <= keep or len(fields) > 1:
            keys = list(fields)
            index = keys.index(key)
            left = fields[keys[index - 1]][2] if index else begin
            right = fields[keys[1]][0] if not index and len(keys) > 1 else end
    return text[:left] + text[right:]


def _same(entry, command, args):
    if not isinstance(entry, dict) or entry.get("enabled", True) is not True:
        return False
    # T3 accepts command snippets and saves a normalized stdio transport.
    if "transport" in entry:
        if entry.keys() - {"enabled", "transport", "eager"} or entry.get("eager", False) is not False:
            return False
        stdio = dict(type="stdio", command=command, args=args)
        return entry["transport"] in (stdio, dict(stdio, env=[]))
    return (not entry.keys() - {"enabled", "command", "args", "env"}
            and entry.get("command") == command and entry.get("args") == args and entry.get("env", {}) == {})


def _local(path):
    return (isinstance(path, str) and path == path.strip() and "${" not in path
            and not re.search(r'[\x00-\x1f\ud800-\udfff"]', path) and PureWindowsPath(path).is_absolute()
            and not PureWindowsPath(path).drive.startswith("\\\\"))


def _child(obj, name, default):
    if not isinstance(obj, dict) or any(k != name and k.strip().casefold() == name.casefold() for k in obj):
        raise ValueError
    return obj.get(name, default)


def configure(text: str, command: str, args: list[str], *, project: str, remove=False, keep=0) -> tuple[str, str]:
    """Return the state BEFORE the edit, plus the proposal or the untouched input.

    Only absent + add or ready + remove can change text. An inherited server
    belongs to the environment. Removing a local entry can reveal one again.
    """
    if (not isinstance(text, str) or not isinstance(project, str) or not re.fullmatch(r"[\w:.-]{1,200}", project)
            or project in {".", "..", "__proto__", "prototype", "constructor"} or type(remove) is not bool or type(keep) is not int or not 0 <= keep <= 3
            or not _local(command) or not isinstance(args, list) or len(args) not in (2, 5)
            or not _local(args[0]) or args[1] != "mcp" or len(args) == 5 and (
                args[2] != "--instance" or not _local(args[3]) or not isinstance(args[4], str)
                or not re.fullmatch(r"[0-9]{1,5}", args[4]) or not 0 < int(args[4]) <= 65535)):
        return "invalid", text
    try:
        data = json.loads(text or "{}", object_pairs_hook=_unique, parse_constant=_invalid_number)
        projects = _child(data, "projectSettingsOverrides", {})
        if not isinstance(projects, dict) or any(key != project and key.strip() == project for key in projects):
            return "invalid", text
        local = _child(projects.get(project, {}), "mcpServers", {})
        global_servers = _child(data, "mcpServers", {})
        disabled = _child(data, "disabledAgentMcpServers", [])
        eager = _child(data, "eagerMcpServers", [])
        if any(not isinstance(seq, list) or not all(isinstance(name, str) for name in seq) for seq in (disabled, eager)):
            return "invalid", text
        for servers in (global_servers, local):
            if not isinstance(servers, dict):
                return "invalid", text
            if any(key != _NAME and key.strip().casefold() == _NAME for key in servers):
                return "conflict", text
            if _NAME in servers and not _same(servers[_NAME], command, args):
                return "conflict", text
        path = ("projectSettingsOverrides", project, "mcpServers", _NAME)
        if _NAME in local:
            return "ready", _edit(text, path, None, keep) if remove else text
        if _NAME in global_servers:
            return "inherited", text
        # T3 ignores a provider-wide block once ANY project defines this name.
        # An inherited eager setting would launch it with every session.
        if any(name.strip().casefold() == _NAME for name in disabled + eager):
            return "conflict", text
        return "absent", text if remove else _edit(text or "{}", path, dict(command=command, args=args))
    except (ValueError, RecursionError):
        return "invalid", text
