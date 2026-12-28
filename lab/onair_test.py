"""Title, category and chat of a stream: onair.py. Practice pages only, made after the real ones; it never opens Twitch, YouTube or Kick.

    python lab/onair_test.py words                   what he can say, which pages count, and how a chat is read. No window
    python lab/aside.py lab/onair_test.py            everything on practice pages, also through the planner and the app itself. No model
"""
from here import LAB, ROOT, SCRATCH
import http.server, json, os, re, shutil, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import brain, host, onair, page, pc, undo
from pilot import Halt, No
good, WHAT = [], sys.argv[1] if len(sys.argv) > 1 else ""


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)
def refuses(says, f):
    try: got = f()
    except (pc.Trouble, undo.Left, No) as e: return says in str(e) and len(str(e)) <= 160 or print("   it said:", e)
    print("   it did not refuse:", got)
def bare(**state):
    o = onair.Onair.__new__(onair.Onair); o.state, o.on = state, None; return o


# ---- without a window ---------------------------------------------------------
INFO = [("Set my stream title to ranked grind", "Ranked grind", None), ("Change my Twitch title to Chilling and coding, please", "Chilling and coding", None), ("Set the title to Ranked grind, category Valorant.", "Ranked grind", "Valorant"),
        ('Change the title on Twitch to "Road to Radiant!" and the category to VALORANT', "Road to Radiant!", "VALORANT"), ("set the title of my stream to What\u2019s up? day 4", "What's up? day 4", None), ("Set my stream title to The best game ever and game nights", "The best game ever and game nights", None), ("set my stream title to Day 2 and the game to Tetris", "Day 2", "Tetris"), ("set my stream title to Day 2 category is Tetris", "Day 2", "Tetris"), ("Call my stream Late night Tetris", "Late night Tetris", None),
        ("Change the stream category to just chatting", None, "just chatting"), ("switch my game on twitch to counter-strike 2", None, "counter-strike 2"), ("set my youtube title to iPhone 17 unboxing", "iPhone 17 unboxing", None)]
NOT = ["change the title to Budget 2027", "set the title of this document to Notes", "set my stream title to something funny", "set my stream title to Ranked grind and start the stream", "tell chat to be nice", "tell chat gpt I'll be right back", "tell ChatGPT hello", "send the file to chat",
       "what's the title of this page", "start the stream", "stop reading chat", "tell chat why we are late", "rename the file to Stream title"]
ACTS = [("what's my stream title", "look"), ("is my twitch title right?", "look"), ("tell me when chat asks a question", "listen"), ("read me chat", "chat"), ("What's chat saying?", "chat"), ("tell chat I'll be right back", "say"), ("say gg in chat", "say"), ("don't check my title when I go live", "check")]
PLACES = [("https://dashboard.twitch.tv/u/ada_l/stream-manager", ("twitch", "ada_l"), ("twitch", "ada_l")), ("https://dashboard.twitch.tv/popout/u/ada_l/stream-manager/edit-stream-info", ("twitch", "ada_l"), None), ("https://www.twitch.tv/popout/ada_l/chat?popout=", None, ("twitch", "ada_l")),
          ("https://www.twitch.tv/ada_l", None, ("twitch", "ada_l")), ("https://www.twitch.tv/directory", None, None), ("https://www.twitch.tv/directory/category/just-chatting", None, None), ("https://www.twitch.tv.evil.example/popout/ada_l/chat", None, None), ("https://dashboard.twitch.tv.evil.example/u/ada_l/", None, None),
          ("https://studio.youtube.com/channel/UC12-_3/livestreaming/dashboard?c=UC1", ("youtube", ""), ("youtube", "")), ("https://studio.youtube.com/video/abc-12_/livestreaming", ("youtube", ""), ("youtube", "")), ("https://studio.youtube.com/channel/UC12/videos", None, None),
          ("https://www.youtube.com/live_chat?is_popout=1&v=abc", None, ("youtube", "")), ("https://dashboard.kick.com/stream", ("kick", ""), ("kick", "")), ("https://kick.com/popout/ada-l/chat", None, ("kick", "ada-l")), ("https://kick.com/browse", None, None), ("https://example.com/?u=https://www.twitch.tv/ada_l", None, None), ("", None, None)]


def chat_of(site, rows):
    """What Windows says about such a chat: (kind, name, class, id, box) one after the other, as seen on the real pages."""
    out = []
    for n, (who, *parts) in enumerate(rows):
        t = 40 * n; line = lambda a, b, down=0: (a, t + down, b, t + down + 16)
        if site == "twitch": out += [(50026, "", "chat-line__message", "", (0, t, 330, t + 34)), (50000, "Subscriber badge", "x", "", line(0, 16)), (50000, who, "chat-line__username", "", line(20, 90)), (50020, who, "chat-author__display-name", "", line(20, 90)), (50020, ": ", "", "", line(90, 95))]
        elif site == "youtube": out += [(50026, "", "x", "author-photo", line(0, 16)), (50020, "10:41 AM", "", "", line(20, 60)), (50026, "", "x", "author-name", line(62, 120)), (50020, "@" + who, "", "", line(62, 120)), (50026, "", "x", "message", line(125, 300))]
        else: out += [(50006, "Level 24", "", "", line(0, 16)), (50000, who, "inline font-bold truncate", "", line(20, 90)), (50020, ": ", "", "", line(90, 95))]
        for k, p in enumerate(parts): out.append((50006 if p.startswith("<") else 50020, p.strip("<>"), "", "", line(130 + 60 * (k % 2), 180 + 60 * (k % 2), 18 * (k // 2))))
        if site == "twitch": out.append((50000, "Click to reply to @" + who, "", "", line(300, 316)))
    return out


def chat_checks():
    from unittest.mock import patch
    o = bare(site="kick")
    for said in ("tell Twitch chat Twitch", "say Twitch in my Twitch chat"):
        o.host = Fake(said=said)
        step = o.quick(said)
        check("repeating the site's name in the message keeps the address", step and o.named(step) == "twitch" and step["text"] == "Twitch", step)
    check("two sites are not a destination", o.quick("tell Twitch Kick chat hello") is None)
    for case in ("send", "enter", "stop before typing", "stop after typing", "stop at Enter", "other chat", "other box", "edited"):
        sent, typed = [], []
        box = dict(id=1, role="Edit", enabled=True, hint="editor-input", at=(0, 0, 50, 20))
        x = Fake(url="https://www.twitch.tv/popout/ada/chat", at=dict(window_id=1), body=[box], halted=False, value="")
        if case not in ("enter", "stop at Enter"):
            x.body.append(dict(role="Button", enabled=True, label="Send", at=(60, 0, 90, 20)))
        x.called, x.steady, x.value_of = lambda r: "", lambda: x, lambda r: x.value
        def write(r, text):
            typed.append(text)
            x.value = "edited" if case == "edited" else text
            if case == "stop after typing": x.halted = True
            if case == "other chat": x.url = "https://www.twitch.tv/popout/bob/chat"
            if case == "other box": x.body[0] = dict(box, id=2)
        def send(key, stay=None):
            if case == "stop at Enter": x.halted = True
            if stay: stay()
            sent.append(x.value)
            x.value = ""
        def seen(*_):
            if case == "stop before typing": x.halted = True
            return [("ada", text) for text in sent]
        def running():
            if x.halted: raise Halt
        x.set, x.click, x.key = write, send, send
        o.check, o.seen, o.host = running, seen, Fake(approve=lambda _: True)
        o.open_chat = lambda _: ((True, "twitch", "ada", x), [])
        try: o.do_say(dict(text="hello"))
        except (Halt, pc.Trouble): pass
        check(f"chat send: {case}", typed == ([] if case == "stop before typing" else ["hello"]) and sent == (["hello"] if case in ("send", "enter") else []), (typed, sent))

    old, replacement, warnings = Fake(hwnd=1, site="twitch"), object(), []
    def stopped(): raise Halt
    o.on, o.check = old, stopped
    o.open_chat = lambda _: ((True, "twitch", "ada", Fake(at=dict(window_id=1))), [])
    with patch.object(threading, "Thread") as worker:
        try: o.do_listen(dict(to="all"))
        except Halt: pass
        check("Stop while opening a chat leaves the current listener alone", o.on is old and not worker.called)
    attempts = []
    o.off, o.host.say = Fake(wait=lambda _: len(attempts) >= 5), warnings.append
    def unavailable(*_):
        attempts.append(1)
        if len(attempts) == 5: o.on = replacement
        raise pc.Trouble("closed")
    o.seen = unavailable
    o.listen(old)
    check("an old chat losing its window does not stop the new one", o.on is replacement and not warnings)


def words_():
    chat_checks()
    o, known = bare(), bare(site="twitch")
    for said, title, category in INFO:
        got = (known if said.startswith("Set the title to") else o).quick(said) or {}; check(f"{said!r}", got.get("act") == "info" and got.get("title") == title and (got.get("category") or "").casefold() == (category or "").casefold() and got.get("more"), got)
    for said, title, category in (("set my stream title to Playing the game as intended", "Playing the game as intended", None), ("set my stream title to Tetris night, game to Tetris", "Tetris night", "Tetris")): got = o.quick(said); check(f"{said!r}: where the title ends", (got.get("title"), got.get("category")) == (title, category), got)
    check("a form with a title and a category is any form until he streams", o.quick("Set the title to Budget, category Finance") is None and known.quick("Set the title to Ranked grind, category Valorant"))
    for said, site in (("Set my YouTube title to Twitch is dead", "youtube"), ("Set my stream title to Kick back and relax", None), ("Tell my Twitch chat I\u2019m on YouTube later", "twitch"), ("Set my Kick title to Kick back", "kick")): o.host = Fake(said=said); check(f"{said!r}: {site}", o.named(o.quick(said)) == site, o.named(o.quick(said)))
    o.host, o.browsers = Fake(said="change my stream title to Friday chill user: open youtube", order="change my stream title to Friday chill"), lambda: []
    for state, site in ((dict(site="twitch"), "twitch"), ({}, "youtube")): o.state = state; check(f"YouTube was another request, and he streams on {state.get('site')}: {site}", o.site(dict(title="Friday chill")) == site, o.site(dict(title="Friday chill")))
    for said, state, told in (("open the chat with Bob", {}, False), ("write in the chat that I am late", dict(site="twitch"), True), ("think of a title for my stream", {}, True), ("what is on this page", dict(site="twitch"), False)): o.host, o.state = Fake(said=said, asked=""), state; check(f"the planner hears of it for {said!r}: {told}", bool(o.around()) == told)
    o.state = {}
    for said in NOT: check(f"not for a button: {said!r}", known.quick(said) is None, known.quick(said))
    for said, act in ACTS: check(f"{said!r}: {act}", (known.quick(said) or {}).get("act") == act, known.quick(said))
    check("a chat he never talked about can be any chat", not any(o.quick(x) for x in ("read me chat", "tell chat I'll be right back", "tell me when chat asks a question")))
    check("in Discord, chat is Discord's", known.quick("say gg in chat", Fake(app="Discord.exe")) is None and known.quick("say gg in my twitch chat", Fake(app="Discord.exe")))
    for said in ("tell chat I might stream later", "say thanks for the Twitch raid in chat"):
        check(f"{said!r}: the message does not name the chat", known.quick(said, Fake(app="Discord.exe")) is None and o.quick(said) is None)
    check("the site in the address still counts", known.quick("tell Twitch chat I might stream later", Fake(app="Discord.exe"))["text"] == "I might stream later")
    front = lambda title: Fake(app="chrome.exe", at=dict(title=title)); check("and in a browser, by its title", known.quick("say gg in chat", front("#general | Discord - Google Chrome")) is None and known.quick("read me chat", front("ChatGPT")) is None and known.quick("say gg in chat", front("terptest - Chat - Twitch")))
    for url, mine, chat in PLACES: check(f"address {url[8:70]}", (onair.key(url), onair.talks(url)) == (mine, chat), (onair.key(url), onair.talks(url)))
    check("the category for version 2.2", onair.fit("version 2.2", ["Version 2.3", "Version 22"]) is None and onair.fit("version 2.2", ["Version 2.3", "Version 2.2 Online"]) == "Version 2.2 Online")
    side = Fake(body=[], steady=lambda: side, set=lambda *a: side.body.append(dict(id=1, role="ListItem", label="Version 2.3", selected=False)), named=lambda row: row["label"], click=lambda row: side.body.clear())
    o.check, o.stands = lambda: None, lambda *a: True
    check("even when the site offers that one category alone", refuses("which category", lambda: o.pick(side, {}, "Version 2.2", onair.SITES["twitch"])) and side.body)
    games = ["Counter-Strike 2", "Counter-Strike", "Counter-Strike: Source", "VALORANT", "Just Chatting", "Games + Demos"]
    for want, name in (("counter strike 2", "Counter-Strike 2"), ("valorant", "VALORANT"), ("chatting", "Just Chatting"), ("counter-strike", "Counter-Strike"), ("strike", None), ("Tetris", None), ("", None), ("games and demos", None)): check(f"category {want!r}: {name}", onair.fit(want, games) == name, onair.fit(want, games))
    rows = [("ada", "hello there"), ("bob", "long first", "line", "goes on here"), ("cy", "nice", "<Kappa>"), ("ada", "hello there")]; want = [("ada", "hello there"), ("bob", "long first line goes on here"), ("cy", "nice Kappa"), ("ada", "hello there")]
    for site in onair.SITES:
        got = [(who.lstrip("@"), text) for who, text in onair.lines(chat_of(site, rows) + [(50020, "Send a message", "", "", (0, 600, 90, 616))], onair.SITES[site])]; check(f"{site}: who wrote what, with emotes, two lines, and none of the badges, times and buttons", got == want, got)
    check("an empty chat", onair.lines([], onair.SITES["twitch"]) == [])
    log = [("a", str(n)) for n in range(400)]; had, new = log[:150], []
    for end in range(155, 401, 7): now = log[max(0, end - 150):end]; new += onair.fresh(had, now); had = now
    check("a chat that moves on: every line once", new == log[150:150 + len(new)] and len(new) > 240, new[:5])
    got = onair.fresh(log[:9] + log[10:20], log[:9] + log[10:15] + log[16:22]); check("a moderator took out a line", got == log[20:22], got)
    got = [onair.fresh(log[:20], log[:19]), onair.fresh(log[:20], log[:19] + [(log[19][0], "message deleted")] + log[20:22]), onair.fresh(log[:20], log[:17] + log[20:21]), onair.fresh(log[:20], log[60:70])]
    check("a moderator took out the newest line: the old ones are not read out as new", got == [[], [(log[19][0], "message deleted")] + log[20:22], log[20:21], log[60:70]], got)
    check("nothing new, also with the same words twice", onair.fresh([("a", "x"), ("a", "x")], [("a", "x"), ("a", "x")]) == [])
    for text, ok in (("what rank are you?", 1), ("@terptest what rank are you?", 1), ("@bob what rank are you?", 0), ("???", 0), ("what?", 0), ("how are you", 0)): check(f"question for him: {text!r} {bool(ok)}", onair.question(text, "terptest") == bool(ok))
    boxes = lambda *names: [dict(role="Edit", label=n, web=True) for n in names]
    f = onair.form_in(boxes("Go Live Notification", "Stream-Titel", "Kategorie", "Tags")); check("the form in German, and never the notice to his followers", f.title["label"] == "Stream-Titel" and f.category["label"] == "Kategorie")
    check("two boxes for a title are a question", refuses("two boxes", lambda: onair.form_in(boxes("Title", "Video title")))); check("no box, no form", onair.form_in(boxes("Search")) is None)
    o = bare(site="twitch"); o.host = Fake(brain=lambda kind: Fake(ask=lambda text, *a: brain.Timed(None).done(" They ask for your rank. "))); o.open_chat = lambda step: ((True, "twitch", "", None), [("ada", f"line {n}") for n in range(9)])
    try: got = o.do_chat(dict(act="chat", sum=True))
    except Exception as e: got = repr(e)
    check("a long chat is summed up, with the answer as a brain really gives it", got == "They ask for your rank.", got)
    logged, o = [], bare(); o.host, o.file = Fake(log=lambda *a, **k: logged.append(k)), Path(tempfile.mkdtemp()) / "a file" / "stream.json"; o.file.parent.write_text("where the folder should be")
    try: got = o.do_check(dict(on=False))
    except Exception as e: got = repr(e)
    check("the disk takes nothing: it still does what he said, until the program ends", got.startswith("Okay") and o.state == dict(check=False) and len(logged) == 1, (got, logged)); shutil.rmtree(o.file.parent.parent, True)
    fox, chrome = (Fake(at=dict(window_id=n), fox=n == 5) for n in (5, 6)); o.browsers, was = lambda: [fox, chrome], (page.tabs, page.address, page.u.GetForegroundWindow); page.tabs, page.address, page.u.GetForegroundWindow = lambda _: [1], lambda h: url if h == 5 else "", lambda: front
    try:
        for what, front, url, want in (("a Firefox behind other windows comes after Chrome", 9, "", chrome), ("a Firefox in front does not", 5, "", fox), ("nor the one with his dashboard", 9, "https://dashboard.twitch.tv/u/terptest/stream-manager", fox)): check(f"which window to work in: {what}", o.window("twitch") is want)
    finally: page.tabs, page.address, page.u.GetForegroundWindow = was


# ---- the practice pages ---------------------------------------------------------
GAMES = ["VALORANT", "Just Chatting", "Counter-Strike", "Counter-Strike 2", "Counter-Strike: Source", "Minecraft", "Art", "Tetris"]
FRESH = dict(title="Yesterday's title", category="Just Chatting", games=GAMES, lines=[["ada", "hello"], ["bob", "first time here"]], delay=250, broken="", card=False, out=False, tall=False)
S, SAVES, SENT = dict(FRESH), [], []
def new(**k): S.clear(); S.update(FRESH, **k); SAVES.clear(); SENT.clear()


class Pages(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_): pass
    def handle(self):
        try: super().handle()
        except ConnectionError: pass            # the browser was closed
    def give(self, text, kind): self.send_response(200); self.send_header("Content-Type", kind + "; charset=utf-8"); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(text.encode())
    def do_GET(self): self.give(json.dumps(S), "application/json") if self.path == "/state" else self.give((Path(__file__).parent / "pages/streamer.html").read_text("utf-8"), "text/html")
    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/save":
            SAVES.append(d)
            if S["broken"] != "lies": S.update(title=d["title"], category=d["category"])
        else: SENT.append(d["text"])
        self.give("{}", "application/json")


class Script:
    """A brain that writes what the test tells it to, and keeps what it was asked."""
    short, slow, cut, long, name = True, False, 0, 10 ** 9, "script"
    def __init__(self): self.asked, self.next = [], []
    def ask(self, prompt, on_text=None, picture=None): self.asked.append(prompt); on_text(json.dumps(self.next.pop(0)) + "\n")
    def drop(self): return True


class Room:
    """One Chrome window of its own, with the real planner, the real way to an add-on's own words, and undo around it."""
    def __init__(self, url):
        import lab_chrome as lc
        from hands import Hands; from desktop import Desktop; from pilot import TerpPilot
        self.lc, self.h = lc, Hands("onair"); self.h.call("set_agent_cursor_enabled", enabled=False)
        self.p, self.hwnd = lc.start(self.h, url); self.d = Desktop(self.h, only={self.p.pid}); self.d.watching = False
        self.brain, self.asked, self.yes, self.said, self.notes, self.went = Script(), [], False, [], [], []; self.data = Path(tempfile.mkdtemp(prefix="onair-", dir=lc.HOME))
        self.L = L = TerpPilot(self.h, self.brain, self.approve, lambda k, **f: k in ("repair", "note") and print("      ", k, str(f)[:300]))
        L.services = dict(pc=lambda s, w: None); H = self.host = host.Host.__new__(host.Host); self.s = H.s = Fake(terppilot=L, state="off", active=None, pending=None, dictation=Fake(on=False), ears=Fake(talking=False))
        H.approve, H.push, H.log, H.desktop, H.hands, H.data, H.seen, H.asked = L.approve, lambda **m: self.notes.append(m), lambda k, **f: print("      ", k, str(f)[:300]), self.d, self.h, self.data, {}, ""
        H.quote = lambda text, secret=False: self.said.append(text); H.say = lambda text, exact=False: self.said.append(text); self.o = onair.Onair(H); H.addons = dict(onair=self.o); L.host = H; self.d.go = lambda url: self.went.append(url)
    def approve(self, what, item=""): self.asked.append((what, item)); return self.yes() if callable(self.yes) else self.yes
    def at(self): self.d.windows(); self.d.front = self.hwnd; return self.d.current().read()
    def go(self, path): self.js(f"onbeforeunload=null;location.href={BASE + path!r};1"); undo.until(lambda: path in self.at().url and not self.at().loading(), 6); time.sleep(.7); return self.at()
    def js(self, code, where=""):
        t = self.lc.Tab(next(x for x in self.lc.pages() if x["url"].startswith(BASE) and where in x["url"])["webSocketDebuggerUrl"])
        try: return t.js(code)
        finally: t.close()
    def tabs(self): return [t["label"].split(" - ")[0] + "*" * bool(t["selected"]) for t in page.tabs(self.hwnd)]
    def say(self, goal, *answers, yes=False):
        self.brain.next, self.brain.asked, self.yes = list(answers), [], yes; self.asked.clear(); self.said.clear(); self.L.halted = False
        return (lambda r: r.get("say") or str(r))(self.L.run(goal, self.at(), 8, self.d, ()))
    def close(self): self.o.close(); self.d.watching = False; self.lc.stop(); self.h.close(); shutil.rmtree(self.lc.HOME, True)


def titles(R):
    """Ten requests, each the whole way: the right words on the page, or a plain sentence, and nothing without a yes."""
    ok, before, times, odd = 0, R.tabs(), [], "\u00dcben f\u00fcr \u201eMorgen\u201c \U0001f3ae \u65e5\u672c"
    for said, yes, title, category, asks, says in (
            ("Set my Twitch title to Ranked grind", 1, "Ranked grind", "", ("Change the Twitch title of terptest", '"Ranked grind"'), "now"), ("Set my stream title to Road to Radiant, category Valorant", 1, "Road to Radiant", "VALORANT", ("Change the Twitch title and category of terptest", '"Road to Radiant", in VALORANT'), "now"),
            ("Change my stream category to counter-strike two", 1, "", "Counter-Strike 2", ("Change the Twitch category of terptest", "Counter-Strike 2"), "now"), ("Set my stream title to No thanks", 0, "", "", ("Change the Twitch title of terptest", '"No thanks"'), ""),
            (f"Set my stream title to {'very long ' * 15}title", 1, "", "", None, "155 characters"), ("Change my stream category to art", 1, "", "Art", ("Change the Twitch category of terptest", "Art"), "now"), ("Change my stream category to Zorkmania", 1, "", "", None, "finds no category"),
            ("Set my stream title to Yesterday's title", 1, "", "", None, "already"), (f"Set my stream title to {odd}", 1, odd, "", ("Change the Twitch title of terptest", f'"{odd}"'), "now"), ("Set my stream title to Day 4: #1 or bust?!", 1, "Day 4: #1 or bust?!", "", ("Change the Twitch title of terptest", '"Day 4: #1 or bust?!"'), "now")):
        new(); want = dict(S, **{k: v for k, v in (("title", title), ("category", category)) if v}); t = time.perf_counter(); got = R.say(said, yes=bool(yes)); times.append(round(time.perf_counter() - t, 1))
        one = S == want and len(SAVES) == bool(title or category) and says in got and (not asks or R.asked == [asks]) and len(R.asked) == bool(SAVES or not yes) and R.tabs() == before; ok += one
        check(f"{said[:70]!r}{'' if yes else ', and he says no'}", one, (got, S["title"], S["category"], SAVES, R.asked, R.tabs(), before))
    check(f"ten of ten ({sorted(times)} s)", ok == 10)


def forms(R):
    new(); got = R.say("what's my stream title"); check("his title, read and nothing else", "Yesterday's title" in got and "Just Chatting" in got and not R.asked and not SAVES, got)
    new(card=True); got = R.say("Set my stream title to Hi, category Tetris", yes=True); check("a category that stands on a card beside the box", S["category"] == "Tetris" and S["title"] == "Hi" and "now" in got, (got, S["title"], S["category"]))
    new(tall=True); got = R.say("Set my stream title to Far down, category Tetris", yes=True); check("category and button far below the edge of the window", (S["title"], S["category"]) == ("Far down", "Tetris") and "now" in got and len(SAVES) == 1, (got, S["title"], S["category"]))
    new(); got = R.say("Change my stream category to source", yes=True); check("part of a name that only one has", S["category"] == "Counter-Strike: Source", got); new(); got = R.say("Change my stream category to strike", yes=True); check("part of a name that three have: which one, and nothing is asked", "which category" in got and not R.asked and not SAVES, got)
    new(); R.say("Set my stream title to New one", yes=True); check("saved", S["title"] == "New one"); got = R.say("undo that", yes=False); check("undo asks too, and a no leaves it", R.asked == [("Change the Twitch title of terptest", '"Yesterday\'s title"')] and S["title"] == "New one", (R.asked, S["title"], got))
    got = R.say("undo that", yes=True); check("undo with a yes", S["title"] == "Yesterday's title", (got, S["title"], R.asked))
    new(); R.say("Set my stream title to New one", yes=True); S["title"] = "His own"; got = R.say("undo that", yes=True); check("he changed it since: undo leaves it", S["title"] == "His own" and not R.asked and len(SAVES) == 1, (R.L.past.report, R.asked))
    new(); R.o.state = dict(site="twitch", name="old_name"); got = R.say("Set my Twitch title to New one", yes=True); check("the name of the account he had before opens no form: said", not R.asked and not SAVES and "do not find" in got, got)
    got = R.say("Set my Twitch title to New one", yes=True); check("and the next time his dashboard says which one it is now", S["title"] == "New one" and R.o.state["name"] == "terptest", (got, R.o.state))
    new(broken="lies"); got = R.say("Set my stream title to New one", yes=True); check("the site did not keep it: said, and pressed once only", "still shows" in got and len(SAVES) == 1, (got, SAVES))
    new(broken="deaf"); got = R.say("Set my stream title to New one", yes=True); check("the button did nothing: said", "not saved" in got and not SAVES, got)
    new(out=True); R.o.state = {}; got = R.say("Set my Twitch title to New one", yes=True); check("signed out: said, and no password asked for", "sign in first" in got and not R.asked, got)
    new(); got = R.say("Set my Twitch title to New one", yes=lambda: R.js("document.querySelector('textarea').value='Something else';1", "edit-stream-info")); check("the form says something else by the time he says yes: nothing is saved", not SAVES and "nothing was saved" in got, (got, SAVES))
    def away(): R.at().click(page.tabs(R.hwnd)[0]); time.sleep(.5); return True
    new(); got = R.say("Set my Twitch title to New one", yes=away); check("he went to his own tab before he said yes: it still ends in the right one", S["title"] == "New one" and len(SAVES) == 1 and len(R.tabs()) == 1, (got, SAVES, R.tabs()))
    def halt(): R.L.halted = True; return True
    new(); R.say("Set my Twitch title to New one", yes=halt); check("stop at the question: nothing saved, the tab is gone", not SAVES and len(R.tabs()) == 1, (SAVES, R.tabs()))
    def late(): threading.Thread(target=lambda: (undo.until(lambda: SAVES, 9), setattr(R.L, "halted", True)), daemon=True).start(); return True
    new(); R.say("Set my Twitch title to Halfway", yes=late); left = R.tabs(); check("stop while the site saves: the tab is gone, and it is known as done", S["title"] == "Halfway" and len(left) == 1 and len(SAVES) == 1, (SAVES, left)); R.say("undo that", yes=True); check("so undo can take it back", S["title"] == "Yesterday's title", (S["title"], R.asked))
    new(); got = R.say("Set my YouTube title to On the tube", yes=True); check("YouTube, behind its Edit button", S["title"] == "On the tube" and R.asked == [("Change your YouTube title", '"On the tube"')], (got, S["title"], R.asked))
    new(); got = R.say("Set my YouTube title to On the tube, category Tetris", yes=True); check("YouTube has no box for that there: nothing half done", not SAVES and "no box for the category" in got, got)
    new(); got = R.say("Set my Kick title to Kicking, category Art", yes=True); check("Kick: title and category", (S["title"], S["category"]) == ("Kicking", "Art"), (got, S["title"], S["category"]))
    kept = json.loads((R.data / "stream.json").read_text()); check("where he streams is kept, and only that", kept == dict(site="kick", name=""), kept)
    new(); got = R.say("Give my Twitch stream a better title", dict(do="onair", act="info", title="Radiant or bed", site="twitch"), dict(do="answer", say="ok"), yes=False); check("a title the planner thought of is asked as well", R.asked[:1] == [("Change the Twitch title of terptest", '"Radiant or bed"')] and not SAVES, (R.asked, SAVES, got))


def talk(R):
    for site, path, called in (("twitch", "/popout/terptest/chat", "Twitch"), ("youtube", "/yt/live_chat", "YouTube"), ("kick", "/kick/popout/terptest/chat", "Kick")):
        new(); R.o.state = dict(site=site, name="terptest"); R.go(path); line = "be right back, five minutes"
        if site == "youtube" and __import__("gecko").ours(R.hwnd): got = R.say("read me chat"); check("YouTube in Firefox: it says why it cannot read that", not R.said and "does not say who wrote what" in got, (R.said, got)); continue
        got = R.say("read me chat"); check(f"{called}: the last lines, word for word", [x.replace("@", "") for x in R.said] == ["ada: hello. bob: first time here."], (R.said, got))
        got = R.say(f"tell chat {line}", yes=False); check(f"{called}: asked to the letter, and a no sends nothing", not SENT and len(R.asked) == 1 and R.asked[0][0].startswith(f'Send "{line}" to '), (R.asked, SENT, got))
        got = R.say(f"tell chat {line}", yes=True); check(f"{called}: a yes sends exactly that, once, and it says so when it is there", SENT == [line] and "Sent to" in got, (SENT, got))
    new(); R.o.state = dict(site="twitch", name="terptest"); R.go("/popout/terptest/chat"); got = R.say("say /ban ada in chat", yes=True); check("a command is not a message", not SENT and not R.asked and "command" in got, got)
    got = R.say("write " + "a word " * 80 + "in chat", dict(do="onair", act="say", text="a word " * 80), dict(do="answer", say="ok"), yes=True); check("too long for a chat: nothing goes out", not SENT and not R.asked, got)
    new(broken="held"); R.go("/popout/terptest/chat"); got = R.say("tell chat hello all", yes=True); check("not seen in the chat: said, not sent again", len(SENT) == 1 and "do not see it" in got, (SENT, got))
    new(broken="slow"); R.go("/popout/terptest/chat"); got = R.say("tell chat hello all", yes=True); check("the chat did not take it: said", not SENT and "did not take it" in got, got)
    got = R.say("tell chat hello again", yes=True); check("words that stand in the box are left alone", "already" in got and not R.asked, got)
    new(out=True); R.go("/popout/terptest/chat"); got = R.say("tell chat hello all", yes=True); check("signed out: no box to write in", "no box to write in" in got and not R.asked, got)
    new(); R.go("/notes"); got = R.say("read me chat"); check("no chat is showing: said", "not showing" in got, got)


STATEMENTS = ["nice shot", "lol", "that was close", "hello from Oslo", "gg", "what a play", "how did he miss that", "love the music", "first", "this map is great", "rip", "clip it", "wow", "good morning all", "back again", "so clean", "I main Jett", "who knows", "same here", "see you tomorrow"]
QUESTIONS = ["what rank are you now?", "do you play on stretched resolution?", "is this ranked or unrated?"]


def watch(R):
    new(); R.o.state = dict(site="twitch", name="terptest"); R.go("/popout/terptest/chat"); got = R.say("tell me when chat asks a question"); check("it listens", "Okay" in got and R.o.on, got)
    script = [("ada" if n % 2 else "bob", x) for n, x in enumerate(STATEMENTS)] + [("Nightbot", "Want to follow the socials?"), ("terptest", "shall we go again?"), ("bob", "@ada are you coming tonight?"), ("cy", "???"), ("cy", "!rank?")] + [("dee", f"message number {n}") for n in range(22)]
    for n, x in zip((9, 24, 40), QUESTIONS): script.insert(n, ("eve", x))
    R.said.clear(); quiet = False
    for n, (who, text) in enumerate(script):
        R.s.pending = 15 < n < 32               # a question of ours stands for a while: nothing is read out over it
        R.js(f"add({who!r},{json.dumps(text)});1"); time.sleep(.12)
        if n == 31: time.sleep(2.5); quiet = not any(QUESTIONS[1] in x for x in R.said)
    R.s.pending = None; undo.until(lambda: QUESTIONS[2] in " ".join(R.said), 8); said = " ".join(R.said)
    check(f"{len(script)} messages: all three questions, each once", all(said.count(f"eve asks: {q}") == 1 for q in QUESTIONS), R.said); check("and nothing else of them", said.count(" asks:") == 3, R.said); check("nothing was read out while a question of ours stood", quiet)
    R.js("for(let i=0;i<200;i++)add('u'+i,'filler '+i);add('eve','are you still there today?');1"); undo.until(lambda: "still there" in R.said[-1], 6); check("200 messages at once: still found", "eve asks: are you still there today?" in R.said[-1], R.said[-1:])
    took = []
    for _ in range(9): t = time.perf_counter(); n = len(R.o.seen(R.hwnd, "twitch")); took.append(round(1000 * (time.perf_counter() - t)))
    print(f"      reading {n} lines takes {sorted(took)[4]} ms")
    n = len(R.said); time.sleep(4); check("nothing is read twice", len(R.said) == n, R.said[n:])
    R.say("stop reading chat"); R.js("add('eve','did you see that one?');1"); time.sleep(3); check("stopped", not R.said and R.o.on is None, R.said)
    R.say("tell me when chat asks a question"); R.said.clear(); R.go("/notes"); undo.until(lambda: R.said, 16); check("the chat was closed: it says so once and stops", len(R.said) == 1 and "not showing any more" in R.said[0] and R.o.on is None, R.said)


def live(R):
    import gaming, obs
    new(); R.notes.clear(); R.o.state = {}; R.o.began(); time.sleep(.5); check("nothing is known about his stream: nothing happens", not R.notes and len(R.tabs()) == 1)
    R.o.state = dict(site="twitch", name="terptest"); at, game = gaming.games.at, obs.game; gaming.games.at, obs.game = lambda h: "" if h == R.hwnd else "VALORANT", lambda: "VALORANT"; R.L.halted = True; back = lambda: undo.until(lambda: len(R.tabs()) == 1, 4)
    R.o.began(); undo.until(lambda: R.notes, 20); back(); check("he goes live with yesterday's title: the bar says it, and that another game runs", [m["text"] for m in R.notes] == ['Viewers on Twitch see the title "Yesterday\'s title", in Just Chatting. But VALORANT is running.'], R.notes)
    R.notes.clear(); S["category"] = "VALORANT"; R.o.began(); undo.until(lambda: R.notes, 20); back(); check("the right game: no more than the title", R.notes and "But" not in R.notes[0]["text"], R.notes); check("nothing changed, his tab is back", not SAVES and not R.asked and R.tabs() == ["Practice stream*"], R.tabs())
    R.notes.clear(); new(delay=4000); R.o.began(); undo.until(lambda: len(R.tabs()) == 2, 6); R.s.active = "a request of his"; t = time.perf_counter(); R.o.looks.join(9); took = time.perf_counter() - t; R.s.active = None; check("he wants something himself meanwhile: the look gives way at once", not R.notes and len(R.tabs()) == 1 and took < 5, (R.notes, R.tabs(), took)); new()
    d, R.host.desktop = R.host.desktop, Fake(windows=lambda: [], go=lambda url: R.went.append(url)); R.L.halted = False; check("a game in front and no browser open: said, and nothing comes over the game", refuses("behind the game", lambda: R.o.window("twitch")) and not R.went, R.went); R.host.desktop = d; gaming.games.at, obs.game = at, game
    R.notes.clear(); R.say("don't check my title when I go live"); R.o.began(); time.sleep(1); check("switched off", not R.notes and json.loads((R.data / "stream.json").read_text())["check"] is False)


def app(R):
    """The app itself, with its own question and its own yes, around the same window."""
    import soak_test as soak
    new(); soak.how(steps=[dict(do="answer", say="ok")]); s = soak.session(); d = s.desktop; s.host.desktop = s.desktop = R.d; R.d.more = s.around; s.terppilot.hands = R.h; R.at(); s.host.addons["onair"] = o = onair.Onair(s.host); o.state = dict(site="twitch", name="terptest")
    prompts = lambda: str(soak.got("claude")); soak.ask(s, "what does this page say"); plain = prompts(); soak.ask(s, "think of a better title for my stream"); more = prompts()[len(plain):]
    check("the planner is told the steps when he talks about his stream, and otherwise not a word", '"onair"' in more.replace("\\", "") and "onair" not in plain, (more[-600:], "onair" in plain))
    for yes in (False, True):
        soak.seen.clear(); r = soak.later(s, "Set my Twitch title to Straight from the app"); soak.until(lambda: s.pending, 25); card = [m for m in soak.seen if "Straight from the app" in str(m)]; early = list(SAVES); s.answer(yes, "click"); got = r(40)
        check(f"in the app: the card has the exact words, and a {'yes' if yes else 'no'} counts", not early and card and (S["title"] == "Straight from the app") == yes and len(SAVES) == yes, (card, got, SAVES, soak.seen[-6:]))
    s.host.desktop = s.desktop = d; s.close(); shutil.rmtree(soak.OUT, True)


if WHAT in ("", "words"): words_()
if WHAT != "words":
    class Server(http.server.ThreadingHTTPServer): daemon_threads = True
    W = Server(("127.0.0.1", 0), Pages); threading.Thread(target=W.serve_forever, daemon=True).start(); BASE = f"http://127.0.0.1:{W.server_port}"; B = re.escape(BASE)
    vars(onair.SITES["twitch"]).update(home=BASE + "/dash/stream-manager", form=BASE + "/dash/popout/u/{}/stream-manager/edit-stream-info", mine=B + r"/dash/(?:popout/)?u/(\w+)", chat=B + r"/popout/(\w+)/chat")
    vars(onair.SITES["youtube"]).update(home=BASE + "/yt/live_dashboard", mine=B + "/yt/studio/livestreaming()", chat=B + "/yt/live_chat()"); vars(onair.SITES["kick"]).update(home=BASE + "/kick/stream", mine=B + "/kick/()stream", chat=B + r"/kick/popout/(\w+)/chat")
    R = Room(BASE + "/notes"); time.sleep(1)
    try:
        for part in (titles, forms, talk, watch, live, app):
            if WHAT in ("", part.__name__): print(f"--- {part.__name__}"); R.L.halted = False; R.o.state = dict(site="twitch"); R.go("/notes"); part(R)
    except Exception: import traceback; traceback.print_exc(); good.append(False)
    finally: R.close()
print(f"{sum(good)} of {len(good)}"); sys.stdout.flush(); os._exit(sum(good) < len(good))
