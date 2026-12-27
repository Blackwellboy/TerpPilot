"""Plan, never apply, a profile-local TerpPilot entry in Hermes config.yaml."""
import json
import re
from textwrap import indent

import yaml

from .core import DESKTOP_TOOLS


class _Config(yaml.SafeLoader):
    """Keep source marks and reject ambiguity before a dict can hide it."""

    def compose_node(self, parent, index):
        alias = self.check_event(yaml.AliasEvent)
        node = super().compose_node(parent, index)
        if alias:
            self.shared.add(node)
        return node

    def construct_mapping(self, node, deep=False):
        # Also refuse merge keys. Flattening them loses who owns each key.
        if any(k.tag == "tag:yaml.org,2002:merge" for k, _ in node.value):
            raise ValueError
        values = super().construct_mapping(node, deep)
        if len(values) != len(node.value):
            raise ValueError
        return values


def _read(text):
    loader = _Config(text)
    try:
        loader.shared = set()
        root = loader.get_single_node()       # SafeLoader's compose step, before construction
        if root is None:
            return None, {}, set()
        if not isinstance(root, yaml.MappingNode):
            raise ValueError
        data = loader.construct_document(root)
        if type(data) is not dict:
            raise ValueError
        return root, data, loader.shared
    finally:
        loader.dispose()


def _child(parent, name, shared):
    found = None, None
    if parent:
        for key, value in parent.value:
            if key.value.strip().casefold() == name:
                if key.value != name or key in shared or value in shared:
                    raise ValueError
                found = key, value
    return found


def _unshared(node, shared):
    if node in shared:
        return False
    if isinstance(node, yaml.MappingNode):
        return all(_unshared(k, shared) and _unshared(v, shared) for k, v in node.value)
    if isinstance(node, yaml.SequenceNode):
        return all(_unshared(v, shared) for v in node.value)
    return True


def _fragment(text, parent, key, name, value):
    """Return insertion offset and exact text. Prefixing keeps trailing comments
    and even a missing final newline intact. Never dump the rest of the file."""
    if parent and parent.flow_style:
        start = key.start_mark.index if key else parent.start_mark.index + 1
        if not key and text[start - 1] != "{":
            raise ValueError
        # Quoted nested keys distinguish a newly inserted section from a
        # pre-existing empty mcp_servers: {} when undoing the installation.
        body = name + ": " + json.dumps(value, ensure_ascii=False)
        others = len(parent.value) - (1 if key else 0)
        return start, body + (", " if others else "")
    mark = (key or parent).start_mark if parent else None
    spaces = " " * mark.column if mark else ""
    start = mark.index - len(spaces) if mark else int(text.startswith("\ufeff"))
    if start < 0 or text[start:start + len(spaces)] != spaces:
        raise ValueError
    newline = re.search(r"\r\n?|\n", text)
    block = yaml.safe_dump({name: value}, default_flow_style=None, sort_keys=False, allow_unicode=True, width=10**6)
    return start, indent(block, spaces).replace("\n", newline[0] if newline else "\n")


def _without(text, at, block):
    if not text.startswith(block, at):
        return "conflict", text
    proposed = text[:at] + text[at + len(block):]
    _read(proposed)       # An added trailing comma, for instance, could leave {,}.
    return "ready", proposed


def configure(text: str, command: str, args: list[str], *, remove=False, verbs=()) -> tuple[str, str]:
    """Return current state and proposed text. Never surface parser diagnostics
    (the surrounding lines may contain credentials). Ownership is the caller's
    check. Here removal also requires an exact match to our generated span."""
    try:
        if not command.strip() or not isinstance(args, list) or isinstance(verbs, str):
            raise ValueError
        if any(not isinstance(s, str) or re.search(r"[\x00-\x1f]|\$\{", s) for s in (command, *args)):
            raise ValueError
        names = list(dict.fromkeys((*DESKTOP_TOOLS, *verbs)))
        if any(not re.fullmatch(r"[a-zA-Z0-9_-]+", name) for name in names):
            raise ValueError
        entry = dict(command=command, args=args, enabled=True,
                     tools=dict(include=names, resources=False, prompts=False))
        root, data, shared = _read(text)
        section, servers = _child(root, "mcp_servers", shared)
        if servers and (not isinstance(servers, yaml.MappingNode) or type(data["mcp_servers"]) is not dict):
            raise ValueError
        key, current = _child(servers, "terppilot", shared)
        if current:
            actual = data["mcp_servers"]["terppilot"]
            # JSON distinguishes true/false from 1/0, unlike dict equality.
            if not _unshared(current, shared) or json.dumps(actual, sort_keys=True) != json.dumps(entry, sort_keys=True):
                return "conflict", text
            if not remove:
                return "ready", text
            if len(servers.value) == 1:
                at, block = _fragment(text, root, section, "mcp_servers", {"terppilot": entry})
                if text.startswith(block, at):
                    return _without(text, at, block)
                if not servers.flow_style:
                    return "conflict", text
            return _without(text, *_fragment(text, servers, key, "terppilot", entry))
        if remove:
            return "absent", text
        if servers:
            at, block = _fragment(text, servers, None, "terppilot", entry)
        else:
            at, block = _fragment(text, root, None, "mcp_servers", {"terppilot": entry})
        proposed = text[:at] + block + text[at:]
        # Never offer text we cannot parse back and undo exactly.
        if configure(proposed, command, args, remove=True, verbs=names) != ("ready", text):
            return "invalid", text
        return "absent", proposed
    except (yaml.YAMLError, ValueError, TypeError, LookupError, AttributeError, OverflowError, RecursionError):
        return "invalid", text
