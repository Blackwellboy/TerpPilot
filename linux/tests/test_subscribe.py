"""Linux status subscriptions. In-memory transport only, no display or socket."""
import json
import socket
import struct
import threading
import time
from types import SimpleNamespace

import pytest

from terp import ipc
from terp.app import Assistant
from terp.run import Desk


class Wire:
    def __init__(self, payload=b'{"cmd":"subscribe"}\n'):
        self.request = payload
        self.rows, self.timeouts = [], []
        self.after = lambda: None
        self.ready = False
        self.closed = False
        self.reads = 0

    def settimeout(self, seconds):
        self.timeouts.append(seconds)

    def getsockopt(self, *_):
        return struct.pack("3i", 42, 1000, 10)

    def recv(self, size):
        self.reads += 1
        data, self.request = self.request, b""
        return data

    def sendall(self, data):
        assert data.endswith(b"\n") and data.count(b"\n") == 1
        self.rows.append(json.loads(data))
        self.after()

    def close(self):
        self.closed = True


@pytest.fixture
def rig(monkeypatch):
    import select
    monkeypatch.setattr(socket, "SO_PEERCRED", 17, raising=False)
    monkeypatch.setattr(ipc.os, "getuid", lambda: 1000, raising=False)
    def check(r, w, x, t):
        assert time.monotonic() < r[0].deadline, "subscription did not finish"
        return (r if r[0].ready else [], [], [])

    monkeypatch.setattr(select, "select", check)
    access = SimpleNamespace(hand=False)
    monkeypatch.setattr(ipc.Peer, "by_hand", lambda _peer: access.hand)
    parts = SimpleNamespace(settings={"agents": False}, services=None, voice=None,
                            told=lambda: {"desktop": "fixture"}, took={}, problems={})
    app = Assistant(parts)
    app.line, app.question = "private goal", "sensitive question"
    app._snap()
    desk = Desk(app)
    server = ipc.Server.__new__(ipc.Server)
    server.room, server.open = threading.BoundedSemaphore(1), True
    server.handle = desk.handle

    def serve(wire):
        assert server.room.acquire(False)
        wire.deadline = time.monotonic() + 3
        server._guest(wire)
        assert wire.closed and server.room.acquire(False)
        server.room.release()

    def publish(**values):
        vars(app).update(values)
        app._snap()

    return SimpleNamespace(app=app, desk=desk, server=server, publish=publish, serve=serve, access=access)


def test_first_status_then_short_failure_and_recovery(rig):
    expected = rig.desk.handle(dict(cmd="status"), ipc.Peer(), lambda _: True)
    w = Wire()
    finished = threading.Event()

    def during_first_write():
        if len(w.rows) == 1:
            def change():
                for i in range(80):
                    rig.publish(line="more private words", question=f"another question {i}")
                rig.publish(open=True, phase="listening")
                rig.publish(failed=True)
                rig.publish(failed=False)
                finished.set()
            worker = threading.Thread(target=change, daemon=True)
            worker.start()
            assert finished.wait(2), "a socket write held up Assistant.watch"
            worker.join(1)
        elif len(w.rows) == 4:
            w.ready = True

    w.after = during_first_write
    rig.serve(w)
    assert w.rows[0] == expected
    assert [r["state"]["failed"] for r in w.rows] == [False, False, True, False]
    assert all(r["event"] == "state" and r["state"]["open"] for r in w.rows[1:])
    assert "private" not in repr(w.rows)
    assert all(r["state"]["question"] == "" for r in w.rows)
    assert not rig.desk.seen and not rig.desk._feeds


def test_terminal_visibility_is_checked_again_before_delivery(rig):
    rig.access.hand = True
    w = Wire()

    def change():
        if len(w.rows) == 1:
            rig.publish(question="new question", failed=True)
            rig.access.hand = False
        else:
            w.ready = True

    w.after = change
    rig.serve(w)
    assert w.rows[0]["state"]["question"] == "sensitive question"
    assert w.rows[1]["state"]["question"] == "" and "new question" not in repr(w.rows)
    assert not rig.desk.seen


def test_agent_only_gets_minimal_state_and_revocation_sticks(rig):
    msg = b'{"cmd":"subscribe","agent":true}\n'
    denied = Wire(msg)
    rig.serve(denied)
    assert not denied.rows[0]["ok"] and "state" not in denied.rows[0]
    rig.app.settings["agents"] = True
    w = Wire(msg)

    def change():
        if len(w.rows) == 1:
            rig.publish(question="another", failed=True)
            rig.publish(phase="listening")
        else:
            rig.publish(phase="working")
            rig.app.settings["agents"] = False
            rig.desk.changed({"agents"})
            rig.app.settings["agents"] = True

    w.after = change
    rig.serve(w)
    assert [r["state"] for r in w.rows] == [dict(phase=p, busy=False) for p in ("asleep", "listening")]
    assert set(w.rows[0]) == {"ok", "state", "version"} and set(w.rows[1]) == {"event", "state"}
    assert not rig.desk._feeds


def test_idle_does_not_need_a_request_and_disconnect_reclaims_watch(rig, monkeypatch):
    import queue
    w = Wire()
    waits = []
    original = queue.Queue.get

    def idle(q, block=True, timeout=None):
        if not waits:
            waits.append(timeout)
            rig.publish(open=True)
            raise queue.Empty
        return original(q, block, timeout)

    monkeypatch.setattr(queue.Queue, "get", idle)
    w.after = lambda: setattr(w, "ready", len(w.rows) == 2)
    rig.serve(w)
    assert 0 < waits[0] <= 1 and w.reads == 1
    assert len(w.rows) == 2 and w.rows[1]["state"]["open"]
    assert w.timeouts[0] == 600 and 0 < w.timeouts[-1] < 5
    assert not rig.desk._feeds


@pytest.mark.parametrize("kind", ["timeout", "overflow", "shutdown", "disconnect"])
def test_termination_and_cleanup(rig, kind, monkeypatch):
    count = len(rig.app._watchers)
    w = Wire()

    def change():
        if kind == "timeout":
            raise TimeoutError()
        if kind == "overflow":
            for i in range(200):
                rig.publish(since=i)
        elif kind == "shutdown":
            rig.server.sock = SimpleNamespace(shutdown=lambda _: None, close=lambda: None)
            rig.server.at = SimpleNamespace(unlink=lambda **_: None)
            rig.server.lock = -1
            monkeypatch.setattr(ipc, "os", SimpleNamespace(close=lambda _: None))
            rig.server.close()
        else:
            w.ready = True

    w.after = change
    rig.serve(w)
    assert len(w.rows) == 1 and w.rows[0]["ok"]
    assert not rig.desk._feeds and len(rig.app._watchers) == count


def test_subscribed_connection_never_dispatches_another_command(rig):
    calls = []
    rig.app.stop = lambda: calls.append("stop")
    w = Wire(b'{"cmd":"subscribe"}\n{"cmd":"stop"}\n')
    w.after = lambda: setattr(w, "ready", True)
    rig.serve(w)
    assert not calls and len(w.rows) == 1 and w.rows[0]["ok"]
    ordinary = Wire(b'{"cmd":"ping"}\n{"cmd":"stop"}\n')
    rig.serve(ordinary)
    assert calls == ["stop"] and ordinary.rows == [{"ok": True}, {"ok": True}]


def test_changes_during_first_status_formatting_and_metadata(rig):
    w = Wire()
    told = rig.app.parts.told
    first = True

    def formatting():
        nonlocal first
        if first:
            first = False
            rig.publish(failed=True)
            rig.publish(failed=False)
        return told()

    rig.app.parts.told = formatting

    def after():
        if len(w.rows) == 3:
            rig.app.parts.took["voice"] = 1.25
        elif len(w.rows) == 4:
            w.ready = True

    w.after = after
    rig.serve(w)
    assert [r["state"]["failed"] for r in w.rows] == [False, True, False, False]
    assert w.rows[0]["took"] == {} and w.rows[-1]["took"] == {"voice": 1.25}


def test_visibility_can_change_during_formatting(rig):
    rig.access.hand = True
    w = Wire()
    rig.app.parts.told = lambda: setattr(rig.access, "hand", False) or {}
    w.after = lambda: setattr(w, "ready", True)
    rig.serve(w)
    assert w.rows[0]["state"]["question"] == ""


def test_stream_slots_leave_space_for_commands(rig, monkeypatch):
    monkeypatch.setattr(ipc, "GUESTS", 2)
    w = Wire()

    def nested():
        replies = []
        other = rig.desk.handle(dict(cmd="subscribe"), ipc.Peer(), lambda _: True)
        other.serve(lambda m: replies.append(m) or True, lambda: not replies)
        assert len(replies) == 1 and not replies[0]["ok"]
        assert rig.desk.handle(dict(cmd="ping"), ipc.Peer(), lambda _: True) == {"ok": True}
        w.ready = True

    w.after = nested
    rig.serve(w)
    assert not rig.desk._feeds


def test_normal_events_are_still_sent_before_a_reply(rig):
    def handle(message, peer, tell):
        assert tell({"event": "progress"})
        return {"ok": True}

    rig.server.handle = handle
    wire = Wire(b'{"cmd":"ordinary"}\n')
    rig.serve(wire)
    assert wire.rows == [{"event": "progress"}, {"ok": True}]


@pytest.mark.parametrize("stop", ["shutdown", "disconnect"])
@pytest.mark.parametrize("point", ["initial", "change", "full", "encoded", "refused"])
def test_no_subscription_write_after_cancellation(rig, monkeypatch, point, stop):
    w = Wire()
    handle = rig.server.handle

    def cancel():
        if stop == "shutdown":
            rig.server.open = False
        else:
            w.ready = True

    if point in ("initial", "change"):
        def formatting():
            if len(w.rows) == int(point == "change"):
                cancel()
            return {"desktop": "fixture"}

        rig.app.parts.told = formatting
        w.after = lambda: rig.publish(failed=True)
    elif point == "encoded":
        dump = json.dumps

        def formatting_json(*args, **kw):
            line = dump(*args, **kw)
            cancel()
            return line

        monkeypatch.setattr(ipc, "json", SimpleNamespace(loads=json.loads, dumps=formatting_json))
    else:
        if point == "full":
            monkeypatch.setattr(ipc, "GUESTS", 1)  # all slots reserved for commands
        else:
            w.request = b'{"cmd":"subscribe","agent":true}\n'

        def dispatch(*args):
            reply = handle(*args)
            cancel()
            return reply

        rig.server.handle = dispatch
    rig.serve(w)
    assert len(w.rows) == int(point == "change")
    assert not rig.desk._feeds


def test_refused_subscription_also_ends_input(rig):
    actions = []
    rig.app.stop = lambda: actions.append("stop")
    w = Wire(b'{"cmd":"subscribe","agent":true}\n{"cmd":"stop"}\n')
    rig.serve(w)
    assert not actions and len(w.rows) == 1 and not w.rows[0]["ok"]
