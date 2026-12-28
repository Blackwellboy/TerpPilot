"""What it notices and offers: which requests count, when an offer is made, what a click or his words make of it, and how it is forgotten. No window, no model.
    python lab/notices_test.py [months]         months: more made-up months than the 40 of each kind, to choose the numbers at the top of src/notices.py"""
from here import LAB, ROOT, SCRATCH
import collections, datetime as dt, json, os, random, shutil, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import habits, host, memory, notices, pc, privacy, reflex, sent, undo
from habits import Trouble
OUT = Path(SCRATCH + "/notices-test"); shutil.rmtree(OUT, ignore_errors=True); OUT.mkdir(parents=True)
MONTHS = int(sys.argv[1]) if sys.argv[1:] else 40
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


def refused(do):
    try: do()
    except Trouble as e: return str(e) or "no"


class Watch(habits.Habits):
    """The real one, without the thread that waits for windows."""
    def loop(self): pass


def rig(name, **settings):
    """A host with the real habits and the real notices."""
    data = OUT / name; data.mkdir(exist_ok=True); h = Fake(data=data, pushed=[], asked=[], yes=True, said="", order="", did=[], addons={})
    h.s = Fake(hush=False, job=(1, "", [], None)); h.terppilot = Fake(goal="", waited=0, guest=None, window=None, past=undo.Past()); h.log = lambda *a, **k: None
    if settings: (data / "settings.json").write_text(json.dumps(settings), "utf-8")
    def push(**m):
        json.dumps(m); h.pushed.append(m)
        if m["t"] == "say notice": (data / "settings.json").write_text(json.dumps(dict(notice=m["on"])), "utf-8")
    h.push = push; h.approve = lambda what, item="": h.asked.append((what, item)) or h.yes; h.do = lambda ask, **k: h.did.append(ask) or dict(status="done"); h.say = lambda *a, **k: None
    h.desktop = Fake(has=lambda n: n in ("discord", "obs", "notepad plus plus", "chase"))
    h.addons["habits"] = Watch(h); n = h.addons["notices"] = notices.Notices(h); return h, n


STEP = dict(open=dict(do="open", name="x"), mute=dict(do="pc", act="mute"), volume=dict(do="pc", act="volume", to=30), put=dict(do="sys", act="snap"), what=dict(do="weather"))
def tell(n, goal, steps=None, at=None, status="done", **more):
    """One request that is finished, at that moment."""
    at = at or time.time(); notices.time = Fake(time=lambda: at)
    try: n.host.terppilot.goal = goal; n.noted(goal, dict(dict(status=status, steps=steps if steps is not None else [STEP.get(reflex.plain(goal).split()[0].rstrip("'s") if goal[:4] != "what" else "what", STEP["open"])]), **more))
    finally: notices.time = time


def ago(days, hour, minute=0): return dt.datetime.combine(dt.date.today() - dt.timedelta(days), dt.time(hour, minute)).timestamp()
def texts(n): return [x[1] for x in n.rows]
def file(n): return json.loads(n.path.read_text("utf-8")) if n.written() and n.path.exists() else None


# ---- what counts -------------------------------------------------------------
def counts():
    h, n = rig("counts")
    for said, kept in (("Hey Terp, can you open Discord please?", "open Discord"), ("Open OBS.", "Open OBS"), ("go to YouTube", "go to YouTube"), ("open my calendar", "open my calendar"), ("open Notepad++", "open Notepad++"), ("mute", "mute"),
                       ("volume thirty", "volume thirty"), ("put Discord on the left", "put Discord on the left"), ("What's the weather?", "What's the weather")):
        n.rows = []; tell(n, said); check(f"counts: {said}", texts(n) == [kept], texts(n))
    same = [notices.understood(x).key for x in ("open my calendar", "go to the calendar", "Can you show me my calendar?")] + [notices.understood(x).key for x in ("volume 30", "set the volume to thirty percent")]
    check("the same request in other words is the same", len(set(same[:3])) == 1 and same[3] == same[4], same)
    n.rows = []
    for said in ("open Priya", "open Priya's chat", "open my chat with Theo", "message Ada that I am late", "call Theo", "type hello in the box", "search for red shoes", "open the letter to my bank", "my password is hunter2x", "open hunter2x",
                 "next song", "pause", "scroll down", "close the tab", "open Discord and tell Priya hi", "remember that my dog is called Biscuit", "delete the report", "buy it", "x" * 5000): tell(n, said, [STEP["open"]])
    check("no person, message, typed text or secret, whatever was done for it", not n.rows, texts(n))
    tell(n, "open Discord", [STEP["open"], dict(do="type", text="hello")]); tell(n, "open Discord", [dict(do="click", id=3)]); tell(n, "open Discord", [dict(do="pc", act="close")]); tell(n, "open Discord", [])
    check("nor a plain request for which something was typed, pressed or closed, or nothing done", not n.rows, texts(n))
    for status in ("stopped", "error", "unproven", "ask", "declined", "answer"): tell(n, "open Discord", status=status)
    check("only what went well", not n.rows, texts(n))
    h.s.hush = True; tell(n, "open Discord"); h.s.hush = False; check("nothing from a request that is private", not n.rows)
    h.terppilot.waited = .5; tell(n, "open Discord"); h.terppilot.waited = 0; sent.BOOK.begin("open Discord"); sent.BOOK.note("hold", dict(what="Open it")); tell(n, "open Discord"); sent.BOOK.begin("x"); check("nor what needed a yes, whichever part asked", not n.rows)
    h.s.job = (1, "", [], Fake(waits=True)); tell(n, "open Discord"); h.s.job = (1, "", [], None); h.terppilot.guest = object(); tell(n, "open Discord"); h.terppilot.guest = None
    h.addons["habits"].running.add("x"); tell(n, "open Discord"); h.addons["habits"].running.clear(); check("nor what a schedule, a routine or another program asked for", not n.rows)
    was, privacy.names = privacy.names, privacy.Names(OUT / "private.txt"); privacy.names.add("Chase"); tell(n, "open Chase"); check("nor an app he keeps private", not n.rows, texts(n)); privacy.names = was
    h.terppilot.window = Fake(at=dict(window_id=77)); sent.BOOK.veiled[77] = True; tell(n, "open Discord"); h.terppilot.window = None; check("nor what he does in a private window", not n.rows)
    was, sent.BOOK.here = sent.BOOK.here, lambda *a: True; tell(n, "open Discord"); sent.BOOK.here = was; check("nor a request that began in one, wherever he is now", not n.rows, texts(n))
    look = [notices.understood(x) for x in ("switch to dark mode", "open dark mode")]; tell(n, "switch to dark mode", [dict(do="sys", act="theme")]); check("switch to dark mode is a look, and not an app of that name", look[0].kind == "look" and not look[0].name and look[1].kind == "open" and texts(n) == ["switch to dark mode"], (look, n.rows))
    for what, do in (("forget", lambda: n.lately(time.time() - 600)), ("stop noticing", lambda: n.switch(False))):
        n.lately(0); on = n.on; n.on = lambda: (setattr(n, "on", on), do(), True)[-1]; tell(n, "open Discord"); check(f"{what}, while a request is being counted: it is not written behind that", n.written() and not n.rows and not n.path.exists(), n.rows)
    n.switch(True)
    tell(n, "open Discord"); tell(n, "undo that", []); check("what he takes back at once does not count", not n.rows, texts(n))
    at = ago(1, 9)
    for goal in ("open OBS", "mute", "open OBS", "undo that"): tell(n, goal, at=at)
    check("twice in one minute: undo takes back the last one", texts(n) == ["open OBS", "mute"], texts(n)); n.lately(0)
    tell(n, "open Discord"); check("what is kept: the minute and those words, nothing else", file(n) == dict(rows=[[int(time.time()) // 60 * 60, "open Discord"]], no=[]) or abs(file(n)["rows"][0][0] - time.time()) < 120, file(n))
    t = time.perf_counter(); [n.quick("play the next song on spotify") for _ in range(1000)]; check("it costs nothing while he speaks", time.perf_counter() - t < 1)
    h.addons["habits"].close(); n.close()


# ---- made-up months ------------------------------------------------------------
ASK = ["open Discord", "open OBS", "mute", "open my mail", "go to YouTube", "volume 30", "open my calendar", "open Spotify", "open Chrome", "what's the weather", "dark mode", "open downloads", "open Notepad", "go to Reddit"]
END = dt.date(2026, 12, 18)


def month(seed, busy, plant=None, keep=.8):
    """30 days of somebody who has favourites, asks in bursts and mostly in the evening, and is often away at the weekend. plant: a real habit as (requests, hour, weekdays, minutes it varies)."""
    r, rows, order = random.Random(seed), [], ASK[:]; r.shuffle(order); weigh = [1 / (i + 1) ** .8 for i in range(len(ASK))]
    def some(t, what, most):
        for x in what: rows.append([int(t.timestamp()), x]); t += dt.timedelta(seconds=r.uniform(5, most))
    for n in range(30):
        d = END - dt.timedelta(29 - n)
        if d.weekday() > 4 and r.random() > .6: continue
        left = max(1, round(r.gauss(busy, busy / 3)))
        while left > 0:
            k = min(left, r.choice([1, 1, 2, 3, 4])); left -= k
            some(dt.datetime.combine(d, dt.time(8)) + dt.timedelta(minutes=r.triangular(0, 900, 660)), r.choices(order, weigh, k=k), 150)
        if plant and d.weekday() in plant[2] and r.random() < keep: some(dt.datetime.combine(d, dt.time(plant[1])) + dt.timedelta(minutes=r.gauss(0, plant[3])), plant[0], 60)
    return sorted(rows)


def offered(rows):
    """Everything that stood on the page on any third evening of that month."""
    got = {}
    for n in range(2, 30, 3):
        now = dt.datetime.combine(END - dt.timedelta(29 - n), dt.time(23, 59)).timestamp()
        for o in notices.found([x for x in rows if x[0] <= now], now): got.setdefault((o["kind"], *o["keys"]), dict(o, day=n))
    return got


def months():
    chance = {}
    for busy in (4, 12, 30):
        c = collections.Counter(k[0] for s in range(MONTHS) for k in offered(month(1000 * busy + s, busy))); chance[busy] = {k: round(v / MONTHS, 2) for k, v in c.items()}
    print("     offers by chance in a month, by requests a day:", chance); check("chance alone hardly ever makes an offer: under one in four months", all(sum(x.values()) < .25 for x in chance.values()), chance)
    his = [offered(month(s, 8, (["open my calendar"], 9, range(5), 7))).get(("schedule", "open calendar")) for s in range(MONTHS)]; hit = [x for x in his if x]
    print(f"     the calendar near nine on workdays: offered in {len(hit)} of {MONTHS} months, after {sorted(x['day'] + 1 for x in hit)[len(hit) // 2]} days")
    check("a real one is offered in most months, near nine", len(hit) > .7 * MONTHS and all("08:30" <= x["at"] <= "09:30" for x in hit), [x["at"] for x in hit]); check("and for workdays", sum(x["on"] == [0, 1, 2, 3, 4] for x in hit) > .9 * len(hit), [x["on"] for x in hit])
    three = {"open discord", "open obs", "mute"}; his = [[k for k in offered(month(s, 8, (["open Discord", "open OBS", "mute"], 19, (0, 2, 4), 45))) if k[0] == "routine" and set(k[1:]) <= three] for s in range(MONTHS)]
    print(f"     three in a row on three evenings a week: offered in {sum(map(bool, his))} of {MONTHS} months"); check("so are three in a row, whatever the time", sum(map(bool, his)) > .7 * MONTHS)
    rows = [[x, t] for d in range(30) for h in range(8, 23) for x, t in ((int(ago(d, h, 5)), "open Chrome"),)]; check("what he says all day long has no time of its own", not notices.found(rows), notices.found(rows))
    t = time.perf_counter(); notices.found([[int(time.time()) - 60 * 60 * i, ASK[i % 14]] for i in range(notices.MOST)][::-1]); took = time.perf_counter() - t; check("a full file is looked through in a moment", took < 1, took)


# ---- the offers ------------------------------------------------------------------
def fill(n, *plans):
    """plans: (requests, hour), done on each of the last five days."""
    n.rows = sorted([int(ago(d, hour, i)), x] for what, hour in plans for d in range(1, 6) for i, x in enumerate(what))


def greetings():
    h, n = rig("greetings"); hb = h.addons["habits"]
    try:
        fill(n, (["open Discord", "open OBS", "mute"], 19), (["open my calendar"], 9))
        n.serve(n.quick("what have you noticed"))
        ids = list(n.offered)
        def heard(text):
            step = host.Host.quick(h, text, None) or {}
            return step.get("act"), step.get("id")
        for lead in ("Hello, ", "Hello there! ", "Hi there, ", "Hey there, ", "Hello TerpPilot. ", "Good morning, Terp, ", "Good afternoon! ", "Good evening, "):
            check(lead + "no to the first one", heard(lead + "no to the first one") == ("no", ids[0]))
            check(lead + "do not offer the second one again", heard(lead + "do not offer the second one again") == ("no", ids[1]))
            check(lead + "no cannot set anything up", heard(lead + "no, set up the second one") == (None, None))
        for text in ("Hello, no to the first one?", "Hello, I said no to the first one", "Hello, no to the second one on this page",
                     "Hello, set up the first one", "Hello, no to that one", "Hello, no to the third one", "Hello, no to the first one and set up the second one"):
            check(f"no guess after a greeting: {text}", heard(text) == (None, None))
        step = host.Host.quick(h, "Hello, no to the first one.", None)
        if step and step.get("act") == "no":
            n.serve(step)
        check("only the named routine is dismissed and nothing runs", [o["id"] for o in n.offers()] == ids[1:] and not h.did and not hb.state["schedules"] and not hb.state["routines"])
        n.told_at -= notices.FRESH
        check("a greeting cannot revive a stale offer", heard("Hello, no to the second one") == (None, None))
    finally:
        n.close(); hb.close()


def offers():
    h, n = rig("offers"); hb = h.addons["habits"]; made = lambda: (list(hb.state["routines"].values()), hb.state["schedules"])
    fill(n, (["open Discord", "open OBS", "mute"], 19), (["open my calendar"], 9)); got = n.offers()
    check("both kinds are offered", [(o["kind"], o.get("steps") or o["request"]) for o in got] == [("routine", ["open Discord", "open OBS", "mute"]), ("schedule", "open my calendar")] and got[1]["at"] == "09:00", got)
    tell(n, "volume 30"); n.show(); check("and nothing is set up or said by itself", made() == ([], []) and not h.asked and not h.did and {m["t"] for m in h.pushed} <= {"notice"}, h.pushed)
    long = [n.name([x, "mute"], Fake(names=names)) for x in ("open Microsoft SQL Server Management Studio", "open Discord") for names in ({}, {"discord routine": 1, "microsoft sql server management routine": 1})]; check("a long name still fits a routine", all(len(x.split()) <= 6 for x in long) and len(set(long)) == 4 and long[2] == "Discord routine", long)
    said = n.serve(n.quick("what have you noticed"), None); check("he is told when he asks", "open my calendar" in said.lower() and "Discord routine" in said and made() == ([], []), said); print("    ", said)
    for step in (dict(do="notice", act="take", id=got[0]["id"]), dict(do="notice", act="stop")): check(f"a model or a page cannot: {step['act']}", refused(lambda: n.serve(step)) and made() == ([], []))
    step = n.quick("set up the second one"); h.terppilot.guest = object(); check("nor another program", refused(lambda: n.serve(step)) and made() == ([], [])); h.terppilot.guest = None
    h.s.job = (1, "", [], Fake(waits=True)); check("nor a schedule", refused(lambda: n.serve(step)) and made() == ([], [])); h.s.job = (1, "", [], None)
    check("only a clear one", not any(n.quick(x) for x in ("set it up", "set up the third one", "set up the printer", "the second one", "yes", "no, set up the first one", "don't set up the first one")) and n.quick("set the first one up") and n.quick("no to the second one")["act"] == "no")
    check("a no after his greeting still counts", not n.quick("Hey Terp, no, set up the second one") and (n.quick("Hey Terp, no to the second one") or {}).get("act") == "no")
    said = n.serve(step); x = hb.state["schedules"]; check("his words set it up", len(x) == 1 and x[0]["request"] == "open my calendar" and x[0]["at"] == "09:00" and x[0]["next"] > time.time() and "Scheduled" in said, (said, x))
    check("through the file of habits.py", json.loads(hb.path.read_text("utf-8"))["schedules"] == x and [o["kind"] for o in n.offers()] == ["routine"], n.offers())
    n.offered = ["x"]; tell(n, "scroll down", [dict(do="scroll")]); check("after something else, the first one is no offer any more", not n.quick("set up the first one"))
    h.pushed.clear(); n.clicked(dict(t="memory", do="list")); shown = [m for m in h.pushed if m["t"] == "notice"]; check("the page Memory gets the list", len(shown) == 1 and shown[0]["on"] and [set(o) for o in shown[0]["offers"]] == [{"id", "text", "about"}], shown)
    n.clicked(dict(t="notice", do="take", id="0" * 16)); check("a click on nothing sets up nothing", not hb.state["routines"])
    n.clicked(dict(t="notice", do="take", id=got[0]["id"])); r = hb.state["routines"]; check("a click makes the routine, and it starts by its name", r == {"Discord routine": dict(steps=["open Discord", "open OBS", "mute"])} and hb.quick("start discord routine")["act"] == "run" and not n.offers() and not h.did, (r, n.offers()))
    hb.state["schedules"], hb.state["routines"] = [], {}; check("what he removed later is not offered once more", not n.offers(), n.offers())
    n.no = []; hb.state["routines"] = {"evening": dict(steps=["go to OBS", "mute", "open Discord", "volume 5"])}; hb.state["schedules"] = [dict(id=1, request="show me my calendar", at="10:00", days=[1], next=time.time() + 999)]
    check("nor is what he has already, under another name", not n.offers(), n.offers()); hb.state["routines"], hb.state["schedules"] = {}, []

    hb.write({"Notepad++ routine": dict(steps=["volume 5"])}); fill(n, (["open Notepad++", "open OBS", "mute"], 19)); o = n.offers()[0]; n.show(); n.take(o["id"]); r = hb.state["routines"]
    check("a routine of his own with that name is not replaced", len(r) == 2 and r["Notepad++ routine"]["steps"] == ["volume 5"] and r[o["name"]]["steps"] == ["open Notepad++", "open OBS", "mute"], r); hb.write(dict.fromkeys(r)); n.no = []
    two = lambda: (fill(n, (["open Discord", "open OBS", "mute"], 19), (["open my calendar"], 9)), n.serve(n.quick("what have you noticed")))
    was, privacy.names = privacy.names, privacy.Names(OUT / "later.txt"); two(); privacy.names.add("Discord"); got = n.offers(); check("an app he made private later is not offered any more, and what was counted of it goes", [o["kind"] for o in got] == ["routine", "schedule"][-len(got):] and "iscord" not in str(got) + str(n.rows) + str(file(n)) and "open my calendar" in texts(n), (got, n.rows)); privacy.names = was
    two(); id = n.offers()[1]["id"]; n.rows = sorted([x[0] + 7200 * (x[1] == "open my calendar"), x[1]] for x in n.rows); why = refused(lambda: n.serve(n.quick("set up the second one"))); check("an offer that changed since he saw it is not taken", "changed" in str(why) and made() == ([], []), why)
    n.clicked(dict(t="notice", do="take", id=id)); check("but once he has seen the new one", [x["at"] for x in hb.state["schedules"]] == ["11:00"], hb.state["schedules"]); hb.state["schedules"], n.no = [], []

    two(); put, hb.put = hb.put, lambda *a: (time.sleep(.2), put(*a)); both = [threading.Thread(target=n.clicked, args=(dict(t="notice", do="take", id=id),)) for _ in range(2)]; [t.start() for t in both]; [t.join() for t in both]; hb.put = put; check("two clicks at once are one schedule", len(hb.state["schedules"]) == 1, hb.state["schedules"]); hb.state["schedules"], n.no = [], []
    two(); past, back = h.terppilot.past, []; past.done.clear(); past.begin(); past.add("window", "the window", lambda: back.append(1)); n.clicked(dict(t="notice", do="take", id=id)); had = len(hb.state["schedules"]); me = Fake(past=past, goal="undo that", check=lambda: None)
    undo.take(me, dict(do="undo")); check("undo after a click takes back that, and not what he had asked for before it", had == 1 and not hb.state["schedules"] and not back, (had, back)); undo.take(me, dict(do="undo")); check("which is what the next undo is about", back == [1], back); n.no = []
    two(); step = n.quick("set up the first one"); n.serve(step); tell(n, "set up the first one", [step]); h.s.job = (1, "", [], Fake(waits=True)); tell(n, "volume 30"); h.s.job = (1, "", [], None); step = n.quick("set up the second one"); said = step and n.serve(step)
    check("the second one after the first, also when a schedule finished in between", said and len(hb.state["routines"]) == len(hb.state["schedules"]) == 1, (step, made())); hb.write(dict.fromkeys(hb.state["routines"])); hb.state["schedules"], n.no = [], []; two(); h.asked.clear()

    for o in n.offers(): n.clicked(dict(t="notice", do="no", id=o["id"]))
    check("no ends an offer", not n.offers() and made() == ([], []), n.offers()); kept = file(n)["no"]; check("and leaves a mark without words", kept and all(len(x) == 16 for x in kept), kept)
    fill(n, (["open Discord", "open OBS"], 20), (["open my calendar"], 11)); check("for good: not at another time and not as a part of it", not n.offers(), n.offers())
    n.save(); n.written(); n.close(); again = notices.Notices(h); check("also after a new start", not again.offers() and len(again.rows) == len(n.rows), again.offers())
    hb.close(); again.close()


# ---- the file and the switch -------------------------------------------------------
def refreshed_offer():
    h, n = rig("refreshed")
    try:
        fill(n, (["open Discord", "open OBS", "mute"], 19), (["open my calendar"], 9))
        n.clicked(dict(t="memory", do="list"))
        check("a panel refresh alone does not arm a spoken decision",
              not n.quick("no to the second one") and not n.quick("set up the second one"))
        n.serve(n.quick("what have you noticed"))
        step = n.quick("set up the second one")
        n.rows = sorted([at + 7200 * (text == "open my calendar"), text] for at, text in n.rows)
        n.clicked(dict(t="memory", do="list"))
        why = refused(lambda: n.serve(step))
        schedules = h.addons["habits"].state["schedules"]
        check("a new time on the panel cannot replace the time he heard",
              "changed" in str(why) and not schedules, (why, schedules))
        n.serve(n.quick("what have you noticed"))
        check("a queued yes does not carry over to the new spoken list",
              bool(refused(lambda: n.serve(step))) and not h.addons["habits"].state["schedules"])
        n.serve(n.quick("set up the second one"))
        check("a fresh spoken offer can be accepted at the new time",
              [item["at"] for item in h.addons["habits"].state["schedules"]] == ["11:00"])
    finally:
        n.close()
        h.addons["habits"].close()


def files():
    h, n = rig("files"); n.path.parent.mkdir(parents=True, exist_ok=True); start = lambda text: (n.path.write_bytes(text if isinstance(text, bytes) else text.encode()), notices.Notices(h))[1]
    for text in ("", "{", "[]", "null", '{"rows": 5, "no": {}}', b"\xff\xfe\x00", '{"rows": [[1], ["x", "y"], [true, "mute"], null], "no": [5, "x"]}'):
        a = start(text); check(f"a broken file: {str(text)[:30]}", a.rows == [] and a.no == [] and a.offers() == []); tell(a, "mute"); check("and it goes on", len(file(a)["rows"]) == 1, file(a)); a.close()
    now = int(time.time()); a = start(json.dumps(dict(rows=[[now - 60, "open Discord"], [now - 40, "send Priya the keys"], [now + 10 ** 7, "mute"], [now - 31 * 86400, "open OBS"]], no=["a" * 16])))
    check("what does not belong there or is older than 30 days is out", texts(a) == ["open Discord"] and a.no == ["a" * 16] and texts(Fake(rows=file(a)["rows"])) == ["open Discord"], a.rows)
    a.rows = [[now - 5 * i, "mute"] for i in range(5000)][::-1]; tell(a, "mute"); check("and never more than so many", len(a.rows) == notices.MOST and len(file(a)["rows"]) == notices.MOST and a.path.stat().st_size < 60000, len(a.rows))
    old = [now - 7200, "open Discord"]; a.rows = [old, [now - 400, "mute"], [now // 60 * 60, "open OBS"]]; a.lately(now - 600); check("forget the last ten minutes: gone here and on the disk, the rest stays", a.rows == [old] and file(a) == dict(rows=[old], no=["a" * 16]), file(a))
    keep, pc.keep = pc.keep, lambda *x: (_ for _ in ()).throw(Trouble("held")); a.rows.append([now, "mute"]); held = a.lately(now - 60); pc.keep = keep; check("a file that is held by another program is named", held == ["noticed.json"], held)
    now = int(time.time()); kept = dict(rows=[old, [now - 60, "mute"]], no=["a" * 16]); read, stuck = pc.bytes_of, lambda p: (_ for _ in ()).throw(Trouble("held")) if Path(p).name == "noticed.json" else read(p)
    for then in ("the next request", "the end of the app"):
        n.path.write_text(json.dumps(kept), "utf-8"); pc.bytes_of = stuck; c = notices.Notices(h); c.no = ["c" * 16]; held = c.lately(now - 600); same = json.loads(n.path.read_text("utf-8")) == kept; pc.bytes_of = read
        tell(c, "open OBS") if then == "the next request" else None; c.written(); c.close(); got = json.loads(n.path.read_text("utf-8"))
        check(f"held from the start while he says forget: named, not written over, and cleaned with {then}", held == ["noticed.json"] and same and got["rows"][0] == old and "mute" not in str(got) and set(got["no"]) == {"a" * 16, "c" * 16}, (held, same, got))
    n.path.write_text(json.dumps(kept), "utf-8"); pc.bytes_of = stuck; c = notices.Notices(h); pc.bytes_of = read; c.no = ["c" * 16]; held = c.lately(now - 600); check("and at once when it is free again", not held and file(c)["rows"] == [old] and set(file(c)["no"]) == {"a" * 16, "c" * 16}, (held, file(c))); c.close()
    a.lately(0); check("everything: the file is gone", not a.path.exists() and not a.rows and not a.no)

    for text in ("Forget what you noticed", "delete everything you've noticed about me", "forget what you have noticed"):
        a.rows, a.no = [old], ["b" * 16]; a.save(); a.written(); s = a.quick(text); said = s and a.serve(s); check(f"{text}: empty, and it goes on noticing", said and not a.path.exists() and not a.rows and not a.no and a.on(), (s, said))
    h.know = lambda *a: None; m = memory.Memory(h); h.asked, yes = [], h.approve
    for answer, there in ((False, True), (True, False)):
        a.rows, a.no = [old], ["b" * 16]; a.save(); a.written(); h.addons["notices"], h.approve, h.said = a, lambda what, item="", **k: h.asked.append(item) or answer, "Forget everything you know about me"
        m.serve(dict(do="forget", all=True)); check(f"forget everything about me, with nothing but this, {'yes' if answer else 'no'}: the card names it", a.path.exists() is there and bool(a.rows) is there and "noticed" in h.asked[-1], (a.rows, h.asked))
    a.rows = [old]; a.save(); a.written(); keep, a.lately = a.lately, lambda since: ["noticed.json"]; said = m.serve(dict(do="forget", all=True)); a.lately = keep; check("held by another program: he hears it", "held" in str(said), said)
    del h.addons["notices"]; said = m.serve(dict(do="forget", all=True)); check("the part is switched off: its file goes too", not a.path.exists(), said); h.addons["notices"], h.approve = a, yes

    a.rows, a.no = [old], ["b" * 16]; a.save(); a.written(); said = a.serve(a.quick("stop noticing")); check("stop noticing empties it", not a.path.exists() and not a.rows and not a.no and "deleted" in said, said)
    tell(a, "mute"); check("and nothing is counted", not a.rows and not a.path.exists()); said = a.serve(a.quick("what have you noticed")); check("he is told that it is off", "start noticing" in said, said)
    a.lately(0); a.close(); b = notices.Notices(h); tell(b, "mute"); check("it stays off after a new start, and after everything was deleted", not b.rows and not b.on())
    b.serve(b.quick("start noticing")); tell(b, "mute"); check("start noticing", texts(b) == ["mute"], b.rows); (h.data / "settings.json").write_text("{", "utf-8"); check("settings that cannot be read: it is off", not b.on())
    b.close(); (h.data / "settings.json").write_text('{"notice": false}', "utf-8"); b = start(json.dumps(dict(rows=[old], no=[]))); check("switched off in the settings by hand: the old file goes too", b.written() and not b.path.exists() and not b.rows)
    words = lambda *some: [x for x in some if not n.quick(x)]; lost = words("What have you noticed?", "what did you notice about me", "have you noticed anything I do often?", "Stop noticing.", "please stop noticing what I do", "don't notice anything any more", "start noticing again"); check("what he can say", not lost, lost)
    let = [x for x in ("what have you noticed on this page", "did you notice the error", "stop", "start", "what do you know about me", "set it up", "no") if n.quick(x)]; check("and what means something else", not let, let)
    check("one switch in the app, on from the start", 'settings.update(notice=True)' in (Path(ROOT) / "app.py").read_text("utf-8")); check("it is an add-on, with no words for the planner", host.ADDONS["notices"] == "Notices" and notices.Notices.PROMPT == "" and list(host.ADDONS).index("notices") > list(host.ADDONS).index("habits"))
    h.addons["habits"].close(); n.close(); b.close()


def held_private_list():
    from unittest.mock import patch

    h, n = rig("held-names")
    old, privacy.names = privacy.names, privacy.Names(OUT / "held-private.txt")
    try:
        fill(n, (["open Discord", "open OBS", "mute"], 19), (["open my calendar"], 9))
        n.save()
        saved = file(n)
        check("the sample would offer both a routine and a schedule", len(n.offers()) == 2)
        privacy.names.path.write_text("OBS\n", "utf-8")
        with patch.object(privacy.names, "written", side_effect=PermissionError("held")):
            n.show()
            check("an unreadable list hides every suggestion", not n.offers() and not n.seen)
            check("an unreadable list is not a request to forget", file(n) == saved and n.rows == saved["rows"])
            tell(n, "mute")
            check("the outage does not collect new requests", n.rows == saved["rows"])
            n.close()
            n = notices.Notices(h)
            check("starting up while the private list is held also preserves the history",
                  not n.offers() and file(n) == saved and n.rows == saved["rows"])
        offers = n.offers()
        check("recovery prunes the actual private app, and keeps the rest on disk",
              offers and "open OBS" not in texts(n) and "open Discord" in texts(n)
              and file(n)["rows"] == n.rows and all("OBS" not in str(o) for o in offers))
    finally:
        privacy.names = old
        n.close()
        h.addons["habits"].close()


for part in (counts, months, offers, greetings, refreshed_offer, files, held_private_list):
    try: part()
    except Exception as e: import traceback; traceback.print_exc(); check(f"{part.__name__} ran to its end", False, e)
print(f"{good}/{good + bad}", flush=True); os._exit(bool(bad))
