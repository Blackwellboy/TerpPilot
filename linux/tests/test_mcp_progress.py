"""An IPC reply can arrive before Thread.start returns."""
import io
import json
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import mcp  # noqa: E402


@pytest.mark.parametrize("token", [0, "watch", None])
def test_fast_reply(monkeypatch, token):
    sent = []

    class Line:
        def ask(self, m, heard, timeout):
            sent.append(m["text"])
            heard(dict(event="step", text="Opened Files"))
            heard(dict(event="hold", question="Private question"))
            return dict(outcome=dict(status="done", say="Done", steps=[]))

        def close(self):
            pass

    class Immediate(threading.Thread):
        def start(self):
            self.run()

    monkeypatch.setattr(mcp.ipc, "Line", Line)
    monkeypatch.setattr(mcp, "threading", SimpleNamespace(Thread=Immediate, Lock=threading.Lock, Event=threading.Event))
    out = io.StringIO()
    server = mcp.Server(out)
    server.call(17, "task", dict(goal="open Files"), dict(progressToken=token))
    *events, reply = map(json.loads, out.getvalue().splitlines())
    assert reply["id"] == 17 and not reply["result"]["isError"]
    expected = [] if token is None else ["Opened Files", "Waiting for the user's yes on their screen"]
    assert [e["params"]["message"] for e in events] == expected
    for n, event in enumerate(events, 1):
        assert event["method"] == "notifications/progress"
        assert event["params"]["progressToken"] == token and event["params"]["progress"] == n
    assert not server.calls and not server.jobs
    assert server.run(18, "check", dict(job=1), token)[1]
    assert sent == ["open Files"]


def test_wait_does_not_start_again(monkeypatch):
    starts = []

    class Delayed(threading.Thread):
        def start(self):
            starts.append(self)

    monkeypatch.setattr(mcp, "threading", SimpleNamespace(Thread=Delayed, Lock=threading.Lock, Event=threading.Event))
    monkeypatch.setattr(mcp.ipc, "Line", lambda: None)
    monkeypatch.setattr(mcp, "PATIENCE", 0)
    out = io.StringIO()
    server = mcp.Server(out)
    server.call(1, "task", dict(goal="open Files"), dict(progressToken="first"))
    job = server.jobs[1]
    assert job.on is None and not server.calls
    job.answer = dict(outcome=dict(status="done", say="Done", steps=[]))
    job.over.set()
    server.call(2, "check", dict(job=1), dict(progressToken="second"))
    first, second = map(json.loads, out.getvalue().splitlines())
    assert "still at it" in first["result"]["content"][0]["text"]
    assert "Done" in second["result"]["content"][0]["text"]
    assert len(starts) == 1 and not server.jobs and not server.calls


def test_worker_cannot_start(monkeypatch):
    closed = []

    class Unavailable(threading.Thread):
        def start(self):
            raise RuntimeError("cannot start")

    monkeypatch.setattr(mcp, "threading", SimpleNamespace(Thread=Unavailable, Lock=threading.Lock, Event=threading.Event))
    monkeypatch.setattr(mcp.ipc, "Line", lambda: SimpleNamespace(close=lambda: closed.append(True)))
    out = io.StringIO()
    server = mcp.Server(out)
    server.call(1, "task", dict(goal="open Files"), dict(progressToken="watch"))
    assert json.loads(out.getvalue())["result"]["isError"]
    assert not server.jobs and not server.calls and closed == [True]
