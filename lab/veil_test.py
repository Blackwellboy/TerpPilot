"""Private stays private: private windows of browsers, what others can see of his screen, and what background agents were sent.

    python lab/veil_test.py                                         through a real session with a model server of its own, and Claude Code itself with a made-up model. No window
    TERPPILOT_LAB=veil python lab/aside.py lab/veil_test.py window     a private window of the real Chrome and Edge, and the panel, on a hidden desktop. A Chrome that shares a window of its own, never a screen
"""
from here import LAB, ROOT, SCRATCH
import json, os, re, shutil, subprocess, sys, threading, time
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace as Fake
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
import sent_test as base
from sent_test import Model, check, flat, served, steps
import accounts
REAL = accounts.program("claude")           # soak_test puts a stand-in in its place


def until(test, wait=8):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.03)
    return r


def quiet(s):
    """A yes or no as he would click it, while a request waits. Gives what he was shown."""
    def go(text, yes):
        import soak_test as soak
        r = soak.later(s, text); p = until(lambda: s.pending, 12); shown = [m for m in soak.seen if m["t"] == "hold"][-1:]; p and s.answer(yes, "click"); return r(20), shown
    return go


def rules():
    import soak_test as soak, app, gaming, pilot, veil, parts, sent
    mind = dict(use="local", model="m", address=f"http://127.0.0.1:{served()}/v1", context=200000, sees=True, effort="", extra={}); parts.where = lambda m: ("here", "127.0.0.1", int(m["address"].split(":")[2][:-3]))
    soak.how(); parts.NOW = parts.read("none"); parts.NOW["brain"], parts.NOW["thinker"] = dict(mind), dict(mind); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["lists", "pins", "habits", "gaming", "veil", "privacy"]
    data = soak.OUT / "data"; (data / "memory").mkdir(parents=True); (data / "memory/pins.json").write_text(json.dumps(dict(off=False, pins=[dict(kind="words", on="Maria Lopez", note="Pays cash", at=1)])), "utf-8")
    looks, real, dark = [], sent.veiled, {88}; sent.veiled = lambda h: looks.append(h) or h in dark
    s = app.Session(soak.push, set(), data / "calls"); s.desktop.current = lambda: None; book, L, H = sent.BOOK, s.terppilot, s.host; yes = quiet(s); s.desktop.watching = False; time.sleep(.5)
    logs = lambda: "".join(p.read_text("utf-8") for p in (data / "calls").glob("*.jsonl")); page = lambda h, text="", title="Secret garden": Fake(at=dict(window_id=h), text=text, title=title, url="", app="chrome.exe", rows={}, blind=False)
    check("all the parts are up", {"lists", "pins", "habits", "gaming", "veil"} <= set(H.addons) and not H.failed, H.failed); check("and none of them looks at his own screen or OBS", H.veil.thread is None and H.gaming.obs is None and H.veil.obs is None)

    # ---- one answer about private windows, for everybody
    check("a profile with brackets in its name is no private window, a Tor Browser is one", [sent.marked(x) for x in ("News - Google Chrome - Work (Berlin)", "News - Work (Berlin) - Microsoft\u200b Edge", "News - Brave (Privat)", "News — Tor Browser", "News - Google Chrome Beta (Navigation privée)")] == [False, False, True, True, True])
    looks.clear(); [book.shut(66) for _ in range(50)]; check("a window is looked at once", looks == [66], looks); [book.shut(88) for _ in range(50)]; check("a private one as well", looks == [66, 88], looks)
    was, sent.AGAIN = sent.AGAIN, -1; dark.add(70); a = book.shut(70); dark.discard(70); b = until(lambda: not book.shut(70), 2); check("a browser that was too busy to answer counts as private only until it does", (a, b) == (True, True)); sent.AGAIN = was
    dark.add(71); book.shut(71); sent.AGAIN, slow = -1, sent.veiled; sent.veiled = lambda h: time.sleep(1.5) or slow(h); t = time.perf_counter(); a = book.shut(71); t = time.perf_counter() - t; check("asked again while the browser hangs: nobody waits for it", a and t < .5, t); sent.AGAIN, sent.veiled = was, slow
    fox, told = sent.native, ["Mozilla Firefox"]; sent.native = Fake(kind=lambda h: "MozillaWindowClass", title=lambda h: told[0]); a = book.shut(72); told[0] = "Mozilla Firefox Private Browsing"; b = book.shut(72); sent.native = fox; check("a Firefox that says only a moment later that it is private", (a, b) == (False, True), (a, b))

    # ---- what is kept of a request at one
    def ask(front, text, *says): s.desktop.front = front; Model.says[:] = says; return soak.ask(s, text)
    ask(66, "where does Edelweiss grow", '{"do":"answer","say":"On Watzmann."}'); check("control: at a normal window the log has his words and the answer", "Edelweiss" in logs() and "Watzmann" in logs(), logs()[-600:]); H.habits.noted("water it", dict(status="done")); check("and it could be part of a routine", H.habits.recent.pop()[1] == "water it")
    r = ask(88, "where does Enzian grow", steps(dict(do="remember", note="Enzian"), dict(do="look")), '{"do":"answer","say":"On Arnikaberg."}'); check("at a private one he gets his answer", r[1] == "On Arnikaberg.", r)
    check("and no file has his words, the answer or what was done", not re.search("Enzian|Arnikaberg", logs()) and sent.SHUT in logs(), logs()[-900:]); check("nor what stands beside a complaint of his", "Enzian" not in flat(s.outcome), s.outcome)
    H.habits.noted("pick the Enzian", dict(status="done")); check("it is nothing to make a routine of", not H.habits.recent, H.habits.recent)
    n = len(logs()); s.log("hold", what="Pick Enzian"); check("a question there is not written down either, nor what he says in a call", "Enzian" not in logs()[n:] and '"hold"' in logs()[n:] and book.kept("heard", dict(text="Enzian", ms=4)) == dict(text=sent.SHUT, ms=4), logs()[n:]); s.desktop.front = 66
    server = Fake(logs=data / "calls"); rows = app.Server.history(server); check("History shows that there was something, and offers no second time", rows[0]["goal"] == sent.SHUT and rows[0]["again"] is None and rows[1]["goal"].startswith("where does Edelweiss"), rows[:2])

    # ---- what a step would carry out of one
    s.notes.save([]); L.spoken = "put the flower on my shopping list"
    def serve(step, window, answer):
        """This step at this window. Gives what he was asked."""
        asked, was, other = [], L.approve, H.approve; L.window, L.halted = window, False; L.approve = H.approve = lambda what, item="", *a, **k: asked.append(f"{what}: {item or ''}") or answer
        try: L.serve(step, window)
        except (Exception, pilot.Halt): pass
        L.approve, H.approve, L.window = was, other, None; return asked
    a = serve(dict(do="list", act="add", list="shopping", items=["Enzian"]), page(88, "Enzian grows here"), False); check("a word from a private window goes on no list unasked", a == ["Add to your shopping list from a private window: Enzian"] and not H.lists.items("shopping"), (a, H.lists.items("shopping")))
    L.spoken = "put Enzian on my shopping list"; check("his own words do", serve(dict(do="list", act="add", list="shopping", items=["Enzian"]), page(88, "Enzian grows here"), False) == [] and H.lists.items("shopping") == ["Enzian"], H.lists.items("shopping"))
    L.spoken = "remember that flower"; a = serve(dict(do="remember", note="that flower Enzian"), page(88, "Enzian grows here"), False); b = serve(dict(do="remember", note="that flower Enzian"), page(66, "Tulips"), False); check("nor to what it remembers, one word is enough", a == ['Remember "that flower Enzian" from a private window: '] and b == [], (a, b))
    L.window, L.spoken = page(88, "Enzian grows here"), "tell the agent"; check("the same check stands before agents", L.lifts(dict(ask="Find where Enzian grows")) == "Find where Enzian grows" and not L.lifts(dict(ask="tell the agent"))); L.window = page(66, "Enzian grows here"); check("and says nothing at a normal window", not L.lifts(dict(ask="Find where Enzian grows"))); L.window = None

    import workers as W; W.WORK = soak.OUT / "work"; W.WORK.mkdir()
    team = Fake(all=[], host=H, me=[0, 0], home="", push=lambda **m: None, log=lambda *a, **k: None, finished=lambda x: None, watch=lambda x: None, let_go=lambda c: None)
    s.desktop.front = 88; w = W.Worker(team, "enzian", "Find Enzian"); w.save(); note = (W.WORK / ".jobs" / f"{w.id}.json").read_text("utf-8"); s.desktop.front = 66
    check("the note of an agent started there says nothing of it", w.private and "nzian" not in re.sub(r'"own": "[^"]*"', "", note), note); book.agent(w, "told", "Job: Find Enzian")
    check("and the page only that there was one", "nzian" not in flat(book.view()["agents"]) + flat(book.one(w.id)) and book.view()["agents"][0]["shut"], book.view()["agents"])
    x = W.Worker.back(team, json.loads(note)); x.save(); again = (W.WORK / ".jobs" / f"{w.id}.json").read_text("utf-8"); x.state = "failed"; told = ""
    try: x.tell("try again")
    except W.pc.Trouble as e: told = str(e)
    check("after a restart it is still private, and 'try again' starts no agent without a job", x.private and json.loads(again)["private"] and told == W.LOST and x.state == "failed", (x.private, told, x.state))
    lines = []; team.log = lambda t, **k: lines.append(t); w.state, w.claude = "working", Fake(unread=set(), worker=None, close=lambda: None); w.fail = lambda why: None; w.on("result", dict(type="result", is_error=True, result="Enzian is out of season")); check("nor does the log when it breaks off", lines and "nzian" not in flat(lines), lines); w.claude = None

    # ---- others can see his screen
    air = H.veil; feed = [""]; air.look = lambda: feed[0]; notes = lambda: [m["text"] for m in soak.seen if m["t"] == "note"]; pin = lambda: [m for m in soak.seen if m["t"] == "pin"][-1]
    file = (data / "memory/pins.json").read_bytes(); H.pins.list(); check("before: sticky notes wait for their names", not H.pins.hid() and H.pins.thread and not pin()["off"])
    soak.seen.clear(); feed[0] = "Zoom"; air.turn(); check("one look is not enough: the list to choose a window from also takes pictures", not air.why)
    air.turn(); [air.turn() for _ in range(5)]; check("his screen is shared: said once, by name", len(notes()) == 1 and "Your screen is shared in Zoom" in notes()[0] and air.why == "your screen is shared in Zoom", notes())
    check("the sticky notes are down, the panel knows, and his file is as it was", until(lambda: H.pins.thread is None, 3) and H.pins.hid() and pin()["off"] and (data / "memory/pins.json").read_bytes() == file and [m["why"] for m in soak.seen if m["t"] == "veil"] == [air.why])
    r, shown = yes("what's on my shopping list", False); check("reading a list out loud: he is asked, and the question gives nothing away", shown and shown[0]["what"] == "Say what is on your lists while your screen is shared in Zoom" and "Enzian" not in flat(shown), (r, shown)); check("no is no", r[0] == "declined" and "Enzian" not in flat(soak.seen) + r[1], (r, soak.seen[-4:]))
    r, shown = yes("what's on my shopping list", True); check("yes reads it", shown and "Enzian" in r[1] + flat(soak.seen), r); r, shown = yes("what's on my shopping list", False); check("and that yes was for once", bool(shown) and r[0] == "declined", (r, shown))
    n = len(soak.seen); Model.says[:] = []; r = soak.ask(s, "add tea to my shopping list"); check("what shows nothing is not asked", H.lists.items("shopping") == ["Enzian", "tea"] and not [m for m in soak.seen[n:] if m["t"] == "hold"], (r, soak.seen[n:]))
    n = len(soak.seen); r, shown = yes("clear my shopping list", False); check("clearing a list shows all of it: he is asked first, and the question gives nothing away", shown and shown[0]["what"].startswith("Say what is on your lists while") and "Enzian" not in flat(soak.seen[n:]) and H.lists.items("shopping") == ["Enzian", "tea"], (r, shown))
    H.habits.report("fired", "Sam wrote: the test came back positive", quoted="Sam wrote", inbox=True); time.sleep(.3); check("a message he waits for: that there is one, and not what it says", "positive" not in flat(soak.seen) and "Somebody you wait for wrote" in flat(soak.seen), soak.seen[-3:])
    check("the model knows that others listen", "Others see his screen" in H.around()); steps_ = lambda *a: [bool(air.asks(dict(do=d, act=x))) for d, x in a]
    check("his day, notifications, notes and reminders are asked too", steps_(("agenda", "brief"), ("agenda", None), ("inbox", "missed"), ("inbox", None), ("recall", None), ("pin", "list"), ("pin", "show"), ("habit", "timers"), ("list", None)) == [True] * 9); check("the rest is not", steps_(("agent", "send"), ("pin", ""), ("inbox", "leave"), ("habit", "watch"), ("list", "add"), ("open", None)) == [False] * 6)
    check("what is scheduled is asked too, also when the backups answer it", air.asks(dict(do="backup", act="list", jobs=True)).startswith("Say what is scheduled while ")); check("how the backups went is not", not air.asks(dict(do="backup", act="list")) and not air.asks(dict(do="backup", act="now")))
    check("the pages out of his browsers' history and his hours are asked too, and changing what is counted is not", steps_(("seen", "find"), ("seen", None), ("seen", "open"), ("hours", "all"), ("hours", "one"), ("hours", None), ("hours", "on"), ("hours", "off"), ("hours", "forget")) == [True] * 6 + [False] * 3)
    r, shown = yes("show my sticky notes", True); check("he can have his notes back all the same", bool(shown) and not H.pins.hid(), (r, shown)); feed[0] = ""; air.turn(); air.turn(); check("another window to share: nothing flickers", bool(air.why)); air.turn(); check("it is over: all of it is back by itself", not air.why and not H.pins.hid() and until(lambda: H.pins.thread, 2))
    feed[0] = "Discord"; air.turn(); air.turn(); check("the next time they are hidden again", H.pins.hid()); feed[0] = ""; [air.turn() for _ in range(3)]

    # what rings while others see his screen: that it is a reminder, and what it is about when nobody sees it any more
    sees = lambda: [m["text"] for m in soak.seen if m["t"] == "ring"]; now = time.time(); pill = dict(at=now, rang=now, what="to call the clinic", kind="reminder"); s.timers.ringing = [pill]; soak.seen.clear(); s.ring(pill["what"], 0, pill); open_ = sees(); soak.seen.clear()
    air.put(call="Zoom"); check("a reminder that stands there when others begin to see his screen no longer says what it is about", "clinic" in flat(open_) and sees() == ["You have a reminder."], (open_, sees()))
    soak.seen.clear(); spoken, keep = [], s.speak; s.speak = spoken.append; state, s.state = s.state, "live"; s.ring(pill["what"], 0, pill); s.speak, s.state = keep, state; card = [m for m in soak.seen if m["t"] == "ring"][-1]; check("one that is due still rings, is seen as a reminder, and nothing else is shown or said", card["on"] and card["loud"] > 500 and spoken == ["You have a reminder."] and "clinic" not in flat(soak.seen), (soak.seen, spoken))
    check("a page of the bar that opens now gets no more either", "clinic" not in s.rings()["text"]); check("late, a timer with a name, an alarm: when, and not what", (s.call_out("to call the clinic", 7200, dict(pill, at=now - 7200)).startswith("A reminder was due at"), s.call_out("Clinic", 0, {}), "linic" in s.call_out("Clinic", 0, dict(kind="alarm"))) == (True, "Timer: time's up.", False), s.call_out("to call the clinic", 7200, dict(pill, at=now - 7200)))
    check("one without a name reads as always", s.call_out("Timer", 0, {}) == "Timer: time's up."); soak.seen.clear(); air.put(call=""); check("nobody sees it any more: what still rings says all of it, once", len(sees()) == 1 and "call the clinic" in sees()[0] and not s.unseen, sees())
    air.put(call="Zoom"); s.ring(pill["what"], 0, pill); s.quieted(); soak.seen.clear(); air.put(call="", live=True); a = sees(); air.put(live=False); check("answered without seeing it: it is shown afterwards, and not before all of it is over", not a and len(sees()) == 1 and "call the clinic" in sees()[0], (a, sees()))
    s.timers.ringing = [pill]; air.put(call="Zoom"); s.ring(pill["what"], 0, pill); s.quieted(600); soak.seen.clear(); air.put(call=""); check("snoozed: it says so when it rings again", not sees(), sees()); s.timers.put([]); air.put(call="Zoom"); soak.seen.clear(); H.habits.late.say("I was not running then, so I did not do this: write to the clinic."); a = flat(soak.seen); air.put(call=""); check("what was missed waits the same way", "clinic" not in a and "Something was due" in a and "write to the clinic" in flat(sees()), (a, sees()))
    check("what came in during a call is asked about too", bool(READ := veil.READS["call"][1]("missed")) and not veil.READS["call"][1]("mute"), READ)
    import meetings; told, box = [], [["Sam wrote: the test came back positive", "secret", None, None]]; m = Fake(EVERY=0, off=threading.Event(), others=lambda: None, lock=threading.RLock(), kept=box, waiting=True, host=Fake(say=told.append, addons=H.addons), say=lambda *a: told.append(a[0])); m.untold = lambda: meetings.Meetings.untold(m)
    air.put(call="Zoom"); meetings.Meetings.wait(m); a, b = list(told), list(m.kept); air.put(call=""); meetings.Meetings.wait(m); check("a message kept for the end of a call is not read out by itself while others watch, and is still there", len(a) == 1 and "positive" not in a[0] and len(b) == 1 and "positive" in told[-1] and not m.kept, (told, b))
    html = (ROOT / "src/ui/panel.html").read_text("utf-8"); pages = set(re.findall(r"'(\w+)'", re.search(r"page=\[(.*?)\]\.includes\(p\)", html)[1])); check("every page of the panel with something of his waits behind a click", pages - set(re.findall(r"(\w+):'", re.search(r"SHY=\{(.*?)\}", html)[1])) == {"usage", "settings"}, pages)
    check("what he is told is what is done", "sticky notes are hidden" in veil.HIDDEN and "ask before I show or read out your lists, your day or your notifications" in veil.HIDDEN, veil.HIDDEN)

    # live in OBS, with a log of its own
    logs_ = soak.OUT / "obs"; logs_.mkdir(); O = gaming.Obs(logs_); O.runs = lambda: True; H.gaming.obs = O; gaming.bare = lambda: []; bell = type("Q", (), dict(ON="on", OFF="off", now="off", get=lambda q: q.now, put=lambda q, x: setattr(type(q), "now", x))); H.gaming.quiet = bell; soak.seen.clear()
    (logs_ / "a.txt").write_text("OBS\n==== Streaming Start ====\n"); H.gaming.stream(); H.gaming.stream(); check("live: one line for both, the pop-ups and what is hidden", len(notes()) == 1 and "pop-ups are off" in notes()[0] and "sticky notes" in notes()[0] and air.why == "you are live", notes()); r, shown = yes("what's on my shopping list", False); check("and he is asked", shown and shown[0]["what"].endswith("while you are live"), shown)
    (logs_ / "a.txt").write_text("OBS\n==== Streaming Start ====\n==== Streaming Stop ====\n"); O.read = 0; H.gaming.stream(); check("the end of the stream ends it", not air.why and not H.pins.hid())
    part = H.addons.pop("gaming"); air.obs = Fake(live=lambda: True); air.turn(); a = air.why; air.obs = Fake(live=lambda: False); air.turn(); H.addons["gaming"] = part; air.obs = None; check("with the part for games switched off it looks at OBS itself", (a, air.why) == ("you are live", ""), (a, air.why))
    H.gaming.obs = None; feed[0] = "Zoom"; air.turn(); air.turn(); air.close(); check("switched off in the settings, nothing stays hidden", not air.why and not H.pins.hid())

    # who shares: what stands on the screen, and what Windows says
    bar = lambda title, kind="Chrome_WidgetWin_1", high=60, top=8: veil.says(kind, title, high, top)
    check("the small window of a call is known", all((bar("meet.google.com is sharing your screen."), bar("https://meet.google.com gibt Ihren Bildschirm frei."), bar("meet.google.com があなたの画面を共有しています"), bar("Firefox — Sharing Indicator", "MozillaWindowClass"), bar("", "ZPFloatToolbarClass"), bar("Sharing control bar | Microsoft Teams", "TeamsWebView", top=0))))
    check("a page that talks about it is not", not any((bar("meet.google.com is sharing your screen - Google Chrome", high=900, top=0), bar("How is sharing your screen bad - Google Chrome", top=8), bar("Picture in picture", high=150), bar("", high=30), bar("meet.google.com", high=900))))
    import psutil; me = psutil.Process(); took = {}; veil.pulse = Fake(using=lambda what: took); veil.CALLS["python"] = "Python"
    took[sys.executable] = time.time(); a = veil.taking(); took[sys.executable] = time.time() - 9e6; b = veil.taking(); took.clear(); took[r"C:\x\snippingtool.exe"] = time.time(); check("a program on Windows' list counts, one that crashed long ago or takes pictures for him does not", (set(a), b, veil.taking()) == ({"Python"}, [], []), (a, b)); check("Teams by the name of its package", veil.stem("MSTeams_8wekyb3d8bbwe") == "ms-teams")
    # the browser's own bar, with "Hide" on it. Every call to Windows is a stand-in
    bars, put_ = {5: ["Chrome_WidgetWin_1", "meet.google.com is sharing your screen.", True], 6: ["ZPFloatToolbarClass", "", True]}, lambda h, at: setattr(at._obj, "bottom", 60); real_native, real_program = veil.native, veil.privacy; who = lambda pid: {5: "chrome.exe", 6: "zoom.exe"}[pid]
    veil.native = Fake(PROC=lambda f: f, kind=lambda h: bars[h][0], u=Fake(IsWindowVisible=lambda h: bars[h.value][2], GetWindowTextW=lambda h, box, n: setattr(box, "value", bars[h.value][1]), GetWindowRect=put_, GetWindowLongW=lambda h, n: 8, GetWindowThreadProcessId=lambda h, at: setattr(at._obj, "value", h.value), EnumWindows=lambda f, x: [f(h, 0) for h in list(bars)])); veil.privacy = Fake(program=who)
    try:
        a = veil.shown(); bars[5][2] = bars[6][2] = False; b = veil.shown(), veil.shown(); bars[5][1] = "meet.google.com - Google Chrome"; d = veil.shown(); bars[5][1:] = ["meet.google.com is sharing your screen.", False]; e = veil.shown(); bars[5][2] = True; f = veil.shown(); del bars[5]; g = veil.shown()
    finally: veil.native, veil.privacy = real_native, real_program; veil.BARS.clear()
    check("hiding the browser's own bar ends nothing, only its end does; Zoom's is over when it is hidden", (a, b, d, e, f, g) == (["Chrome", "Zoom"], (["Chrome"], ["Chrome"]), [], [], ["Chrome"], []), (a, b, d, e, f, g))
    t = time.perf_counter(); [veil.shown() for _ in range(20)]; print(f"     a look at the windows takes {(time.perf_counter() - t) * 50:.1f} ms, the average of 20")
    text = next(p for p in (ROOT / "release/public/CHANGELOG.md", ROOT / "CHANGELOG.md") if p.is_file()).read_text("utf-8"); check("the changelog promises the click for OBS, and not for every shared screen", "While you are live in OBS, anything that cannot be taken back" in text and "needs a click or a key then" not in text)
    sent.veiled = real; s.close()


def agent():
    """Claude Code itself, started the way workers.py starts it. The model behind it is made up and on this PC."""
    import claude_stand as stand, parts, privacy, sent, workers as W
    me = Fake(steps=[], results=[])
    first = dict(type="tool_result", tool_use_id="one", content="ok")
    for row in ([dict(first, cache_control=dict(type="ephemeral"))], [first, dict(first, tool_use_id="two")]):
        stand.Claude.answer(me, dict(messages=[dict(content=row)]))
    check("the same answer twice with a different cache mark counts once, another tool counts too", [x["tool_use_id"] for x in me.results] == ["one", "two"])
    changed = dict(first, content="changed")
    failed = dict(first, is_error=True)
    stand.Claude.answer(me, dict(messages=[dict(content=[changed, failed])]))
    check("one tool id cannot hide a changed answer or an error", me.results == [first, dict(first, tool_use_id="two"), changed, failed])
    if not REAL: return print("     Claude Code is not on this PC, so its own messages were not tried")
    home = Path(SCRATCH) / f"veil-{os.getpid()}"; shutil.rmtree(home, ignore_errors=True); (home / "conf").mkdir(parents=True); accounts.program = lambda who: REAL; privacy.names = privacy.Names(home / "private.txt"); W.WORK = home / "work"; W.WORK.mkdir()
    (home / "conf/.claude.json").write_text(json.dumps(dict(hasCompletedOnboarding=True))); me = Fake(steps=[], results=[]); bodies = []

    class M(base.BaseHTTPRequestHandler):
        def log_message(self, *_): pass
        def do_POST(self):
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}"); count = "count_tokens" in self.path; count or bodies.append(d); out = b'{"input_tokens":10}' if count else stand.Claude.answer(me, d)
            self.send_response(200); self.send_header("Content-Type", "application/json" if count else "text/event-stream"); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
    web = ThreadingHTTPServer(("127.0.0.1", 0), M); web.daemon_threads = True; threading.Thread(target=web.serve_forever, daemon=True).start(); parts.way_out = lambda: dict(ANTHROPIC_BASE_URL=f"http://127.0.0.1:{web.server_port}", ANTHROPIC_AUTH_TOKEN="made-up", CLAUDE_CONFIG_DIR=str(home / "conf"), CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
    host = Fake(s=Fake(real=False, asking=threading.RLock()), said="", approve=lambda *a: False); team = Fake(all=[], host=host, me=[0, 0], home="", push=lambda **m: None, log=lambda *a, **k: None, finished=lambda x: None, watch=lambda x: None, let_go=lambda c: None)
    sent.BOOK.session = None; w = W.Worker(team, "flowers", "Find where flowers grow"); w.state, w.begun = "working", time.time(); w.own.mkdir(parents=True); (w.own / "notes.txt").write_text("Edelweiss grows on Watzmann\nmy password is Swordfish7\n" + "long " * 5000, "utf-8")
    me.steps = [("Read", dict(file_path=str(w.own / "notes.txt"))), ("mcp__pc__delete", dict(paths=["C:\\nothing.txt"])), ("mcp__pc__finish", dict(say="On Watzmann.", details="Edelweiss"))]; c = W.Claude(Fake(leave=lambda: None, text="x")); c.worker, w.claude = w, c
    try:
        check("Claude Code is up", c.ready.wait(40) and c.p.poll() is None); c.tell("Job: Find where flowers grow"); done = w.over.wait(60); time.sleep(.5); v = sent.BOOK.one(w.id); rows = v["rows"]; kinds = [x["kind"] for x in rows]
        check("the job ran to its end", done and w.state == "done" and w.result == "On Watzmann.", (w.state, w.result, [(x["kind"], x["text"][:150]) for x in rows[3:]])); check("on the page: what it was told, each tool, and what came back", kinds[:5] == ["told", "asked", "back", "asked", "back"] and "Job: Find" in rows[0]["text"] and rows[1]["text"].startswith("Read:") and "Edelweiss grows" in rows[2]["text"], [(x["kind"], x["text"][:80]) for x in rows])
        came = [W.came(b.get("content")) for b in me.results]; kept = [x for x in next(a for a in sent.BOOK.agents if a.id == w.id).rows if x["kind"] == "back"]; check(f"{len(came)} answers of its tools reached the model, and each stands there as it went out", len(came) >= 2 and [x["text"] for x in kept][:len(came)] == [x[:sent.EACH] for x in came] and [x["chars"] for x in kept][:len(came)] == [len(x) for x in came], ([len(x) for x in came], [x["chars"] for x in kept]))
        check("a long one is cut, and its true length is there", rows[2]["chars"] > 20000 and len(rows[2]["text"]) <= sent.EACH + 100, (rows[2]["chars"], len(rows[2]["text"]))); check("a password in a file is not shown", "Swordfish7" in came[0] and "Swordfish7" not in flat(v), rows[2]["text"][:200])
        a = sent.BOOK.view()["agents"][0]; check("the short line: who, how much, to which model", a["name"] == "flowers" and a["chars"] == sum(x["chars"] for x in rows if x["kind"] in ("told", "back")) and a["model"].startswith("Claude") and not a["live"], a)
        privacy.names.add("Watzmann"); v = flat(sent.BOOK.one(w.id)); check("a name that is private by now is gone from it", "Watzmann" not in v, v[:600]); privacy.names.write([])
        for i in range(500): sent.BOOK.agent(w, "back", "x" * 9000)
        kept = next(a for a in sent.BOOK.agents if a.id == w.id); check("a job of 500 long answers takes little room, and the page says what is missing", sum(len(x["text"]) for x in kept.rows) <= sent.ROOM and kept.rows[0]["kind"] == "told" and kept.left > 400, (len(kept.rows), kept.left)); t = time.perf_counter(); sent.BOOK.one(w.id); print(f"     opening the fullest one takes {1000 * (time.perf_counter() - t):.0f} ms, one run")
        for i in range(20): sent.BOOK.agent(Fake(id=str(i), name=str(i), private=False, ended=1, model="m", ask=""), "told", "hi")
        check("the last eight are kept", [a.id for a in sent.BOOK.agents] == [str(i) for i in range(12, 20)]); sent.BOOK.forget(time.time() - 600); check("forget the last ten minutes takes them", not sent.BOOK.agents)
    finally: c.close(); web.shutdown(); time.sleep(.3); shutil.rmtree(home, ignore_errors=True)


EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def window():
    import app, bar_test, ctypes, hands, lab_chrome as chrome, native, veil, parts, pc, pins, sent, system, teach
    web = ThreadingHTTPServer(("127.0.0.1", 0), base.Site); threading.Thread(target=web.serve_forever, daemon=True).start(); at = f"http://127.0.0.1:{web.server_port}"; hand = hands.Hands(); p, shop = chrome.start(hand, at + "/shop"); shell, ran = None, [p]; mine = Path(chrome.PROFILE).parent / f"veil-{os.getpid()}"

    def windows(of):
        found, pid = [], native.w.DWORD(); native.u.EnumWindows(native.PROC(lambda h, _: found.append(h) or True), 0)
        return [h for h in found if native.kind(h) == "Chrome_WidgetWin_1" and native.u.IsWindowVisible(native.w.HWND(h)) and (native.u.GetWindowThreadProcessId(native.w.HWND(h), ctypes.byref(pid)), pid.value == of.pid)[1]]
    def begin(exe, name, *more): ran.append(subprocess.Popen([exe, f"--user-data-dir={mine / name}", "--no-first-run", "--no-default-browser-check", "--disable-sync", "--mute-audio", "--disable-component-update", *more], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)); return ran[-1]
    try:
        subprocess.Popen([chrome.CH, "--user-data-dir=" + chrome.PROFILE, "--incognito", at + "/secret"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); until(lambda: len(windows(p)) > 1, 25); dark = next(h for h in windows(p) if h != shop); time.sleep(2)
        home, server, shell = base.app_("veil-window", {p.pid}); parts.NOW["addons"]["use"] = ["lists", "pins", "habits", "reader", "teach", "veil", "privacy"]; s = server.session = app.Session(server.push, server.only, server.logs); d, H, book = s.desktop, s.host, sent.BOOK; time.sleep(1); check("all the parts are up", not H.failed, H.failed)
        HIS = "Enzian|Arnika|Secret garden|Rhododendron"
        def said(front, text, *says): d.front = front; Model.says[:] = says; return s.errand(text, 60)
        def files():
            """All that was written down, and the names of the files."""
            out = ""
            for f in (home / "data").rglob("*"):
                try: out += f.name + (f.read_text("utf-8", "replace") if f.is_file() else "")
                except OSError: until(lambda: not f.exists(), 1)          # one that is just being put in its place
            return out

        # the reader, which is what the mission began with: Chrome's own title says nothing of it
        R = H.reader; R.peek(shop); R.peek(dark); kept = flat(R.places); check("what changed: the normal page is remembered, the private one is not", "Edelweiss" in kept and "Enzian" not in kept, kept[:500])
        r = said(dark, "what changed here", steps(dict(do="page", about="change", ask="what changed"))); check("and he hears why", "I keep nothing from private windows" in r["say"] and "Enzian" not in flat(R.places), r)
        if os.path.exists(EDGE):
            e = begin(EDGE, "edge", "--inprivate", at + "/secret"); hers = until(lambda: windows(e), 25); time.sleep(2); hers = windows(e)[:1]; check("Edge InPrivate as well", hers and book.shut(hers[0]) and "Enzian" not in (R.peek(hers[0]), flat(R.places))[1], hers); subprocess.run(["taskkill", "/F", "/T", "/PID", str(e.pid)], capture_output=True)

        def keeps():
            """Everything else that keeps something or hands it on."""
            press = lambda text: steps(dict(do="click", id=int(re.search(r'\[(\d+)\] button "Pick Arnika', text)[1])), dict(do="done", say="Picked Arnika.", expect=[dict(shows="picked")])); r = said(dark, "pick the Enzian", press); check("a request there works as before", r["status"] == "done", r); check("and nothing of it is in any file", not re.search(HIS, files()), re.findall(f".{{60}}(?:{HIS}).{{60}}", files())[:3])
            d.front = shop; s.terppilot.window = None; a, b = (until(lambda: d.known(h)).read() for h in (shop, dark)); a.memory = b.memory = home / "data/memory"; a.keep_paths([["File", "Edelweiss"]]); b.keep_paths([["File", "Arnika"]]); check("menus: learned at a normal window only", "Edelweiss" in files() and not re.search(HIS, files()), re.findall(HIS, files()))
            def refused(do):
                try: return repr(do())
                except (pc.Trouble, app.Stop) as x: return str(x)
            d.front = dark; w = until(lambda: d.known(dark)).read(); check("a sticky note for this page", "private window" in refused(lambda: H.pins.pointed("page", "page", w))); T = teach.Watch.__new__(teach.Watch); T.host, T.apps = H, {}; check("teach by showing", T.closed(dark) == "a private window" and T.closed(shop) is None, (T.closed(dark), T.closed(shop))); check("what the voice is told is in front", s.front_title() == "a private window", s.front_title())
            out = s.outside; seen = [x["window_id"] for x in out.windows()]; check("other programs do not see it", shop in seen and dark not in seen and "private" in refused(lambda: out.shown(w)), (seen, shop, dark))
            r = said(dark, "tell me when the Enzian is picked twice", steps(dict(do="habit", act="watch", shows="picked twice", what="the Enzian is picked twice")), '{"do":"done","say":"I will."}'); check("a watch there works, and stands in no file", [x.get("private") for x in H.habits.state["watchers"]] == [True] and not re.search(HIS + "|picked twice", files()), (r, H.habits.state["watchers"])); H.habits.take("watchers", list(H.habits.state["watchers"]))
            S = system.System.__new__(system.System); S.kept, S.save, S.host = dict(layouts={}), lambda: None, None; S.windows = lambda: [(shop, 0, 0, "Practice shop"), (dark, 0, 0, "Secret garden")]; S.app = lambda x: "chrome.exe"; S.keep_layout("", "work"); check("a window layout keeps its place and not its title", [x["title"] for x in S.kept["layouts"]["work"]] == ["Practice shop", ""], S.kept)
            said_, box = [], threading.Thread(target=lambda: said_.append(said(dark, "what grows here belongs on my shopping list", steps(dict(do="list", act="add", list="shopping", items=["Arnika"])), '{"do":"answer","say":"I left it."}')), daemon=True); box.start(); q = until(lambda: s.pending, 30); what = q and f"{q['what']}: {q['item']}"; s.answer(False, "click"); box.join(30)
            check("words of the page on a list: he is asked, with those words", what and "Arnika" in what and "private window" in what and not H.lists.items("shopping"), (what, said_))

        js = base.panel(server); text = lambda: js("$('main').innerText"); go = lambda page: (js(f"location.hash='{page}';1"), time.sleep(.6)); shot = lambda name: bar_test.ask(server, window="panel", picture=str(home / f"{name}.png"))
        def up():
            """Is the sticky note there? The words have to be in view for that, and a Chrome that begins to share comes to the front."""
            s.terppilot.window = None
            for _ in range(20):
                native.u.SetWindowPos(native.w.HWND(shop), None, 0, 0, 0, 0, 0x13); pins.k.SetEvent(H.pins.wake)
                if until(lambda: H.pins.showing(), .5): return True
            return False
        def shares():
            """Others see his screen: a Chrome that shares a window of its own."""
            H.lists.home.mkdir(parents=True, exist_ok=True); (H.lists.home / "shopping.txt").write_text("oat milk\n", "utf-8"); H.lists.show(); s.terppilot.window = None; d.front = shop; H.pins.keep([dict(id=1, kind="words", on="Edelweiss", note="Water it", at=1)]); check("before: the sticky note is up", up(), H.pins.notes)
            port = chrome.port(); c = begin(chrome.CH, "share", f"--remote-debugging-port={port}", "--remote-allow-origins=*", "--auto-select-desktop-capture-source=Statement", "--window-position=1100,650", "--window-size=600,350", at + "/bank"); d.only.discard(c.pid); time.sleep(4); had, chrome.PORT = chrome.PORT, port; T = chrome.Tab(next(x for x in chrome.pages() if "/bank" in x["url"])["webSocketDebuggerUrl"]); chrome.PORT = had
            check("control: nothing is shared yet", veil.shown() == [], veil.shown()); T.call("Runtime.evaluate", expression="navigator.mediaDevices.getDisplayMedia({video:true}).then(s=>{window.S=s})", userGesture=True); check("Chrome itself says that it shares", until(lambda: veil.shown() == ["Chrome"], 12), veil.shown()); check("the note is still up as long as nobody told it", up())
            air = H.veil; air.look = lambda: next(iter(veil.shown()), ""); air.turn(); air.turn(); check("the sticky note goes", air.why == "your screen is shared in Chrome" and until(lambda: not H.pins.showing(), 3), (air.why, H.pins.notes))
            go("lists"); H.lists.show(); time.sleep(.5); check("the panel hides the lists and says why", "Hidden while your screen is shared in Chrome" in text() and "oat milk" not in text(), text()); shot("lists"); go("memory"); check("and the memory", "Water it" not in text() and "Hidden while" in text(), text()); go("usage"); check("but not what is not private", "Hidden while" not in text())
            go("lists"); js("[...document.querySelectorAll('button')].find(b=>b.textContent==='Show it anyway').click();1"); time.sleep(.3); check("one click shows it all the same", "oat milk" in text(), text())
            T.js("S.getTracks().forEach(t=>t.stop())"); check("it ends with the sharing", until(lambda: not veil.shown(), 8)); [air.turn() for _ in range(3)]; time.sleep(.4); check("and all of it is back by itself", not air.why and up() and "oat milk" in text(), text()); T.close()

        def sent_():
            """What a background agent was sent, on the page."""
            d.front = shop; j = Fake(id="a1", name="flowers", ask="Find flowers", private=False, ended=None, model="claude-opus-5-5"); book.agent(j, "told", "Job: Find flowers"); book.agent(j, "asked", 'WebFetch: {"url":"https://flowers.example"}', "1"); book.agent(j, "back", "Edelweiss, 4 euros\nmy password is Swordfish7", "1"); book.agent(j, "wrote", "Found one."); book.agent(Fake(id="a2", name="Enzian", ask="Find Enzian", private=True, ended=1, model="claude-opus-5-5"), "told", "Job: Find Enzian")
            go("last"); time.sleep(.8); check("Last request: the agents stand at the end, short", "Background agents" in text() and "flowers" in text() and "2 messages" in text() and "4 euros" not in text() and "Enzian" not in text().split("Background agents\n")[-1], text()[-300:])
            js("document.querySelector('details.agent:last-of-type summary').click();1"); until(lambda: "4 euros" in text(), 5); check("opened: all that it was sent, without the password", all(x in text() for x in ("Job: Find flowers", "https://flowers.example", "4 euros", "Found one.")) and "Swordfish7" not in text(), text()[-900:]); js("$('main').scrollTop=1e6;1"); shot("agents"); check("nothing sticks out", js("$('main').scrollWidth<=$('main').clientWidth"))
        for part in (keeps, shares, sent_):
            try: part()
            except Exception: import traceback; traceback.print_exc(); check(f"{part.__name__} ran", False)
        s.close()
    finally:
        shell and subprocess.run(["taskkill", "/F", "/T", "/PID", str(shell.pid)], capture_output=True)
        [subprocess.run(["taskkill", "/F", "/T", "/PID", str(x.pid)], capture_output=True) for x in ran[1:]]; chrome.stop(); hand.close(); time.sleep(1); shutil.rmtree(chrome.PROFILE, ignore_errors=True); shutil.rmtree(mine, ignore_errors=True)


if __name__ == "__main__":
    for part in dict(window=[window], agent=[agent]).get((sys.argv[1:] or [""])[0], [rules, agent]):
        try: part()
        except Exception: import traceback; traceback.print_exc(); check(f"{part.__name__} ran", False)
    if "soak_test" in sys.modules:
        import contextlib, psutil
        for p in psutil.Process().children(recursive=True):
            with contextlib.suppress(psutil.NoSuchProcess): p.kill()
        shutil.rmtree(sys.modules["soak_test"].OUT, ignore_errors=True)
    print(f"{base.good} good, {base.bad} bad", flush=True); os._exit(bool(base.bad))
