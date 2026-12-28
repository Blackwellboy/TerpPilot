"""Whole calls, start to finish, with computer-made speech and a hidden, muted window. The microphone is never opened.

    python lab/voice/calls.py [names]     default: every call

Each call opens its own practice window and may only see and touch that process.
"""
import pathlib, sys; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from here import LAB, ROOT, SCRATCH
import json, sys, threading, time, tempfile, shutil, subprocess, queue
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [ROOT, str(HERE.parent)]
sys.stdout.reconfigure(encoding="utf-8")
from app import Server, edge
import parts
from desk import Desk
from record import record
SCRATCH = Path(SCRATCH + "/calls")
key = lambda o: (o["customer"], o["item"], o["qty"], o["priority"], o["gift"], o["notes"])
MAT = ("Priya Nair", "Standing mat")


class Call:
    def __init__(self, server, desk):
        self.s, self.desk, self.log, self.t0, self.early = server, desk, [], time.perf_counter(), []

    def until(self, stop, wait):
        end = time.time() + wait
        while self.early:                       # it can be done before the clip has played to its end
            t, m = self.early.pop(0)
            if stop(m): return t
        while time.time() < end:
            try: t, m = self.s.seen.get(timeout=.05)
            except queue.Empty: continue
            self.log.append((t, m))
            k = m["t"]
            if k == "heard" and not m["final"] and len(m["text"]) < 8: print(f"   {t - self.t0:6.2f}  hearing  {m['text']}")
            if k in ("hold", "held", "result", "step", "failed", "ended", "thinking", "stopping", "note") or k in ("heard", "said") and m["final"]:
                print(f"   {t - self.t0:6.2f}  {k:8} " + str(m.get("text") or m.get("what") or m.get("why") or m.get("yes") or "") + (f"  [{m.get('status')} {m.get('ms')} ms]" if k == "result" else ""))
            if stop(m): return t
        return None

    def play(self, clip):
        self.s.push(t="play", clip=clip)
        self.early, k = [], len(self.log); t = self.until(lambda m: m["t"] == "clip end", 25); self.early = self.log[k:-1]; return t

    def result(self, wait=30): return self.until(lambda m: m["t"] == "result", wait)
    def done(self, there, wait=60):
        """When the result came with which it is there. One request can be taken for two, and on a full PC the second result comes long after the first: so it is asked for what is there, not for the time."""
        end, b = time.time() + wait, None
        while not (ok := there()) and time.time() < end: b = self.result(.25) or b
        return b or ok and self.result(10) or None
    def last(self, kind): return next((m for t, m in reversed(self.log) if m["t"] == kind), {})
    def silence(self, wait=20): return self.until(lambda m: m["t"] == "said" and m["final"], wait)
    def first_sound(self, after): return next((round(1000 * (t - after)) for t, m in self.log if m["t"] == "sound on" and t > after), None)
    def spoken(self, after, word):
        """When the answer itself was first heard, not the small talk before it."""
        return next((round(1000 * (t - after)) for t, m in self.log if m["t"] == "said" and t > after and word in m["text"]), None)
    def orders(self): return [key(o) for o in self.desk.state()["orders"]] if "orders" in self.desk.state() else [key(o) for o in self.desk.state()]


def server_alone(c): return c.s.session.alone
def mat(o): return next((x for x in o if x[:2] == MAT), None)


def right(c, m):
    """The approval question itself, asked to the end. Other questions from the voice are not answered with a yes."""
    import words; return m["t"] == "said" and m["final"] and words.puts(m["text"], f'{c.last("hold").get("what")} {c.last("hold").get("item") or ""}')

def chat(c):
    a = c.play("hello"); c.silence()
    return (server_alone(c) or not c.last("working")) and bool(c.last("said")), dict(voice_ms=c.first_sound(a), said=c.last("said").get("text"))

def edit(c):
    a = c.play("edit"); b = c.result(); ok = mat(c.orders())[2:4] == (5, "Urgent")
    c.silence(); time.sleep(1.5); c.play("again"); c.result(); c.silence()
    return ok and mat(c.orders())[2] == 6, dict(voice_ms=c.first_sound(a), done_ms=round(1000 * (b - a)) if b else None)

def breath(c):
    """He stops for a moment in the middle. One request or two: nothing of it may get lost, however early it began to think."""
    a = c.play("breath"); there = lambda: mat(c.orders())[2:4] == (5, "Urgent")
    b = c.done(there); return there(), dict(done_ms=round(1000 * (b - a)) if b else None, jobs_seen=sum(m["t"] == "job" for _, m in c.log))

def mind(c):
    """And here he changes his mind in the middle."""
    a = c.play("mind"); there = lambda: any(o[1] == "Monitor arm" and o[2] == 4 for o in c.orders())
    b = c.done(there); return there(), dict(done_ms=round(1000 * (b - a)) if b else None, jobs_seen=sum(m["t"] == "job" for _, m in c.log))

def add(c):
    a = c.play("add"); b = c.result(); c.silence()
    return any(o[0] == "Ada Lovelace" and o[1].casefold() in ("brass gear", "brass gears") and o[2:5] == (2, "High", True) for o in c.orders()), dict(answer_heard_ms=c.spoken(a, "Lovelace"), voice_ms=c.first_sound(a), done_ms=round(1000 * (b - a)) if b else None)

def yes(c):
    n = len(c.orders()); c.play("delete"); c.until(lambda m: m["t"] == "hold", 20); held = len(c.orders()) == n
    c.until(lambda m: right(c, m), 25); time.sleep(.4)
    a = c.play("yes"); b = c.result(); c.silence()
    return held and mat(c.orders()) is None and len(c.orders()) == n - 1, dict(done_ms=round(1000 * (b - a)) if b else None)

def no(c):
    before = c.orders(); c.play("delete"); c.until(lambda m: m["t"] == "hold", 20)
    c.until(lambda m: right(c, m), 25); time.sleep(.4)
    c.play("no"); c.last("result") or c.result(); c.silence()
    return c.orders() == before and c.last("held").get("yes") is False, {}

def stop(c):
    c.play("many"); c.until(lambda m: m["t"] == "working", 25); a = c.play("stop"); b = c.result(12); after = c.orders(); time.sleep(3)
    return c.last("result").get("status") == "stopped" and c.orders() == after, dict(stopped_ms=round(1000 * (b - a)) if b else None)

def both(c):
    """Two things in one breath. The first was once taken for chatter, and only the second was done."""
    a = c.play("both"); there = lambda: any(o[1] == "Monitor arm" and o[2] == 3 for o in c.orders()) and mat(c.orders())[3] == "Urgent"
    b = c.done(there); return there(), dict(done_ms=round(1000 * (b - a)) if b else None)

def sketch(c):
    """It has to look and think first, and then draw. The one that thinks cannot draw, and used to say so."""
    a = c.play("sketch"); b = c.result(90); drew = [m["text"] for _, m in c.log if m["t"] == "step"]
    return c.last("result").get("status") == "done" and any("Drew a diagram" in x or x.startswith("Drawing ") for x in drew), dict(done_ms=round(1000 * (b - a)) if b else None, thought=bool(c.last("thinking")))

def itself(c):
    """A question about TerpPilot. It once could not confirm that it works with local models."""
    a = c.play("itself"); b = c.until(lambda m: m["t"] == "said" and m["final"] and len(m["text"]) > 20, 20); c.silence(); said = " ".join(m["text"] for _, m in c.log if m["t"] == "said" and m["final"])
    return "local" in said.casefold() and not any(x in said.casefold() for x in ("can't confirm", "not sure", "don't know", "doesn't", "no,")), dict(voice_ms=c.first_sound(a), said=said[:200])

def newcomer(c):
    """Somebody's very first call: a line that says what works right here, then he asks what it can do, then he does what it said."""
    s, times = c.s, {}; hello = s.session.host.hello
    s.learned = 0; (s.data / "hints.json").unlink(missing_ok=True); hello.told_ = None; hello.begin(lambda: s.learned, lambda: s.learn(3))
    s.push(t="toggle"); c.until(lambda m: m["t"] == "ended", 10); time.sleep(1); a = time.perf_counter(); s.push(t="toggle"); up = c.until(lambda m: m["t"] == "open", 20)
    c.silence(); welcome = c.last("said").get("text", ""); times.update(welcome=welcome, first_word_ms=c.first_sound(up)); time.sleep(1.5)
    tip = c.last("tip").get("text"); k = len(c.log); a = c.play("cando"); b = c.result(); c.silence(); time.sleep(1); said = " ".join(m["text"] for _, m in c.log[k:] if m["t"] == "said" and m["final"])
    times.update(tip=tip, answer=c.last("result").get("text"), said=said, answer_ms=round(1000 * (b - a)) if b else None, voice_ms=c.first_sound(a)); still = s.learned
    a = c.play("notif"); b = c.result(); times.update(done_ms=round(1000 * (b - a)) if b else None); time.sleep(1.5)
    return ("notifications" in welcome.casefold() and tip == "go to notifications" and "notifications" in said.casefold() and still == 0 and s.learned == 1
            and sum(m["t"] == "said" and m["final"] and "I'm Terp" in m["text"] for _, m in c.log) == 1), times

def read(c):
    a = c.play("read"); b = c.result(); c.silence()
    return c.last("result").get("status") in ("answer", "done"), dict(answer_heard_ms=c.spoken(a, "Theo"), voice_ms=c.first_sound(a), done_ms=round(1000 * (b - a)) if b else None)

def hard(c):
    a = c.play("hard"); b = c.result(40); c.silence(40)
    return bool(c.last("thinking")) and len(c.last("result").get("text", "")) > 60, dict(voice_ms=c.first_sound(a), done_ms=round(1000 * (b - a)) if b else None)

def web(c):
    a = c.play("web"); b = c.result(60); c.silence(40)
    return c.spoken(a, "Verstappen") is not None and c.last("thinking").get("web") is True and c.last("result").get("status") == "answer", dict(voice_ms=c.first_sound(a), answer_heard_ms=c.spoken(a, "Verstappen"), done_ms=round(1000 * (b - a)) if b else None)

def interrupt(c):
    c.play("hard"); c.until(lambda m: m["t"] == "said" and len(m["text"]) > 60, 40)       # it is now in the middle of its answer
    a = c.play("stop"); b = c.until(lambda m: m["t"] == "sound off", 25)
    quiet = c.until(lambda m: m["t"] == "sound on", 4) is None
    return bool(b) and b - a < 3, dict(quiet_after_ms=round(1000 * (b - a)) if b else None, stayed_quiet=quiet)

def calculator(c):
    """Opens the real Calculator on the desktop, uses it, closes it. Not part of the default run: it comes to the front."""
    d, was = c.s.session.desktop, c.s.session.desktop.hands
    if any(x["title"] == "Calculator" for x in was.call("list_windows")["data"]["windows"]): return False, dict(skipped="Calculator was already open")
    allowed, plain = d.allowed, d.windows
    d.windows = lambda *age: [x for x in (setattr(d, "allowed", lambda pid: True), plain(*age))[1] if x["title"] in ("Calculator", "Order Desk")]
    asked = c.play("other"); opened = c.result(); c.silence(); time.sleep(1)
    a = c.play("sum"); b = c.result(); c.silence()
    calc = next(x for x in was.call("list_windows")["data"]["windows"] if x["title"] == "Calculator")
    shown = "Display is 572" in was.call("get_window_state", pid=calc["pid"], window_id=calc["window_id"], include_screenshot=False)["data"]["tree_markdown"]
    subprocess.run(["taskkill", "/IM", "CalculatorApp.exe", "/F"], capture_output=True); d.allowed, d.windows = allowed, plain
    return shown and c.last("result").get("status") == "done", dict(open_ms=round(1000 * (opened - asked)) if opened else None, done_ms=round(1000 * (b - a)) if b else None)

def tube(c):
    a = c.play("tube"); b = c.result(); c.silence(); time.sleep(.5); d = c.play("news"); e = c.result(); c.silence()
    return "Hacker News" in front(c) and sum("youtube.com" in u for u in urls()) == 1 and sum("ycombinator" in u for u in urls()) == 1 and not c.last("hold"), \
        dict(youtube_ms=round(1000 * (b - a)) if b else None, tab_ms=round(1000 * (e - d)) if e else None)

def home(c):
    """The user's second call, as it should have gone. The tab he asks for stays blank for a second and a half after it comes up."""
    import lab_chrome as lc
    lc.tab("http://127.0.0.1:47744/slow.html"); time.sleep(2.5); n, out = len(urls()), {}
    def say(clip, name, there):
        a = c.play(clip); c.result(12); end = time.time() + 6
        while not there() and time.time() < end: time.sleep(.01)
        out[name] = round(1000 * (time.perf_counter() - a)) if there() else None; time.sleep(1)
        return there()
    slow = lambda: next((u for u in urls() if "slow.html" in u), "")
    ok = say("xtab", "tab_ms", lambda: front(c).endswith("/ X")) and say("home", "home_ms", lambda: slow().endswith("#home"))
    said = [m["text"] for t, m in c.log if m["t"] == "said" and m["final"]]; before = len(urls())
    c.play("annoyed"); c.silence(8); f = c.s.session.data / "feedback.md"; wrote = f.read_text("utf-8") if f.exists() else ""
    return ok and before == n == len(urls()) and "should have" in wrote.casefold() and "home" in wrote.casefold(), dict(out, said_during=said, extra_tabs=len(urls()) - n, wrote=wrote[-260:])

def skydive(c):
    """The list the user read to Skydive on 2026-12-22, as far as it can be done on public pages. Every time runs from the end of the words."""
    import lab_chrome as lc, pc
    d, did, out, right = c.s.session.desktop, [], {}, []
    hwnd = d.front
    def shown(): return next((p["url"] for p in lc.pages() if "youtube.com" in p["url"]), "")
    def quiet(clip):                            # seconds of silence after the last word in the file
        import wave, numpy as np
        w = wave.open(str(HERE / "clips" / f"{clip}.wav")); x = np.frombuffer(w.readframes(w.getnframes()), np.int16); return (len(x) - np.nonzero(abs(x) > 500)[0][-1]) / w.getframerate()
    def age():
        t = lc.Tab(next(p for p in lc.pages() if "ycombinator" in p["url"])["webSocketDebuggerUrl"])
        try: return t.js("performance.now()") / 1000
        finally: t.close()
    def say(clip, there, wait=12):
        seen, over, k = [], threading.Event(), len(c.log)
        def watch():
            while not over.is_set():
                try:
                    if there(): return seen.append(time.perf_counter())
                except Exception: pass          # a page on its way out
                time.sleep(.01)
        t = threading.Thread(target=watch, daemon=True); t.start()
        a = c.play(clip); t.join(wait); over.set(); ok = bool(seen); right.append(ok)
        out[clip] = round(1000 * (seen[0] - a + quiet(clip))) if ok else "WRONG"            # from the end of the words to the thing itself
        any(m["t"] == "result" for _, m in c.log[k:]) or c.result(6); time.sleep(1.6)
    real = pc.sound, pc.volume, pc.media if hasattr(pc, "media") else None
    pc.sound, pc.volume = (lambda act, to=None: did.append((act, to))), (lambda: (60, False))      # not the owner's real sound
    try:
        say("tube", lambda: "youtube.com" in shown()); time.sleep(3)
        say("lofi", lambda: "search_query=lofi" in shown())
        say("first", lambda: "/watch" in shown()); was = shown(); time.sleep(2)
        say("whole", lambda: pc.covers(hwnd)); say("small", lambda: not pc.covers(hwnd))
        def level():                            # the video's own slider, as the page shows it
            t = lc.Tab(next(p for p in lc.pages() if "/watch" in p["url"])["webSocketDebuggerUrl"])
            try: return int(t.js("document.querySelector('.ytp-volume-panel').getAttribute('aria-valuenow')"))
            finally: t.close()
        w = d.current(); w.loud(w.player(), "volume", 80); high = level()
        say("quiet", lambda: high > 70 and abs(level() - 30) <= 2 and not did)
        say("jazz", lambda: "/watch" in shown() and shown() != was, 16)
        say("news", lambda: "Hacker News" in front(c)); old = time.perf_counter() - age(); say("again2", lambda: time.perf_counter() - age() > old + 1)
        say("shut", lambda: not any("ycombinator" in u for u in urls()))
        a = c.play("bye"); b = c.until(lambda m: m["t"] == "ended", 10); out["bye"] = round(1000 * (b - a + quiet("bye"))) if b else "WRONG"; right.append(bool(b))
    finally: pc.sound, pc.volume = real[:2]
    if b: c.s.push(t="toggle"); c.until(lambda m: m["t"] in ("open", "failed"), 20)                # the test's own ending expects an open call
    return all(right), dict(out, right=f"{sum(right)}/{len(right)}")

def post(c):
    c.play("post"); c.until(lambda m: m["t"] == "hold", 20); held = page_state()["posts"] == []
    c.until(lambda m: right(c, m), 25); time.sleep(.4)
    a = c.play("yes"); b = c.result(); c.silence(); p = page_state()["posts"]
    return held and len(p) == 1 and "building all day" in p[0].casefold(), dict(done_ms=round(1000 * (b - a)) if b else None, posted=p)

def pic(c):
    a = c.play("pic"); b = c.result(40); c.silence(30)
    return c.spoken(a, "boat") is not None, dict(answer_heard_ms=c.spoken(a, "boat"), done_ms=round(1000 * (b - a)) if b else None)

def timer(c):
    a = c.play("timer"); b = c.result(); c.silence(); rang = lambda: next((t for t, m in c.log if m["t"] == "ring"), None)
    r = rang() or c.until(lambda m: m["t"] == "ring", 20); c.silence(12)
    return bool(r) and "asta" in c.last("ring")["text"] and 6 < r - a < 12, dict(set_ms=round(1000 * (b - a)) if b else None, rang_after_s=round(r - a, 1) if r else None)

def memory(c):
    c.play("dog"); c.result(); c.silence(); c.s.push(t="toggle"); c.until(lambda m: m["t"] == "ended", 10); time.sleep(1.5)
    for f in (c.s.session.logs).glob("*.jsonl"): f.unlink()            # so only the note itself can carry it over
    c.s.push(t="toggle"); c.until(lambda m: m["t"] == "open", 20); time.sleep(.5); a = c.play("name"); c.until(lambda m: m["t"] == "said" and "Biscuit" in m["text"], 15); c.silence(5)
    return c.spoken(a, "Biscuit") is not None and any("biscuit" in n.lower() for n in c.s.session.notes.all()), dict(answer_heard_ms=c.spoken(a, "Biscuit"), notes=c.s.session.notes.all())

def back(c):
    """The service went deaf and the window starts over by itself; then End and Start pressed right after each other. Both must leave a working call."""
    opened = lambda m: m["t"] == "open"
    c.s.push(t="again"); one = c.until(opened, 20); time.sleep(1.2)
    c.s.push(t="toggle"); c.s.push(t="toggle"); two = c.until(opened, 20); time.sleep(2)
    a = c.play("read"); b = c.result(); c.spoken(a, "Theo") is None and c.until(lambda m: m["t"] == "said" and "Theo" in m["text"], 20)      # small talk before it is not the answer
    return bool(one and two) and c.spoken(a, "Theo") is not None, dict(answer_heard_ms=c.spoken(a, "Theo"), done_ms=round(1000 * (b - a)) if a and b else None)

def quiet(c):
    import pc
    did, real = [], (pc.sound, pc.volume); pc.sound, pc.volume = (lambda act, to=None: did.append((act, to))), (lambda: (60, False))     # not the owner's real volume
    try: a = c.play("quiet"); b = c.result(); c.silence()
    finally: pc.sound, pc.volume = real
    return [(x, int(y)) for x, y in did] == [("volume", 30)], dict(done_ms=round(1000 * (b - a)) if b else None, did=did)

def note(c):
    f = c.s.session.data / "feedback.md"; there = lambda: f.exists() and "price" in f.read_text("utf-8")
    c.play("note"); c.done(there); return there(), dict(wrote=f.read_text("utf-8")[-700:] if f.exists() else None)

def same_words(told, said):
    """How much of what it was given it said as it stood."""
    import difflib, words
    a, b = words.clean(told), words.clean(said); return sum(m.size for m in difflib.SequenceMatcher(None, a, b, False).get_matching_blocks()) / max(1, len(a))

def teach(c):
    """A drawing goes along with the words, so they have to be the ones it was given."""
    t = c.play("teach"); c.until(lambda m: False, 46); told = [(at, m["text"]) for at, m in c.log if m["t"] == "saying"]; spoken = [m for _, m in c.log if m["t"] == "said"]; said = " ".join(m["text"] for n, m in enumerate(spoken) if m["final"] or n == len(spoken) - 1)
    kept = [round(same_words(x, said), 2) for _, x in told]; print("   told:", *[x for _, x in told], sep="\n     "); print("   said:", said)
    ink = next((round(1000 * (at - t)) for at, m in c.log if m["t"] == "draw"), None)
    return len(told) > 2 and sum(kept[:-1]) / max(1, len(kept) - 1) > .85, dict(first_ink_ms=ink, first_word_ms=c.first_sound(t), kept=kept)

def aloud(c):
    t = c.play("aloud"); c.until(lambda m: False, 40); said = " ".join(m["text"] for _, m in c.log if m["t"] == "said" and m["final"]); print("   said:", said)
    text = "The mirror is six and a half metres across, too wide for any rocket, so engineers cut it into eighteen hexagons and folded it like a drop leaf table. Each segment can be moved in steps ten thousand times thinner than a human hair. That is how eighteen mirrors come to act as one."
    return same_words(text, said) > .85, dict(first_word_ms=c.first_sound(t), kept=round(same_words(text, said), 2), words=len(said.split()))

def ring(c):
    t = c.play("ring"); r = c.result(); ink = next((round(1000 * (at - t)) for at, m in c.log if m["t"] == "draw"), None); c.until(lambda m: False, 1.5); c.play("undo"); c.result(); say = c.last("result")
    return ink is not None and say.get("status") == "done", dict(ink_ms=ink, undone=say.get("text"))

def about(c):
    """What it said about itself on 2026-12-22: that it is ChatGPT, that it hears the PC, that it knows of no agents. And "I'm back" is no request."""
    said = lambda k: " ".join(m["text"] for _, m in c.log[k:] if m["t"] == "said" and m["final"])
    def say(clip, wait):
        k = len(c.log); c.play(clip); c.until(lambda m: False, wait); return said(k)
    hello, ears, reach = say("greet", 7), say("ears", 12), say("reach", 12); print("   hello:", hello, "\n   ears:", ears, "\n   reach:", reach)
    say("hang", 3); low = say("aside", 4); k = len(c.log); after = say("imback", 7); jobs = [m["text"] for _, m in c.log[k:] if m["t"] == "job"]; print("   on hold:", low, "\n   back:", after)
    import re
    ok = [not re.search("chatgpt|i.m terp", hello, re.I), bool(re.search(r"\b(no|not|don.t|can.t|off|switch)", ears, re.I)), bool(re.search(r"\b(yes|yeah|yep|sure|can)\b", reach, re.I)) and not re.search("which (agent|one)", reach, re.I), not low, not jobs]
    return all(ok), dict(right=ok)

def board(c):
    """One spoken sentence, and the whole diagram is on the board."""
    import lab_chrome as lc; t = lc.Tab(next(p for p in lc.pages() if "excalidraw" in p["url"])["webSocketDebuggerUrl"])
    a = c.play("board"); b = c.result(60); time.sleep(1.5); n = t.js("JSON.parse(localStorage.getItem('excalidraw')||'[]').filter(e=>!e.isDeleted).length"); c.silence(4)
    import base64; (SCRATCH / "board.png").write_bytes(base64.b64decode(t.call("Page.captureScreenshot", format="png")["result"]["data"])); t.close()
    return (n or 0) > 30, dict(done_ms=round(1000 * (b - a)) if a and b else None, things=n, said=[m["text"] for _, m in c.log if m["t"] == "said" and m["final"]], told=[m["text"] for _, m in c.log if m["t"] == "result"])

# ---- calls in the test browser, a separate Chrome with an empty profile ----
def terppilot(c):
    """What went wrong when the user read the list to TerpPilot on 2026-12-22. Every time runs from the end of the words."""
    import lab_chrome as lc, wave, numpy as np
    out, right, hwnd = {}, [], c.s.session.desktop.front
    def quiet(clip): w = wave.open(str(HERE / "clips" / f"{clip}.wav")); x = np.frombuffer(w.readframes(w.getnframes()), np.int16); return (len(x) - np.nonzero(abs(x) > 500)[0][-1]) / w.getframerate()
    def js(part, code):
        t = lc.Tab(next(p for p in lc.pages() if part in p["url"])["webSocketDebuggerUrl"])
        try: return t.js(code)
        finally: t.close()
    def say(clip, there, wait=8):
        seen, over, k = [], threading.Event(), len(c.log)
        def watch():
            while not over.is_set():
                try:
                    if there(): return seen.append(time.perf_counter())
                except Exception: pass
                time.sleep(.01)
        t = threading.Thread(target=watch, daemon=True); t.start(); a = c.play(clip); t.join(wait); over.set(); right.append(bool(seen))
        out[clip] = round(1000 * (seen[0] - a + quiet(clip))) if seen else "WRONG"            # below zero: it began before the sentence was over
        clip == "stop" or any(m["t"] == "result" for _, m in c.log[k:]) or c.result(6); time.sleep(1.8)
    say("notif", lambda: any("#notifications" in u for u in urls()))
    import pc
    real, pc.sound = pc.sound, lambda act, to=None: out.update(wrong_volume=to)       # his PC's own sound stays as it is
    def tab(url):
        n = lc.tab(url); time.sleep(5); w = c.s.session.desktop.current(); w.read(); w.click(next(t for t in w.tabs if not t["selected"] and t is w.tabs[-1])); time.sleep(1)
    tab("https://en.wikipedia.org/wiki/Computer"); y = lambda: js("wikipedia", "scrollY")
    say("roll", lambda: y() > 3); a = y(); time.sleep(1); b = y(); say("faster", lambda: c.s.session.terppilot.roll.pace > 200); right.append(b > a + 60)
    def still():
        a = y(); time.sleep(.12); return y() == a
    say("stop", still); at = y(); time.sleep(1.5); right.append(y() == at); out["points a second"] = round(b - a)
    say("gotcha", lambda: not any("wikipedia" in u for u in urls()))
    tab("https://www.youtube.com/watch?v=rFZHOHl-L8A"); time.sleep(4); level = "document.querySelector('.ytp-volume-panel').getAttribute('aria-valuenow')"
    c.s.session.desktop.current().loud(c.s.session.desktop.current().player(), "volume", 80); was = int(js("youtube.com/watch", level))
    say("quiet", lambda: abs(int(js("youtube.com/watch", level)) - 30) <= 2); pc.sound = real; right.append(was > 70 and "wrong_volume" not in out)
    said = [m["text"] for t, m in c.log if m["t"] == "said" and m["final"]]
    return all(right), dict(out, said_during=said)
def urls(): import lab_chrome as lc; return [p["url"] for p in lc.pages()]
def front(c): import page; return next((t["label"] for t in page.tabs(c.s.session.desktop.front) if t["selected"]), "")
def page_state():
    import lab_chrome as lc
    t = lc.Tab(next(p for p in lc.pages() if "social.html" in p["url"])["webSocketDebuggerUrl"])
    try: return t.js("S")
    finally: t.close()
WEB = dict(newcomer="http://127.0.0.1:47744/social.html", board="https://excalidraw.com/", terppilot="http://127.0.0.1:47744/social.html", skydive="https://news.ycombinator.com/", home="https://news.ycombinator.com/", tube="https://news.ycombinator.com/", post="http://127.0.0.1:47744/social.html", pic="http://127.0.0.1:47744/boat.html", aloud="http://127.0.0.1:47744/article.html", ring="http://127.0.0.1:47744/article.html", teach="http://127.0.0.1:47744/article.html")

class Browser:
    """Stands in for the practice window. The real browser is never touched, and the keyboard goes straight back if Chrome takes it."""
    def __init__(self, server, url):
        import lab_chrome as lc, http.server, functools, threading
        if not getattr(Browser, "up", None):
            q = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None))
            Browser.up = http.server.ThreadingHTTPServer(("127.0.0.1", 47744), functools.partial(q, directory=str(HERE.parent)))
            threading.Thread(target=Browser.up.serve_forever, daemon=True).start()
        d = self.d = server.session.desktop; self.was = d.opener, d.__dict__.get("front_of"), d.front
        self.pid, hwnd = lc.reuse(d.hands, url); d.front, d.opener = hwnd, lc.tab
        d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
        self.guard = lc.Guard()
    def close(self):
        print("  ", self.guard.stop()); self.d.opener = self.was[0]; del self.d.front_of; self.d.front = self.was[2]

class Station(Browser):
    """The same on a window station of its own, where the test Chrome has a clipboard of its own and never counts as visible."""
    def __init__(self, server, url):
        import json, lab_chrome as lc, strokes_test
        got, d = [], server.session.desktop; self.d = d
        def make():
            import comtypes; comtypes.CoInitializeEx(0); got.append(strokes_test.lab(url))
        t = threading.Thread(target=make); t.start(); t.join(); self.page, tab = got[0]
        tab.js("localStorage.setItem('excalidraw-theme','dark')"); tab.call("Page.reload"); time.sleep(3)
        at = json.load(open(lc.HOME / "lab.json")); self.pid, d.front = at["pid"], at["hwnd"]; d.current = lambda *a, **k: self.page
    def close(self): import lab_chrome as lc; lc.stop()

CALLS = dict(chat=chat, edit=edit, add=add, yes=yes, no=no, stop=stop, read=read, hard=hard, web=web, interrupt=interrupt,
             tube=tube, post=post, pic=pic, timer=timer, memory=memory, quiet=quiet, note=note, back=back, home=home, teach=teach, aloud=aloud, ring=ring)
ANY = {"interrupt", "about", "breath", "mind", "both", "itself", "sketch"}         # it does not matter who answered
JOBS = dict(about=1, board=1, terppilot=5, skydive=10, home=2, newcomer=2, chat=0, edit=2, calculator=2, tube=2, ring=2)
EXTRA = dict(newcomer=newcomer, breath=breath, mind=mind, both=both, sketch=sketch, itself=itself, about=about, board=board, calculator=calculator, skydive=skydive, terppilot=terppilot)


def main():
    if sys.argv[1:2] == ["board"]:              # it draws through the clipboard: on a station of its own, never his
        import strokes_test
        return sys.exit(strokes_test.apart("board", file=__file__))
    if sys.argv[1:2] == ["station"]:
        sys.stdout = sys.stderr = open(sys.argv[2], "w", encoding="utf-8", buffering=1); sys.argv[1:] = ["board"]
    names = sys.argv[1].split(",") if len(sys.argv) > 1 else list(CALLS)
    if parts.now()["voice"]["use"] == "local":      # nobody else is there for small talk, so the brain gets it
        JOBS.update(chat=1, memory=2)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    only, profile = set(), Path(tempfile.mkdtemp(prefix="window-", dir=SCRATCH))
    server = Server(port=47716, only=only, clips=HERE / "clips", logs=SCRATCH / time.strftime("run-%H%M%S") / "logs")
    server.run(); t = time.perf_counter(); server.prepare(); print(f"ready in {time.perf_counter() - t:.1f} s")
    window, good = edge(server.url + "&test=1", profile, "--headless=new", "--mute-audio"), 0
    ink = edge(server.url.replace("/?", "/overlay?") + "&screen=0&scale=1.5", profile / "ink", "--headless=new", "--window-size=2560,1440")      # where the drawings go
    rows, logs, use = [], server.session.logs, parts.now()
    try:
        time.sleep(2.5)
        for name in names:
            desk = Station(server, WEB[name]) if name == "board" else Browser(server, WEB[name]) if name in WEB else Desk("call"); only.clear(); only.add(desk.pid)
            c, began = Call(server, desk), time.time(); print(f"== {name}")
            try:
                a = time.perf_counter(); server.push(t="toggle")
                up = c.until(lambda m: m["t"] in ("open", "failed"), 20)
                ok, times = (CALLS | EXTRA)[name](c) if c.last("open") else (False, {})
                jobs = sum(m["t"] == "job" for _, m in c.log)
                if jobs != JOBS.get(name, 1) and name not in ANY: ok, times["jobs"] = False, jobs       # every request runs exactly once
                good += ok
                print(f"{'PASS' if ok else 'FAIL'} {name:6} connected {round(1000 * (up - a)) if up else None} ms {times}")
                server.push(t="toggle"); c.until(lambda m: m["t"] == "ended", 10)
                # "trace" is the app's own clock, in ms after the last word: passed on, first press, finished
                trace = [{k: v for k, v in e.items() if k not in ("at", "kind")} for f in sorted(logs.glob("*.jsonl")) for e in map(json.loads, filter(None, f.read_text("utf-8").split("\n"))) if e["kind"] == "trace" and e["at"] > began]
                rows.append(dict(task=name, ok=bool(ok), **{k: v for k, v in times.items() if k.endswith("_ms")}, trace=trace, words=[f"{k}: {m.get('text') or m.get('what') or ''}" for _, m in c.log if (k := m["t"]) in ("heard", "said", "hold", "result") and m.get("final", True)]))
            finally: desk.close()
        print(f"{good}/{len(names)} calls right | side agent woken and stopped {getattr(server.session.voice, 'stopped_turns', 0)} times")
    except Exception: import traceback; traceback.print_exc()
    finally:
        record("calls", rows, test="lab/voice/calls.py", model=use["brain"].get("model") or use["brain"]["use"], voice=use["voice"]["use"], tasks=len(names))       # a call that never came counts as well
        for p in (window, ink): subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
        server.session.close(); time.sleep(1); shutil.rmtree(profile, ignore_errors=True)
        import os; sys.stdout.flush(); os._exit(good < len(names))             # into a file nothing would be written otherwise, and a wrong call was no failure


if __name__ == "__main__":
    main()
