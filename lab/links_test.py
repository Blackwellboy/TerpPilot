"""Windows settings reviews, using disposable profiles and synthetic projects.

Only the discovery test starts a real bridge. It lists tools, never calls one.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import yaml

from here import ROOT, SCRATCH

sys.path.insert(0, ROOT)
from agent_connect.links import Links

PRIVATE = "not-a-real-credential-82086"
PILOT = str(Path(sys.executable)), [str(Path(ROOT) / "terppilot.py"), "mcp"]


class Reviews(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH))).resolve()
        home = self.root / "Test User"
        self.data, self.hermes, self.t3 = home / "data", home / ".hermes", home / ".t3"
        self.config, self.settings = self.hermes / "config.yaml", self.t3 / "userdata/settings.json"
        self.skill = self.hermes / "skills/terppilot/SKILL.md"
        self.rows = [dict(id=key, title=title, folder=str(home / title)) for key, title in (("a", "Maps"), ("b", "Shop"))]
        for folder in (self.data, self.hermes, self.settings.parent, *(Path(row["folder"]) for row in self.rows)):
            folder.mkdir(parents=True)
        self.enterContext(patch.dict(os.environ, HOME=str(home), USERPROFILE=str(home), HERMES_HOME=str(self.hermes),
                                     T3CODE_HOME=str(self.t3), TERPPILOT_DATA=str(self.data), TERPPILOT_SETUP=str(home / "setup.toml")))
        self.config.write_bytes(f"# keep me\r\napi_key: {PRIVATE}\r\n".encode())
        self.settings.write_bytes(json.dumps(dict(other=PRIVATE, projectSettingsOverrides={"b": dict(theme="blue")}), indent=2).encode())
        self.argv = (str(home / "hermes.exe"), "acp")
        self.runtime = str(self.t3), 3773, 1234, "0.1.18"
        self.hub = dict(hermes=SimpleNamespace(profile_key=lambda: (self.hermes, self.argv)),
                        t3=SimpleNamespace(runtime_key=lambda: self.runtime, projects=self.projects))
        self.enabled, self.hidden = True, set()
        self.private = lambda app, title="": app in self.hidden or title in self.hidden
        self.probe = Mock(return_value=True)
        self.manager = self.new_manager()
        self.app, self.project = "hermes", ""

    def new_manager(self):
        return Links(self.hub, self.data, self.private, launch=lambda: (PILOT[0], list(PILOT[1])),
                     probe=self.probe, active=lambda: self.enabled)

    def projects(self, *, fresh=False):
        if not fresh:
            raise AssertionError("Project choices must be checked against the current list.")
        return [dict(row) for row in self.rows]

    def files(self):
        return {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def request(self, do="inspect", **args):
        reply = self.manager.handle(dict(dict(do=do, app=self.app, project=self.project), **args))
        self.assertNotIn(PRIVATE, json.dumps(reply))
        if reply["state"] == "blocked":
            self.assertTrue(reply["why"])
        if not reply.get("action"):
            self.assertNotIn("token", reply)
        return reply

    def select(self, title="Maps"):
        self.app, self.project = "t3", ""
        choices = self.request()
        self.assertEqual(choices["state"], "projects")
        self.project = next(p["key"] for p in choices["projects"] if p["title"] == title)
        self.assertTrue(self.project)
        return choices["projects"]

    def review(self, action="link"):
        before = self.files()
        result = self.request()
        self.assertEqual(self.files(), before)
        self.assertEqual(result["state"], "review" if action == "link" else "linked", result)
        self.assertEqual(result["action"], action)
        self.assertTrue(result["token"])
        return result["token"]

    def apply(self, token, state="linked", **args):
        result = self.request("apply", token=token, **args)
        self.assertEqual(result["state"], state, result)
        return result

    def rejected(self, token, **args):
        before = self.files()
        self.apply(token, "blocked", **args)
        self.assertEqual(self.files(), before)

    def test_incomplete_update_explains_hermes_setup_and_keeps_t3_available(self):
        before = self.files()
        with patch.dict(sys.modules, {"agent_connect.hermes_tools": None}):
            response = self.request()
            self.assertEqual(response["state"], "blocked")
            self.assertIn("update.cmd", response["why"])
            self.select()
            self.review()
        self.assertEqual(self.files(), before)

    def test_removed_link_leaves_missing_or_empty_files_as_found(self):
        for host, config in (("hermes", self.config), ("t3", self.settings)):
            if host == "t3":
                self.select()
            for initial in (None, b""):
                with self.subTest(host=host, initial=initial):
                    if initial is None:
                        config.unlink(missing_ok=True)
                    else:
                        config.write_bytes(initial)
                    self.apply(self.review())
                    self.apply(self.review("unlink"), "removed")
                    self.assertEqual(config.read_bytes() if config.exists() else None, initial)

    def test_removed_link_keeps_existing_empty_sections_and_later_settings(self):
        self.select()
        for start in ("{}", '{"projectSettingsOverrides":{}}', '{"projectSettingsOverrides":{"a":{ }}}',
                      '{"projectSettingsOverrides":{"a":{"mcpServers":{  }}}}'):
            with self.subTest(start=start):
                self.settings.write_bytes(start.encode())
                self.apply(self.review())
                self.apply(self.review("unlink"), "removed")
                self.assertEqual(self.settings.read_bytes(), start.encode())
        self.settings.unlink()
        self.apply(self.review())
        now = json.loads(self.settings.read_bytes())
        self.settings.write_bytes(json.dumps(dict(now, theme="blue")).encode())
        self.apply(self.review("unlink"), "removed")
        self.assertEqual(json.loads(self.settings.read_bytes()), dict(theme="blue"))

    def test_custom_hermes_home_must_be_named_and_visible(self):
        self.hermes = self.root / "private-agent"
        self.hermes.mkdir()
        self.assertEqual(self.request()["scope"], "private-agent")
        self.assertEqual(self.request()["folder"], str(self.hermes))
        for hidden in (self.hermes.name, str(self.hermes)):
            token = self.review()
            self.hidden.add(hidden)
            self.rejected(token)
            reply = self.request()
            self.assertEqual(reply["state"], "blocked")
            self.assertNotIn(hidden, json.dumps(reply))
            self.hidden.clear()

    def test_rename_invalidates_review_but_preserves_disconnect(self):
        self.select()
        before = self.settings.read_bytes()
        self.apply(self.review())
        token = self.review("unlink")
        self.rows[0]["title"] = "Maps 2027"
        self.rejected(token)
        self.select("Maps 2027")
        self.manager = self.new_manager()
        self.apply(self.review("unlink"), "removed")
        self.assertEqual(self.settings.read_bytes(), before)

    def test_reformatted_yaml_is_discoverable_but_never_removed_by_guessing(self):
        self.apply(self.review())
        self.config.write_bytes(yaml.safe_dump(yaml.safe_load(self.config.read_bytes())).encode())
        before = self.files()
        reply = self.request()
        self.assertEqual(reply["state"], "linked")
        self.assertTrue(reply["manual"])
        self.assertFalse(reply.get("action"))
        self.assertEqual(self.request("test")["state"], "tested")
        self.assertEqual(self.files(), before)

    def test_edited_command_does_not_trap_an_owned_server(self):
        original = self.config.read_bytes()
        self.apply(self.review())
        self.skill.write_text(PRIVATE, encoding="utf-8")
        view = self.request()
        self.assertTrue(view["customSkill"])
        self.assertEqual(view["files"], [str(self.config)])
        self.assertEqual(view["parts"], ["server"])
        self.assertTrue(self.request("test")["customSkill"])
        token = self.review("unlink")
        self.skill.write_text(PRIVATE + " changed", encoding="utf-8")
        self.rejected(token)
        self.apply(self.review("unlink"), "removed")
        self.assertEqual(self.skill.read_text(encoding="utf-8"), PRIVATE + " changed")
        self.assertEqual(self.config.read_bytes(), original)
        self.assertFalse(list((self.data / "agent_links").glob("*.json")))

    def install_previous_skill(self):
        from agent_connect import links
        earlier = self.root / "previous.md"
        earlier.write_bytes(links._SKILL.read_bytes() + b"\n")
        with patch.object(links, "_SKILL", earlier):
            self.apply(self.review())
        self.manager = self.new_manager()
        return earlier.read_bytes()

    def test_bundle_update_and_server_repair_keep_the_installed_skill_removable(self):
        original = self.config.read_bytes()
        previous = self.install_previous_skill()
        self.assertTrue(self.request("test")["previousSkill"])
        view = self.request()
        self.assertEqual(view["parts"], ["server", "skill"])
        self.assertTrue(view["previousSkill"])
        self.config.write_bytes(original)
        self.rejected(view["token"])
        self.assertTrue(self.apply(self.review())["previousSkill"])
        self.assertEqual(self.skill.read_bytes(), previous)
        self.manager = self.new_manager()
        self.apply(self.review("unlink"), "removed")
        self.assertFalse(self.skill.exists())
        self.assertEqual(self.config.read_bytes(), original)
        self.apply(self.review())
        self.assertEqual(self.skill.read_bytes(), (Path(ROOT) / "agent_connect/skills/terppilot/SKILL.md").read_bytes())

    def test_bundle_update_never_claims_unverified_old_bytes(self):
        previous = self.install_previous_skill()
        token = self.review("unlink")
        receipt, = (self.data / "agent_links").glob("*.json")
        record = json.loads(receipt.read_bytes())
        del record["skillDigest"]
        receipt.write_bytes(json.dumps(record).encode())
        self.rejected(token)
        view = self.request()
        self.assertTrue(view["customSkill"])
        self.assertEqual(view["parts"], ["server"])
        self.apply(view["token"], "removed")
        self.assertEqual(self.skill.read_bytes(), previous)

    def test_edit_after_bundle_update_invalidates_disconnect(self):
        previous = self.install_previous_skill()
        token = self.review("unlink")
        edited = previous + b"My own instructions\n"
        self.skill.write_bytes(edited)
        self.rejected(token)
        view = self.request()
        self.assertTrue(view["customSkill"])
        self.assertEqual(view["parts"], ["server"])
        self.apply(view["token"], "removed")
        self.assertEqual(self.skill.read_bytes(), edited)

    def test_missing_hermes_component_can_be_removed_without_reconnecting(self):
        original = self.config.read_bytes()
        for missing in ("server", "skill"):
            with self.subTest(missing=missing):
                self.apply(self.review())
                if missing == "server":
                    self.config.write_bytes(original)
                else:
                    self.skill.unlink()
                review = self.request()
                self.assertEqual(review["parts"], [missing])
                self.assertTrue(review["partial"])
                remaining = self.request("cleanup")
                self.assertEqual(remaining["state"], "cleanup")
                self.assertEqual(remaining["parts"], ["skill" if missing == "server" else "server"])
                self.assertEqual(remaining["files"], [str(self.skill if missing == "server" else self.config)])
                self.rejected(review["token"])  # A repair review cannot authorize removing what is left.
                self.rejected(remaining["token"])
                token = self.request("cleanup")["token"]
                self.assertFalse(self.apply(token, "removed")["remaining"])
                self.rejected(token)
                self.assertEqual(self.config.read_bytes(), original)
                self.assertFalse(self.skill.exists())
                self.assertFalse(list((self.data / "agent_links").glob("*.json")))

    def test_cleanup_keeps_later_edits_and_custom_skills(self):
        self.assertEqual(self.request("cleanup")["state"], "blocked")
        original = self.config.read_bytes()
        self.apply(self.review())
        self.assertEqual(self.request("cleanup")["state"], "blocked")
        self.config.write_bytes(original)
        token = self.request("cleanup")["token"]
        self.skill.write_text(PRIVATE, encoding="utf-8")
        self.rejected(token)
        self.assertEqual(self.request("cleanup")["state"], "blocked")
        self.assertEqual(self.skill.read_text(encoding="utf-8"), PRIVATE)
        self.assertEqual(self.config.read_bytes(), original)

    def test_hermes_round_trip_and_replay(self):
        before = self.config.read_bytes()
        token = self.review()
        self.apply(token)
        entry = yaml.safe_load(self.config.read_bytes())["mcp_servers"]["terppilot"]
        self.assertEqual((entry["command"], entry["args"]), PILOT)
        self.assertEqual(self.skill.read_bytes(), (Path(ROOT) / "agent_connect/skills/terppilot/SKILL.md").read_bytes())
        self.rejected(token)
        self.manager = self.new_manager()
        remove = self.review("unlink")
        self.assertFalse(self.apply(remove, "removed")["remaining"])
        self.rejected(remove)
        self.assertEqual(self.config.read_bytes(), before)
        self.assertFalse(self.skill.exists())
        self.probe.assert_not_called()

    def test_another_panel_and_an_expired_review_cannot_apply(self):
        token = self.review()
        self.manager = self.new_manager()
        self.rejected(token)
        token = self.review()
        with patch("agent_connect.links.time.monotonic", return_value=float("inf")):
            self.rejected(token)

    def test_t3_picker_identifies_an_entry_without_claiming_access_or_ownership(self):
        def entries():
            return {p["title"]: p["entry"] for p in self.select()}

        self.assertEqual(entries(), {"Maps": "", "Shop": ""})
        self.apply(self.review())
        self.assertEqual(entries(), {"Maps": "project", "Shop": ""})
        settings = json.loads(self.settings.read_bytes())
        settings["mcpServers"] = {"terppilot": {"command": PRIVATE}}
        settings["projectSettingsOverrides"]["a"]["mcpServers"]["terppilot"]["enabled"] = False
        self.settings.write_bytes(json.dumps(settings).encode())
        before = self.files()
        self.assertEqual(entries(), {"Maps": "project", "Shop": "global"})
        self.hidden.add("Shop")
        self.assertEqual(entries(), {"Maps": "project"})
        self.assertEqual(self.request()["state"], "blocked")
        self.assertEqual(self.files(), before)
        self.probe.assert_not_called()

    def test_t3_changes_only_the_selected_project(self):
        before = self.settings.read_bytes()
        self.select()
        self.apply(self.review())
        current = json.loads(self.settings.read_bytes())
        project = current["projectSettingsOverrides"].pop("a")
        self.assertEqual(project, dict(mcpServers=dict(terppilot=dict(command=PILOT[0], args=PILOT[1]))))
        self.assertEqual(current, json.loads(before))
        self.assertFalse(any(p for row in self.rows for p in Path(row["folder"]).iterdir()))
        self.apply(self.review("unlink"), "removed")
        self.assertEqual(self.settings.read_bytes(), before)
        self.probe.assert_not_called()

    def test_t3_unlink_tells_when_a_global_server_remains(self):
        self.select()
        self.apply(self.review())
        config = json.loads(self.settings.read_bytes())
        config["mcpServers"] = config["projectSettingsOverrides"]["a"]["mcpServers"]
        self.settings.write_bytes(json.dumps(config).encode())
        self.assertTrue(self.apply(self.review("unlink"), "removed")["remaining"])
        del config["projectSettingsOverrides"]["a"]
        self.assertEqual(json.loads(self.settings.read_bytes()), config)
        inherited = self.request()
        self.assertEqual(inherited["state"], "linked")
        self.assertFalse(inherited.get("action"))

    def test_t3_later_preferences_survive_reviewed_disconnect(self):
        self.select()
        baseline = self.settings.read_bytes()
        for flag, state in (("disabledAgentMcpServers", "check_settings"), ("eagerMcpServers", "linked")):
            for scope in ("host", "project"):
                with self.subTest(flag=flag, scope=scope):
                    self.settings.write_bytes(baseline)
                    self.apply(self.review())
                    old = self.review("unlink")
                    settings = json.loads(self.settings.read_bytes())
                    project = settings["projectSettingsOverrides"]["a"]
                    (settings if scope == "host" else project)[flag] = ["notes", "terppilot"]
                    self.settings.write_bytes(json.dumps(settings).encode())
                    self.rejected(old)
                    if state == "check_settings":
                        self.assertEqual(self.request("test")["state"], "blocked")
                        self.probe.assert_not_called()
                    view = self.request()
                    self.assertEqual((view["state"], view["action"]), (state, "unlink"))
                    self.apply(view["token"], "removed")
                    if scope == "host":
                        del settings["projectSettingsOverrides"]["a"]
                    else:
                        del project["mcpServers"]
                    self.assertEqual(json.loads(self.settings.read_bytes()), settings)
                    blocked = self.request()
                    self.assertEqual(blocked["state"], "blocked")
                    self.assertIn("Settings → Tools", blocked["why"])

    def test_t3_user_disabled_entry_is_not_an_automatic_removal(self):
        self.select()
        self.apply(self.review())
        token = self.review("unlink")
        settings = json.loads(self.settings.read_bytes())
        settings["projectSettingsOverrides"]["a"]["mcpServers"]["terppilot"]["enabled"] = False
        self.settings.write_bytes(json.dumps(settings).encode())
        self.rejected(token)
        view = self.request()
        self.assertEqual(view["state"], "disabled")
        self.assertTrue(view["manual"])
        self.assertFalse(view["action"])
        self.assertEqual(self.request("test")["state"], "blocked")
        self.probe.assert_not_called()
        self.assertEqual(json.loads(self.settings.read_bytes()), settings)

    def test_profile_installation_and_switch_are_rechecked(self):
        token = self.review()
        self.argv = (str(self.root / "another-hermes.exe"), "acp")
        self.rejected(token)
        token = self.review()
        self.hermes = self.root / "profiles" / "work"
        self.hermes.mkdir(parents=True)
        (self.hermes / "config.yaml").write_bytes(self.config.read_bytes())
        self.rejected(token)
        token = self.review()
        self.enabled = False
        self.rejected(token)
        self.probe.assert_not_called()

    def test_privacy_before_and_after_review(self):
        self.hidden.add("hermes")
        self.assertEqual(self.request()["state"], "blocked")
        self.hidden.clear()
        token = self.review()
        self.hidden.add("hermes")
        self.rejected(token)
        self.hidden.add("Shop")
        self.assertEqual([p["title"] for p in self.select()], ["Maps"])
        token = self.review()
        self.hidden.add("Maps")
        self.rejected(token)

    def test_project_selection_cannot_move(self):
        choices = self.select()
        sibling = next(p["key"] for p in choices if p["title"] == "Shop")
        self.rejected(self.review(), project=sibling)
        self.select()
        token = self.review()
        self.rows[0]["folder"] = self.rows[1]["folder"]
        self.rejected(token)
        self.select()
        token = self.review()
        self.rows.pop(0)
        self.rejected(token)
        self.select("Shop")
        token = self.review()
        self.runtime = str(self.t3), 3773, 5678, "0.1.18"
        self.rejected(token)

    def test_even_whitespace_changes_invalidate_review(self):
        token = self.review()
        self.config.write_bytes(self.config.read_bytes() + b"\r\n")
        self.rejected(token)
        self.select()
        token = self.review()
        self.settings.write_bytes(self.settings.read_bytes() + b" ")
        self.rejected(token)

    def test_custom_servers_never_run(self):
        self.config.write_text(f"mcp_servers:\n  terppilot:\n    command: {PRIVATE}\n", encoding="utf-8")
        self.settings.write_text(json.dumps(dict(mcpServers=dict(terppilot=dict(command=PRIVATE)))), encoding="utf-8")
        before = self.files()
        for app in ("hermes", "t3"):
            if app == "t3":
                self.select()
            self.assertEqual(self.request()["state"], "blocked")
            self.assertEqual(self.request("test")["state"], "blocked")
        self.probe.assert_not_called()
        self.assertEqual(self.files(), before)

    def test_custom_skill_stays_intact(self):
        token = self.review()
        self.skill.parent.mkdir(parents=True)
        self.skill.write_text(PRIVATE, encoding="utf-8")
        self.rejected(token)
        self.assertEqual(self.request()["state"], "blocked")
        self.assertEqual(self.skill.read_text("utf-8"), PRIVATE)

    def test_matching_manual_server_is_never_ours_to_remove(self):
        from agent_connect.hermes_tools import configure
        state, text = configure("model: test\n", *PILOT)
        self.assertEqual(state, "absent")
        self.config.write_bytes(text.encode())
        self.apply(self.review())
        self.assertTrue(self.skill.exists())
        self.assertTrue(self.apply(self.review("unlink"), "removed")["remaining"])
        self.assertEqual(self.config.read_bytes(), text.encode())
        self.assertFalse(self.skill.exists())

    def test_matching_manual_skill_stays_in_place(self):
        self.skill.parent.mkdir(parents=True)
        original = (Path(ROOT) / "agent_connect/skills/terppilot/SKILL.md").read_bytes()
        self.skill.write_bytes(original)
        self.apply(self.review())
        self.apply(self.review("unlink"), "removed")
        self.assertEqual(self.skill.read_bytes(), original)

    def test_t3_ownership_does_not_transfer_to_another_project(self):
        self.select()
        self.apply(self.review())
        config = json.loads(self.settings.read_bytes())
        overrides = config["projectSettingsOverrides"]
        overrides["b"]["mcpServers"] = overrides["a"]["mcpServers"]
        self.settings.write_bytes(json.dumps(config).encode())
        self.select("Shop")
        result = self.request()
        self.assertEqual(result["state"], "linked")
        self.assertFalse(result.get("action"))
        self.rejected("forged")

    def test_misplaced_receipt_cannot_claim_a_manual_server(self):
        self.select()
        self.apply(self.review())
        receipts = self.data / "agent_links"
        maps, = receipts.glob("*.json")
        self.select("Shop")
        self.apply(self.review())
        shop, = set(receipts.glob("*.json")) - {maps}
        matching = self.settings.read_bytes()
        self.apply(self.review("unlink"), "removed")
        self.assertFalse(shop.exists())
        # Shop's user has now installed a matching server by hand. A stale
        # copy of the Maps receipt in this slot cannot authorize removal.
        self.settings.write_bytes(matching)
        shop.write_bytes(maps.read_bytes())
        view = self.request()
        self.assertIn(view["state"], ("blocked", "linked"))
        self.assertFalse(view.get("action"), "another project's receipt offered to remove this server")

    def test_unlinked_or_private_apps_never_get_a_probe(self):
        self.assertEqual(self.request("test")["state"], "blocked")
        self.apply(self.review())
        self.hidden.add("hermes")
        self.assertEqual(self.request("test")["state"], "blocked")
        self.select()
        self.assertEqual(self.request("test")["state"], "blocked")
        self.apply(self.review())
        self.enabled = False
        self.assertEqual(self.request("test")["state"], "blocked")
        self.probe.assert_not_called()

    def test_discovery_result_does_not_follow_a_switched_installation(self):
        self.apply(self.review())
        def switch(*args):
            self.argv = ("other-installation", "acp")
            return True
        self.probe.side_effect = switch
        self.assertEqual(self.request("test")["state"], "blocked")
        self.probe.assert_called_once_with(*PILOT)

    def test_only_local_launcher_is_probed(self):
        self.apply(self.review())
        before = self.files()
        result = self.request("test", command=PRIVATE, args=[PRIVATE])
        if result["state"] == "blocked":
            self.probe.assert_not_called()
            result = self.request("test")
        self.assertEqual(result["state"], "tested")
        self.probe.assert_called_once_with(*PILOT)
        self.probe.side_effect = RuntimeError(PRIVATE)
        self.assertEqual(self.request("test")["state"], "blocked")
        self.assertEqual(self.files(), before)

    def test_bridge_uses_the_reviewed_instance_even_with_a_filtered_environment(self):
        import terppilot
        self.manager = Links(self.hub, self.data, self.private)
        for host in ("hermes", "t3"):
            if host == "t3":
                self.select()
            with patch.dict(os.environ, TERPPILOT_PORT="48321"):
                review = self.request()
                self.assertEqual(review["args"][1:], ["mcp", "--instance", str(self.data), "48321"])
                self.apply(review["token"])
            # No connection is made. Capture the target exactly where main() hands off to MCP.
            with patch.dict(os.environ, TERPPILOT_PORT="1234", TERPPILOT_DATA=str(self.root)), \
                    patch.object(terppilot, "DATA", self.root), patch.object(terppilot, "_instance_port", None), \
                    patch.object(sys, "argv", review["args"]), \
                    patch.object(terppilot, "mcp", side_effect=lambda: (terppilot.DATA, terppilot.port())):
                self.assertEqual(terppilot.main(), (self.data, 48321))
                (self.data / "port").write_text("48615", encoding="utf-8")
                self.assertEqual(terppilot.main(), (self.data, 48615))
                (self.data / "port").unlink()

    def test_discovery_over_real_stdio(self):
        self.manager = Links(self.hub, self.data, self.private, active=lambda: True)
        self.apply(self.review())
        result = self.request("test")
        self.assertEqual(result["state"], "tested", result)
        self.assertCountEqual(result["tools"], ("look", "act", "check", "task", "stop"))
        self.assertFalse((self.data / "agents.key").exists())


if __name__ == "__main__":
    unittest.main()
