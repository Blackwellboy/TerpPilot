"""The bar beside a screen reader. No screen reader is on this PC, so a stand-in listens where every screen reader listens: to what Windows
passes on when a page changes something that is to be read out. It writes down each text, whether it may interrupt, and when. Then a yes with one
key and with a resting mouse, and at the end all of it in the real app with a scripted planner. No model, no microphone, no sound.

    python lab/aside.py lab/screenreader_test.py            all of it
    python lab/aside.py lab/screenreader_test.py today      only what it hears, for a look
"""
from here import LAB, ROOT, SCRATCH
import ctypes as c, json, os, shutil, subprocess, sys, threading, time, zlib
from ctypes import wintypes as w
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
if not os.environ.get("TERPPILOT_LAB"): sys.exit("run this through lab/aside.py")
import comtypes, comtypes.client
import choices_test as C                    # its pretend model server, and a setup file of its own
from choices_test import check, until
sys.path[:0] = [ROOT, LAB]
import access, app, bar_test, stage
OUT = Path(SCRATCH + "/reader-test"); PORT = 20000 + zlib.crc32(("reader" + os.environ["TERPPILOT_LAB"]).encode()) % 20000


class Listener:
    """What a screen reader is told, in the order it is told: [(seconds, "alert" or "live" or "focus", text)]"""
    KINDS = {0x2: "alert", 0x8019: "live", 0x8005: "focus"}

    def __init__(self, pid):
        self.pid, self.got, self.t0 = pid, [], time.perf_counter(); threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        comtypes.CoInitialize(); comtypes.client.GetModule("oleacc.dll"); from comtypes.gen.Accessibility import IAccessible
        u, o = c.windll.user32, c.oledll.oleacc
        def text(a, child=0, deep=0):
            try: name, role = a.accName(child) or "", a.accRole(child)
            except Exception: return ""
            if child or deep > 8 or name and role not in (0x9, 0x10, 0x14, 0x2B): return name
            n = a.accChildCount; kids, count = (comtypes.automation.VARIANT * max(1, n))(), c.c_long()
            if n: o.AccessibleChildren(a, 0, n, kids, c.byref(count))
            return " | ".join(filter(None, (text(k.value.QueryInterface(IAccessible), 0, deep + 1) if hasattr(k.value, "QueryInterface") else text(a, k.value, deep + 1) for k in kids[:count.value]))) or name
        def heard(_, event, hwnd, obj, child, *__):
            if event not in self.KINDS: return
            a, v = c.POINTER(IAccessible)(), comtypes.automation.VARIANT()
            try: o.AccessibleObjectFromEvent(w.HWND(hwnd), obj, child, c.byref(a), c.byref(v)); said = text(a, v.value or 0)
            except Exception as e: said = f"({type(e).__name__})"
            self.got.append((round(time.perf_counter() - self.t0, 2), self.KINDS[event], said))
        self.keep = proc = c.WINFUNCTYPE(None, w.HANDLE, w.DWORD, w.HWND, w.LONG, w.LONG, w.DWORD, w.DWORD)(heard); u.SetWinEventHook.restype = w.HANDLE
        for low, high in ((0x2, 0x2), (0x8005, 0x8005), (0x8019, 0x8019)): u.SetWinEventHook(low, high, None, proc, self.pid, 0, 0)
        m = w.MSG()
        while u.GetMessageW(c.byref(m), None, 0, 0) > 0: u.DispatchMessageW(c.byref(m))

    def take(self, wait=1.0):
        time.sleep(wait); got, self.got = self.got, []; return [(k, t) for _, k, t in got]


class Bar:
    """The real window of the bar, and what a screen reader is told by it."""
    def __init__(self, *more):
        shutil.rmtree(OUT, ignore_errors=True); (OUT / "data").mkdir(parents=True)
        self.server = s = app.Server(port=PORT, logs=OUT / "data/calls"); s.run(); self.p = stage.shell(PORT, s.key, OUT / "data/shell.json", "--show-in-captures=1", "--test", *more); self.reader = Listener(self.p.pid)
        end = time.time() + 20
        while not (getattr(s, "windows", None) and s.socket) and time.time() < end: time.sleep(.05)
        s.push(t="ready", learned=9); time.sleep(1)
    def js(self, code): return bar_test.ask(self.server, window="capsule", js=code)
    def push(self, **m): self.server.push(**m)
    def close(self): subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.p.pid)], capture_output=True)


MAIL = dict(t="hold", head="Send this to ada@practice.test?", sub=["Outlook"], yes="Send", no="Keep it", what="Send", body="Noon at the usual place?")


CALL, NONE = "pc={close(){}};mood='listening';rest();1", "pc=null;mood='idle';rest();1"
SENT = "The mail to Ada is sent. She has it now, and I will tell you when she writes back."


def spoken(b, text):
    """As the live voice hands it over: a few letters more each time."""
    parts = text.split()
    for n in range(1, len(parts) + 1): b.push(t="said", text=" ".join(parts[:n]), final=n == len(parts)); time.sleep(.03)


def beside(b):
    """What the screen reader is given, in both ways to share the work."""
    r, sent = b.reader, lambda: [m for _, m in list(b.server.seen.queue) if m.get("t") == "answer"]
    b.server.set(reader="text"); time.sleep(1.2); b.js(CALL); r.take(.6); wrong, heard = [], []
    for n in range(10):                 # ten questions in a call, each with work before it and an answer after it
        who, what = f"ada{n}@practice.test", f"Noon at place {n}?"
        for step in ("Opening Outlook", f"Writing to {who}"): b.push(t="step", text=step, ok=True); time.sleep(.1)
        b.push(**dict(MAIL, head=f"Send this to {who}?", body=what, of=f"q{n}")); got = r.take(.7); asks = [t for k, t in got if who in t and what in t]; b.push(t="held", yes=n % 2 == 0); spoken(b, f"{SENT} That was number {n}."); after = r.take(.8); heard.append(after)
        if len(asks) != 1 or got[-1:] != [("live", asks[0])] or "Say yes or no" not in asks[0]: wrong.append(("question", n, got))
        if [t for _, t in after] != [f"{SENT} That was number {n}."]: wrong.append(("answer", n, after))
    check("ten questions in a call: each is given to the reader once, with all of it, and nothing after it", not [x for x in wrong if x[0] == "question"], wrong[:2]); check("ten answers that come in pieces: each is given once, whole, and the question is not read again", not [x for x in wrong if x[0] == "answer"], wrong[:2])
    check("the bar has not taken the keyboard", b.js("document.hasFocus()") is False); check("a question does not interrupt as an alert box and as text", b.js("$('ask').getAttribute('role')") == "dialog")
    b.push(t="said", text="Two.", final=True); time.sleep(.1); b.push(t="said", text="Three.", final=True); got = r.take(1.5); check("two short answers right after each other: both, in order", [t for _, t in got] == ["Two.", "Three."], got)
    b.push(t="job", text="Look for it"); time.sleep(.1)
    for n in range(4): b.push(t="step", text=f"Step {n}", ok=True); time.sleep(.3)
    got = r.take(1.8); check("steps: only the one that lasts", [t for _, t in got] == ["Step 3"], got); b.push(t="result", status="done", text="", ms=900); r.take(.5)
    b.push(**dict(MAIL, of="long", body="word " * 900)); got = r.take(); check("a very long text is cut, and the reader says so", len(got) == 1 and len(got[0][1]) < 1600 and "more letters" in got[0][1], got); spoken(b, "Wait, it is still open."); got = r.take(); check("what is said while it is open is read, and the question stays on the card", [t for _, t in got] == ["Wait, it is still open."] and b.js("holding&&$('line').textContent.includes('ada@')"), got); b.push(t="held", yes=False); r.take()
    b.push(t="mode", to="count", text="Blue mugs: 14", sub="4 of 12"); b.push(t="saying", text="Blue mugs, fourteen."); b.push(t="mode", to="count", text="Blue mugs: 14", sub="5 of 12"); got = r.take(1.5); check("counting out loud: each number once", [t for _, t in got] == ["Blue mugs, fourteen."], got); b.push(t="mode", to="", text="Listening"); r.take()
    b.push(**dict(MAIL, of="one")); b.push(t="held", yes=False); b.push(**dict(MAIL, of="two")); got = r.take(1.5); check("the same question again at once is another question, and is given again", len([t for _, t in got if "ada@" in t]) == 2, got); b.push(t="held", yes=False); r.take()
    b.js(NONE); r.take(); b.push(**dict(MAIL, of="nocall")); got = r.take(); check("without a call the same, with the keys", len(got) == 1 and "Alt + Y" in got[0][1] and "Say yes" not in got[0][1], got); b.push(t="held", yes=False); r.take()
    b.js("write(true);1"); r.take(); b.push(t="job", text="Find a train"); b.push(t="step", text="Clicked Search", ok=True); got = r.take(2); b.push(t="result", status="done", text="It leaves at ten.", ms=900); after = r.take(); check("the text box is open: what stands over it is not read a second time", [t for k, t in got if k != "focus"] == ["Clicked Search"] and [t for k, t in after if k != "focus"] == ["It leaves at ten."], (got, after)); b.js("write(false);1"); r.take()
    b.server.set(reader="voice"); time.sleep(.3); b.js(CALL); r.take(); b.push(t="job", text="Look for it"); b.push(t="step", text="Opening Outlook", ok=True); time.sleep(1.8); b.push(**dict(MAIL, of="v")); time.sleep(.5); b.push(t="held", yes=True); spoken(b, SENT); got = r.take(1.8); check("\"Terp talks\", in a call: the reader is given nothing at all", got == [], got)
    b.js(NONE); r.take(); b.push(t="saying", text="It is four."); got = r.take(); check("without a call nobody would say it, so the reader does", [t for _, t in got] == ["It is four."], got)
    mic = "mic={getAudioTracks:()=>[track]};window.track={enabled:true,muted:false};1"; b.js(mic); b.push(**dict(access.told(), talks=True, shut=True)); time.sleep(.2); off = b.js("track.enabled"); b.push(**dict(access.told(), talks=False, shut=False)); time.sleep(.2); check("the reader can be heard: the microphone rests, and comes back", off is False and b.js("track.enabled") is True, off)
    b.js("$('mute').onclick();1"); b.push(**dict(access.told(), talks=True, shut=True)); b.push(**access.told()); time.sleep(.2); check("he muted it himself: it stays muted", b.js("track.enabled") is False); b.js("$('mute').onclick();mic=null;1"); check("nobody answered a question in all that", sent() == [], sent()); b.server.set(reader="off"); r.take()


def answers(b):
    """One key, and the mouse that rests."""
    sent = lambda: [m["yes"] for _, m in list(b.server.seen.queue) if m.get("t") == "answer"]; lit = lambda: b.js("[...document.querySelectorAll('.marked')].map(e=>e.id).join()"); shot = lambda name: bar_test.ask(b.server, window="capsule", picture=str(OUT.parent / f"{name}.png"))
    press = lambda of="k": b.push(t="onekey", of=of); shut = lambda: (b.push(t="held", yes=False), time.sleep(.4)); n = [0]
    def ask(cursor=None): b.push(**dict(MAIL, of="k", dwell="hover")); time.sleep(.15); n[0] = len(sent())
    new = lambda: sent()[n[0]:]
    b.server.set(answer="buttons"); time.sleep(.3); ask()
    check("buttons or keys: no scanning and no invitation to say yes", lit() == "" and b.js("spokenCard().includes('Alt + Y') && !spokenCard().includes('Say yes')"))
    check("even beside right-to-left text the shortcuts stay in yes/no order", b.js(r"""
        answerHint().startsWith('\u2066') && answerHint().endsWith('Alt + Y / Alt + N\u2069') &&
        ['yes','no'].every(id=>{const button=$(id),key=button.querySelector('kbd');
            return key.dir==='ltr' && key.textContent.replaceAll(' ','')===button.getAttribute('aria-keyshortcuts')})
    """))
    b.server.set(answer="usual"); time.sleep(.3); press(); time.sleep(.4)
    check("the open card still needs a deliberate press", new() == [] and b.js("answerHint().includes('Alt + Y')"))
    bar_test.ask(b.server, window="capsule", keys=[dict(type="keyDown", keyCode="Y", modifiers=["alt"]), dict(type="keyUp", keyCode="Y", modifiers=["alt"])])
    check("Alt + Y answers the open card", until(lambda: new() == [True]), new()); shut()
    b.js(NONE); b.server.set(answer="key", pace=1); time.sleep(.3); ask(); check("one key: No is marked first, and the card says how", lit() == "no" and "Press F9" in b.js("$('sub').textContent"), (lit(), b.js("$('sub').textContent"))); press(); time.sleep(.2); check("a press in the first moment is none", new() == [])
    check("then Yes", until(lambda: lit() == "yes", 3)); press(); time.sleep(.15); check("a press that comes a little late, meant for No, is no yes", new() == [] and b.js("holding")); shot("key"); press("another"); time.sleep(.4); check("a key press for another question is none", new() == []); press(); press(); press(); time.sleep(.3); check("the key on Yes is one yes, however often it is pressed", new() == [True], new()); shut()
    ask(); check("(No is marked)", until(lambda: b.js("lit==='no'&&!tooSoon()"), 3)); press(); time.sleep(.2); check("the key on No is a no", new() == [False], new()); shut(); press(); time.sleep(.2); check("no question: the key does nothing", new() == [False] and lit() == "")
    ask(); seen = set(); end = time.time() + 5
    while time.time() < end: seen.add(lit()); time.sleep(.1)
    check("nobody presses for five rounds: no answer, and it goes on", new() == [] and seen == {"no", "yes"}, (new(), seen)); b.push(t="onekey", of="k", lost=True); time.sleep(.3); check("another program owns the key: it says so, and marks nothing", lit() == "" and "another program" in b.js("$('sub').textContent"), b.js("$('sub').textContent")); shut()
    # the mouse, as the window itself is given it
    b.server.set(answer="rest", pace=1); time.sleep(.3)
    at = lambda name: b.js(f"(r=>[r.left+r.width/2,r.top+r.height/2])($('{name}').getBoundingClientRect())"); move = lambda x, y, on=None: (bar_test.ask(b.server, window="capsule", keys=[dict(type="mouseMove", x=round(x), y=round(y), globalX=round((on or (x, y))[0]) + 500, globalY=round((on or (x, y))[1]) + 500)]), time.sleep(.05))          # on: where on the screen, if the bar moved and not the mouse. Two moves within one picture are one for the page
    ask(); time.sleep(.8); yes, no, away = at("yes"), at("no"), at("line"); check("the card says how", "Rest the mouse" in b.js("$('sub').textContent")); move(*away); move(*yes); time.sleep(.5); shot("rest"); part = b.js("$('yes').style.getPropertyValue('--rest')"); move(*away); time.sleep(.9); check("the mouse only passes over Yes: no answer, and what was filled is empty again", new() == [] and 20 < float(part.strip("%") or 0) < 80 and b.js("$('yes').style.getPropertyValue('--rest')") == "", (new(), part))
    t = time.time(); move(*yes); done = until(lambda: new(), 3); took = time.time() - t; check("it rests there for the whole second: yes, once", done and new() == [True] and .95 <= took < 1.6, (new(), took)); time.sleep(1.4); move(yes[0] + 2, yes[1]); time.sleep(1.2); check("it stays lying there: not again", new() == [True], new()); shut()
    check("a hover has its own permission, separate from a click", [m.get("of") for _, m in list(b.server.seen.queue) if m.get("t") == "answer"][-1:] == ["hover"])
    ask(); move(yes[0] + 1, yes[1]); time.sleep(.8); move(yes[0], yes[1]); time.sleep(1.4); check("the next question opens under the mouse: nothing is pressed", new() == [], new()); move(*away); move(*no); until(lambda: new(), 3); check("away and onto No: a no", new() == [False], new()); shut()
    move(*yes); ask(); time.sleep(.8); move(yes[0] + 1, yes[1]); time.sleep(1.3); quiet = new() == []; move(*away); move(*yes); check("it lay on Yes, goes away and comes back: then it counts", until(lambda: new(), 3) and quiet and new() == [True], (quiet, new())); shut()
    ask(); time.sleep(.8); move(*away); move(*away); move(*yes, on=away); time.sleep(1.4); check("the bar slides under a mouse that lies still: nothing is pressed", new() == [], new()); move(yes[0] + 6, yes[1]); check("then he moves it a little there: yes", until(lambda: new(), 3) and new() == [True], new()); shut()
    b.push(t="job", text="Send it"); time.sleep(.4); stop = at("main"); ask(); time.sleep(.8); there = b.js(f"(r=>[Math.min(Math.max({stop[0]},r.left+6),r.right-6),Math.min(Math.max({stop[1]},r.top+4),r.bottom-4)])($('yes').getBoundingClientRect())"); move(*away); move(*there); until(lambda: new(), 3); b.push(t="held", yes=True); time.sleep(.3); under = b.js(f"(document.elementFromPoint({there[0]},{there[1]})||{{}}).id"); time.sleep(1.6); check("his yes by resting closes the card, and Stop comes up under the mouse: it is not pressed", new() == [True] and not [m for _, m in list(b.server.seen.queue) if m.get("t") == "stop"], (new(), under)); print("  under the mouse then:", under or "nothing"); b.push(t="result", status="done", text="Done: Sent", ms=900); time.sleep(.3)
    b.push(t="job", text="Look for it"); time.sleep(.4); n[0] = len(sent()); stops = lambda: [m for _, m in list(b.server.seen.queue) if m.get("t") == "stop"]; b.js("window.calls=0;window.call=()=>{calls++};1"); main = at("main"); move(main[0] - 120, main[1]); move(*main); time.sleep(.5); b.push(t="result", status="done", text="Done: Found it", ms=900); time.sleep(1.2)
    check("the mouse rests on Stop, and the work ends meanwhile: Talk is not pressed", b.js("calls") == 0 and not stops() and b.js("$('main').textContent") != "Stop", (b.js("calls"), b.js("$('main').textContent")))
    b.push(t="job", text="Look for it"); still = lambda: b.js("$('main').textContent") == "Stop" and (at("main"), time.sleep(.15))[0] == at("main"); until(still, 4)          # the bar opens, and Stop goes along with it
    main = at("main"); move(main[0] - 120, main[1]); move(*main); check("(on Stop for the whole second it stops)", until(stops, 4), (main, at("main"), b.js("JSON.stringify([bed&&bed.id,came,lies,lay,mouse,$('main').textContent,$('main').disabled,A.answer,A.pace])"))); b.push(t="result", status="stopped", text="Stopped.", ms=900); time.sleep(.3); move(5, 5)
    b.server.set(answer="usual"); time.sleep(.3); ask(); time.sleep(.8); move(*away); move(*yes); time.sleep(1.4); check("the usual way a resting mouse and the key do nothing", new() == [] and lit() == ""); press(); time.sleep(.2); check("(nor does the key)", new() == []); shut()


def real():
    """The whole app: a request, a scripted planner that starts an agent, the question, the one key, and what the log says."""
    import workers
    A, a = C.serve("Anna", "small-one"); C.choices.SERVERS = {a: "Ollama"}; C.accounts.state, C.accounts.used = lambda who: "in", lambda s=None: []
    job, end = '{"do":"work","act":"start","name":"Invoices","ask":"delete the old invoices"}\n', '{"do":"done","say":"An agent is on it."}'          # he never said delete, so he is asked
    C.write(f'[brain]\nuse = "local"\naddress = "{a}"\nmodel = "small-one"\n[voice]\nuse = "none"\n[ears]\nuse = "off"\n[addons]\nuse = ["workers"]\n')

    class Fake:
        """Claude Code without Claude: it takes its orders and does nothing."""
        def __init__(self): self.orders, self.unread, self.worker, self.ready, self.p, self.n, self.box, self.job = [], set(), None, threading.Event(), self, -1, None, workers.bundle(); self.ready.set()
        def poll(self): return None
        def ask(self, *_, **__): pass
        def tell(self, text): self.orders.append(text)
        def close(self): pass
    workers.WORK, workers.Workers.hatch, workers.Workers.ready = C.HOME / "work", lambda team: Fake(), lambda team: team.tools.set()
    access.wants.update(reader="auto", answer="usual", pace=2); names = {1: "nvda.exe"}; access.running, access.called = lambda: list(names), lambda p: names[p]                 # as if NVDA ran
    made, P = [], access.Press; access.Press = lambda *a: made.append(P(*a)) or made[-1]
    (C.HOME / "data").mkdir(parents=True, exist_ok=True); (C.HOME / "data/settings.json").write_text(json.dumps(dict(answer="key", pace=1))); server = app.Server(port=PORT, logs=C.HOME / "data" / "calls"); app.DATA = C.HOME / "data"

    def ready(server):
        try:
            js = lambda code: bar_test.ask(server, window="capsule", js=code); s = server.session; until(lambda: getattr(server, "windows", None)); check("the app finds the reader by itself, and tells the bar", until(lambda: js("A.mode") == "text", 8) and js("A.name") == "NVDA", js("JSON.stringify(A)"))
            pid = c.c_ulong(); c.windll.user32.GetWindowThreadProcessId(w.HWND(server.windows["capsule"]), c.byref(pid)); r = Listener(pid.value); time.sleep(1.5); r.take()
            for yes in (False, True):
                n, got = len(s.host.workers.all), []; A.plan["say"] = [job + end]; t = threading.Thread(target=lambda: got.append(s.errand("look into my invoices and clean up", 60)), daemon=True); t.start(); until(lambda: s.pending and made and made[-1].id and js("holding"), 20); A.plan["say"] = [end]; time.sleep(.75)
                said = [x for _, x in r.take(.2) if "delete the old invoices" in x]; check("the question is given to the reader once", len(said) == 1 and "Press F9" in said[0], said); s.settled("yes", time.perf_counter()); time.sleep(.2); check("a spoken yes does not count here", s.pending is not None)
                if yes: until(lambda: js("lit==='yes'&&now()-litAt>400"), 5)
                else: until(lambda: js("lit==='no'"), 5)
                app.native.u.PostThreadMessageW(made[-1].id, 0x312, access.HOTKEY, 0); t.join(20); check("the key on Yes starts the agent" if yes else "the key on No: nothing is started", len(s.host.workers.all) == n + yes and not t.is_alive() and not s.pending, (got, len(s.host.workers.all))); check("the key is given back", not made[-1].is_alive()); r.take(1)
            log = [json.loads(x) for f in (C.HOME / "data/calls").glob("*.jsonl") for x in f.read_text("utf-8").splitlines()]; check("both answers are in the log", [x["yes"] for x in log if x["kind"] == "answer"] == [False, True], [x for x in log if x["kind"] == "answer"])
            server.push(t="shell", do="open-panel", page="settings"); until(lambda: "panel" in server.others.values()); time.sleep(1.5); p = lambda code: bar_test.ask(server, window="panel", js=code)
            check("settings: how he says yes, and it is changed there", p("document.querySelector('[data-k=\"answer key\"]').getAttribute('aria-pressed')") == "true"); bar_test.ask(server, window="panel", js="document.querySelector('[data-k=\"answer rest\"]').scrollIntoView({block:'center'});1"); time.sleep(.3); bar_test.ask(server, window="panel", picture=str(OUT.parent / "settings-yes.png"))
            p("document.querySelector('[data-k=\"answer rest\"]').click();1"); check("at once", until(lambda: access.wants["answer"] == "rest") and until(lambda: js("A.answer") == "rest")); p("location.hash='settings/voice';1"); time.sleep(.6); p("document.querySelector('[data-k=\"reader voice\"]').scrollIntoView({block:'center'});1"); time.sleep(.3); bar_test.ask(server, window="panel", picture=str(OUT.parent / "settings-reader.png")); p("document.querySelector('[data-k=\"reader voice\"]').click();1"); check("who talks as well", until(lambda: access.mode() == "voice")); check("nothing sticks out", p("$('main').scrollWidth<=$('main').clientWidth"))
        except Exception:
            import traceback; traceback.print_exc(); C.bad += 1
        print(f"{C.good}/{C.good + C.bad}", flush=True); server.closed.set()
    app.os._exit = lambda code: sys.exit(int(C.bad > 0 or not C.good))
    try: app.main(server, C.HOME / "data", ("--test",), ready)
    finally: shutil.rmtree(C.HOME, ignore_errors=True)


def today():
    b = Bar("--force-renderer-accessibility"); r = b.reader
    try:
        for name, call in (("no call", "pc=null;mood='idle';1"), ("in a call", "pc={};mood='listening';1")):
            b.js(call + ";rest();1"); r.take(1.5); print("==", name)
            b.push(t="job", text="Open the mail and answer Ada"); time.sleep(.5)
            for s in ("Opening Outlook", "Searching for Ada", "Writing the answer"): b.push(t="step", text=s, ok=True); time.sleep(.6)
            print("  work     ", r.take()); b.push(**MAIL); print("  question ", r.take(1.5)); b.push(t="held", yes=True); print("  after yes", r.take())
            b.push(t="result", status="done", text="The mail to Ada is sent.", ms=2000); 
            words = "The mail to Ada is sent. She has it now, and I will tell you when she writes back.".split()
            for n in range(1, len(words) + 1): b.push(t="said", text=" ".join(words[:n]), final=n == len(words)); time.sleep(.45 if n % 4 == 0 else .1)
            print("  answer   ", r.take(1.5)); b.push(t="saying", text="It is four."); print("  a short one", r.take()); b.push(t="saying", text="It is four."); print("  the same again", r.take()); b.push(t="saying", text="Two."); time.sleep(.1); b.push(t="saying", text="Three."); print("  two at once", r.take())
    finally: b.close()


if __name__ == "__main__":
    if "today" in sys.argv: today()
    else:
        b = Bar()
        try: beside(b); answers(b)
        except Exception:
            import traceback; traceback.print_exc(); C.bad += 1
        finally: b.close(); b.server.closed.set()
        time.sleep(1); PORT += 1; real()
