"""What he said yes and no to: the exact question, his answer and what came of it, on the page History and when he asks.
    python lab/receipts_test.py        the real asking, the real log and the real reading, without a voice, a window or a model"""
from here import LAB, ROOT, SCRATCH
import json, shutil, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import app, narrate, privacy, receipts, sent, veil
OUT = Path(SCRATCH + "/receipts-test"); shutil.rmtree(OUT, ignore_errors=True); LOGS = OUT / "calls"; LOGS.mkdir(parents=True)
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


def until(ok, wait=5):
    end = time.time() + wait
    while time.time() < end and not ok(): time.sleep(.005)
    return ok()


class Asker(app.Session):
    """The real asking, answering and writing down."""
    def __init__(self):
        self.asking, self.pending, self.state, self.mode, self.cards, self.terppilot = threading.Lock(), None, "idle", "", [], Fake(card=None, window=None, goal="", spoken="", halted=False)
        self.data, self.logs, self.answered, self.file, self.hush, self.active = OUT, LOGS, 0.0, None, False, ""
        self.outside, self.whose = Fake(now=None, about=lambda job: ""), Fake(clicked=lambda goal: None); self.worker = None
    def push(self, **m): self.cards.append(m)
    def speak(self, text): pass
    def log(self, kind, **f): super().log(kind, **f); self.wrote = kind

    def ask(self, what, item="", yes=True, how="voice", who="", job=True):
        got, self.wrote = [], ""
        def go(): self.worker = threading.current_thread() if job else None; got.append(self.approve(what, item, who))
        t = threading.Thread(target=go, daemon=True); t.start(); until(lambda: self.pending and self.wrote == "hold"); self.answer(yes, how); t.join(5); return got

    def request(self, goal, status="done", say="Done."):
        self.log("result", status=status, say=say, ms=9); self.log("trace", goal=goal[:80], way="brain")


flat = lambda x: json.dumps(x, ensure_ascii=False)
history = lambda: app.Server.history(Fake(logs=LOGS))
page = lambda: receipts.page(LOGS)


def kept():
    s = Asker(); TO = 'Send "Five mats is fine" to Priya in Discord'
    check("the yes went through", s.ask(TO) == [True]); s.log("step", text="Clicked Send", ok=True, ms=5); s.request("tell Priya five mats is fine")
    x = page()[0]; check("the exact question, his answer and what came of it", (x["ask"], x["yes"], x["by"], x["came"]) == (TO, True, "You said yes", "Clicked Send."), x); check("with the time", abs(x["at"] - time.time()) < 10)
    r = history()[0]; check("beside the request as well, in its place", [x.get("ask") for x in r["steps"]] == [TO, None] and r["steps"][0]["text"] == "You said yes" and r["steps"][1]["text"] == "Clicked Send", r["steps"])
    s.ask("Delete 2 files", "a.txt\nb.txt", False, "click"); s.request("delete them", "stopped", "Stopped.")
    x = page()[0]; check("a no: what it was about, and that nothing came of it", (x["ask"], x["by"], x["came"]) == ("Delete 2 files: a.txt\nb.txt", "You clicked no", ""), x)
    s.ask("Press Buy", "$40"); s.log("step", text="Clicked Buy", ok=False, ms=5); s.request("buy it", "fail", "It did not work."); check("a step that went wrong is not told as done", page()[0]["came"].startswith("That did not work") and not page()[0]["ok"], page()[0])
    s.ask("Press Post"); s.log("step", text="Clicked Post", ok=True, ms=5); s.request("post it", "unproven", "I pressed it."); check("nor one that could not be checked", "could not make sure" in page()[0]["came"], page()[0])
    s.ask("Press Pay"); s.request("pay", "stopped", "Stopped."); check("he stopped it before anything ran", page()[0]["came"] == "You stopped it after that.", page()[0])
    s.ask("Press Archive"); s.log("step", text="Clicked Archive", ok=True, ms=5); s.log("step", text="Clicked Inbox", ok=False, ms=5); s.request("archive"); check("only the step right after the yes counts for it", page()[0]["came"] == "Clicked Archive." and page()[0]["ok"], page()[0])
    s.ask("Press Send all", "", False, "stop"); s.request("send all", "stopped"); check("a stop is told as a stop", page()[0]["by"] == "You stopped it, so that was a no", page()[0])
    s.log("hold", what="Press Leave", item="", who="", job=True); s.request("leave", "stopped"); check("no answer: it does not say that he gave one", page()[0]["yes"] is None and "No answer" in page()[0]["by"], page()[0]); s.log("answer", yes=True, how="click", ms=1); check("and a later answer is not taken for this one", page()[0]["yes"] is None, page()[0])
    s.ask("Run npm install", "", True, "click", "Codex", False); s.log("step", text="Opened Spotify", ok=True, ms=5); s.request("open Spotify"); x = page()[0]
    check("what another program asked: who it was, and nothing of his own request is taken for what came of it", x["who"] == "Codex" and "Spotify" not in x["came"] and "not in this log" in x["came"], x); check("nor does it stand among the steps of his request", all(x.get("ask") is None for x in history()[0]["steps"]), history()[0])
    old = LOGS / "2020-01-01_old.jsonl"; old.write_text("".join(json.dumps(dict(dict(at=time.time(), kind=k), **f)) + "\n" for k, f in (("hold", dict(what="Press Old", item="", who="")), ("answer", dict(yes=True, how="voice", ms=5)), ("step", dict(text="Clicked Old", ok=True, ms=1)), ("result", dict(status="done", say="Done.", ms=1)), ("trace", dict(goal="old", way="brain")), ("hold", dict(at="x")))) + "{half a li", "utf-8")
    check("a log from an older version is read too, and a damaged line harms nothing", (x := next(x for x in page() if x["ask"] == "Press Old"))["came"] == "Clicked Old.", x); old.unlink()


def private():
    s = Asker(); before = lambda: "".join(p.read_text("utf-8") for p in LOGS.glob("*.jsonl"))
    s.ask('Send "hello" to Edelweiss', "line one\nfrom Enzian Bank"); s.log("step", text="Clicked Send at Edelweiss", ok=True, ms=5); s.request("say hello")
    names, privacy.names = privacy.names, privacy.Names(OUT / "private.txt")
    try:
        check("control: it is there", "Edelweiss" in flat(page()) and "Enzian" in flat(page()))
        privacy.names.add("Enzian Bank"); check("private by now: one line of it hides the whole question, and what came of it", "Edelweiss" not in flat(page()) and "Enzian" not in flat(page()) and "Edelweiss" not in receipts.told(LOGS), page()[0]); check("beside the request too", "Enzian" not in flat(history()[0]["steps"][0]) and "Edelweiss" not in flat(history()[0]["steps"][0]), history()[0])
    finally: privacy.names = names
    here, sent.BOOK.here = sent.BOOK.here, lambda within=10: True
    try: s.ask("Press Send to Alraune", "Alraune"); s.log("step", text="Clicked Alraune", ok=True, ms=5); s.request("send it", say="Alraune has it.")
    finally: sent.BOOK.here = here
    check("at a private window only that something was asked", "Alraune" not in before() + flat(page()) + receipts.told(LOGS) and "private window" in page()[0]["ask"] and page()[0]["yes"] is True, page()[0])
    s.hush = True; s.ask("Reply with Holunder"); s.hush = False; check("what is kept out of the log is not here either", "Holunder" not in before() + flat(page()) and "not kept" in page()[0]["ask"], page()[0]); s.request("reply")
    s.ask("Type", "my password is hunter2hunter"); s.request("type it"); check("nor a password", "hunter2" not in before() + flat(page()), page()[0])
    size = before(); receipts.told(LOGS); page(); history(); check("reading writes nothing", before() == size and {p.name for p in OUT.iterdir()} <= {"calls", "private.txt"}, list(OUT.iterdir()))
    a = time.time(); time.sleep(.05); s.ask("Press Vergissmeinnicht"); s.request("forget me not"); check("control: the newest one is there", "Vergissmeinnicht" in flat(page()))
    for p in LOGS.glob("*.jsonl"): privacy.cut(p, lambda x: privacy.when(x) < a - .02)
    check("forgotten: gone here as well, and the ones before stay", "Vergissmeinnicht" not in flat([page(), history()]) + receipts.told(LOGS) and page(), page()[:1])
    for p in LOGS.glob("*.jsonl"): p.unlink()
    check("everything deleted: nothing left", page() == [] and receipts.told(LOGS) == "Today, no yes of yours is in my log.", receipts.told(LOGS))


def said():
    s = Asker(); host = Fake(s=s, data=OUT, private=lambda: setattr(s, "hush", True), addons={}, busy=lambda: False); s.host = host; n = narrate.Narrate(host); s.secrets, s.rest, s.lastly = (), None, ""
    q = lambda text: n.quick(text, None) or {}
    for text, want in (("What did I say yes to today?", ("yes", "today")), ("what did I say yes to", ("yes", "today")), ("Hey Terp, what have I said yes to this week?", ("yes", "this week")), ("What did I say no to yesterday?", ("no", "yesterday")), ("what did I approve today", ("yes", "today")), ("Show me what I said yes and no to today", ("both", "today"))):
        step = q(text); check(f"for here: {text}", (step.get("act"), step.get("answers"), step.get("span")) == ("asked", *want) if want else not step, step)
    for text in ("what did I say", "what did you say yes to", "what did I say yes to in the meeting", "what did I approve", "say yes to Sam", "what did she say yes to today", "what did I agree to in the contract", "what did I say to Priya today", "what did I turn down the volume to"):
        check(f"not for here: {text}", q(text).get("act") != "asked", q(text))
    for i, name in enumerate(("Ada", "Bo", "Cy", "Di")): s.ask(f'Send "hi" to {name}', "", i != 1); s.log("step", text=f"Clicked Send for {name}", ok=True, ms=1); s.request("send it")
    text = n.serve(q("What did I say yes to today?"), None); print("      ", text)
    check("how many, the newest first, with what came of it", text.startswith("Today you said yes to 3 things.") and text.index("Di") < text.index("Cy") < text.index("Ada") and "Clicked Send for Di" in text and "Bo" not in text, text)
    check("what he hears of it goes into no log a second time", s.hush and s.secret(text)); s.hush = False
    text = receipts.told(LOGS, "no"); check("a no alone", "to 1 thing." in text and "Bo" in text and "Ada" not in text, text); check("both, each with its answer", ", no:" in receipts.told(LOGS, "both") and ", yes:" in receipts.told(LOGS, "both"), receipts.told(LOGS, "both"))
    check("yesterday there was nothing, and it says of what", receipts.told(LOGS, "yes", "yesterday") == "Yesterday, no yes of yours is in my log.", receipts.told(LOGS, "yes", "yesterday"))
    s.ask("Delete 900 files", "\n".join(f"file number {i}.txt" for i in range(900))); check("a very long one is said in short, and stands on the page with how much more there is", len(receipts.told(LOGS)) < 900 and "more characters" in page()[0]["ask"], len(receipts.told(LOGS)))
    s.terppilot.guest = Fake(risk=lambda *a: None); check("another program does not get it", not q("What did I say yes to today?"))
    try: n.serve(dict(do="narrate", act="asked", answers="yes", span="today"), None); check("  not by the step itself either", False)
    except RuntimeError: check("  not by the step itself either", True)
    v = veil.Veil(Fake(s=Fake(real=False), addons={}, push=lambda **k: None)); step = dict(do="narrate", act="asked"); check("nobody watches: no question", v.asks(step) == ""); v.put(call="Zoom")
    check("others see his screen: he is asked before it is read out", "while your screen is shared in Zoom" in v.asks(step) and not v.asks(dict(do="narrate", act="again")), v.asks(step)); v.close()
    html = (Path(ROOT) / "ui" / "panel.html").read_text("utf-8"); check("and the page it stands on is one of those that hide", "SHY={history:" in html and "asks=m.asks||[]" in html)


def mixed_up():
    """Lines that stand beside each other in a log and do not belong together, and names that hide in other ways."""
    s, T = Asker(), time.time(); hold = lambda at, what, item="", job=True, **k: dict(at=at, kind="hold", what=what, item=item, who="" if job else "Codex", job=job, **k); yes = lambda at, **k: dict(at=at, kind="answer", yes=True, how="click", ms=1, **k)
    def put(*lines, name="a.jsonl"): (LOGS / name).write_text("".join(json.dumps(x) + "\n" for x in lines), "utf-8")
    def clear(): [p.unlink() for p in LOGS.glob("*.jsonl")]
    clear(); after = [dict(at=T - 100, kind="step", text="Opened Spotify", ok=True, ms=1), dict(at=T - 99, kind="result", status="done", say="Done.", ms=1500), dict(at=T - 99, kind="trace", goal="open Spotify", way="brain")]
    put(hold(T - 900, "Press Pay"), yes(T - 899), *after); x = page()[0]; check("it broke off after the yes: what the next request did is not what came of it", "Spotify" not in x["came"] and "not in the log" in x["came"], x)
    check("nor does the question stand under that request", [x.get("ask") for x in history()[0]["steps"]] == [None], history()[0])
    put(hold(T - 104, "Press Play"), yes(T - 102), after[0], dict(after[1], ms=6000), after[2]); check("control: a yes of the same request keeps it", page()[0]["came"] == "Opened Spotify." and history()[0]["steps"][0].get("ask") == "Press Play", page()[0])
    put(hold(T - 900, "Run it", job=False, asked=1), yes(T - 90, asked=2)); check("a yes to a question of another log is not taken for the one left open here", page()[0]["yes"] is None, page()[0])
    clear(); s.ask("Press Send"); lines = [json.loads(x) for p in LOGS.glob("*.jsonl") for x in p.read_text("utf-8").splitlines()]; check("the question and its answer carry the same number", lines[0].get("asked", 0) == lines[1].get("asked") and page()[0]["yes"] is True, lines)
    clear(); [put(hold(T - 5, f"Press {i}"), yes(T - 4), name=f"{i:03}.jsonl") for i in range(70)]; check("many short calls: none is left out", len(page()) == 70, len(page())); clear()
    (LOGS / "a.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in (hold(T - 5, "Press Pay\u2028now"), yes(T - 4))), "utf-8"); check("a question with a line separator in it is not lost", len(page()) == 1, page()); clear()
    s.secrets = [(time.time(), {*"meet alraune at the old harbour at nine".split()})]; s.ask('Send "Meet Alraune at the old harbour at nine" to Bo'); s.ask("Send this to Bo", "Meet Alraune at the old harbour at nine"); s.ask("Press Pay", "$40"); s.secrets = ()
    text = "".join(p.read_text("utf-8") for p in LOGS.glob("*.jsonl")); check("what was read out of his notifications is not kept with a question", "Alraune" not in text + flat(page()) and "Press Pay: $40" in flat(page()), page())
    names, privacy.names = privacy.names, privacy.Names(OUT / "private.txt")
    try:
        privacy.names.add("Enzian Bank")
        for what, item in (("Send it to Enzian", "Bank account"), ("Send this", "to Enzian\nBank"), ("Open https://enzianbank.com/pay", "")): put(hold(T - 5, what, item), yes(T - 4)); check(f"private by now, also written like this: {what}", "nzian" not in flat(page()) + receipts.told(LOGS), page()[0])
        put(hold(T - 5, "Open https://example.com/pay"), yes(T - 4)); check("control: another site stays", "example.com" in flat(page()), page()[0])
        put(*(x for i in range(20) for x in (hold(T - i, "Delete 600 files", "\n".join(f"report number {j}.txt" for j in range(600))), yes(T - i)))); n, call = [], sent.Cover.__call__; sent.Cover.__call__ = lambda self, line: n.append(1) or call(self, line)
        try: page()
        finally: sent.Cover.__call__ = call
        check("a long list is looked at once, and not line by line again and again", len(n) < 100, len(n))
    finally: privacy.names = names; clear(); (OUT / "private.txt").unlink(missing_ok=True)
    html = (Path(ROOT) / "ui" / "panel.html").read_text("utf-8"); check("an open page looks again after each request, so what was forgotten goes from it", "if(m.t==='result'){if(page==='history')ask();else{rows=null;asks=[]}}" in html)


def damaged_history():
    """Broken records in the middle of yesterday's file must not hide intact requests."""
    logs = OUT / "damaged"; logs.mkdir()
    at = time.time() - 300
    def pair(t, name):
        return [dict(kind="result", at=t, say=name, ms=2, status="done"),
                dict(kind="trace", at=t, goal=name, way="here")]
    bad_rows = [None, [], {}, dict(kind="hold", at="yesterday"), dict(kind="step", at=at, text=None, ok=True),
                dict(kind="result", at=at, say=True, ms="0", status="done"),
                dict(kind="trace", at=at, goal=None, way="here"), dict(kind="trace", at=float("inf"), goal="bad", way="here")]
    for i, row in enumerate(bad_rows):
        entries = [*pair(at - 1, "one"), row, *pair(at + 1, "two")]
        (logs / "calls.jsonl").write_text("".join(json.dumps(x) + "\n" for x in entries) + '{"kind":', "utf-8")
        try:
            got = [(x["goal"], x["say"], x["steps"]) for x in app.Server.history(Fake(logs=logs))]
        except Exception as e:
            got = repr(e)
        check(f"intact neighbors of damaged row {i}", got == [("two", "two", []), ("one", "one", [])], got)
    lines = [dict(kind="hold", at=at, what="Press Test"), dict(kind="answer", at=at, yes="false"), *pair(at, "three")]
    (logs / "calls.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines), "utf-8")
    check("a malformed answer is never a yes", receipts.page(logs)[0]["yes"] is None)
    stale = logs / "z.jsonl"
    stale.write_text("\n".join(json.dumps(x) for x in pair(at, "old")), "utf-8")
    import os
    os.utime(stale, (at - 10 * 86400,) * 2)
    check("a stale file sorted first does not hide another call",
          [x["goal"] for x in app.Server.history(Fake(logs=logs))] == ["three"])


def guest_task():
    """A live approval shows the requested text. Only a yes can put it into History."""
    s = Asker()
    s.worker = threading.current_thread()
    s.outside.now = Fake(verb="task", who="Practice")
    s.terppilot.guest = s.outside
    before = lambda: "".join(p.read_text("utf-8") for p in LOGS.glob("*.jsonl"))
    for answer, how, mark in ((False, "click", "Juniper"), (False, "stop", "Maple"), (True, "click", "Orchid")):
        def respond(question, p):
            check("the guest card is complete", mark in p["card"]["what"] and mark in p["card"]["item"])
            check("nothing unapproved in the log", mark not in before())
            s.answer(answer, how, p)
        s.put_aloud = respond
        got = s.approve("Send " + mark, mark + " details", "Practice")
        receipt = page()[0]
        check("guest decision and caller remain visible", got is answer and receipt["yes"] is answer and "Practice" in flat(receipt), receipt)
        check("guest content is recorded only with a yes", (mark in before()) is answer and (mark in flat(receipt)) is answer, receipt)


kept(); private(); said(); mixed_up(); damaged_history(); guest_task()
shutil.rmtree(OUT, ignore_errors=True)
print(f"{good} good, {bad} bad"); sys.exit(bool(bad))
