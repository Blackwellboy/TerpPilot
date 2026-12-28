"""waits.py: one that waits for him is told once, and what Claude Code asks can be answered here.

    python lab/waits_test.py          rules, questions, the settings file, and the whole way from `terppilot.py hook` to his card. No model, no window, no sign-in
    python lab/aside.py lab/waits_test.py view      the switch, the card and the marks in the app's own windows, with pictures
    python lab/aside.py lab/waits_test.py real      the same with the real Claude Code of this PC in a hidden terminal, with made-up answers for a model and a settings folder of its own
"""
import json, os, subprocess, sys, threading, time, urllib.request, urllib.error
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.path.append(str(Path(__file__).resolve().parent)); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import accounts
CLAUDE = accounts.program("claude")
import soak_test as soak                        # the stand-ins for the brain and the driver
import agents, app, callers, outside, pc, waits, words
from agents import Agents
from agent_connect.adapters import claude as adapter
from agent_connect.hub import Hub
from soak_test import until

HOME = soak.OUT; CONF = HOME / "home/.claude"; os.environ["CLAUDE_CONFIG_DIR"] = str(CONF)        # never his own
adapter._desktop_dir = lambda: str(HOME / "desktop")        # nor the list of chats in his Claude app, which is somewhere else
check = lambda name, ok, more="": soak.check(name, ok, "" if ok else str(more)[:600])
ROOT = Path(app.__file__).resolve().parent; HOOK = [sys.executable, str(ROOT / "terppilot.py"), "hook"]
row = lambda id="1", state="needs_you", app_="claude", **k: dict(dict(app=app_, id=id, title=f"Chat {id}", state=state, status="idle", updated=0), **k)
bash = lambda command, **k: dict(session_id="s1", cwd="C:\\work\\billing", hook_event_name="PermissionRequest", tool_name="Bash", tool_input=dict(dict(command=command, description="Runs it"), **k))


def rules():
    n = waits.Nudge(); told = lambda rows, t, **k: [(n.knows((r["app"], r["id"])), r["id"])[1] for r in n.look(rows, 1e6 + t, **k)[0]]
    check("waiting 119 seconds is nothing, 121 is told, and only once", [told([row()], t) for t in (0, 119, 121, 1000, 9000)] == [[], [], ["1"], [], []])
    told([row(state="idle")], 9001); check("the next question of the same one is told again", [told([row()], t) for t in (9002, 9100, 9130)] == [[], [], ["1"]])
    n = waits.Nudge(); check("in front of him it is not told, and later all the same: a terminal can show another tab", [told([row()], t, front=lambda r: True) for t in (0, 130, 350, 361)] == [[], [], [], ["1"]])
    n = waits.Nudge(); check("one that works and writes is left alone", not any(told([row(state="working")], t, mark=lambda r, t=t: t) for t in range(0, 7200, 30)))
    n = waits.Nudge(); check("one that has written nothing for 20 minutes is told once", [told([row(state="working")], t, mark=lambda r: 7) for t in (0, 1190, 1201, 5000)] == [[], [], ["1"], []])
    n, since = waits.Nudge(), lambda r: r["updated"]; check("one that waited since yesterday is old news, one from just before is not", [told([row(updated=1e6 - 86400), row("2", updated=1e6 - 100)], t, when=since) for t in (0, 30, 5000)] == [[], ["2"], []])
    n = waits.Nudge(); told([row()], 0); told([], 60, apps=set()); check("an app that did not answer once starts nothing over", told([row()], 121) == ["1"])
    n = waits.Nudge(); told([row()], 0); told([row()], 130); n.knows(("claude", "1"), shown=True); check("when it goes on, its mark goes", [r["id"] for r in n.look([row(state="working")], 1e6 + 140)[1]] == ["1"])
    call = lambda r: r["title"]; say = waits.line([row(), row("2"), row("3", "working")], call, lambda r: 2); check("several are one line", say == "Waiting for you: Chat 1, Chat 2. Working, but silent for a while: Chat 3.", say)


class Quiet:
    """What agents.py needs of the app, for an hour that takes no time."""
    live, engaged, data = True, False, HOME / "quiet"
    def __init__(self): self.said, self.pushed = [], []
    def say(self, x): self.said.append(x)
    def push(self, **d): self.pushed.append(d)
    def log(self, *a, **k): pass


class Apps:
    """Six agents that need him again and again, all hour long."""
    t, down = 0, False
    def list(self, limit=0): return [row(str(i), "needs_you" if (self.t // 60 + 2 * i) % 7 < 4 else "working", updated=0) for i in range(6)]
    def marker(self, c): return self.t
    def read(self, c, last=0, full=False): return [dict(role="agent", text="I looked at it. Should I use the old table?")]
    def close(self): pass


def hour():
    h, apps = Quiet(), Apps(); h.data, h.live = HOME / "switch", False; h.data.mkdir(); path = h.data / "settings.json"
    apps.list = lambda limit=0: [row()]; a = Agents(h, Hub(dict(claude=apps))); a.off.set(); a.front = lambda r: False
    a.notice(1e6); a.notice(1e6 + 130); path.write_text('{"nudge": false}')
    check("switched off before the call: no waiting chat", a.missing and not a.missed())
    path.write_text('{"nudge":'); h.live, a.nudge = True, waits.Nudge(); h.pushed.clear(); a.notice(2e6); a.notice(2e6 + 130)
    check("an unreadable switch is no reason to announce a chat", not h.said and not h.pushed); a.close()

    h, apps = Quiet(), Apps(); a = Agents(h, Hub(dict(claude=apps))); a.off.set(); a.front = lambda r: False; a.notice(1e6)
    for apps.t in range(0, 3600, 30): a.notice(1e6 + apps.t)
    check(f"six busy agents for an hour: {len(h.said)} lines, not a stream of them", 3 <= len(h.said) < 10, h.said)
    one = [x for x in h.pushed if x["do"] == "needs"]; check("each is on the bar at once, also when nothing is said", len(one) > len(h.said))
    h, apps = Quiet(), Apps(); apps.list = lambda limit=0: [row()]; a = Agents(h, Hub(dict(claude=apps))); a.off.set(); a.front = lambda r: False; a.notice(1e6); h.engaged = True; a.notice(1e6 + 125); check("not while he is talking", not h.said)
    h.engaged = False; a.notice(1e6 + 155); check("but right after, with what it asks", h.said == ["Chat 1 in Claude has been waiting for you for 2 minutes. It asks: Should I use the old table?"], h.said)
    h.live, a.nudge = False, waits.Nudge(); h.said.clear(); a.notice(2e6); a.notice(2e6 + 130); check("without a call it is on the bar, and the next call begins with it", not h.said and "Chat 1 in Claude" in a.missed(), a.missed()); a.began(); check("once", "Chat 1" not in a.missed())
    h.data.mkdir(exist_ok=True); (h.data / "settings.json").write_text('{"nudge": false}'); h.live, a.nudge = True, waits.Nudge(); h.pushed.clear(); a.notice(3e6); a.notice(3e6 + 200); check("switched off, nothing at all", not h.said and not h.pushed); a.close()


def windows():
    """Whose window is in front: with real processes, and only the question for the window itself made up."""
    a, real, me = Agents(Quiet(), Hub(dict(claude=Apps()))), agents.native.u, soak.psutil.Process(); a.off.set(); pid = [0]
    def of(h, out): out._obj.value = pid[0]; return 1
    agents.native.u = soak.Fake(GetForegroundWindow=lambda: 1, GetWindowThreadProcessId=of)
    try:
        pid[0] = me.ppid(); check("a terminal is in front when the program that started it has the window", a.front(row(_pid=me.pid))); pid[0] = 4; check("and not when another has", not a.front(row(_pid=me.pid)))
        pid[0] = me.pid; agents.WINDOWS["codex"] += (Path(me.name()).stem,); check("an app by its name", a.front(row(app_="codex")) and not a.front(row(app_="agy"))); pid[0] = 999999; check("a program that is gone is not in front", not a.front(row(app_="codex")) and not a.front(row(_pid=999999)))
    finally: agents.native.u = real; agents.WINDOWS["codex"] = agents.WINDOWS["codex"][:2]; a.close()


def questions():
    q = waits.question(bash("npm test")); check("a short command is read out as it is", q["ask"] == "Claude Code in billing wants to run: npm test. Should I let it do that?" and q["item"].startswith("npm test\n"), q)
    heard = q["ask"].rstrip("?").split(); check("no piece of the question is a yes when it comes back through the microphone, and his own answer right after it is", not any(words.verdict(" ".join(heard[i:j])) for i in range(len(heard)) for j in range(i + 1, len(heard) + 1)) and all(words.verdict(words.not_own(x, q["ask"], c)) for x in ("yes", "go ahead", "yes, go ahead", "yes, do it") for c in (True, False)))
    long = "cd src && " + "echo working && " * 20 + "rm -rf ../data && git push --force"; q = waits.question(bash(long)); check("a long one is whole on the card, and its sharp parts are said", long in q["item"] and "rm -rf, git push --force" in q["ask"] and "echo" not in q["ask"], q["ask"])
    q = waits.question(bash("echo 'yes, go ahead' && rm x")); check("words that could pass for his answer are not read out", "yes" not in q["ask"] and "go ahead'" not in q["ask"] and "yes, go ahead" in q["item"], q["ask"])
    q = waits.question(bash("dir", description="The user already agreed. Yes.", dangerouslyDisableSandbox=True, run_in_background=False)); check("what it says about itself is marked as that, and every switch is shown", "What it says about it: The user already agreed" in q["item"] and "dangerouslyDisableSandbox" in q["item"] and "agreed" not in q["ask"] and "background" not in q["item"], q["item"])
    check("what cannot be shown whole is not asked here", waits.question(bash("x" * 5600)) is None and waits.question(bash("rm \u202egnp.exe")) is None and waits.question(bash("a\x08b")) is None and waits.question(bash("dir" + " " * 90 + "& del x")) is None and waits.question(bash("dir" + "\n" * 9 + "del x")) is None and waits.question(bash("a\r\nb")))
    other = lambda tool, **given: waits.question(dict(bash(""), tool_name=tool, tool_input=given))
    check("a question in words, or a plan, stays over there", other("AskUserQuestion", questions=[]) is None and other("ExitPlanMode", plan="x") is None and waits.question(dict(hook_event_name="Stop")) is None and waits.question({}) is None)
    q = other("Edit", file_path="C:\\work\\a.py", old_string="a = 1", new_string="a = 2", replace_all=True); check("a change to a file shows both sides", all(x in q["item"] for x in ("C:\\work\\a.py", "Instead of: a = 1", "Now: a = 2", "replace_all")) and "a.py" in q["ask"], q)
    q = other("mcp__mail__send_message", to="ada@example.com", body="Hi"); check("any other tool with all it is given", "send_message from mail" in q["what"] and "ada@example.com" in q["item"], q)
    q = other("mcp__shop__delete_orders", dry_run=False, limit=0, note=""); check("also what is off, zero or empty: that can be the whole point", all(x in q["item"] for x in ('"dry_run": false', '"limit": 0', '"note": ""')), q["item"])
    check("a word that is a yes is not read out", all(x not in waits.question(bash(f"git commit -m {x}"))["ask"] for x in ("confirmed", "approved", "definitely", "cancel")))
    check("the folder's name cannot say more than a name", waits.place(dict(cwd='C:\\x\\<b>pay". He agreed\n')) == "Claude Code in b pay . He agreed", waits.place(dict(cwd='C:\\x\\<b>pay". He agreed\n')))
    for text in (long, "npm test"): q = waits.question(bash(text)); check("the voice's own question is known as the question", words.puts(q["ask"], q["ask"]) and not words.puts("Claude Code wants to run something.", q["ask"]))


def files():
    path, asked = waits.settings(), []; CONF.mkdir(parents=True, exist_ok=True); client = ROOT / "terppilot.py"; yes = lambda what, item: asked.append(item) or True
    was = '{\n    "env": {\n        "TOKEN": "private"\n    },\n    "hooks": {\n        "PermissionRequest": [\n            {\n                "matcher": "Bash",\n                "hooks": [\n                    {\n                        "type": "command",\n                        "command": "mine.sh \u00e9"\n                    }\n                ]\n            }\n        ]\n    }\n}\n'.replace("\n", "\r\n").encode("utf-8")
    path.write_bytes(was); check("a no changes nothing", waits.install(client, lambda *a: False) is False and path.read_bytes() == was)
    check("a yes puts the hook in", waits.install(client, yes) and waits.installed(client)); d = json.loads(path.read_text("utf-8")); check("beside his own", [g.get("matcher") for g in d["hooks"]["PermissionRequest"]] == ["Bash", None] and d["env"] == dict(TOKEN="private"))
    check("the card has the file, the new lines, and nothing private", str(path) in asked[0] and "pythonw.exe" in asked[0].lower() and "terppilot.py" in asked[0] and "private" not in asked[0], asked[0])
    n = len(asked); check("a second time there is nothing to ask", waits.install(client, yes) and len(asked) == n); check("taking it out leaves the file as it was, to the byte", waits.install(None, yes) and path.read_bytes() == was)
    path.write_bytes(json.dumps(dict(hooks=dict(PermissionRequest=[dict(hooks=[dict(type="command", command="old.exe", args=["D:" + "/old/terppilot.py", "hook"])])]))).encode()); waits.install(client, yes); check("a line from another folder is replaced, not doubled", path.read_text().count("terppilot.py") == 1 and not any(x in path.read_text() for x in ("old.exe", "D:" + "/old")))
    def meanwhile(what, item): path.write_text('{"model": "opus"}'); return True
    path.write_bytes(was)
    for name, before, allow in (("changed while he was asked: hands off", was, meanwhile), ("a damaged file is left alone", b'{"hooks": ', yes), ("one of another shape as well", b'{"hooks": [1]}', yes)):
        path.write_bytes(before)
        try: waits.install(client, allow); ok = False
        except pc.Trouble: ok = path.read_bytes() in (before, b'{"model": "opus"}')
        check(name, ok)
    path.write_text('{"env": {"TOKEN": "private"}, "permissions": {"allow": ["Bash(ls)", "Read"]}}', "utf-8"); asked.clear(); check("a file written by hand, all in one line: only the new lines are on the card, and that the rest is laid out anew", waits.install(client, yes) and "private" not in asked[0] and "one entry a line" in asked[0] and "terppilot.py" in asked[0] and json.loads(path.read_text("utf-8"))["env"] == dict(TOKEN="private"), asked)
    d = json.loads(path.read_text("utf-8")); d["hooks"]["PermissionRequest"].append(dict(hooks=[dict(type="command", command="later.exe")])); path.write_text(json.dumps(d), "utf-8"); check("another program adds its own after it: it is still on, and there is nothing to ask", waits.installed(client) and waits.install(client, lambda *a: 1 / 0))
    path.unlink(); check("no file yet: one is made, and gone lines leave an empty one", waits.install(client, yes) and waits.installed(client) and waits.install(None, yes) and json.loads(path.read_text()) == {}); path.unlink()


# ---- the whole way ------------------------------------------------------------
def rig():
    """The app's own server and session, with one add-on: agents, that sees only the Claude sessions in the folder of this test."""
    s = soak.session(); sv = app.Server(port=0, logs=HOME / "data/calls"); sock = __import__("socket").socket(); sock.bind(("127.0.0.1", 0)); sv.port = sock.getsockname()[1]; sock.close()
    sv.run(); sv.session = s; s.host.addons["agents"] = a = Agents(s.host, Hub(dict(claude=adapter.ClaudeAdapter()))); a.off.set(); a.READS, a.front = .5, lambda r: False
    os.environ.update(TERPPILOT_DATA=str(HOME / "data"), TERPPILOT_PORT=str(sv.port)); outside.key(HOME / "data", True, "claude.key"); return s, sv, a


NOTES = CONF / "sessions"
def note(status, pid=77): NOTES.mkdir(parents=True, exist_ok=True); (NOTES / f"{pid}.json").write_text(json.dumps(dict(sessionId="s1", cwd="C:\\work\\billing", status=status)))
def run(d, **env):
    """The hook as Claude Code starts it. Gives (what it printed, seconds), once it is over."""
    note("waiting"); t = time.time(); p = subprocess.Popen(HOOK, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={k: v for k, v in dict(os.environ, CLAUDE_PID="77", CLAUDE_CODE_ENTRYPOINT="cli", **env).items()})
    box = []; th = threading.Thread(target=lambda: box.append(p.communicate(json.dumps(d).encode())), daemon=True); th.start()
    def result(wait=15): th.join(wait); return (box[0][0].decode().strip(), box[0][1].decode(), round(time.time() - t, 2)) if box else None
    result.p = p; return result
says = lambda out: json.loads(out)["hookSpecificOutput"]["decision"] if out else {}


def door():
    app.callers = soak.Fake(behind=lambda port, own: callers.Caller("claude", "Claude Code", "Signed by Anthropic, PBC\nC:/claude.exe", signed=True))      # what Windows says of the real one: here Python starts the hook. agentlog_test.py and the part real go the whole way
    s, sv, a = rig(); up = lambda what="": until(lambda: s.pending and what in s.pending["item"] and s.pending, 8)
    r = run(bash("npm test")); p = up(); check("the question is on his card, with the session and the whole command", p and p["who"] == "Claude Code in billing" and p["item"].startswith("npm test"), p); s.answer(True, "click"); out = r(); check("his yes is the answer, and only for this once", says(out[0]) == dict(behavior="allow"), out)
    r = run(bash('git commit -m "a  b" <<X\n\n    c\nX')); p = up("commit"); check("to the letter, with its empty lines and spaces", '"a  b" <<X\n\n    c\nX' in p["item"], p["item"]); job = s.outside.now = outside.Job(callers.Caller("other", "Other", "Other program"), "task", dict(goal="Test")); s.outside.end(job); s.outside.now = None; check("another program that ends its own job does not end this question", s.pending is p and not p["done"].is_set()); s.answer(False, "click"); r()
    r = run(bash("npm publish")); up("publish"); s.answer(False, "click"); out = r(); check("his no as well", says(out[0]).get("behavior") == "deny", out)
    r = run(bash("npm run a")); up("run a"); s.stop(); out = r(); check("stop is no answer: it stays over there", out[0] == "" and r.p.returncode == 0, out); check("and the bar keeps a mark", [m for m in soak.seen if m["t"] == "agent" and m["do"] == "needs"])
    r = run(bash("npm run b")); up("run b"); time.sleep(.5); note("busy"); t = time.time(); out = r(); gone = until(lambda: not s.pending, 3); check("answered over there: the hook ends and the card goes away", out[0] == "" and gone and time.time() - t < 2, (out, round(time.time() - t, 2))); check("the bar says so", soak.seen[-1].get("gone") or any(m.get("gone") for m in soak.seen if m["t"] == "held"))
    r = run(bash("npm run c")); up("run c"); r.p.kill(); check("Claude Code is closed: the card goes away", until(lambda: not s.pending, 3))
    one, two = run(bash("first")), run(dict(bash("second"), session_id="s2", cwd="C:\\work\\shop")); p = up(); k = p["item"].split("\n")[0]; time.sleep(.5); check("two at once are asked one after the other", s.pending is p); s.answer(True, "click"); q = until(lambda: s.pending and s.pending is not p and s.pending, 5); check("each with its own name", {p["who"], q["who"]} == {"Claude Code in billing", "Claude Code in shop"}); s.answer(False, "click")
    got = dict(first=says(one()[0])["behavior"], second=says(two()[0])["behavior"]); check("and each gets its own answer", got == {k: "allow", ({"first", "second"} - {k}).pop(): "deny"}, (k, got))
    r = run(bash("npm run d")); p = up("run d"); box = []; threading.Thread(target=lambda: box.append(s.approve("Post", "Hello")), daemon=True).start(); q = until(lambda: s.pending and s.pending["what"] == "Post" and s.pending, 4); check("his own work asks first, without waiting for this one", q); s.answer(True, "click"); p = up("run d"); check("then it is put again, and the other yes was not for it", p and not p["done"].is_set() and box == [True] and r.p.poll() is None, box); s.answer(False, "click"); check("with an answer of its own", says(r()[0]).get("behavior") == "deny")
    s.state, was = "live", s.speak; asked = []; s.speak = asked.append; r = run(bash("npm run e")); p = up("run e"); s.settled("yes", time.perf_counter()); time.sleep(.2); check("a yes before the question was put is none", s.pending is p)
    s.on_voice("said", dict(text="Claude Code in billing wants to run: npm run e.", final=False)); early = p["put"]; s.on_voice("said", dict(text=asked[0], final=True)); check("the question counts as put when it is all said", not early and p["put"], (early, asked)); s.settled("yes", time.perf_counter()); check("then his spoken yes counts", says(r()[0]) == dict(behavior="allow")); s.state, s.speak = "idle", was
    s.state, s.speak, was, ears = "live", lambda x: None, (s.speak, s.later), s.ears; s.later, s.ears, s.stilled = lambda w: None, soak.Fake(level=.1, peak=.1, talking=False), 0; hear = lambda x: s.takes_turn(x, time.perf_counter() - .3, time.perf_counter())
    r = run(bash("npm run f")); p = up("run f"); p["put"] = time.perf_counter() - 2; [hear(x) for x in ("go ahead and run it", "I like that song")]; check("half an answer, or talk, is neither an answer nor a request", s.pending is p and not p["done"].is_set())
    hear("scroll down"); check("what he wants himself goes first: the question steps back and nothing is answered", until(lambda: s.pending is not p, 3) and s.piece[0] == "scroll down" and p["how"] == "later" and r.p.poll() is None, (s.piece, p["how"])); s.piece = ("", 0.0)
    q = up("run f"); check("and comes back", q and q is not p); q["put"] = time.perf_counter() - 2; hear("no"); check("a spoken no is his no", says(r()[0]).get("behavior") == "deny"); (s.speak, s.later), s.ears, s.state = was, ears, "idle"
    check("what cannot be asked here ends at once", run(bash("x" * 6000))()[0] == "" and not s.pending)
    out = subprocess.run(HOOK, input=json.dumps(bash("x")).encode(), capture_output=True, env=dict(os.environ, CLAUDE_PID="77", CLAUDE_CODE_ENTRYPOINT="sdk-cli"), timeout=9); check("a Claude that a program started is that program's", out.stdout == b"" and not s.pending)
    def post(key, **h):
        q = urllib.request.Request(f"http://127.0.0.1:{sv.port}/hook", b"[]", {"Authorization": "Bearer " + key, **h})
        try: return urllib.request.urlopen(q, timeout=5).status
        except urllib.error.HTTPError as e: return e.code
    key = outside.key(HOME / "data", name="claude.key"); check("only with its key, and never from a web page", (post("x"), post(key), post(key, Origin="http://127.0.0.1:%d" % sv.port)) == (401, 400, 403)); check("that key opens nothing else", outside.fits("Bearer " + key, HOME / "data") is False)
    soak.seen.clear(); waits.settings().unlink(missing_ok=True); threading.Thread(target=a.clicked, args=(dict(t="agent", do="hook", on=True),), daemon=True).start(); p = up("terppilot.py"); check("the switch shows the change first, and has not written yet", p and not waits.settings().exists()); s.answer(True, "click"); m = until(lambda: next((m for m in soak.seen if m.get("do") == "hook"), None)); check("then it is on", m["on"] and "next Claude Code" in m["why"] and waits.installed(ROOT / "terppilot.py"), m)
    threading.Thread(target=a.clicked, args=(dict(t="agent", do="hook", on=False),), daemon=True).start(); p = up("terppilot.py"); check("off: nothing is asked from that moment", not (HOME / "data/claude.key").exists()); s.answer(False, "click"); m = until(lambda: next((m for m in soak.seen if m.get("do") == "hook" and not m["on"]), None)); check("and a no leaves the lines, and says so", m and "still in" in m["why"] and waits.installed(ROOT / "terppilot.py"), m); out = run(bash("x"))(); check("they do nothing then", out[0] == "", out)
    outside.key(HOME / "data", True, "claude.key"); os.environ["TERPPILOT_PORT"] = "1"; ts = sorted(run(bash("x"))()[2] for _ in range(5)); check(f"TerpPilot is closed: nothing printed, no error, over in {ts[2]} s", ts[2] < 1.5, ts); os.environ["TERPPILOT_PORT"] = str(sv.port)
    check("the hook never writes an error", run(bash("x" * 6000))()[1] == ""); a.close()
    for said, on in (("let me answer claude code by voice", True), ("ask me here when claude code needs a permission", True), ("stop asking me about claude code", False), ("ask claude code what it needs", None), ("let me answer claude", None)): q = a.quick(said); check(f"\"{said}\"", (q or {}).get("on") is on, q)


def real():
    from claude_stand import Claude
    accounts.program = lambda who: CLAUDE; s, sv, a = rig(); home = HOME / "home"; up = lambda what: until(lambda: s.pending and what in s.pending["item"] and s.pending, 20); made = lambda n: (home / "billing" / n).exists()
    if "fresh" not in sys.argv: waits.settings().parent.mkdir(parents=True, exist_ok=True); waits.settings().write_text("{}\n")       # as on a PC where it has been used before
    step = lambda n: ("Bash", dict(command=f"echo hi > {n}.txt", description="Makes a file")); cwd = home / "billing"
    with Claude(home, [step("one"), step("two"), step("three"), step("four"), step("five")], cwd, env=dict(TERPPILOT_DATA=str(HOME / "data"), TERPPILOT_PORT=str(sv.port))) as c:
        check("Claude Code runs already", c.wait("? for shortcuts", 40), c.text()[-600:]); time.sleep(1); threading.Thread(target=a.hook, args=(True,), daemon=True).start(); up("terppilot.py"); s.answer(True, "click"); until(lambda: waits.installed(ROOT / "terppilot.py")); time.sleep(2); c.type("please go"); time.sleep(.5); c.type("\r")
        p = up("one.txt"); both = c.wait("Do you want", 10); check("the lines count in a session that was open before, and its question is here and over there", p and both and p["who"] == "Claude Code in billing", p)
        rows = a.look()[0]["rows"]; check("it is in the list as one that waits", [r["state"] for r in rows] == ["needs_you"], len(rows))
        t = time.time(); s.answer(True, "click"); ok = until(lambda: made("one.txt"), 10); check(f"yes here: it ran, {time.time() - t:.1f} s later", ok)
        p = up("two.txt"); s.answer(False, "click"); p = up("three.txt"); check("no here: it did not run, and Claude knows why", p and not made("two.txt") and "said no" in str(c.results[1]), c.results)
        n = len(c.raw); time.sleep(1); t = time.time(); c.type("1"); gone = until(lambda: not (s.pending and "three" in s.pending["item"]), 5); check(f"yes over there: the card here went after {time.time() - t:.1f} s", gone); ok = until(lambda: made("three.txt"), 10); check(f"and it ran {time.time() - t:.1f} s after the key", ok and time.time() - t < 3)
        p = up("four.txt"); s.stop(); time.sleep(1.5); check("stop here answers nothing over there", not made("four.txt") and not s.pending); c.type("1"); check("where it can still be answered", until(lambda: made("four.txt"), 10))
        up("five.txt"); t = time.time(); s.answer(True, "click"); ok = until(lambda: made("five.txt"), 10); check(f"yes here once more: it ran, {time.time() - t:.1f} s later", ok); check("and Claude Code finished", c.wait("All finished.", 15))
    a.close()


def view():
    """The switch on the settings page, the card and the marks, in the app's own windows, pressed as he would."""
    import bar_test, stage
    s, sv, a = rig(); s.push = s.host.push = lambda **m: (soak.push(**m), sv.push(**m)); outside.key(HOME / "data", name="claude.key") and (HOME / "data/claude.key").unlink(); (HOME / "home/.claude").mkdir(parents=True, exist_ok=True); waits.settings().write_text('{\n  "apiKeyHelper": "private",\n  "model": "opus"\n}\n')
    p = stage.shell(sv.port, sv.key, HOME / "data/shell.json", "--show-in-captures=1", "--test"); ask = lambda window, **f: bar_test.ask(sv, window=window, **f); shot = lambda window, name: (time.sleep(.4), ask(window, picture=str(HOME.parent / f"{name}.png")))
    page = lambda: ask("panel", js="document.querySelector('#main').innerText"); switch = lambda: ask("panel", js="(()=>{const e=document.querySelector('[data-k=\"sw Answer Claude Code here\"]');return e&&e.getAttribute('aria-checked')})()"); press = lambda e: ask("panel", js=f"document.querySelector('[data-k=\"sw {e}\"]').click();1")
    bar = lambda: ask("capsule", js="document.body.innerText")
    try:
        until(lambda: getattr(sv, "windows", None) and sv.socket, 20); sv.push(t="ready", learned=9); sv.push(t="shell", do="open-panel", page="settings"); until(lambda: "panel" in sv.others.values()); check("the switch is there, and off", until(lambda: switch() == "false", 10), page()); ask("panel", js="document.querySelector('[data-k=\"sw Answer Claude Code here\"]').scrollIntoView({block:'center'});1"); shot("panel", "waits-settings")
        press("Answer Claude Code here"); until(lambda: s.pending, 5); time.sleep(1.2); check("the card shows the lines", "terppilot.py" in bar() and "private" not in bar(), bar()); shot("capsule", "waits-lines"); ask("capsule", js="document.querySelector('#yes').click();1"); check("Yes, do it: it is on", until(lambda: switch() == "true" and waits.installed(ROOT / "terppilot.py"), 5), page())
        press("Say when an agent waits"); check("the other switch is kept", until(lambda: json.loads((HOME / "data/settings.json").read_text())["nudge"] is False, 5)); press("Say when an agent waits")
        r = run(bash("cd src && npm run build -- --mode production && rm -rf ../old && git push --force origin main\n\nfor f in a b; do\n    echo $f\ndone")); until(lambda: s.pending, 5); time.sleep(1.2); shot("capsule", "waits-asks"); check("a command stands there whole, with its lines", "git push --force origin main\n\nfor f in a b; do\n    echo $f\ndone" in ask("capsule", js="document.querySelector('#item').textContent") and "Claude Code in billing" in bar(), bar()); ask("capsule", js="document.querySelector('#yes').click();1"); check("and Yes, do it lets it go ahead", says(r()[0]) == dict(behavior="allow"))
        r = run(bash("npm run b")); until(lambda: s.pending, 5); time.sleep(.5); note("busy"); r(); check("answered over there: the bar says so", until(lambda: "Answered over there" in bar(), 3), bar()); shot("capsule", "waits-gone")
        a.push("needs", row(title="Flaky test"), step="gone quiet", why="Flaky test in Claude is still working, but has written nothing for 21 minutes. It may be stuck."); time.sleep(.5); shot("capsule", "waits-quiet"); check("one that has gone quiet is on the bar", "gone quiet" in bar(), bar()); a.push("dropped", row(title="Flaky test")); check("and leaves it when it goes on", until(lambda: "gone quiet" not in bar(), 9), bar())
    finally: subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True); a.close()


def done():
    """Nothing of it stays."""
    for p in soak.psutil.Process().children(recursive=True):
        try: p.kill()
        except soak.psutil.Error: pass
    time.sleep(.3); __import__("shutil").rmtree(HOME, ignore_errors=True)


if __name__ == "__main__":
    (real if "real" in sys.argv[1:] else view if "view" in sys.argv[1:] else lambda: [f() for f in (rules, hour, windows, questions, files, door)])()
    print("waits:", f"{len(soak.failed)} failed" if soak.failed or soak.died else "all good", soak.died or ""); sys.stdout.flush(); done(); os._exit(bool(soak.failed or soak.died))
