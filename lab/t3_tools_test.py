"""Synthetic T3 settings only. No project lookup, file changes or live agent."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agent_connect.t3_tools import configure

PYTHON = r"C:\A $Pilot's PC\.venv\Scripts\python.exe"
ARGS = [r"C:\A $Pilot's PC\src\terppilot.py", "mcp"]
PROJECT = "project-a"
SHORT = dict(command=PYTHON, args=ARGS)
SAVED = dict(enabled=True, transport=dict(type="stdio", env=[], **SHORT))
OTHER = dict(command="docs-mcp")


def plan(text, remove=False):
    return configure(text, PYTHON, ARGS, project=PROJECT, remove=remove)


def settings(servers, **extra):
    return json.dumps(dict(projectSettingsOverrides={PROJECT: dict(mcpServers=servers)}, **extra))


class Tools(unittest.TestCase):
    def unchanged(self, state, text):
        for remove in (True, False):
            self.assertEqual(plan(text, remove), (state, text))

    def test_new(self):
        self.assertEqual(plan("", True), ("absent", ""))
        state, proposed = plan("")
        self.assertEqual(state, "absent")
        self.assertEqual(json.loads(proposed), json.loads(settings(dict(terppilot=SHORT))))
        self.assertEqual(plan(proposed), ("ready", proposed))
        self.assertEqual(plan(proposed, True), ("ready", "{}"))

    def test_only_selected_project_changes(self):
        original = {
            "mcpServers": {"docs": OTHER},
            "projectSettingsOverrides": {
                "project-b": {"mcpServers": {"terppilot": OTHER}},
                PROJECT: {"disabledSkills": {"terppilot": True}, "mcpServers": {"notes": OTHER}},
            },
            "other": [r'{},"terppilot":', 123, False, None],
        }
        text = json.dumps(original, indent="\t").replace("\n", "\r\n").replace("123", "1.2300e2") + "\r\n"
        state, proposed = plan(text)
        self.assertEqual(state, "absent")
        updated = json.loads(proposed)
        self.assertEqual(updated["projectSettingsOverrides"][PROJECT]["mcpServers"].pop("terppilot"), SHORT)
        self.assertEqual(updated, original)
        self.assertEqual(plan(proposed, True), ("ready", text))

    def test_saved_and_snippet(self):
        for entry in (SHORT, dict(SHORT, enabled=True, env={}), SAVED, dict(SAVED, eager=False),
                      dict(transport=dict(type="stdio", **SHORT))):
            for order in (["terppilot", "docs"], ["docs", "terppilot", "notes"], ["docs", "terppilot"]):
                servers = {name: entry if name == "terppilot" else OTHER for name in order}
                text = settings(servers)
                self.assertEqual(plan(text), ("ready", text))
                state, removed = plan(text, True)
                self.assertEqual(state, "ready")
                del servers["terppilot"]
                self.assertEqual(json.loads(removed), json.loads(settings(servers)))

    def test_round_trip_at_each_missing_level(self):
        for before in ('{"price": 1.234567890123456789, "next": "}" }',
                       '{"projectSettingsOverrides":{"other":{}}}',
                       '{"projectSettingsOverrides":{"project-a":{"other":{}}}}',
                       r'{"projectSettingsOverrides":{"project-\u0061":{"mcpServers":{"docs":{"command":"docs"}}}}}'):
            state, proposed = plan(before)
            self.assertEqual(state, "absent")
            self.assertEqual(plan(proposed, True), ("ready", before))

    def test_inherited(self):
        for entry in (SHORT, SAVED):
            inherited = {"terppilot": entry}
            self.unchanged("inherited", json.dumps({"mcpServers": inherited}))
            text = settings({"terppilot": SAVED}, mcpServers=inherited)
            state, removed = plan(text, True)
            self.assertEqual(state, "ready")
            self.assertEqual(json.loads(removed), {"mcpServers": inherited})
            self.unchanged("inherited", removed)

    def test_refuse_ambiguous_or_unowned_entries(self):
        for entry in (None, {}, OTHER, True, {"enabled": True}, dict(SHORT, enabled=False),
                      dict(SHORT, enabled=1), dict(SHORT, disabled=True), dict(SHORT, url="https://example.invalid"),
                      dict(SHORT, env={"PATH": "somewhere"}), dict(SHORT, args=ARGS + ["--extra"]),
                      dict(SAVED, enabled=False), dict(SAVED, eager=True), dict(SAVED, **SHORT),
                      dict(transport=dict(SAVED["transport"], env=[{"name": "x", "valueRedacted": True}])),
                      dict(transport=dict(SAVED["transport"], type="http"))):
            same_name = {"terppilot": entry}
            self.unchanged("conflict", settings(same_name))
            self.unchanged("conflict", json.dumps({"mcpServers": same_name}))
            self.unchanged("conflict", settings({"terppilot": SHORT}, mcpServers=same_name))
        self.unchanged("conflict", settings({"TerpPilot": SHORT}))
        self.unchanged("conflict", '{"disabledAgentMcpServers":["terppilot"]}')
        self.unchanged("conflict", '{"eagerMcpServers":["terppilot"]}')

    def test_invalid_input(self):
        for text in (" ", "{", "[]", "null", "42", '{"mcpServers":null}', '{"mcpServers":[]}',
                     '{"projectSettingsOverrides":{"project-a":[]}}', '{"projectSettingsOverrides":[]}',
                     '{"McpServers":{}}', '{"projectSettingsOverrides ": {}}', '{"eagerMcpServers":null}',
                     '{"projectSettingsOverrides":{"project-a ": {}}}', '{"other":{"x":1,"x":2}}',
                     r'{"mcpServers":{}, "\u006dcpServers":{}}', '{"n":NaN}', '{"n":Infinity}',
                     '{/*unsupported*/}', settings(None), '{"disabledAgentMcpServers":"terppilot"}'):
            self.unchanged("invalid", text)
        for project in ("", " ", " project-a", "a/b", ".", "__proto__", None):
            self.assertEqual(configure("{}", PYTHON, ARGS, project=project), ("invalid", "{}"))
        for command, args in (("python", ARGS), ("", ARGS), (r"\\remote\py\python.exe", ARGS),
                              (PYTHON, []), (PYTHON, ARGS + ["more"]), (PYTHON, ["x", "mcp"]),
                              (PYTHON, [r"T:\${OTHER}\terppilot.py", "mcp"])):
            self.assertEqual(configure("{}", command, args, project=PROJECT), ("invalid", "{}"))


if __name__ == "__main__":
    unittest.main()
