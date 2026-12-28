"""What each agent was told, what it sent back and what it asked: the history on the page Agents, and the answers to "what did you tell Codex?".

    python lab/agentlog_test.py       through a real session, the real server and the real hook program, with made-up apps and agents. No model, no window
"""
import json, os, sys, threading, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.path.append(str(Path(__file__).resolve().parent)); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import soak_test as soak                        # the stand-ins for the brain and the driver
import agentlog, agents, app, callers, outside, sent, workers as W
from agent_connect.adapters import claude as adapter
from agent_connect.core import frame_text
from agent_connect.hub import Hub
from agents import Agents
from soak_test import until

HOME = soak.OUT; adapter._desktop_dir = lambda: str(HOME / "desktop"); os.environ["CLAUDE_CONFIG_DIR"] = str(HOME / "home/.claude")        # never his own
import agents_test, deeds_test, waits_test      # their made-up apps, and a real project of an hour ago
from agents_test import made
deeds_test.HOME = HOME / "deeds"
W.WORK, W.TOOLS = HOME / "work", HOME / "work/.tools"; W.WORK.mkdir(parents=True); W.Workers.ready = lambda team: team.tools.set()
KEY = "sk-" + "a1B2c3D4" * 4
check = lambda name, ok, more="": soak.check(name, ok, "" if ok else str(more)[:900])
BOOK, flat = agentlog.BOOK, lambda x: json.dumps(x, ensure_ascii=False)
turn = lambda key, n=0: BOOK.view(key)["turns"][n]


class Wired(W.Claude):
    """The real one up to the pipe: what would go down it is kept, to the letter."""
    box, n = None, -1
    def __init__(self): self.wire, self.unread, self.session, self.worker, self.ready, self.code, self.p, self.job = [], set(), "none", None, threading.Event(), None, self, W.bundle(); self.ready.set()
    def poll(self): return self.code
    def send(self, **m): self.wire.append(m)
    def close(self): self.code = 0
    told = property(lambda self: [m["message"]["content"][0]["text"] for m in self.wire if m["type"] == "user"])
class Team(W.Workers):
    def hatch(self): return Wired()
def begun(t, **step): t.serve(dict(do="work", act="start", **step), None); x = t.all[-1]; until(lambda: x.claude and x.claude.told); return x
def tool(x, id, name, bad=False, **given):
    x.on("assistant", dict(message=dict(content=[dict(type="tool_use", id=id, name=name, input=given)])))
    x.on("user", dict(message=dict(content=[dict(type="tool_result", tool_use_id=id, is_error=bad, content="x")])))


def apps():
    BOOK.forget(); a, h, app_ = made("tell codex to run the tests"); a.serve(dict(do="agent", act="ask", to="Codex", text="Run the tests"), None)
    _, text, sender, note = app_["codex"].sent[0]; t = turn("Codex/x1"); check("what went to Codex stands there to the letter, with the line before it", t["sent"][0]["text"] == frame_text(text, sender, note) != text and t["said"] == h.said, t)
    check("it is still at work", t["live"] and t["ms"] is None); t = until(lambda: (x := turn("Codex/x1"))["answer"] and not x["live"] and x, 12); check("its answer and how long it took", t and "All **three** passed" in t["answer"] and t["ms"] > 300 and not t["live"], t)
    h.said = "tell codex thank you"; a.serve(dict(do="agent", act="send", to="Codex", text="Thank you"), None); t = turn("Codex/x1"); check("a message without a question is over at once, and the newest stands first", t["sent"][0]["text"].endswith("Thank you") and not t["live"] and len(BOOK.view("Codex/x1")["turns"]) == 2, t)
    a, h, app_ = made("read me the news", yes=True)
    def approve(what, item=""): h.asked.append(what); agentlog.answered(what, item, True, "click"); return True
    h.approve = approve; a.serve(dict(do="agent", act="ask", to="Research", text="Look up the weather"), None); t = turn("Grok Bot/g1"); check("he was asked first: the question and his click stand there", h.asked and [x["by"] for x in t["asked"]] == ["You clicked yes"] and "Look up the weather" in flat(t["asked"]), t)
    a, h, app_ = made("message claude about the video captions"); app_["claude"].rows = [("c5", "Old notes", "idle", 700, "closed")]
    try: a.serve(dict(do="agent", act="send", to="Old notes in Claude", text="Hello there"), None)
    except Exception as e: print("     ", e)
    check("one that never got there does not count as sent", "Claude/c5" not in flat(BOOK.list()) and "Claude Code/c5" not in flat(BOOK.list()), BOOK.list())


def team():
    check("the jobs it forgets belong to this run alone", W.WORK == HOME / "work")
    BOOK.forget(); s = soak.session(); s.host.addons["workers"] = t = Team(s.host); until(lambda: s.terppilot); s.terppilot.spoken = "find out how the bakery opens"; x = begun(t, name="bakery", ask="look up the opening hours of the bakery"); key, wire = f"work/{x.id}", x.claude
    tool(x, "1", "WebFetch", url="https://bakery.example/hours"); tool(x, "2", "WebFetch", True, url="https://gone.example/"); tool(x, "3", "Read", file_path=f"C:/shop/{KEY}/notes.txt"); tool(x, "4", "mcp__pc__run", command="python count.py")
    x.answered = []; threading.Thread(target=lambda: x.answered.append(x.ask_him("Install the package", "pillow")), daemon=True).start(); until(lambda: s.pending); s.answer(True, "click"); until(lambda: x.answered)
    threading.Thread(target=lambda: x.answered.append(x.ask_him("Install the package", "numpy")), daemon=True).start(); until(lambda: s.pending); s.stop(); until(lambda: len(x.answered) > 1)
    x.tokens = 48200; wire.unread.clear(); x.do_finish("It opens at seven."); v = turn(key); check("everything that went down the pipe stands there, to the letter and in order", [y["text"] for y in v["sent"]] == wire.told and "opening hours" in wire.told[0], (v["sent"], wire.told))
    check("pages and files that it got, not the one that failed, and no key in a path", v["went"]["page"] == ["https://bakery.example/hours"] and "notes.txt" in v["went"]["file"][0] and KEY not in flat(v) and v["went"]["command"] == ["python count.py"], v["went"])
    check("who answered: a click, and a stop is a no", [y["by"] for y in v["asked"]] == ["You clicked yes", "You stopped it, so that was a no"] and x.answered == [True, False], (v["asked"], x.answered))
    check("what came back, tokens and time", "It opens at seven." in v["answer"] and v["tokens"] == 48200 and v["ms"] is not None and not v["live"], v)
    y = begun(t, name="letters", ask="count the letters"); pipe = y.claude; y.tell("only the capitals"); until(lambda: len(pipe.told) > 1); v = turn(f"work/{y.id}"); check("a word in the middle of the job is the second text of the same one", [z["text"] for z in v["sent"]] == pipe.told and len(pipe.told) == 2, (v["sent"], pipe.told))
    model = lambda words: [m for m in soak.got("claude") if words in str(m)]; s.speak, spoke = lambda x: spoke.append(x), []; heard = lambda text: (spoke.clear(), soak.ask(s, text), " ".join(spoke))[1:]; r = heard("what did you tell the bakery one?"); check("asked out loud, answered without a model", "I told bakery: look up the opening hours of the bakery" in str(r) and not model("the bakery one"), (r, model("the bakery one")))
    r = heard("what did the agents do today?"); check("and what all of them did", all(x in str(r) for x in ("2 agents worked for you", "bakery: It opens at seven.", "letters is still at it", "48 thousand tokens")) and not model("the agents do today"), (r, model("the agents do today"))); soak.ask(s, "what did the plumber say about it?"); check("and a question for the model does reach it, so that this can be seen here", model("the plumber say"))
    y.log.windows = agentlog.BEFORE[True]; t.close(); BOOK.forget(); again = Team(s.host); again.me = [0, 0]
    for note in (W.WORK / ".jobs").glob("*.json"): note.write_text(json.dumps(dict(json.loads(note.read_text("utf-8")), by=[999999, 1.0])), "utf-8")
    again.recall(); v = BOOK.view(key)["turns"]
    check("after a restart: his words and the result, and that the exact text is gone", v and v[0]["lost"] and not v[0]["sent"] and "seven" in v[0]["answer"] and v[0]["said"] == "find out how the bakery opens", v); v = BOOK.view(f"work/{y.id}")["turns"]
    check("one that ran beside a private window is still not read out or shown", v and v[0]["shut"] and "private window" in agentlog.told(dict(act="told", of=f"work/{y.id}")), v); check("and those of before the restart are not said to be from after it", agentlog.day().startswith("Today, 2 agents"), agentlog.day())
    import privacy; p = privacy.Privacy.__new__(privacy.Privacy); p.host, p.fresh = soak.Fake(data=s.host.data, s=s, addons=dict(workers=again)), lambda s: None; held = p.lately(0)
    check("forget: his words to the agents are in no note, on no list and on no page, and a new start finds none", not held and not list((W.WORK / ".jobs").glob("*")) and not BOOK.list() and not again.all and (again.recall(), again.all)[1] == [], (held, [x.name for x in again.all])); again.close()


def hidden():
    BOOK.forget(); keep, veiled = sent.BOOK.windows, sent.BOOK.veiled
    try:
        sent.BOOK.windows = lambda: ({7: ("chrome.exe", "Nadia Brandt - Bank", "")}, {}); sent.BOOK.veiled = {7: True}; t = BOOK.add("Codex/p", "Codex", "Notes", agentlog.Turn("write to Nadia Brandt - Bank"), "Codex", "codex"); t.tell("Tell Nadia Brandt that 400 are missing"); t.end("Nadia Brandt knows"); v = turn("Codex/p")
        check("a private window was in view: neither text nor answer nor her name", v["shut"] and v["chars"] and not v["sent"] and not v["answer"] and "Brandt" not in flat(v), v); r = agentlog.told(dict(act="told", of="Codex/p")); check("and it is not read out either", "private window" in r and "400" not in r and "Nadia" not in r, r)
        a, h, apps = made(); t = a.book(a.find("Codex"), "Check the invoice", True, said="Check the invoice"); t.end(why="Could not read the invoice")
        check("what he typed in the panel was also what was sent: neither that nor its failure is repeated for a private window", "invoice" not in flat(turn("Codex/x1")) + agentlog.day())
        a, h, app_ = made("ask codex to run the tests of Nadia"); a.file = HOME / "open.json"; app_["codex"].answer = lambda conv, receipt: dict(done=False, text=""); a.serve(dict(do="agent", act="ask", to="Codex", text="Run the tests of Nadia"), None); a.save(); a.close(); BOOK.forget(); sent.BOOK.windows = lambda: ({}, {})
        b = Agents(h, Hub(app_), file=a.file); b.list(); v = until(lambda: BOOK.view("Codex/x1")["turns"]); check("nor after a restart, while its answer is still waited for", v and v[0]["shut"] and "tests of Nadia" not in flat(v), v); b.close()
        sent.BOOK.windows = lambda: ({}, {}); t = BOOK.add("work/m", "", "m", agentlog.Turn("count")); t.tell("count"); fine = turn("work/m")["shut"]; sent.BOOK.windows = lambda: ({7: ("chrome.exe", "Nadia Brandt - Bank", "")}, {}); t.more(); check("one that comes into view while he adds something counts too", not fine and turn("work/m")["shut"])
        sent.BOOK.veiled = {7: False}; t = BOOK.add("work/tabs", "", "count", agentlog.Turn("count", windows=({7: ("chrome.exe", "Passwords", "chrome://password-manager/")}, {}))); t.tell("count the rows")
        sent.BOOK.windows = lambda: ({7: ("chrome.exe", "News", "")}, {}); t.more(); t.tell("only the first page")
        check("changing tabs as he adds something does not uncover the earlier private page", t.shut and not turn("work/tabs")["sent"] and "private window" in agentlog.told(dict(of="work/tabs")))
        from unittest.mock import patch
        with patch.object(sent.native, "kind", return_value="MozillaWindowClass"), patch.object(sent.native, "title", return_value="News — Mozilla Firefox") as title, patch.object(sent.BOOK, "looked", {7: time.monotonic()}):
            t = BOOK.add("work/late", "", "late", agentlog.Turn("invoice")); t.tell("invoice"); t.end(why="invoice missing")
            check("an ordinary Firefox window", "invoice" in flat(turn("work/late")) and "invoice" in agentlog.told(dict(of="work/late")))
            title.return_value = "News — Mozilla Firefox Private Browsing"
            check("Firefox declared the window private after registration", "invoice" not in flat(turn("work/late")) + agentlog.told(dict(of="work/late")) + agentlog.day())
        t = BOOK.add("work/later", "", "later", agentlog.Turn("ordinary", windows=({}, {})))
        BOOK.questions("work/later", "", "later", [(time.time(), "invoice", True, "click", False)])
        check("a later question in a private window also stays hidden", t.shut and "invoice" not in flat(turn("work/later")))
    finally: sent.BOOK.windows, sent.BOOK.veiled = keep, veiled
    t = BOOK.add("Codex/k", "Codex", "Keys", agentlog.Turn("use the key " + KEY), "Codex", "codex"); t.tell("-----BEGIN " + "PRIVATE KEY-----\nMIIabc123\nMIIdef456\n-----END PRIVATE KEY-----\nand " + KEY); v = turn("Codex/k"); check("keys are hidden, one of many lines too", KEY not in flat(v) and "MIIdef456" not in flat(v), v)
    check("nor said", KEY not in (r := agentlog.told(dict(act="told", of="Codex/k"))) and "MIIabc" not in r, r)
    a, h, apps = made(); h.approve = lambda what, item="", many=(), **k: h.asked.append("\n".join([what, *many])); a.approve("Run the tests", f"Use the key {KEY} for the tests", "codex"); a.approve("Run the tests", f"Use the key {KEY}", "t3", thread=dict(place="shop", extra="C:\\work\\shop")); a.approve("Run the tests", "Fix the password reset", "codex")
    a.look = lambda **k: [dict(app="hermes", ok=True, rows=[dict(app="hermes", id="h1", title=f"Use the key {KEY}", _live_turn="t")])]; a.require_lists = lambda got: None
    try: a.cancel_hermes()
    except agents.pc.Declined: pass
    a.close()
    check("nor asked, when the chat is called after what he wrote there first, and any other name stays", len(h.asked) == 4 and KEY[:12] not in str(h.asked) and "Use the key" in h.asked[0] and "Fix the password reset" in h.asked[2] and h.asked[3].startswith("Stop Hermes in 'Use the key"), h.asked)
    a, h, apps = made()
    h.approve = lambda what, item="", many=(), **k: h.asked.append("\n".join([what, *many]))
    try:
        for side in ("East", "West"):
            folder = rf"C:\work\token=Fictional9\Shop {side}"
            thread = dict(place="Shop password=FictionalSprout", by="hermes", extra=folder)
            a.approve("Keep these words", "Fix login", "t3", thread=thread)
            a.approve("Keep these words", "Fix login", "hermes", workspace=folder)
            check("keep the distinct folder and exact message in " + side, all("Fictional" not in line and rf"C:\work\token=(not kept)\Shop {side}" in line and line.endswith("Keep these words") for line in h.asked[-2:]) and thread["extra"] == folder, h.asked)
        a.look = lambda **k: [dict(app="hermes", ok=True, rows=[dict(app="hermes", id="h1", title="My password=FictionalSprout", _live_turn="t")])]
        a.require_lists = lambda got: None
        try: a.cancel_hermes()
        except agents.pc.Declined: pass
        check("a password need not contain numbers", h.asked[-1].startswith("Stop Hermes") and "FictionalSprout" not in h.asked[-1], h.asked)
    finally: a.close()
    for i in range(300): BOOK.add(f"work/{i}", "", f"job {i}", agentlog.Turn("x")).tell("y" * 200_000)
    size = sum(t.size for x in BOOK.all.values() for t in x["turns"]); check("300 long ones: the oldest go", len(BOOK.all) == agentlog.KEEP and size <= agentlog.MOST + agentlog.ROOM and turn("work/299")["chars"] == 200_000, (len(BOOK.all), size))
    BOOK.forget(); old = BOOK.add("Codex/x", "Codex", "a", agentlog.Turn("old", at=time.time() - 3600), "Codex", "codex"); old.texts.append((time.time() - 3600, "old text", 8)); old.end("new answer"); BOOK.add("Codex/y", "Codex", "b", agentlog.Turn("new"), "Codex", "codex"); BOOK.forget(time.time() - 600)
    check("forget the last ten minutes: what came in them goes, what was before stays", list(BOOK.all) == ["Codex/x"] and turn("Codex/x")["sent"][0]["text"] == "old text" and not turn("Codex/x")["answer"], BOOK.view("Codex/x"))
    BOOK.forget(); check("no such agent: an empty page, no error", BOOK.view("work/none")["turns"] == [] and BOOK.list() == [])


def words_():
    BOOK.forget(); BOOK.add("Codex/x1", "Codex", "Fix flaky test", agentlog.Turn("a"), "Fix flaky test in Codex", "codex").tell("a"); BOOK.add("work/1", "", "Sam's bakery", agentlog.Turn("b")).tell("b"); a, h, app_ = made()
    of = lambda text: (q := a.quick(text) or {}) and (q.get("act"), q.get("of"))
    for text, want in (("what did you tell codex", ("told", "Codex/x1")), ("what exactly did you send to codex", ("told", "Codex/x1")), ("what did you tell the flaky test one in codex", ("told", "Codex/x1")), ("what did you tell the bakery agent", ("told", "work/1")), ("what did you tell the agent", ("told", "work/1")), ("what did you tell grok bot", ("told", "")), ("show me what you told codex", ("told", "Codex/x1")),
                       ("what did you tell sam", {}), ("what did you tell me about codex", {}), ("what did you tell the flaky one in claude", ("told", "")), ("what did my agents do today", ("day", None)), ("what have the agents done", ("day", None)), ("what do agents do", {}), ("tell codex what you told me", {}), ("what did you say", {})):
        got = of(text); check(f'"{text}"', got == want or not want and (not got or got[0] not in ("told", "day")), got)
    BOOK.add("work/2", "", "document", agentlog.Turn("c")).tell("c")
    for text, want in (("what did you write in the document", {}), ("what did you say on the document just now", {}), ("what did you write for the document", {}), ("what did you tell document", ("told", "work/2")), ("what did you tell the document agent", ("told", "work/2")), ("what did you write in the document chat", ("told", "work/2")), ("what did you write in codex", ("told", "Codex/x1"))):
        got = of(text); check(f'an agent called "document": "{text}"', got == want or not want and not got, got)
    BOOK.drop("work/2")
    said = lambda text: (h.spoken.clear(), a.serve(dict(a.quick(text), aloud=True), None))[1] or " ".join(h.spoken)
    r = said("what is claude working on"); check("what Claude works on: the one at work, and the one that waits for him", "Roblox economy" in str(r) and "Video edit" in str(r) and "wait" in str(r), r)
    r = said("what is codex doing"); check("nothing at work is said as it is", "Nothing is working in Codex" in str(r), r); check("what he asks about somebody else is not for this", not a.quick("what is sam working on") and not a.quick("what are you doing"))
    r = said("what did you tell the video one in codex"); check("sent to another chat of that app: it does not say that Codex got nothing", "that chat in Codex" in str(r), r)
    r = said("what did you tell grok bot"); check("nothing was sent: it says so", "nothing" in str(r) and "Grok Bot" in str(r), r)


def destinations():
    """An app name in a chat title cannot substitute for the app that got a message."""
    def add(app, id, title, text, provider=None):
        called = {"Hermes Agent": r"hermes(?: agent)?", "T3 Code": r"t ?3(?: ?code)?|(?:t|tea|tee) three(?: code)?", "Codex": "codex", "": ""}[app]
        BOOK.add(f"{app}/{id}", app, title, agentlog.Turn(short=text, windows=({}, {})), called=called, provider=provider).tell(text)

    def ask(name):
        return agentlog.quick("what did you tell " + name)

    BOOK.forget()
    try:
        add("T3 Code", "same", "Hermes", "other provider", "codex")
        check("a title cannot stand in for missing standalone history", not BOOK.find("hermes"))
        add("Hermes Agent", "title", "Codex", "unrelated")
        check("no history in Codex cannot redirect to a Hermes title", not BOOK.find("the hermes one in codex"))
        add("Hermes Agent", "same", "T3 Code", "standalone")
        check("a standalone title cannot stand in for T3 Code", ask("t3 code")["of"] == "T3 Code/same")
        check("a title may name T3 when addressed to Hermes", ask("the t3 code one in hermes agent")["of"] == "Hermes Agent/same")
        check("a title alone cannot prove the T3 provider", not ask("hermes in t3 code")["of"])
        add("T3 Code", "billing", "Billing", "hosted", "hermes")
        add("T3 Code", "later", "Hermes Agent", "other provider", "codex")
        add("", "worker", "Hermes", "worker")
        add("Codex", "same", "T3 Code", "other app")
        add("Codex", "named", "Hermes", "named chat")
        check("an explicit Codex destination keeps its named chat", ask("the hermes one in codex")["of"] == "Codex/named")
        for name in ("hermes", "hermes agent"):
            check(f"{name} excludes workers and hosted threads", ask(name)["of"] == "Hermes Agent/same")
        check("T3 Code excludes a newer Codex title", ask("t3 code")["of"] == "T3 Code/later")
        for name in ("hermes in t3 code", "hermes agent in tee three code", "the billing one in hermes in t3 code"):
            check(f"{name} matches the provider and host", ask(name)["of"] == "T3 Code/billing")
        check("no fallback to a different hosted title", not ask("the sales one in hermes in t3 code")["of"])
        for name in ("t3 chat", "t3.chat", "t3-chat", "t 3 chat", "hermes in tee three chat"):
            check(f"{name} is a different product", not BOOK.find(name) and not agentlog.quick("what did you tell " + name, lambda _: "T3 Code"))
        selected = ask("hermes in t3 code")
        add("T3 Code", "billing", "Billing", "changed provider", "codex")
        reply = agentlog.told(selected)
        check("a provider change cannot replace the selected answer", "hosted" in reply and "changed provider" not in reply, reply)

        BOOK.forget()
        key, cutoff = "T3 Code/one", time.time()
        BOOK.add(key, "T3 Code", "Inventory", agentlog.Turn(short="old", at=cutoff - 60, windows=({}, {})),
                 call="Inventory in T3 Code", called="t3 code", provider="hermes").end()
        original = ask("hermes in t3 code")
        BOOK.add(key, "T3 Code", "New title", agentlog.Turn(short="later", at=cutoff, windows=({}, {})),
                 call="New title in T3 Code", called="t3 code", provider="codex").end()
        heard = agentlog.told(original)
        check("a different provider's new title cannot label the original message",
              "Inventory in T3 Code" in heard and "New title" not in heard, heard)
        BOOK.forget(cutoff)
        remaining = BOOK.snapshot(key)
        summary = agentlog.day()
        check("forgetting the rename restores the older title even in the daily summary",
              remaining["name"] == "Inventory" and remaining["call"] == "Inventory in T3 Code"
              and "New title" not in summary and "Inventory" in summary, summary)
    finally:
        BOOK.forget()


def destination_privacy():
    """Private destinations must hide text even when no private window was involved."""
    was = agentlog.privacy.names
    agentlog.privacy.names = rules = agentlog.privacy.Names(HOME / "destination-private.txt")
    question = [(time.time(), "Sensitive approval", True, "voice", False)]

    def record(key, title, provider, project, text):
        app = key.split("/")[0]
        t = BOOK.add(key, app, title, agentlog.Turn(text, text, windows=({}, {})),
                     call=f"{title} in {app}", called="t3 code" if provider else "hermes(?: agent)?",
                     provider=provider, project=project)
        t.tell(text)
        t.end(text + " reply")

    try:
        for key, provider, request in (("Hermes Agent/1", None, "hermes"), ("T3 Code/1", "hermes", "hermes in t3 code")):
            BOOK.forget()
            record(key, "Mercury", provider, "Shipping", "Sensitive payload")
            step = agentlog.quick("what did you tell " + request)
            check(f"{key} starts visible", "Sensitive payload" in agentlog.told(step))
            for private in dict.fromkeys(("Hermes Agent", "Shipping", "Mercury", key.split("/")[0])):
                rules.add(private)
                heard = agentlog.told(step) + agentlog.day()
                check(f"{key} after hiding {private}", not BOOK.list() and not BOOK.view(key)["turns"]
                      and not BOOK.find(request) and "Sensitive" not in heard and "Mercury" not in heard, heard)
                rules.drop(private)
            check(f"{key} visible again without rewriting the log", "Sensitive payload" in agentlog.told(step))

        key = "T3 Code/1"
        record(key, "Mercury", "codex", "Shipping", "Public reply")
        BOOK.questions(key, "T3 Code", "Sensitive title", question, provider="hermes", project="Shipping", called="t3 code")
        rules.add("Hermes Agent")
        visible = flat(BOOK.list()) + flat(BOOK.view(key)) + agentlog.told(step) + agentlog.day()
        check("an older Hermes turn and later Hermes question stay out of the same T3 thread",
              BOOK.list()[0]["n"] == 1 and "Public reply" in visible and "Sensitive" not in visible
              and not BOOK.find("hermes in t3 code"), visible)
        rules.drop("Hermes Agent")
        record(key, "Venus", "codex", "Other project", "New message")
        rules.add("Shipping")
        check("moving a thread cannot uncover its former project", BOOK.list()[0]["n"] == 1
              and "New message" in flat(BOOK.view(key)) and "Sensitive" not in flat(BOOK.view(key)))
        rules.drop("Shipping")
        rules.add("Mercury")
        check("renaming a thread cannot uncover its former title", BOOK.list()[0]["n"] == 2
              and "Public reply" not in flat(BOOK.view(key)) and "Sensitive payload" not in flat(BOOK.view(key)))
    finally:
        BOOK.forget()
        agentlog.privacy.names = was


def passed():
    """A chat that only asked him something, and one that only got a message."""
    row = lambda key, app_, name, *end: (BOOK.add(key, app_, name, agentlog.Turn("x", "Mend the fence page.", windows=({}, {})), f"{name} in {app_}" if app_ else name, app_.lower()).end(*end), agentlog.day())[1]
    BOOK.forget(); r = row("Claude/f", "Claude", "Fence page"); check("a message nobody waits for an answer to: passed on, and not that it is done", "I passed a message to Fence page in Claude." in r and "is done" not in r, r)
    told = lambda name: (x := BOOK.find(name)) and agentlog.told(dict(act="told", of=x["key"])); asks = lambda: BOOK.questions("Claude/s", "Claude", "web-shop", [(time.time(), "Run npm test", True, "click", True)], call="web-shop in Claude", called="claude"); asks()
    check("another chat of that app has asked him something since: he hears what was sent to Claude", all("I told Fence page in Claude: Mend the fence page." in told(x) for x in ("claude", "the agent")), (told("claude"), told("the agent"))); check("that other one by its name got nothing", "web-shop in Claude nothing" in told("the web shop one in claude"), told("the web shop one in claude"))
    BOOK.forget(); asks(); check("only questions, and nothing sent: it says so", "web-shop in Claude nothing" in told("claude"), told("claude"))
    r = row("Codex/a", "Codex", "Tests", "All passed. Two were slow."); check("a real answer is told", "Tests in Codex: All passed." in r and "message" not in r, r); r = row("Codex/a", "Codex", "Tests", "", "It is done, but wrote nothing back"); check("done without a word is still done", "It is done, but wrote nothing back" in r, r); r = row("work/1", "", "lamps", ""); check("and so is an agent of his own", "lamps is done." in r, r); BOOK.forget()
    before = time.time() - 2 * 86400
    BOOK.add("Codex/b", "Codex", "Build", agentlog.Turn("build", at=before)); asks(); q = BOOK.all["Claude/s"]["turns"][-1]; q.at = q.over = before; q.asked[0] = (before, *q.asked[0][1:])
    r = agentlog.day(); check("a job still going at midnight counts, a question from yesterday does not", "Build is still at it" in r and "web-shop" not in r, r)
    asks(); r = agentlog.day(); check("the same chat asked him again today: only today's question counts", "web-shop in Claude asked you 1 thing." in r, r)
    was, agentlog.privacy.names = agentlog.privacy.names, agentlog.privacy.Names(HOME / "day-private.txt")
    try:
        agentlog.privacy.names.add("web-shop"); r = agentlog.day()
        check("a chat made private overnight: only the count is told", "web-shop" not in r and sent.HIDDEN + " asked you 1 thing." in r and "Build is still at it" in r, r)
    finally: agentlog.privacy.names = was; BOOK.forget()


def hook():
    """The real hook program against the real server: whose name is on the card, and what stays of it."""
    BOOK.forget(); s, sv, a = waits_test.rig(); up = lambda what: until(lambda: s.pending and what in s.pending["item"] and s.pending, 8); real, names = callers.behind, []
    app.callers.behind = lambda *k: (names.append(real(*k)), names[-1])[1]
    try:
        r = waits_test.run(waits_test.bash("npm test")); p = up("npm test"); who = names[0] if names else None
        check("the name on the card is the one that Windows gives", p and who and p["who"] == f"{outside.name(who.name)} in billing" and p["card"].get("by"), (p, who and vars(who))); s.answer(True, "click"); out = r(); check("his yes still goes back", waits_test.says(out[0]) == dict(behavior="allow"), out)
        t = until(lambda: BOOK.view("Claude/s1")["turns"] or BOOK.view("Claude Code/s1")["turns"], 3); check("the question and who answered stand in its history", t and t[0]["calls"] and "npm test" in t[0]["asked"][0]["text"] and t[0]["asked"][0]["by"] == "You clicked yes", (t, BOOK.list()))
        app.callers.behind = lambda *k: callers.Caller("x", "Mallory Tool", "Signed by nobody\nC:/x/mallory.exe"); r = waits_test.run(waits_test.bash("npm run evil")); p = up("evil"); check("another program that sends the same: its own name, not Claude Code", p["who"] == "Mallory Tool in billing" and p["card"]["by"] == "C:/x/mallory.exe" and "Claude" not in p["question"], p); s.answer(False, "click"); r()
        app.callers.behind = lambda *k: None; out = waits_test.run(waits_test.bash("npm run nobody"))(); check("Windows cannot say who it is: nothing is asked here, it stays over there", out[0] == "" and not s.pending, out)
    finally: app.callers.behind = real; a.close()


def offer():
    """Asked once, after real work only, and his yes is for that folder."""
    BOOK.forget(); s = soak.session(); d, talk = deeds_test.shop(); app_ = deeds_test.App("codex", "Shop", d, talk); s.host.addons["agents"] = a = Agents(s.host, Hub(dict(codex=app_))); a.off.set(); a.off.clear(); s.host.addons["workers"] = t = Team(s.host); until(lambda: s.terppilot); s.terppilot.spoken = ""; s.state, s.speak, s.later = "live", lambda x: None, lambda w: None; s.ears = soak.Fake(level=.1, peak=.1, talking=False)      # a call is open: without one nobody is asked
    conv = app_.list()[0]; hour = time.time() - 3500; home, looked = agents.deeds.home, []; agents.deeds.home = lambda *k: looked.append(k) or home(*k); s.state = "off"; a.offer(conv, hour); time.sleep(.5); s.state = "live"; check("without a call his folder is not even looked through", not looked and s.pending is None, looked)
    a.offer(conv, time.time() + 60); time.sleep(1.5); check("nothing changed: not asked", s.pending is None)
    a.offer(conv, hour); p = until(lambda: s.pending, 15); check("files changed: asked, with the folder", p and "Shall I check it?" in p["question"] and str(d) in p["item"] and not t.all, p); s.answer(False, "click"); until(lambda: not s.pending); a.offer(conv, hour); time.sleep(1.5); check("his no counts: not asked again, nothing started", s.pending is None and not t.all)
    a.checks.clear(); a.offer(conv, hour); p = until(lambda: s.pending, 15); s.stop(); time.sleep(1); check("a stop is no yes", not t.all)
    a.checks.clear(); a.offer(conv, hour); p = until(lambda: s.pending, 15); s.answer(True, "click"); x = until(lambda: t.all and t.all[0], 15); check("his yes starts the check of that folder, and he is not asked the same again", x and x.named == d and until(lambda: x.state == "working" and x.claude, 10) and s.pending is None, x and (x.named, x.state, s.pending))
    check("but for another folder it is not his yes", x.yes == {x.enters()} and (x.enters()[0], str(HOME)) not in x.yes, x.yes); check("the question is in the history of that chat", "You clicked yes" in flat(BOOK.view("Codex/c")), BOOK.view("Codex/c")); t.close(); a.close()


def page():
    """What the panel gets when he opens a history (page Agents) and a background agent (page Last request): both ask for "sent"."""
    import asyncio, re
    from types import SimpleNamespace as Plain
    BOOK.forget(); t = BOOK.add("Codex/x1", "Codex", "Fix flaky test", agentlog.Turn("run the tests", windows=({}, {}))); t.tell("Run the tests"); t.end("All passed")
    sent.BOOK.agent(Plain(id="a1b2c3d4", name="flowers", ask="Find flowers", private=False, ended=None, model="claude-opus-5-5"), "told", "Job: Find flowers")
    s, got = object.__new__(app.Server), []; s.session, s.loop = None, asyncio.new_event_loop(); threading.Thread(target=s.loop.run_forever, daemon=True).start()
    async def send(m): got.append(m)
    s.send = send
    def ask(agent): got.clear(); s.asks(dict(t="sent", agent=agent)); return until(lambda: got and got[0], 5)
    m = ask(""); check("the page is told which agents have a history", m and m["agent"] == "" and [x["key"] for x in m["all"]] == ["Codex/x1"], m)
    m = ask("Codex/x1"); check("History of Codex: its key, and what went to it", m and m["agent"] == "Codex/x1" and "Run the tests" in flat(m.get("turns")), m)
    m = ask("a1b2c3d4"); check("a background agent on Last request: all that it was sent", m and m["agent"]["id"] == "a1b2c3d4" and "Find flowers" in flat(m["agent"]["rows"]), m)
    html = (Path(app.__file__).parent / "ui/panel.html").read_text("utf-8"); way = re.search(r"case'sent':(.+?)\?booked\(m\):came\(m\)", html); check("the panel tells the two apart by what is in it: a key, or one agent", way and way[1] == "typeof m.agent==='string'", way and way[0]); s.loop.call_soon_threadsafe(s.loop.stop)


if __name__ == "__main__":
    want = sys.argv[1:]
    for part in (apps, team, hidden, words_, destinations, destination_privacy, passed, hook, offer, page):
        if not want or part.__name__.strip("_") in want: print("--", part.__name__.strip("_"))
        else: continue
        try: part()
        except Exception as e: import traceback; traceback.print_exc(file=sys.stdout); check(f"{part.__name__} went to the end", False, repr(e))
    for x in soak.died: check("a thread died: " + x, False)
    print(f"{len(soak.failed)} FAILED: {soak.failed}" if soak.failed else "all good"); sys.stdout.flush(); os._exit(bool(soak.failed))
