"""Invented profiles and the real TerpPilot tools/list. No desktop calls or accounts."""
import asyncio
import json
import re
import sys
from pathlib import Path

import yaml

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
from agent_connect.hermes_tools import configure       # noqa: E402

PYTHON = r"C:\Program Files\Amélie #3\python.exe"
ARGS = [r"C:\Pilot's demo\[1], with spaces\terppilot.py", "mcp"]


def plan(text, **options):
    return configure(text, PYTHON, ARGS, **options)


def roundtrip(before, *extra):
    state, after = plan(before, verbs=extra)
    assert state == "absent" and after != before
    assert plan(before, remove=True, verbs=extra) == ("absent", before)
    assert plan(after, verbs=extra) == ("ready", after)
    assert plan(after, verbs=extra, remove=True) == ("ready", before)
    if "\r\n" in before:
        assert "\n" not in after.replace("\r\n", "")
    if before.startswith("\ufeff"):
        assert after.startswith("\ufeff")
    config = yaml.safe_load(after)
    servers = config["mcp_servers"]
    expected = ["look", "act", "check", "task", "stop", *extra]
    assert servers.pop("terppilot") == dict(command=PYTHON, args=ARGS, enabled=True,
                                             tools=dict(include=expected, resources=False, prompts=False))
    prior = yaml.safe_load(before) or {}
    if "mcp_servers" not in prior:
        assert config.pop("mcp_servers") == {}
    assert config == prior
    return after


def refuses(text, expected):
    for remove in (False, True):
        assert plan(text, remove=remove) == (expected, text)


def test_planner():
    installed = roundtrip("")
    for before in (
        "  ", "# no configuration", "\ufeff# résumé\r\n", "---\nmodel: mine\n...\n",
        "tools: [a, b]\nmodel: mine", "  nested: 1\n  offset: 2\n",
        "mcp_servers: {}  # keep", "mcp_servers: { }", "mcp_servers: {other: {command: x}}",
        "{}", "{model: mine}", '{"mcp_servers": {}}', "{mcp_servers: {other: {command: x}}}",
        "default: &theme [green, blue]\ncustom: *theme\n",
        "note: |\n  mcp_servers:\n    terppilot: unrelated\n",
        "\ufeffmcp_servers: # desktop\r\n    'else':\r\n        command: 'my cmd'\r\n\r\n# keep\r\nmodel: mine",
    ):
        roundtrip(before)

    private = "    env: {API_TOKEN: 'fake private value'} # leave this alone\n"
    after = roundtrip("mcp_servers:\n  other:\n    command: existing\n" + private, "status")
    assert private in after and after.count("fake private value") == 1
    refuses(after, "conflict")           # different tool selection
    for old, new in (("enabled: true", "enabled: false"), ("enabled: true", "enabled: 1"),
                     ("python.exe", "other.exe"), ("prompts: false", "prompts: true"),
                     ("    args:", "    env: {USER: other}\n    args:")):
        refuses(installed.replace(old, new), "conflict")
    refuses("mcp_servers: {terppilot: {command: another}}", "conflict")
    refuses("mcp_servers:\n  terppilot: null", "conflict")
    changed = installed.replace("enabled: true", "enabled: true  # keep my note")
    assert plan(changed) == ("ready", changed)
    assert plan(changed, remove=True) == ("conflict", changed)
    for flow in ("{}", "mcp_servers: {}"):
        trailing = roundtrip(flow)[:-1] + ",}"
        assert plan(trailing) == ("ready", trailing)
        assert plan(trailing, remove=True) == ("invalid", trailing)

    for broken in (
        "[unclosed", "mcp_servers: [test]", "mcp_servers: null", "name: !!unknown tag",
        "sensitive: !!bool private", "number: !!int ''", "number: !!float ''",
        "mcp_servers: {}\nmcp_servers: {}", "first: abc\n'first': def", "---\na: 1\n---\nb: 2",
        "mcp_servers: {terppilot: {}, 'terppilot': {}}", "mcp_servers: {TerpPilot: {}}",
        installed + "MCP_SERVERS: {}\n", installed + "  TerpPilot: {}\n",
        "commands: &a {}\nmcp_servers: *a", "mcp_servers: &a {}\ncopy: *a",
        "defaults: &d {terppilot: {}}\nmcp_servers: {<<: *d}",
        installed.replace("enabled: true", "enabled: false\n    enabled: true"),
    ):
        refuses(broken, "invalid")
    refuses(installed.replace("terppilot:", "terppilot: &copy") + "other: *copy\n", "invalid")
    for command in ("", "bad\ncommand", "prefix-${USER}-suffix"):
        assert configure("{}", command, ARGS) == ("invalid", "{}")


async def schemas():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    bridge = StdioServerParameters(command=sys.executable, args=["-B", str(SRC / "terppilot.py"), "mcp"])
    async with asyncio.timeout(20), stdio_client(bridge) as (reader, writer), ClientSession(reader, writer) as session:
        await session.initialize()
        return {tool.name: tool.inputSchema for tool in (await session.list_tools()).tools}


def test_skill():
    from jsonschema import validate

    path = SRC / "agent_connect" / "skills" / "terppilot" / "SKILL.md"
    prefix, front, body = path.read_text(encoding="utf-8").split("---\n", 2)
    info = yaml.safe_load(front)
    assert not prefix and info["name"] == path.parent.name and info["platforms"] == ["windows"]
    assert 0 < len(info["description"]) <= 60
    examples = [(verb, json.loads(args)) for verb, args in re.findall(r"`(\w+)` `(\{[^\n`]*\})`", body)]
    offered = asyncio.run(schemas())
    enabled = yaml.safe_load(plan("")[1])["mcp_servers"]["terppilot"]["tools"]["include"]
    assert {verb for verb, _ in examples} == set(enabled) <= set(offered)
    assert any(verb == "check" and "job" in args for verb, args in examples)
    for verb, args in examples:
        schema = offered[verb]
        assert args.keys() <= schema.get("properties", {}).keys()
        validate(args, schema)


if __name__ == "__main__":
    test_planner()
    test_skill()
    print("Hermes MCP install, removal, refusals and skill examples against tools/list passed.")
