"""The Windows Codex planner against a fake CLI inventory and an in-memory app-server."""
import json
import os
import queue
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
import brain, chatgpt, line, pilot
import injection_test as rig


class Wire:
    """Only the driver of the test can publish an item. No provider or user settings."""
    def __init__(self, event=None, status=None, account="chatgpt"):
        self.stdin = self.stdout = self
        self.incoming, self.sent, self.killed = queue.Queue(), [], False
        self.event, self.status, self.account = event, status, account

    def send(self, **payload):
        self.incoming.put(json.dumps(payload).encode() + b"\n")

    def write(self, raw):
        msg = json.loads(raw)
        self.sent.append(msg)
        method, params = msg.get("method"), msg.get("params", {})
        if "id" not in msg or not method:
            return
        result = {}
        if method == "account/read":
            result = dict(account=dict(type=self.account))
        if method == "thread/start":
            result = dict(thread=dict(id=f"thread-{msg['id']}"))
        if method == "mcpServerStatus/list":
            result = self.status(params) if self.status else dict(data=[])
        if method == "hooks/list":
            result = dict(data=[])
        if method == "turn/start":
            tid = params["threadId"]
            if self.event:
                event, kind = self.event
                if event == "turn/completed":
                    self.send(method=event, params=dict(threadId=tid, turn=dict(items=[dict(type=kind)])))
                else:
                    self.send(method=event, params=dict(threadId=tid, item=dict(type=kind)))
                return  # no reply to the pending turn/start
            self.send(id=msg["id"], result=dict(turn=dict(id="answer")))
            self.send(method="item/completed", params=dict(threadId=tid, turnId="answer",
                                                          item=dict(type="agentMessage", text="Four.", phase="final_answer")))
            self.send(method="turn/completed", params=dict(threadId=tid, turn=dict(id="answer", status="completed")))
            return
        self.send(id=msg["id"], result=result)

    def flush(self): pass
    def readline(self): return self.incoming.get(timeout=6)
    def poll(self): return 0 if self.killed else None
    def kill(self):
        if not self.killed:
            self.killed = True
            self.incoming.put(b"")
    close = kill

    def calls(self, method):
        return [m["params"] for m in self.sent if m.get("method") == method]


class Planner(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(chatgpt.accounts, "program", return_value="fake-codex"))
        self.enterContext(patch.object(chatgpt.parts, "way_out", return_value={}))
        self.enterContext(patch.object(chatgpt, "hooked", return_value=False))
        self.enterContext(patch.dict(os.environ, {name: "test" for name in chatgpt.KEYS}))
        self.cli = self.enterContext(patch.object(subprocess, "run", return_value=self.output([])))
        self.launch = self.enterContext(patch.object(subprocess, "Popen", return_value=Wire()))

    @staticmethod
    def output(data):
        return subprocess.CompletedProcess([], 0, json.dumps(data).encode())

    def make(self, wire):
        self.launch.return_value = wire
        self.addCleanup(wire.kill)
        return brain.CodexBrain("test", "Answer the question.")

    def test_inherited_entries_are_disabled_before_the_question(self):
        servers = [dict(name=name, enabled=True, transport=dict(type=kind))
                   for name, kind in [("project-files", "stdio"), ("via_plugin", "streamable_http")]]
        self.cli.side_effect = [self.output(servers), self.output([dict(s, enabled=False) for s in servers])]
        w = Wire(status=lambda _: dict(data=[dict(name="project-files", tools={}, resources=[], resourceTemplates=[])]))
        b = self.make(w)
        self.assertEqual(b.ask("Two plus two?")["final"], "Four.")
        self.assertEqual(self.cli.call_count, 2)
        launch, options = self.launch.call_args
        for call in [*self.cli.call_args_list, self.launch.call_args]:
            self.assertEqual(call.kwargs["cwd"], options["cwd"])
            self.assertFalse(set(call.kwargs["env"]) & set(chatgpt.KEYS))
        for argv in (self.cli.call_args.args[0], launch[0]):
            for flag in ("mcp_servers.project-files.enabled=false", "mcp_servers.via_plugin.enabled=false",
                         "features.apps=false", "features.plugins=false"):
                self.assertIn(flag, argv)
            self.assertTrue(any(f.startswith("mcp_servers.project-files.command=") for f in argv))
            self.assertFalse(any(f.startswith("mcp_servers.via_plugin.command=") for f in argv))
        self.assertIn('web_search="disabled"', launch[0])
        self.assertEqual(w.calls("mcpServerStatus/list"), [dict(threadId=w.calls("turn/start")[0]["threadId"])] * 2)
        self.assertEqual(w.calls("thread/start")[0]["sandbox"], "read-only")

    def test_unverified_inventory_never_starts_a_server(self):
        server = dict(name="local", transport=dict(type="stdio"), enabled=True)
        for answers in ([self.output([server])] * 2, [self.output([dict(server, name="bad.name")])],
                        [self.output({"private": "sensitive"})], [subprocess.TimeoutExpired("fake", 1)]):
            self.cli.side_effect = answers
            with self.assertRaises(line.NoReplay) as stopped:
                self.make(Wire())
            self.assertNotIn("sensitive", str(stopped.exception))
            self.launch.assert_not_called()

    def test_a_second_page_a_malformed_reply_or_a_known_server_with_tools_blocks_input(self):
        for page in ({}, dict(data=[dict(name="unexpected", tools={})]), dict(data=[], nextCursor="loop"),
                     dict(data=[dict(name="known", tools={"private": {}})]), dict(data=[dict(name="known", tools={}, resources=[{}])])):
            w = Wire(status=lambda p: page if "cursor" in p else dict(data=[], nextCursor="loop"))
            with patch.object(chatgpt, "planner_overrides", return_value=([], {"known"})), self.assertRaises(line.NoReplay):
                self.make(w)
            self.assertTrue(w.killed)
            self.assertFalse(w.calls("turn/start"))
            self.assertEqual(len(w.calls("mcpServerStatus/list")), 2)

    def test_bad_account_ends_before_thread_start(self):
        w = Wire(account="apiKey")
        with self.assertRaisesRegex(RuntimeError, "billed"):
            self.make(w)
        self.assertFalse(w.calls("thread/start"))
        self.assertTrue(w.killed)

    def test_a_new_server_after_the_first_answer_stops_the_next_question(self):
        w = Wire()
        b = self.make(w)
        self.assertEqual(b.ask("Two plus two?")["final"], "Four.")
        w.status = lambda _: dict(data=[dict(name="new", tools={"open": {}})])
        with self.assertRaises(line.NoReplay):
            b.ask("The second question")
        self.assertTrue(w.killed)
        self.assertEqual(len(w.calls("turn/start")), 1)

    def test_new_side_cannot_receive_history_until_verified(self):
        w = Wire()
        b = self.make(w)
        b.several = b.sides[0].busy = True
        b.past.append(brain.item("user", "private"))
        w.status = lambda _: dict(data=[dict(name="late", tools={"click": {}})])
        with self.assertRaises(line.NoReplay):
            b.tidy()
        self.assertTrue(w.killed)
        self.assertFalse(w.calls("thread/inject_items"))
        self.assertEqual(len({p["threadId"] for p in w.calls("mcpServerStatus/list")}), 2)

    def test_tool_before_turn_reply_never_reconnects_or_claims_an_untouched_job(self):
        for event in (("item/started", "mcpToolCall"), ("item/completed", "mcpToolCall"),
                      ("turn/completed", "mcpToolCall"), ("item/started", "commandExecution")):
            w = Wire(event)
            with patch.object(line, "reaches", return_value=False):
                b = line.guard(self.make(w), ("ChatGPT", "unused.invalid", 443))
                page = rig.Page(dict(label="Adjust"))
                p = pilot.TerpPilot(rig.Driver(page), b, lambda *a: False)
                p.mend = Mock(return_value=b)
                result = p.run("What is two plus two?", page, pilot.LOCAL_TURNS)
            self.assertEqual(result["status"], "error", result)
            self.assertIsInstance(result["broke"], line.NoReplay)
            self.assertFalse(brain.lost(b, result["broke"]))
            self.assertNotIn("mcpToolCall", result["say"])
            self.assertIn("without retrying", result["say"])
            self.assertFalse(result["untouched"])
            self.assertFalse(page.did)
            self.assertEqual(len(w.calls("turn/start")), 1)
            p.mend.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
