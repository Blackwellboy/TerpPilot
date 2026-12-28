"""What stands behind the panel's buttons, without a window: which old requests can be done again word for word, a question that is put into the bar once more, and what a new window is told first.
    python lab/panel_test.py"""
from here import LAB, ROOT, SCRATCH
import asyncio, json, os, re, shutil, sys, threading, time, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import app, habits, media, pc, privacy, workers
OUT = Path(SCRATCH + "/panel-test"); shutil.rmtree(OUT, ignore_errors=True); OUT.mkdir(parents=True)
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


def until(ok, wait=5):
    end = time.time() + wait
    while time.time() < end and not ok(): time.sleep(.005)
    return ok()


class Quiet(app.Session):
    """The real asking and answering, without a voice, a window or a model."""
    def __init__(self):
        self.asking, self.pending, self.state, self.mode, self.sent, self.terppilot = threading.Lock(), None, "idle", "", [], types.SimpleNamespace(card=None, window=None)
        self.data, self.answered, self.alone, self.outside = OUT, 0.0, False, types.SimpleNamespace(now=types.SimpleNamespace(who="Codex"), about=lambda job: "Made by OpenAI")
    def push(self, **m): self.sent.append(m)
    def log(self, *_, **__): pass
    def speak(self, text): pass


def ask(s, *a):
    got = []; t = threading.Thread(target=lambda: got.append(s.approve(*a)), daemon=True); t.start(); return t, got


def rows():
    line = lambda kind, **f: json.dumps(dict(at=time.time(), kind=kind, **privacy.clean(f))) + "\n"
    long = "send Priya on Discord that five mats is fine and that I am bringing the blue ones, but do not say anything about the price"
    said = [dict(goal="scroll down"), dict(goal=long[:80], whole=long), dict(goal=long[:80]), dict(goal="my password is hunter2hunter, type it"), dict(goal="x" * 80, whole="x" * 5000), dict(goal="yes, go ahead"), dict(goal=long[:80], whole=long + ", my password is hunter2hunter")]
    (OUT / "a.jsonl").write_text("".join(line("result", status="done", say="Done.", ms=9) + line("trace", way="brain", **t) for t in said), "utf-8")
    got = app.Server.history(types.SimpleNamespace(logs=OUT))[::-1]
    check("a short request can be done again", got[0]["again"] is True, got[0])
    check("a long one is there in full, and so is its end", got[1]["again"] is True and got[1]["goal"] == long, got[1])
    check("one of which only the beginning was kept cannot: the end may turn it around", got[2]["again"] is False, got[2])
    check("one with something private taken out cannot", got[3]["again"] is False and "hunter2" not in json.dumps(got[3]), got[3])
    check("one that is longer than what can be typed cannot", got[4]["again"] is False)
    check("an old yes cannot: it was the answer to something else", got[5]["again"] is None, got[5])
    check("what is private is taken out of the long form too", got[6]["again"] is False and "hunter2" not in json.dumps(got[6]), got[6])

    s, p, ran = Quiet(), app.undo.Past(), []
    s.terppilot.past = p; server = types.SimpleNamespace(session=s, logs=OUT, history=lambda: got, push=s.push)
    back = lambda: ran.append(True)
    p.begin(); p.add("sound", "older", back); p.begin(); p.add("text", "private", back).at -= app.undo.AGE
    p.add("files", "private rename", back); p.add("mail", "private message sent"); p.add("private", "", back, waits=back, settle=back)
    app.Server.asks(server, dict(t="history")); until(lambda: s.sent)
    preview = s.sent[0].get("preview") or {}
    check("History previews only the last request, without names or trying any step", preview.get("text") == "Undo can try to restore files. Undo leaves mail alone. Time has run out for text. I am unsure about other steps." and preview["until"] > time.time() and not ran and len(p.done) == 5, preview)
    p.begin(); p.add("note", "", back).at -= app.undo.AGE; s.sent.clear()
    app.Server.asks(server, dict(t="history")); until(lambda: s.sent)
    check("an expired request never shows the older one instead", not s.sent[0].get("preview") and not ran)
    p.begin(); p.add("went", "private tab", back); p.add("went", "private page", back)
    check("going from page to page was the whole request, so Undo can try to go back", (p.preview() or {}).get("text") == "Undo can try to restore where you were." and not ran)


def history_order():
    """A slow panel read must not replace newer answers or put forgotten ones back."""
    for case in ("reply", "forgotten", "new session", "forget without refresh"):
        started, resume = threading.Event(), threading.Event()
        s, sent, slow = Quiet(), [], []
        def first():
            slow.append(threading.current_thread())
            started.set()
            if not resume.wait(5):
                raise TimeoutError("History fixture did not release its first read")
            return [dict(say="old")]
        server = types.SimpleNamespace(session=s, logs=OUT, history=first, push=lambda **m: sent.append(m))
        app.Server.asks(server, dict(t="history"))
        try:
            assert started.wait(5)
            want = []
            if case in ("reply", "forgotten"):
                want = [[dict(say="new")] if case == "reply" else []]
                server.history = lambda: want[0]
                app.Server.asks(server, dict(t="history"))
                assert until(lambda: sent)
            elif case == "new session":
                server.session = Quiet()
            else:
                s.history_revision = object()
        finally:
            resume.set()
        slow[0].join(5)
        check("Latest History only: " + case, not slow[0].is_alive() and [m["rows"] for m in sent] == want, sent)


def speech_retry():
    """Let a new answer or Forget arrive while narration catches up to a voice retry."""
    from unittest.mock import patch
    for case in ("current", "another", "same words", "forgotten", "new question", "call ended", "reconnected"):
        s = app.Session.__new__(app.Session)
        heard = []
        s.active, s.mode, s.state, s.lastly = None, False, "live", "old"
        s.voice, s.host = types.SimpleNamespace(say=heard.append), object()
        s.log = lambda *a, **k: None
        s.aside = lambda: False
        s.last = old = ("old", 1.)
        newer = ("old" if case == "same words" else "new", 2.)

        def catch_up(*args, **kwargs):
            if case in ("another", "same words"):
                s.last, s.lastly = newer, newer[0]
            elif case == "forgotten":
                s.last, s.lastly = None, ""
            elif case == "new question":
                s.active = "next"
            elif case == "call ended":
                s.state = "idle"
            elif case == "reconnected":
                s.speech_cut += 1

        with patch.object(app.door, "ask", catch_up), patch.object(app.access, "reads", lambda: False), \
                patch.object(app.tongue, "say", lambda x: x), patch.object(app.silent, "typed", lambda x: x):
            s.tell_again()
            check("Speech retry: " + case, heard == (["old"] if case == "current" else []), heard)
            if case in ("another", "same words"):
                check("The new answer owns its own retry", s.last is newer and s.lastly == newer[0])
            if case == "forgotten":
                check("Forgotten words stay forgotten", not s.lastly and s.last is None)


def cut_lines():
    """Copied from a page or a document, a text can have line ends in it that are none in the file."""
    logs = OUT / "cut"; logs.mkdir(); said = ["find a\u2028b", "find a\u0085b", "find a\u20285\u2028b", "open weather"]; line = lambda kind, **f: json.dumps(dict(at=time.time(), kind=kind, **f), ensure_ascii=False) + "\n"
    (logs / "a.jsonl").write_text("".join(line("result", status="done", say="Done.", ms=9) + line("trace", goal=g, way="brain") for g in said), "utf-8")
    try: got = [x["goal"] for x in app.Server.history(types.SimpleNamespace(logs=logs))][::-1]
    except Exception as e: got = repr(e)
    check("a request with another kind of line end in it is in the history, and does not take the list with it", got == said, got)


def order():
    """What he typed on a day is in one file, and each call in its own."""
    logs = OUT / "order"; logs.mkdir(); day, base = time.strftime("%Y-%m-%d"), time.time() - 600
    line = lambda at, kind, **f: json.dumps(dict(at=base + at, kind=kind, **f)) + "\n"
    ran = lambda at, goal: line(at, "step", text="Did " + goal, ok=True) + line(at + 1, "result", status="done", say="Done.", ms=9) + line(at + 1, "trace", goal=goal, way="brain")
    (logs / f"{day}_typed.jsonl").write_text(ran(0, "open one") + line(30, "step", text="Began four", ok=True) + ran(200, "open five"), "utf-8")
    (logs / f"{day}_100000.jsonl").write_text(ran(10, "open two") + ran(20, "open three") + line(40, "step", text="Did open four", ok=True) + line(41, "result", status="done", say="Done.", ms=11000) + line(41, "trace", goal="open four", way="brain"), "utf-8")
    (logs / f"{day}_090000.jsonl").write_text(line(-300, "step", text="Did what was never finished", ok=True), "utf-8")
    got = app.Server.history(types.SimpleNamespace(logs=logs)); seen = [(x["goal"], [s["text"] for s in x["steps"]]) for x in got]
    check("typed and spoken requests of one day stand in the order in which he asked, the newest first", [g for g, _ in seen] == ["open five", "open four", "open three", "open two", "open one"], seen)
    check("one that was typed before a call and ended in it has all its steps, and the next one has only its own", dict(seen)["open four"] == ["Began four", "Did open four"] and dict(seen)["open five"] == ["Did open five"], seen)
    check("TerpPilot was closed in the middle of a request: its steps do not stand under the first one after that", dict(seen)["open one"] == ["Did open one"], seen)


def answers():
    s = Quiet(); of = ("Run this on your PC", "npm install"); t, got = ask(s, *of); until(lambda: s.pending); shown = list(s.sent); first = s.pending
    check("Answer: the same question, word for word, once more", s.ask_again(of) is True and s.sent[-1] == dict(shown[0], again=True), s.sent)
    check("and that is no yes", t.is_alive() and s.pending is first and not first["done"].is_set())
    s.answer(False, "click"); t.join(3); check("a no is a no", got == [False]); n = len(s.sent); check("nothing is shown when nothing is asked", s.ask_again(of) is True and len(s.sent) == n)
    s.terppilot.card = dict(what="Press Send", again="yes"); t, got = ask(s, "Press Send", ""); until(lambda: s.sent[-1]["t"] == "hold"); check("a question put anew because the window changed: the bar does not take the keyboard for it", "again" not in s.sent[-1] and "changed" in s.pending["question"], s.sent[-1])
    check("and Answer brings that one up as well", s.ask_again(("Press Send", "")) is True and s.sent[-1]["again"] is True, s.sent[-1]); s.answer(False, "click"); t.join(3); s.terppilot.card = None
    a, got = ask(s, "Press Send", "", "Codex"); until(lambda: s.pending); b, mine = ask(s, *of)
    check("somebody else asked first: that question comes up, and the button says so", s.ask_again(of) is False and s.sent[-1]["who"] == "Codex" and s.sent[-1]["what"] == "Press Send", s.sent[-1]); check("with who is behind it, as the first time", s.sent[-1]["by"] == "Made by OpenAI", s.sent[-1])
    s.answer(True, "click"); a.join(3); until(lambda: s.pending); check("the yes was for that one only", got == [True] and not mine and s.pending["of"] == of); s.answer(False, "click"); b.join(3); check("and the agent's got its own answer", mine == [False])
    # clicked in the very moment it is answered: a card that nobody waits for must not stay in the bar
    late = 0
    for i in range(150):
        s.sent.clear(); t, got = ask(s, *of); until(lambda: s.pending); on = True
        def hammer():
            while on: s.ask_again(of)
        h = threading.Thread(target=hammer); h.start(); s.answer(True, "click"); t.join(3); on = False; h.join(3); late += s.sent[-1]["t"] != "held"
    check("answered in the same moment: the card is gone, 150 times", late == 0, late)


def again():
    """The bar lost its connection while something waited for him to do his part."""
    s = Quiet(); s.showing, s.active, turn = threading.RLock(), None, types.SimpleNamespace(say="Sign in, then I go on"); part = types.SimpleNamespace(turn=turn); s.host = types.SimpleNamespace(addons=dict(handover=part), log=lambda *a, **k: None)
    s.back_again(); check("it still waits: the bar hears of it again", s.sent == [dict(t="turn", text=turn.say)], s.sent); part.turn = None; s.sent.clear(); s.back_again(); check("it is over: nothing brings it back", s.sent == [], s.sent)
    part.turn = turn
    def push(**m): s.sent.append(m); part.turn = None
    s.push = push; s.back_again(); check("over in that very moment: the last word is that it is over", [m["text"] for m in s.sent] == [turn.say, ""], s.sent)
    bar = (Path(app.__file__).parent / "ui/capsule.html").read_text("utf-8"); check("and the bar forgets it with the connection", re.search(r"ws\.onclose=[^\n]+?\byours=''[^\n]+?paint\(\)", bar))
    check("Silent closes the sound, and nothing touches it afterwards", re.search(r"function silence\(m\)[^\n]+clearTimeout\(nap\);if\(ctx\)\{ctx\.close\(\);ctx=null", bar))


def jobs():
    """The buttons, as the panel sends them, down to the agent and the video job themselves."""
    workers.WORK = OUT / "work"; workers.Workers.ready = lambda team: None; s = Quiet()
    host = types.SimpleNamespace(push=s.push, approve=s.approve, log=s.log, s=s, data=OUT, said="", addons={}); host.again = lambda job: app.Host.again(host, job)
    team = workers.Workers(host); w = team.add("Invoices", "tidy them"); w.state = "working"; got = []; t = threading.Thread(target=lambda: got.append(w.ask_him("Run this on your PC", "npm install")), daemon=True); t.start(); until(lambda: s.pending)
    check("a waiting agent says what it wants", w.fields()["state"] == "needs_you" and w.fields()["step"] == "Run this on your PC: npm install" and w.fields()["at"] > 1e12, w.fields())
    s.sent.clear(); team.clicked(dict(t="work", do="answer", id=w.id)); held = [m for m in s.sent if m["t"] == "hold"]
    check("Answer on it: its question is in the bar, and it still waits", len(held) == 1 and held[0]["item"] == "npm install" and w.state == "needs_you" and not got, s.sent)
    s.answer(True, "click"); t.join(3); check("after the yes it works on", got == [True] and w.state == "working", w.state); s.sent.clear(); team.clicked(dict(t="work", do="answer", id=w.id)); check("Answer on one that asks nothing does nothing", not s.sent, s.sent)
    first, _ = ask(s, "Press Send", "", "Codex"); until(lambda: s.pending); w2 = threading.Thread(target=lambda: w.ask_him("Run this on your PC", "del x"), daemon=True); w2.start(); until(lambda: w.state == "needs_you"); s.sent.clear(); team.clicked(dict(t="work", do="answer", id=w.id))
    check("behind another question: it says so on its row", [m["text"] for m in s.sent if m.get("do") == "trouble"] == ["Another question comes first. It is in the bar"] and s.pending["who"] == "Codex", s.sent)
    s.answer(False, "click"); first.join(3); until(lambda: s.pending and s.pending["what"].startswith("Run")); s.answer(False, "click"); w2.join(3); team.closed = True
    j = media.Job.__new__(media.Job); j.__dict__.update(media=types.SimpleNamespace(host=host), name="Clips", state="working", step="", result="", files=[], id="m1", begun=time.time(), ended=None, sent=0.0, halted=False, lead="", over=threading.Event())
    m = types.SimpleNamespace(jobs=[j], host=host); t = threading.Thread(target=lambda: j.ask("Make 3 clips", "from game.mp4"), daemon=True); t.start(); until(lambda: s.pending); s.sent.clear(); media.Media.clicked(m, dict(t="work", do="answer", id="m1"))
    check("a video job that waits has the same button", j.step == "Make 3 clips: from game.mp4" and s.sent and s.sent[-1]["t"] == "hold" and s.pending, (j.step, s.sent)); s.answer(False, "click"); t.join(3)


def coming_up():
    """A call that is coming up can take half a minute when the voice service does not answer. The bar has only this one connection."""
    import asyncio, aiohttp, socket
    with socket.socket() as x: x.bind(("127.0.0.1", 0)); port = x.getsockname()[1]
    server, did, go = app.Server(port=port, logs=OUT / "coming/calls"), [], threading.Event(); server.shelled = True
    def start(sdp, voice): did.append("dials"); go.wait(5); did.append("call"); return "sdp"
    s = server.session = types.SimpleNamespace(call=0, wake=None, drafting=False, line=types.SimpleNamespace(shown=[]), rings=lambda: None, back_again=lambda: None, start=start, end=lambda why="", call=None: did.append(f"end {why or call}"), stop=lambda: did.append("stop"), clicked=lambda yes, of=None: did.append(yes),
                                               sound=lambda data: did.append("sound"), written=lambda text: did.append(text), host=None, dictation=types.SimpleNamespace(drop=lambda: None))
    server.run()

    async def page():
        async with aiohttp.ClientSession() as c, c.ws_connect(f"http://127.0.0.1:{port}/live?k={server.key}", headers=dict(Origin=f"http://127.0.0.1:{port}")) as ws:
            says = lambda **m: ws.send_json(m)
            async def until(ok, wait=3):
                end = time.time() + wait
                while time.time() < end and not ok(): await asyncio.sleep(.01)
                return ok()
            await says(t="offer", sdp="x"); await until(lambda: did); await ws.send_bytes(b"12"); await says(t="stop"); await says(t="answer", yes=False); await says(t="type", text="close it"); await says(t="end"); await until(lambda: "close it" in did, 1.5)
            check("Stop, a no and what he types count at once while a call is coming up", sorted(map(str, did)) == ["False", "close it", "dials", "stop"], did); go.set(); await until(lambda: "end 1" in did)
            check("what belongs to the call waits for it and keeps its order", [x for x in did if x in ("call", "sound", "end 1")] == ["call", "sound", "end 1"], did); did.clear(); go.clear(); await says(t="offer", sdp="x"); await until(lambda: did)
        await asyncio.sleep(.3); early = list(did); go.set(); end = time.time() + 3
        while time.time() < end and "end the window closed" not in did: await asyncio.sleep(.01)
        check("the window closed while it was coming up: it ends once it is there, and not before", early == ["dials"] and did == ["dials", "call", "end the window closed"], (early, did))
    asyncio.run(page())


def timers():
    at = time.time() + 720; h = types.SimpleNamespace(lock=threading.RLock(), state=dict(routines={}, watchers=[], schedules=[]), live={}, timers=types.SimpleNamespace(list=[dict(at=at, what="tea")], paused=[], name=pc.Timers.name, often=pc.Timers.often))
    got = habits.Habits.listed(h)["timers"][0]; check("a timer comes with the moment it rings", got["at"] == at and got["text"] == "Tea" and got["about"].startswith("Rings at "), got); h.timers.list[0].update(what="take my pills", days=[0, 1, 2, 3, 4, 5, 6])
    got = habits.Habits.listed(h)["timers"][0]; check("and one that comes back says so", got["at"] == at and got["about"].startswith("Every day at "), got)


def change_keys():
    """Another program owns both typing keys. Only our own threads get a message."""
    import ctypes
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    take, give, used, came, back = u.RegisterHotKey, u.UnregisterHotKey, {}, [], []
    writes, blocked = app.writes, "KH"
    def register(w, i, how, code):
        if chr(code) in blocked or chr(code) in used: return False
        used[chr(code)] = k.GetCurrentThreadId(), i
        return True
    def release(w, i):
        back.append(set(used))
        del used[next(x for x in used if used[x] == (k.GetCurrentThreadId(), i))]
        return True
    def stop():
        for tid, i in used.values(): u.PostThreadMessageW(tid, 0x12, 0, 0)
        used.clear()
    u.RegisterHotKey, u.UnregisterHotKey, app.writes = register, release, lambda key: False
    try:
        server = app.Server(logs=OUT / "keys/calls"); server.settings["press"] = "Alt + Ctrl + P"
        server.shortcuts(came.append)
        check("both typing keys taken", server.keys == dict(name="Ctrl + Alt + L", write=""))
        server.set(typekey="U"); server.set(callkey="U"); server.set(callkey="P"); server.set(callkey="!")
        check("another key works, neither it nor the answer key can be taken", set(used) == {"L", "U"} and app.access.beside.write == "Ctrl + Alt + U", used)
        server.session = types.SimpleNamespace(state="live"); server.set(callkey="B")
        check("the call keeps its own key", set(used) == {"L", "U"})
        tid, i = used["L"]
        server.session = None; server.change_keys()
        check("the new key was taken before the old one was given back", back == [{"B", "L", "U"}], back)
        u.PostThreadMessageW(tid, 0x312, i, ord("L") << 16)       # still on its way from the old one
        check("when it ends the old key is free and the bar knows both", set(used) == {"B", "U"} and any(m == dict(t="key", name="Ctrl + Alt + B", write="Ctrl + Alt + U") for _, m in server.seen.queue))
        for letter in "BU":
            tid, i = used[letter]; u.PostThreadMessageW(tid, 0x312, i, ord(letter) << 16)
        check("one action each", until(lambda: "write" in came and "toggle" in came) and sorted(came) == ["toggle", "write"], came)
        stop(); again = app.Server(logs=server.logs); again.shortcuts(came.append)
        check("the choices survive a restart", again.keys == server.keys, again.keys)
        for letter, setting, owner, fallback in (("U", "callkey", "typing", "K"), ("B", "typekey", "calls", "L")):
            stop()
            logs = OUT / setting / "calls"
            pc.keep(logs.parent / "settings.json", json.dumps(dict(callkey="B", typekey="U")))
            blocked = letter
            running = app.Server(logs=logs); running.shortcuts(came.append)
            before, keys = used.copy(), running.keys.copy()
            blocked = ""       # the other program gives it back while we are using the fallback
            running.set(**{setting: letter})
            check(f"the key saved for {owner} cannot be taken while its fallback works", fallback in used and letter not in used and used == before and running.keys == keys, used)
            check(f"the note explains who owns {letter}", any(m["t"] == "note" and f"Ctrl + Alt + {letter}" in m["text"] and owner in m["text"] for _, m in running.seen.queue))
            stop(); restored = app.Server(logs=logs); restored.shortcuts(came.append)
            check(f"the key saved for {owner} returns on restart", restored.keys == server.keys and (restored.settings["callkey"], restored.settings["typekey"]) == ("B", "U"), restored.keys)
            other = "typekey" if setting == "callkey" else "callkey"
            blocked, before = "F", used.copy()
            restored.set(**{other: "F"})
            check(f"failed registration leaves {owner} untouched", used == before and restored.settings[other] == letter, used)
            blocked = ""
            restored.set(**{other: "F"}); restored.set(**{setting: letter})
            check(f"changing the key for {owner} first frees {letter}", set(used) == {"F", letter} and restored.settings[setting] == letter, used)
    finally:
        stop()
        u.RegisterHotKey, u.UnregisterHotKey, app.writes = take, give, writes


def pages():
    """Every button of the list on the left has its page, and every page its button. A merge lost one once, and nobody saw it."""
    text = (Path(app.__file__).parent / "ui/panel.html").read_text("utf-8"); buttons = re.findall(r'<button data-page="(\w+)"', text); drawn = re.findall(r"(?m)^(\w+)\(\)\{", text[text.index("const V={"):]); known = re.findall(r"'(\w+)'", re.search(r"page=\[(.+?)\]\.includes", text)[1])
    check("each button of the settings window has its page, and each page its button", len(buttons) > 5 and sorted(buttons) == sorted(drawn) == sorted(known), (buttons, drawn, known))
    shy = re.findall(r"(\w+):'", re.search(r"const SHY=\{(.+?)\}", text)[1]); check("live, or with the screen shared, every page with his words on it is hidden", sorted([*shy, "settings", "usage"]) == sorted(drawn), (shy, drawn))
    opened = {x: "panel.html" for x in re.findall(r"page==='(\w+)'|location\.hash='(\w+)'", text) for x in x if x} | {x: f.name for f in Path(app.__file__).parent.glob("*.py") for x in re.findall(r'(?:"open-panel", |act="show", )page="(\w+)"', f.read_text("utf-8"))}
    check("and whatever opens a page or fills one finds it", len(opened) > 5 and not set(opened) - set(drawn), {k: v for k, v in opened.items() if k not in drawn})


def opening():
    """A settings window that opens while the speech library still loads."""
    class Page:
        """The connection to it. It asks for one thing at once, and closes when it is told to."""
        def __init__(self): self.got, self.asks, self.shut = [], [dict(t="history")], asyncio.Event()
        async def send_json(self, m): self.got.append(json.loads(json.dumps(m)))
        def __aiter__(self): return self
        async def __anext__(self):
            if self.asks: return types.SimpleNamespace(type=app.WSMsgType.TEXT, data=json.dumps(self.asks.pop()))
            await self.shut.wait(); raise StopAsyncIteration

    async def spelling():
        from unittest.mock import patch
        s, w, asked = object.__new__(app.Server), Page(), []
        s.keys, s.holds = {}, None
        s.program, s.others, s.latest, s.settings, s.data, s.saw, s.asks, s.other_ears = None, {}, {}, dict(words="Old"), OUT, asked.append, asked.append, lambda: False
        w.asks = [dict(t="try words", n=1, words="acme = Acme Inc.\nclowd = Cloud\nCLOWD = Klaud", text="acme and Acme Inc. and marlo will go.")]
        w.shut.set()
        with patch.object(app.dictate, "words_file", return_value=app.dictate.word_list("Acme = Old\nmarlo = Marlow\nWill")):
            await s.other(w, "panel")
        got = next((m for m in w.got if m["t"] == "try words"), {})
        check("the draft wins over the file and never doubles a name", got.get("text") == "Acme Inc. and Acme Inc. and Marlow will go." and got.get("n") == 1, got)
        check("both the conflicting spelling and the hidden file entry are flagged", "clowd" in got.get("note", "").lower() and "words.txt" in got["note"], got)
        w = Page(); w.shut.set()
        ask = dict(t="try words", words="acme = New", text="acme")
        w.asks = [dict(ask, n=4), dict(ask, n=3, text="x" * 301), dict(ask, n=2, words=[]),
                  dict(ask, n="not an ID"), dict(ask, n=True), dict(ask, n=2 ** 53)]
        with patch.object(app.dictate, "words_file", return_value=[]):
            await s.other(w, "panel")
        replies = [m for m in w.got if m["t"] == "try words"]
        check("invalid preview IDs are ignored and malformed or oversized previews do not interrupt the next one",
              [m["n"] for m in replies] == [2, 3, 4] and all(not m["text"] and m["note"] for m in replies[:2]) and replies[-1]["text"] == "New", replies)
        w = Page(); w.shut.set(); w.asks = [dict(ask, n=5)]
        with patch.object(app.dictate, "try_words") as preview:
            await s.other(w, "draw")
        check("a drawing window cannot request or receive a spelling", not preview.called and not w.got)
        check("trying a sentence sends no request and saves nothing", not asked and s.settings == dict(words="Old") and not s.latest, asked)
    asyncio.run(spelling())

    async def versions():
        from unittest.mock import patch
        s, asked, notices = object.__new__(app.Server), [], []
        s.keys, s.holds, s.settings = {}, None, dict(news=False)
        s.program, s.others, s.latest, s.data, s.saw, s.asks, s.other_ears = None, {}, {}, OUT, asked.append, asked.append, lambda: False
        part = object.__new__(app.renew.Renew)
        part.file, part.host = OUT / "news.json", types.SimpleNamespace(push=lambda **m: notices.append(m))
        check("History describes the request without claiming an installation", part.told(part.quick("update yourself")) == "Requested a TerpPilot update")
        s.session = types.SimpleNamespace(host=types.SimpleNamespace(addons={"renew": part}))

        class Panel(Page):
            async def send_json(self, m):
                await super().send_json(m)
                if m["t"] == "checked version":
                    self.shut.set()

        async def click(role="panel"):
            w = Panel()
            w.asks = [dict(t="check updates", do="update", text="update yourself")] * 2
            if role != "panel":
                w.shut.set()
            await asyncio.wait_for(s.other(w, role), 3)
            return w.got

        def checked(messages):
            # The independent ears setting can arrive after the update response.
            reply, = (m for m in messages if m.get("t") == "checked version")
            return reply

        with patch.object(app.parts, "version", return_value="0.4.22"), patch.object(app.renew, "newest") as newest:
            newest.return_value = ("0.5.0", "0" * 64)
            check("an overlay cannot ask for an update check", not await click("overlay") and not newest.called)
            out = await click()
            check("the installed version comes first, even with automatic checks off", out[0]["version"] == "0.4.22" and not out[0]["news"], out)
            check("two clicks share one check and never issue a command", newest.call_count == 1 and not asked
                  and checked(out) == dict(t="checked version", now="0.4.22", to="0.5.0"), (out, asked))
            for version in ("0.4.22", "0.4.9"):
                newest.return_value = (version, "0" * 64)
                check("no offer for " + version, checked(await click())["to"] == "")
            newest.side_effect = pc.Trouble("unreachable")
            check("offline is different from up to date", checked(await click()) == dict(t="checked version", failed=True))
            s.session.host.addons.clear()
            check("a disabled updater stays off", checked(await click()).get("unavailable") and newest.call_count == 4 and not asked)
            s.session = None
            newest.reset_mock()
            newest.side_effect = None
            newest.return_value = ("0.5.0", "0" * 64)
            with patch.object(app.parts, "addons", return_value=[]) as enabled:
                check("before sign-in, disabled still means no request", checked(await click()).get("unavailable") and not newest.called)
                enabled.return_value = ["renew"]
                out = await click()
                check("before sign-in, only the version and manual instructions", newest.call_count == 1 and not asked
                      and checked(out) == dict(t="checked version", now="0.4.22", to="0.5.0", setup=True), out)
            part.look()
            check("asking aloud marks the offer as requested", notices[-1].get("requested") and notices[-1]["to"] == "0.5.0")
            part.line("0.5.0")
            check("a background notice is distinct", not notices[-1].get("requested"))

            # A timeout cancels the wait, not the thread. Finish A only after B
            # has returned, with an active updater and daily notices enabled.
            s.session = types.SimpleNamespace(host=types.SimpleNamespace(addons={"renew": part}))
            s.settings["news"] = True
            w, before = Panel(), notices[:]
            started, release = threading.Event(), threading.Event()
            late = None

            def slow():
                started.set()
                assert release.wait(6)
                return "0.5.0", "0" * 64

            async def expire(work, timeout):
                nonlocal late
                late = asyncio.create_task(work)
                assert await asyncio.to_thread(started.wait, 3)
                raise asyncio.TimeoutError

            with patch.object(part, "keep") as keep:
                try:
                    newest.side_effect = slow
                    with patch.object(asyncio, "wait_for", expire):
                        await s.check_updates(w)
                    newest.side_effect = None
                    newest.return_value = ("0.6.0", "0" * 64)
                    await s.check_updates(w)
                finally:
                    release.set()
                    if late:
                        await asyncio.wait_for(late, 3)
                check("a timed-out check cannot replace the retry or change the daily notice",
                      w.got == [dict(t="checked version", failed=True), dict(t="checked version", now="0.4.22", to="0.6.0")]
                      and not keep.called and notices == before, (w.got, keep.call_args_list, notices[len(before):]))
    asyncio.run(versions())

    async def go(hears, early=False):
        s, known, asked = object.__new__(app.Server), threading.Event(), []; s.others, s.session, s.settings = {}, None, dict(language="en", talk=True, callkey="L", typekey="U", hold="Ctrl+Alt+D"); s.latest = {("settings", None): dict(t="settings", language="de")}
        s.keys, s.holds = dict(name="Ctrl + Alt + L", write="Ctrl + Alt + K"), types.SimpleNamespace(name="Ctrl+Alt+G")
        s.saw, s.asks, s.program = lambda d: None, asked.append, None
        def other_ears():
            known.wait(5)
            if isinstance(hears, Exception): raise hears
            return hears
        s.other_ears = other_ears; w = Page(); run = asyncio.create_task(s.other(w, "panel")); end = time.time() + 3
        while not asked and time.time() < end: await asyncio.sleep(.005)
        before = list(w.got)
        if early: w.shut.set(); await run
        known.set(); n = len(w.got)
        while not early and len(w.got) == n and time.time() < end: await asyncio.sleep(.005)
        await asyncio.sleep(.05); w.shut.set(); await run
        return before, w.got[n:], asked, s.others
    before, after, asked, _ = asyncio.run(go(True))
    check("active fallbacks leave the saved letters alone", before and before[0]["typekey"] == "U" and before[0]["activehold"] == "Ctrl+Alt+G"
          and before[0]["hold"] == "Ctrl+Alt+D" and set(before[0]["keyissues"]) == {"hold", "typekey"}, before)
    check("a new settings window has its settings before anybody knows what this PC can hear", before and before[0]["talk"] is True and before[0]["tongues"] and "ears" not in before[0], before); check("and is answered as well", asked == [dict(t="history")], asked)
    check("the ears come by themselves, with nothing that could undo what he changed meanwhile", after == [dict(t="settings", ears=True)], after)
    check("a speech library that does not load: it hears no other language, and the window works", asyncio.run(go(ImportError("no library")))[1] == [dict(t="settings", ears=False)])
    before, after, _, others = asyncio.run(go(True, early=True)); check("closed before that: nothing more is sent, and nothing is left", before and not after and not others, (after, others))
    text = (Path(app.__file__).parent / "ui/panel.html").read_text("utf-8"); check("the rows of the history share what writes their times", not re.search(r"toLocale(Time|Date)String", text) and text.count("new Intl.DateTimeFormat") == 1)


if __name__ == "__main__":
    pages(); opening(); rows(); history_order(); speech_retry(); cut_lines(); order(); answers(); again(); jobs(); coming_up(); timers(); change_keys(); print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(int(bad > 0))
