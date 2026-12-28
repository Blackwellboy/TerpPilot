"""The right thing in the right place: undo after another program changed something, what he wanted done after a watch, and dictation while a window comes up. No model, no sound.

    python lab/rightplace_test.py                                                       undo and dictate: no window
    TERPPILOT_LAB=rightplace python lab/aside.py lab/rightplace_test.py watch [runs]       two tabs of a practice page on the hidden desktop
    TERPPILOT_LAB=rightplace python lab/aside.py lab/rightplace_test.py real [runs]        dictation into a practice window and a practice page there

The real session with its queue and its planner. Only the brain (standin.py) and the driver are made up, and in the first part the window.
"""
import http.server, json, os, sys, threading, time, urllib.request
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import win32gui
import soak_test as soak
from soak_test import ask, check, failed, how, session, until
import callers, native, undo
KIND = native.kind
import injection_test as made

DONE, REAL = dict(do="done", say="ok"), win32gui.GetDesktopWindow()       # a handle that exists, nothing is ever done to it


class Sheet(made.Native):
    """A window with two boxes and two ticks."""
    def __init__(self, title="Costs"):
        box = lambda name: dict(role="Edit", label=name, value="old " + name)
        super().__init__(box("Name"), box("Total"), dict(role="CheckBox", label="Paid", selected=False), dict(role="CheckBox", label="Sent out", selected=False), title=title, app="Tool.exe", at=dict(pid=1, window_id=REAL))
    look = steady = glance = settle = read = lambda self: self
    def drive(self, what, **k):
        at = self.rows.get(int(str(k.get("element_token") or "x:0").split(":")[-1]))
        if what == "set_value": at["value"] = k["value"]
        elif what == "click" and at: at["selected"] = not at["selected"]
        return dict(ok=True, ms=1, text="", data={}, image=None)


def desk(s, w):
    d = s.desktop; s.hands.call = lambda what, **k: w.drive(what, **k); d.current = lambda: w; d.known = lambda h: w; d.windows = lambda: []; d.describe = lambda *a: ""; d.allowed = lambda pid: True; d.at = lambda x: w


def later(s, seconds):
    for d in s.terppilot.past.done: d.at -= seconds


def undo_():
    s = session(); set_, tick = (lambda i, t: dict(do="set", id=i, value=t)), lambda i: dict(do="click", id=i); NAMES = {2: "Total", 4: "Sent out"}
    real = s.outside.ask; s.outside.here.add("Codex"); s.outside.ask = lambda d: real(d, callers.Caller("Codex", "Codex"))        # he has let it in; that question is in callers_test.py
    kinds = dict(text=(set_(1, "his"), set_(2, "its"), lambda w: (w.rows[1]["value"], w.rows[2]["value"]), "old Name", "his", "old Total", "its"), tick=(tick(3), tick(4), lambda w: (w.rows[3]["selected"], w.rows[4]["selected"]), False, True, False, True))
    def his(step): how(steps=[step, DONE]); return ask(s, "do this in the window")
    def its(step, who="Codex"): r = s.outside.ask(dict(who=who, verb="act", steps=[dict({k: v for k, v in step.items() if k != "id"}, name=NAMES[step["id"]])], wait=20)); return r["status"] == "done"
    w = Sheet(); desk(s, w)
    for kind, (mine, theirs, now, a0, a1, b0, b1) in kinds.items():
        def fresh(): s.terppilot.past.done.clear(); w.__init__(); how()
        # the program changed something after him
        fresh(); r = his(mine); later(s, 20); ok = its(theirs); both = now(w) == (a1, b1)
        r = ask(s, "undo that"); check(f"{kind}: his, then Codex: undo that takes back what Codex did, and says so", ok and both and now(w) == (a1, b0) and "Codex" in r[1], (now(w), r))
        r = ask(s, "undo that"); check(f"{kind}: once more takes back his own", now(w) == (a0, b0) and "Codex" not in r[1], (now(w), r))
        # he did something after it
        fresh(); its(theirs); later(s, 20); his(mine); r = ask(s, "undo that"); check(f"{kind}: Codex, then his: his goes back, the other stays", now(w) == (a0, b1) and "Codex" not in r[1], (now(w), r))
        r = ask(s, "undo that"); check(f"{kind}: and then the one of Codex", now(w) == (a0, b0) and "Codex" in r[1], (now(w), r))
        # both at nearly the same time
        for answer, want in (("Codex", (a1, b0)), ("the one of Codex", (a1, b0)), ("mine", (a0, b1)), ("both", (a0, b0)), ("how warm is it", (a1, b1))):
            fresh(); his(mine); its(theirs); r = ask(s, "undo that"); held = now(w) == (a1, b1) and r[0] == "ask" and "Codex" in r[1]; how(); ask(s, answer)
            check(f"{kind}: within seconds of each other: he is asked, and says {answer}", held and now(w) == want, (now(w), r))
        fresh(); its(theirs); later(s, 90); r = ask(s, "undo that"); held = now(w)[1] == b1 and r[0] == "ask"; ask(s, "yes"); check(f"{kind}: only Codex, a while ago: asked first, yes does it", held and now(w)[1] == b0, (now(w), r))
        fresh(); its(theirs); later(s, 90); his(mine); r = ask(s, "undo what Codex did"); check(f"{kind}: undo what Codex did, whatever came after", now(w) == (a1, b0) and "Codex" in r[1], (now(w), r))
        fresh(); its(theirs); later(s, 20); his(mine); r = ask(s, "undo everything"); check(f"{kind}: everything is his own", now(w) == (a0, b1), (now(w), r))
    fresh(); his(set_(1, "his")); later(s, 20)
    r = s.outside.ask(dict(who="Codex", verb="act", steps=[dict(do="undo")], wait=20)); q = s.outside.ask(dict(who="Codex", verb="task", goal="undo that", wait=20))
    check("another program cannot take anything back", w.rows[1]["value"] == "his" and r["status"] == "fail" and "Put back" not in str(q), (r, q))
    # a routine of his, with a program between two of its steps, and an agent of his that finishes while the program works
    s.terppilot.past.done.clear(); w.__init__(); how(); its(set_(2, "its")); r = ask(s, "undo everything"); check("undo everything, and all of it is Codex's: it stays", w.rows[2]["value"] == "its" and "nothing" in r[1].lower(), (w.rows[2]["value"], r))
    later(s, 90); how(steps=[dict(do="undo", who="Codex"), DONE]); r = ask(s, "please sort this out for me"); check("a model that wants to take back what Codex did has to ask as well", w.rows[2]["value"] == "its" and r[0] == "ask", (w.rows[2]["value"], r)); how()
    past = undo.Past(); past.begin("run 1"); one = past.job; past.begin(None, "Codex"); past.add("text", "x"); past.add("files", "y", job=one); past.begin("run 1"); past.add("text", "z")
    check("a routine stays one request, and what his agent did stays his", past.job == one and [len(j) for j in past.jobs(who="")] == [2] and [d.said for d in past.jobs(who="Codex")[0]] == ["x"])
    return s


NEXT = """<!doctype html><title>%s</title><body><h1>%s</h1><p id=s>Working</p><button onclick="window.n=(window.n||0)+1">Next</button>"""


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.send_header("content-type", "text/html"); self.end_headers(); self.wfile.write(NEXT.replace("%s", "Queue " + self.path[1:]).encode())
    def log_message(self, *a): pass


def watch(runs=10):
    import habits, lab_chrome as lc, page
    native.kind = KIND
    port = lc.PORT + 2000; web = http.server.ThreadingHTTPServer(("127.0.0.1", port), Site); threading.Thread(target=web.serve_forever, daemon=True).start()
    p, hwnd = lc.start(Fake(call=lambda *a, **k: None), f"http://127.0.0.1:{port}/a"); time.sleep(1.5)
    how(); soak.parts.NOW = soak.parts.read("none"); now = soak.parts.NOW; now["voice"]["use"], now["ears"]["use"], now["addons"]["use"] = "none", "off", ["habits"]
    s = soak.app.Session(soak.push, {p.pid}, soak.OUT / "data/calls"); between, hand = [lambda: None], [False]
    here = [dict(window_id=hwnd, pid=p.pid, app_name="chrome.exe", title="Queue", is_on_screen=True, minimized=False, z_index=1, bounds=dict(width=900, height=700))]
    script, said = (lambda *steps, **k: how(steps=list(steps), windows=here, **k)), lambda: [m["text"] for m in soak.seen if m["t"] == "result"][-1:]
    habits.by_hand = lambda h: hand[0]; s.host.say = lambda text, exact=False: between[0]()          # between the moment it happened and the moment what he wanted after it gets its turn
    class Tab:
        def __init__(self, path): self.path = path; self.id = next(x["id"] for x in lc.pages() if x["url"].endswith(path)); self.t = lc.Tab(next(x for x in lc.pages() if x["id"] == self.id)["webSocketDebuggerUrl"]); self.js = self.t.js
        def show(self): urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{lc.PORT}/json/activate/{self.id}"), timeout=5).read(); until(lambda: any(t["selected"] and self.path[1:] in t["label"].split() for t in page.tabs(hwnd)), 5); time.sleep(.2)
        n = property(lambda self: self.js("window.n||0"))
        def says(self, text, title=False): self.js(f"document.getElementById('s').textContent={json.dumps(text)};" + f"document.title={json.dumps(text + ' Queue ' + self.path[1:])}" * title)
        def close(self): self.t.close(); urllib.request.urlopen(f"http://127.0.0.1:{lc.PORT}/json/close/{self.id}", timeout=5).read()
    def set_(tab):              # he asks for it while that tab is showing
        tab.says("Working", True); tab.show(); script(dict(do="habit", act="watch", what="it is finished", shows="Finished", then="press next"), dict(do="done", say="ok"))
        r = ask(s, "tell me when it says finished and then press next"); script(); soak.seen.clear(); return r
    done = lambda: until(lambda: [m for m in soak.seen if m["t"] == "result"], 15)
    lc.tab(f"http://127.0.0.1:{port}/b"); time.sleep(1); a, b = Tab("/a"), Tab("/b")
    r = set_(a); a.says("Finished"); done(); check("the tab is showing: it is pressed there", (a.n, b.n) == (1, 0), (a.n, b.n, r, said())); had, bad = a.n, []
    for n in range(runs):       # he works in another tab when it happens
        set_(a); b.show(); a.says("Finished", True); done(); bad += [] if (a.n, b.n) == (had + n + 1, 0) else [(n, a.n, b.n, said())]
    check(f"he went to another tab: {runs} times pressed in the watched one, never in the other", not bad, (a.n - had, b.n, bad[:3]))
    def held(name, then, word, back=lambda: None):          # something changes before its turn comes: nothing is pressed anywhere, and he hears why
        had = a.n, b.n; set_(a); between[0] = then; a.says("Finished", True); done(); between[0] = lambda: None; time.sleep(.5); now, told = (a.n, b.n), said()
        check(name, now[1] == had[1] and now[0] in (0, had[0]) and len([m for m in soak.seen if m["t"] == "result"]) == 1 and word in told[0], (had, now, told)); back()
    hand[0] = True; held("he is typing in the other tab: that one is not taken away from him", b.show, "busy in another tab"); hand[0] = False
    was, habits.STILL_SO = getattr(habits, "STILL_SO", 0), 0
    held("it waited for long, and it is not so any more", lambda: (a.says("Working again", True), time.sleep(.1)), "not so any more"); r = set_(a); n = a.n; a.says("Finished"); done(); check("it waited for long, and it still is", a.n == n + 1, (n, a.n, said())); habits.STILL_SO = was
    # the internet goes away in the middle of a request, and he goes on to another tab
    lost = lambda: until(lambda: any("cannot be reached" in x for x in soak.texts("step")), 25)
    a.show(); soak.seen.clear(); script(claude="offline"); soak.net.off(); out = []; t = threading.Thread(target=lambda: out.append(ask(s, "do what the page says", 60))); t.start(); lost()
    b.show(); there = page.Page(None, p.pid, hwnd).read(); script(dict(do="click", id=next(i for i, r in there.rows.items() if r["label"] == "Next")), dict(do="done", say="ok")); n = a.n, b.n; time.sleep(1); soak.net.on(); t.join(40)
    check("the internet was away, he is in another tab now: nothing is pressed there", (a.n, b.n) == n and out and "another page" in out[0][1], (n, a.n, b.n, out))
    a.show(); soak.seen.clear(); script(claude="offline"); soak.net.off(); out = []; t = threading.Thread(target=lambda: out.append(ask(s, "do what the page says", 60))); t.start(); lost()
    there = page.Page(None, p.pid, hwnd).read(); script(dict(do="click", id=next(i for i, r in there.rows.items() if r["label"] == "Next")), dict(do="done", say="ok")); n = a.n, b.n; soak.net.on(); t.join(40)
    check("he stayed: it goes on by itself", (a.n, b.n) == (n[0] + 1, n[1]), (n, a.n, b.n, out))
    def away(): a.js(f"location.href='http://localhost:{port}/a'"); time.sleep(1.5)
    held("another site is in that tab now", away, "Another site", lambda: (a.js(f"location.href='http://127.0.0.1:{port}/a'"), time.sleep(1.5)))
    n = b.n; set_(a); between[0] = lambda: (a.close(), time.sleep(.5)); a.says("Finished"); done(); check("the tab is closed: nothing is pressed in the next one", b.n == n and "is closed" in said()[0], (n, b.n, said()))
    b.t.close(); lc.stop(); web.shutdown(); return s


class Pad(made.Page):
    """A window with one box, that only takes what is typed into it."""
    text = ""
    def __init__(self, n): self.box = dict(role="Edit", label="Letter", value=""); super().__init__(self.box, title="Pad", at=dict(window_id=n, pid=1)); self.text = ""
    look = steady = glance = settle = lambda self: self
    def read(self): return self
    def cursor(self): return self.box
    def lines(self, box): return True
    def write(self, text, many): self.text += text
    def key(self, k): self.text = self.text[:-1]


SAID = "Dear Anna, the diagnosis is not good.", "Please tell nobody before Friday.", "I will call you on Sunday."


def dictate_(runs=5):
    import dictate
    s = session(); d, press, clip = s.desktop, [False], []; d.watching = False; time.sleep(.3)
    def touched(s): was, press[0] = press[0], False; return was and s.desktop.front
    real, dictate.touched = getattr(dictate, "touched", None), touched
    dictate.privacy.names.shut = lambda *a: False; dictate.Box.before = lambda self, n: self.window.text[-n:]
    dictate.Box.here = lambda self, session: d.front == self.window.at["window_id"]
    d.describe = lambda *a: ""; s.terppilot.risk = lambda step, w: None; s.host.addons["system"] = Fake(clip=Fake(text=clip.append), DO=(), quick=lambda *a: None, stop=lambda: None, close=lambda: None); pads = {}
    def fresh(): pads.clear(); pads.update({n: Pad(n) for n in (1, 2)}); clip.clear(); front(1)
    def front(n): d.front = n; d.current = lambda: pads[n]
    def his(n): front(n); press[0] = True; time.sleep(.15)
    def begin(key=False): s.before_it = ""; s.dictation = dictate.Dictation(s); s.dictation.start(key); s.mode = "dictate"; time.sleep(.05)
    def ran(): return [m["what"] for m in soak.got("claude") if 'Goal: "bring up the team chat"' in m["what"]]
    whole = " ".join(SAID)
    for key in (False, True):
        bad, took = [], []
        for n in range(runs):
            fresh(); how(); begin(key); had = len(ran())
            def say(text): s.dictation.text = " ".join(filter(None, (s.dictation.text, text))) if key else (s.dictation.add(text), s.dictation.text)[1]
            say(SAID[0]); t = threading.Thread(target=lambda: s.host.do("bring up the team chat"), daemon=True); t.start(); time.sleep(.1)       # a schedule falls due
            front(2); say(SAID[1]); time.sleep(.1); say(SAID[2]); early = len(ran()) - had; other = pads[2].text; front(1); time.sleep(.2)       # some window comes up all the same, and goes again
            at = time.time(); s.dictation.raw, s.dictation.old = "", s.dictation.text; s.dictation.finish(); ok = until(lambda: len(ran()) > had, 5); took.append(time.time() - at)
            if other or pads[2].text or pads[1].text != whole or early or not ok or took[-1] > 2: bad.append((other, pads[2].text, pads[1].text, early, ok, took[-1]))
        check(f"{'held' if key else 'tapped'}: {runs} times all three sentences in his box, none in the other, and what was due runs after it", not bad, (f"{max(took):.2f} s after at most", bad[:2]))
    fresh(); begin(); s.dictation.add(SAID[0]); his(2); s.dictation.add(SAID[1]); s.dictation.add("Done."); check("he clicks into another box himself: it goes on there", (pads[1].text, pads[2].text) == SAID[:2], (pads[1].text, pads[2].text))
    fresh(); begin(); s.dictation.add(SAID[0]); front(2); s.dictation.add(SAID[1]); his(2); time.sleep(.2); looked = pads[2].text; s.dictation.add(SAID[2]); s.dictation.add("Done.")
    check("he clicks into the one that came up: what he said before that stays out of it, and is copied", looked == "" and (pads[1].text, pads[2].text, clip) == (SAID[0], SAID[2], [SAID[1]]), (looked, pads[1].text, pads[2].text, clip))
    fresh(); had = len(ran()); how(claude="offline"); threading.Thread(target=lambda: ask(s, "what is on", 10), daemon=True).start(); time.sleep(.3); time.sleep(.1); t = threading.Thread(target=lambda: s.host.do("bring up the team chat"), daemon=True); t.start(); time.sleep(.1); begin(); how(); time.sleep(1.5); early = len(ran()) - had; s.dictation.drop(); check("it was in line already when he began to dictate: it waits too", early == 0 and until(lambda: len(ran()) > had, 3), early)
    fresh(); begin(); s.dictation.add(SAID[0]); front(2); s.dictation.add(SAID[1]); told = soak.texts("mode")[-1]; s.dictation.add("Done."); check("he says done while the other window is still there: the rest is copied, and he hears it", pads[2].text == "" and pads[1].text == SAID[0] and clip == [SAID[1]] and "copied" in soak.texts("mode")[-1] and "Click back" in told, (told, clip, soak.texts("mode")[-1]))
    fresh(); begin(True); s.dictation.text = s.dictation.old = whole; front(2); s.dictation.finish(); check("held, and let go while another window is in front: copied, not typed there", pads[1].text == pads[2].text == "" and clip == [whole], (pads[2].text, clip))
    fresh(); begin(); s.dictation.add(SAID[0]); s.dictation.add("Stop."); check("stop, said alone, ends it", not s.dictation.on and pads[1].text == SAID[0], pads[1].text)
    fresh(); begin(); s.dictation.add("Stop at the bakery."); s.dictation.add("Done."); check("stop in a sentence is text", pads[1].text == "Stop at the bakery.", pads[1].text)
    # a question comes up while he dictates
    fresh(); begin(); s.dictation.add(SAID[0]); yes = []; t = threading.Thread(target=lambda: yes.append(s.approve("Send it", "")), daemon=True); t.start(); until(lambda: s.pending)
    s.dictation.add("Yes."); s.dictation.add(SAID[1]); time.sleep(.2); open_ = bool(s.pending) and not yes and pads[1].text == SAID[0]; s.answer(False, "key"); until(lambda: yes, 3); time.sleep(.2); mid = pads[1].text; s.dictation.add("Done.")
    check("a question comes up: nothing is typed, a spoken yes is no answer, and then it goes on", open_ and yes == [False] and mid == " ".join(SAID[:2]), (open_, yes, mid))
    fresh(); n = len(ran()); got = []; how(claude="offline"); threading.Thread(target=lambda: ask(s, "what is on", 10), daemon=True).start(); time.sleep(.4); threading.Thread(target=lambda: got.append(s.errand("bring up the team chat", 1, waits=True)), daemon=True).start(); time.sleep(.1); begin(); how(); time.sleep(3.5); early = len(ran()) - n, list(got); s.dictation.drop(); check("he dictates for longer than it may wait: it still gets its turn", early == (0, []) and until(lambda: got, 5) and got[0]["status"] != "error" and len(ran()) == n + 1, (early, got))
    # the look at which window is in front comes five times a second; he pressed the key right after he changed windows
    fresh(); d.watching = True; look, d.look = d.look, lambda: front(2); begin(); s.dictation.add(SAID[0]); d.watching, d.look = False, look; s.dictation.add("Done."); check("he changed windows just before he began: it goes into the one he is in", (pads[1].text, pads[2].text) == ("", SAID[0]), (pads[1].text, pads[2].text))
    fresh(); begin(); r = ask(s, "what is on", 10); check("what he types in the bar himself still runs", r[1] == "Fine.", r); free = s.outside.free(False), s.outside.free(True); s.dictation.drop(); check("another program waits, unless it only looks", free == (False, True) and until(lambda: s.outside.free(False), 3), free)
    fresh(); begin(); got = []; t = threading.Thread(target=lambda: got.append(s.host.do("bring up the team chat"))); t.start(); time.sleep(.1); s.stop(); t.join(3); check("stop: what was due is dropped too, and the bar says so", got and got[0]["status"] == "stopped" and any("team chat" in m.get("text", "") for m in soak.seen if m["t"] == "result"), got)
    check("a look at the real keys works, and nothing breaks", real(s) in (True, False)); return s


def real(runs=5):
    """The same with real boxes: one of a normal window, one of a page. The other window comes up in the middle and goes again."""
    import desk as windows, dictate, dictate_test, lab_chrome as lc, page
    from hands import Hands; from pilot import TerpPilot, Window
    native.kind = KIND; soak.subprocess.Popen = soak.real; h = Hands("rightplace"); press = [False]
    def touched(s): was, press[0] = press[0], False; return was and s.desktop.front
    dictate.touched = touched; k = windows.Desk("pad", "pad.ps1"); one = next(x for x in h.call("list_windows")["data"]["windows"] if x["pid"] == k.pid and x["title"])["window_id"]
    web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None, __init__=lambda s, *a: http.server.SimpleHTTPRequestHandler.__init__(s, *a, directory=str(Path(__file__).parent)))))
    threading.Thread(target=web.serve_forever, daemon=True).start(); p, two = lc.start(h, f"http://127.0.0.1:{web.server_port}/write.html"); time.sleep(1.5)
    tab = lc.Tab(next(x for x in lc.pages() if "write.html" in x["url"])["webSocketDebuggerUrl"]); note = lambda: said(plain).strip(); letter = lambda: tab.js("(e=>e.value??e.innerText)(document.getElementById('body'))").strip()
    def window(hwnd): made = Window(h, k.pid, one) if hwnd == one else page.Page(h, p.pid, two); made.app = "pad" if hwnd == one else "chrome.exe"; return made
    def said(box): t = dictate.c.create_unicode_buffer(400); native.u.SendMessageW(native.w.HWND(box), 0xD, 400, t); return t.value
    def empty(): Path(f"{k.path}.go").write_text("plain"); time.sleep(.25); native.u.SendMessageW(native.w.HWND(plain), 0xC, 0, ""); tab.js("(e=>{e.focus();e.value!==undefined?e.value='':e.innerText=''})(document.getElementById('body'))"); time.sleep(.3)
    def edit(): g = dictate.GUI(); g.size = dictate.c.sizeof(g); native.u.GetGUIThreadInfo(native.u.GetWindowThreadProcessId(one, None), dictate.c.byref(g)); return g.focus
    Path(f"{k.path}.go").write_text("plain"); time.sleep(.3); plain = edit()
    for name, his, other, mine, theirs in (("a normal window", one, two, note, letter), ("a page", two, one, letter, note)):
        bad = []
        for n in range(runs):
            empty(); s, d, _ = dictate_test.pad(); d.drop(); s.hands, s.terppilot.risk = h, TerpPilot(h, None, lambda *a: False).risk; s.desktop = Fake(front=his); s.desktop.current = lambda: window(s.desktop.front); d = dictate.Dictation(s); d.start()
            d.add(SAID[0]); s.desktop.front = other; d.add(SAID[1]); d.add(SAID[2]); between = theirs(); s.desktop.front = his; time.sleep(.6); d.add("Done."); want = " ".join(SAID); until(lambda: mine() == want, 2)
            if mine() != want or between or theirs(): bad.append((mine(), between, theirs()))
        check(f"{name}: {runs} times all of it there, and nothing in the other window", not bad, bad[:2])
    empty(); s.desktop.front = one; d = dictate.Dictation(s); d.start(); d.add(SAID[0]); s.desktop.front = two; press[0] = True; time.sleep(.15); d.add(SAID[1]); until(lambda: letter() == SAID[1], 2); d.drop()
    check("he goes there himself: it goes on there", (note(), letter()) == SAID[:2], (note(), letter())); tab.close(); lc.stop(); k.close(); web.shutdown(); return h


PARTS = dict(undo=undo_, watch=watch, dictate=dictate_, real=real)
if __name__ == "__main__":
    for part in [x for x in sys.argv[1:] if x in PARTS] or ["undo", "dictate"]:
        print("==", part, flush=True); s = None
        try: s = PARTS[part](*[int(x) for x in sys.argv[2:] if x.isdigit()])
        except Exception as e: import traceback; traceback.print_exc(); check(f"{part} ran", False, repr(e))
        s and s.close()
    check("no thread died", not soak.died, soak.died)
    for p in soak.psutil.Process().children(recursive=True):
        try: p.kill()
        except soak.psutil.Error: pass
    print("FAILED: " + ", ".join(failed) if failed else "rightplace: all good", flush=True); os._exit(bool(failed))
