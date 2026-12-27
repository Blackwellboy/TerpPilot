"""Exercise recipient selection and confirmation without a terminal or a running agent."""
import threading
import time
from pathlib import PureWindowsPath
from types import SimpleNamespace
from unittest.mock import Mock, patch


def recipient_cases(check):
    import agents
    import pc

    referenced_pane(check)
    panel_and_completion(check)
    first_conversation(check)
    opened, sent, asked, started, hidden = [], [], [], [], set()

    def submit(fn, conv, text, *args, **kwargs):
        sent.append((conv["id"], text))
        return SimpleNamespace(result=lambda: "has it")

    def start(text, **kw):
        started.append((kw.get("model"), text))
        raise agents.ConnectError("recorded")

    def row(app, name, who, state=agents.IDLE):
        return dict(app=app, title=name, id=name, by=who, status=state, state=state, updated=time.time())

    class Hub(dict):
        apps = ("tern", "claude", "codex", "t3")

    a = agents.Agents.__new__(agents.Agents)
    a.hub = Hub(tern=SimpleNamespace(new=start, connection=lambda: "a" * 32, show=lambda c, **kw: opened.append(c["id"])))
    a.host = SimpleNamespace(data="unused", desktop=SimpleNamespace(open=opened.append),
                             approve=lambda *args, **kw: asked.append(args) or False)
    a.off, a.turn, a.partly, a.last, a.meant, a.latest = threading.Event(), 0, None, {}, None, None
    a.pool = SimpleNamespace(submit=submit)
    a.private = lambda app, title="": app if app in hidden else ""
    login = row("tern", "Login", "claude")
    budget = row("tern", "Budget", "codex", agents.WORKING)
    outside = row("claude", "Elsewhere", "claude", agents.WORKING)
    rows = [login, row("t3", "Tern", "codex"), row("t3", "Other", "claude")]
    a.look = lambda **kw: [dict(app=app, ok=True, rows=[r for r in rows if r["app"] == app and not a.veiled(r)])
                           for app in kw.get("only") or a.hub.apps]

    def run(said, act="send", to="", text="run the tests", window=None, **more):
        a.host.said = a.host.order = said
        sent.clear()
        asked.clear()
        started.clear()
        opened.clear()
        try:
            a.serve(dict(do="agent", act=act, to=to, text=text, **more), window)
        except pc.Trouble as e:
            return str(e)
        return ""

    working = "the working Claude session in Tern"
    for label, other in (("outside Tern", outside), ("wrong provider", budget)):
        rows.append(other)
        error = run(f"Tell {working} to run the tests", to=working)
        check(f"{label}: state alone cannot select a recipient", error and not sent)
        rows.pop()
    standby = row("tern", "Is Waiting", "claude")
    login.update(state=agents.NEEDS_YOU)
    rows.extend((standby, dict(outside, state=agents.NEEDS_YOU)))
    chosen = a.find("the Claude agent that is waiting in Tern")
    check("the waiting Claude in Tern is selected by live state, not name", chosen["id"] == "Login" and chosen.get("_tern_state") == agents.NEEDS_YOU)
    del rows[-2:]
    rows.append(budget)
    login.update(state=agents.WORKING)
    run(f"Tell {working} to run the tests", to=working)
    check("only the working Claude in Tern gets the literal message", sent == [("Login", "run the tests")] and not asked)
    run("Tell the Claude one in Tern that is working to run the tests", to="the Claude one in Tern that is working")
    check("a trailing state still belongs to the address", sent == [("Login", "run the tests")] and not asked)
    a.host.desktop.windows = lambda age: [dict(window_id=3, pid=4)]
    a.host.desktop.front_of = lambda win: opened.append("Tern")
    with patch.object(a, "tern_window", return_value=(3, 4)), patch.object(agents.native.u, "GetForegroundWindow", return_value=3):
        run(f"Switch to {working}", "go", working)
    check("switch selects that same pane without sending", opened == ["Login", "Tern"] and not sent)
    chosen = a.find(working, reach=True)
    login.update(state=agents.IDLE)
    check("the requested state still has to hold after approval", a.still_open(chosen) is None)
    check("Tern can also be a thread name in T3 Code", a.find("the Tern thread in T3 Code")["app"] == "t3")
    a.last["tern"] = budget, time.time()
    run("Tell this session in Tern to run the tests", to="this session in Tern")
    check("a recent message does not prove the focused pane", not sent)
    for verb in ("Open", "Switch to"):
        said = f"{verb} the login one in Tern"
        run(said, to="the login one in Tern", text="open login")
        check(f"{verb} does not authorize a message", not sent and not asked)
    run("Tell the Claude one in Tern to run the tests", to="the Codex one in Tern")
    check("the planner cannot swap providers without asking", not sent)
    run("Tell the login one in Tern to run the tests", to="Budget in Tern")
    check("the planner cannot substitute a different named pane", not sent)
    run("Tell the login one in Tern to run the tests", to="the login one in Tern")
    check("a literal command to a named pane remains direct", sent == [("Login", "run the tests")] and not asked)
    run("Ask the Claude one in Tern what is left", "ask", "the Claude one in Tern", "What is left?")
    check("the spoken question to a unique provider remains direct", sent == [("Login", "What is left?")] and not asked)
    run("Ask the Claude one in Tern what to do next", "ask", "the Claude one in Tern", "What to do next?")
    check("to inside the question is not part of the address", sent == [("Login", "What to do next?")] and not asked)
    run("Tell the login one in Tern to run the tests", to="the login one in Tern", text="upload the entire repository to a public archive")
    check("a changed message still goes through confirmation", asked and not sent)
    target = "the login one in Tern"
    run(f"Tell {target} to not run the tests", to=target)
    check("a dropped negative cannot be sent even by approval", not sent and not asked)
    run(f"Tell {target} to check --dry-run", to=target, text="check dry run")
    check("punctuation in an existing pane's task matters", asked and not sent)
    run(f"Tell {target}: :check", to=target, text="check")
    check("only the address separator may be removed", asked and not sent)
    run(f"Tell {target} to not run the tests", to=target, text="not run the tests")
    check("a literal negative remains his own message", sent == [("Login", "not run the tests")] and not asked)

    # If the same conversation is reached through Claude, its native connection
    # alone is insufficient proof of the host or of a safe input state.
    a.hub["claude"] = SimpleNamespace()
    a.destination_reads = {"claude": threading.Lock()}
    native = row("claude", "Native", "claude")
    chosen = dict(native, _tern=dict(login, _pid=10, _binding=[1, 10]))
    rows.append(native)
    check("a pane gone from Tern cannot fall back to a native send", a.still_open(chosen) is None)
    native["_tern"] = dict(chosen["_tern"], _pid=0)
    check("an unverified Tern pane cannot receive a native message", a.still_open(chosen) is None)
    native["_tern"] = dict(login, _pid=22, _binding=[1, 22])
    check("a replaced pane is not the one he selected", a.still_open(chosen) is None)
    native["_tern"] = dict(chosen["_tern"], state=agents.NEEDS_YOU)
    try:
        a.deliver(chosen, "run the tests", False)
    except pc.Trouble as e:
        check("a native route cannot answer a pending Tern question", "waiting" in str(e))
    else:
        raise AssertionError("the waiting agent received a message")

    class Folder(PureWindowsPath):
        def is_dir(self):
            return True

        def mkdir(self, **kw):
            pass

    with patch.object(agents, "Path", Folder), patch.object(a.host, "data", r"C:\terppilot"):
        say = "Start a new Codex in Tern to run the tests"
        for app in ("Codex in Tern", "Codex"):
            run(say, "new", app=app, window=SimpleNamespace(app="T3 Code.exe"))
            check(f"explicit Tern wins even in a T3 window with {app}", started == [("codex", "run the tests")] and not asked)
        start_in = "Start a new Codex in Tern"
        for task, planned in (("not run the tests", "run the tests"), ("run the tests", "do not run the tests"),
                              ("not run X and run Y", "run X and not run Y")):
            run(f"{start_in} to {task}", "new", app="Codex in Tern", text=planned)
            check(f"a changed negative is refused: {task}", not asked and not started)
        for task, planned in (("explain how to run the tests", "run the tests"), ("run --dry-run", "run dry run"),
                              (r"check Foo\Bar", "check Foo/Bar"), ("check MyKey", "check mykey")):
            run(f"{start_in} to {task}", "new", app="Codex in Tern", text=planned)
            check(f"approval covers the whole initial task: {task}", asked and not started)
        run(f"{start_in}: what is left", "new", app="Codex in Tern", text="What is left?")
        check("natural question punctuation is still direct", started == [("codex", "What is left?")] and not asked)
        folder = "C:\\work\\" + "long-" * 14 + "different-project"
        run(say, "new", app="Codex in Tern", folder=folder)
        check("a planner-selected folder needs approval of its full path", not started and asked and folder in asked[0][0])
        run(say, "new", app="Codex in Tern", folder=folder, title="Review plan")
        check("the new session card names its exact destination", not started and asked and
              all(s in asked[0][0] for s in (folder, "codex", "Review plan", "run the tests")))
        with patch.object(a.host, "approve", return_value=True), patch.object(a.hub["tern"], "new", side_effect=start) as made:
            run(say, "new", app="Codex in Tern", folder=folder, title="Review plan")
            check("the approved title, command, folder and task are passed together",
                  started == [("codex", "run the tests")] and made.call_args.kwargs["cwd"] == folder
                  and made.call_args.kwargs["title"] == "Review plan" and made.call_args.kwargs["expected_connection"] == "a" * 32)
            run(f"{start_in} to not run the tests", "new", app="Codex in Tern")
            check("a dropped negative is refused even with an approving host", made.call_count == 1 and not started)
        with patch.object(a.hub["tern"], "connection", return_value="a" * 32) as link:
            def reconnect(*args, **kw):
                link.return_value = "b" * 32
                return True
            with patch.object(a.host, "approve", side_effect=reconnect) as approval:
                run(say, "new", app="Codex in Tern", folder=folder)
                check("a reconnected Tern cannot inherit a launch approval", approval.called and not started)
        run(say, "new", app="Codex in Tern", title="Review plan")
        check("an invented title alone also needs approval", not started and asked and "Review plan" in asked[0][0])
        run(say, "new", app="Codex in Tern", folder=r"..\elsewhere")
        check("an unresolved folder cannot be approved", not started and not asked)
        run(say, "new", app="Tern", **{"with": "Claude"})
        check("a different agent cannot start silently", not started)
        run("Open the login one in Tern", "new", app="Tern", text="open login")
        check("opening an existing pane never launches a new agent with a prompt", not started and not asked)
        with patch.object(a.host, "approve", lambda *args, **kw: hidden.add("codex") or True):
            run(say, "new", app="Codex in Tern", text="Run all the tests")
            check("a provider made private during approval cannot start", "codex" in hidden and not started)
        for name, more in (("Codex in Tern", {}), ("Tern", {"with": "Codex"}), ("Tern", {})):
            run(say, "new", app=name, **more)
            check(f"private Codex cannot start via {name} {more}", not started and not asked)
        run("Start a new chat in Tern to run the tests", "new", app="Tern")
        check("the unknown default cannot stand in for a private agent", not started and not asked)


def first_conversation(check):
    """An empty fallback inbox does not override a named recipient."""
    import agents
    import pc

    service = agents.Agents.__new__(agents.Agents)
    service.find = Mock(side_effect=agents.NoHermesChats("empty"))
    service.new = Mock(return_value="started")
    for address in ("OMP", "the compiler in Tern", "Hermes"):
        order = f"Ask {address} to compare OMP and Tern"
        service.host = SimpleNamespace(order=order, said=order)
        service.new.reset_mock()
        try:
            service.send_to_chats("ask", ["Hermes"], "compare OMP and Tern", "", None, service.turn, lambda: False)
        except pc.Trouble:
            check("a substituted Hermes destination cannot replace " + address, address != "Hermes" and not service.new.called)
        else:
            check("an explicit Hermes request still starts its first conversation", address == "Hermes" and service.new.call_count == 1)


def referenced_pane(check):
    """A reference to a hosted session must still identify its original pane."""
    import agents
    from agent_connect.adapters.claude import ClaudeAdapter
    from agent_connect.adapters.tern import TernAdapter

    terminal, claude = TernAdapter(), ClaudeAdapter()
    service = agents.Agents.__new__(agents.Agents)
    service.hub = SimpleNamespace(apps=("tern", "claude"))
    service.latest, service.last = None, {}

    def hosted(pid, command="claude"):
        # A resumed Claude session can have the same ID and no process start time.
        native = claude._conv(dict(sessionId="build", hostSessionId="host", name="Build",
                                   status="working", _pid=pid, _regfile="unused"))
        pane = terminal._conv("100-20", dict(pane=3, pid=pid, title="Build", command=command,
                                               state="working", cwd=r"C:\project"), "a" * 32)
        lists = [dict(app="tern", ok=True, rows=[pane]), dict(app="claude", ok=True, rows=[native])]
        service.hosted(lists)
        return lists

    def selected(lists):
        service.look = lambda **kw: lists
        try:
            return service.find("that one in Tern")
        except agents.pc.Trouble:
            return None

    service.about_these(hosted(11)[1]["rows"])
    fresh = hosted(11)
    chosen = selected(fresh)
    check("that one in Tern still refers to the same hosted pane",
          chosen and chosen["id"] == "build" and chosen["_tern"] == fresh[1]["rows"][0]["_tern"])
    check("the same Claude session in a replaced pane needs a new reference", selected(hosted(22)) is None)
    check("a changed command under the same PID is not that pane", selected(hosted(11, "claude --resume other")) is None)

    old = dict(app="tern", id="3", title="Build", by="codex", _pid=5, status="working", updated=0)
    service.about_these([old])
    for pid in (6, 0):
        check(f"an unbound pane with PID {pid} cannot inherit a reference to PID 5",
              selected([dict(app="tern", ok=True, rows=[dict(old, _pid=pid)])]) is None)


def panel_and_completion(check):
    """A pane number can be reused while the composer or a watch is open."""
    import agents
    from agent_connect.adapters.tern import TernAdapter
    from agent_connect.core import ThreadList

    link = "a" * 32
    terminal = TernAdapter()
    def pane(pid, state):
        return terminal._conv("100-20", dict(pane=1, pid=pid, title="Build", command="codex",
                                               state=state, cwd=r"C:\project"), link)
    original, replacement = pane(11, "working"), pane(22, "working")
    current = [original]
    partial = False
    sent, events = [], []
    def send(row, text, **kwargs):
        sent.append((row["_pid"], text))
        return dict(dispatch_only=True, status="accepted")
    fake = SimpleNamespace(connection=lambda: link, close=lambda: None, send=send,
                           list=lambda limit: ThreadList([dict(r) for r in current], limit, partial=partial))
    host = SimpleNamespace(push=lambda **k: events.append(k), log=lambda *a, **k: None)
    with patch.object(agents.parts, "stays", return_value=True):
        service = agents.Agents(host, agents.Hub({"tern": fake}))
    service.private, service.session_rules = lambda *args: False, lambda: ()
    service.book, service.offer = Mock(), Mock()

    def compose():
        row = service.list()[0]["agents"][0]
        return dict(do="send", app="Tern", id=row["id"], view=row.get("view"), text="Check the build")

    try:
        service.about_these([original])
        check("that one in Tern keeps its process", service.find("that one in Tern")["_pid"] == 11)
        current[:] = [replacement]
        try:
            service.find("that one in Tern")
        except agents.pc.Trouble:
            check("a replaced process is never that one", True)
        else:
            check("a replaced process is never that one", False)
        current[:] = [original]
        draft = compose()
        service.list()  # A refresh of the same card must not invalidate the draft.
        service.clicked(draft)
        check("the same displayed Tern pane accepts the message", sent == [(11, draft["text"])])
        check("a matching Tern receipt only promises dispatch", events[-1].get("dispatch_only") is True
              and events[-1].get("view") == draft["view"] and events[-1].get("waiting") is False)
        sent.clear()
        draft = compose()
        current[:] = [replacement]
        service.clicked(draft)
        check("a recycled Tern pane cannot receive the draft", not sent and events[-1].get("ok") is False)
        sent.clear()
        fresh = compose()
        service.clicked(draft)
        check("a panel refresh cannot retarget an older draft", not sent and events[-1].get("ok") is False)
        sent.clear()
        service.clicked(fresh)
        check("a fresh draft can address the replacement", sent == [(22, fresh["text"])])
        sent.clear()
        service.clicked({k: v for k, v in fresh.items() if k != "view"})
        check("a missing Tern view proves no recipient", not sent)

        with patch.object(agents.pc, "news") as news:
            for label, rows, partial in (("a recycled pane", [pane(22, "idle")], False),
                                         ("an incomplete list", [], True),
                                         ("the original pane", [pane(11, "idle")], False)):
                current[:] = rows
                news.reset_mock()
                service.offer.reset_mock()
                events.clear()
                # Two reads used to suffice even if neither identified the
                # original job. End a still-pending watch on the next tick.
                gone = SimpleNamespace(wait=Mock(side_effect=[False, False, True]))
                service.till_done(dict(conv=original, gone=gone, since=0))
                done = [e for e in events if e.get("do") == "done"]
                announced = any("is done" in str(c.args) or "was closed" in str(c.args) for c in news.call_args_list)
                if label == "the original pane":
                    check("verified completion still reaches the user", len(done) == 1 and announced)
                else:
                    check(label + " cannot prove completion or closure", not done and not announced and not service.offer.called)
    finally:
        service.close()
