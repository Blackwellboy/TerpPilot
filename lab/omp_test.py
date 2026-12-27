"""OMP (src/agent_connect): its sessions, the letter box and connecting it, with a made-up folder and a made-up bridge. No OMP, no model, no window.

    python lab/omp_test.py
"""
import json, os, re, sys, tempfile, threading, time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HOME, bad = Path(tempfile.mkdtemp(prefix="terppilot-omp-")), []
os.environ["PI_CODING_AGENT_DIR"] = str(HOME)               # never his own
from agent_connect import mailbox, omp_tools
from agent_connect.adapters import omp as O
from agent_connect.core import ConnectError, NotOpen, frame_text

BOX = HOME / "terppilot"
A, B, C = (f"01a2b618-907c-76ee-baf8-48b0e83a7d8{n}" for n in "abc")
alive = {(71, 1000), (72, 2000)}


def check(what, ok, more=""):
    print(("  ok    " if ok else "  WRONG ") + what + ("" if ok or more == "" else f"   {more}"), flush=True); ok or bad.append(what)


def refused(what, kind=ConnectError):
    try: what()
    except ConnectError as e: return str(e) if type(e) is kind else f"WRONG KIND {e!r}"
    return ""


def card(ident, pid, began, **more):
    BOX.mkdir(exist_ok=True)
    row = dict(v=1, id=ident, pid=pid, began=began, connection=O.connection(), target="a" * 32, title="", cwd="C:\\work\\shop", file="", state="idle", changed=time.time() * 1000)
    (BOX / f"{ident}.{pid}.json").write_text(json.dumps({**row, **more}), "utf-8")


def message(ident, parent, role, text, **more):
    return dict(type="message", id=ident, parentId=parent, timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), message=dict(role=role, content=[dict(type="text", text=text)], **more))


def session(ident, title="", *entries):
    """What OMP writes down, line by line. An entry: (its id, the one before it, role, text) or a whole line."""
    file = HOME / "sessions/--C--work--" / f"2026-12-20T07-25-06-985Z_{ident}.jsonl"; file.parent.mkdir(parents=True, exist_ok=True)
    lines = [dict(type="title", v=1, title=title, pad="   "), dict(type="session", version=3, id=ident, cwd="C:\\work\\shop")]
    lines += [e if isinstance(e, dict) else message(*e) for e in entries]
    file.write_text("".join(json.dumps(x) + "\n" for x in lines), "utf-8"); return file


def add(file, *entry, **more):
    with open(file, "a", encoding="utf-8") as f: f.write(json.dumps(message(*entry, **more)) + "\n")


def bridge(does, off):
    """The other side: takes each letter by deleting it, as bridges/omp.ts does."""
    def run():
        while not off.is_set():
            for f in BOX.glob("*.msg"):
                try: m = json.loads(f.read_text("utf-8")); f.unlink()
                except OSError: continue
                why = does(m)
                mailbox.write(str(f.with_suffix(".no" if why else ".yes")), json.dumps(dict(why=why) if why else dict(ok=True)))
            time.sleep(.01)
    t = threading.Thread(target=run, daemon=True); t.start(); return t


def who_there_is():
    ad = O.OmpAdapter()
    session(A, "Fix the login page"); session(B, "Price list"); session(C)
    card(A, 71, 1000, title="Fix the login page", state="working"); card(B, 99, 5, title="Price list")
    rows = {r["id"]: r for r in ad.list(500)}
    check("an open session, a closed one, and none for one that nobody talked in", set(rows) == {A, B} and rows[A]["state"] == "working" and rows[B]["status"] == "closed", rows)
    check("the card of a program that is gone is put away", not (BOX / f"{B}.99.json").exists())
    card(A, 71, 1000, title="Fix the login page", state="waiting"); check("one that waits for him", {r["id"]: r["state"] for r in ad.list()}[A] == "needs_you")
    card(A, 71, 7_000_000); check("the number of an ended process that another one has now is not it", {r["id"]: r["status"] for r in ad.list()}[A] == "closed")
    card(A, 71, 1000, id=B); check("a card that says it is another session does not count", all(r["status"] == "closed" for r in ad.list())); card(A, 71, 1000)
    (BOX / f"{B}.72.json").write_text("{half", "utf-8"); check("a card that is just being written breaks nothing", len(ad.list()) == 2); (BOX / f"{B}.72.json").unlink()
    with patch.object(O.procs, "pids", return_value={71, 80}), patch.object(O, "program", return_value="omp"), patch.object(O.subprocess, "run") as run:
        run.return_value.returncode = 0; run.return_value.stdout = json.dumps(dict(held=[B], unknown=[])); r = {r["id"]: r for r in O.OmpAdapter().list()}[B]
        check("one that was open before it was connected is told apart from a closed one", r["status"] == "not connected" and run.call_args[0][0][-1] == B)
        check("and a message for it is refused with what to do", O.SETUP in refused(lambda: ad.send(r, "hi")) and not list(BOX.glob("*.msg")))


def reads():
    ad = O.OmpAdapter()
    file = session(A, "Fix the login page", ("1", None, "user", "start"), ("2", "1", "assistant", "the way he left"), ("3", "1", "assistant", "the way he took"), dict(type="custom", id="4", parentId="3"))
    with open(file, "a", encoding="utf-8") as f: f.write('{"type":"message","id":"5"')
    conv = {r["id"]: r for r in ad.list()}[A]
    check("only the way that he took, and no half written line", [m["text"] for m in ad.read(conv)] == ["start", "the way he took"], ad.read(conv))
    session(A, "Fix the login page", ("1", None, "user", frame_text("hi", "TerpPilot", "for him")))
    check("a program's words are no words of his", [m["role"] for m in ad.read(conv)] == ["inbox"])


def writes():
    ad, got, off = O.OmpAdapter(), [], threading.Event(); file = session(A, "Fix the login page", ("1", None, "user", "start")); card(A, 71, 1000, title="Fix the login page")
    conv = {r["id"]: r for r in ad.list()}[A]
    with patch.object(mailbox.hand_over, "__defaults__", (.2, False)):
        check("nobody takes it: said, and taken back", "nothing was sent" in refused(lambda: ad.send(conv, "one")) and not list(BOX.glob("*.msg")))
    said = iter((False, False, True)); check("a Stop takes it back while nobody has it", "Stopped" in refused(lambda: ad.send(conv, "one", cancelled=lambda: next(said, True))) and not list(BOX.glob("*.msg")))
    check("and before that it is not even written", "Stopped" in refused(lambda: ad.send(conv, "one", cancelled=lambda: True)))
    t = bridge(lambda m: got.append(m) or ("it was meant for another session" if m["text"].endswith("no") else ""), off)
    r = ad.send(conv, 'say "hi" & /help', sender="TerpPilot", note="for him"); m = got[-1]
    check("it goes to that session and that process, with who it is from", (m["id"], m["pid"], m["began"]) == (A, 71, 1000) and m["text"].startswith(f"[From TerpPilot, for him; ref={r['id']}]") and m["text"].endswith('say "hi" & /help'), m)
    card(A, 71, 1000, title="Fix the login page", state="working")
    ad.send(dict(next(r for r in ad.list() if r["id"] == A), _targeted_stop=True), "stop"); check("a request to stop goes in at once, any other waits for its turn", m["now"] is False and got[-1]["now"] is True)
    card(A, 71, 1000, title="Fix the login page")
    check("a refusal is no success", "meant for another" in refused(lambda: ad.send(conv, "no")) and not list(BOX.glob("*.no")))
    check("not there yet", ad.landed(conv, r) == ""); card(A, 71, 1000, title="Fix the login page", state="working"); check("busy: it is in line", ad.landed(conv, r) == "queued")
    add(file, "2", "1", "user", m["text"]); add(file, "3", "2", "assistant", "First answer"); a = ad.answer(conv, r)
    check("there, and not finished while it works", ad.landed(conv, r) == "landed" and a["seen"] and not a["done"], a)
    r2 = ad.send(conv, "the second"); add(file, "4", "3", "user", got[-1]["text"]); add(file, "5", "4", "assistant", "Second answer"); card(A, 71, 1000, title="Fix the login page")
    check("each message has its own answer", (ad.answer(conv, r)["text"], ad.answer(conv, r2)["text"]) == ("First answer", "Second answer"))
    r3 = ad.send(conv, "the third"); add(file, "6", "5", "user", "the third"); add(file, "7", "6", "assistant", "partial", stopReason="error", errorMessage="private provider detail")
    failure = refused(lambda: ad.answer(conv, r3))
    check("an error beats a partial reply, without speaking provider details",
          "stopped with an error" in failure and "private provider detail" not in failure + str(ad.read(conv)))
    r4 = ad.send(conv, "the third")
    check("the same words again do not inherit the earlier error", not ad.answer(conv, r4)["seen"])
    add(file, "7a", "7", "user", "the third")
    add(file, "7b", "7a", "assistant", "Half of it", stopReason="error", errorMessage="private retry detail")
    card(A, 71, 1000, title="Fix the login page", state="working")
    check("a retry in progress returns neither failure nor partial text",
          ad.answer(conv, r4) == dict(seen=True, done=False, text=""))
    check("the next question closes the earlier error even while busy", "stopped with an error" in refused(lambda: ad.answer(conv, r3)))
    add(file, "7c", "7b", "assistant", "Recovered")
    card(A, 71, 1000, title="Fix the login page")
    check("a successful retry replaces the error in its own turn", ad.answer(conv, r4) == dict(seen=True, done=True, text="Recovered"))
    r5 = ad.send(conv, "another check")
    add(file, "7d", "7c", "user", "another check")
    add(file, "7e", "7d", "assistant", "", stopReason="error", errorMessage="private failure")
    add(file, "7f", "7e", "user", frame_text("new task", "TerpPilot", "for him"))
    add(file, "7g", "7f", "assistant", "Unrelated success")
    card(A, 71, 1000, title="Fix the login page", state="working")
    failure = refused(lambda: ad.answer(conv, r5))
    check("an inbox request closes even a textless failure and keeps its own answer",
          "stopped with an error" in failure and "private failure" not in failure)
    card(A, 71, 1000, title="Fix the login page")
    repeated = "check the café " + "again " * 12 + "please"
    add(file, "8", "7g", "user", repeated); add(file, "9", "8", "assistant", "older answer")
    one = ad.send(conv, repeated, sender="TerpPilot", note="for him")
    first = got[-1]["text"]
    two = ad.send(conv, repeated, sender="TerpPilot", note="for him")
    second = got[-1]["text"]
    check("old words with a recent timestamp do not answer a new question", not ad.answer(conv, one)["seen"])
    add(file, "10", "9", "user", first); add(file, "11", "10", "assistant", "first reply")
    check("two pending identical requests have independent receipts", one["id"] != two["id"] and not ad.answer(conv, two)["seen"])
    add(file, "12", "11", "user", second); add(file, "13", "12", "assistant", "second reply")
    check("both answers stay with their own prompts", [ad.answer(conv, r)["text"] for r in (one, two)] == ["first reply", "second reply"])
    check("the public transcript does not expose delivery markers", not any(r["id"] in str(ad.read(conv)) for r in (one, two)))
    add(file, "14", "13", "user", first); add(file, "15", "14", "assistant", "copied receipt")
    check("a duplicated reference is ambiguous", not ad.answer(conv, one)["seen"])
    add(file, "16", "11", "assistant", "different branch")
    check("a reply on an abandoned branch no longer counts", not ad.answer(conv, two)["seen"])
    plain = ad.send(conv, repeated)
    add(file, "17", "16", "user", "do not " + repeated)
    add(file, "18", "17", "assistant", "same tail")
    check("unframed prompts require fresh full text", not ad.answer(conv, plain)["seen"] and not ad.answer(conv, {"text": repeated})["seen"])
    add(file, "19", "18", "user", repeated)
    with open(file, "a", encoding="utf-8") as f:
        for n in range(20, 1030):
            f.write(json.dumps(message(str(n), str(n - 1), "assistant", "working")) + "\n")
    add(file, "1030", "1029", "assistant", "after a long run")
    check("a prompt is still found beyond a thousand entries", ad.answer(conv, plain)["text"] == "after a long run")
    n = len(got); card(A, 71, 2500, title="Fix the login page")
    with patch.object(O, "_alive", lambda *_: True): check("another start of the same number gets nothing", "changed" in refused(lambda: ad.send(conv, "x")) and len(got) == n)
    (BOX / f"{A}.71.json").unlink(); check("closed meanwhile: that is what it says, so that the message can wait", "closed" in refused(lambda: ad.send(conv, "x"), NotOpen) and len(got) == n)
    off.set(); t.join()


def first_reply():
    ad = O.OmpAdapter()
    ident = A[:-1] + "d"
    card(ident, 71, 1000, title="First task")
    conv = next(r for r in ad.list() if r["id"] == ident)
    with patch.object(mailbox, "hand_over") as hand:
        receipt = ad.send(conv, "Check the build", sender="TerpPilot")
    prompt = hand.call_args.args[2]["text"]
    file = session(ident, "First task", ("1", None, "user", prompt), ("2", "1", "toolResult", "x" * 2_000_000),
                   ("3", "2", "assistant", "Built"))
    check("the first receipt starts at byte zero even with a large tool result",
          receipt["size"] == 0 and ad.read(conv).clipped and ad.landed(conv, receipt) == "landed"
          and ad.answer(conv, receipt) == dict(seen=True, done=True, text="Built"))
    # Without a title line the tool output is the third line, where the optional header scan ends.
    file.write_bytes(file.read_bytes().split(b"\n", 1)[1])
    check("a large third line is not a broken session header", ad.answer(conv, receipt)["text"] == "Built")
    add(file, "4", "3", "user", prompt); add(file, "5", "4", "assistant", "Copy")
    check("the ordinary tail cannot conceal an earlier copy of the reference", not ad.answer(conv, receipt)["seen"])
    with patch.object(O, "_REPLY_BYTES", O._TAIL):
        check("an oversized receipt is refused instead of accepting the copy in the tail",
              "Too much new history" in refused(lambda: ad.answer(conv, receipt)))
    file.write_text(json.dumps(dict(type="session", id=B, cwd=conv["extra"])) + "\n", "utf-8")
    add(file, "1", None, "user", prompt); add(file, "2", "1", "assistant", "Another session")
    check("a different session cannot supply that first reply", "verify that session" in refused(lambda: ad.answer(conv, receipt)))
    file.unlink(); (BOX / f"{ident}.71.json").unlink()


def starts():
    omp_tools.change("py", [r"C:\x\terppilot.py", "mcp"], remove=True)
    ad, off, ran, got = O.OmpAdapter(), threading.Event(), [], []; (HOME / "extensions").mkdir(exist_ok=True)
    with patch.object(O, "program", return_value="omp"):
        check("not connected: said before anything opens", "connect omp" in refused(lambda: ad.new("hi", cwd=str(HOME))))
        omp_tools.change("py", [r"C:\x\terppilot.py", "mcp"])
        ad._start = lambda argv, folder: (ran.append((argv, folder)), card(argv[2], 72, 2000, cwd=folder))
        check("stopped before it began: nothing opens", "Stopped" in refused(lambda: ad.new("hi", cwd=str(HOME), cancelled=lambda: True)) and not ran)
        t = bridge(lambda m: got.append(m), off); conv = ad.new("a secret", title="Tests", cwd=str(HOME))
    check("the words are on no command line", "secret" not in str(ran) and got[0]["text"] == "a secret" and got[0]["title"] == conv["title"] == "Tests", ran)
    check("and it is the session that was opened", conv["id"] == ran[0][0][2] == got[0]["id"]); off.set(); t.join()
    omp_tools.change("py", [r"C:\x\terppilot.py", "mcp"], remove=True)


def connects():
    c, ours = omp_tools.configure, ["C:\\x\\terppilot.py", "mcp"]
    first = '{\r\n\t"a": "ü",\r\n\t"mcpServers": {\r\n\t\t"other": {\r\n\t\t\t"url": "x"\r\n\t\t}\r\n\t}\r\n}\r\n'
    state, text = c(first, "py", ours); data = json.loads(text)
    check("only its own entry is added", state == "absent" and set(data["mcpServers"]) == {"other", "terppilot"} and data["mcpServers"]["other"] == {"url": "x"} and "ü" in text)
    check("a second time changes nothing", c(text, "py", ours) == ("ready", text))
    check("an older copy of TerpPilot is replaced", json.loads(c(text, "py2", ["../older/terppilot.py", "mcp"])[1])["mcpServers"]["terppilot"]["command"] == "py2")
    check("taken back, it is as it was, to the letter", c(text, "py", ours, remove=True)[1] == first)
    check("nothing there yet", json.loads(c("", "py", ours)[1])["mcpServers"]["terppilot"]["args"] == ours and c("", "py", ours, remove=True) == ("absent", ""))
    for name, x in (("comments", "{ // his\n}"), ("a list", "[]"), ("somebody else's", '{"mcpServers":{"terppilot":{"url":"http://x"}}}'), ("servers that are none", '{"mcpServers":[]}')):
        check(f"left alone: {name}", c(x, "py", ours) == ("conflict", x))
    own, tools = HOME / "extensions/terppilot.ts", HOME / "mcp.json"; own.write_text("// his own", "utf-8"); tools.write_bytes(first.encode())
    check("a file of that name that is not from here stays", "changed nothing" in refused(lambda: omp_tools.change("py", ours)) and own.read_text("utf-8") == "// his own" and tools.read_bytes() == first.encode())
    own.unlink(); omp_tools.change("py", ours); check("connected", bool(O.connection()) and "terppilot" in tools.read_text("utf-8"))
    omp_tools.change("py", ours, remove=True); check("and gone again", not own.exists() and tools.read_bytes() == first.encode())


def watched():
    import horizon
    goal = "Watch my OMP sessions until I say stop"
    check("OMP sessions are sessions, not a project named OMP", horizon.watching(goal) == "sessions" and horizon.project_scope(goal) is None)
    check("the OMP window is a window", horizon.watching("Watch the OMP window until I say stop") == "window")


def by_voice():
    """How he says it, through agents.py."""
    import agents
    from omp_consent_cases import run
    from omp_mailbox_cases import run as mailbox_cases
    from omp_queue_cases import run as queue_cases
    run(check)
    mailbox_cases(check)
    queue_cases(check)
    his = lambda x: re.search(rf"\b(?:{agents.CALLED['omp']})\b", x)
    check("OMP in the ways it is said and written down", all(map(his, ("tell omp to go on", "ask o m p", "oh my pi", "the login one in oh my pie"))))
    check("and not in other words", not any(map(his, ("compare the prices", "a computer", "my pie", "stomp on it"))))


with patch.object(O, "_alive", lambda pid, began: (pid, began) in alive), patch.object(O.procs, "pids", return_value=set()):
    from omp_connection_cases import run as connection_cases
    omp_tools.change("py", [r"C:\x\terppilot.py", "mcp"])
    who_there_is()
    reads()
    connection_cases(O, omp_tools, HOME, card, A, B, check, refused)
    for f in (writes, first_reply, starts, connects, watched, by_voice): print(f.__name__); f()
print(f"{len(bad)} wrong" if bad else "all good"); sys.exit(bool(bad))
