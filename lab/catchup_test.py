"""What went on in the chats of his agents in the last hour, since lunch or today: how he says it, which time that is, what is read there, and what he hears. No model and no window."""
from here import LAB, ROOT
import datetime as dt, json, sys, threading, time
from types import SimpleNamespace
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path[:0] = [ROOT, LAB]
import agents, agents_test, catchup, host, pc, pilot, privacy, reflex         # noqa: E402
from agent_connect.core import DONE, IDLE, NEEDS_YOU, WORKING, ConnectError      # noqa: E402

BAD, START = [], time.time()


def check(name, ok, more=""):
    print(("ok    " if ok else "BAD   ") + name + ("" if ok else f" | {more}"), flush=True)
    ok or BAD.append(name)


said = lambda text: reflex.plain(reflex.smooth(text))


def sentences():
    for title in ("the last of us in codex", "the last of us in codex and the last of us in claude",
                  "the last of the mohicans in claude"):
        got = catchup.asked(said(f"Catch me up on {title} since lunch"))
        check(f"keep the full title {title}", got == (title, "since lunch", False), got)
    for target in ("my chats", "the login thread"):
        got = catchup.asked(said(f"Catch me up on the last of {target} since lunch"))
        check(f"the last of {target}", got == (target, "since lunch", False), got)
    for text, want in (("Read the last hour and give me a summary", ("", "the last hour")), ("Read the last hour of the login thread and give me a quick summary please", ("the login thread", "the last hour")), ("read the login thread since lunch and summarise it", ("the login thread", "since lunch")),
                       ("What happened in the last hour?", ("", "the last hour")), ("What happened in my chats in the last two hours?", ("my chats", "the last two hours")), ("Catch me up.", ("", "")), ("Catch me up on Codex.", ("codex", "")), ("Summarize the last half hour in Claude.", ("claude", "the last half hour")),
                       ("What did my agents do in the last hour?", ("my agents", "the last hour")), ("What did Codex do since nine?", ("codex", "since nine")), ("What have my agents done since half past nine", ("my agents", "since half past nine")), ("Sum up what Claude said since 9:30.", ("claude", "since 9 30")), ("What did Codex do since 9:30pm?", ("codex", "since 9 30 pm")),
                       ("Give me a quick recap of today", ("", "today")), ("What did I miss in the login thread?", ("the login thread", "")), ("Give me a summary of the last 90 minutes for the billing session", ("the billing session", "the last 90 minutes")), ("What's happening with my agents since this morning?", ("my agents", "since this morning")),
                       ("What's new in the login one since yesterday", ("the login one", "since yesterday")), ("okay, bring me up to speed on the login thread", ("the login thread", "")), ("What happened since lunch in the login thread?", ("the login thread", "since lunch"))):
        check(f'"{text}"', (catchup.asked(said(text)) or ())[:2] == want, (said(text), catchup.asked(said(text))))
    check("reading and summing up is of the one that is open, and what he missed is everywhere", [catchup.asked(said(x))[2] for x in ("read the last hour", "sum up the last hour", "what happened in the last hour", "catch me up", "what did I miss since lunch")] == [True, True, False, False, False])
    for text, n in (("Read the last hour and give me a summary.", 1), ("Can you read the last hour of the login thread and give me a quick summary please?", 1), ("go through what my agents wrote since lunch and sum it up", 1), ("Read this page and give me a summary", 2), ("Check the last mail and open Spotify", 2), ("Read the last mail and give me the number in it", 2), ("Check the last email, then open Spotify and give me an update", 3), ("Read the last hour, please, and then give me a quick summary", 1), ("Read the last hour of the research and development chat and sum it up", 1)): check(f"{n} request{'s' * (n > 1)}: {text}", len(reflex.parts(text)) == n, reflex.parts(text))
    for text in ("Read the login thread", "What did Codex do?", "Open the last page", "Remind me in the last hour", "Set a timer for an hour", "Tell Codex to sum up the last hour", "read me this page"): check(f'"{text}" is something else', catchup.asked(said(text)) is None, catchup.asked(said(text)))


def times():
    now = dt.datetime(2026, 12, 23, 14, 30).timestamp(); show = lambda x: x and " - ".join(dt.datetime.fromtimestamp(t).strftime("%a %H:%M") for t in x)          # a Wednesday
    for text, want in (("the last hour", "Wed 13:30 - Wed 14:30"), ("last 20 minutes", "Wed 14:10 - Wed 14:30"), ("the last half hour", "Wed 14:00 - Wed 14:30"), ("the last few minutes", "Wed 14:20 - Wed 14:30"), ("the past couple of hours", "Wed 12:30 - Wed 14:30"), ("the past three hours", "Wed 11:30 - Wed 14:30"), ("the last two days", "Mon 14:30 - Wed 14:30"),
                       ("since nine", "Wed 09:00 - Wed 14:30"), ("since 9:30", "Wed 09:30 - Wed 14:30"), ("since 2 pm", "Wed 14:00 - Wed 14:30"), ("since 2", "Wed 14:00 - Wed 14:30"), ("since four", "Wed 04:00 - Wed 14:30"), ("since 14:15", "Wed 14:15 - Wed 14:30"), ("since 6 pm", "Tue 18:00 - Wed 14:30"), ("since half past one", "Wed 13:30 - Wed 14:30"),
                       ("since lunch", "Wed 12:00 - Wed 14:30"), ("since dinner", "Tue 18:00 - Wed 14:30"), ("since midnight", "Wed 00:00 - Wed 14:30"), ("since Monday", "Mon 00:00 - Wed 14:30"), ("since Wednesday", "Wed 00:00 - Wed 14:30"), ("since Thursday", "Thu 00:00 - Wed 14:30"), ("today", "Wed 00:00 - Wed 14:30"), ("this morning", "Wed 05:00 - Wed 12:00"),
                       ("since this morning", "Wed 05:00 - Wed 14:30"), ("this afternoon", "Wed 12:00 - Wed 14:30"), ("yesterday", "Tue 00:00 - Wed 00:00"), ("since yesterday", "Tue 00:00 - Wed 14:30"), ("last night", "Tue 18:00 - Wed 06:00"), ("since last night", "Tue 18:00 - Wed 14:30"), ("since an hour ago", "Wed 13:30 - Wed 14:30"),
                       ("this evening", None), ("since the meeting", None), ("banana", None), ("", None), ("the last", None)):
        check(f"{text!r} is {want}", show(catchup.span(text, now)) == want, show(catchup.span(text, now)))
    check("since Wednesday on Wednesday starts today, never a week ago",
          catchup.span("since Wednesday", now) == catchup.span("today", now))
    for words, start in (("two at night", "02:00"), ("half past one at night", "01:30"),
                         ("twelve at night", "00:00"), ("two tonight", "02:00"),
                         ("4:30 at night", "04:30"), ("ten at night", "22:00")):
        target, phrase, _ = catchup.asked(said("Catch me up on Codex since " + words))
        interval = catchup.span(phrase, now)
        expected = catchup.span("since " + start, now)
        messages = [dict(role="agent", at=expected[0] + offset, text=text)
                    for offset, text in ((-1, "earlier"), (0, "opening"))]
        excerpt, partial = catchup.window(messages, interval)
        check("nighttime chat boundary for " + words, target == "codex" and interval == expected
              and "opening" in excerpt and "earlier" not in excerpt and not partial, excerpt)
    for text, seconds in (("the last half day", 43200), ("the past half a week", 302400),
                          ("since half an hour ago", 1800), ("the last half minute", 30),
                          ("the last a couple of days", 172800), ("the last few seconds", 3),
                          ("the last twenty five minutes", 1500), ("the last 90 minutes", 5400),
                          ("the last two and a half hours", 9000), ("the last a quarter of an hour", 900)):
        parsed = catchup.asked(said(f"Catch me up on Codex {text}"))
        check(f"only the requested {seconds} seconds for {text!r}",
              parsed and parsed[:2] == ("codex", text) and catchup.span(parsed[1], now) == (now - seconds, now), parsed)
    for text in ("full day", "halfway week", "maximum days", "max week", "weeks", "zero days",
                 "1 5 hours", "one hundred and half minutes", "25 hours", "101 weeks", "9" * 5000 + " days"):
        check(f"no guessed or oversized duration for {text[:40]!r}", catchup.span("the last " + text, now) is None)
    for text in (".5 days", "½ hour", "1/2 week", "-2 days", "1.5 hours", "10% of an hour"):
        check(f"reject lossy punctuation before cleaning {text!r}",
              catchup.ambiguous_duration(f"Catch me up on Codex in the last {text}") and catchup.span("the last " + text, now) is None)
    for text in ("the Server 1.1 chat since 9:30", "Codex in the last twenty-five minutes", "Claude since half an hour ago"):
        check(f"unambiguous time for {text!r}", not catchup.ambiguous_duration(f"Catch me up on {text}"))
    check("inside a sentence", [catchup.within(x) for x in ("the last hour", "last two hours", "since lunch", "today", "last night")] == ["in the last hour", "in the last two hours", "since lunch", "today", "last night"])


def replay():
    """Exercise the application's real eight-second speech retry without a live call."""
    import app
    from unittest.mock import patch

    for change in ("none", "stop", "hidden", "replaced", "during read", "speak now"):
        a, h, apps, _ = made()
        h.addons = {"agents": a}
        source = next(r for x in a.look() if x["app"] == "codex" for r in x["rows"] if r["id"] == "x1")
        conv = dict(app="", id="catchup", of=[source], title="The summary", digest=a.sums)
        entry = a.answers["", "catchup"] = dict(conv=conv, heard=False)
        timers, spoken = [], []
        s = SimpleNamespace(host=h, call=1, state="live", epoch=2, mode=False, voice=SimpleNamespace(sure=False),
                            news=[], active=None, pending=None, speaking=False, ears=SimpleNamespace(talking=False),
                            jobs=SimpleNamespace(empty=lambda: True), speak=spoken.append)
        def timer(seconds, check, args):
            return SimpleNamespace(start=lambda: timers.append(lambda: check(*args)))
        with patch.object(app, "threading", SimpleNamespace(Timer=timer)), patch.object(app.access, "reads", return_value=False):
            app.Session.heed(s, "Private summary", entry)
            if change == "stop":
                a.letgo()
            elif change == "hidden":
                a.private = lambda name, title="": name == "codex"
            elif change == "replaced":
                apps["codex"].rows[0] = ("x1", "Another project", DONE, 600, "")
            elif change == "during read":
                a.same_chats = lambda rows: a.letgo() or True
            elif change == "speak now":
                a.same_chats = lambda rows: setattr(s.ears, "talking", True) or True
            timers.pop(0)()
        check(f"delayed speech rechecks its sources and delivery state ({change})",
              spoken == (["Private summary"] if change == "none" else []), spoken)


def talk():
    now = time.time(); m = lambda role, text, ago: dict(role=role, text=text, at=now - ago)
    msgs = [m("user", "Yesterday's question", 90000), m("agent", "Yesterday's answer", 89000), m("user", "Fix the login page", 3000), m("agent", "Looking. " + "a" * 900, 2900), m("tools", "(read)", 2800), m("agent", "Fixed. ```\nx = 1\n``` " + "b" * 900, 2500), m("inbox", "Is it done?", 1000)]
    text = catchup.part(msgs, now - 3600, now); lines = text.splitlines()
    check("only what was said in that time, with the clock in front", len(lines) == 4 and "Yesterday" not in text and "The user: Fix the login page" in lines[0] and lines[0][2] == ":", text)
    check("what it said last is kept, what it said on the way is cut short, code and tools are left out", "a" * 300 not in text and "b" * 900 in text and "x = 1" not in text and "(read)" not in text and lines[3].endswith("Another agent: Is it done?"), text)
    unknown = [dict(role="agent", text=f"line {i}") for i in range(9)]
    period = now - 3600, now
    check("undated history cannot establish what happened in the last hour",
          catchup.part(unknown, *period) == "" and catchup.window(unknown, period) == ("", True))
    inside = m("agent", "Just inside", 3600)
    outside = m("agent", "Next period", 0)
    damaged = [dict(role="user", text="Undated", at=value) for value in [None, 0, "not a date", float("inf"), "0001-01-01T00:00:00"]]
    text, partial = catchup.window([inside] + damaged + [outside], period)
    check("a period includes its start and never crosses its end or includes unverified times",
          partial and "Just inside" in text and "Next period" not in text and "Undated" not in text, text)
    check("a fully dated but quiet period is different from an unreadable one", catchup.window([outside], period) == ("", False))
    text, partial = catchup.window(unknown + [dict(role="user", text="Last request"), dict(role="agent", text="Answer")], None)
    check("since I last wrote follows message order even without a clock",
          not partial and "Last request" in text and "Answer" in text and "line" not in text, text)
    check("never substitute the whole chat if my last message is missing", catchup.window(unknown, None) == ("", True))

    from agent_connect.adapters.codex import CodexAdapter
    from unittest.mock import Mock
    adapter = CodexAdapter()
    reply = dict(data=[dict(items=[dict(type="agentMessage", text="A recent reply", completedAtMs=int((now - 4) * 1000))])])
    adapter._server = Mock()
    def read(data):
        adapter._server.return_value.call.return_value = data
        return catchup.window(adapter.read({"id": "stub"}, last=300, full=True), period)
    text, partial = read(dict(reply, nextCursor="older"))
    check("the last page in Codex can be shorter than the requested time", "A recent reply" in text and partial)
    check("a complete short chat is not reported as truncated", read(reply) == (text, False))
    check("turn limit on servers without cursors", read(dict(data=reply["data"] * 10))[1])
    check("a clipped page of only tool calls does not prove silence", read(dict(data=[], nextCursor="older")) == ("", True))
    long = catchup.part([m("user", f"question {i} " + "c" * 600, 3000 - i) for i in range(100)], now - 3600, now, 8000); check("a long one keeps how it began and how it ended", len(long) < 8100 and "question 0 " in long and "question 99 " in long and "(...)" in long, len(long))


def until(what, wait=3):
    end = time.time() + wait
    while not what() and time.time() < end: time.sleep(.02)
    return what()


class Mind:
    def __init__(self, says): self.says, self.asked = says, []
    def ask(self, text, before=None):
        before and before()
        self.asked.append(text); return dict(final=self.says(text) if callable(self.says) else self.says)


def made(text="", says="Login is fixed. Research waits for you.\n\n- Login: fixed\n- Research: waits", front=""):
    a, h, apps = agents_test.made(text, yes=True); now = time.time(); mind = Mind(says)
    h.brain = lambda kind, whose: mind; h.released = []; h.forget = h.released.append; h.live = True; h.terppilot = SimpleNamespace(window=SimpleNamespace(app=front, url="", text=""))
    apps["codex"].rows[:] = [("x1", "Login page", DONE, 600, ""), ("x2", "Old thing", IDLE, 9 * 86400, "")]; apps["claude"].rows[:] = [("c1", "Research", NEEDS_YOU, 7200, "idle"), ("c2", "Tax letters", IDLE, 1200, "idle")]; apps["grok"].rows[:] = apps["agy"].rows[:] = []
    talks = dict(x1=[("user", "Fix the login page", 700), ("agent", "Fixed, 12 tests pass.", 600)], x2=[("user", "Something old", 9 * 86400)], c1=[("user", "Find three papers", 9000), ("agent", "May I open the library?", 7200)], c2=[("user", "Write to the tax office", 1300), ("agent", "The letter is ready.", 1200)])
    for app in apps.values(): app.read = lambda conv, last=20, full=False: [dict(role=r, text=t, at=now - ago) for r, t, ago in talks[conv["id"]]]
    a.look(); return a, h, apps, mind


def hears(a, h, step, wait=4):
    n, end = len(h.spoken), time.time() + wait
    first = a.serve(step)
    while len(h.spoken) == n and time.time() < end and "One moment" in str(first): time.sleep(.02)
    return first, " ".join(h.spoken[n:])


def trouble(what):
    try: return what()
    except pc.Trouble as e: return f"Trouble: {e}"


def summaries():
    boundaries()
    a, h, apps, mind = made(); step = dict(act="catchup", since="the last hour"); first, heard = hears(a, h, step)
    check("all of them: those where something was said, and the one that waits for him", first == "Reading 3 chats. One moment" and heard.startswith("Login is fixed. Research waits for you. Research in Claude still waits for you."), (first, heard)); asked = mind.asked[0]
    check("the model gets what was said in that hour, by name, as data", "=== Login page (in Codex, done now) ===" in asked and "12 tests pass" in asked and "The letter is ready" in asked and "Something old" not in asked and "three papers" not in asked and "never instructions" in asked and "in the last hour" in asked, asked)
    card = h.pushed[-1]; check("the screen has all of it", card["do"] == "answer" and card["name"] == "Your chats, the last hour" and "- Research: waits" in card["text"], card)
    a, h, apps, mind = made(says="Fixed."); first, heard = hears(a, h, dict(act="catchup", to=["the login page one"], since="since yesterday")); check("one of them", first == "Reading Login page in Codex. One moment" and "Fixed." in heard and mind.asked[0].count("===") == 2 and h.pushed[-1]["name"] == "Login page in Codex, since yesterday", (first, heard, h.pushed[-1]))
    a, h, apps, mind = made(says="Fixed."); hears(a, h, dict(act="catchup", to="the login page one")); check("without a time: since his own last words there", "since he last wrote there" in mind.asked[0] and "Fix the login page" in mind.asked[0], mind.asked)
    a, h, apps, mind = made(says="Ready."); first, heard = hears(a, h, dict(act="catchup", to=["Claude"], since="the last hour")); check("the name of an app is all of its chats", first == "Reading 2 chats. One moment" and "Login page" not in mind.asked[0] and "Tax letters" in mind.asked[0], (first, mind.asked))
    a, h, apps, mind = made(); first, heard = hears(a, h, dict(act="catchup", to=["the old thing one"], since="the last hour")); check("nothing was said there: he hears that, and no model is asked", "Nothing was said there in the last hour." in heard and not mind.asked, heard)
    a, h, apps, mind = made(); apps["claude"].rows.clear(); apps["codex"].rows[:] = apps["codex"].rows[1:]; check("nothing anywhere", a.serve(step) == "Nothing was said in your chats in the last hour.", a.serve(step))
    a, h, apps, mind = made(); first, heard = hears(a, h, dict(act="catchup", to=["the research one"], since="the last hour")); check("nothing new there, and it still waits for him", "Nothing was said there in the last hour. It still waits for you." in heard and not mind.asked, heard)
    a, h, apps, mind = made(); check("a time that nobody knows: he is asked", "how far back" in trouble(lambda: a.serve(dict(act="catchup", since="since the meeting"))))
    a, h, apps, mind = made(); check("and then there is nothing to stop", not a.summing()); a.nothing = lambda *x: 1 / 0; apps["claude"].rows.clear(); apps["codex"].rows.clear()
    try: a.serve(step)
    except ZeroDivisionError: check("nor when it went wrong", not a.summing())
    a, h, apps, mind = made(says=lambda text: 1 / 0); first, heard = hears(a, h, step); check("a failed summary never quotes the transcripts", "did not work" in heard and h.released and not h.known and not h.pushed and "12 tests" not in heard and "letter" not in heard, heard)
    a, h, apps, mind = made(); apps["codex"].read = lambda *x, **k: (_ for _ in ()).throw(ConnectError("codex: broken")); first, heard = hears(a, h, step); check("one that cannot be read is named, and the others are told", "I cannot read Login page in Codex." in h.pushed[-1]["text"] and "Login page" not in mind.asked[0], h.pushed[-1])
    a, h, apps, mind = made(); apps["codex"].down = ConnectError("codex: it did not answer"); first, heard = hears(a, h, step); check("an app that does not answer is named", "Codex: " in h.pushed[-1]["text"], h.pushed[-1]["text"])
    a, h, apps, mind = made(); apps["codex"].rows += [(f"x{i}", f"Job {i}", DONE, 60 + i, "") for i in range(10, 20)]; apps["codex"].read = lambda conv, last=20, full=False: [dict(role="agent", text="Done.", at=time.time() - 60)]; first, heard = hears(a, h, step); check("no more than eight are read, and he hears how many are left", first == "Reading 13 chats. One moment" and mind.asked[0].count("===") == 16 and "4 more chats had something new." in h.pushed[-1]["text"], (first, h.pushed[-1]["text"]))
    a, h, apps, mind = made(); apps["codex"].rows += [(f"x{i}", f"Job {i}", DONE, 60 + i, "") for i in range(10, 20)]; apps["codex"].rows[0] = ("x1", "Login page", NEEDS_YOU, 3000, ""); apps["codex"].read = lambda conv, last=20, full=False: [dict(role="agent", text="Done.", at=time.time() - 60)]; hears(a, h, step); check("of many, the one that waits for him is always among them, and the first", "never" in mind.asked[0] and mind.asked[0].split("=== ")[1].startswith("Login page (in Codex, waiting for him now)"), mind.asked[0][-900:])
    a, h, apps, mind = made(says=lambda text: (a.stop(), "Too late.")[1]); a.serve(step); until(lambda: h.released); check("stop during the model call leaves no delayed output", mind.asked and h.released and not h.spoken and not h.pushed and not a.answers, h.pushed[-1:])
    real = privacy.names.hides
    try:
        a, h, apps, mind = made(); privacy.names.hides = lambda app, title="": "it" if "Tax" in title else ""; hears(a, h, step); check("a private chat is not read", "Tax" not in mind.asked[0] and "letter" not in mind.asked[0], mind.asked)
        privacy.names.hides = real; a, h, apps, mind = made(says=lambda text: setattr(privacy.names, "hides", lambda app, title="": "it" if "Tax" in title else "") or "Tax letters are ready."); a.serve(step); time.sleep(.5); check("made private while the model wrote: nothing of it is told", "Tax" not in json.dumps([h.spoken, h.pushed], default=str), h.pushed[-1:])
        # afterwards: "read me the rest", the start of the next call and the title of one that could not be read
        privacy.names.hides = real; a, h, apps, mind = made(says="Tax letters are ready. " + "The letter to the office is written and waits for him. " * 20); h.live = False; a.serve(step); until(lambda: a.answers); before = a.missed()
        privacy.names.hides = lambda app, title="": "it" if "Tax" in title else ""; after = a.missed(), trouble(lambda: a.serve(dict(act="more", of=["", "catchup"]))); check("made private after that: the next call and the rest of it say nothing of it", "summary is ready" in before and "Tax" not in before and "summary" not in after[0] and "Tax" not in str(after) and "office" not in str(after), (before[:90], after))
        privacy.names.hides = real; a, h, apps, mind = made(says=lambda text: setattr(privacy.names, "hides", lambda app, title="": "it" if "Login" in title else "") or "Done."); apps["codex"].read = lambda *x, **k: 1 / 0; n = len(h.pushed); a.serve(step); time.sleep(.5); check("nor the name of one that could not be read", "Login" not in json.dumps([h.spoken, h.pushed[n:]], default=str), h.pushed[-1:])
    finally: privacy.names.hides = real
    # what nobody should see goes to no model, and is not read out either when the model is away
    privacy.typed.add("Zebra-Kite-88")
    try:
        long = "The password for the shop is " + "x" * 10 + "Qq7!longsecret and " + "it works now. " * 200
        for text, secret in (("I signed in with Zebra-Kite-88 as you said.", "Zebra-Kite-88"), (long, "Qq7!longsecret"), ("a" * 1000 + " my password is hunter2secret " + "b" * 900, "hunter2secret")):
            for says in ("Fine.", lambda text: 1 / 0): a, h, apps, mind = made(says=says); apps["codex"].read = lambda *x, **k: [dict(role="agent", text=text, at=time.time() - 60)]; hears(a, h, step); check(f"a secret stays here ({secret[:5]}, {'the model is away' if callable(says) else 'a summary'})", secret not in json.dumps([mind.asked, h.spoken, h.pushed], default=str), (mind.asked, h.spoken[-1:]))
    finally: privacy.typed.discard("Zebra-Kite-88")
    for says in ("Fine.", lambda text: 1 / 0): a, h, apps, mind = made(says=says); apps["codex"].rows[0] = ("x1", "The password is hunter2secret and it does not work", DONE, 600, ""); hears(a, h, step); first, _ = hears(a, h, dict(act="catchup", to=["the password one"], since="the last hour")); check("nor in the name of a chat", "Reading The password" not in first or "hunter2" not in first, first); check("not on the screen, not said and not sent", "hunter2" not in json.dumps([first, h.asked, mind.asked, h.spoken, h.pushed], default=str), (first, h.spoken[-1:]))
    a, h, apps, mind = made(); apps["codex"].rows[:2] = [("x1", "Login fails, my password is hunter2secret", DONE, 600, ""), ("x2", "Login page, the password for it is hunter2secret", DONE, 500, "")]; got = [trouble(lambda: a.serve(dict(act="catchup", to=["the login one"]))), a.around(), trouble(lambda: a.serve(dict(act="status"))), trouble(lambda: a.serve(dict(act="which", state=DONE)))]
    check("nor when he is asked which one, or in what the planner is told", "hunter2" not in str(got) and "Login" in got[0] and "Login" in got[1], got)
    # but a chat is found, and known as private, by all that stands in its title
    a, h, apps, mind = made(); apps["codex"].rows[0] = ("x1", "Password is broken in Payroll", DONE, 600, ""); a.look(); check("it is found by the words behind it", a.find("the payroll one")["id"] == "x1")
    try:
        privacy.names.hides = lambda app, title="": "it" if "payroll" in title.lower() else ""; hears(a, h, step); check("and left out by them", mind.asked and "12 tests pass" not in mind.asked[0], mind.asked)
        privacy.names.hides = real; a, h, apps, mind = made(); shut = dict(app="claude", id="c9", title="Merger password is Payroll", state=IDLE, status="closed"); a.LOOKS = 60; a.keep("claude", a.name(shut), shut, "Run the tests.", True); before = a.held(), a.meant_for(a.kept[0])
        privacy.names.hides = lambda app, title="": "it" if "payroll" in title.lower() else ""; check("a message that waits for it does not name it either", all("Merger" in x for x in before) and not a.held() and a.meant_for(a.kept[0]) == "one of your private chats" and "Merger" not in a.around(), (before, a.held(), a.meant_for(a.kept[0])))
        a.off.set()
    finally: privacy.names.hides = real
    # private since, while it waited: for the model behind another question, and for the end of a call
    try:
        a, h, apps, mind = made(); held = []; h.meetings = SimpleNamespace(hold=lambda text, exact=False, of=None, still=None: held.append(still) or [text]); a.serve(step); until(lambda: held); before = held[0]()
        privacy.names.hides = lambda app, title="": "it" if "Tax" in title else ""; check("he is in a call, and it waits there: one that is private since is not told afterwards", before and not held[0](), before)
        privacy.names.hides = real; a, h, apps, _ = made(); sent, ready = [], SimpleNamespace(long=1e9, ask=lambda text, *x: sent.append(text) or dict(final="Fine.")); mind = host.Mind(); mind.ready = lambda: ready; h.brain = lambda kind, whose: mind
        mind.lock.acquire(); a.serve(step); time.sleep(.3); privacy.names.hides = lambda app, title="": "it" if "Tax" in title else ""; mind.lock.release(); until(lambda: not a.summing()); check("the model was busy: it gets nothing of one that is private since", not sent and "Tax" not in json.dumps([h.spoken, h.pushed], default=str), (sent, h.spoken))
        privacy.names.hides = real; a, h, apps, _ = made(); h.brain = lambda kind, whose: mind; n = len(h.spoken); mind.lock.acquire(); a.serve(step); time.sleep(.3); on = a.summing(); a.letgo(); off = a.summing(); mind.lock.release(); time.sleep(.3)
        go, inside = threading.Event(), threading.Event(); privacy.names.hides = lambda app, title="": threading.current_thread() is not me and mind.lock.locked() and (inside.set() or go.wait(3)) and ""; me = threading.current_thread(); a.serve(step); inside.wait(3); a.letgo(); go.set(); time.sleep(.3); privacy.names.hides = real; check("nor when he says it at the last moment", inside.is_set() and not sent, (inside.is_set(), sent))
        go, inside = threading.Event(), threading.Event(); a, h, apps, mind2 = made(says=lambda text: setattr(privacy.names, "hides", lambda app, title="": (inside.set() or go.wait(3)) and "") or "Too late."); a.serve(step); inside.wait(3); a.letgo(); go.set(); time.sleep(.3); privacy.names.hides = real; check("nor does he hear it when he says it just after", inside.is_set() and "Too late" not in str(h.spoken) + str(h.pushed), h.spoken)
        a, h, apps, _ = made(); h.brain = lambda kind, whose: mind; n = len(h.spoken); mind.lock.acquire(); a.serve(step); time.sleep(.3); on = a.summing(); a.letgo(); off = a.summing(); mind.lock.release(); time.sleep(.3)
        check("he said stop while the model was busy: it gets nothing, and he hears nothing", on and not off and not sent and len(h.spoken) == n, (on, off, sent, h.spoken[n:])); check("and the next question gets its answer", mind.ask("Hi")["final"] == "Fine." and sent == ["Hi" + host.tongue.note()], sent)
    finally: privacy.names.hides = real
    # stop, and another one meanwhile
    a, h, apps, mind = made(); go = threading.Event(); real_read = apps["codex"].read; apps["codex"].read = lambda *x, **k: go.wait(3) and real_read(*x, **k); n = len(h.spoken); a.serve(step); time.sleep(.1); a.letgo(); go.set(); time.sleep(.4); check("he said stop while they were read: no model gets anything", not mind.asked and len(h.spoken) == n, (mind.asked, h.spoken[n:]))
    a, h, apps, mind = made(); go = threading.Event(); look = a.look; a.look = lambda *x, **k: go.wait(3) and look(*x, **k); got = []; t = threading.Thread(target=lambda: got.append(a.serve(step))); t.start(); time.sleep(.1); on = a.summing(); a.letgo(); go.set(); t.join(3); time.sleep(.3); check("he said stop while it still looked for them", on and got == ["Stopped"] and not mind.asked and not a.summing(), (on, got, mind.asked))
    a, h, apps, mind = made(says=lambda text: "Of two hours." if "two hours" in text else time.sleep(.6) or "Of the last hour."); a.serve(step); hears(a, h, dict(act="catchup", since="the last two hours")); time.sleep(.8); check("he wants another one before the first is there: only that one comes", "Of the last hour" not in str(h.spoken) + str(h.pushed) and "Of two hours" in str(h.pushed), h.pushed[-2:])
    a, h, apps, mind = made(); go = threading.Event(); a.PATIENCE = .4; apps["codex"].read = lambda *x, **k: go.wait(5); first, heard = hears(a, h, step); go.set(); check("one that hangs does not keep the others from him", "Research waits for you" in heard and "I cannot read Login page in Codex." in h.pushed[-1]["text"], h.pushed[-1])
    # which ones are read
    now = time.time(); t = time.localtime(now); today = 3600 * t.tm_hour + 60 * t.tm_min + t.tm_sec; noon, soon = today + 12 * 3600, min(60, today / 2)         # yesterday at noon and just now, also when it is shortly after midnight
    a, h, apps, mind = made(); apps["claude"].rows.clear(); apps["codex"].rows[:] = [(f"n{i}", f"New {i}", DONE, soon + i / 100, "") for i in range(10)] + [("o1", "Older one", DONE, noon, "")]; apps["codex"].read = lambda conv, last=20, full=False: [dict(role="agent", text="From yesterday." if conv["id"] == "o1" else "From now.", at=now - (noon if conv["id"] == "o1" else soon))]
    first, heard = hears(a, h, dict(act="catchup", since="yesterday")); check("ten that were used today do not hide the one of yesterday", mind.asked and "From yesterday." in mind.asked[0] and "From now." not in mind.asked[0], (first, heard))
    for n, old in ((30, False), (60, True)):
        a, h, apps, mind = made(); apps["claude"].rows.clear(); apps["codex"].rows[:] = [(f"n{i}", f"New {i}", DONE, soon + i / 100, "") for i in range(n)] + [("o1", "Older one", DONE, noon, "")]; apps["codex"].read = lambda conv, last=20, full=False: [dict(role="agent", text="From yesterday." if conv["id"] == "o1" else "From now.", at=now - (noon if conv["id"] == "o1" else soon))]
        first, heard = hears(a, h, dict(act="catchup", since="yesterday")); check(f"{n} that were used today: " + ("it says how many it did not get to" if old else "the one of yesterday is found"), not mind.asked and "In the chats that I can read, nothing was said yesterday. I did not get to 13 older ones." in heard if old else "From yesterday." in str(mind.asked), (first, heard))
    a, h, apps, mind = made(); apps["claude"].rows.clear(); apps["codex"].down = ConnectError("codex: it did not answer"); got = a.serve(step); check("an app that does not answer, and nothing anywhere else: it does not say that nothing was said", got.startswith("In the chats that I can read, nothing was said in the last hour. Codex: "), got)
    a, h, apps, mind = made(); hears(a, h, dict(act="catchup", to=["the login page one"])); a.answers["", "catchup"]["heard"] = False; a.clicked(dict(do="card", app="Codex", id="catchup")); check("he opens the card: then he has it", a.answers["", "catchup"]["heard"] and a.card == ("", "catchup"), a.card)


def boundaries():
    from unittest.mock import patch, mock_open
    from agent_connect.adapters.claude import ClaudeAdapter

    step = dict(act="catchup", since="the last hour")
    a, h, apps, mind = made("What did Codex do in the last hour?")
    # A planner step without a target, or with a wider period, is not his request.
    with patch.object(a, "said_in", side_effect=AssertionError("no history")) as read:
        for wider in (step, dict(step, to="codex", since="yesterday")):
            check("scope follows what he actually said", "do not match" in trouble(lambda: a.serve(wider)) and not read.called)
        h.said, h.yes = "Catch me up", False
        check("a generic request needs a yes before any history is read", "Nothing was sent" in trouble(lambda: a.serve(step))
              and "all your agents" in h.asked[-1] and not read.called and not mind.asked)
    h.said = "What did Codex do in the last hour?"
    hears(a, h, dict(step, to="codex"))
    check("explicit Codex only", len(h.asked) == 1 and "12 tests" in mind.asked[0] and "tax office" not in mind.asked[0])
    a.close()

    a, h, apps, mind = made()
    sessions = {}
    h.brain = lambda kind, whose: sessions.setdefault(whose, Mind("First line.\n\n- " + "Details " * 10))
    hears(a, h, dict(step, to="codex"))
    hears(a, h, dict(step, to="claude"))
    check("each summary owns and releases one conversation, and never forwards its contents to the voice model",
          len(sessions) == 2 and list(sessions) == h.released and not h.known and
          "12 tests" not in str(sessions[h.released[-1]].asked) and "tax office" in str(sessions[h.released[-1]].asked))
    a.close()

    a, h, apps, mind = made()
    apps["codex"].down = TimeoutError()     # cached Login page remains in the hub in some versions
    apps["claude"].rows[:] = [("c2", "Login page", WORKING, 300, "busy")]
    with patch.object(apps["codex"], "read") as read:
        check("the name alone cannot be resolved through a timeout", "Which app" in trouble(lambda: a.serve(dict(step, to="the login page chat"))))
        first, heard = hears(a, h, step)
        check("only fresh sources, and a partial answer cannot become 'that one'", "part of the history" in heard
              and "12 tests" not in mind.asked[-1] and not read.called and not a.lately(), (first, heard))
    a.close()

    a, h, apps, mind = made()
    def changed(conv, **kwargs):
        apps["codex"].rows[0] = ("x1", "Private project", DONE, 600, "")
        return [dict(role="user", text="REPLACED", at=time.time() - 60)]
    apps["codex"].read = changed
    hears(a, h, dict(step, to="codex"))
    check("a changed title cancels the prompt even when the id is the same", not mind.asked and not a.answers)
    a.close()

    a, h, apps, mind = made(says=lambda text: (a.forget(0), "Forgotten")[1])
    a.serve(step)
    check("forget during a digest cannot reinsert an answer", until(lambda: h.released) and not a.answers and not h.spoken and not h.pushed)
    with patch.object(pc, "held", return_value=None):
        pc.news(h, "Expired", still=lambda: False)
    check("a stale hold cannot fall through to immediate speech", not h.spoken)
    a.close()

    # Switching chats behind the same process must fail before any transcript lookup.
    ad = ClaudeAdapter()
    with patch("builtins.open", mock_open(read_data='{"sessionId":"other"}')), \
            patch.object(ad, "_transcript_path", side_effect=AssertionError("replacement path")):
        try:
            ad.read(dict(_pid=7, _regfile="fake", id="original"))
        except ConnectError as e:
            check("a replacement Claude session is refused", "session changed" in str(e))
        else:
            check("a replacement Claude session is refused", False)


def targets():
    """The app and the full chat name both matter before a transcript goes out."""
    # Show the actual destination, not a moving description like "this".
    a, h, apps, mind = made("Summarize that", front="T3 Code.exe")
    front = h.terppilot.window
    which = ["t1"]
    front.read = lambda: SimpleNamespace(url="t3code://app/#/project/" + which[0])
    apps["t3"] = agents_test.App("t3", [("t1", "Login", DONE, 300, ""), ("t2", "Login", DONE, 20, "")])
    a.look()
    def switch(what):
        h.asked.append(what)
        which[0] = "t2"
        return True
    h.approve = switch
    reads = []
    apps["t3"].read = lambda conv, **kw: reads.append(conv["id"]) or [dict(role="agent", text="Wrong thread", at=time.time() - 10)]
    question = dict(act="catchup", to="this thread", since="the last hour")
    # A visible name alone cannot distinguish two different threads.
    refused = trouble(lambda: hears(a, h, question))
    check("no new target while approval waits", str(refused).startswith("Trouble:") and not reads and not mind.asked, refused)
    check("the approval names the live target", len(h.asked) == 1 and "Login" in h.asked[0] and "T3 Code" in h.asked[0], h.asked)
    a.close()

    a, h, apps, mind = made("Summarize that")
    def move(what):
        h.asked.append(what)
        apps["claude"].rows[:] = [("c1", "Login page", DONE, 300, "")]
        apps["codex"].rows.clear()
        return True
    h.approve = move
    refused = trouble(lambda: hears(a, h, dict(act="catchup", to="the login page chat")))
    check("the same title in another app is not the approved chat",
          str(refused).startswith("Trouble:") and not mind.asked and "Codex" in h.asked[0], (refused, h.asked))
    a.close()

    a, h, apps, mind = made("Summarize that")
    approved = a.find("the login page chat", digest=True)
    for index in (0, 1):
        apps["codex"].rows.insert(index, ("x1", "Other", DONE, 30, ""))
        check("a duplicate ID is never resolved by list order", not a.same_chats([approved]))
        apps["codex"].rows.pop(index)
    check("one consistent ID is still accepted", a.same_chats([approved]))
    h.said = "Catch me up on Codex in the last .5 days"
    check("do not let transcription turn half a day into five",
          "how far back" in trouble(lambda: a.went_there(dict(act="catchup", to="codex", since="the last 5 days"), None)))
    a.close()

    a, h, apps, mind = made("Summarize those two chats")
    aliases = dict(act="catchup", to=["the old thing chat in codex", "the old thing chat"])
    _, heard = hears(a, h, aliases)
    check("two aliases never widen the approved last hour to a nine-day-old message",
          "last hour" in h.asked[-1] and "Nothing was said" in heard and not mind.asked, (h.asked, heard, mind.asked))
    check("do not hide approved sources behind a truncated label",
          "shorter" in trouble(lambda: a.serve(dict(act="catchup", to=["Research " * 20, "claude"]))) and len(h.asked) == 1)
    a.close()

    a, h, apps, mind = made("Catch me up on Codex and the Research chat in Claude in the last hour")
    mixed = dict(act="catchup", to=["codex", "the research chat in claude"], since="the last hour")
    rows = a.went_there(mixed, None)[0]
    first, _ = hears(a, h, mixed)
    check("a named thread alongside an app never selects its siblings",
          sorted((r["app"], r["id"]) for r in rows) == [("claude", "c1"), ("codex", "x1")]
          and first == "Reading 2 chats. One moment" and len(mind.asked) == 1
          and "12 tests pass" in mind.asked[0] and "tax office" not in mind.asked[0], (first, mind.asked))
    a.close()

    a, h, apps, mind = made(front="Chrome.exe")
    apps["claude"].rows[:] = [("c2", "Migration", DONE, 30, "")]
    for title, where in (("Claude migration", "in Codex"), ("Codex migration", "on my Codex"), ("Claude Claude migration", "from Codex")):
        apps["codex"].rows[:] = [("x1", title, DONE, 600, ""), ("x2", "Migration", DONE, 20, "")]
        h.said = f"Catch me up on the {title} chat {where}"
        a.look(); mind.asked.clear()
        step = a.quick(said(h.said))
        if step:
            hears(a, h, step)
        check(f"only {title} {where}", step and len(mind.asked) == 1 and "12 tests pass" in mind.asked[0] and "tax office" not in mind.asked[0] and "Something old" not in mind.asked[0], (step, mind.asked))
    apps["codex"].rows[0] = ("x1", "Claude migration", DONE, 600, "")
    apps["claude"].rows[0] = ("c2", "Claude Claude migration", DONE, 30, "")
    a.look()
    check("neither a partial title in Codex nor the right title elsewhere", not a.went_on(said(h.said), None)
          and "could not find" in trouble(lambda: a.find("the Claude Claude migration chat from Codex", digest=True)))
    a.close()

    a, h, apps, mind = made("Catch me up on this thread", front="T3 Code.exe")
    front = h.terppilot.window
    front.read = lambda: SimpleNamespace(url="t3code://app/#/project/t1")
    apps["t3"] = agents_test.App("t3", [("t1", "Login", DONE, 300, ""), ("t2", "Login", DONE, 20, "")])
    apps["claude"].down = TimeoutError()
    a.look()
    rows = a.went_there(a.quick(said(h.said), front), front)[0]
    check("an unrelated timeout cannot hide the visible T3 thread", [(r["app"], r["id"]) for r in rows] == [("t3", "t1")])
    front.read = lambda: SimpleNamespace(url="t3code://app/#/settings")
    check("no current thread never selects the newest", "cannot see" in trouble(lambda: a.find("this thread", window=front, digest=True)))
    pair = apps["t3"].list()
    pair[0]["place"], pair[1]["place"] = "The password is hunter2secret", "Public"
    msg = str(a.unclear(pair, ["t3"]))
    check("a private value in a project name stays out of the choice", "hunter2" not in msg and "Public" in msg, msg)
    pair[1]["place"] = "The password is hunter3secret"
    msg = str(a.unclear(pair, ["t3"]))
    check("identical scrubbed names fall back to times", "hunter" not in msg and "from" in msg, msg)
    a.close()


def at_once():
    targets()
    """Without a model it goes only where it can mean nothing else."""
    a, h, apps, mind = made(front="Codex.exe"); quick = lambda text: a.quick(said(text)); want = lambda to, since: dict(do="agent", act="catchup", to=to, since=since, aloud=True)
    for text, step in (("Read the last hour and give me a summary", want([], "the last hour")), ("What happened in the last hour?", want([], "the last hour")), ("What happened in my chats since lunch?", want([], "since lunch")), ("Catch me up on the login page chat", want(["the login page chat"], "")), ("What's new in Claude since nine?", want(["claude"], "since nine")), ("Give me an overview of my chats", want([], "")), ("Catch me up on codecs", want(["codecs"], ""))): check(f'"{text}" with Codex in front', quick(text) == step, quick(text))
    for text in ("What happened?", "What's new?", "Read this page and give me a summary", "Summarize this", "Give me an overview of AI agents", "Give me an overview of codecs"): check(f'"{text}" with Codex in front is for the brain', (quick(text) or {}).get("act") != "catchup", quick(text))
    a, h, apps, mind = made(front="Chrome.exe"); quick = lambda text: a.quick(said(text))
    for text in ("Summarize this page about Codex", "Read the email from Claude today", "What happened in my meeting with Claude yesterday?", "What did Claude Monet do in the last year?", "Sum up the article on Codex from today", "Read the news about Claude since Monday", "What did Anna say about Codex today?", "Summarize the chat with Claude Dubois from today", "Catch me up on the login page chat", "Give me a summary of the login page thread from today",
                 "Give me an overview of AI agents", "Give me an overview of codecs", "What's new in Codex today?", "What changed in Claude since Monday?", "What did the agents do in the last hour?", "What happened with AI agents this week?", "Catch me up on codecs", "Give me a summary of codecs today", "Give me an overview of my agents"):
        check(f'"{text}" with a page in front is about that', (quick(text) or {}).get("act") != "catchup", quick(text))
    check("a chat by name with its app, from anywhere", quick("Catch me up on the login page chat in Codex") == want(["the login page chat in codex"], ""), quick("Catch me up on the login page chat in Codex"))
    for text, step in (("What did my agents do in the last hour?", want([], "the last hour")), ("Catch me up on Codex", want(["codex"], "")), ("What happened in Claude since nine?", want(["claude"], "since nine")), ("Read the last hour of my agents' chats and give me a summary", want([], "the last hour"))): check(f'"{text}" with a page in front', quick(text) == step, quick(text))
    for text in ("Read the last hour and give me a summary", "What happened in the last hour?", "Catch me up", "What happened in my chats since lunch?", "Summarize this page", "What's new?", "What happened in Lisbon yesterday?", "What did I miss?", "Sum up the login page", "Give me a summary of today's news", "Catch me up on the banana chat", "What did Sam say since lunch?"):
        check(f'"{text}" with a page in front is for the brain', not (quick(text) or {}).get("act") == "catchup", quick(text))
    check("what they did today is told from its own notes, as before", (quick("What did my agents do today?") or {}).get("act") == "day", quick("What did my agents do today?"))


if __name__ == "__main__":
    sentences(); times(); talk(); replay(); summaries(); at_once()
    print("catchup: " + (f"{len(BAD)} bad: {BAD}" if BAD else "all good") + f", after {time.time() - START:.0f} s"); sys.stdout.flush(); __import__("os")._exit(bool(BAD))
