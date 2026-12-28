"""Cancellation can arrive while an already received IPC frame is being decoded."""
import io
import json
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import ipc, mcp  # noqa: E402


@pytest.mark.parametrize("cancel", ["request", "stop", "other"])
def test_buffered_reply_after_cancel(monkeypatch, tmp_path, cancel):
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path))
    buffered, deliver = threading.Event(), threading.Event()
    read = ipc.lines
    workers = []

    class Memory:
        def settimeout(self, seconds): pass
        def shutdown(self, how): pass
        def close(self): pass

        def sendall(self, data):
            self.name = json.loads(data)["text"]
            items = [dict(event="hold"), dict(ok=True, outcome=dict(status="done", say=self.name, steps=[]))]
            self.data = b"".join(json.dumps(item).encode() + b"\n" for item in items)

        def recv(self, size):
            data, self.data = self.data, b""
            return data

    def frames(stream, *args):
        workers.append(threading.current_thread())
        for frame in read(stream, *args):
            if stream.name == "first":
                buffered.set()
                assert deliver.wait(5)
            yield frame

    monkeypatch.setattr(ipc.Line, "__post_init__", lambda self: setattr(self, "sock", Memory()))
    monkeypatch.setattr(ipc, "lines", frames)
    output = io.StringIO()
    s = mcp.Server(output)
    first = threading.Thread(target=s.call, args=(1, "task", {"goal": "first"}, {"progressToken": "old"}))
    first.start()
    try:
        assert buffered.wait(3)
        if cancel == "stop":
            s.call(3, "stop", {}, {})
        else:
            s.take(dict(method="notifications/cancelled", params=dict(requestId=1 if cancel == "request" else 99)))
        s.call(2, "task", {"goal": "second"}, {"progressToken": "new"})
    finally:
        deliver.set()
        first.join(5)
        for worker in workers:
            worker.join(5)
    assert len(workers) == 2 and not any(w.is_alive() for w in workers)
    assert not first.is_alive() and not s.jobs and not s.calls
    messages = [json.loads(line) for line in output.getvalue().splitlines()]
    replies = {m["id"]: m["result"] for m in messages if "id" in m}
    assert len(replies) == sum("id" in m for m in messages) == (3 if cancel == "stop" else 2)
    assert not replies[2]["isError"] and "second" in str(replies[2]) and "first" not in str(replies[2])
    if cancel == "stop":
        assert "Stopped" in str(replies[3]) and "second" not in str(replies[3])
    tokens = [m["params"]["progressToken"] for m in messages if m.get("method") == "notifications/progress"]
    if cancel == "other":
        assert tokens == ["new", "old"] and not replies[1]["isError"] and "first" in str(replies[1])
    else:
        assert (tokens, replies[1]["isError"]) == (["new"], True)
        assert "Stopped" in str(replies[1]) and "first" not in str(replies[1]) and "second" not in str(replies[1])
