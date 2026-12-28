"""T3 Code: its connection (src/agent_connect/adapters/t3.py) and what agents.py makes of "the other thread" and "go back to the login one".
Everything here is made up: a folder like the one of T3 Code, a server that answers like its own, and a command that only writes down what it was given."""
from here import LAB, ROOT, SCRATCH
import json, os, re, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path[:0] = [ROOT, LAB]
import agents, agents_test, horizon, privacy, reflex, words                     # noqa: E402
import agent_connect.adapters.t3 as T                                           # noqa: E402
from agent_connect.core import DONE, IDLE, NEEDS_YOU, WORKING, ConnectError, NotOpen      # noqa: E402
from agent_connect.hub import Hub                                               # noqa: E402

BAD, START = [], time.time()
HOME = Path(SCRATCH) / "t3home"
PRICE_HELPER = "price-helper"
iso = lambda ago: time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() - ago))


def check(name, ok, more=""):
    print(("ok    " if ok else "BAD   ") + name + ("" if ok else f" | {more}"), flush=True)
    ok or BAD.append(name)


def thread(id, title, seen, project="p1", **more):
    return dict(dict(id=id, title=title, projectId=project, status="completed", lastVisitedAt=iso(seen), createdAt=iso(9 * 86400), latestUserMessageAt=iso(seen + 50), latestRunCompletedAt=iso(max(seen, 7200)),
                     visibleItemCount=4, modelSelection=dict(instanceId="codex", model="gpt-6.3"), lineage={}), **more)


def transcript(ident, talk):
    items, run = [], "r1"
    for i, (kind, text) in enumerate(talk, 1):
        if kind == "user_message":
            run = f"r{i}"
        item = dict(threadId=ident, runId=run, type=kind, startedAt=iso(1), messageId=f"m{i}")
        item.update(text if isinstance(text, dict) else {"prompt": "Run git push?"} if text is None else {"text": text})
        items.append(dict(sourceThreadId=ident, visibility="local", item=item))
    return dict(threadId=ident, items=items)


def question(ident, *choices):
    return dict(requestId=ident, status="waiting", questions=[dict(id="color", header="Color", question="Which color?",
                allowCustomAnswer=False, options=[dict(label=c, value=c.lower(), description=c) for c in choices])])


def with_launch(ad, shell, action, change=None):
    """Publish an actual new row and its one local message just for this fixture."""
    from unittest.mock import patch
    command, get = ad._t3, ad._get
    reply = {}
    def start(*args, text):
        got = command(*args, text=text)
        selected = (dict(instanceId=args[args.index("--provider") + 1], model=args[args.index("--model") + 1])
                    if "--provider" in args else shell["projects"][0]["defaultModelSelection"])
        shell["threads"].append(thread("new", "Actual title", 0, modelSelection=selected))
        reply.update(transcript("new", [("user_message", text)]))
        if change:
            change(shell["threads"][-1], reply)
        return dict(got, runId="r1")
    n = len(shell["threads"])
    try:
        with patch.object(ad, "_t3", start), patch.object(ad, "_get", lambda path: reply if path.endswith("/transcript") else get(path)):
            return action()
    finally:
        del shell["threads"][n:]


class World:
    """What the server and the command of the pretend T3 Code know."""

    def __init__(self):
        self.projects = [dict(id="p1", title="lamp-shop", workspaceRoot=str(HOME / "code" / "lamp-shop"), defaultModelSelection=dict(instanceId="codex", model="gpt-6.3")),
                         dict(id="p2", title="weather notes", workspaceRoot=str(HOME / "code" / "weather"))]
        self.threads = [thread("a1", "Login page", 5), thread("b2", "Fix the Firefox menu", 60, status="running", modelSelection=dict(instanceId="claudeAgent", model="opus[1m]")),
                        thread("c3", "Price list", 300, latestRunCompletedAt=iso(300)), thread("mcp:d4", "Nightly report", 4000, project="p2", pendingRuntimeRequest=dict(id="q", kind="command_execution", blocking=True)),
                        thread("e5", "Old login idea", 8 * 86400), thread(PRICE_HELPER, "A helper of the price list", 20, lineage=dict(relationshipToParent="subagent", rootThreadId="c3")),
                        thread("z9", "Put away", 1, archivedAt=iso(10))]
        self.visits = 0; self.old = False; self.talk, self.tokens, self.calls, self.opened, self.asked, self.protocol = {}, set(), [], [], [], "2"
        self.talk["c3"] = [("user_message", "What does the lamp cost?"), ("assistant_message", "Nine dollars."), ("reasoning", "hm")]
        self.talk["mcp:d4"] = [("user_message", "Send the report"), ("approval_request", None)]

    def command(self, args, text):
        self.calls.append((args, text))
        if args[:3] == ["auth", "session", "issue"]:
            self.tokens.add(new := f"secret{len(self.calls)}")          # the others stay good, as in the real one: two that ask at the same time do not lock each other out
            return dict(sessionId="sess1", token=new)
        if args[:2] == ["thread", "send"]:
            if args[2] not in {t["id"] for t in self.threads}:
                return "Error: The thread was not found. (404)\n    at somewhere"
            pending = next(t for t in self.threads if t["id"] == args[2]).get("pendingRuntimeRequest")
            if pending:
                return dict(threadId=args[2], requestId=pending["id"], delivery="answered")
            self.talk.setdefault(args[2], []).append(("user_message", text))
            i = len(self.talk[args[2]])
            return dict(threadId=args[2], messageId=f"m{i}", delivery="started", runId=f"r{i}", status="running")
        if args[:2] == ["thread", "start"]:
            if "--generate-title" in args and self.old: return "Error: Unknown flag --generate-title"
            name = args[args.index("--title") + 1] if "--title" in args else text.splitlines()[0]
            selected = (dict(instanceId=args[args.index("--provider") + 1], model=args[args.index("--model") + 1])
                        if "--provider" in args else next(p["defaultModelSelection"] for p in self.projects if p["id"] == args[2]))
            self.threads.append(thread("n1", name, 0, project=args[2], status="running", modelSelection=selected))
            self.talk["n1"] = [("user_message", text)]
            return dict(threadId="n1", projectId=args[2], runId="r1")
        return {}


W = World()


class Server(BaseHTTPRequestHandler):
    def answer(self, status, d):
        b = json.dumps(d).encode(); self.send_response(status); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        W.asked.append(self.path)
        if self.path == "/.well-known/t3/environment":
            return self.answer(200, dict(environmentId="env-1"))
        if self.headers.get("x-t3-orchestration-protocol") != W.protocol:
            return self.answer(400, {})
        if (self.headers.get("Authorization") or "").removeprefix("Bearer ") not in W.tokens:
            return self.answer(401, {})
        if self.path == "/api/orchestration/shell":
            return self.answer(200, dict(projects=W.projects, threads=W.threads))
        m = re.fullmatch(r"/api/orchestration/threads/([^/]+)/transcript", self.path)
        if not m or unquote(m[1]) not in {t["id"] for t in W.threads}:
            return self.answer(404, {})
        self.answer(200, transcript(unquote(m[1]), W.talk.get(unquote(m[1]), [])))

    def do_POST(self):                          # from the pretend command
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); self.answer(200, W.command(d["args"], d["text"]))

    def log_message(self, *_): pass


COMMAND = '''import json, os, sys, urllib.request
sys.stdout.reconfigure(encoding="utf-8")
r = urllib.request.Request("http://127.0.0.1:PORT/", json.dumps(dict(args=[a for a in sys.argv[1:] if a != "--json"], text=sys.stdin.buffer.read().decode("utf-8"))).encode())
got = json.loads(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r).read())
if isinstance(got, str): print(got, file=sys.stderr); sys.exit(1)
print(json.dumps(got))
'''


def home(port):
    (HOME / "bin").mkdir(parents=True, exist_ok=True); (HOME / "userdata").mkdir(exist_ok=True)
    for p in W.projects: Path(p["workspaceRoot"]).mkdir(parents=True, exist_ok=True)
    (HOME / "fake.py").write_text(COMMAND.replace("PORT", str(port)), "utf-8")
    (HOME / "bin" / "t3.cmd").write_text(f'@echo off\n"{sys.executable}" "{HOME / "fake.py"}" %*\n', "utf-8")
    runtime(port)


def runtime(port, pid=1):
    (HOME / "userdata" / "server-runtime.json").write_text(json.dumps(dict(origin=f"http://192.0.2.7:{port}", pid=pid, port=port, serverVersion="0.1.18")), "utf-8")


def says(what):
    try:
        return what()
    except (ConnectError, agents.pc.Trouble) as e:
        return f"{type(e).__name__}: {e}"


# ---- the connection -------------------------------------------------------
def thread_coverage():
    """The hub must distinguish an empty app from an unknown or truncated list."""
    from agent_connect.adapters.agy import AgyAdapter
    from agent_connect.adapters.claude import ClaudeAdapter
    t3, claude, agy = T.T3Adapter(str(HOME)), ClaudeAdapter(), AgyAdapter()
    shell = {}
    t3._shell = lambda: shell
    rows = [dict(id="a"), dict(id="b")]
    claude._all = lambda: rows
    agy._agy = SimpleNamespace(conversations=lambda: rows + [dict(id="old", archived=True)])
    hub = Hub(dict(t3=t3, claude=claude, agy=agy))
    try:
        for bad in ({}, dict(threads=None), dict(threads={}), dict(threads=[{}]), dict(threads=[rows[0], rows[0]])):
            shell = bad
            check("an incomplete T3 shell is not an empty app", not hub.list(only=["t3"])[0]["ok"])
        helper = dict(id=PRICE_HELPER, lineage=dict(relationshipToParent="subagent", rootThreadId="a"),
                      pendingRuntimeRequest=dict(id="approve", blocking=True), pullRequests=[dict(number=77)])
        shell = dict(threads=[*rows, helper, dict(id=PRICE_HELPER, title="Search")])
        reply = hub.list(limit=1, only=["t3"])[0]
        check("a helper and a visible thread cannot share an ID, even beyond the panel", not reply["ok"] and not reply["rows"], reply)
        shell["threads"][-1]["id"] = "s1"
        reply = hub.list(only=["t3"])[0]
        check("distinct helper and Search IDs recover without moving the request or its link",
              reply["ok"] and {r["id"] for r in reply["rows"]} == {"a", "b", "s1"} and
              [r["id"] for r in reply["rows"] if r["state"] == NEEDS_YOU] == ["a"] and
              [r["id"] for r in reply["rows"] if 77 in r.get("linked", ())] == ["a"], reply)
        shell = dict(threads=[])
        reply = hub.list(only=["t3"])[0]
        check("a real empty T3 list is complete", reply["ok"] and not reply["rows"] and not reply.get("partial"))
        shell["threads"] = rows + [dict(id="old", archivedAt="then"), dict(id="helper", lineage=dict(sideChat=True))]
        for limit in (1, 2):
            for reply in hub.list(limit=limit):
                check(f'{reply["app"]}: count visible threads only at limit {limit}',
                      reply["ok"] and len(reply["rows"]) == limit and reply.get("partial", False) == (limit == 1), reply)
        release, pending = threading.Event(), {}
        answers = iter([dict(threads=[dict(id="stale")]), shell])
        t3._shell = lambda: release.wait(2) and next(answers)
        try:
            hub.list(limit=1, wait=0, only=["t3"], pending=pending)
        finally:
            release.set()
        search = hub.list(limit=500, only=["t3"])[0]
        watch = hub.list(limit=1, only=["t3"], pending=pending)[0]
        check("a larger search cannot widen a pending watch", len(search["rows"]) == 2 and not search.get("partial")
              and [r["id"] for r in watch["rows"]] == ["a"] and watch.get("partial") and not pending)
        t3._shell = lambda: shell
        shell["threads"] = [dict(id=str(i), createdAt=1700000000 - i) for i in range(81)]
        shell["threads"][-1]["pendingRuntimeRequest"] = dict(id="approve", blocking=True)
        panel = hub.list(limit=80, only=["t3"])[0]
        full = hub.list(limit=500, only=["t3"])[0]
        check("the short T3 list discloses a cut even when a pending request changes no timestamp",
              panel.get("partial") and len(panel["rows"]) == 80 and not any(r["state"] == NEEDS_YOU for r in panel["rows"]))
        check("the same T3 shell includes a blocker on thread 81 in a deeper read",
              full["ok"] and not full.get("partial") and [r["id"] for r in full["rows"] if r["state"] == NEEDS_YOU] == ["80"])
        watch_clipping(shell)
    finally:
        hub.close()


def watch_clipping(shell):
    """An intervening panel read can clear an old question and miss the new one."""
    def panel():
        panels.append(hub.list(limit=80, only=["t3"])[0])
        return []

    for during_wait in (False, True):
        t3 = T.T3Adapter(str(HOME))
        release, pending, panels = threading.Event(), {}, []
        stale = dict(threads=[dict(id="stale", pendingRuntimeRequest=dict(id="old", blocking=True))])
        answers = iter([stale, shell, shell])
        t3._shell = lambda: release.wait(3) and next(answers)
        hub = Hub(dict(t3=t3, claude=SimpleNamespace(list=lambda limit: panel(), close=lambda: None)))
        try:
            hub.list(limit=500, only=["t3"], wait=0, pending=pending)
            check("the watch has a delayed T3 reply", pending.get("t3") is not None)
            release.set()
            hub._asking["t3"].result(2)
            if during_wait:
                watch, other = hub.list(limit=500, pending=pending)
                check("a panel refresh while another app answers leaves a fresh read due",
                      not watch["ok"] and not watch["rows"] and other["ok"] and pending == {"t3": None})
            else:
                panel()
            watch = hub.list(limit=500, only=["t3"], pending=pending)[0]
            check("a clipped panel cannot replace the deep read or revive an old question",
                  len(panels) == 1 and panels[0].get("partial") and watch["ok"] and not watch.get("partial")
                  and [r["id"] for r in watch["rows"] if r["state"] == NEEDS_YOU] == ["80"] and not pending)
        finally:
            release.set()
            hub.close()


def claude_registry():
    """A live process with an unreadable record can hide a second matching title."""
    from io import StringIO
    from unittest.mock import patch
    import agent_connect.adapters.claude as C
    ad = C.ClaudeAdapter()
    ad._records = lambda: {}
    hub = Hub(dict(claude=ad))
    live = {1, 2}
    files = {"1.json": '{"sessionId":"a","name":"Other","status":"busy"}', "2.json": '{"sessionId":"b",'}
    def read(path, **kwargs):
        data = files[os.path.basename(path)]
        if data is None:
            raise PermissionError
        return StringIO(data)
    fake = SimpleNamespace(path=os.path, listdir=lambda folder: list(files))
    try:
        with patch.object(C, "os", fake), patch.object(C, "_sessions_dir", lambda: "fake"), \
                patch.object(C, "_live_claude_pids", lambda pids: live.intersection(pids)), patch.object(C, "open", read, create=True):
            for bad in ('{"sessionId":"b",', '[]', '{}', '{"sessionId":7}', None):
                files["2.json"] = bad
                reply = hub.list(limit=500)[0]
                check("a bad live record leaves readable Claude rows visible but incomplete",
                      reply["ok"] and reply.get("partial") and [r["id"] for r in reply["rows"]] == ["a"])
            live.remove(2)
            reply = hub.list(limit=500)[0]
            check("a dead PID's file cannot block targeting", reply["ok"] and not reply.get("partial") and len(reply["rows"]) == 1)
            live.add(2)
            files["2.json"] = '{"sessionId":"b","name":"Fix login bug","status":"busy"}'
            reply = hub.list(limit=500)[0]
            check("a repaired registry is complete on the next read", reply["ok"] and not reply.get("partial")
                  and {r["id"] for r in reply["rows"]} == {"a", "b"})
            with patch.object(fake, "listdir", side_effect=PermissionError):
                check("an inaccessible Claude registry is not an empty app", not hub.list()[0]["ok"])
            with patch.object(fake, "listdir", side_effect=FileNotFoundError):
                reply = hub.list()[0]
                check("an absent registry still means no local sessions", reply["ok"] and not reply["rows"] and not reply.get("partial"))
    finally:
        hub.close()


def codex_pages():
    """Bounded target searches can look past the panel, only through verified pages."""
    from agent_connect.adapters.codex import CodexAdapter
    calls, pages = [], []
    def call(method, params, timeout):
        assert method == "thread/list" and params["useStateDbOnly"] and timeout > 0
        calls.append((params["limit"], params.get("cursor")))
        return pages.pop(0)
    def row(i):
        return dict(id=str(i), name="Fix login bug" if i == 81 else "Other", status=dict(type="active"))
    ad = CodexAdapter()
    ad._server = lambda: SimpleNamespace(call=call)
    hub = Hub(dict(codex=ad))
    def listed(limit, *answers):
        calls.clear()
        pages[:] = answers
        return hub.list(limit=limit)[0]
    try:
        first = dict(data=[row(i) for i in range(1, 81)], nextCursor="more")
        reply = listed(80, first)
        check("the watch keeps its single page", reply.get("partial") and calls == [(80, None)])
        reply = listed(500, first, dict(data=[row(81)], nextCursor=None))
        check("a short first page can hide a matching working thread", reply["ok"] and not reply.get("partial")
              and reply["rows"][-1]["title"] == "Fix login bug" and calls == [(100, None), (100, "more")])
        for second in (dict(data=[row(81)]), dict(data=[row(81)], nextCursor="more")):
            reply = listed(500, first, second)
            check("a lost or repeated continuation cannot prove completeness", reply.get("partial") and len(calls) == 2)
        for second in ({}, dict(data=[row(80)], nextCursor=None)):
            reply = listed(500, first, second)
            check("a malformed or overlapping page cannot establish a unique target", not reply["ok"] and len(calls) == 2)
        reply = listed(500, *(dict(data=[row(i)], nextCursor=str(i)) for i in range(6)))
        check("even tiny pages stop at five calls", reply.get("partial") and len(calls) == 5)
        check("a full page without a cursor is uncertain", listed(80, dict(data=first["data"])).get("partial"))
        reply = listed(80, dict(data=first["data"], nextCursor=None))
        check("a full page with an explicit end is complete", reply["ok"] and not reply.get("partial"))
    finally:
        hub.close()


def watch_access():
    """The agent list passes an error to the watch as words, without its exception type."""
    import queue
    from unittest.mock import patch

    # No job elapses between the scheduled check and the fake queue read.
    # Keep the exact interval independent of how long the HTTP fixtures take.
    clock = SimpleNamespace(monotonic=lambda: 20., time=time.time)
    for denied, other in ((401, False), (403, True)):
        a = T.T3Adapter(str(HOME))
        requests, issued = [], []
        a._runtime = lambda: dict(port=1, pid=1)
        a._t3 = lambda *args: issued.append(args) or dict(token="fixture")
        def answer(*args):
            requests.append(args[0])
            status = (200, 503, 200, denied)[len(requests) - 1]
            return status, json.dumps(dict(threads=[thread("a1", "Login", 5)])).encode()
        a._ask = answer
        part = agents.Agents.__new__(agents.Agents)
        part.private, part.fresh = lambda *args: False, 0
        apps = {"t3": a}
        if other:
            apps["codex"] = SimpleNamespace(list=lambda limit: [], close=lambda: None)
        part.hub = Hub(apps)
        try:
            s = SimpleNamespace(host=SimpleNamespace(addons=dict(agents=part)), terppilot=SimpleNamespace(steps=[], written=str),
                                jobs=queue.Queue(), epoch=1, pending=False, dictation=SimpleNamespace(on=False), push=lambda **k: None)
            with patch.object(horizon, "time", clock):
                watch = s.standing = horizon.Watch(1, "watch my sessions", "sessions", s)
            part.fresh = 0
            try:
                temporary = watch.seen(s) == watch.last and other
            except ConnectionError:
                temporary = not other
            part.fresh = 0
            check(f"temporary outage before {denied} recovers", temporary and watch.seen(s) == watch.last and "t3" in watch.last)
            part.fresh = 0
            polls = []
            def poll(timeout):
                polls.append(timeout)
                if len(polls) == 1:
                    raise queue.Empty
                return None                    # a regression cannot wait forever
            s.jobs.get = poll
            with patch.object(horizon, "time", clock):
                result = watch.next_job(s)
            check(f"{denied} ends the watch even with another app online" if other else f"{denied} does not start a reconnect loop",
                  result and result[-1] is watch and watch.error and polls == [10], (result, watch.error, polls))
            refusal = part.look(only=["t3"])[0]
            check(f"{denied} leaves no stale rows and does not sign in again",
                  not refusal["ok"] and not refusal["rows"] and "Restart TerpPilot" in refusal["why"] and len(requests) == 4 and len(issued) == 1)
        finally:
            part.hub.close()


def watch_requests():
    """A second blocking question can arrive without any new visible message."""
    for owner in ("root", "helper"):
        root = thread("a", "Private title", 10, status="running")
        lineage = dict(relationshipToParent="subagent", rootThreadId="a")
        helper = thread("private-helper", "Private helper", 2, lineage=lineage)
        other = thread("other", "Another helper", 1, lineage=lineage, pendingRuntimeRequest=dict(id="background", blocking=False))
        threads = [root, helper, other]
        a = T.T3Adapter(str(HOME))
        a._shell = lambda: dict(threads=threads)
        target = root if owner == "root" else helper
        before = a.list()[0]
        check(f"{owner}: a nonblocking request needs no attention", before["state"] == WORKING)
        target["pendingRuntimeRequest"] = dict(id="private-A", blocking=True, text="Private question")
        def snapshot():
            app = dict(app="t3", ok=True, rows=a.list())
            read = horizon.SessionRead()
            read.observe([app])
            return read.seen
        planner = SimpleNamespace(steps=[], written=str, first_sessions=(a, snapshot()))
        s = SimpleNamespace(host=SimpleNamespace(addons=dict(agents=a)), terppilot=planner)
        watch = horizon.Watch(1, "watch my sessions", "sessions", s)
        target["pendingRuntimeRequest"]["id"] = "private-B"
        changed = snapshot()
        check(f"{owner}: one fresh alert at the same visible time", watch.notice(changed) == "One session needs you."
              and a.list()[0]["updated"] == before["updated"])
        check(f"{owner}: only the root identity and an opaque marker reach the watch",
              "private" not in repr(changed).lower() and "private-" not in json.dumps(a.list()))
        watch.last = changed
        other["pendingRuntimeRequest"]["id"] = "background-2"
        target["pendingRuntimeRequest"]["text"] = "Reworded"
        root.update(updatedAt=iso(0), lastVisitedAt=iso(0), visibleItemCount=19)
        check(f"{owner}: ordinary updates are quiet", snapshot() == changed and not watch.notice(snapshot()))
        other["pendingRuntimeRequest"]["blocking"] = True
        watch.last = snapshot()
        threads.reverse()
        check(f"{owner}: two pending questions survive reordering", snapshot() == watch.last and not watch.notice(snapshot()))

    for app in ("t3", "claude"):
        def legacy(stamp):
            return {app: horizon.session_rows(dict(rows=[dict(id="one", state=NEEDS_YOU, updated=stamp)]))}
        watch.live, watch.last = {app}, legacy(1)
        check(f"{app}: timestamp-only questions still work", not watch.notice(legacy(1)) and watch.notice(legacy(2)) == "One session needs you.")


def watch_simultaneous():
    import queue

    for goal in ("Watch my sessions until I say stop", "Handle my sessions while I am away"):
        root = thread("root", "Project", 1, status="running")
        child = thread("child", "Helper", 1, lineage=dict(relationshipToParent="subagent", rootThreadId="root"))
        adapter = T.T3Adapter(str(HOME))
        adapter._shell = lambda: dict(threads=[root, child])
        part = SimpleNamespace(fresh=0, look=lambda wait: [dict(app="t3", ok=True, rows=adapter.list())])
        s = SimpleNamespace(epoch=1, pending=None, dictation=SimpleNamespace(on=False),
                            host=SimpleNamespace(addons={"agents": part}), terppilot=SimpleNamespace(steps=[], written=str))
        s.standing = horizon.Watch(1, goal, "sessions", s)
        wakes = []
        for a, b in (("A", None), ("A", "B"), (None, "B"), (None, "B"), (None, "C")):
            root["pendingRuntimeRequest"] = dict(id=a) if a else None
            child["pendingRuntimeRequest"] = dict(id=b) if b else None
            def poll(timeout):
                s.jobs.get = lambda timeout: None    # one poll per observation
                raise queue.Empty
            s.jobs = SimpleNamespace(get=poll, empty=lambda: True)
            job = s.standing.next_job(s)
            wakes.append(bool(job))
            if job:
                s.standing = horizon.Watch(1, goal, "sessions", s, job[-1])
        check(f"{goal}: wake for A, B and C, not when A clears or B stays", wakes == [True, True, False, False, True], wakes)


def send_cancellation():
    """Stop can arrive after approval, even while finding the local command."""
    from unittest.mock import patch

    a = T.T3Adapter(str(HOME))
    text = "Review the café notes & report back."
    shell = dict(projects=W.projects, threads=[thread("mcp:d4", "Café notes", 5)])
    a._shell = lambda: shell
    row = a.list()[0]
    stopped = threading.Event()
    command = a._command()

    def lookup():
        stopped.set()
        return command

    with patch.object(a, "_runtime"), patch.object(a, "available", return_value=True), patch.object(T, "subprocess") as process:
        process.run.return_value = SimpleNamespace(returncode=0, stdout=b'{"threadId":"mcp:d4","messageId":"m1","runId":"r1","delivery":"started"}')
        with patch.object(a, "_command", lookup):
            result = says(lambda: a.send(row, text, cancelled=stopped.is_set))
        check("Stop during command lookup prevents starting T3",
              stopped.is_set() and result == "ConnectError: Stopped, so nothing was sent." and not process.run.called)
        stopped.clear()
        receipt = a.send(row, text, cancelled=stopped.is_set)
        args, options = process.run.call_args
        check("an uninterrupted reply goes once through stdin and returns its receipt",
              process.run.call_count == 1 and receipt["id"] == "m1"
              and args == ([command, "thread", "send", row["id"], "-", "--json"],)
              and options["input"] == text.encode() and text not in options["env"].values())


def new_cancellation():
    """A rejected title option is safe to retry only while the request is live."""
    from unittest.mock import patch
    a, text = T.T3Adapter(str(HOME)), "Check the draft"
    project = dict(id="p1", title="Project", defaultModelSelection=dict(instanceId="codex", model="gpt-6.3"))
    for at in ("lookup", "refusal", None):
        stopped, sent = threading.Event(), []
        shell = dict(projects=[project], threads=[])

        def lookup():
            if at == "lookup":
                stopped.set()
            return "fixture"

        def run(command, **options):
            if "--generate-title" in command:
                if at == "refusal":
                    stopped.set()
                return SimpleNamespace(returncode=1, stdout=b"", stderr=b"unknown flag: --generate-title")
            sent.append((command, options["input"]))
            shell["threads"].append(thread("fresh", "New thread", 0))
            return SimpleNamespace(returncode=0, stdout=b'{"threadId":"fresh","projectId":"p1","runId":"r1"}')

        with patch.object(a, "_runtime", return_value=dict(port=12, pid=17, version="0.1.18")), patch.object(a, "_shell", return_value=shell), \
                patch.object(a, "_get", return_value=transcript("fresh", [("user_message", text)])), \
                patch.object(a, "available", return_value=True), patch.object(a, "_command", lookup), \
                patch.object(T, "subprocess") as process:
            process.run.side_effect = run
            result = says(lambda: a.new(text, cwd="p1", cancelled=stopped.is_set))
        if at:
            check(f"Stop at T3 {at} prevents the new prompt",
                  stopped.is_set() and str(result).startswith("ConnectError: Stopped") and not sent
                  and process.run.call_count == int(at == "refusal"))
        else:
            check("an older T3 accepts the prompt once without the unsupported option",
                  process.run.call_count == 2 and sent == [(["fixture", "thread", "start", "p1", "-", "--title", "New thread", "--json"], text.encode())]
                  and result["id"] == "fresh" and result["receipt"]["text"] == text)


def provider_and_receipts():
    """The provider instance owns the thread. A model name or a receipt for another target cannot stand in for it."""
    from unittest.mock import patch
    ad, calls = T.T3Adapter(str(HOME)), []
    decoy = thread("d", "Hermes", 0, modelSelection=dict(instanceId="codex", model="hermes-3"))
    target = thread("h", "Invoices", 40, modelSelection=dict(instanceId="hermesAgent", model="team/model"))
    shell = dict(threads=[decoy], projects=W.projects)
    ad._runtime = lambda: dict(port=12, pid=17, version="0.1.18")
    ad._shell = lambda old=0: shell
    reply = dict(threadId="new", projectId="p1", runId="run")
    ad._t3 = lambda *args, **kw: calls.append(args) or reply
    check("a Codex model called hermes-3 is not Hermes", ad.list()[0]["by"] == "codex" and
          "Pick it once" in says(lambda: ad.new("Check", cwd="p1", model="Hermes")) and not calls)
    shell["threads"].append(target)
    for provider in ("hermes", "HermesAgent", "hermes-agent", "hermes_agent"):
        target["modelSelection"]["instanceId"] = provider
        row = next(r for r in ad.list() if r["id"] == "h")
        launched = with_launch(ad, shell, lambda: ad.new("Check", cwd="p1", model="Hermes Agent"))
        check(f"{provider}: exact provider and model for the new thread", row["by"] == launched["by"] == "hermes"
              and calls[-1][-4:] == ("--provider", provider, "--model", "team/model"))
    n = len(calls)
    target["modelSelection"]["instanceId"] = "hermes"
    check("a different Hermes instance cannot receive this send", "changed" in says(lambda: ad.send(row, "Check")) and len(calls) == n)
    target["pendingRuntimeRequest"] = dict(id="q1", kind="user_input")
    ad._get = lambda path: transcript("h", [("user_input_request", question("q1", "Red", "Blue"))])
    row = next(r for r in ad.list() if r["id"] == "h")
    target["pendingRuntimeRequest"]["id"] = "q2"
    check("a replacement question cannot receive an old answer", "changed" in says(lambda: ad.send(row, "Red")) and len(calls) == n)
    target["pendingRuntimeRequest"]["id"] = "q1"
    reply = dict(threadId="h", requestId="q1", delivery="answered")
    check("Stop during the final read prevents the send", "Stopped" in says(lambda: ad.send(row, "Red", cancelled=lambda: True)) and len(calls) == n)
    target["pendingRuntimeRequest"]["userOnly"] = True
    check("a user-only question stays in T3", "changed" in says(lambda: ad.send(row, "Red")) and len(calls) == n)
    target["pendingRuntimeRequest"].pop("userOnly")
    check("an answer for this question needs no message id", ad.send(row, "Red")["text"] == "Red")
    reply["requestId"] = "q2"
    check("an answer to a different question is unverified", "could not verify" in says(lambda: ad.send(row, "Red")))
    row = ad.list()[0]
    for reply in (dict(threadId="h", messageId="m"), dict(threadId="d"), dict(threadId="d", delivery="answered", requestId="q1"),
                  dict(threadId="d", messageId="m", delivery="queued")):
        n = len(calls)
        check("a mismatched send receipt is not retried", "could not verify" in says(lambda: ad.send(row, "Red")) and len(calls) == n + 1)
    reply = dict(threadId="d", messageId="m2", runId="r2", delivery="queued")
    receipt = ad.send(row, "Red")
    older = dict(role="user", client="m1", text="Red", at=time.time())
    check("same text with a different message id is not our delivery", ad._mine(row, receipt, [older])[0] == -1)
    for reply in (dict(projectId="p2", threadId="new"), dict(projectId="p1", threadId=""), {}):
        n = len(calls)
        check("a mismatched launch receipt is not retried", "could not verify" in says(lambda: ad.new("Check", cwd="p1")) and len(calls) == n + 1)
    del ad._t3
    ad.available = lambda: True
    for failure in (b"Error: Could not reach server", b"Error: Unknown flag --something-else", b""):
        result = SimpleNamespace(returncode=int(bool(failure)), stderr=failure, stdout=b'[]')
        with patch.object(T.subprocess, "run", return_value=result) as run:
            outcome = says(lambda: ad.new("Check", cwd="p1"))
            check("a lost or malformed result cannot retry or offer a later send", outcome.startswith("ConnectError:") and
                  "could not verify" in outcome and run.call_count == 1, outcome)


def receipt_turns():
    """The desktop can send another message while TerpPilot is waiting for a reply."""
    ad = T.T3Adapter(str(HOME))
    target = thread("one", "Lamp", 3, status="running")
    ad._shell = lambda: dict(projects=W.projects, threads=[target])
    ad._runtime = lambda: {}
    ad._t3 = lambda *args, **kw: dict(threadId="one", messageId="m1", runId="r1", delivery="queued")
    row = ad.list()[0]
    receipt = json.loads(json.dumps(ad.send(row, "Check the lamp")))
    doc = transcript("one", [("user_message", "Check the lamp"), ("assistant_message", "Lamp is off"),
                             ("user_message", "What about the hall?"), ("assistant_message", "Hall is on")])
    ad._get = lambda path: doc
    first, answer, second, later = doc["items"]
    first["visibility"] = "inherited"
    check("a parent's matching ID does not acknowledge a queued message", ad.landed(row, receipt) == "queued")
    first.update(visibility="local", sourceThreadId="parent")
    check("a mismatched source does not acknowledge it either", ad.landed(row, receipt) == "queued")
    first.update(sourceThreadId="one")
    first["item"]["runId"] = None
    check("a queue entry with no assigned run is still pending", ad.landed(row, receipt) == "queued")
    first["item"]["runId"] = "r1"
    target.update(status="completed", latestRunId="r3")
    check("a resumed send gets its own reply even after another client wrote in the same thread",
          receipt["runId"] == "r1" and ad.landed(row, receipt) == "landed"
          and ad.answer(row, receipt) == dict(seen=True, done=True, text="Lamp is off")
          and ad._mine(row, receipt)[1][-1]["role"] == "user")
    legacy = dict(receipt)
    del legacy["runId"]
    check("an older receipt recovers the run only by its unique native message", ad.answer(row, legacy)["text"] == "Lamp is off")
    check("a mismatched run cannot acknowledge this message",
          "which run" in says(lambda: ad.landed(row, dict(receipt, runId="r3"))))
    doc["items"] = [first, dict(first), later]
    check("duplicate local IDs are ambiguous", "which run" in says(lambda: ad.landed(row, receipt)))
    doc["items"] = [first, dict(answer, visibility="inherited"), later, second, dict(answer)]
    check("inherited, unrelated and post-boundary answers cannot stand in", ad.answer(row, receipt)["text"] == "")
    doc["items"] = [first, *[dict(answer) for _ in range(1500)], answer]
    check("the native anchor survives long transcripts", ad.answer(row, receipt)["text"] == "Lamp is off")
    doc["items"] = [dict(first, item=dict(first["item"], messageId=None))]
    check("same words without a message ID never prove delivery", not ad.landed(row, receipt))


def question_receipts():
    ad, sent = T.T3Adapter(str(HOME)), []
    ask = dict(id="q1", kind="user_input", blocking=True)
    target = thread("one", "Lamp", 3, pendingRuntimeRequest=ask)
    ad._shell = lambda: dict(projects=W.projects, threads=[target])
    ad._runtime = lambda: {}
    ad._t3 = lambda *args, **kw: sent.append(kw["text"]) or dict(threadId="one", requestId="q1", delivery="answered")
    doc = transcript("one", [("user_message", "Red"), ("assistant_message", "Earlier"),
                             ("user_input_request", question("q1", "Red", "Blue"))])
    ad._get = lambda path: doc
    row = ad.list()[0]
    send = lambda text="Red", **kw: ad.send(row, text, sender=agents.ME, note=agents.NOTE, **kw)
    receipt = json.loads(json.dumps(send()))
    check("a verified fixed choice receives exactly the option, with the request and run in its receipt",
          sent == ["Red"] and receipt["requestId"] == "q1" and receipt["runId"] == "r1" and receipt["id"] is None)
    entry = doc["items"][-1]
    item = entry["item"]
    item.update(status="completed")
    target["pendingRuntimeRequest"] = None
    doc["items"].extend(transcript("one", [("assistant_message", "Now red"), ("user_message", "Next"),
                                            ("assistant_message", "Different")])["items"])
    check("question acknowledgement survives a reload without an echoed user message",
          ad.landed(row, receipt) == "landed" and ad.answer(row, receipt)["text"] == "Now red")
    entry["visibility"] = "inherited"
    check("an older user message with the same words cannot acknowledge the question", not ad.landed(row, receipt))
    entry["visibility"] = "local"
    del doc["items"][3:]
    target["pendingRuntimeRequest"] = ask
    check("resolved questions cannot receive a second answer", "answer that question" in says(send) and len(sent) == 1)
    item["status"] = "waiting"
    choice = item["questions"][0]
    check("a non-option never becomes a fixed choice", "answer that question" in says(lambda: send("Purple")) and len(sent) == 1)
    choice["options"].append(dict(label="Red", value="other"))
    check("ambiguous option labels stay in T3", "answer that question" in says(send) and len(sent) == 1)
    choice["options"].pop()
    choice["allowCustomAnswer"] = True
    send("Try purple")
    check("a free response retains its sender", sent[-1] == T.frame_text("Try purple", agents.ME, agents.NOTE))
    for kind in ("command_execution", "approval", None):
        ask["kind"] = kind
        check(f"{kind!r} cannot take a voice choice", "handle that request" in says(
              lambda: ad.send(ad.list()[0], "Red")) and len(sent) == 2)
    ask["kind"] = "user_input"
    item["type"] = "approval_request"
    check("a shell question cannot override a transcript permission", "answer that question" in says(send) and len(sent) == 2)
    item["type"] = "user_input_request"
    target.update(activeRunId="new-run")
    check("a different active run cannot take a voice choice", "changed" in says(send) and len(sent) == 2)
    target.pop("activeRunId")
    ad._get = lambda path: ask.update(id="replacement") or doc
    check("replacement while reading options stops the send", "changed" in says(send) and len(sent) == 2)
    ask["id"] = "q1"
    stopped = threading.Event()
    ad._get = lambda path: stopped.set() or doc
    check("Stop during the extra question read still wins", "Stopped" in says(lambda: send(cancelled=stopped.is_set))
          and len(sent) == 2)


def custom_providers():
    """A display name never identifies the ACP process, and no private configuration enters a row."""
    from unittest.mock import patch
    ad, calls = T.T3Adapter(str(HOME)), []
    ad._runtime = lambda: dict(port=12, pid=17, version="0.1.18")
    instance = "acpRegistry_hermes_agent"
    cfg = dict(source="local", commandPath="C:/private-folder/hermes-acp.exe", commandArgs=[])
    entry = dict(driver="acpRegistry", enabled=True, displayName="Hermes Agent", config=cfg, environment=[dict(name="TEST", value="sensitive")])
    instances = {instance: entry}
    settings = lambda: json.dumps(dict(providerInstances=instances)).encode()
    choice = dict(instanceId=instance, model="team/model")
    shell = dict(threads=[thread("h", "Tidy", 30, modelSelection=choice), thread("d", "Hermes", 1)],
                 projects=[dict(W.projects[0], defaultModelSelection=choice)])
    ad._shell = lambda old=0: shell
    ad._t3 = lambda *args, **kw: calls.append(args) or dict(projectId="p1", threadId="new", runId="run")
    with patch.object(T.link_files, "read", side_effect=lambda path: settings()) as read:
        rows = ad.list()
        row = next(r for r in rows if r["id"] == "h")
        check("one provider read for the whole list, with no settings retained", row["by"] == "hermes" and
              read.call_count == 1 and read.call_args.args == (HOME / "userdata" / "settings.json",) and
              all(s not in repr((rows, vars(ad))) for s in ("private-folder", "sensitive")))
        key = ad.launch_key("p1")
        check("Hermes as project default is still Hermes", key[0] == "hermes" and
              with_launch(ad, shell, lambda: ad.new("Ask", cwd="p1", expected_provider=key))["by"] == "hermes" and "--provider" not in calls[-1])
        check("explicit Hermes keeps the custom instance", with_launch(ad, shell, lambda: ad.new("Ask", cwd="p1", model="Hermes"))["by"] == "hermes"
              and calls[-1][-4:] == ("--provider", instance, "--model", "team/model"))
        n = len(calls)
        def stale():
            return "changed" in says(lambda: ad.send(row, "Ask")) and "changed" in says(
                lambda: ad.new("Ask", cwd="p1", expected_provider=key)) and len(calls) == n
        ad._home = str(HOME / "other")
        check("switching T3 homes invalidates both operations", stale())
        ad._home = str(HOME)
        cfg.update(commandPath="C:/team/hermes.exe", commandArgs=["acp"])
        check("hermes acp is valid but needs a new selection", ad.launch_key("p1", "Hermes")[0] == "hermes" and stale())
        for bad in (dict(commandPath="C:/tools/python.exe"), dict(commandPath="hermes-acp.exe", commandArgs=["acp"]),
                    dict(commandArgs=[]), dict(commandArgs=["acp", "--other"]), dict(source="remote")):
            entry["config"] = dict(cfg, **bad)
            check("a false ACP match cannot select Hermes", ad.launch_key("p1")[0] != "hermes" and
                  "Pick it once" in says(lambda: ad.new("Ask", cwd="p1", model="Hermes")) and len(calls) == n, bad)
        entry.update(config=cfg, enabled=False)
        disabled = next(r for r in ad.list() if r["id"] == "h")
        check("disabling an instance does not erase the Hermes privacy label", disabled["by"] == "hermes"
              and "changed" in says(lambda: ad.send(disabled, "Ask")) and len(calls) == n)
        check("a disabled instance cannot receive a send or launch", "changed" in says(lambda: ad.send(row, "Ask")) and
              "disabled" in says(lambda: ad.new("Ask", cwd="p1")) and len(calls) == n)
        entry.update(config=dict(cfg, commandPath="python.exe"), enabled=True)
        choice["instanceId"] = "hermes"
        instances["hermes"] = entry
        check("configured executable overrides a built-in alias", not next(r for r in ad.list() if r["id"] == "h")["by"]
              and "Pick it once" in says(lambda: ad.new("Ask", cwd="p1", model="Hermes")) and len(calls) == n)
        read.side_effect = None
        for malformed in (b'{"providerInstances":{},"providerInstances":{}}', b'{"providerInstances":[]}', b'{"providerInstances":{"hermes":{}}}', b'broken-sensitive'):
            read.return_value = malformed
            check("broken settings cannot fall back to an alias or disclose content", all(
                says(f) == "ConnectError: t3: I could not verify the local provider settings" for f in (ad.list, lambda: ad.new("Ask", cwd="p1"))) and len(calls) == n)
        read.return_value = b'{}'
        check("without an override the built-in ID is valid", ad.launch_key("p1")[0] == "hermes")
        # T3 can write the project setting without updating the legacy shell row.
        shell["threads"] = []
        selected = dict(instanceId=instance, model="team/model")
        local = dict(defaultModelSelection=selected)
        root = dict(providerInstances={instance: dict(entry, config=cfg)}, projectSettingsFolded=True,
                    projectSettingsOverrides={"p1": local}, defaultModelSelection=dict(instanceId="codex", model="env"))
        read.side_effect = lambda path: json.dumps(root).encode()
        legacy = shell["projects"][0]["defaultModelSelection"] = dict(instanceId="claudeAgent", model="opus")
        key = ad.launch_key("p1")
        for want in (None, "Hermes"):
            launched = with_launch(ad, shell, lambda: ad.new("Check", cwd="p1", model=want, expected_provider=key))
            check("project settings win on the first thread, even before a recent selection",
                  key[0] == launched["by"] == "hermes" and calls[-1][-4:] == ("--provider", instance, "--model", "team/model"))
        n = len(calls)
        selected.update(model="different")
        check("changed project setting revokes approval", "changed" in says(
              lambda: ad.new("Check", cwd="p1", expected_provider=key)) and len(calls) == n)
        selected.update(model="team/model")
        local["providerInstances"] = {instance: dict(enabled=False)}
        shell["threads"].append(thread("h", "Tidy", 1, modelSelection=selected))
        disabled = ad.list()[0]
        check("project-disabled Hermes keeps its badge and privacy rule, including after refresh",
              disabled["by"] == "hermes" and "changed" in says(lambda: ad.send(disabled, "Check")) and len(calls) == n)
        shell["threads"].clear()
        check("a project-disabled provider receives nothing", "disabled" in says(lambda: ad.new("Check", cwd="p1"))
              and len(calls) == n)
        del local["providerInstances"]
        root["providerModelPreferences"] = {instance: dict(hiddenModels=["team/model"])}
        check("a hidden catalog model is not launched", "visible model" in says(lambda: ad.new("Check", cwd="p1"))
              and len(calls) == n)
        shell["threads"] = [thread("prior", "Prior", 5, project="p2", modelSelection=selected)]
        local["defaultModelSelection"] = root["defaultModelSelection"]
        check("requesting Hermes cannot select a hidden model from another project", "visible model" in says(
              lambda: ad.new("Check", cwd="p1", model="Hermes")) and len(calls) == n)
        local["defaultModelSelection"] = selected
        shell["threads"].append(thread("visible", "Plain", 10, modelSelection=root["defaultModelSelection"]))
        check("a hidden unused default does not block a named visible model", ad.launch_key("p1", "Codex")[0] == "codex")
        for custom in ("team/model", dict(slug="team/model", name="Team")):
            cfg["customModels"] = [custom]
            check("T3 keeps custom slugs selectable when hidden in the catalog", ad.launch_key("p1")[0] == "hermes")
        del cfg["customModels"], root["providerModelPreferences"]
        selected["options"] = [dict(id="effort", value="high")]
        launch = ad.launch_key("p1")
        check("T3 applies options privately", not ad._selection("p1", "Hermes", shell)[0] and "effort" not in repr(launch))
        selected["options"][0]["value"] = "low"
        check("a changed option needs a new choice", launch != ad.launch_key("p1"))
        root["fallbackModelSelection"] = legacy
        check("settings never go on the command line to work around a possible fallback", "fallback" in says(
              lambda: ad.new("Check", cwd="p1")) and len(calls) == n)
        del selected["options"], root["fallbackModelSelection"]
        local["defaultModelSelection"] = None
        check("an explicit empty default does not inherit from the environment", "Choose" in says(
              lambda: ad.new("Check", cwd="p1")) and len(calls) == n)
        check("a cleared default prevents implicit fallback but still accepts an explicit choice",
              ad.launch_key("p1", "Hermes")[0] == "hermes")
        shell["threads"] = []
        local.clear()
        check("migrated projects inherit the environment, ignoring stale legacy fields", ad.launch_key("p1")[0] == "codex")
        root["projectSettingsFolded"] = False
        check("unmigrated project uses its own legacy selection before the environment", ad.launch_key("p1")[0] == "claude")
        root["fallbackModelSelection"] = selected
        launched = with_launch(ad, shell, lambda: ad.new("Check", cwd="p1"))
        check("no automatic usage fallback to a different provider after choosing a default",
              launched["by"] == "claude" and calls[-1][-4:] == ("--provider", legacy["instanceId"], "--model", legacy["model"]))

    if os.name == "nt":
        with patch.object(T.os.path, "isfile", side_effect=lambda path: path.endswith("t3.exe")), patch(
                "builtins.open", side_effect=AssertionError("the binary is not a desktop shim")):
            ok = ad.available() and ad._command() == str(HOME / "bin" / "t3.exe") and not ad._window()
        check("standalone t3.exe supports the CLI without pretending to be the desktop app", ok)
        with patch.object(T.os.path, "isfile", return_value=True):
            check("the desktop T3 command wins when both exist", ad._command() == str(HOME / "bin" / "t3.cmd"))


def launch_preflight():
    """Project approval belongs to one server and project, including when an older CLI rejects a title flag."""
    ad, calls, reads = T.T3Adapter(str(HOME)), [], []
    runtime = dict(port=12, pid=17, version="0.1.18")
    ad._runtime = lambda: dict(runtime)
    project = dict(W.projects[0], defaultModelSelection=dict(instanceId="hermesAgent", model="team/model"))
    shell = dict(projects=[project], threads=[thread("d", "Hermes", 0, modelSelection=dict(instanceId="other-hermes", model="Hermes-3"))])
    ad._get = lambda path: reads.append(path) or json.loads(json.dumps(shell))
    ad._t3 = lambda *args, **kw: calls.append(args) or dict(projectId="p1", threadId="new", runId="run")
    key = ad.runtime_key()
    where = ad.projects()[0]
    check("only the local runtime identifies a pending choice", key == (str(HOME), 12, 17, "0.1.18"))
    def launch(**kw):
        return ad.new("Check", cwd="p1", model="Hermes", expected_project=where, expected_runtime=key, **kw)
    project["title"] = "Changed"
    check("fresh project discovery bypasses the cache", ad.projects()[0] == where and ad.projects(fresh=True)[0]["title"] == "Changed")
    check("a renamed project needs a new choice", "project changed" in says(launch) and not calls)
    project["title"] = where["title"]
    shell["projects"].append(dict(project))
    check("a duplicated project ID is ambiguous", "ambiguous" in says(launch) and not calls)
    shell["projects"].pop()
    runtime["pid"] += 1
    check("a restarted runtime cannot inherit the choice", "restarted" in says(launch) and not calls)
    runtime["pid"] -= 1
    before = len(reads)
    check("Stop or privacy change during project lookup", "Stopped" in says(lambda: launch(cancelled=lambda: len(reads) > before)) and not calls)
    check("an exact project default works before its first Hermes thread", with_launch(ad, shell, launch)["by"] == "hermes" and
          calls[-1][-4:] == ("--provider", "hermesAgent", "--model", "team/model"))
    project["defaultModelSelection"] = dict(instanceId="codex", model="Hermes-3")
    check("a cached provider, misleading model and another instance cannot substitute", "Pick it once" in says(launch) and len(calls) == 1)
    for change in ("runtime", "project", "provider", "stop"):
        calls.clear()
        runtime["version"] = key[3]
        project.update(workspaceRoot=where["folder"], defaultModelSelection=dict(instanceId="hermes", model="team/model"))
        def older(*args, **kw):
            calls.append(args)
            if "--generate-title" in args:
                if change == "runtime": runtime["version"] = "new"
                if change == "project": project["workspaceRoot"] = "elsewhere"
                if change == "provider": project["defaultModelSelection"]["instanceId"] = "hermesAgent"
                raise T._NoGenerateTitle("old")
            return dict(projectId="p1", threadId="new", runId="run")
        ad._t3 = older
        outcome = says(lambda: launch(cancelled=lambda: change == "stop" and bool(calls)))
        check(f"{change} rechecked before a title fallback", len(calls) == 1 and isinstance(outcome, str) and
              outcome.startswith("ConnectError:"), outcome)


def bound_references():
    """Opening or resuming a receipt cannot redirect the subsequent read or reply."""
    ad, calls, reads = T.T3Adapter(str(HOME)), [], []
    ad._runtime = lambda: dict(port=12, pid=17, version="0.1.18")
    source = thread("one", "Original", 4)
    shell = dict(projects=[dict(W.projects[0])], threads=[source, dict(source, id="two")])
    ad._shell = lambda old=0: shell
    ad._t3 = lambda *args, **kw: calls.append(args) or dict(threadId="one", messageId="m1", runId="r1", delivery="started")
    ad._get = lambda path: reads.append(path) or transcript("one", [("user_message", "Hello")])
    row = json.loads(json.dumps(ad.list()[0]))
    receipt = json.loads(json.dumps(ad.send(row, "Hello")))
    check("saved identity survives a reload", ad.landed(row, receipt) == "landed" and ad.list()[0]["_binding"] == row["_binding"])
    check("a lookalike title cannot substitute a thread", "changed" in says(lambda: ad.send(dict(row, id="two"), "Hello"))
          and "recipient" in says(lambda: ad.landed(ad.list()[1], receipt)) and len(calls) == 1)
    n = len(reads)
    source["modelSelection"] = dict(instanceId="hermes", model="other")
    check("a changed provider invalidates reads, answers and monitoring before fetching text",
          all("changed" in says(f) for f in (lambda: ad.read(row), lambda: ad.answer(row, receipt), lambda: ad.marker(row))) and len(reads) == n)
    source["modelSelection"] = dict(instanceId="codex", model="gpt-6.3")
    source["title"] = "Generated"
    ad.can_read = lambda live: live["title"] == "Generated"
    check("an allowed generated title preserves reads but never inherits a send",
          ad.landed(row, receipt) == "landed" and "changed" in says(lambda: ad.send(row, "Hello")) and len(calls) == 1)
    source["title"] = "Private"
    check("privacy follows the live title", "private" in says(lambda: ad.read(row)))
    source["title"] = "Original"
    ad.can_read = None
    ad._get = lambda path: source.update(worktreePath="other") or transcript("one", [("assistant_message", "private text")])
    check("a move during a transcript read drops that result", "changed" in says(lambda: ad.read(row)))
    ad._t3 = lambda *args, **kw: calls.append(args) or dict(projectId="p1", threadId="new", runId="run")
    for change in (lambda t, doc: t.update(projectId="elsewhere"),
                   lambda t, doc: doc.update(threadId="one"),
                   lambda t, doc: doc["items"][0]["item"].update(runId="other"),
                   lambda t, doc: doc["items"][0]["item"].update(text="different")):
        n = len(calls)
        outcome = says(lambda: with_launch(ad, shell, lambda: ad.new("Check", cwd="p1"), change))
        check("a different launch result cannot verify or retry", "could not verify" in outcome and len(calls) == n + 1)


def connection():
    a = T.T3Adapter(str(HOME)); rows = {r["id"]: r for r in a.list()}
    check("a helper within a thread and one that is put away are not in the list", set(rows) == {"a1", "b2", "c3", "mcp:d4", "e5"}, list(rows))
    check("who works, who waits for him, who is done", [rows[i]["state"] for i in ("b2", "mcp:d4", "c3", "a1")] == [WORKING, NEEDS_YOU, DONE, IDLE], {i: r["state"] for i, r in rows.items()})
    check("the project, its folder, whose agent it is, and when he looked at it", rows["b2"]["place"] == "lamp-shop" and rows["b2"]["extra"].endswith("lamp-shop") and rows["b2"]["by"] == "claude" and rows["a1"]["by"] == "codex" and abs(time.time() - 5 - rows["a1"]["seen"]) < 9, rows["b2"])
    W.threads[5]["pendingRuntimeRequest"] = dict(id="q2"); check("its helper wants something of him: then the thread does", next(r for r in a.list() if r["id"] == "c3")["state"] == NEEDS_YOU); W.threads[5].pop("pendingRuntimeRequest")
    W.threads[2]["hasActionableProposedPlan"] = True; check("a plan that waits for his word", next(r for r in a.list() if r["id"] == "c3")["state"] == NEEDS_YOU)
    W.threads[2]["settledOverride"] = "settled"; check("not one that he has settled", next(r for r in a.list() if r["id"] == "c3")["state"] == IDLE); W.threads[2].pop("settledOverride"); W.threads[2].pop("hasActionableProposedPlan")
    issued = [c for c in W.calls if c[0][0] == "auth"]
    check("one sign-in for all of it, and that one can only read", len(issued) == 1 and issued[0][0][issued[0][0].index("--scope") + 1] == "orchestration:read" and "1h" in issued[0][0], issued)
    check("the address is this PC, whatever the app is told to use for others", len(W.asked) > 3)
    W.tokens = set(); calls = len(W.calls)
    check("he took access away: no retry, including a later poll, cached projects and a pending send",
          all("permission denied" in says(f) for f in (a.list, a.list, a.projects, lambda: a.send(rows["a1"], "Hello"))) and len(W.calls) == calls)
    a = T.T3Adapter(str(HOME)); a._ask = lambda *args: (403, b"")
    check("a forbidden read cannot issue a replacement session", all("permission denied" in says(a.list) for _ in range(2)) and len(W.calls) == calls + 1)
    a = T.T3Adapter(str(HOME)); check("after a restart he can connect again", len(a.list()) == 5)
    runtime(PORT, pid=2); a.list(); check("T3 Code was started again: a new sign-in", sum(c[0][0] == "auth" for c in W.calls) == 4)
    W.protocol = "3"; check("a version that speaks differently is told as that", "speaks differently" in says(a.list), says(a.list)); W.protocol = "2"
    msgs = a.read(rows["c3"]); check("what was said there, without what it only thought", [(m["role"], m["text"]) for m in msgs] == [("user", "What does the lamp cost?"), ("agent", "Nine dollars.")], msgs)
    check("a step that waits for his OK is no answer", a.read(rows["mcp:d4"])[-1]["role"] == "tools", a.read(rows["mcp:d4"]))
    check("a message cannot answer a permission request", "handle that request" in says(lambda: a.send(rows["mcp:d4"], "Yes")))
    pending = W.threads[3].pop("pendingRuntimeRequest")
    rows["mcp:d4"] = next(r for r in a.list() if r["id"] == "mcp:d4")

    nasty = 'Is 100% of %PATH% & "calc" ok?\nSecond line: ä ✓ ^ ! | > x'
    r = a.send(rows["mcp:d4"], nasty, sender="TerpPilot", note="for him"); args, text = W.calls[-1]
    check("his words go in to the letter, and never on the command line", nasty in text and "\r" not in text and args == ["thread", "send", "mcp:d4", "-"], (args, text))
    check("it is there, and by its right name", a.landed(rows["mcp:d4"], r) and a.read(rows["mcp:d4"])[-1]["sender"] == "TerpPilot", a.read(rows["mcp:d4"])[-1])
    W.threads[3]["pendingRuntimeRequest"] = pending
    rows["mcp:d4"] = next(r for r in a.list() if r["id"] == "mcp:d4")
    n = len(W.calls); check("an id that could be an order is refused before anything starts", "not the id" in says(lambda: a.send(dict(rows["a1"], id="x&calc"), "hi")) and len(W.calls) == n)
    check("a missing thread is detected before dispatch", says(lambda: a.send(dict(rows["a1"], id="gone"), "hi")) == "ConnectError: t3: that thread is gone" and len(W.calls) == n)

    c = a.new(nasty, title='What\'s "in" the readme & why? 100%', sender="TerpPilot", cwd=W.projects[0]["workspaceRoot"]); args = W.calls[-1][0]
    check("a new thread has a name of plain letters", args == ["thread", "start", "p1", "-", "--title", "What's in the readme why 100"] and c["title"] == "What's in the readme why 100" and nasty in W.calls[-1][1], args)
    check("new returns a verified live destination ready for send", c["receipt"]["id"] == "m1"
          and a.landed(c, c["receipt"]) == "landed" and a.landed(c, a.send(c, "Follow up")) == "landed")
    W.threads.pop(); a.new("Hello", cwd="p2"); args = W.calls[-1][0]
    check("a project without a model of its own: the one that he used there last", args[args.index("--provider") + 1:] == ["codex", "--model", "gpt-6.3"], args)
    W.threads.pop(); W.threads[3]["modelSelection"] = dict(instanceId="claudeAgent", model="opus[1m]"); a.new("Hello", cwd="p2"); check("also one with brackets in its name", W.calls[-1][0][-1] == "opus[1m]", W.calls[-1]); W.threads.pop()
    a.new("Call the bank about 12", cwd="p1"); args = W.calls[-1][0]; check("without a title T3 Code finds one, and nothing of the text stands on the command line", args == ["thread", "start", "p1", "-", "--title", "New thread", "--generate-title"], args); W.threads.pop()
    W.old = True; a.new("Hello", cwd="p1"); W.old = False; check("an older T3 Code that cannot do that", W.calls[-1][0] == ["thread", "start", "p1", "-", "--title", "New thread"], W.calls[-1]); W.threads.pop()
    for want, there in (("Opus", "opus[1m]"), ("Claude", "opus[1m]"), ("codex", "gpt-6.3"), ("GPT 6.3", "gpt-6.3"), ("gpt 6", "gpt-6.3")): a.new("Hello", title="x", cwd="p1", model=want); check(f"with {want}", W.calls[-1][0][-1] == there, W.calls[-1]); W.threads.pop()
    W.threads.append(thread("small", "Short notes", 0, modelSelection=dict(instanceId="codex", model="gpt-6.3-mini"))); a.list()
    for want, there in (("GPT 6.3", "gpt-6.3"), ("GPT 6.3 mini", "gpt-6.3-mini"), ("Codex", "gpt-6.3-mini")):
        a.new("Hello", cwd="p1", model=want); check(f"the exact model if he named it: {want}", W.calls[-1][0][-1] == there, W.calls[-1][0]); W.threads.pop()
    W.threads.pop()
    pick = lambda want, *used: a._model("p1", want, dict(threads=[thread(f"m{i}", "x", 10 * i, modelSelection=dict(instanceId=by, model=model)) for i, (by, model) in enumerate(used)]), {}, None)[1::2]
    for used, there in (((("work", "gpt-6.3-mini"), ("codex", "gpt-6.3"), ("work", "gpt-6.3")), ("work", "gpt-6.3")), ((("work", "gpt-6.3-mini"), ("codex", "gpt-6.3")), ("work", "gpt-6.3-mini"))):
        check("two providers: it stays with the one he used last", pick("GPT 6.3", *used) == there, pick("GPT 6.3", *used))
    for want in ("Codex GPT 6.3", "GPT 6.3 with Codex"):
        check(f"provider and model: {want}", pick(want, ("codex", "gpt-6.3-mini"), ("codex", "gpt-6.3")) == ("codex", "gpt-6.3"))
    check("the model after a namespace", pick("GPT 6.3", ("codex", "openai/gpt-6.3-mini"), ("codex", "openai/gpt-6.3")) == ("codex", "openai/gpt-6.3"))
    check("a provider alias beside the model", pick("Claude Opus", ("claudeAgent", "opus-mini"), ("claudeAgent", "opus")) == ("claudeAgent", "opus"))
    check("a provider alone keeps its latest choice", pick("Codex", ("codex", "gpt-6.3-mini"), ("codex", "codex")) == ("codex", "gpt-6.3-mini"))
    check("mini is not miniature", "Pick it once" in says(lambda: pick("GPT 6.3 mini", ("codex", "gpt-6.3-miniature"))))
    n = len(W.calls)
    for want in ("gemini", "gpt 3.6", "gpt 6.31", "gpt 3"): check(f"{want}, which he never used there: he is told, and nothing starts", "Pick it once in T3 Code" in says(lambda: a.new("Hello", title="x", cwd="p1", model=want)) and len(W.calls) == n)
    check("a folder that is no project", "no project" in says(lambda: a.new("Hello", cwd=str(HOME))))

    started, real = [], T.subprocess.Popen
    T.subprocess.Popen = lambda args, **k: started.append((args, k)) or real([sys.executable, "-c", ""], creationflags=0x08000000)
    try:
        a.show(rows["mcp:d4"]); check("a thread is opened by its link, in the program that the command belongs to", started[0][0] == [sys.executable, "t3code://threads/env-1/mcp%3Ad4"], started)
        a.close(); check("at the end the sign-in is given back", started[-1][0][1:] == ["auth", "session", "revoke", "sess1"], started[-1])
    finally: T.subprocess.Popen = real
    check("the key stands on no command line and in no file", not any("secret" in str(c) for c in W.calls) and not any(b"secret" in f.read_bytes() for f in HOME.rglob("*") if f.is_file()))
    (HOME / "userdata" / "server-runtime.json").rename(HOME / "gone.json"); check("not open is told as that", says(a.list) == "NotOpen: t3: T3 Code is not open" and says(lambda: a.send(rows["a1"], "hi")).startswith("NotOpen"), says(a.list)); (HOME / "gone.json").rename(HOME / "userdata" / "server-runtime.json")
    runtime(1); check("the file is left from last time, and nobody listens there", says(a.list).startswith(("NotOpen", "ConnectError")), says(a.list)); runtime(PORT)
    check("without T3 Code on this PC nothing is started for it", says(T.T3Adapter(str(HOME / "none")).list) == "NotOpen: t3: T3 Code is not open")


# ---- what he says ---------------------------------------------------------
class Glass:
    """The window of T3 Code."""
    app = "T3 Code (Nightly).exe"; text = ""

    def __init__(self, at="a1"): self.at, self.url, self.hasty, self.looks = at, "", False, 0
    def read(self): assert not self.hasty, "nothing is read while he is still speaking"; self.looks += 1; self.url = f"t3code://app/#/env-1/{self.at}" if self.at else "t3code://app/#/draft/77"; return self


def made(said="", yes=False, at="a1"):
    a, h, apps = agents_test.made(said, yes); ad = T.T3Adapter(str(HOME)); g = Glass(at)
    apps["t3"] = ad; a.hub = Hub(apps); h.desktop = SimpleNamespace(open=lambda name: opened.append(name) or g)
    def there(id): g.at = id; W.visits += 1; next(t for t in W.threads if t["id"] == id)["lastVisitedAt"] = iso(-W.visits)       # T3 Code notes that by itself
    def show(conv): shown.append(conv["id"]); threading.Timer(.15, there, [conv["id"]]).start()
    ad.show, opened, shown = show, [], []; a.look(); return a, h, g, opened, shown


def quick(a, text, window): a.host.asked = reflex.smooth(text); return a.quick(reflex.plain(a.host.asked), window)


def places():
    a, h, g, opened, shown = made(); other = SimpleNamespace(app="Code.exe", url="", text="")
    def goes(text, to, window=None):
        t = time.perf_counter(); g.hasty = True; s = quick(a, text, window or g); g.hasty = False; ms = 1000 * (time.perf_counter() - t); shown.clear(); said = s and says(lambda: a.serve(s, window or g))
        check(f'"{text}"', (shown or [None]) == [to] and said is None and ms < 150 and (g.at == to if to else True), (s, said, shown, round(ms)))
    goes("open the price list thread", "c3"); goes("go back to the other thread", "a1"); goes("okay switch to the other one please", "c3"); goes("take me to the thread before that one", "b2"); goes("go back to the other one", "c3")
    goes("open the login page thread", "a1"); goes("open the firefox menu thread", "b2"); goes("jump back to the thread I was in", "a1"); goes("go back to the last thread", "b2"); goes("go back to where I was before", "a1")
    goes("go to the thread that's waiting for me", "mcp:d4"); goes("switch to the firefox one", "b2"); goes("show me the thread that is done", "c3")
    goes("open the login page thread in T3 Code", "a1", other); goes("go to login page in T3 Code", "a1", other); check("from another window T3 Code comes up first", opened[-2:] == ["T3 Code"] * 2, opened)
    for text, window in (("open the price list thread", other), ("go back to the other thread", other), ("open settings", g), ("open settings in t3 code", g), ("open t3 code", g), ("open the banana thread", g), ("go back", g), ("open the price list thread and tell it to stop", g), ("open the thread", g),
                         ("open login page in Chrome", g), ("go to login page in the browser", g), ("open login page", g), ("show me the other one", g), ("open the one that's done", g), ("open claude", g), ("open claude in t3 code", g), ("switch back", other), ("go there", g), ("next thread", g)):
        check(f'"{text}" in {window.app} is not taken as that', quick(a, text, window) is None, quick(a, text, window))
    time.sleep(.2); g.at = "a1"; g.url = ""; goes("open the price list thread", "c3"); shown.clear(); check("it is open already: nothing is opened a second time", a.serve(quick(a, "open the price list thread", g), g) is None and not shown, shown); g.at = ""; g.url = "t3code://app/#/settings/general"; g.read = lambda: g
    check('"go back" from its settings: to the thread he was in', (s := quick(a, "go back", g)) and s["act"] == "go" and a.find(s["to"], window=g)["id"] == "c3", s); g.hasty = True; check("but nothing is read while he speaks", quick(a, "go back", g) is None); g.hasty = False; del g.read
    g.at = "a1"; g.url = ""; W.threads[4]["lastVisitedAt"] = W.threads[4]["latestUserMessageAt"] = iso(400); check("two that fit: he is asked which", "Which one in T3 Code: Login page, or Old login idea" in says(lambda: a.serve(dict(act="go", to="the login thread"), g)), says(lambda: a.serve(dict(act="go", to="the login thread"), g)))
    check("a chat of another app is not opened by its name", "in T3 Code or Tern only, not in Claude" in says(lambda: a.serve(dict(act="go", to="the video edit one in Claude"), g)))
    g.at = "a1"; g.url = ""; W.threads[2]["lastVisitedAt"] = iso(-999)
    for text in ("switch back", "go back a thread", "previous thread please", "open my last thread", "open the previous thread"): W.visits += 2000; g.at = "a1"; g.url = ""; next(t for t in W.threads if t["id"] == "a1")["lastVisitedAt"] = iso(-W.visits); goes(text, "c3")
    goes("open the waiting thread", "mcp:d4"); goes("switch to the one that's done", "c3")
    for title, project in (("Settings", "p1"), ("Spotify", "p1"), ("Claude pricing", "p1"), ("Billing pricing", "p2"), ("\u30ed\u30b0\u30a4\u30f3\u4fee\u6b63", "p1"), ("\u00dcber uns", "p1")): W.threads.append(thread("x" + title[:3], title, 90 + len(W.threads), project=project, modelSelection=dict(instanceId="claudeAgent" if title[0] == "B" else "codex", model="gpt-6.3")))
    a.look()
    for text in ("open settings", "open spotify", "go to settings", "open settings in t3 code"): check(f'"{text}" with a thread of that name', quick(a, text, g) is None, quick(a, text, g))
    goes("open the spotify thread", "xSpo"); goes("open the claude pricing thread", "xCla"); goes("open the billing pricing thread", "xBil"); goes("open the \u30ed\u30b0\u30a4\u30f3\u4fee\u6b63 thread", "x\u30ed\u30b0\u30a4"); goes("open the \u00fcber uns thread", "x\u00dcbe")
    W.threads[-1].update(title="Billing pricing"); a.look(); check("two of the same name: their projects tell them apart", "Billing pricing in weather notes, or the one in lamp-shop?" in says(lambda: a.find("the billing pricing thread")), says(lambda: a.find("the billing pricing thread"))); del W.threads[-6:]; a.look()
    a.hub["t3"].show = lambda conv: None; real, agents.undo.until = agents.undo.until, lambda what, wait, step: what(); check("it does not come up: he hears that, and not that it is open", says(lambda: a.serve(dict(act="go", to="price list"), g)) == "Trouble: Price list in T3 Code did not come up", says(lambda: a.serve(dict(act="go", to="price list"), g))); agents.undo.until = real

    a, h, g, *_ = made(at="c3"); h.terppilot = SimpleNamespace(window=g); check("this thread", a.find("this thread")["id"] == "c3", a.find("this thread")["title"])
    g.at = ""; g.url = ""; check("on the page of a new thread none is open, and the other one is the last he was in", "cannot see" in says(lambda: a.find("this thread")) and a.find("the other thread")["id"] == "c3", says(lambda: a.find("this thread")))
    check("the other chat in Claude is not one of T3 Code", "could not find" in says(lambda: a.find("the other chat in Claude")), says(lambda: a.find("the other chat in Claude")))
    check("the one that is ready for review is a name, and not how it stands", "could not find" in says(lambda: a.find("the chat that is ready for review")), says(lambda: a.find("the chat that is ready for review")))
    check("the Claude one in T3 Code", a.find("the menu one of Claude in T3 Code")["id"] == "b2"); check("Claude does not work in that one", "could not find 'price list' in T3 Code" in says(lambda: a.find("the Claude price list thread in T3 Code")), says(lambda: a.find("the Claude price list thread in T3 Code")))
    g.at = "b2"; g.url = ""; around = a.around(); check("the brain knows where he is and where he was", '"Fix the Firefox menu" is open' in around and "the other thread" in around, around)
    privacy.names.hides, real = lambda app, title="": "it" if "Login" in title else "", privacy.names.hides
    try: a.look(); check("one on his private list is in none of that", "Login" not in a.around() and "could not find" in says(lambda: a.find("the login page thread")) and a.find("the other thread")["id"] != "a1", a.around())
    finally: privacy.names.hides = real


def sharp():
    """"C#" is only "c" once its sign is gone, and that can be another thread, or none."""
    was = [t["title"] for t in W.threads[:2]]
    for titles, name, want in ((("C", "C#"), "C#", "b2"), (("C# parser", "Menu"), "C# parser", "a1"), (("C++", "C#"), "C#", "b2"), (("F# notes", "C# notes"), "C# notes", "b2")):
        for t, title in zip(W.threads, titles): t["title"] = title
        a, h, g, opened, shown = made(at="d4"); got = says(lambda: a.serve(quick(a, f"open the {name} thread", g) or dict(act="go", to=f"the {name} thread in T3 Code"), g))        # what the model gives for it
        check(f"open the {name} thread, among {titles[0]} and {titles[1]}", shown == [want] and got is None, (shown, got))
    for titles, want in ((("C#", "C"), "a1"), (("C", "C#"), "b2"), (("C", "Menu"), None)):          # both are in one project
        for t, title in zip(W.threads, titles): t["title"] = title
        a, h, g, *_ = made(at="d4"); got = says(lambda: a.find("the C# thread in lamp shop in T3 Code", window=g, first=True)["id"]); check(f"the C# thread in a project, among {titles[0]} and {titles[1]}", got == want if want else "could not find" in got, got)
    check("and the C thread in that project is C", a.find("the C thread in lamp shop in T3 Code", window=g, first=True)["id"] == "a1")
    for name in ("C#", "C++"):
        W.threads[1]["title"] = name
        for place in ("", " in lamp shop"):
            a, h, g, _, shown = made(f"Open the {name} thread{place}", at="d4")
            got = says(lambda: a.serve(dict(act="go", to=f"the C thread{place} in T3 Code"), g))
            check(f"A planner lost the sign in {name}{place}", shown == ["b2"] and got is None, (shown, got))
    project = W.projects[0]
    old_project = project["title"]
    try:
        W.threads[0]["title"] = "Login"
        for requested, available in (("C#", "C"), ("C++", "C#"), ("C", "C++"), ("C#", "C#")):
            project["title"] = available
            target = f"the Login thread in {requested}"
            a, h, g, *_ = made(f"Tell {target} to run the tests", yes=True, at="d4")
            n = len(W.calls)
            got = says(lambda: a.serve(dict(act="send", to=target + " in T3 Code", text="Run the tests"), g))
            sent = [args[2] for args, _ in W.calls[n:] if args[:2] == ["thread", "send"]]
            check(f"Project {requested} with only {available} available", sent == (["a1"] if requested == available else []), (sent, got))
    finally:
        project["title"] = old_project
    for t, title in zip(W.threads, was): t["title"] = title


def there():
    """"Go there": to the thread that was just spoken of, and only then."""
    a, h, g, opened, shown = made(); s = lambda text: a.serve(quick(a, text, g), g)
    def goes(text, to): shown.clear(); said = s(text); check(f'"{text}": there', shown == [to] and said is None, (shown, said))
    s("which threads in t3 code are waiting"); goes("go there", "mcp:d4"); s("which threads in t3 code are working"); goes("take me there please", "b2"); s("which threads in t3 code are waiting for me"); goes("open that thread", "mcp:d4")
    check("is it done yet: how that one stands", "waits for you" in s("is it done yet"), s("is it done yet")); check("one by its name", "Price list in T3 Code is done, since " in s("is the price list thread done yet"), s("is the price list thread done yet"))
    check("one that did nothing for a day", "Old login idea in T3 Code is not working. The last of it was" in s("what is the old login thread doing"), s("what is the old login thread doing")); check("one that works", "Fix Firefox menu in T3 Code is working" in s("hows the firefox thread going"), s("hows the firefox thread going"))
    g.at = "c3"; said = s("is this thread done yet"); check("just this thread, even when others are working", "Price list in T3 Code is done" in said and "Firefox" not in said, said)
    g.at = "a1"; said = s("is it done yet"); check("just that one after he went elsewhere", "Price list in T3 Code is done" in said and "Firefox" not in said, said)
    h.terppilot = SimpleNamespace(window=g); g.at = "c3"; said = s("what is this thread in t3 code doing"); check("this thread with the app named", "Price list in T3 Code is done" in said and "Firefox" not in said, said)
    g.at = "a1"; said = s("what is that thread in t3 code doing"); check("that thread with the app named", "Price list in T3 Code is done" in said and "Firefox" not in said, said)
    said = s("what is t3 code doing"); check("the app alone is still all of them", "Firefox" in said and "Nightly report" in said, said)
    g.at = ""; said = says(lambda: s("what is this thread in t3 code doing")); check("on the page of a new thread he is told that none is open", "cannot see which thread is open" in said and "Firefox" not in said, said); g.at = "a1"
    a.meant = None, 0.0; a.last.pop("t3", None); said = says(lambda: s("what is that thread in t3 code doing")); check("none was spoken of: he is asked which one", "which thread do you mean" in said and "Firefox" not in said, said)
    W.threads.append(thread("w1", "Plan this session", 90)); a.look(); said = s("hows the plan this session thread going"); check("one with \"this\" in its name goes by its name", "Plan this session in T3 Code is" in said, said); W.threads.pop(); a.look(); s("is the price list thread done yet")
    a.meant = a.meant[0], time.time() - 200; check("minutes later it can be anything", quick(a, "go there", g) is None and quick(a, "is it done yet", g) is None); a.about_these([1, 2]); check("two were named: neither", quick(a, "go there", g) is None)
    for text in ("is the banana thread done yet", "is the download done yet", "is it raining", "what is the thread doing"): check(f'"{text}" is not for here', quick(a, text, g) is None, quick(a, text, g))
    a.known = [x for x in a.known if x["app"] != "t3"]; other = SimpleNamespace(app="olk.exe", url="", text="")
    for text in ("which threads are done", "what are my threads doing", "is any thread waiting", "which chats are done", "which sessions are running"): check(f'"{text}" without T3 Code is about something else', quick(a, text, other) is None, quick(a, text, other))
    check("agents are agents", quick(a, "which agents are done", other))


def stands():
    W.talk["mcp:d4"] = [("user_message", "Send the report"), ("approval_request", None)]; a, h, g, *_ = made(); s = lambda text: a.serve(quick(a, text, g), g)
    check("which threads are working, in T3 Code", s("which threads in t3 code are working") == "One is working in T3 Code: Fix Firefox menu.", s("which threads in t3 code are working"))
    for at, how, omit in (("b2", "working", "Firefox"), ("mcp:d4", "waiting", "Nightly report"), ("c3", "done", "Price list")):
        g.at = at; said = s(f"which other threads in t3 code are {how}"); check(f"other threads that are {how}: leave out this one", "None" in said and omit not in said, said)
    g.at = "a1"; check("the one working is elsewhere", "Firefox" in s("which other threads in t3 code are working"))
    g.at = ""; said = s("which other threads in t3 code are working"); check("on the page of a new thread none is open, and none is left out", "Firefox" in said, said)
    g.read = lambda: SimpleNamespace(url=""); said = says(lambda: s("which other threads in t3 code are working")); check("nobody can tell which one is open: he is told", "cannot see which thread is open" in said, said); del g.read
    g.at = "b2"; codex = a.hub.apps["codex"].rows; codex.append(("b2", "Same number", WORKING, 0, "")); said = s("which other agents are working"); check("one with the same id in another app stays", "Same number" in said and "Firefox" not in said, said); codex.pop()
    real, a.overview = a.overview, lambda *x, **k: (real(*x, **k)[0], ["I could only check some sessions in T3 Code"]); said = s("which other threads in t3 code are working"); check("a short list never says that there is none", said == "I could only check some sessions in T3 Code.", said); a.overview = real
    # The open thread can change while the list or a waiting question is read.
    def switched(*args, **kw):
        answer = real(*args, **kw)
        g.at = "b2"
        return answer
    g.at, a.overview = "a1", switched
    try:
        said = s("which other threads in t3 code are working")
        check("he switched while checking the list", "None" in said and "Firefox" not in said, said)
    finally: a.overview = real
    def reading(r):
        g.at = r["id"]
        return "It asks: Print the draft?"
    ask, a.asks = a.asks, reading
    try:
        said = says(lambda: s("which other threads in t3 code are waiting"))
        check("he switched to the question while checking", "changed" in said and "Print" not in said and a.that_one(True) is None, said)
    finally: a.asks = ask
    row = next(r for app in a.known if app["app"] == "t3" for r in app["rows"] if r["id"] == "mcp:d4")
    key = ("t3", row["id"])
    a.answers[key] = dict(conv=row, text="Synthetic unseen answer", at=time.time(), pos=0, heard=False, told=0.0)
    try:
        said = s("which other threads in t3 code are waiting")
        check("the excluded thread's answer stays unheard", "Nightly" not in said and "Synthetic" not in said and not a.answers[key]["heard"], said)
        said = s("which threads in t3 code are waiting")
        check("the ordinary question still hears it", "Synthetic unseen answer" in said and a.answers[key]["heard"], said)
    finally:
        a.answers.pop(key)
        a.latest = None
        g.at = "b2"
    check("which threads are done", "Price list in T3 Code" in s("which threads are done") and "Research" in s("which threads are done"), s("which threads are done"))
    check("who waits: with what it wants", "Nightly report in T3 Code: It wants your OK for a step there." in s("who's waiting for me"), s("who's waiting for me"))
    W.threads.append(thread("m6", "Draw the map", 5000, status="running")); a.hub["t3"]._last = 0.0, None
    for at in ("a1", "m6", "b2"): g.at = at; said = s("what is the newest working t3 code thread doing"); check(f"the newest one that works, with {at} open", "Firefox" in said and "map" not in said, said)
    check("to go there it is still not the one that is open", a.find("the newest working thread in T3 Code", window=g, first=True)["id"] == "m6"); W.threads.pop(); a.hub["t3"]._last = 0.0, None
    check("how are my threads: in one sentence", "waiting for you" in s("what are my threads doing"), s("what are my threads doing"))
    a.hub.apps["codex"].rows.append(("x9", "The same as T3 shows", IDLE, 5, "")); real = a.hub.apps["codex"].list; a.hub.apps["codex"].list = lambda limit=20: [dict(r, kind="T3 Code" if r["id"] == "x9" else "cli") for r in real(limit)]
    check("what Codex does for T3 Code stands there once and not twice", "x9" not in {r["id"] for x in a.look() for r in x["rows"]}); (HOME / "userdata" / "server-runtime.json").rename(HOME / "gone.json")
    check("while T3 Code is closed it is in Codex's list", "x9" in {r["id"] for x in a.look() for r in x["rows"]}); (HOME / "gone.json").rename(HOME / "userdata" / "server-runtime.json"); a.look()
    W.visits += 1; next(t for t in W.threads if t["id"] == "a1")["lastVisitedAt"] = iso(-W.visits); a.look(); row = {r["id"]: r for x in a.known if x["app"] == "t3" for r in x["rows"]}; pid, agents.psutil.Process = agents.psutil.Process, lambda n: SimpleNamespace(name=lambda: "T3 Code.exe")
    try: check("T3 Code is in front: only the thread that is open there is in front of him", a.front(max(row.values(), key=lambda r: r["seen"])) and not a.front(row["mcp:d4"]))
    finally: agents.psutil.Process = pid
    check("a click on it in the list opens that thread", (a.hub["t3"].__dict__.update(show=lambda conv: setattr(g, "at", conv["id"])), a.clicked(dict(do="open", app="T3 Code", id="c3")))[1] is None and g.at == "c3", h.pushed[-1])
    a.clicked(dict(do="open", app="T3 Code", id="nope")); check("one that is gone: he is told", h.pushed[-1].get("do") == "trouble" and "gone" in h.pushed[-1]["why"], h.pushed[-1])
    for said, want in (("open tea three code", "open T3 Code"), ("ask t 3 code what broke", "ask T3 Code what broke"), ("a tree code", "a tree code")): check(f'heard as "{said}"', words.names(said) == want if hasattr(words, "names") else True)


def sends():
    sent = lambda: [c for c in W.calls if c[0][:2] == ["thread", "send"]]
    # The permission was handled in T3. This thread now has a plan to review.
    W.threads[3].update(pendingRuntimeRequest=None, hasActionableProposedPlan=True)
    # he clicked on another thread after the last look: "this" is the one that he sees now
    a, h, g, *_ = made("tell this thread in t3 code to run the tests", at="a1"); g.read(); g.at = "c3"; a.serve(dict(act="send", to="this thread in T3 Code", text="Run the tests"), g); check("this thread is the one that is open now", sent()[-1][0][2] == "c3", sent()[-1])
    n, late = len(sent()), a.hub.list; a.hub.list = lambda **k: [dict(x, ok=False, why="it did not answer in time") if x["app"] == "t3" else x for x in late(**k)]
    for to in ("the other thread", "this thread in T3 Code", "the thread in T3 Code that is waiting"):
        why = says(lambda: a.serve(dict(act="send", to=to, text="Run the tests"), g))
        after = len(sent())
        check(f"T3 Code does not answer: nothing goes to {to}", "did not answer in time" in why and after == n,
              dict(reply=why, sends_before=n, sends_after=after))
    # the window cannot be read, so nobody knows which one is open: not the one from before
    a, h, g, *_ = made("tell this thread in t3 code to run the tests", at="a1"); g.read(); n = len(sent()); g.read = lambda: 1 / 0
    for to in ("this thread in T3 Code", "the other thread in T3 Code"): check(f"the window cannot be read: nothing goes to {to}", "cannot see which" in says(lambda: a.serve(dict(act="send", to=to, text="Run the tests"), g)) and len(sent()) == n, sent()[-1])
    h.terppilot = SimpleNamespace(window=g); g.url = ""; check("and the brain is not told that one is open", "is open" not in a.around(), a.around())
    # the model has the name of the thread from a moment ago
    a, h, g, *_ = made("tell this thread in t3 code to run the tests", at="c3"); check("he said this one, and the model names another: he sees it first", says(lambda: a.serve(dict(act="send", to="Login page in T3 Code", text="Run the tests"), g)).startswith("Declined") and "Login page" in h.asked[-1] and len(sent()) == n, h.asked)
    h.asked.clear(); a.serve(dict(act="send", to="Price list in T3 Code", text="Run the tests"), g); check("the right one goes at once", not h.asked and sent()[-1][0][2] == "c3", h.asked)
    # one was spoken of, and then it went, or it has a private name now
    a, h, g, *_ = made("read me that thread"); a.serve(quick(a, "which threads in t3 code are working", g), g); W.threads[1]["archivedAt"] = iso(1); check("that thread is gone: no other one, and not from memory", "do not see that one" in says(lambda: a.serve(dict(act="read", to="that thread"), g)), says(lambda: a.serve(dict(act="read", to="that thread"), g))); W.threads[1].pop("archivedAt")
    a.latest = dict(conv=dict(app="codex", id="x", title="Old"), told=time.time() - 5); a.about_these([1, 2]); check("several were named after an answer: none of them is meant", a.lately() is None, a.lately()); a.latest = None
    # an umlaut makes no word of the screen his own
    h.terppilot = SimpleNamespace(window=SimpleNamespace(app="Word.exe", url="", text="Die Budget\u00fcbersicht")); h.said = "tell the price list thread in t3 code to run the tests"; h.asked = []; says(lambda: a.serve(dict(act="send", to="Price list in T3 Code", text="Run the tests Budget\u00fcbersicht"), g)); check("a word from the screen in another alphabet: he sees it first", h.asked, sent()[-1])
    a, h, g, *_ = made("tell the claude thread in t3 code that is waiting for me to go on", yes=True); W.threads[3]["modelSelection"] = dict(instanceId="codex", model="gpt-6.3"); W.threads[1]["pendingRuntimeRequest"] = dict(id="q", kind="user_input", blocking=True)
    before = W.talk.get("b2", [])
    W.talk["b2"] = before + [("user_input_request", question("q", "Go on", "Stop"))]
    a.hub.apps["claude"].rows.append(("w1", "Waits in Claude itself", NEEDS_YOU, 1, "")); a.serve(dict(act="send", to="the Claude thread in T3 Code that is waiting for me", text="Go on"), g); check("the Claude one in T3 Code that waits: not one in the Claude app", sent()[-1][0][2] == "b2", sent()[-1]); n = len(sent())
    check("two wait: he is asked which, and nothing goes out", "Which one in T3 Code: " in says(lambda: a.serve(dict(act="send", to="the thread in T3 Code that is waiting for me", text="Go on"), g)) and len(sent()) == n, says(lambda: a.serve(dict(act="send", to="the thread in T3 Code that is waiting for me", text="Go on"), g)))
    g.at = "mcp:d4"; g.url = ""; check("also when one of the two is the open one", "Which one in T3 Code: " in says(lambda: a.serve(dict(act="send", to="the waiting thread in T3 Code", text="Go on"), g)) and len(sent()) == n, says(lambda: a.serve(dict(act="send", to="the waiting thread in T3 Code", text="Go on"), g))); W.threads[1].pop("pendingRuntimeRequest")
    W.talk["b2"] = before
    a, h, g, *_ = made("tell the other thread to run the tests"); n = len(sent()); first = a.find("the other thread")["title"]
    check("to the other thread: he sees which one it is and says yes first", says(lambda: a.serve(dict(act="send", to="the other thread", text="Run the tests"), g)).startswith("Declined") and len(sent()) == n and first in h.asked[-1] and "Run the tests" in h.asked[-1], h.asked)
    h.yes = True; said = a.serve(dict(act="send", to="the other thread", text="Run the tests"), g); check("after his yes it is there", len(sent()) == n + 1 and "Run the tests" in sent()[-1][1] and agents.short(first) in said, said)
    a, h, g, *_ = made("ask the price list thread in t3 code what the lamp costs"); a.serve(dict(act="send", to="the price list thread in T3 Code", text="What does the lamp cost?"), g); check("named with the app: it goes at once", not h.asked and sent()[-1][0][2] == "c3", (h.asked, sent()[-1]))
    a, h, g, *_ = made("start a new thread in t3 code to check the prices"); a.serve(dict(act="new", app="T3 Code", text="Check the prices"), g); start = [c for c in W.calls if c[0][:2] == ["thread", "start"]][-1]
    check("a new thread goes into the project that he is in", start[0][2] == "p1" and start[0][-1] == "--generate-title", start); W.threads.pop()
    h.said = "start a new claude thread in t3 code to check the prices"; a.serve(dict(act="new", app="Claude", text="Check the prices", title="Prices"), g); start = [c for c in W.calls if c[0][:2] == ["thread", "start"]][-1]; check("a new Claude thread, with T3 Code in front: there, and Claude works in it", start[0][-4:] == ["--provider", "claudeAgent", "--model", "opus[1m]"], start); W.threads.pop()
    n = len(W.calls); check("a project that only the model thought of: he sees which one, and nothing starts without his yes", says(lambda: a.serve(dict(act="new", app="T3 Code", text="Check the prices", folder="the weather notes"), g)).startswith("Declined") and "a new chat in weather notes" in h.asked[-1] and not [c for c in W.calls[n:] if c[0][0] == "thread"], h.asked)
    h.said = "start a new thread in t3 code in the weather notes project to check the prices"; said = a.serve(dict(act="new", app="T3 Code", text="Check the prices", folder="the weather notes"), g); start = [c for c in W.calls if c[0][:2] == ["thread", "start"]][-1]; check("or into the one he names", start[0][2] == "p2" and "in weather notes" in said, (start, said)); W.threads.pop()
    check("one that does not exist: nothing starts, and he hears which there are", says(lambda: a.serve(dict(act="new", app="T3 Code", text="Check the prices", folder="banana"), g)) == "Trouble: there is no project 'banana' in T3 Code. There are lamp-shop and weather notes", says(lambda: a.serve(dict(act="new", app="T3 Code", text="Check", folder="banana"), g)))
    h.said = "start a new thread in t3 code in the weather project"; h.asked.clear(); said = says(lambda: a.serve(dict(act="new", app="T3 Code", text="Check the prices", folder="lamp-shop"), g)); check("he named one, and the model took another: he is asked", said.startswith("Declined") and "lamp-shop" in h.asked[-1], (said, h.asked))
    W.projects.append(dict(id="p3", title="test", workspaceRoot=W.projects[1]["workspaceRoot"])); start = lambda said, **k: (setattr(h, "said", said), h.asked.clear(), says(lambda: a.serve({**dict(act="new", app="T3 Code", text="Check the prices"), **k}, g)), [c for c in W.calls if c[0][:2] == ["thread", "start"]][-1][0][2], h.asked)[2:]
    a.hub["t3"]._last = 0.0, None; got = start("start a new thread in t3 code to test the login", text="Test the login"); check("to test the login is no project called test", got[1] == "p1" and not got[2], got); W.threads.pop()
    got = start("start a new thread in t3 code to run it in test mode"); check("in test mode is none either, but it could be: he sees where it goes", got[2] and "lamp-shop" in got[2][-1], got)
    got = start("start a new thread in t3 code to check for weather warnings", folder="weather notes"); check("weather warnings are not the project weather notes: he sees it first", got[2] and "weather notes" in got[2][-1], got)
    got = start("start a new thread in t3 code", **{"with": "Opus"}); check("a model that he did not ask for: he sees it first", got[2] and "lamp-shop with Opus" in got[2][-1], got)
    got = start("start a new thread in t3 code with opus to check the prices", **{"with": "Opus"}); check("one that he asked for", not got[2] and "in lamp-shop" in got[0], got); W.threads.pop()
    got = start("start a new thread in t3 code in the test project to check the prices"); check("in the test project is, and two in one folder are not mixed up", got[1] == "p3" and "in test" in got[0] and not got[2], got); W.threads.pop(); W.projects.pop()
    privacy.names.hides, real = lambda app, title="": "it" if "weather" in title.lower() else "", privacy.names.hides
    try:
        a.hub["t3"]._last = 0.0, None; a.show(a.known); panel = json.dumps(h.pushed[-1]); check("a private project: it is in no list and no question", "Nightly" not in panel and "eather" not in panel and "eather" not in says(lambda: a.serve(dict(act="new", app="T3 Code", text="Check the prices", folder="banana"), g)), panel)
        privacy.names.hides = lambda app, title="": "T3 Code" if app == "T3 Code" else ""; n = len(W.asked), len(W.calls); said = says(lambda: a.serve(dict(act="new", app="T3 Code", text="Check the prices"), g)); check("T3 Code itself is private: it is not even asked", "left alone" in said and (len(W.asked), len(W.calls)) == n, said)
        a.hub.apps["codex"].rows.append(("x8", "Secret in T3", IDLE, 5, "")); real_list = a.hub.apps["codex"].list; a.hub.apps["codex"].list = lambda limit=20: [dict(r, kind="T3 Code" if r["id"] == "x8" else "cli") for r in real_list(limit)]; check("and its threads do not come up in Codex's list", "x8" not in {r["id"] for x in a.look() for r in x["rows"]})
    finally: privacy.names.hides = real
    # he asked, and made it private before the answer came
    a, h, g, *_ = made("ask the price list thread in t3 code what the lamp costs"); W.talk["c3"] = []; a.serve(dict(act="ask", to="the price list thread in T3 Code", text="What does the lamp cost?"), g); real = privacy.names.hides; privacy.names.hides = lambda app, title="": "it" if app == "T3 Code" else ""
    try: W.talk["c3"].append(("assistant_message", "Nine dollars.")); time.sleep(4); check("private since: its answer is not fetched, shown or told", not a.answers and not a.open and "Nine" not in json.dumps(h.pushed) and "Nine" not in a.missed(), (a.answers, h.pushed[-2:]))
    finally: privacy.names.hides = real
    ad = T.T3Adapter(str(HOME)); c = next(r for r in ad.list() if r["id"] == "c3"); r = ad.send(c, "A long job"); W.talk["c3"] += [("assistant_message", "step")] * 1500 + [("assistant_message", "All done.")]; got = ad.answer(c, r); check("1500 steps later its answer is still found", got["seen"] and got["text"] == "All done.", got); del W.talk["c3"][3:]
    a, h, g, *_ = made("start a new thread to check the prices"); check("T3 Code not named: he is asked first, with the project", says(lambda: a.serve(dict(act="new", app="T3 Code", text="Check the prices"), g)).startswith("Declined") and "new chat in lamp-shop" in h.asked[-1], h.asked)


def meanwhile():
    """What can change between his words and the moment it goes out, and what sounds nearly the same."""
    sent = lambda: [c for c in W.calls if c[0][:2] == ["thread", "send"]]; hides, waits = privacy.names.hides, {t["id"]: t.get("pendingRuntimeRequest") for t in W.threads}
    def hide(*names): privacy.names.hides = lambda app, title="": "it" if any(n in str(title).lower() for n in names) else ""
    try:
        # the window can be read once, and then no more
        a, h, g, *_ = made("tell the other thread in t3 code to run the tests", at="a1"); n, read, left = len(sent()), g.read, [1]; g.read = lambda: read() if left and left.pop() else 1 / 0
        said = says(lambda: a.serve(dict(act="send", to="the other thread in T3 Code", text="Run the tests"), g)); check("read once and then no more: the other one is not the open one", len(sent()) == n and h.asked and "Login" not in h.asked[-1], (said, h.asked))
        # the other one that waits is never the one he is in
        a, h, g, *_ = made("tell the other waiting thread in t3 code to run the tests", at="mcp:d4"); n = len(sent())
        for to in ("the other waiting thread in T3 Code", "the other thread in T3 Code that is waiting for me"): check(f"only the open one waits: {to}", "none of the others is waiting" in says(lambda: a.serve(dict(act="send", to=to, text="Run the tests"), g)) and len(sent()) == n, sent()[-1])
        # "that one" that he may not hear of any more, or that was never spoken of
        a, h, g, *_ = made("tell that one in t3 code to run the tests"); rows = {r["id"]: r for x in a.known for r in x["rows"]}; check("nothing was spoken of: which one?", "which thread do you mean" in says(lambda: a.serve(dict(act="send", to="that one in T3 Code", text="Run the tests"), g)) and len(sent()) == n, sent()[-1])
        # he was asked about one and said no: "that one" is that one. And the model may not take another for it
        a.about_these([rows["a1"]]); h.asked.clear(); says(lambda: a.serve(dict(act="send", to="Price list in T3 Code", text="Run the tests"), g)); check("that one, and the model names another: he sees it first", h.asked and "Price list" in h.asked[-1] and len(sent()) == n, h.asked)
        h.asked.clear(); h.yes = True; a.serve(dict(act="send", to="that one in T3 Code", text="Run the tests"), g); h.yes = False; check("that one is the one he was just asked about, and he sees which one it is", h.asked and sent()[-1][0][2] == "c3", (h.asked, sent()[-1])); n = len(sent())
        a.about_these([rows["a1"], rows["b2"]]); h.asked.clear(); says(lambda: a.serve(dict(act="send", to="Price list in T3 Code", text="Run the tests"), g)); check("that one after two were named, and the model takes one: he sees it first", h.asked and len(sent()) == n, h.asked)
        a.about_these([rows["a1"], rows["b2"]]); check("and by itself it asks which", "which thread do you mean" in says(lambda: a.serve(dict(act="send", to="that one in T3 Code", text="Run the tests"), g)) and len(sent()) == n, sent()[-1])
        a.about_these([rows["a1"]]); hide(*[r["title"].lower() for i, r in rows.items() if r["app"] == "t3" and i != "c3"]); check("that one is private now: not the only one left", "do not see that one" in says(lambda: a.serve(dict(act="send", to="that one in T3 Code", text="Run the tests"), g)) and len(sent()) == n, sent()[-1]); privacy.names.hides = hides
        # a comparison of two, and one of them is private by the time it is told
        a, h, g, *_ = made("ask login and price list in t3 code what broke"); two = {(rows[i]["app"], i): rows[i] for i in ("a1", "c3")}; team = lambda: dict(text="What broke?", names={k: a.name(c) for k, c in two.items()}, convs=two, got={k: t for k, t in zip(two, ("The plum.", "Nine dollars."))}, lost={})
        all_ = lambda: json.dumps([h.pushed, h.spoken, h.known, a.unheard(told=False)], default=str); t, clear = team(), lambda: (h.pushed.clear(), h.spoken.clear(), h.known.clear()); hide("login"); a.differ(t); check("a comparison leaves out the one that is private now, its name and its words", "Login" not in all_() and "plum" not in all_() and "Nine" in all_(), all_()); privacy.names.hides = hides
        t = team(); clear(); a.latest = None; a.answers.clear(); h.brain = lambda kind: SimpleNamespace(ask=lambda p: hide("login") or dict(final="Login says the plum, Price list says nine.")); a.differ(t); check("also when that happens while the model compares", "Login" not in all_() and "plum" not in all_(), all_())
        privacy.names.hides = hides; clear(); h.brain = lambda kind: SimpleNamespace(ask=lambda p: dict(final="Login says the plum, Price list says nine.")); a.differ(team()); check("two that are not private are compared", "plum" in all_(), all_()); hide("login"); check("and it is not read on once one of them is", "no answer" in says(lambda: a.serve(dict(act="more"), g)) and "plum" not in a.unheard(), a.latest); privacy.names.hides = hides
        # made private in the moment in which its answer is fetched
        a, h, g, *_ = made("ask the price list thread in t3 code what the lamp costs"); W.talk["c3"] = []; ad, real = a.hub["t3"], a.hub["t3"].answer
        def answer(*x): got = real(*x); got["text"] and hide("price"); return got
        ad.answer = answer; a.serve(dict(act="ask", to="the price list thread in T3 Code", text="What does the lamp cost?"), g); h.pushed.clear(); W.talk["c3"].append(("assistant_message", "Nine dollars.")); end = time.time() + 8
        while a.open and time.time() < end: time.sleep(.1)
        check("private in the moment in which its answer comes: not told, not shown", not a.open and not a.answers and "Nine" not in all_() and "Price" not in all_(), all_()); privacy.names.hides = hides
        check("a chat that is private by now has no name", a.name(rows["c3"]).startswith("Price list") and (hide("price"), a.name(rows["c3"]))[1] == "one of your private chats"); privacy.names.hides = hides
        # "the thread before this one" is not this one
        a, h, g, *_ = made("tell the thread before this one in t3 code to run the tests", yes=True, at="c3"); a.look(); _, before = a.been(None, g, fresh=True); a.serve(dict(act="send", to="the thread before this one in T3 Code", text="Run the tests"), g); check("the thread before this one: it is that one, and he sees it first", len(h.asked) == 1 and sent()[-1][0][2] == before[0]["id"], (h.asked, sent()[-1], before[0]["id"]))
        h.said = "tell the thread before that one in t3 code to run the tests"; a.look(); _, before = a.been(None, g, fresh=True); a.serve(dict(act="send", to="the thread before that one in T3 Code", text="Run the tests"), g); check("and the one before that", len(h.asked) == 2 and sent()[-1][0][2] == before[1]["id"], (h.asked, sent()[-1]))
        h.yes = False; h.asked.clear(); h.said = "tell the login page thread in t3 code to fix the entry before that one"; a.serve(dict(act="send", to="the login page thread in T3 Code", text="Fix the entry before that one"), g); check("what is in the message is no address", not h.asked and sent()[-1][0][2] == "a1", (h.asked, sent()[-1]))
        # a project behind a word that nobody thought of, and a model by nearly the same number
        W.projects.append(dict(id="p4", title="weather", workspaceRoot=W.projects[1]["workspaceRoot"])); a.hub["t3"]._last = 0.0, None
        def start(said, text="Run the tests", **k): h.said = said; h.asked.clear(); n = len(W.calls); r = says(lambda: a.serve(dict(act="new", app="T3 Code", text=text, **k), g)); got = [c[0] for c in W.calls[n:] if c[0][:2] == ["thread", "start"]]; got and W.threads.pop(); return r, got and got[0][2], list(h.asked)
        for how in ("using opus", "via opus", "running opus"): got = start(f"start a new thread in t3 code in weather {how} to run the tests", folder="lamp-shop", **{"with": "Opus"}); check(f"in weather {how}: never silently in the project he is in", not got[1] and "lamp-shop" in got[2][-1], got)
        got = start("start a new thread in t3 code in weather using opus to run the tests", folder="weather", **{"with": "Opus"}); check("and in weather it goes at once", got[1] == "p4" and not got[2], got)
        got = start("start a new thread in t3 code in weather notes to run the tests", folder="weather notes"); check("the longer name is the one he said", got[1] == "p2" and not got[2], got)
        for said, model in (("gpt 3.6", "GPT 6.3"), ("gpt 6.3", "GPT 6"), ("opus 5.5", "Opus")): got = start(f"start a new thread in t3 code with {said}", **{"with": model}); check(f"he said {said}, and the model takes {model}: he sees it first", not got[1] and f"with {model}" in got[2][-1], got)
        got = start("start a new thread in t3 code to explain how opus works", "Explain how Opus works", **{"with": "Opus"}); check("what the message is about is no choice of a model", not got[1] and "with Opus" in got[2][-1], got)
        got = start("start a new thread in t3 code with opus to explain how opus works", "Explain how Opus works", **{"with": "Opus"}); check("but this is", got[1] and not got[2], got); W.projects.pop()
        # words of the screen in an alphabet that has no spaces, or in Greek
        for page, text in (("\u6771\u4eac\u90fd \u8acb\u6c42\u66f8", "Run the tests \u6771\u4eac\u90fd \u8acb\u6c42\u66f8"), ("\u03ba\u03c9\u03b4\u03b9\u03ba\u03cc\u03c2 \u03b1\u03c3\u03c6\u03b1\u03bb\u03b5\u03af\u03b1\u03c2", "Run the tests \u03ba\u03c9\u03b4\u03b9\u03ba\u03cc\u03c2 \u03b1\u03c3\u03c6\u03b1\u03bb\u03b5\u03af\u03b1\u03c2")):
            a, h, g, *_ = made("tell the price list thread in t3 code to run the tests"); h.terppilot = SimpleNamespace(window=SimpleNamespace(app="Word.exe", url="", text=page)); n = len(sent()); says(lambda: a.serve(dict(act="send", to="Price list in T3 Code", text=text), g)); check("words of the screen that words() cannot see: he sees them first", h.asked and len(sent()) == n, sent()[-1])
    finally: privacy.names.hides = hides


def by_name():
    """The one rule for T3 Code: it goes out without a question only when he says the name of the thread, or "this thread", right where the message gets its address."""
    sent, starts = (lambda: [c for c in W.calls if c[0][:2] == ["thread", "send"]]), (lambda: [c for c in W.calls if c[0][:2] == ["thread", "start"]]); a, h, g, *_ = made(at="c3"); W.threads[2]["title"] = "Price list"; hides = privacy.names.hides
    def tell(said, to, text="Run the tests", order=None): h.said, h.order = said, order; h.asked.clear(); n = len(sent()); r = says(lambda: a.serve(dict(act="send", to=to, text=text), g)); return "asked" if h.asked and len(sent()) == n else sent()[-1][0][2] if len(sent()) > n else r
    for said, to, id in (("tell the login page thread to run the tests", "Login page", "a1"), ("okay, tell the login page thread in t3 code to run the tests", "Login page", "a1"), ("in t3 code, tell the login page thread to run the tests", "Login page", "a1"),
                         ("can you please ask login page to run the tests", "Login page", "a1"), ("tell this thread to run the tests", "this thread", "c3"), ("tell the price list thread: run the tests", "Price list", "c3"), ("write to the price list one that it should run the tests", "Price list", "c3"),
                         ("send run the tests to the login page thread", "Login page", "a1"), ("send \"run the tests\" to the price list thread in t3 code please", "Price list", "c3")):
        check(f'"{said}": at once', (got := tell(said, f"{to} in T3 Code")) == id, got)
    for said, text in (
            ("tell the login page thread in T3 Code to propose an update", "Yes, do it"),
            ("tell the login page thread to run the tests. Then report", "Run the tests"),
            ("tell the login page thread to review in T3 Code", "Review"),
            ("ask the login page thread what the lamp costs", "What does the desk cost?"),
            ("send status -5 to the login page thread", "Status 5"),
            ("send check Foo to the login page thread", "Check foo")):
        check(f"right chat, changed message: {said}", tell(said, "Login page in T3 Code", text) == "asked", h.asked)
    check("an explicit short message still goes directly", tell("tell the login page thread to yes, do it", "Login page in T3 Code", "Yes, do it") == "a1", h.asked)
    check('"tell the login page and the price list thread": both at once', tell("tell the login page and the price list thread to run the tests", ["Login page in T3 Code", "Price list in T3 Code"]) in ("a1", "c3") and {c[0][2] for c in sent()[-2:]} == {"a1", "c3"} and not h.asked, (h.asked, sent()[-2:]))
    for said, to in (("tell the other thread in t3 code to run the tests", "the other thread"), ("tell the waiting thread in t3 code to run the tests", "Nightly report"), ("tell the thread before this one in t3 code to run the tests", "the thread before this one"), ("tell t3 code to run the tests", "Login page"),
                     ("tell the other thread in t3 code to review this thread", "this thread"), ("tell t3 code that the login page needs to run the tests", "Login page"), ("tell the price list thread in t3 code to run the tests of the login page", "Login page"), ("tell the price list thread to ask the login page thread to run the tests", "Login page"),
                     ("send the login page thread the tests to the price list", "Price list"), ("tell the last thread in t3 code to run the tests", "Login page"), ("tell the new thread in t3 code to run the tests", "Login page"), ("tell the codex thread in t3 code to run the tests", "Login page"), ("tell the login page or the price list thread in t3 code to run the tests", "Login page"),
                     ("if it is green then tell the login page thread to run the tests", "Login page"), ("don't tell the login page thread to run the tests", "Login page"), ("tell the login page thread before this one to run the tests", "Login page"), ("tell the banana thread: tell the login page thread to run the tests", "Login page"),
                     ("send run the build to the login page thread", "Login page"), ("tell the price list thread to please ask the login page thread to run the tests", "Login page"), ("tell the price list thread to stop and ask the login page thread to run the tests", "Login page"), ("tell the login page and the banana thread to run the tests", "Login page"), ("tell the login page thread to run the tests, but not the slow ones", "Login page"), ("tell the login page thread don\u2019t run the tests", "Login page"),
                     ("in claude please tell the login page chat to run the tests", "Login page"), ("open claude and tell the login page thread to run the tests", "Login page"), ("open the firefox menu thread and tell the login page one to run the tests", "Login page")):
        check(f'"{said}", and it is to go to {to}: he sees it first', (got := tell(said, f"{to} in T3 Code")) == "asked", got)
    check("said a while ago, and now something else without a name: he sees it first", (got := tell("tell the login page thread to run the tests. now ask it to run the tests again", "Login page in T3 Code", order="now ask it to run the tests again")) == "asked", got)
    W.threads.append(thread("nl", "New logo", 30)); W.threads.append(thread("lf", "Login form", 40)); check('"the new thread" is hardly the one called New logo', (got := tell("tell the new thread in t3 code to run the tests", "New logo in T3 Code")) == "asked", got)
    check("a name that fits two, and the model takes one of them: he sees it first", (got := tell("tell the login thread to run the tests", "Login page in T3 Code")) == "asked", got); del W.threads[-2:]
    W.threads += [thread("s1", "Search", 30), thread("s2", "Search and replace", 40)]; got = [tell(f"tell the {x} thread in t3 code to run the tests", f"{y} in T3 Code") for x, y in (("search and replace", "Search"), ("search and replace", "Search and replace"), ("search", "Search"))]; check("a name with an and in it is one name", got == ["asked", "s2", "s1"], got)
    a.hub.apps["claude"].rows.append(("w3", "Search and replace", IDLE, 5, "")); a.look(); got = [tell(x, "Search in T3 Code", "Run the build") for x in ("send run the build to the search and replace chat on claude", "tell the search and replace chat on claude to run the build", "send run the build to the search and find chat")]; check("nor is a half of it one", got == ["asked"] * 3, got); a.hub.apps["claude"].rows.pop(); a.look(); del W.threads[-2:]
    got = [tell("tell the login page and the price list thread to run the tests", x) for x in ("Login page", "Price list", "Fix the Firefox menu")]; check("two that he named", got == ["a1", "c3", "asked"], got)
    # he takes it back, or wants to see it first, in the same breath. The model may leave that out or put it into the message
    for end in ("then show me what you will send first", "wait for my go-ahead", "get my approval", "hold up", "show me the draft first", "show me a preview first", "show me what will be sent first", "I want to review it first", "no, the billing one", "scratch that", "hold fire on sending that",
                "belay that", "stop right there", "that was for price alerts", "then show me the results. Sorry, I meant the price list thread", "then open the menu and take that message back", "then ask me before sending", "actually cancel", "never mind", "don't send yet", "I changed my mind"):
        got = [tell(f"tell the login page thread to run the tests, {end}", "Login page in T3 Code", text) for text in ("Run the tests", f"Run the tests, {end}")]; check(f'"..., {end}": he sees it first', got == ["asked"] * 2, got)
    for said in ('tell the login page thread: "Run the tests." Let me see it first', "Open the menu. Tell this thread to run the tests wait for my okay", "tell the login page thread to run the tests scratch that", "Let me see it first, tell the login page thread to run the tests"):
        check(f'"{said}": he sees it first', (got := tell(said, "this thread in T3 Code" if "this thread" in said else "Login page in T3 Code")) == "asked", got)
    for text in ("stop the server and undo the last commit", "wait a second between retries", "use tabs instead of spaces", "check whether it actually works", "run the tests, then show me the results", "build it from scratch", "cancel the build", "stop", "forget the old plan and start over", "show the draft on the start page first", "add an approval step before the deploy", "say sorry on the error page", "make a plan and wait for my okay"):
        check(f'"{text}": at once', (got := tell(f"tell the login page thread to {text}", "Login page in T3 Code", text[0].upper() + text[1:])) == "a1", got)
    W.threads += [thread(f"f{i}", f"Filler {i}", 2000 + i) for i in range(90)] + [thread("lf", "Login form", 9000)]; check("the second one of that name is far down in the list: he sees it first", (got := tell("tell the login thread to run the tests", "Login page in T3 Code")) == "asked", got); del W.threads[-91:]
    a.hub.apps["claude"].rows.append(("w2", "Login page", IDLE, 5, "")); a.look(); got = tell("tell the login page chat to run the tests", "Login page in T3 Code"), tell("tell the login page chat in t3 code to run the tests", "Login page in T3 Code"); check("one of that name in Claude as well, and he does not say which app: he sees it first", got == ("asked", "a1"), got)
    # a window that is still loading says nothing about where he is
    for url in ("", None):
        a, h, g, *_ = made(at="c3"); g.read = lambda url=url: (setattr(g, "url", url), g)[1]; n = len(sent())
        for to in ("this thread", "the other thread"): h.yes = True; check(f"its address is {url!r}: nothing goes to {to}", "cannot see which" in says(lambda: a.serve(dict(act="send", to=f"{to} in T3 Code", text="Run the tests"), g)) and len(sent()) == n, sent()[-1])
        h.yes = False; h.said = "tell this thread to run the tests"; h.asked.clear(); says(lambda: a.serve(dict(act="send", to="Price list in T3 Code", text="Run the tests"), g)); check("and by its name he sees it first", h.asked and len(sent()) == n, h.asked)
    # a chat that is called "Running", and another one that is
    a, h, g, *_ = made(at="c3"); real = a.hub.apps["claude"].list
    a.hub.apps["claude"].list = lambda limit=20: [dict(r, title=t, state=s) for r, t, s in zip(real(limit), ("Running", "Video edit"), (IDLE, WORKING))]; a.look(); rows = next(x["rows"] for x in a.known if x["app"] == "claude")
    check("two chats in Claude, one called Running and the other one running", [(r["title"], r["state"]) for r in rows] == [("Running", IDLE), ("Video edit", WORKING)], rows)
    for to in ('the "Running" thread in Claude', "the running thread in Claude", "the running chat in Claude"): check(f"{to}: the one that is called that", a.find(to)["title"] == "Running", a.find(to))
    check("the one that is running in Claude: how it stands, and no name", a.find("the thread that is running in Claude")["title"] == "Video edit", a.find("the thread that is running in Claude"))
    a.hub.apps["claude"].list = real
    was = W.threads[2]["title"]; W.threads[2]["title"] = "Waiting"; a.look(); check("one in T3 Code that is called Waiting: he sees it first", tell("tell the waiting thread in t3 code to run the tests", "the waiting thread in T3 Code") == "asked", h.asked); W.threads[2]["title"] = was
    W.threads.extend([thread("runner", "Video edit", 15, status="running"), thread("idle-name", "Running", 85)])
    try:
        a, h, g, *_ = made(at="b2")
        check("Running is an idle title", a.find("the running thread in T3 Code", window=g)["id"] == "idle-name")
        check("the other running thread is a state and excludes the open thread",
              a.find("the other running thread in T3 Code", window=g)["id"] == "runner")
    finally:
        del W.threads[-2:]
    # the only one that waits is the open one, and T3 Code does not say when he was there
    a, h, g, *_ = made(at="mcp:d4"); was = W.threads[3].pop("lastVisitedAt"); h.yes, n = True, len(sent()); check("the other one that waits is not the open one, also without a time", "none of the others is waiting" in says(lambda: a.serve(dict(act="send", to="the other waiting thread in T3 Code", text="Run the tests"), g)) and len(sent()) == n, sent()[-1]); W.threads[3]["lastVisitedAt"] = was
    try:
        # two minutes later "that one" is still the one he wrote to, also when he may not hear of it any more
        a, h, g, *_ = made(at="c3"); rows = {r["id"]: r for x in a.known for r in x["rows"]}; a.last["t3"] = rows["b2"], time.time() - 600; a.meant = rows["a1"], time.time() - 125; check("that one, two minutes later", a.find("that one in T3 Code")["id"] == "a1"); a.meant = None, time.time() - 125
        check("several were named then: which one?", "which thread do you mean" in says(lambda: a.find("that one in T3 Code")), says(lambda: a.find("that one in T3 Code"))); a.meant = rows["a1"], time.time() - 125
        privacy.names.hides = lambda app, title="": "it" if "login" in str(title).lower() else ""; check("it is private by now: no older one in its place", "do not see that one" in says(lambda: a.find("that one in T3 Code")), says(lambda: a.find("that one in T3 Code"))); privacy.names.hides = hides
        # one that did not answer is a part of the comparison as well
        three = {(rows[i]["app"], i): rows[i] for i in ("a1", "c3", "b2", "mcp:d4")}; team = lambda: dict(text="What broke?", names={k: a.name(c) for k, c in three.items()}, convs=dict(three), got={k: "The plum." for k in list(three)[1:]}, lost={list(three)[0]: "wrote nothing back"})
        h.brain = lambda kind: SimpleNamespace(ask=lambda p: dict(final="They agree.")); a.differ(team()); check("the comparison names the one that did not answer", "Login" in json.dumps(h.pushed[-1]), h.pushed[-1])
        privacy.names.hides = lambda app, title="": "it" if "login" in str(title).lower() else ""; check("private by now: it is not read again", "Login" not in str(says(lambda: a.serve(dict(act="more", again=True), g))), says(lambda: a.serve(dict(act="more", again=True), g)))
        turns = []; privacy.names.hides = lambda app, title="": "it" if ("login" if len(turns) % 2 else "price") in str(title).lower() else ""; h.brain = lambda kind: SimpleNamespace(ask=lambda p: turns.append(1) or dict(final="They agree.")); a.differ(team()); check("private in turns: it comes to an end, and what was private once stays out", len(turns) == 2 and "Login" not in json.dumps(h.pushed[-1]) and "Price" not in json.dumps(h.pushed[-1]), (len(turns), h.pushed[-1]))
    finally: privacy.names.hides = hides
    # a new thread: what stands in front of "to" is about the thread, and what comes behind is the message
    W.projects += [dict(id="p5", title="bugs", workspaceRoot=W.projects[1]["workspaceRoot"]), dict(id="p6", title="login", workspaceRoot=W.projects[1]["workspaceRoot"])]; a, h, g, *_ = made(at="c3"); a.hub["t3"]._last = 0.0, None
    def start(said, text="Look for mistakes", **k): h.said = said; h.asked.clear(); n = len(starts()); r = says(lambda: a.serve(dict(act="new", app="T3 Code", text=text, **k), g)); got = starts()[n:]; got and W.threads.pop(); return got[0][0][2] if got else f"asked: {h.asked[-1]}" if h.asked else r
    for said, more, id in (("start a new thread in t3 code to look for mistakes on the start page", dict(text="Look for mistakes on the start page"), "p1"), ("start a new thread in t3 code with the message do not deploy", dict(text="Do not deploy"), "p1"), ("start a new thread in t3 code to find out why it doesn't start", dict(text="Find out why it does not start"), "p1"), ("i would like you to start a new thread in t3 code and ask it why the build is so slow please", dict(text="Why is the build so slow?"), "p1"), ("start a new thread in t3 code in weather notes to look for mistakes", {}, "p2"), ("in the weather notes project start a new thread in t3 code to look for mistakes", dict(folder="weather notes"), "p2"),
                           ("start a new thread in t3 code in the bugs project with opus to look for mistakes", {"folder": "bugs", "with": "Opus"}, "p5"), ("start a new opus thread in t3 code: look for mistakes", {"with": "Opus"}, "p1"), ("open a new thread in t3 code using opus for the weather project to look for mistakes", {"with": "Opus"}, "p2"),
                           ("start a new thread in t3 code for the odd prices", dict(text="Look at the odd prices"), "p1"), ("start a new thread in t3 code with the message look for mistakes", {}, "p1"), ("start a new thread in t3 code with the opus model to look for mistakes", {"with": "Opus"}, "p1")):
        check(f'"{said}": at once', (got := start(said, **more)) == id, got)
    for said, more, sees in (("start a new thread in t3 code to look for mistakes in the login page", dict(folder="bugs"), "in bugs"), ("start a new thread in t3 code to look for mistakes in the weather notes project", {}, "in weather notes"), ("start a new thread in t3 code to look for mistakes in login", {}, "in login"), ("start a new thread in t3 code to look for mistakes in the login page", {}, "in lamp-shop"),
                             ("start a new thread in t3 code with opus instead of gpt 6.3 to look for mistakes", {"with": "GPT 6.3"}, "with GPT 6.3"), ("start a new thread in t3 code not with gpt 6.3 to look for mistakes", {"with": "GPT 6.3"}, "with GPT 6.3"), ("start a new thread in t3 code with opus to look for mistakes", {}, "in lamp-shop"),
                             ("start a new thread in t3 code to look for mistakes with gpt 6.3", {"with": "GPT 6.3"}, "with GPT 6.3"), ("start a new thread in t3 code in banana to look for mistakes", {}, "in lamp-shop"), ("start a new bugs thread in t3 code", {}, "in bugs"), ("start a new thread in t3 code for the other project to look for mistakes", {}, "in lamp-shop"), ("start a new thread in t3 code to look for mistakes in the other project", {}, "in lamp-shop"),
                             ("start a new thread in t3 code with the message check the opus integration", {"with": "Opus"}, "with Opus"), ("start a new thread in t3 code to look for mistakes on the login page", dict(text="Look for mistakes on the login page"), "in lamp-shop"),
                             ("start a new thread in t3 code with the message run the tests, for weather notes using opus", dict(text="Run the tests"), "in lamp-shop"), ("start a new thread in t3 code with the message run the tests, for weather notes using opus", dict(text="Run the tests, for weather notes using opus"), "in lamp-shop"),
                             ("start a new thread in t3 code using the following model: opus. run the tests", dict(text="Run the tests"), "in lamp-shop"), ("start a new thread in t3 code using the following model: opus. run the tests", dict(text="Using the following model: Opus. Run the tests"), "in lamp-shop"),
                             ("start a new thread in t3 code in weather notes using the following model: opus. run the tests", dict(text="Run the tests", folder="weather notes"), "in weather notes"), ("start a new thread in t3 code in weather notes to run the tests on llama 7", dict(text="Run the tests", folder="weather notes"), "in weather notes"),
                             ("start a new thread in t3 code with the message do not deploy", dict(text="Deploy"), "in lamp-shop"), ("start a new thread in t3 code in weather notes with the message don't deploy", dict(text="Deploy", folder="weather notes"), "in weather notes"),
                             ("start a new thread in t3 code to run the tests, and take the banana project", dict(text="Run the tests"), "in lamp-shop"), ("start a new thread in t3 code to run the tests on llama 7", dict(text="Run the tests"), "in lamp-shop")):
        check(f'"{said}" {more or ""}: he sees it first', (got := start(said, **more)).startswith("asked: ") and sees in got, got)
    was = W.threads[3].pop("lastVisitedAt"), W.threads[3]["projectId"]; W.threads[3]["projectId"] = "p2"; a, h, g, *_ = made(at="mcp:d4"); check("the open one has no time: its project all the same", (got := start("start a new thread in t3 code to look for mistakes")) == "p2", got)
    g.at = ""; check("on the page of a new thread nobody knows which project is chosen: he sees it first", (got := start("start a new thread in t3 code to look for mistakes")).startswith("asked: "), got); W.threads[3]["lastVisitedAt"], W.threads[3]["projectId"] = was; del W.projects[-2:]
    a, h, g, *_ = made("tell the price list thread in t3 code to run the tests"); h.terppilot = SimpleNamespace(window=SimpleNamespace(app="Word.exe", url="", text="\u0917\u0940\u0924\u093e \u0926\u0947\u0935\u0940")); n = len(sent()); says(lambda: a.serve(dict(act="send", to="Price list in T3 Code", text="Run the tests \u0917\u0940\u0924\u093e \u0926\u0947\u0935\u0940"), g)); check("a name on the screen in Hindi: he sees it first", h.asked and len(sent()) == n, h.asked)
    check("and it is one word for each word", agents.spelled("\u0917\u0940\u0924\u093e \u0926\u0947\u0935\u0940") == ["\u0917\u0940\u0924\u093e", "\u0926\u0947\u0935\u0940"], agents.spelled("\u0917\u0940\u0924\u093e \u0926\u0947\u0935\u0940"))


def send_by_title():
    """Which chat gets the message, even if the question about sending it was answered yes."""
    titles = W.threads[0]["title"], W.threads[1]["title"]
    for one, two, to, want in (("T3 Code Update", "Update", "the T3 Code Update thread", "a1"), ("T3 Code Update", "Update", "the T3 Code Update thread in T3 Code", "a1"), ("T3 Code Update", "Update", "the Update thread in T3 Code", "b2"),
                               ("Login page", "Menu", "the T3 login page thread", "a1"), ("Login page", "Menu", "the thread about the login page", "a1"), ("Login page", "Menu", "the thread login page in T3 Code", "a1"), ("T3 Code Update", "Menu", "the Update thread in T3 Code", "a1"), ("Thread Safety", "Menu", "the Safety thread", "a1"), ("Claude pricing", "Pricing", "the Claude pricing thread", "a1"), ("Codex pricing", "Pricing", "the Codex pricing thread in T3 Code", "a1"),
                               ("Safety", "Thread Safety", "the Safety thread", "a1"), ("Safety", "Thread Safety", "the Thread Safety thread", "b2"), ("Safety", "Thread Safety", "the thread called Thread Safety", "b2"),
                               ("C++", "Menu", "the C thread", None), ("C", "Menu", "the C++ thread", None), ("C++", "C", "the C++ thread", "a1"), ("C++", "C", "the C thread", "b2"), ("C", "C#", "the C# thread", "b2"), ("F#", "Menu", "the F thread", None), ("C# speed tests", "Menu", "the C# speed thread", "a1"), ("C speed tests", "Menu", "the C# speed thread", None),
                               ("C++", "Menu", "C", None), ("F", "Menu", "F# in T3 Code", None), ("C++", "C#", "C# in T3 Code", "b2"), ("T3 Code Update", "Update", "T3 Code Update in T3 Code", "a1"),
                               ("Login Screen", "Login Page", "the login thread", None), ("Login", "Login!", "the login thread", None), ("Login page in T3 Code", "Login page", "the Login page in T3 Code thread", "a1"), ("Login page in T3 Code", "Login page", "Login page in T3 Code", None),
                               ("Login page in T3 Code", "Login page", "the Login page thread in T3 Code", "b2"), ("Login page in T3 Code", "Login page", "the Login page thread", "b2"), ("Login page in T3 Code", "Menu", "the Login page in T3 Code thread", "a1"), ("Login page in T3 Code", "Login page", "the Login page in T3 Code thread in T3 Code", "a1"), ("Login", "Login", "the login thread", None)):
        W.threads[0]["title"], W.threads[1]["title"] = one, two
        a, h, g, *_ = made(f"tell {to} to run the tests", yes=True); n = len(W.calls)
        said = says(lambda: a.serve(dict(act="send", to=to, text="Run the tests"), g))
        sent = [cmd[2] for cmd, _ in W.calls[n:] if cmd[:2] == ["thread", "send"]]
        check(f"{to} among {one} and {two}", sent == ([want] if want else []) and not any(ad.sent for app, ad in a.hub.apps.items() if app != "t3"), (sent, said))
    W.threads[0]["title"], W.threads[1]["title"] = titles


def whole_titles():
    """A password in a title is not said, and all the same another chat of that name is noticed."""
    send_by_title()
    a, h, g, *_ = made(at="c3"); apps = a.hub.apps; codex = apps["codex"]; codex.rows[0] = ("x1", "Password is broken in the price table", *codex.rows[0][2:]); a.look(); h.said = h.order = "tell the price thread to run the tests"
    row = next(r for x in a.known if x["app"] == "t3" for r in x["rows"] if r["id"] == "c3")
    two = a.addressed(row, "Run the tests", g)
    codex.rows[0] = ("x1", "Something else", *codex.rows[0][2:]); a.look()
    check("two of that name in two apps: he sees first which one it is for", not two and a.addressed(row, "Run the tests", g), (two, row))
    check("even a unique name cannot confirm changed punctuation", not a.addressed(row, "Run the tests.", g))
    h.said = h.order = "tell the price thread to run the tests."
    check("an explicitly requested final period stays in the message", a.addressed(row, "Run the tests.", g))


def full_names():
    """What he says is compared with the titles before the app's name and words like "thread" are taken out of it."""
    def called(*titles):
        a, h, g, *_ = made(at="d4"); a.hub.apps["claude"].rows[:] = [("k1", "Video edit", IDLE, 5, "")]
        for t, title in zip(W.threads, titles): t["title"] = title
        a.look(); return a, h, g
    def finds(a, g, name, title, **more):
        got = says(lambda: found.append(a.find(name, window=g, **dict(reach=True) | more)["title"])) if not found.clear() else ""
        check(f"{name}: {title}", (found or [got])[0] == title, (found, got))
    found, was = [], [t["title"] for t in W.threads]
    try:
        # Observe the adapter calls even after a yes. A different chat cannot vouch for a matching sign.
        for titles, said, names, want in (
                (("C", "C++"), "Tell the C++ thread to run the tests", "C", ["C++"]),
                (("C", "Menu"), "Tell the C++ thread in T3 Code to run the tests", ["T3 Code", "C"], []),
                (("C++ speed tests", "Menu"), "Tell the C speed thread to run the tests", "C speed", []),
                (("C# speed", "C++ build"), "Tell the C++ speed thread to run the tests", "C++ speed", []),
                (("C# speed tests", "C++ speed tests"), "Tell the C++ speed thread to run the tests", "C++ speed", ["C++ speed tests"]),
                (("Menu", "Price"), "Tell the Update thread in T3 Code to run the tests", "Update", []),
                (("Menu", "Price"), "In T3 Code, tell the Update thread to run the tests", "Update", []),
                (("Menu", "Price"), "Send run the tests to the Update thread in T3 Code", "Update", []),
                (("Update", "Price"), "Tell the Update thread in T3 Code to run the tests", "Update", ["Update"]),
                (("Claude Update", "Price"), "Tell the T3 Code Update thread in Claude to run the tests", "the T3 Code Update thread in Claude", [])):
            a, h, g = called(*titles, "Weather", "Calendar")
            a.hub.apps["claude"].rows[:] = [("k1", "Update" if "in Claude" not in said else "Menu", IDLE, 5, "")]
            h.yes, h.said, n = True, said, len(W.calls)
            result = says(lambda: a.serve(dict(act="send", to=names, text="Run the tests"), g))
            at = {t["id"]: t["title"] for t in W.threads}
            went = [at[c[0][2]] for c in W.calls[n:] if c[0][:2] == ["thread", "send"]]
            check(f"{said}, planner {names}", went == want and not any(ad.sent for app, ad in a.hub.apps.items() if app != "t3"), (went, h.asked, result))
        a, h, g = called("Update", "T3 Code Update", "Price list")
        for name, title in (("the T3 Code Update thread in T3 Code", "T3 Code Update"), ("T3 Code Update", "T3 Code Update"), ("the T3 Code Update thread", "T3 Code Update"), ("the T three code update thread in T3", "T3 Code Update"),
                            ("the latest T3 Code Update thread", "T3 Code Update"), ("the T3 Code updates thread in T3 Code", "T3 Code Update"), ("the Update thread in T3 Code", "Update"), ("the update one", "Update"), ("update in T3 Code", "Update"),
                            ("the T3 Code price list thread", "Price list"), ("the price list thread in T3 Code", "Price list")): finds(a, g, name, title); finds(a, g, name, title, reach=False)
        n = len(W.calls); h.yes = False; h.said = "tell the T3 Code Update thread to run the tests"; h.asked.clear(); says(lambda: a.serve(dict(act="send", to="the T3 Code Update thread in T3 Code", text="Run the tests"), g))
        check("he sees that very one before it goes out", len(h.asked) == 1 and "T3 Code Update" in str(h.asked) and not [c for c in W.calls[n:] if c[0][:2] == ["thread", "send"]], h.asked)
        h.yes = True; says(lambda: a.serve(dict(act="send", to="the T3 Code Update thread in T3 Code", text="Run the tests"), g)); check("and there it goes", [c for c in W.calls if c[0][:2] == ["thread", "send"]][-1][0][2] == W.threads[1]["id"], W.calls[-1])
        check("is it done yet: of that one too", (s := quick(a, "is the t3 code update thread done yet", g)) and a.find(s["name"], only=["t3"], window=g)["title"] == "T3 Code Update", s)
        h.yes = True                                # a model can take the name apart, or leave the app out: what stood together in what he said is one name
        for said, names, sent, card in (("Tell the T3 Code Update thread to run the tests", ["T3 Code", "Update"], ["T3 Code Update"], True), ("Tell the T3 Code Update thread to run the tests", ["Update"], ["T3 Code Update"], True), ("Tell the T3 Code Update thread to run the tests", ["Update", "T3 Code"], ["T3 Code Update"], True),
                                        ("Tell the T3 Code Update thread to run the tests", "Update in T3 Code", ["T3 Code Update"], True), ("Tell the Update thread in T3 Code to run the tests", "T3 Code Update", ["Update"], False),
                                        ("Tell the Update thread in T3 Code to run the tests", ["T3 Code", "Update"], ["Update"], False), ("Tell the Update and Price list threads in T3 Code to run the tests", ["T3 Code", "Update", "Price list"], ["Update", "Price list"], None),
                                        ("Tell the update thread in T3 Code and the T3 Code Update thread to run the tests", ["Update", "T3 Code Update"], ["T3 Code Update", "Update"], None)):
            n = len(W.calls); h.said = said; h.asked = []; got = says(lambda: a.serve(dict(act="send", to=names, text="Run the tests"), g)); at = {t["id"]: t["title"] for t in W.threads}
            went = [at[c[0][2]] for c in W.calls[n:] if c[0][:2] == ["thread", "send"]]; check(f"{said}, to {names}", sorted(went) == sorted(sent) and (card is None or bool(h.asked) == card), (went, h.asked, got))
        for said, names, text, want in (("Tell T3 Code and Update to run the tests", ["T3 Code", "Update"], "Run the tests", ["T3 Code", "Update"]), ("Tell T3 Code, Update and Codex to run the tests", ["T3 Code", "Update", "Codex"], "Run the tests", ["T3 Code", "Update", "Codex"]),
                                        ("Tell T3 Code and the T3 Code Update thread to run the tests", ["T3 Code", "Update"], "Run the tests", ["T3 Code", "T3 Code Update thread"]), ("Tell the Update thread that the T3 Code Update thread is done", ["Update"], "The T3 Code Update thread is done", ["Update"]),
                                        ("Tell Claude and the Update thread in T3 Code to run the tests", ["Claude", "T3 Code", "Update"], "Run the tests", ["Claude", "Update thread in T3 Code"]), ("Ask the T3 Code C++ thread how far it is", ["T3 Code", "C++"], "How far are you?", ["T3 Code C++ thread"]),
                                        ("Ask the T3 Code C++ thread how far it is", ["T3 Code", "C"], "How far are you?", ["T3 Code", "C"]), ("Tell the other thread in T3 Code to run the tests", ["T3 Code", "the other thread"], "Run the tests", ["T3 Code", "the other thread"]),
                                        ("Read the T3 Code Thread Safety thread", ["T3 Code", "Thread Safety"], "", ["T3 Code Thread Safety thread"]), ("Tell Hermes in T3 Code to run the tests", ["Hermes in T3 Code"], "Run the tests", ["Hermes in T3 Code"]), ("Tell the Update thread to run the tests", ["Update in T3 Code"], "Run the tests", ["Update in T3 Code"]),
                                        ("Tell the T3 Code Update thread and later the Update one to run the tests", ["T3 Code", "Update"], "Run the tests", ["T3 Code", "Update"]), ("Tell the Update one in Codex to run the tests", ["Codex", "Update"], "Run the tests", ["Update one in Codex"]), ("Ask the New one thread in Claude what is left", ["Claude", "New one"], "What is left?", ["New one thread in Claude"]),
                                        ("Tell the Login page in Claude and the Price list in Claude to stop", ["Claude", "Login page", "Claude", "Price list"], "Stop", ["Login page in Claude", "Price list in Claude"]), ("What do Claude and Codex say about the price", ["Claude", "Codex"], "", ["Claude", "Codex"]), ("do it", ["T3 Code", "Update"], "", ["T3 Code", "Update"])):
            h.said = said; got = a.together(names, text); check(f"{said}, to {names}: {want}", got == want, got)
        a, h, g = called("Update", "Plan for the T3 Code update", "Price list"); finds(a, g, "the T3 Code update thread in T3 Code", "Plan for the T3 Code update"); finds(a, g, "the update thread in T3 Code", "Update")
        a, h, g = called("Update", "Login page", "Price list"); finds(a, g, "the T3 Code Update thread in T3 Code", "Update"); finds(a, g, "the T3 Code Update thread", "Update")
        a.hub.apps["claude"].rows[:] = [("k1", "T3 Code Update", IDLE, 5, "")]; a.look(); got = says(lambda: a.find("the T3 Code Update thread", reach=True, window=g)); check("a chat in Claude is called just that: he is asked", "Update in T3 Code, or T3 Code Update in Claude?" in got, got)
        finds(a, g, "the T3 Code Update chat in Claude", "T3 Code Update"); finds(a, g, "the Update thread in T3 Code", "Update"); finds(a, g, "the T3 Code Update thread in T3 Code", "Update")
        for other, titles in (("Claude", ("Price list", "Update", "Login page")), ("Codex", ("Update", "Price list", "Login page"))):         # the app that he names beside the title is where it is
            a, h, g = called(*titles); a.hub.apps["claude"].rows[:] = [("k1", f"{other} Update", IDLE, 5, "")]; a.look()
            for where in ("the {} Update thread in the T3 Code app", "the {} Update thread on T3 Code desktop", "in T3 Code the {} Update thread", "the T3 Code {} Update thread", "the {} Update thread in T3 Code"): finds(a, g, where.format(other), "Update")
            finds(a, g, f"the {other} Update chat in Claude", f"{other} Update"); finds(a, g, f"the {other} Update chat in the Claude app", f"{other} Update")
        a, h, g = called("T3 Update", "T3 Code Update", "Price list"); finds(a, g, "the T3 Code Update thread in the T3 Code app", "T3 Code Update"); finds(a, g, "the T3 Code Update thread", "T3 Code Update"); finds(a, g, "the T3 Update thread", "T3 Update")
        a, h, g = called("Safety", "Thread Safety", "Project plan", "Plan"); finds(a, g, "the Thread Safety thread in T3 Code", "Thread Safety"); finds(a, g, "the thread safety one", "Thread Safety"); finds(a, g, "the Safety thread in T3 Code", "Safety"); finds(a, g, "the project plan thread", "Project plan"); finds(a, g, "the plan thread", "Plan")
        a, h, g = called("Login page", "The Login page", "Price list"); got = says(lambda: a.find("the login page thread in T3 Code", reach=True, window=g)); check("a longer title is no better if only \"the\" makes it longer: he is asked", "Which one in T3 Code" in got, got)
        for reach in (True, False):
            a, h, g = called("Claude pricing", "Update", "Price list"); a.hub.apps["claude"].rows[:] = [("k1", "Claude Code pricing", IDLE, 5, "")]; a.look(); got = says(lambda: a.find("the Claude pricing thread", reach=reach, window=g)); check("nearly the same title in two apps: he is asked", "Which one" in got and "in T3 Code" in got, got)
        a, h, g = called("Update", "Update", "Price list"); got = says(lambda: a.find("the update thread in T3 Code", reach=True, window=g)); check("two of the very same name: he is asked", "Which one in T3 Code: Update" in got, got)
        a, h, g = called("Claude pricing", "Pricing", "Price list"); finds(a, g, "the Claude pricing thread in T3 Code", "Claude pricing"); finds(a, g, "the pricing thread in T3 Code", "Pricing")
        a.hub.apps["claude"].rows[:] = [("k1", "Pricing", IDLE, 5, ""), ("k2", "Claude pricing", IDLE, 6, "")]; a.look(); finds(a, g, "the Claude pricing chat in Claude", "Claude pricing"); finds(a, g, "the pricing chat in Claude", "Pricing")
    finally:
        for t, title in zip(W.threads, was): t["title"] = title


def by_project():
    was = W.threads
    W.threads = [thread("a1", "Login page", 40), thread("b2", "Login page", 10, "p2"), thread("c3", "Price list", 60, "p2")]
    W.projects.append(dict(id="p7", title="Codex tools", workspaceRoot=W.projects[0]["workspaceRoot"]))
    try:
        name = "the login page thread in weather notes"
        a, h, g, _, shown = made(at="c3")
        def find(to, **more):
            return says(lambda: a.find(to, window=g, **more)["id"])
        for reply in (name, "the one in weather notes", "weather notes", "the weather notes one", "Weather-Notes", "the one in lamp shop"):
            question = find("the login page thread")
            got = find(reply)
            check(f"Which one? {reply}", "Which one" in question and got == ("a1" if "lamp" in reply else "b2"), (question, got))
        check("a project alone without a question is no title", "Trouble" in find("weather notes"))
        for reply in ("weather notes", "the one in lamp shop", "the weather notes one", "the login page thread in lamp shop"):
            question = says(lambda: a.serve(quick(a, "open the login page thread", g), g))
            step = quick(a, reply, g)
            shown.clear()
            check(f"open after the answer {reply}", "Which one" in question and step and says(lambda: a.serve(step, g)) is None
                  and shown == (["a1"] if "lamp" in reply else ["b2"]), (question, step, shown))
        for reply in ("weather notes", name):
            find("the login page thread")
            W.threads[1]["id"] = "replacement"
            a.hub["t3"]._last = 0.0, None
            check(f"the one offered is gone: {reply}", "Which" in find(reply))
            W.threads[1]["id"] = "b2"
            a.hub["t3"]._last = 0.0, None
        W.threads.append(thread("d4", "Weather notes", 30))
        a.hub["t3"]._last = 0.0, None
        find("the login page thread")
        check("a project answer is not another title", find("weather notes") == "b2")
        W.threads.pop()
        a, h, g, _, shown = made(at="c3")
        def move_while_opening(_):
            W.threads[1]["projectId"] = "p1"
            a.hub["t3"]._last = 0.0, None
            return g
        h.desktop.open = move_while_opening
        try:
            result = says(lambda: a.serve(dict(act="go", to=name), None))
            check("still the same project before opening", "Trouble" in str(result) and not shown, (result, shown))
        finally:
            W.threads[1]["projectId"] = "p2"
        a, h, g, _, shown = made(at="c3")
        step = quick(a, "open " + name, g)
        check("open by title and project at once", step and says(lambda: a.serve(step, g)) is None and shown == ["b2"], (step, shown))
        step = quick(a, "is " + name + " done yet", g)
        check("ask for the state by title and project", step and step["act"] == "doing" and find(step["name"], only=["t3"]) == "b2", step)
        a.read = lambda r: r["id"]
        check("read the one in that project", says(lambda: a.serve(dict(act="read", to=name), g)) == "b2")
        def planned_read(a, h, g, expected):
            reads = []
            a.read = lambda r: reads.append(r["id"])
            for request in ("Read " + name, "What did " + name + " say?", "What else did " + name + " say?",
                            "Read the Login page in Weather Notes thread"):
                h.order = request
                reads.clear()
                result = says(lambda: a.serve(dict(act="read", to="the price list thread in T3 Code"), g))
                check(request, reads == expected, (reads, result))
        planned_read(a, h, g, ["b2"])
        for request in ("Read " + name, "Read the Login page in Weather Notes thread"):
            a, h, g, *_ = made()
            check("before replacement he was offered two", "Which one" in find("the login page thread"))
            W.threads[1]["id"] = "replacement"
            try:
                a.hub["t3"]._last = 0.0, None
                h.order, reads = request, []
                a.read = lambda r: reads.append(r["id"])
                result = says(lambda: a.serve(dict(act="read", to=name), g))
                check("a replacement cannot answer for the offered thread", not reads, (reads, result))
            finally:
                W.threads[1]["id"] = "b2"
        a, h, g, *_ = made("tell " + name + " to run the tests", at="c3")
        sent = lambda: [c[0][2] for c in W.calls if c[0][:2] == ["thread", "send"]]
        before = sent()
        send = lambda: a.serve(dict(act="send", to=name, text="Run the tests"), g)
        says(send)
        check("he sees the project before it goes out", h.asked and "weather notes" in h.asked[-1].lower() and sent() == before, h.asked)
        h.yes = True
        says(send)
        check("after yes it goes to that project", sent() == before + ["b2"], sent()[len(before):])
        # A unique thread named without a project uses the same localized preview.
        from unittest.mock import patch
        with patch.object(agents.tongue, "code", "es"):
            service, host, window, *_ = made("tell the price list thread in T3 Code to propose an update")
            before = sent()
            result = says(lambda: service.serve(dict(act="send", to="the price list thread in T3 Code", text="Review these two details today"), window))
            check("named without a project: local heading and literal rows", sent() == before and
                  host.asked == ["Send to T3 Code\nPrice list (weather notes)\nReview these two details today"], (host.asked, result))
        # The end of a long title may be the only part that distinguishes two recipients.
        title = 'Account "new" ' + 'beta ' * 12 + 'delta'
        W.threads[2]["title"] = title
        try:
            service, host, window, *_ = made(f"tell the {title} thread in T3 Code to propose an update")
            result = says(lambda: service.serve(dict(act="send", to=f"the {title} thread in T3 Code", text="Review these two details today"), window))
            check("the full literal title is shown before sending", sent() == before and
                  len(host.asked) == 1 and title in host.asked[0], (host.asked, result))
        finally:
            W.threads[2]["title"] = "Price list"
        check("no project of that name", "Which one" in find("the login page thread in winter notes"))
        W.threads.append(thread("d4", "Login page", 20, "p2"))
        a, *_ = made()
        check("two in that project", "Which one" in find(name, reach=True))
        find("the login page thread")
        check("the short answer still fits two", "Which one" in find("weather notes"))
        planned_read(*made()[:3], [])
        W.threads[-1] = thread("d4", "Login page in weather notes", 20)
        a, *_ = made()
        for to in ("the login page in weather notes thread", name):
            check(f"the whole title wins: {to}", (got := find(to, reach=True)) == "d4", got)
        planned_read(*made()[:3], ["d4"])
        W.threads[-1] = thread("d4", "Login page", 20, "p7")
        a, *_ = made()
        check("an app's name in a project", (got := find("the login page thread in codex tools", reach=True)) == "d4", got)
        find("the login page thread")
        check("the same in a short answer", (got := find("codex tools")) == "d4", got)
        W.projects[-1]["title"] = "Codex"
        a, *_ = made()
        find("the login page thread")
        check("the whole project name is an app's name", (got := find("the one in codex")) == "d4", got)
        check("the project named beside T3 Code", (got := find("the login page thread in codex in T3 Code")) == "d4", got)
    finally:
        W.threads = was
        W.projects.pop()


def last_hour():
    """"Read the last hour and give me a summary": of the thread that is open, and what he missed is everywhere."""
    a, h, g, *_ = made(at="c3"); mind = []; h.live = True; hides = privacy.names.hides
    h.brain = lambda kind, whose: SimpleNamespace(ask=lambda text, before: before() or mind.append(text) or dict(final="All is well."))
    approvals = []
    h.forget = lambda owner: None
    h.approve = lambda what: approvals.append(what) or True
    W.talk["c3"], W.talk["a1"] = [("user_message", "Look at the lamp price"), ("assistant_message", "The lamp costs ten now.")], [("user_message", "Fix the login"), ("assistant_message", "The login works.")]
    def hears(text):
        mind.clear(); approvals.clear(); h.said = text; step = quick(a, text, g); first = step and says(lambda: a.serve(step, g)); end = time.time() + 5
        while a.summing() and time.time() < end: time.sleep(.02)
        return step and step["to"], first, "".join(mind)
    for text in ("Read the last hour and give me a summary", "Sum up the last two hours", "Catch me up on this thread"):
        to, first, asked = hears(text); check(f'"{text}": the one that is open', to == ["this thread"] and "Reading Price list in T3 Code" in first and "ten now" in asked and "login works" not in asked, (to, first, asked[-300:]))
    for text in ("What did I miss?", "What happened in the last hour?", "What did my agents do in the last hour?", "Catch me up"):
        to, first, asked = hears(text); check(f'"{text}": all of them only by name or with approval', to == [] and bool(approvals) == ("my agents" not in text) and "ten now" in asked and "login works" in asked, (to, first, asked[-300:]))
    to, first, asked = hears("What did Codex do in the last hour?"); check("Codex works in T3 Code as well", to == ["codex"] and "ten now" in asked and "The user: Send the report" in asked and "Fix the Firefox menu" not in asked, (to, first, asked[-600:]))
    apps = a.hub.apps; a.hub.apps = {"t3": apps["t3"]}; to, first, asked = hears("What did Claude do in the last hour?"); check("Claude is there in T3 Code only", to == ["claude"] and "Reading one chat" in first, (to, first)); a.hub.apps = apps
    check("and then \"go there\" is the one that was summed up", hears("Catch me up on the login page thread")[0] == ["the login page thread"] and (a.lately() or {}).get("id") == "a1", a.lately())
    g.at = g.url = ""; g.read(); to, first, asked = hears("Read the last hour and give me a summary")
    check("no open thread never widens to all apps", to == ["this thread"] and "cannot see" in first and not asked, (to, first))
    g.at = "c3"; g.read()
    try: privacy.names.hides = lambda app, title="": "it" if "lamp-shop" in str(title).lower() else ""; a.look(); to, first, asked = hears("What did I miss?"); check("the threads of a private project are left out", "ten now" not in asked and "login works" not in asked, (first, asked[-300:]))
    finally: privacy.names.hides = hides; a.look()
    W.threads[2]["pullRequests"] = [dict(number=17, snapshot=dict(state="open"))]
    W.threads.extend(thread(f"new{i}", f"Job {i}", i) for i in range(80))
    try:
        to, first, asked = hears("Catch me up on this thread")
        check("an older thread is checked again beyond the panel before the summary", "Price list in T3 Code" in first and "ten now" in asked, first)
    finally:
        del W.threads[-80:]
        W.threads[2].pop("pullRequests")


if __name__ == "__main__":
    send_cancellation()
    new_cancellation()
    receipt_turns()
    question_receipts()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Server); PORT = server.server_address[1]; threading.Thread(target=server.serve_forever, daemon=True).start(); home(PORT)
    thread_coverage(); claude_registry(); codex_pages(); watch_access(); watch_requests(); watch_simultaneous(); provider_and_receipts(); custom_providers(); launch_preflight(); bound_references(); connection(); places(); sharp(); there(); stands(); sends(); meanwhile(); by_name(); last_hour(); whole_titles(); full_names()
    by_project()
    print("t3: " + (f"{len(BAD)} bad: {BAD}" if BAD else "all good") + f", after {time.time() - START:.0f} s"); sys.stdout.flush(); os._exit(bool(BAD))
