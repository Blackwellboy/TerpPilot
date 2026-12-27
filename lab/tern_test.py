"""The agents in Tern (src/agent_connect/adapters/tern.py), and finding them by voice (agents.py), with a made-up window and made-up chats. No Tern, no model, no window.

    python lab/tern_test.py
"""
import json, os, shutil, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HOME, bad = Path(tempfile.mkdtemp(prefix="terppilot-tern-")), []
os.environ["TERN_CONFIG_DIR"] = os.environ["PI_CODING_AGENT_DIR"] = str(HOME)        # never his own
from agent_connect.adapters import tern as N
from agent_connect.core import Adapter, ConnectError, NotOpen
from agent_connect.hub import Hub

LINK = "a" * 32
BOX, W = HOME / "plugin-data/terppilot", "1798352736-845"; BOX.mkdir(parents=True)


def check(what, ok, more=""):
    print(("  ok    " if ok else "  WRONG ") + what + ("" if ok or more == "" else f"   {more}"), flush=True); ok or bad.append(what)


def refused(what, kind=ConnectError):
    try: what()
    except Exception as e: return str(e) if type(e) is kind else f"WRONG KIND {e!r}"
    return ""


def card(*agents, window=W, at=None):
    (BOX / f"{window}.json").write_text(json.dumps(dict(v=2, connection=LINK, window=window, at=at or time.time(), agents=agents)), "utf-8")


def agent(pane, title, state="idle", command="claude", said="", **more):
    return dict(dict(pane=pane, title=title, state=state, command=command, said=said, pid=pane * 10, cwd="C:\\work\\shop"), **more)


def plugin(does, off):
    """The other side: takes each letter by deleting it, and says what came of it, as bridges/tern does."""
    def run():
        while not off.is_set():
            for f in BOX.glob("*.msg"):
                try: m = json.loads(f.read_text("utf-8")); f.unlink()
                except OSError: continue
                try: back, name = does(m), ".yes"
                except ValueError as e: back, name = dict(why=str(e)), ".no"
                if back is not None: N.mailbox.write(str(f.with_suffix(name)), json.dumps(back))
            time.sleep(.01)
    t = threading.Thread(target=run, daemon=True); t.start(); return t


def who_there_is():
    ad = N.TernAdapter()
    with patch.object(N.procs, "pids", return_value=set()): check("Tern is closed", "Tern is not open" in refused(ad.list, NotOpen))
    with patch.object(N.procs, "pids", return_value={5}): check("open and not connected: what to do", "connect tern" in refused(ad.list, NotOpen))
    N.stage(Path(N.plugin()), LINK)
    card(agent(1, "\u2733 Fix the login page", "working"), agent(2, "", "waiting_input", command='"C:\\Program Files\\codex.exe" --x'), agent(3, "gone", "exited"), agent(4, "Prices", command="omp"))
    rows = {r["id"]: r for r in ad.list()}
    check("each with its state, and none that has ended", {i: r["state"] for i, r in rows.items()} == {"1": "working", "2": "needs_you", "4": "idle"}, rows)
    check("the name without the sign in front, or else the folder", (rows["1"]["title"], rows["2"]["title"]) == ("Fix the login page", "shop"))
    check("whose agent each one is", [rows[i]["by"] for i in "124"] == ["claude", "codex", "omp"])
    card(agent(1, "Fix the login page")); check("one that was seen at work is done now, and one that was idle all the time is not", ad.list()[0]["state"] == "done")
    card(agent(1, "Fix the login page"), window="2-2"); check("the same one in two windows is one", len(ad.list()) == 1); (BOX / "2-2.json").unlink()
    card(agent(1, "x"), at=time.time() - 60)
    with patch.object(N.procs, "pids", return_value=set()): check("a window that has not been heard of for a while is closed", "not open" in refused(ad.list, NotOpen))


def writes():
    ad, got, off, says = N.TernAdapter(), [], threading.Event(), dict(status="accepted"); card(agent(1, "Login", said="Old answer"))
    def does(m):
        got.append(m)
        if m["op"] == "read": return dict(said=says.get("said", ""))
        if says.get("why"): raise ValueError(says["why"])
        return says
    t = plugin(does, off); conv = ad.list()[0]; r = ad.send(conv, "run the tests", sender="TerpPilot", note="for him")
    check("only the current installation can open the message", got[0]["v"] == 2 and got[0]["connection"] == LINK)
    check("it goes to that window and that agent, with who it is from", (got[0]["op"], got[0]["window"], got[0]["pane"]) == ("send", W, 1) and got[0]["text"].startswith("[From TerpPilot, for him]"), got)
    check("dispatch is not proof of an answer", ad.landed(conv, r) == "dispatched" and "can't tell which message" in refused(lambda: ad.answer(conv, r)))
    card(agent(1, "Login", "working", said="Old answer")); check("at work", ad.busy(conv))
    card(agent(1, "Login", said="All passed"))
    check("being idle does not identify a reply", "read the latest" in refused(lambda: ad.answer(conv, r)))
    says.update(said="All passed")
    check("the latest message is read only on request", ad.read(conv)[-1]["text"] == "All passed" and got[-1]["op"] == "read")
    says.update(status="queued")
    r = ad.send(conv, "again"); card(agent(1, "Login", "working", said="All passed")); card(agent(1, "Login", said="All passed"))
    check("repeated words do not confirm a queued prompt", ad.landed(conv, r) == "queued" and "read the latest" in refused(lambda: ad.answer(conv, r)))
    says.update(status="accepted")
    n = len(got); check("a Stop before it is taken", "Stopped" in refused(lambda: ad.send(conv, "x", cancelled=lambda: True)) and len(got) == n)
    says.update(said="")
    check("an empty read stays empty", not ad.read(conv))
    says.update(why="it waits for you there. Answer that in Tern first"); check("one that waits for his OK takes no message for it", "waits for you" in refused(lambda: ad.send(conv, "yes"))); says.pop("why")
    says.update(shown=True); n = len(got); ad.show(conv); check("brought up", got[-1]["op"] == "show" and len(got) == n + 1); says.update(shown=False); check("or said that it was not", "did not come up" in refused(lambda: ad.show(conv)))
    n = len(got); card(agent(1, "Login", pid=77)); check("another program in the same place is not it", "changed" in refused(lambda: ad.send(conv, "x")) and len(got) == n)
    card(); check("closed meanwhile", "closed" in refused(lambda: ad.send(conv, "x"), NotOpen) and len(got) == n); off.set(); t.join()
    card(agent(1, "Login")); t2, off2 = None, threading.Event(); t2 = plugin(lambda m: None, off2)
    with patch.object(N.mailbox.time, "monotonic", side_effect=(x * .5 for x in range(10_000))): check("taken without a word about it: not sent twice, and said", "before you try again" in refused(lambda: ad.send(conv, "x"), N.mailbox.Uncertain))
    off2.set(); t2.join()


def starts():
    ad, off, got = N.TernAdapter(), threading.Event(), []; card()
    def does(m): got.append(m); card(agent(9, "claude", "working")); return dict(pane=9)
    check("a replaced installation never receives a new task",
          "changed" in refused(lambda: ad.new("check the links", cwd=str(HOME), expected_connection="b" * 32))
          and not list(BOX.glob("*.msg")))
    t = plugin(does, off); conv = ad.new("check the links", title="Links", model="claude", cwd=str(HOME), sender="TerpPilot")
    check("a new one, by the number that Tern gave it", (conv["id"], conv["title"], got[0]["op"], got[0]["command"], got[0]["cwd"]) == ("9", "Links", "new", "claude", str(HOME)), (conv, got))
    ad.new("x", cwd=str(HOME)); check("without a name it is the one that he chose in Tern", "command" not in got[-1]); off.set(); t.join()


class App(Adapter):
    def __init__(self, name, *rows): self.name, self.rows, self.sent, self.shown, self.made = name, rows, [], [], []
    def list(self, limit=20): return [dict(dict(app=self.name, state="idle", status="idle", updated=time.time(), extra="", steps=0), **r) for r in self.rows]
    def connection(self): return LINK
    def show(self, conv, *, notify=False): self.shown.append(conv["id"])
    def new(self, text, **how): self.made.append(how); raise ConnectError(self.name + ": enough")


def by_voice():
    import agents, pc
    session = "01a2b618-907c-76ee-baf8-48b0e83a7d89"
    history = f"C:\\x\\2026_{session}.jsonl"
    row = lambda i, title, by, **more: dict(dict(id=i, title=title, by=by, _pid=0, _file="", _said=""), **more)
    apps = dict(codex=App("codex"), agy=App("agy"), omp=App("omp", dict(id=session, title="Login", _file=history), dict(id="far", title="Prices")), claude=App("claude", dict(id="c1", title="Shop", _pid=os.getpid()), dict(id="c2", title="Garden", _pid=1 << 30)),
                tern=App("tern", row("1", "Login", "omp", _file=history), row("2", "shop", "claude", _pid=os.getppid()), row("3", "Prices", "codex")))
    def separately(native, panes):
        got = [dict(app=native[0]["app"], ok=True, rows=native), dict(app="tern", ok=True, rows=panes)]
        agents.Agents.hosted(got)
        return got[1]["rows"] == panes and not any(x.get("_tern") for x in native)

    other = row("4", "Other", "omp", _file=f"C:\\x\\{session}\\another.jsonl")
    check("a session ID in a folder cannot bind an unrelated chat", separately(
          [dict(app="omp", id=session, _file=history, status="idle")], [other]))
    same_pid = [dict(app="claude", id=i, _pid=10, status="idle") for i in ("one", "two")]
    check("a shared process cannot pick the last matching chat", separately(same_pid, [row("5", "Shop", "claude", _pid=10)]))
    check("two panes showing one process are not a unique pane", separately(same_pid[:1], [
          row("5", "One", "claude", _pid=10), row("6", "Two", "claude", _pid=10)]))
    opened = []; host = SimpleNamespace(said="", data=HOME, order="", log=lambda *a, **k: None, push=lambda **k: None, desktop=SimpleNamespace(open=opened.append))
    with patch.object(agents.parts, "stays", return_value=True): a = agents.Agents(host, Hub(apps))
    a.session_rules, a.private, a.allow = lambda: (), lambda *x: False, lambda *x, **k: None
    who = lambda name, **k: (lambda r: (r["app"], r["id"]))(a.find(name, **k))
    trouble = lambda f: refused(f, pc.Trouble)
    check("one that another list has too is one agent", who("login") == ("omp", session) and who("shop") == ("claude", "c1"))
    check("in Tern: those that are there, however they are reached", who("the login one in tern") == ("omp", session) and who("prices in tern") == ("tern", "3") and "garden" in trouble(lambda: a.find("garden in tern")).lower())
    check("by whose it is", who("the claude one in tern") == ("claude", "c1") and who("codex in tern") == ("tern", "3") and "no Antigravity" in trouble(lambda: a.find("antigravity in tern")))
    check("two of one name are a question", "Which one" in trouble(lambda: a.find("prices", reach=True)))
    apps["t3"] = a.hub.apps["t3"] = App("t3", dict(id="t1", title="Tern migration", by="claude", seen=0, pulls=[], linked=[]))
    check("a thread can contain Tern in its title", who("the tern migration thread in t3 code") == ("t3", "t1"))
    del a.hub.apps["t3"]
    window = dict(window_id=223, pid=11)
    host.desktop.windows = lambda age: [dict(window_id=110, pid=12, title="Tern"), window]
    host.desktop.front_of = opened.append
    with patch.object(agents.procs, "pids", return_value={11}), patch.object(agents.native, "titles", return_value=[(223, 11, "Work"), (110, 12, "Tern")]), \
            patch.object(agents.native.u, "GetForegroundWindow", return_value=223):
        a.go(dict(to="the login one in tern")); a.go(dict(to="the codex one in tern"))
        check("brought up: the selected tab, then its window by ID", apps["tern"].shown == ["1", "3"] and opened == [window, window])
        with patch.object(a, "tern_window", side_effect=[(223, 11), (224, 11)]):
            check("a changed native window is never raised", trouble(lambda: a.go(dict(to="the login one in tern"))) and len(opened) == 2)
        with patch.object(agents.native, "titles", return_value=[(223, 11, "Work"), (224, 11, "Home")]), \
                patch.object(apps["tern"], "show", return_value="Click the Tern notification.") as choose:
            check("two native windows use a targeted notification", "notification" in trouble(lambda: a.go(dict(to="the login one in tern")))
                  and choose.call_args.kwargs == {"notify": True} and len(opened) == 2)
    check("a chat elsewhere is not looked for in Tern", "not in Claude" in trouble(lambda: a.go(dict(to="garden in claude"))))
    for said, more, model in (("Codex in Tern", {}, "codex"), ("Tern", {"with": "Claude"}, "claude"), ("Tern", {}, None)):
        trouble(lambda: a.new(dict(app=said, text="hi", **more))); check(f"a new one: {said} {more}", apps["tern"].made[-1].get("model") == model, apps["tern"].made)
    # A frontmost T3 Code does not override an explicitly selected Tern host.
    a.t3s, a.hub.apps["t3"] = lambda w: True, App("t3")
    count = len(apps["tern"].made)
    trouble(lambda: a.new(dict(app="Codex in Tern", text="hi")))
    check("also with T3 Code in front of him", len(apps["tern"].made) == count + 1
          and apps["tern"].made[-1].get("model") == "codex" and not a.hub.apps["t3"].made)
    del a.hub.apps["t3"], a.t3s
    count = len(apps["tern"].made)
    a.private = lambda x, *_: "Codex" if x == "codex" else ""
    check("a private provider cannot start, even as the default",
          "Codex" in trouble(lambda: a.new(dict(app="Codex in Tern", text="hi")))
          and "non-private" in trouble(lambda: a.new(dict(app="Tern", text="hi")))
          and len(apps["tern"].made) == count)
    a.private = lambda *x: False
    check("one that cannot be started there", "in Tern" in trouble(lambda: a.new(dict(app="Grok in Tern", text="hi"))))
    apps["tern"].list = lambda limit=20: (_ for _ in ()).throw(NotOpen("tern: " + N.MISSING)); check("Tern that is not connected keeps nothing else from working", who("garden", reach=True) == ("claude", "c2"))


def heard():
    import words
    check("Tern after an agent, and turn everywhere else", words.names("tell the codex one in turn to go on") == "tell the Codex one in Tern to go on" and all("Tern" not in words.names(x) for x in ("check each one in turn.", "ask the agents in turn", "it is my turn", "turn it on")))


try:
    from tern_recipient_cases import recipient_cases
    from tern_delivery_cases import run
    from tern_install_cases import run as installation_cases
    for f in (who_there_is, writes, starts, by_voice, heard): print(f.__name__); f()
    recipient_cases(check)
    run(check)
    installation_cases(check)
finally: shutil.rmtree(HOME, ignore_errors=True)
print(f"{len(bad)} wrong" if bad else "all good"); sys.exit(bool(bad))
