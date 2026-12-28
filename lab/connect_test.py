"""The way to other agents (src/agent_connect), with made-up chats and a made-up helper. No app, no model, no window.

    python lab/connect_test.py
"""
import json, os, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from agent_connect.adapters import claude, codex
from agent_connect.core import ConnectError, receipt_for

HOME, bad = Path(tempfile.mkdtemp(prefix="terppilot-connect-")), []
os.environ["CLAUDE_CONFIG_DIR"] = str(HOME)                 # never his own


def check(what, ok, more=""):
    print(("  ok    " if ok else "  WRONG ") + what + ("" if ok or more == "" else f"   {more}"), flush=True); ok or bad.append(what)


def claude_desktop():
    """A desktop host can outlive its CLI session, including in the five-second record cache."""
    ad = claude.ClaudeAdapter()
    reg = dict(_pid=7, _regfile="fake", sessionId="new", hostSessionId="host", status="idle", cwd=r"C:\work\Atlas")
    record = dict(sessionId="host", cliSessionId="new", cwd=reg["cwd"], title="Parser review",
                  postTurnSummary=dict(needs_action=True))
    ad._entries = lambda: claude.ThreadList([reg], 1)
    ad._records = lambda: {"host": record}
    row, = ad.list()
    check("verified desktop title and waiting summary stay together",
          row["title"] == "Parser review" and row["state"] == claude.NEEDS_YOU and row["_stop_source"] == ("host", True))
    row = ad._conv(reg, dict(cliSessionId="new", title="Older desktop"))
    check("a matching CLI session still identifies an older desktop record without a folder",
          row["title"] == "Older desktop" and row["_stop_source"] == ("host", True))
    for change in (dict(cliSessionId="old", cwd=r"C:\work\Billing"), dict(cliSessionId="old"),
                   dict(cliSessionId=None), dict(cwd=r"D:\folder\elsewhere\Atlas"), dict(sessionId="other-host")):
        ad._records = lambda change=change: {"host": dict(record, title="Private billing", **change)}
        row, = ad.list()
        check(f"unverified desktop details cannot name a live chat or create a wait: {change}",
              row["title"] == "Atlas" and row["state"] == claude.IDLE and not row["_stop_source"])
    row = ad._conv(dict(reg, name="Live parser", status="waiting"), dict(record, cliSessionId="old"))
    check("a stale desktop name cannot replace a current registry name or authorize a stop",
          row["title"] == "Live parser" and row["state"] == claude.NEEDS_YOU and not row["_stop_source"])
    row = ad._conv(dict(reg, name="Live parser"))
    check("a current registry name with a stable session id is verified", row["_stop_source"] == ("host", False))
    row = ad._conv(dict(reg, sessionId=None), dict(record, cliSessionId="7"))
    check("a fallback PID resembling a session id proves no desktop title or request",
          row["title"] == "Atlas" and row["state"] == claude.IDLE and not row["_stop_source"])


def chat():
    """What Claude Code writes down of a session, line by line, the way JavaScript writes JSON."""
    file, reg = HOME / "projects/C--work/s1.jsonl", HOME / "sessions/7.json"; file.parent.mkdir(parents=True); reg.parent.mkdir()
    reg.write_text(json.dumps(dict(sessionId="s1", cwd="C:\\work", status="idle")), "utf-8"); conv = dict(app="claude", id="s1", _pid=7, _regfile=str(reg)); ad = claude.ClaudeAdapter()
    def put(role, text, **more):
        with open(file, "a", encoding="utf-8", newline="\n") as f: f.write(json.dumps(dict(type=role, timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), message=dict(content=[dict(type="text", text=text)]), **more), ensure_ascii=False) + "\n")
    put("user", "hello"); put("assistant", "hi")
    for c in "\u2028\u2029\x85":                            # from a web page or a PDF; JSON may hold them as they are
        r = receipt_for(f"what is the price{ord(c)}"); put("user", r["text"]); put("assistant", f"Ten dollars.{c}Two for eighteen."); a = ad.answer(conv, r)
        check(f"an answer with the line break U+{ord(c):04X} in it is found", a["done"] and "Two for eighteen" in a["text"], a)
    r = receipt_for("test it all", id="m1", size=file.stat().st_size); mine = dict(origin=dict(kind="peer", msg_id="m1", body=r["text"])); put("user", r["text"], **mine)
    check("the message is there", ad.landed(conv, r) == "landed")
    for _ in range(4): put("user", "", toolUseResult="x" * 500_000)          # pictures and long outputs of its tools
    put("assistant", "All 212 passed."); a = ad.answer(conv, r)
    check("an answer after two megabytes of work is found", a["done"] and a["text"] == "All 212 passed.", a)


def recent():
    """Closed chats, as many as there are after months, and the app keeps them in no order."""
    ad, now = claude.ClaudeAdapter(), time.time()
    records = {i: dict(cliSessionId=str(i), lastActivityAt=int((now - 1000 + i) * 1000)) for i in range(1000)}
    ad._entries, ad._records = lambda: claude.ThreadList([], 0), lambda: records
    got = ad.list(limit=80); check("the latest closed chats are in the list, among a thousand", [r["id"] for r in got[:2]] == ["999", "998"] and got.partial, [r["id"] for r in got[:2]])
    records[999]["lastActivityAt"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))
    check("also with a date instead of milliseconds", ad.list(limit=80)[0]["id"] == "999")
    records.clear()
    records.update({
        "new": dict(cliSessionId="latest", lastActivityAt=str(int(now * 1000)), postTurnSummary="none"),
        "old": dict(cliSessionId="older", lastActivityAt=now - 120),
        "bad": dict(cliSessionId="invalid", lastActivityAt="0001-01-01T00:00:00"),
        "huge": dict(cliSessionId="overflow", lastActivityAt=10**500),
        "inf": dict(cliSessionId="infinite", lastActivityAt=float("inf")),
        "broken": dict(cliSessionId=["malformed"], lastActivityAt=now),
        "expired": dict(cliSessionId="expired", lastActivityAt=now - 15 * 86400),
        "live": dict(cliSessionId="open", lastActivityAt=now),
    })
    ad._entries = lambda: claude.ThreadList([dict(sessionId="open", hostSessionId="live", _pid=12, _regfile="", cwd="", status="idle")], 1)
    got = ad.list(limit=3)
    check("one bad record cannot hide the newest eligible chats", [r["id"] for r in got] == ["open", "latest", "older"] and not got.partial)
    check("closed records stay read-only", all(not r["_pid"] and r["status"] == "closed" for r in got[1:]))


HELPER = r'''
import json, os, sys
n = int(open(sys.argv[1]).read() or 0) if os.path.exists(sys.argv[1]) else 0
open(sys.argv[1], "w").write(str(n + 1)); ready = False
for line in sys.stdin:
    m = json.loads(line)
    if m["method"] == "initialized": ready = True
    elif m["method"] == "initialize":
        if n: print(json.dumps(dict(id=m["id"], result={})), flush=True)
        else: print(json.dumps(dict(id=m["id"], error=dict(message="busy with an update"))), flush=True)
    else: print(json.dumps(dict(id=m["id"], result=dict(data=[])) if ready else dict(id=m["id"], error=dict(message="Not initialized"))), flush=True)
'''


def helper():
    """Codex's helper that did not get ready the first time, as on a busy PC."""
    (HOME / "helper.py").write_text(HELPER, "utf-8"); ad, said = codex.CodexAdapter([sys.executable, str(HOME / "helper.py"), str(HOME / "count")]), []
    for _ in range(3):
        try: said.append(ad.list())
        except ConnectError as e: said.append(str(e))
    ad.close(); check("the first try fails, the next one starts it anew", said == ["codex: initialize failed", [], []], said)


def codex_replies():
    """Use the actual response queue. No executable, transcript, or account."""
    from io import BytesIO
    from types import SimpleNamespace
    import json
    from agent_connect.hub import Hub
    from unittest.mock import patch
    with patch.object(codex, "_default_exe", return_value=None):
        server = codex.AppServer(["fixture"])
    ad = codex.CodexAdapter()
    ad._server = lambda: server
    replies, calls = {}, []
    def respond(message):
        method = message["method"]
        calls.append(method)
        server._waiting[message["id"]].put(replies[method])
        if method == "turn/start":
            stream = b"\n".join(json.dumps(dict(method="turn/completed", params=dict(threadId="fresh", turn=t))).encode()
                                for t in events)
            server._reader(SimpleNamespace(stdout=BytesIO(stream)), {})
    server._send = respond
    hub = Hub(dict(codex=ad))
    try:
        secret = "PRIVATE_SENTINEL"
        for err, denied in ((dict(code=401, message=secret), True),
                            (dict(data=dict(httpStatusCode=403), message=secret), True),
                            (dict(message="401 authentication required: " + secret), True),
                            (dict(message="permission denied: " + secret), True),
                            (dict(message="busy with an update: " + secret), False),
                            (dict(message="thread 403 failed: " + secret), False),
                            (dict(message="Codex's helper closed"), False)):
            replies["thread/list"] = dict(error=err)
            result = hub.list()[0]
            check("a refusal stays distinct from a helper failure without returning private details",
                  not result["ok"] and secret not in result["why"] and ("permission denied" in result["why"]) == denied)
        replies["thread/list"] = dict(result=dict(data=[dict(id="a", updatedAt=time.time(), status=dict(type="notLoaded"))]))
        replies["thread/turns/list"] = dict(error=dict(code=403, message=secret))
        replies["thread/read"] = dict(result=dict(thread=dict(status=dict(type="active"))))
        calls.clear()
        result = hub.list()[0]
        check("a denied summary cannot become a working thread through a second read",
              not result["ok"] and "permission denied" in result["why"] and secret not in result["why"]
              and calls == ["thread/list", "thread/turns/list"])
        replies.update({"thread/start": dict(result=dict(thread=dict(id="fresh"))), "thread/name/set": {},
                        "turn/start": dict(result=dict(turn=dict(id="ours", status="inProgress"))), "thread/unsubscribe": {}})
        for raw, status, state in (("interrupted", "interrupted", "idle"), ("failed", "failed", "idle"),
                                   (None, "failed", "idle"), (secret, "failed", "idle"), ("completed", "completed", "done")):
            calls.clear()
            events = [dict(id="ours", status=raw)]
            conv = ad.new("Check the draft", cwd="fixture")
            check(f"a {status} turn ends without replaying it", conv["status"] == status and conv["state"] == state
                  and calls == ["thread/start", "thread/name/set", "turn/start", "thread/unsubscribe"])
        other = dict(id="other", status="completed")
        events = [dict(id="ours", status="interrupted", error=dict(message=secret)), other]
        conv = ad.new("Check the draft", cwd="fixture")
        check("a later completion on the same thread cannot overwrite an interruption",
              conv["status"] == "interrupted" and conv["state"] == "idle" and secret not in str(conv))
        events = []
        with patch.object(server, "alive", return_value=True), patch.object(server.ended, "wait", return_value=False), \
                patch.object(ad, "_last_turn", side_effect=[other, dict(id="ours", status="failed", error=dict(message=secret))]):
            conv = ad.new("Check the draft", cwd="fixture")
            check("polling for a missed event requires the matching turn too",
                  conv["status"] == "failed" and conv["state"] == "idle" and secret not in str(conv))
        replies["turn/start"] = {}
        events = [other]
        calls.clear()
        try:
            ad.new("Check the draft", cwd="fixture")
        except ConnectError as e:
            check("an unidentifiable start fails without replay", "no turn id" in str(e)
                  and calls.count("turn/start") == 1 and calls[-1] == "thread/unsubscribe")
        else:
            check("a missing turn ID cannot count as a completion", False)
    finally:
        hub.close()


def codex_new_cancellation():
    """Exercise the real request queue and last write before a new turn reaches Codex."""
    from threading import Event
    from unittest.mock import MagicMock, patch
    with patch.object(codex, "_default_exe", return_value=None):
        server = codex.AppServer(["fixture"])
    ad, text = codex.CodexAdapter(), "Check the draft"
    ad._server = lambda: server
    ad._wait_turn = lambda *a, **k: "completed"
    def wire(at):
        calls, stopped = [], Event()

        def acquired():
            if at == "queue" or at == "write" and calls == ["thread/start", "thread/name/set"]:
                stopped.set()

        def write(raw):
            message = json.loads(raw)
            method = message["method"]
            calls.append(method)
            if method == at:
                stopped.set()
            if method in ("turn/start", "thread/queue/add"):
                target = "fresh" if method == "turn/start" else "existing"
                check(f"the prompt goes to the {target} Codex thread", message["params"]["threadId"] == target
                      and message["params"]["input"][0]["text"] == text)
            result = {"thread/start": dict(thread=dict(id="fresh")), "turn/start": dict(turn=dict(id="turn"))}
            server._waiting[message["id"]].put(dict(result=result.get(method, {})))

        server._write, server._p = MagicMock(), MagicMock()
        server._write.__enter__.side_effect = acquired
        server._p.stdin.write.side_effect = write
        return calls, stopped

    for at in ("thread/start", "thread/name/set", "write", None):
        calls, stopped = wire(at)
        try:
            conv = ad.new(text, cwd="fixture", cancelled=stopped.is_set)
        except ConnectError as e:
            before = ["thread/start"] if at == "thread/start" else ["thread/start", "thread/name/set"]
            check(f"Stop at Codex {at} releases the empty thread without sending",
                  stopped.is_set() and "stopped" in str(e).lower() and calls == before + ["thread/unsubscribe"]
                  and not server._waiting, calls)
        else:
            check("an uninterrupted Codex prompt starts once and returns its receipt",
                  at is None and conv["id"] == "fresh" and conv["receipt"]["text"] == text
                  and calls == ["thread/start", "thread/name/set", "turn/start", "thread/unsubscribe"] and not server._waiting, calls)

    for at in ("queue", None):
        calls, stopped = wire(at)
        with patch.object(ad, "_drain") as drain:
            try:
                receipt = ad.send(dict(id="existing"), text, cancelled=stopped.is_set)
            except ConnectError as e:
                check("Stop while waiting for the Codex pipe leaves the queue untouched",
                      stopped.is_set() and "stopped" in str(e).lower() and not calls and not server._waiting and not drain.called)
            else:
                check("an uninterrupted reply enters the existing queue once",
                      at is None and calls == ["thread/queue/add"] and receipt["text"] == text and drain.call_count == 1)


def agy_new_cancellation():
    """The live app can restart or create an empty chat before the first message."""
    from threading import Event
    from unittest.mock import Mock, patch
    from agent_connect.adapters import agy, agy_client
    client = agy_client.Agy(agy_client.Hub(1, 1, "fixture"))
    text = "Check the draft"
    model, start, send, rename = "GetCascadeModelConfigData", "StartCascade", "SendUserCascadeMessage", "UpdateConversationAnnotations"
    for at in ("rediscovery", model, start, send, "lost reply", "lost rename", None):
        ad, stopped, calls = agy.AgyAdapter(), Event(), []

        def discover():
            if at == "rediscovery":
                stopped.set()
            return client

        def rpc(method, body=None, **kwargs):
            calls.append(method)
            if method == at:
                stopped.set()
            if method == send:
                check("the prompt goes to the new Antigravity chat",
                      body["cascadeId"] == "fresh" and body["items"] == [dict(text=text)])
            if (method, at) in ((send, "lost reply"), (rename, "lost rename")):
                raise agy_client.AgyGone("restarted")
            return dict(cascadeId="fresh") if method == start else {}

        if at == "rediscovery":
            ad._agy = Mock()
            ad._agy.new.side_effect = agy_client.AgyGone("restarted")
        with patch.object(agy, "Agy", side_effect=discover), patch.object(client, "rpc", rpc), \
                patch.object(client, "summary", return_value=dict(id="fresh")):
            try:
                conv = ad.new(text, title="Draft", cancelled=stopped.is_set)
            except ConnectError as e:
                if at == "lost reply":
                    check("a disconnect after creation never replays the prompt", calls == [model, start, send], calls)
                else:
                    check(f"Stop at Antigravity {at} prevents dispatch", stopped.is_set() and "stopped" in str(e).lower()
                          and calls == {"rediscovery": [], model: [model], start: [model, start]}.get(at), calls)
            else:
                check(f"Antigravity keeps the receipt without replay ({at or 'uninterrupted'})",
                      at in (send, "lost rename", None) and conv["id"] == "fresh" and conv["receipt"]["text"] == text
                      and calls == [model, start, send] + ([] if at == send else [rename]), calls)

    # Choosing a model uses the command line instead of StartCascade.
    stopped, ident = Event(), "01234567-89ab-cdef-0123-456789abcdef"
    def locate():
        stopped.set()
        return ["fixture"]
    with patch.object(agy_client.subprocess, "run") as run, patch.object(agy_client.os, "environ", {}):
        run.return_value = Mock(returncode=0, stdout=ident, stderr="")
        with patch.object(client, "_agentapi_argv", locate):
            try:
                client.new(text, model="chosen", cancelled=stopped.is_set)
            except agy_client.AgyError as e:
                check("Stop during Antigravity executable lookup prevents launch",
                      stopped.is_set() and "stopped" in str(e).lower() and not run.called)
            else:
                check("a stopped Antigravity command cannot return a receipt", False)
        stopped.clear()
        with patch.object(client, "_agentapi_argv", return_value=["fixture"]):
            result = client.new(text, model="chosen", cancelled=stopped.is_set)
        check("an uninterrupted Antigravity command sends the prompt once",
              result["id"] == ident and run.call_count == 1
              and run.call_args.args[0] == ["fixture", "agentapi", "new-conversation", "--model=chosen", "--", text])


def codex_receipts():
    """The same prompt in a previous turn cannot acknowledge a queued follow-up."""
    from agent_connect.core import Adapter
    from types import SimpleNamespace as Fake
    conv, receipt = dict(id="one"), receipt_for("Please continue", id="new")
    user = dict(type="userMessage", clientId="old", content=[dict(type="text", text=receipt["text"])])
    turn = dict(id="A", status="completed", items=[user, dict(type="agentMessage", text="Done on A")])
    status = dict(type="active", activeFlags=["waitingOnUserInput"])
    def call(method, params, timeout):
        assert params["threadId"] == "one"
        if method == "thread/queue/list":
            return dict(data=[dict(clientUserMessageId="new")])
        if method == "thread/read":
            return dict(thread=dict(id="one", status=status))
        assert method == "thread/turns/list"
        return dict(data=[turn])
    ad = codex.CodexAdapter()
    ad._server = lambda: Fake(call=call)
    check("a conflicting receipt cannot stand in for a queued prompt",
          ad.landed(conv, receipt) == "queued" and ad.answer(conv, receipt) == dict(seen=False, done=False, text=""))
    user["startedAtMs"] = time.time() * 1000
    check("even a recent timestamp cannot override another client ID", not ad.answer(conv, receipt)["seen"])
    del user["clientId"]
    check("a newly timestamped message can still match an older server without client IDs", ad.answer(conv, receipt)["seen"])
    del user["startedAtMs"]
    check("an undated echo alone cannot confirm a Codex receipt", not ad.answer(conv, receipt)["seen"])
    check("other adapters without matching IDs retain text fallback",
          Adapter()._mine(conv, receipt, [dict(role="user", client="other", text=receipt["text"])])[0] == 0)
    user["clientId"] = "new"
    turn.update(id="B", items=[user, dict(type="agentMessage", text="Done on B")])
    check("a live question outranks a completed summary while waiting for the reply",
          ad.landed(conv, receipt) == "landed" and not ad.answer(conv, receipt)["done"])
    status.update(type="idle", activeFlags=[])
    check("a confirmed reply is still delivered", ad.answer(conv, receipt) == dict(seen=True, done=True, text="Done on B"))
    ad._last_turn = lambda *args: None
    check("an empty idle thread can still drain its first queued message", not ad.busy(conv))


def codex_verification():
    """Remember a notification without making an old turn a new approval."""
    ad = codex.CodexAdapter()
    r = dict(id="fixture")
    status = dict(activeFlags=["waitingOnUserInput"])
    ad._active_state(status, r, {})
    initial = r["_request"]
    ad._pending[r["id"]] = r["_pending"]
    ad._active_state(status, r, dict(id="first", status="inProgress"))
    request = r["_request"]
    check("the first live summary verifies the same question without replaying it",
          initial == request and request[0][1] and r.get("_live_turn") is not None)
    live = r.get("_live_turn")
    ad._pending[r["id"]] = r["_pending"]
    ad._active_state(status, r, {})
    check("missing summary keeps the alert, never permission to send",
          live is not None and r["_request"] == request and "_live_turn" not in r)
    ad._active_state(status, r, dict(id="second", status="inProgress"))
    check("another live turn requires its own approval", r["_request"] != request and r.get("_live_turn") != live)


def codex_cleared():
    """The app can ask and clear a question between two turn summaries."""
    from types import SimpleNamespace as Fake
    from unittest.mock import patch
    row = dict(id="one", updatedAt=int(time.time()), status=dict(type="active", activeFlags=["waitingOnUserInput"]))
    live, turns, sent = row["status"], [], []

    def call(method, params, timeout):
        if method == "thread/list":
            return dict(data=[row])
        assert params["threadId"] == "one"
        if method == "thread/read":
            return dict(thread=dict(id="one", status=live))
        if method == "thread/turns/list":
            return dict(data=turns[:params["limit"]])
        if method == "thread/queue/add":
            sent.append(params["clientUserMessageId"])
            turns[:] = [dict(id="later", status="completed", items=[
                dict(type="userMessage", clientId=sent[-1], content=params["input"]),
                dict(type="agentMessage", text="Later reply")])]
            return {}
        assert method == "thread/queue/list"
        return dict(data=[])

    ad = codex.CodexAdapter(["unused"])
    ad._server = lambda: Fake(call=call)
    question = ad.list()[0]
    check("an unbound question can alert but cannot identify a turn", question["state"] == "needs_you" and "_live_turn" not in question)
    row["status"] = dict(type="idle")
    turns[:] = [dict(id="old", status="completed")]
    check("a stale completion cannot clear a live question", ad.list()[0]["state"] == "needs_you" and ad.busy(question))
    live = dict(type="notLoaded")
    check("an unloaded thread cannot prove the question cleared", ad.list().partial and ad.busy(question))
    live = dict(type="idle")
    turns[:] = [{}]
    check("a broken summary cannot clear the wait", ad.list().partial)
    turns[:] = [dict(id="late", status="inProgress")]
    with patch.object(codex.os.path, "getmtime", return_value=0):
        check("a running summary still conflicts with idle even for an old file", ad.list().partial and ad.busy(question))
    turns[:] = [dict(id="old", status="completed")]
    got = ad.list()
    check("confirmed idle restores coverage without announcing the old completion",
          not got.partial and len(got) == 1 and got[0]["state"] == "idle" and not ad.busy(got[0]))
    if not got:
        return
    fresh = ad.list()[0]
    check("a second list still cannot credit that completion", fresh["state"] == "idle" and "_request" not in fresh)
    row["updatedAt"] += 1
    turns[0]["status"] = "interrupted"
    check("a delayed status is not a new turn", ad.list()[0]["state"] == "idle")
    with patch.object(ad, "_threads", return_value=codex.ThreadList([], 1, partial=True)):
        check("a short poll omits this thread", ad.list().partial)
    turns[0]["status"] = "completed"
    check("a partial poll and a timestamp change do not erase the baseline", ad.list()[0]["state"] == "idle")
    turns[0]["status"] = "inProgress"
    with patch.object(codex.os.path, "getmtime", return_value=time.time()):
        ad.list()
    turns[0]["status"] = "completed"
    check("a delayed running status cannot make the same turn new", ad.list()[0]["state"] == "idle")
    try:
        ad.send(question, "stale answer")
    except ConnectError:
        pass
    check("the old answer still has no destination", not sent)
    receipt = ad.send(fresh, "A later message")
    check("a later ordinary message reaches this thread and gets its own reply",
          sent == [receipt["id"]] and ad.landed(fresh, receipt) == "landed"
          and ad.answer(fresh, receipt) == dict(seen=True, done=True, text="Later reply"))
    check("a distinct turn can finish entirely between polls", ad.list()[0]["state"] == "done")
    turns[:] = [dict(id="next", status="inProgress")]
    row["status"] = dict(type="active", activeFlags=["waitingOnApproval"])
    check("a new question still binds its own turn", "_live_turn" in ad.list()[0])
    row["status"] = dict(type="idle")
    turns[:] = [dict(id="old", status="completed")]
    check("a known turn cannot be cleared by another completion", ad.list().partial and ad.busy(fresh))
    turns[:] = [dict(id="next", status="completed")]
    check("only the matching new turn earns a finish", ad.list()[0]["state"] == "done")
    row["status"] = dict(type="active", activeFlags=["waitingOnApproval"])
    turns.clear()
    check("an empty summary can still raise an approval alert", ad.list()[0]["state"] == "needs_you")
    row["status"] = dict(type="idle")
    check("live idle with an explicitly empty history also clears the wait", ad.list()[0]["state"] == "idle" and not ad.busy(fresh))
    turns[:] = [dict(id="first", status="completed")]
    check("the first identified completion after an empty history counts", ad.list()[0]["state"] == "done")

    row["status"] = dict(type="active", activeFlags=["waitingOnUserInput"])
    turns[:] = [dict(status="completed")]
    check("an older summary can lack an ID during a wait", ad.list()[0]["state"] == "needs_you")
    row["status"] = dict(type="idle")
    for ident in (None, "", 23, "delayed", "delayed"):
        turns[0]["id"] = ident
        check("learning a missing ID cannot prove another completion", ad.list()[0]["state"] == "idle", ident)
    turns[0]["id"] = "distinct"
    live = dict(type="systemError")
    check("a failed live check cannot prove a later finish", ad.list().partial)
    live = dict(type="idle")
    check("a later identified turn is distinguishable from the delayed one", ad.list()[0]["state"] == "done")
    row["status"] = dict(type="active", activeFlags=["waitingOnUserInput"])
    ad.list()
    row["status"] = dict(type="idle")
    ad.list()
    turns[0]["id"] = "another"
    live = dict(type="active", activeFlags=["waitingOnApproval"])
    check("a later completion cannot hide a new live question", ad.list()[0]["state"] == "needs_you")

    turns[:] = [dict(id="A", status="inProgress")]
    row["status"] = live
    ad.list()
    row["status"] = live = dict(type="idle")
    turns.insert(0, dict(id="B", status="completed"))
    check("a later turn cannot clear a question while its turn is still running", ad.list().partial and ad.busy(fresh))
    turns[1]["status"] = "completed"
    check("a quick follow-up after the question does not leave the reply waiting", not ad.busy(fresh))
    got = ad.list()
    check("both turns ended between polls and the thread is visible again", not got.partial and len(got) == 1 and got[0]["state"] == "done")

    # what he writes there himself is answered to him, also when both are over before anybody looks
    def turn(id, asked, *said):
        return dict(id=id, status="completed", items=[dict(type="userMessage", clientId=id, content=[dict(type="text", text=asked)]), *(dict(type="agentMessage", text=x) for x in said)])
    ours, his = turn("A", "Check the build", "I look at it.", "The build passed."), turn("B", "Review my private draft", "Draft details.")
    turns[:] = [his, ours]
    for ask, id, want in (("Check the build", "A", "The build passed."), ("Review my private draft", "B", "Draft details.")):
        check(f"{ask}: its own answer", ad.answer(fresh, receipt_for(ask, id=id)) == dict(seen=True, done=True, text=want), ad.answer(fresh, receipt_for(ask, id=id)))
    his["items"][0]["content"] = [dict(type="localImage", path="draft.png")]
    check("a picture without a word is a message of his too", ad.answer(fresh, receipt_for("Check the build", id="A"))["text"] == "The build passed.")
    turns[:] = [his, turn("A", "Check the build")]
    check("no answer to ours is no answer, and not his", ad.answer(fresh, receipt_for("Check the build", id="A"))["text"] == "")
    more = turn("A", "Check the build", "The build passed.")
    more["items"].insert(1, dict(type="userMessage", clientId="C", content=[dict(type="text", text="and the tests")]))
    turns[:] = [more]
    check("what is added while it works belongs to the same answer", ad.answer(fresh, receipt_for("Check the build", id="A"))["text"] == "The build passed.")
    for ident in (None, "", "repeated"):
        mine = turn("A", "Check the build", "Build done.")
        later = turn("B", "Another question", "Separate answer.")
        mine["id"] = later["id"] = ident
        turns[:] = [later, mine]
        ticket = receipt_for("Check the build", id="A")
        check(f"distinct turns even with unreliable IDs ({ident!r})", ad.answer(fresh, ticket)["text"] == "Build done.")
        mine["items"].pop()
        check("no answer borrowed from another turn", ad.answer(fresh, ticket)["text"] == "")
        later["items"].pop(0)
        check("a continuation with no new user message still counts", ad.answer(fresh, ticket)["text"] == "Separate answer.")


def codex_status():
    """Codex's index and last-turn summaries, with the ordinary hub and watch. No helper or real threads."""
    import horizon
    from agent_connect.hub import Hub
    from types import SimpleNamespace as Fake
    from unittest.mock import patch
    now, calls, turns, live = int(time.time()), [], {}, {}
    rows = [dict(id=f"thread-{i}", updatedAt=now - i, status=dict(type="active")) for i in range(1, 81)]
    def call(method, params, timeout):
        if method == "thread/list":
            assert params["useStateDbOnly"]
            end = params["limit"]
            return dict(data=rows[:end], nextCursor=str(end) if end < len(rows) else None)
        calls.append((method, params["threadId"], timeout))
        if method == "thread/read":
            assert not params["includeTurns"]
            return dict(thread=dict(status=live.get(params["threadId"], dict(type="notLoaded"))))
        assert method == "thread/turns/list" and params["itemsView"] == "summary"
        assert params["limit"] == 1 or params["limit"] == 10 and params["threadId"] in ad._pending
        return turns.get(params["threadId"], dict(data=[dict(status="inProgress")]))
    ad = codex.CodexAdapter()
    ad._server = lambda: Fake(call=call)
    hub = Hub({"codex": ad})
    try:
        part = Fake(fresh=0, known=[], look=lambda wait: hub.list(limit=80, wait=wait))
        session = Fake(host=Fake(addons={"agents": part}), terppilot=Fake(steps=[], written=[]))
        watch = horizon.Watch(1, "Watch my sessions until I tell you to stop", "sessions", session)
        check("80 explicitly active threads need no individual reads", len(watch.last["codex"]) == 80
              and all(r[1] == "working" for r in watch.last["codex"]) and not calls)
        for flags in ([], ["futureFlag"], "waitingOnApproval", None):
            rows[0]["status"]["activeFlags"] = flags
            check("only an explicit waiting flag in an array changes activity", watch.seen(session) == watch.last)
        for flag in ("waitingOnApproval", "waitingOnUserInput"):
            calls.clear()
            rows[0]["status"]["activeFlags"] = ["futureFlag", flag]
            got = watch.seen(session)
            check(f"{flag} changes a busy thread into one waiting for the user",
                  watch.notice(got) == "One session needs you." and [c[:2] for c in calls] == [("thread/turns/list", "thread-1")])
            watch.last = got
            check("the same waiting flag produces no second alert", not watch.notice(watch.seen(session)))
            rows[0]["status"]["activeFlags"] = []
            watch.last = watch.seen(session)
        rows[0]["status"]["activeFlags"] = ["waitingOnApproval"]
        watch.last = watch.seen(session)
        rows[0]["updatedAt"] += 1
        check("a timestamp change cannot repeat the same approval", not watch.notice(watch.seen(session)))
        rows[0]["status"]["activeFlags"] = ["waitingOnUserInput"]
        got = watch.seen(session)
        check("a request for input can replace an approval without changing the timestamp",
              watch.notice(got) == "One session needs you.")
        watch.last = got
        # Learning the current ID is not itself a follow-up. A new turn
        # with the same flag is, even if another chat is also waiting.
        rows[1]["status"]["activeFlags"] = ["waitingOnApproval"]
        turns["thread-1"] = dict(data=[dict(id="A", status="inProgress")])
        turns["thread-2"] = dict(data=[dict(id="other", status="inProgress")])
        got = watch.seen(session)
        check("only the second session newly needs attention", watch.notice(got) == "One session needs you.")
        watch.last = got
        turns["thread-1"] = dict(data=[dict(id="B", status="inProgress")])
        got = watch.seen(session)
        check("a second input request in the next turn is announced once", watch.notice(got) == "One session needs you.")
        check("raw turn identifiers stay inside the adapter", "'B'" not in repr(got) and "'other'" not in repr(got))
        watch.last = got
        check("no replay while both questions stand", not watch.notice(watch.seen(session)))
        rows[0]["status"] = dict(type="notLoaded")
        turns["thread-1"] = dict(data=[dict(id="A", status="completed")])
        live["thread-1"] = dict(type="active", activeFlags=["waitingOnUserInput"])
        check("a stale completion cannot clear the live follow-up", watch.seen(session) == watch.last)
        live["thread-1"] = dict(type="idle")
        got = watch.seen(session)
        check("a different completed turn cannot prove the pending one finished",
              not watch.notice(got) and watch.incomplete == {"codex"} and len(watch.portions["codex"][0]) == 79)
        turns["thread-1"] = dict(data=[dict(id="B", status="completed")])
        got = watch.seen(session)
        check("the matching completion is announced once", watch.notice(got) == "One session finished." and not watch.incomplete)
        watch.last = got
        check("the second wait is not replayed", not watch.notice(watch.seen(session)))
        rows[0]["status"] = dict(type="active", activeFlags=["waitingOnUserInput"])
        rows[1]["status"] = dict(type="active")
        del turns["thread-1"], turns["thread-2"], live["thread-1"]
        watch.last = watch.seen(session)
        calls.clear()
        rows[0]["status"] = dict(type="systemError")
        turns["thread-1"] = dict(data=[dict(status="completed")])
        got = watch.seen(session)
        check("a system error does not turn an older completion into a finish or hide healthy siblings",
              not watch.notice(got) and watch.incomplete == {"codex"} and got == watch.last
              and len(watch.portions["codex"][0]) == 79 and not calls)
        rows[0]["status"] = dict(type="active")
        watch.last = watch.seen(session)
        check("a healthy read restores coverage", not watch.incomplete)
        rows[0]["status"] = dict(type="notLoaded", activeFlags=["waitingOnApproval"])
        turns["thread-1"] = dict(data=[])
        live["thread-1"] = dict(type="active", activeFlags=["waitingOnUserInput"])
        check("a fresh thread/read also reports a live input request", watch.notice(watch.seen(session)) == "One session needs you.")
        live["thread-1"] = dict(type="active", activeFlags=[])
        check("a waiting thread stays active until checked and a stale flag on notLoaded is ignored",
              watch.seen(session) == watch.last and [c[0] for c in calls] == ["thread/turns/list", "thread/read"] * 2)
        rows[0]["status"] = dict(type="active")
        del turns["thread-1"], live["thread-1"]
        calls.clear()
        rows[12]["status"]["type"] = rows[79]["status"]["type"] = "notLoaded"
        check("the desktop's 13th and 80th turns are still working", watch.seen(session) == watch.last and len(calls) == 2)
        for partial in ({}, dict(data=[]), dict(data=[{}])):
            turns["thread-13"] = partial
            try:
                watch.seen(session)
            except ConnectionError:
                continue
            check("a partial reply cannot replace the busy observation", False, partial)
        turns["thread-13"] = dict(data=[dict(status="completed")])
        got = watch.seen(session)
        check("the 13th thread finishing after partial reads produces one watch alert", watch.notice(got) == "One session finished.")
        watch.last = got
        check("the same finish is not announced twice", not watch.notice(watch.seen(session)))
    finally:
        hub.close()

    calls.clear()
    rows.extend(dict(id=f"thread-{i}", updatedAt=now - i, status={}) for i in range(81, 101))
    for row in rows:
        row["status"]["type"] = "notLoaded"
    check("one summary per desktop thread, through the resolve limit", len(ad.list(100)) == 100 and len(calls) == 100)
    calls.clear()
    clock = Fake(time=time.time, monotonic=lambda: len(calls) * .6)
    with patch.object(codex, "time", clock):
        for row in rows[:4]:
            row["status"] = dict(type="active", activeFlags=["waitingOnApproval"])
        try:
            ad.list(4)
        except ConnectError:
            check("pending turn checks share the same timeout", len(calls) == 3)
        else:
            check("a timed-out pending scan cannot authorize action", False)
        for row in rows[:4]:
            row["status"] = dict(type="notLoaded")
        calls.clear()
        try:
            ad.list(80)
        except ConnectError:
            check("slow summary reads share a single budget", len(calls) == 3 and
                  all(0 < call[2] <= 1.5 - i * .6 for i, call in enumerate(calls)), calls)
        else:
            check("a timed-out scan is not a successful list", False)

    # Only unchanged, verified completions may be skipped when a scan resumes.
    turns.update({r["id"]: dict(data=[dict(status="completed")]) for r in rows[:5]})
    marks = {r["id"]: 1 for r in rows[:5]}
    calls.clear()
    with patch.object(ad, "_stamp", lambda r: marks[r["id"]]), patch.object(codex, "time", clock):
        try:
            ad.list(5)
        except ConnectError:
            pass
        else:
            check("partial completions are not published", False)
        calls.clear()
        got = ad.list(5)
        check("a slow check can resume without rereading unchanged finished turns",
              len(got) == 5 and [c[1] for c in calls] == ["thread-4", "thread-5"], calls)
        calls.clear()
        marks["thread-2"] += 1
        del turns["thread-2"]
        check("a changed rollout invalidates a completion even in the same second",
              ad.list(5)[1]["state"] == "working" and len(calls) == 1, calls)


def codex_deep_status():
    """Several pages of desktop work. Neither the helper nor a rollout file is real."""
    import horizon
    from agent_connect.hub import Hub
    from types import SimpleNamespace as Fake
    from unittest.mock import patch
    now, calls, turns, cost = int(time.time()), [], {}, 0.
    denied, secret = None, "PRIVATE_SENTINEL"
    rows = [dict(id=str(i), updatedAt=now - i, status=dict(type="notLoaded")) for i in range(1, 201)]
    stamps = {r["id"]: (r["updatedAt"], 1) for r in rows}

    def call(method, params, timeout):
        if method == "thread/list":
            assert params["useStateDbOnly"]
            start = int(params.get("cursor", 0))
            end = start + params["limit"]
            return dict(data=rows[start:end], nextCursor=str(end) if end < len(rows) else None)
        if method == "thread/read":
            assert params["threadId"] == "101" and not params["includeTurns"]
            live_reads.append(params["threadId"])
            return dict(thread=dict(id="101", status=dict(type="idle")))
        assert method == "thread/turns/list" and params["itemsView"] == "summary" and params["limit"] == 1
        tid = params["threadId"]
        calls.append((tid, timeout))
        if tid == denied:
            raise codex._rpc_error(method, dict(code=403, message=secret))
        return dict(data=[turns.get(tid, dict(status="completed"))])

    def adapter():
        ad = codex.CodexAdapter()
        ad._server = lambda: Fake(call=call)
        ad._stamp = lambda r: stamps.get(r["id"])
        return ad

    def bounded():
        return len(calls) <= 100 and all(0 < t <= 1.5 - i * cost + 1e-9 for i, (_, t) in enumerate(calls))

    clock = Fake(time=lambda: now, monotonic=lambda: len(calls) * cost)
    with patch.object(codex, "time", clock), patch.object(codex, "os", Fake(path=Fake(getmtime=lambda _: now))):
        ad = adapter()
        first = ad.list(500)
        verified = {tid for tid, _ in calls}
        check("a deep scan publishes only the verified completions when the probe budget runs out",
              bounded() and first.partial and len(first) == len(verified) == 100
              and all(r["id"] in verified and r["state"] == "done" for r in first))
        calls.clear()
        panel = ad.list(80)
        check("the interactive panel still reports its own limited coverage", bounded() and panel.partial and len(panel) == 80)
        verified.update(tid for tid, _ in calls)
        calls.clear()
        second = ad.list(500)
        check("a panel refresh does not erase deep progress or charge unchanged completions twice",
              bounded() and not second.partial and {tid for tid, _ in calls} == stamps.keys() - verified
              and {r["id"] for r in second} == stamps.keys() and all(r["state"] == "done" for r in second))

        # The user answers in Codex before the first summary of row 101.
        # The first page has spent the budget, so only the index saw the wait.
        for delayed in (False, True):
            ad, live_reads = adapter(), []
            rows[100]["status"] = dict(type="active", activeFlags=["waitingOnUserInput"])
            calls.clear()
            first = ad.list(500)
            question = next((r for r in first if r["id"] == "101"), {})
            check("row 101 can alert without a turn ID after 100 summary reads",
                  bounded() and first.partial and [tid for tid, _ in calls] == [r["id"] for r in rows[:100]]
                  and question.get("state") == "needs_you" and "_live_turn" not in question and not live_reads)
            rows[100]["status"] = dict(type="idle")
            for i, ident in enumerate((None if delayed else "old", "old", "old", "new")):
                turns["101"] = dict(status="completed", **({"id": ident} if ident else {}))
                calls.clear()
                got = ad.list(500)
                target = next((r for r in got if r["id"] == "101"), {})
                check(f"row 101 stays idle until a distinct turn finishes (delayed ID: {delayed}, poll {i + 1})",
                      bounded() and live_reads and not got.partial and len(got) == len(rows)
                      and target.get("state") == ("done" if ident == "new" else "idle") and "_request" not in target)
            del turns["101"]

        # A partial status can still wake the watch for a newly indexed question.
        # Start with an unambiguous working baseline so no old finish is an alert.
        stamps.clear()
        for row in rows:
            row["status"] = dict(type="active")
        calls.clear()
        hub = Hub({"codex": adapter()})
        try:
            part = Fake(fresh=0, known=[], look=lambda wait: hub.list(limit=500, wait=wait))
            session = Fake(host=Fake(addons={"agents": part}), terppilot=Fake(steps=[], written=[]))
            watch = horizon.Watch(1, "Watch my sessions until I say stop", "sessions", session)
            check("indexed active work does not use the status budget", not calls and len(watch.last["codex"]) == 200)
            for row in rows:
                row["status"] = dict(type="notLoaded")
            rows[129]["status"] = dict(type="active", activeFlags=["waitingOnUserInput"])
            rows[130]["status"] = dict(type="active")
            turns["130"] = dict(id="pending-turn", status="inProgress")
            turns["175"] = dict(id="desktop-turn", status="inProgress")

            def partial_states():
                visible, _ = watch.portions.get("codex", ((), ()))
                return {key: state for key, state, _ in visible}

            cost = .6
            got = watch.seen(session)
            notice = watch.notice(got)
            visible = partial_states()
            check("one shared deadline leaves unprobed rows unknown and keeps the indexed work on page two",
                  bounded() and len(calls) == 3 and watch.partial == {"codex"}
                  and visible.get("130") == "needs_you" and visible.get("131") == "working"
                  and set(visible) <= {"130", "131"} | {tid for tid, _ in calls} and "idle" not in visible.values())
            check("the request on row 130 reaches the watch without a false finish",
                  "needs you" in notice and "only check some" in notice and "finished" not in notice, notice)
            watch.last, cost = got, 0.
            found = False
            for _ in range(3):
                calls.clear()
                got = watch.seen(session)
                visible = partial_states()
                check("unstamped scans stay bounded and never repeat the pending question",
                      bounded() and watch.partial == {"codex"} and visible.get("130") == "needs_you"
                      and set(visible) <= {"130", "131"} | {tid for tid, _ in calls}
                      and "idle" not in visible.values() and not watch.notice(got))
                watch.last = got
                if visible.get("175") == "working" and "175" in {tid for tid, _ in calls}:
                    found = True
                    break
            check("without stamps the watch rotates to a live desktop turn beyond row 100", found)
        finally:
            hub.close()

        # Two to nineteen hours old: the index still requires verification,
        # but a verified completion should now be displayed as idle.
        rows = [dict(id=f"older-{i}", updatedAt=now - 7200 - 120 * i, status=dict(type="notLoaded"))
                for i in range(1, 501)]
        stamps = {r["id"]: (r["updatedAt"], 1) for r in rows}
        ad, verified = adapter(), set()
        for scan in range(1, 6):
            calls.clear()
            got = ad.list(500)
            batch = {tid for tid, _ in calls}
            check(f"deep pass {scan} verifies 100 new older completions",
                  bounded() and len(batch) == 100 and not verified.intersection(batch))
            verified.update(batch)
            check(f"pass {scan} shows exactly the verified older rows and reports coverage honestly",
                  got.partial == (scan < 5) and len(got) == 100 * scan and {r["id"] for r in got} == verified
                  and all(r["state"] == "idle" for r in got))
            if scan < 5:
                calls.clear()
                panel = ad.list(80)
                check("the panel reuses verified older rows without displacing later pages",
                      not calls and panel.partial and [r["id"] for r in panel] == [r["id"] for r in rows[:80]])

        # Three changed rollouts on page four. The third reply is a denial
        # arriving after the shared deadline, not an ordinary missed status.
        for row in rows[370:373]:
            stamps[row["id"]] = (row["updatedAt"], 2)
        denied, cost = rows[372]["id"], .6
        calls.clear()
        hub = Hub({"codex": ad})
        try:
            result = hub.list(limit=500)[0]
            check("a late denial on a deep page cannot be turned into a partial success",
                  bounded() and [tid for tid, _ in calls] == [r["id"] for r in rows[370:373]]
                  and clock.monotonic() > 1.5 and not result["ok"] and not result["rows"]
                  and "permission denied" in result["why"] and secret not in result["why"])
        finally:
            hub.close()


if __name__ == "__main__":
    codex_new_cancellation(); agy_new_cancellation()
    claude_desktop(); chat(); recent(); helper(); codex_replies(); codex_receipts(); codex_verification(); codex_cleared(); codex_status(); codex_deep_status()
    print("\nWRONG: " + "; ".join(bad) if bad else "\nall right"); sys.exit(bool(bad))
