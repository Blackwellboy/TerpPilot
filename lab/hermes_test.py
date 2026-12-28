"""Only a synthetic ACP peer, a private scratch working folder and the real adapter."""
from here import ROOT, SCRATCH
import sys
import tempfile
import threading
import unittest
from functools import partial
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, ROOT)
from agent_connect.adapters.hermes import HermesAdapter  # noqa: E402
from agent_connect.core import ConnectError, frame_text  # noqa: E402

PROMPT = "confidential question 72159"
THOUGHT = "internal thought 61904"
REPLY = "private answer "
FOREIGN = "other-app-session"


class FakeACP:
    """Each instance can bind only one chat. Block on events, never on a clock."""
    def __init__(self, test, argv, cwd, *, env=None):
        test.assertEqual(argv, ["fake"])
        test.assertEqual(Path(env["HERMES_HOME"]), test.home)
        test.assertNotEqual(Path(cwd), test.work)
        self.test = test
        self.mode = test.mode
        self.closed, self.release, self.started = (threading.Event() for _ in range(3))
        self.calls, self.notifications = [], []
        self.session = None
        test.wires.append(self)

    def rpc(self, method, params, timeout=20, *, update=None, cancelled=None):
        if cancelled is not None and cancelled():
            raise ConnectError("Stopped before sending to Hermes.")
        t = self.test
        self.calls.append(method)
        if method in ("session/new", "session/load"):
            t.assertEqual(Path(params["cwd"]), t.work)
            t.assertEqual(params["mcpServers"], [])
            t.assertIsNone(self.session)
            if self.mode == "forget-new":
                t.app.forget(0)
            if self.mode == "forget-load":
                t.app.forget(20)
            if method == "session/new":
                self.session = f"session-{len(t.wires)}"
                return {"sessionId": self.session}
            self.session = params["sessionId"]
            if self.mode == "missing":
                return {}
            if self.mode == "unknown":
                return None
            if self.mode == "substitute":
                return {"sessionId": FOREIGN}
            if self.mode == "cancel-load":
                t.stop.set()
            if update:
                update(self.chunk("old replay"))
                if self.mode in ("replay", "wrong-origin"):
                    prompt = frame_text(PROMPT, "TerpPilot", "on behalf")
                    update(self.chunk(prompt[:6], "user_message_chunk"))
                    update(self.chunk(prompt[6:], "user_message_chunk"))
                    update(self.chunk(THOUGHT, "agent_thought_chunk"))
                    update(dict(self.chunk("not mine"), sessionId=FOREIGN))
                    update(self.chunk(REPLY))
                    update(self.chunk("1"))
                    update(self.chunk("unframed", "user_message_chunk"))
                    update(self.chunk("answer"))
            acp_id = FOREIGN if self.mode == "wrong-origin" else self.session
            return {"_meta": {"hermes": {"sessionProvenance": {"acpSessionId": acp_id}}}}
        t.assertEqual(method, "session/prompt")
        t.assertEqual(params["sessionId"], self.session)
        t.prompts.append(params["prompt"])
        number = len(t.prompts)
        self.deliver = update
        if self.mode == "lost":
            raise ConnectError("connection lost")
        update(self.chunk(THOUGHT, "agent_thought_chunk"))
        if self.mode == "quiet":
            self.started.set()
            t.assertTrue(self.release.wait(8))
        if self.mode == "promise":
            update(self.chunk("I'm on it."))
            return {"stopReason": "end_turn"}
        update(dict(self.chunk("foreign"), sessionId=FOREIGN))
        update(self.chunk(REPLY))
        self.started.set()
        if self.mode == "slow":
            t.assertTrue(self.release.wait(4))
        update(self.chunk(str(number)))
        return {"stopReason": "max_tokens" if self.mode == "partial" else "end_turn"}

    def chunk(self, text, kind="agent_message_chunk"):
        return {"sessionId": self.session, "update": {"sessionUpdate": kind, "content": {"type": "text", "text": text}}}

    def notify(self, method, params):
        self.notifications.append((method, params))
        self.release.set()  # A late success after cancellation must still count as cancelled.

    def alive(self):
        return not self.closed.is_set()

    def close(self):
        self.closed.set()
        self.release.set()


class Workspace(unittest.TestCase):
    def test_preview_folder_cannot_be_rebound_while_starting_or_loading(self):
        from agent_connect.adapters import hermes
        root = Path(__file__).resolve().parent
        approved, other = root / "fixture-one", root / "fixture-two"
        for existing in (False, True):
            for when in ("unchanged", "approval", "connect", "rpc"):
                with self.subTest(existing=existing, when=when):
                    calls, moved = [], set()

                    def resolve(folder):
                        return other if folder in moved else folder

                    class Peer:
                        def __init__(self, *args, **kwargs):
                            if when == "connect":
                                moved.add(approved)

                        def rpc(self, method, params, **kwargs):
                            calls.append((method, params.get("cwd")))
                            if when == "rpc":
                                moved.add(approved)
                            return dict(sessionId="one", stopReason="end_turn")

                        def close(self):
                            pass

                    app = HermesAdapter(home=approved.parent, argv=["fake"], factory=Peer)
                    profile = app.profile_key()
                    if existing:
                        chat = hermes._Chat("one", "Fixture", str(approved), "bound", 1)
                        app._chats[chat.id] = chat
                        send = partial(app.send, chat.row(), PROMPT)
                    else:
                        send = partial(app.new, PROMPT, cwd=approved, expected_profile=profile)
                    if when == "approval":
                        moved.add(approved)
                    with patch.object(Path, "resolve", resolve), patch.object(Path, "is_dir", return_value=True):
                        if when == "unchanged":
                            send()
                        else:
                            with self.assertRaisesRegex(ConnectError, "working folder changed"):
                                send()
                    start = "session/load" if existing else "session/new"
                    expected = [(start, str(approved))] if when in ("unchanged", "rpc") else []
                    if when == "unchanged":
                        expected.append(("session/prompt", None))
                    self.assertEqual(calls, expected)
                    self.assertEqual(len(app.list()), int(existing or when == "unchanged"))


class Sessions(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH))).resolve()
        self.work, self.home, self.data = root / "work", root / "home", root / "data"
        for path in (self.work, self.home, self.data):
            path.mkdir()
        self.mode, self.wires, self.prompts, self.stop = "ok", [], [], threading.Event()
        self.app = self.adapter()

    def adapter(self, home=None, data=None):
        app = HermesAdapter(home=home or self.home, data=data or self.data, argv=["fake"], factory=partial(FakeACP, self))
        self.addCleanup(app.close)
        return app

    def test_official_hermes_entry_points_never_run_a_project_or_path_namesake(self):
        from agent_connect.adapters import hermes
        scripts = self.home / "hermes" / "hermes-agent" / "venv" / "Scripts"
        scripts.mkdir(parents=True)
        path = self.home / "bin"
        path.mkdir()
        (path / "hermes.exe").touch()
        (path / "hermes-acp.cmd").touch()
        with patch.dict(hermes.os.environ, {"LOCALAPPDATA": str(self.home)}), patch.object(
                hermes.Path, "home", return_value=self.home), patch.object(hermes.os, "get_exec_path", return_value=[str(path)]):
            self.assertIsNone(hermes.launcher())
            (path / "hermes-acp.exe").touch()
            self.assertEqual(hermes.launcher(), [str(path / "hermes-acp.exe")])
            with patch.object(hermes.Path, "cwd", return_value=path):
                self.assertIsNone(hermes.launcher())
            (scripts / "hermes.exe").touch()
            self.assertEqual(hermes.launcher(), [str(scripts / "hermes.exe"), "acp"])
            (scripts / "hermes-acp.exe").touch()
            self.assertEqual(hermes.launcher(), [str(scripts / "hermes-acp.exe")])

    def test_exact_receipts_and_fresh_pipes(self):
        app = self.app
        self.assertEqual(app.list(), [])
        self.assertFalse(self.wires)
        row = app.new(PROMPT, cwd=self.work, sender="TerpPilot", note="on behalf", wait=True)
        first, mark = row["receipt"], app.marker(row)
        self.assertEqual(app.landed(row, first), "landed")
        other = app.send(row, PROMPT, wait=True)
        self.assertNotEqual(first["id"], other["id"])
        self.assertNotEqual(mark, app.marker(row))
        self.assertEqual(self.prompts, [[dict(type="text", text=frame_text(PROMPT, "TerpPilot", "on behalf"))],
                                        [dict(type="text", text=PROMPT)]])
        self.assertEqual([w.calls for w in self.wires], [["session/new", "session/prompt"], ["session/load", "session/prompt"]])
        self.assertTrue(all(w.session == row["id"] and not w.alive() for w in self.wires))
        self.wires[0].deliver(self.wires[0].chunk("late"))
        for index, receipt in enumerate((first, other), 1):
            self.assertEqual(app.answer(row, receipt), dict(seen=True, done=True, text=REPLY + str(index)))
        with self.assertRaises(ConnectError):
            app.answer(row, dict(first, id="another-receipt"))
        self.assertEqual([m["text"] for m in app.read(row, full=True)], [PROMPT, REPLY + "1", PROMPT, REPLY + "2"])
        self.assertTrue(app.read(row, last=1).clipped)

    def test_in_flight_then_cancel(self):
        self.mode = "slow"
        app = self.app
        row = app.new(PROMPT, cwd=self.work, wait=False)
        wire = self.wires[0]
        self.assertTrue(wire.started.wait(2))
        self.assertTrue(app.busy(row))
        self.assertFalse(app.answer(row, row["receipt"])["done"])
        with self.assertRaises(ConnectError):
            app.send(row, PROMPT, wait=False)
        self.assertTrue(app.cancel(row))
        self.assertEqual(wire.notifications, [("session/cancel", {"sessionId": row["id"]})])
        self.assertFalse(app.busy(row))
        self.assertFalse(wire.alive())
        with self.assertRaises(ConnectError):
            app.answer(row, row["receipt"])
        self.assertEqual(len(self.prompts), 1)

    def test_failed_cancel_closes_the_wire_without_claiming_success(self):
        self.mode = "slow"
        row = self.app.new(PROMPT, cwd=self.work, wait=False)
        wire = self.wires[0]
        self.assertTrue(wire.started.wait(2))
        with patch.object(wire, "notify", side_effect=ConnectError("lost")):
            with self.assertRaisesRegex(ConnectError, "lost contact"):
                self.app.cancel(row)
        self.assertFalse(wire.alive())
        self.assertFalse(wire.notifications)

    def test_unknown_changed_or_stopped_while_loading(self):
        row = self.app.new(PROMPT, cwd=self.work, wait=True)
        for field in ("id", "app", "title", "extra", "_binding"):
            with self.subTest(field=field), self.assertRaises(ConnectError):
                self.app.send(dict(row, **{field: FOREIGN}), PROMPT)
        self.assertEqual(len(self.wires), 1)
        for self.mode in ("unknown", "missing", "substitute", "wrong-origin", "cancel-load"):
            with self.subTest(mode=self.mode), self.assertRaises(ConnectError):
                self.app.send(row, PROMPT, cancelled=self.stop.is_set)
            self.assertEqual(self.wires[-1].calls, ["session/load"])
            self.assertFalse(self.wires[-1].alive())
        self.assertEqual(len(self.prompts), 1)

    def test_old_cancel_does_not_stop_the_next_turn(self):
        self.mode = "slow"
        old = self.app.new(PROMPT, cwd=self.work, wait=False)
        self.assertTrue(self.wires[0].started.wait(2))
        self.assertTrue(self.app.cancel(old))
        receipt = self.app.send(self.app.list()[0], PROMPT, wait=False)
        current = self.wires[-1]
        self.assertTrue(current.started.wait(2))
        with self.assertRaises(ConnectError):
            self.app.cancel(old)
        self.assertEqual(current.notifications, [])
        row = self.app.list()[0]
        self.assertEqual(row["_live_turn"], receipt["id"])
        self.assertTrue(self.app.busy(row))
        self.assertTrue(self.app.cancel(row))
        self.assertEqual(current.notifications, [("session/cancel", {"sessionId": row["id"]})])

    def test_partial_or_lost_is_never_success_or_retried(self):
        for self.mode in ("partial", "lost"):
            row = self.app.new(PROMPT, cwd=self.work, wait=True)
            for check in (self.app.answer, self.app.landed):
                with self.assertRaises(ConnectError):
                    check(row, row["receipt"])
            self.assertFalse(any(m["role"] == "agent" for m in self.app.read(row)))
        self.assertEqual(len(self.prompts), 2)
        self.assertTrue(self.app.list(limit=1).partial)

    def test_restart_remembers_identity_only(self):
        row = self.app.new(PROMPT, cwd=self.work, wait=True)
        self.app.close()
        disk = b"".join(path.read_bytes() for path in self.data.rglob("*") if path.is_file())
        self.assertIn(row["id"].encode(), disk)
        for secret in (PROMPT, THOUGHT, REPLY, row["receipt"]["id"]):
            self.assertNotIn(secret.encode(), disk)
        self.assertEqual(self.adapter(data=str(self.data / "other")).list(), [])
        with self.assertRaises(ConnectError):
            self.adapter(home=self.home / "different").list()
        app = self.adapter()
        saved, = app.list()
        self.assertEqual(saved["id"], row["id"])
        self.assertEqual(app.read(saved), [])
        with self.assertRaises(ConnectError):
            app.answer(saved, row["receipt"])
        self.assertEqual(len(self.wires), 1)
        receipt = app.send(saved, PROMPT, wait=True)
        self.assertEqual(self.wires[-1].session, row["id"])
        self.assertEqual(app.answer(saved, receipt)["text"], REPLY + "2")
        app.forget(0)
        self.assertEqual(self.adapter().list(), [])
        with self.assertRaises(ConnectError):
            app.send(saved, PROMPT)
        self.assertEqual(len(self.prompts), 2)

    def test_restore_verifies_identity_before_exposing_multichunk_history(self):
        self.app.new(PROMPT, cwd=self.work, sender="TerpPilot", note="on behalf", wait=True)
        self.app.close()
        app = self.adapter()
        row, = app.list()
        self.assertTrue(app.read(row).clipped)
        self.assertEqual(len(self.wires), 1)
        self.mode = "wrong-origin"
        with self.assertRaises(ConnectError):
            app.restore(row)
        self.assertFalse(app.read(row))
        self.mode = "replay"
        app.restore(row)
        app.restore(row)
        self.assertEqual(app.read(row, full=True), [
            dict(role="inbox", text=PROMPT, sender="TerpPilot"), dict(role="agent", text=REPLY + "1"),
            dict(role="user", text="unframed"), dict(role="agent", text="answer")])
        self.assertTrue(app.read(row).clipped)
        self.assertEqual([wire.calls for wire in self.wires[1:]], [["session/load"], ["session/load"]])
        self.assertTrue(all(wire.closed.is_set() for wire in self.wires))
        self.assertEqual(len(self.prompts), 1)

    def test_forget_before_first_chat_does_not_bind_a_profile(self):
        self.app.forget(0)
        self.app.close()
        app = self.adapter()
        row = app.new(PROMPT, cwd=self.work, wait=True)
        self.assertEqual(app.landed(row, row["receipt"]), "landed")

    def test_stop_after_saving_before_dispatch(self):
        from agent_connect import link_files
        save = link_files.commit

        def stop_after_write(changes):
            save(changes)
            self.stop.set()

        with patch.object(link_files, "commit", stop_after_write), self.assertRaises(ConnectError):
            self.app.new(PROMPT, cwd=self.work, cancelled=self.stop.is_set)
        self.assertEqual(self.wires[0].calls, ["session/new"])
        self.assertFalse(self.wires[0].alive())
        self.assertEqual(self.app.list(), [])
        self.assertEqual(self.adapter().list(), [])

    def test_forget_during_session_new_prevents_a_late_prompt(self):
        self.mode = "forget-new"
        with self.assertRaises(ConnectError):
            self.app.new(PROMPT, cwd=self.work)
        self.assertEqual(self.wires[0].calls, ["session/new"])
        self.assertFalse(self.wires[0].alive())
        self.assertFalse(self.adapter().list())

    def test_forget_during_session_load_keeps_the_old_chat_without_sending(self):
        with patch("time.time", return_value=10):
            old = self.app.new(PROMPT, cwd=self.work)
        self.mode = "forget-load"
        with self.assertRaises(ConnectError):
            self.app.send(old, PROMPT)
        self.assertEqual(self.wires[-1].calls, ["session/load"])
        self.assertFalse(self.wires[-1].alive())
        self.assertEqual([r["id"] for r in self.adapter().list()], [old["id"]])

    def test_an_invalid_empty_list_is_not_silently_discarded(self):
        path = self.data / "hermes_chats.json"
        path.write_bytes(b'{"chats":{}}')
        with self.assertRaises(ConnectError):
            self.adapter().forget(1)
        self.assertEqual(path.read_bytes(), b'{"chats":{}}')

    def test_no_date_matches_still_checks_for_another_writer(self):
        with patch("time.time", return_value=10):
            self.app.new(PROMPT, cwd=self.work, wait=True)
        path = self.data / "hermes_chats.json"
        path.write_bytes(b'{"chats":[]}')
        with self.assertRaises(ConnectError):
            self.app.forget(20)
        self.assertEqual(path.read_bytes(), b'{"chats":[]}')

    def test_a_concurrent_edit_during_forget_is_reported_and_kept(self):
        self.app.new(PROMPT, cwd=self.work, wait=True)
        path = self.data / "hermes_chats.json"
        path.write_bytes(b'{"chats":[]}')
        with self.assertRaises(ConnectError):
            self.app.forget(1)
        self.assertEqual(path.read_bytes(), b'{"chats":[]}')
        self.assertFalse(self.app.list())

    def test_a_failed_removal_can_be_retried(self):
        from agent_connect import link_files
        self.app.new(PROMPT, cwd=self.work, wait=True)
        path = self.data / "hermes_chats.json"
        with patch.object(link_files, "commit", side_effect=link_files.FileError("held")), self.assertRaises(ConnectError):
            self.app.forget(1)
        self.assertTrue(path.is_file())
        self.app.forget(1)
        self.assertFalse(path.exists())

    def test_forget_recent_cancels_only_the_removed_turn(self):
        with patch("time.time", return_value=10):
            old = self.app.new(PROMPT, cwd=self.work, wait=True)
        self.mode = "slow"
        recent = self.app.new(PROMPT, cwd=self.work, wait=False)
        self.assertTrue(self.wires[-1].started.wait(2))
        self.app.forget(recent["receipt"]["at"])
        self.assertFalse(self.wires[-1].alive())
        self.assertEqual([c["id"] for c in self.adapter().list()], [old["id"]])
        self.assertTrue(self.app.answer(old, old["receipt"])["done"])
        with self.assertRaises(ConnectError):
            self.app.send(recent, PROMPT)

    def test_close_stops_active_turn(self):
        self.mode = "slow"
        row = self.app.new(PROMPT, cwd=self.work, wait=False)
        wire = self.wires[0]
        self.assertTrue(wire.started.wait(2))
        self.app.close()
        self.assertFalse(wire.alive())
        with self.assertRaises(ConnectError):
            self.app.send(row, PROMPT)
        self.assertEqual(len(self.prompts), 1)

    def test_restart_forgets_a_recent_follow_up_on_an_older_chat(self):
        with patch("time.time", return_value=10):
            old = self.app.new(PROMPT, cwd=self.work, wait=True)
        receipt = self.app.send(old, PROMPT, wait=True)
        self.assertTrue(self.app.answer(old, receipt)["done"])
        self.app.close()
        app = self.adapter()
        app.forget(20)
        self.assertEqual(app.list(), [])
        self.assertEqual(self.adapter().list(), [])


if __name__ == "__main__":
    unittest.main()
