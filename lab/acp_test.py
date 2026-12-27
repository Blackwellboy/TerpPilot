"""Hermes ACP over real Windows pipes. The only program started is this test."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

PRIVATE = "private-prompt-and-log"
SESSION = {"sessionId": "ours"}


def helper(mode):
    def receive():
        obj = json.loads(sys.stdin.buffer.readline().decode("utf-8"))
        assert obj["jsonrpc"] == "2.0"
        return obj

    def send(**fields):
        line = json.dumps(dict(jsonrpc="2.0", **fields), ensure_ascii=False)
        sys.stdout.buffer.write(line.encode("utf-8") + b"\n")
        sys.stdout.buffer.flush()

    def update(session, text):
        send(method="session/update", params={"sessionId": session, "update": {
            "sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": text}}})

    first = receive()
    assert first["method"] == "initialize" and first["params"]["protocolVersion"] == 1
    assert first["params"]["clientCapabilities"] == {}
    assert os.environ["TEST_ENV"] == "passed"
    child = None
    if mode == "tree":
        child = subprocess.Popen([sys.executable, "-B", "-I", "-S", "-c", "import time; time.sleep(15)"],
                                 creationflags=subprocess.CREATE_NO_WINDOW)
    send(id=first["id"], result={
        "protocolVersion": 2 if mode == "old" else 1,
        "agentInfo": {"name": "other" if mode == "other" else "hermes-agent", "version": "test"},
        "agentCapabilities": {"loadSession": mode != "no-load",
                              "sessionCapabilities": {} if mode == "no-list" else {"list": {}}},
    })
    if mode == "blocked":
        time.sleep(15)  # never drain stdin
        return
    denied = False
    while True:
        req = receive()
        if mode == "early-stop":
            if req["method"] == "session/new":
                sent = Path(req["params"]["cwd"]) / "prompt-sent"
                send(id=req["id"], result=SESSION)
            elif req["method"] == "session/prompt":
                sent.touch()
                send(id=req["id"], result={"stopReason": "end_turn"})
            else:
                assert req == dict(jsonrpc="2.0", method="session/cancel", params=SESSION)
            continue
        number, method = req["id"], req["method"]
        if method == "session/list":
            send(id=number, result={"denialReceived": denied})
        elif method == "session/load":
            send(id=number - 1, result={"wrong": True})
            send(id=str(number), result={"wrong": True})
            update("another", "stale")
            update("ours", "你好")
            update("ours", " 😀")
            send(id=number, result={"session": req["params"]["sessionId"]})
            update("ours", "after terminal")
        elif method == "session/prompt":
            update("ours", "running")
            assert receive() == dict(jsonrpc="2.0", method="session/cancel", params=SESSION)
            send(id=number, result={"stopReason": "cancelled"})
        elif method in ("permission", "denied-hang"):
            for tool in ("fs/read_text_file", "fs/write_text_file", "terminal/create", "other"):
                send(id="no", method=tool, params=SESSION)
                error = receive()
                assert error["id"] == "no" and error["error"]["code"] == -32601
            send(id=number, method="session/request_permission", params=SESSION)
            denied = receive() == dict(jsonrpc="2.0", id=number, result={"outcome": {"outcome": "cancelled"}})
            if method == "denied-hang":
                time.sleep(15)
            send(id=number, result={"stopReason": "end_turn"})
        elif method == "error":
            print(PRIVATE * 50000, file=sys.stderr, flush=True)
            send(id=number, error={"code": -1, "message": PRIVATE, "data": req["params"]})
        elif method == "malformed":
            send(id=number, result=[PRIVATE])
        elif method == "large":
            send(id=number, result={"x": "a" * 2200000})
        elif method == "exit":
            return
        elif method == "hang":
            update("ours", str(child.pid))
            time.sleep(15)
        elif method == "late":
            time.sleep(2)
            send(id=number, result={"stale": True})
        else:
            raise AssertionError(method)


if __name__ == "__main__" and sys.argv[1:2] == ["--helper"]:
    helper(sys.argv[2])
    sys.exit()

from here import ROOT, SCRATCH  # noqa: E402
sys.path.insert(0, ROOT)
import psutil  # noqa: E402
from agent_connect.acp import ACP  # noqa: E402
from agent_connect.core import ConnectError  # noqa: E402


class Transport(unittest.TestCase):
    def start(self, mode="ok"):
        argv = [sys.executable, "-B", "-I", "-S", str(Path(__file__).resolve()), "--helper", mode]
        env = {"TEST_ENV": "passed", "SystemRoot": os.environ["SystemRoot"]}
        wire = ACP(argv, SCRATCH, env=env)
        self.addCleanup(wire.close)
        return wire

    def test_initialize(self):
        for invalid in ("old", "other", "no-list", "no-load"):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ConnectError, "ACP v1"):
                self.start(invalid)
        self.assertEqual(self.start().info["agentInfo"]["version"], "test")

    def test_updates_and_errors(self):
        wire = self.start()
        updates = []
        result = wire.rpc("session/load", SESSION, update=updates.append)
        self.assertEqual(result, {"session": "ours"})
        with self.assertRaises(ConnectError) as error:
            wire.rpc("error", {"prompt": PRIVATE})
        self.assertNotIn(PRIVATE, str(error.exception))
        self.assertEqual([p["update"]["content"]["text"] for p in updates], ["你好", " 😀"])
        with self.assertRaisesRegex(ConnectError, "permission"):
            wire.rpc("permission", SESSION)
        self.assertEqual(wire.rpc("session/list", {}), {"denialReceived": True})

    def test_stop_that_gets_to_the_pipe_first_prevents_the_prompt(self):
        from agent_connect.adapters.hermes import HermesAdapter

        work = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH))).resolve()
        ready, cancelled, done = threading.Event(), threading.Event(), threading.Event()
        wire = self.start("early-stop")
        rpc, notify = wire.rpc, wire.notify

        def paused(method, *args, **kwargs):
            if method != "session/prompt":
                return rpc(method, *args, **kwargs)
            ready.set()  # The adapter has checked the turn. No bytes have been queued.
            self.assertTrue(cancelled.wait(5))
            try:
                return rpc(method, *args, **kwargs)
            finally:
                done.set()

        def stop(method, params):
            notify(method, params)
            cancelled.set()
            self.assertTrue(done.wait(5))  # No timeout or fallback kill to mask a late send.

        wire.rpc, wire.notify = paused, stop
        app = HermesAdapter(home=work, argv=["test"], factory=lambda *a, **k: wire)
        self.addCleanup(app.close)
        chat = app.new("Update the fixture", cwd=work, wait=False)
        self.assertTrue(ready.wait(5))
        self.assertTrue(app.cancel(chat))
        self.assertFalse((work / "prompt-sent").exists())

    def test_cancel_during_prompt(self):
        wire, ready, results = self.start(), threading.Event(), []

        def run():
            results.append(wire.rpc("session/prompt", SESSION, timeout=5, update=lambda p: ready.set()))

        caller = threading.Thread(target=run)
        caller.start()
        self.assertTrue(ready.wait(3))
        with self.assertRaisesRegex(ConnectError, "busy"):
            wire.rpc("session/list", {})
        wire.notify("session/cancel", SESSION)
        caller.join(3)
        self.assertEqual(results, [{"stopReason": "cancelled"}])

    def test_denial_without_acknowledgment(self):
        wire = self.start()
        with self.assertRaisesRegex(ConnectError, "permission"):
            wire.rpc("denied-hang", SESSION, timeout=5)
        self.assertFalse(wire.alive())

    def test_invalid_requests_do_not_reach_the_child(self):
        wire = self.start()
        for params, timeout in ((SESSION, 0), (SESSION, float("inf")), ({"text": "x" * 2200000}, 1)):
            with self.assertRaises(ConnectError):
                wire.rpc("exit", params, timeout=timeout)
        self.assertEqual(wire.rpc("session/list", {}), {"denialReceived": False})

    def test_bad_input_and_eof(self):
        for method in ("large", "malformed", "exit"):
            with self.subTest(method=method):
                wire = self.start()
                with self.assertRaises(ConnectError) as error:
                    wire.rpc(method, SESSION, timeout=3)
                self.assertNotIn(PRIVATE, str(error.exception))
                self.assertFalse(wire.alive())

    def test_deadlines_include_blocked_pipe(self):
        for mode in ("ok", "blocked"):
            with self.subTest(mode=mode):
                wire = self.start(mode)
                start = time.monotonic()
                with self.assertRaisesRegex(ConnectError, "timed out"):
                    wire.rpc("late", {"prompt": "x" * 500000}, timeout=.2)
                self.assertLess(time.monotonic() - start, 1.8)
                self.assertFalse(wire.alive())
                with self.assertRaises(ConnectError):
                    wire.rpc("session/list", {})

    def test_close_wakes_caller_and_only_kills_its_tree(self):
        other, wire, ready = self.start(), self.start("tree"), threading.Event()
        children, errors = [], []

        def on_update(params):
            children.append(psutil.Process(int(params["update"]["content"]["text"])))
            ready.set()

        def run():
            try:
                wire.rpc("hang", SESSION, timeout=8, update=on_update)
            except ConnectError as error:
                errors.append(str(error))

        caller = threading.Thread(target=run)
        caller.start()
        self.assertTrue(ready.wait(3))
        self.assertTrue(children[0].is_running())
        wire.close()
        wire.close()
        caller.join(2)
        self.assertFalse(caller.is_alive())
        self.assertEqual(len(errors), 1)
        children[0].wait(timeout=2)
        self.assertFalse(children[0].is_running())
        self.assertTrue(other.alive())
        self.assertEqual(other.rpc("session/list", {}), {"denialReceived": False})


if __name__ == "__main__":
    unittest.main()
