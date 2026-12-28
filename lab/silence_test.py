"""Silent, see silent.py: the whole way of somebody who never talks and never listens, by keys alone. Nothing may open the microphone, and nothing may make a sound.
Both are stand-ins that count, so nothing is ever opened or heard here. At the end Silent is switched off, and then the same stand-ins have to count: a test that cannot fail shows nothing.

    python lab/silence_test.py                              the rules, without a window
    python lab/aside.py lab/silence_test.py window          the whole app on the hidden desktop, with a scripted planner: the first start, a day, a restart, and "talk to me again"
"""
from here import LAB, ROOT, SCRATCH
import json, os, re, shutil, subprocess, sys, tempfile, threading, time, zlib
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
TOP = Path(__file__).resolve().parents[1]; TOP = TOP / "src" if (TOP / "src").is_dir() else TOP


def rules():
    import soak_test as S
    import accounts, app, bell, parts, silent, tongue
    check, until = S.check, S.until
    for on, said, want in ((False, "Be silent from now on.", True), (False, "please stay silent always", True), (False, "From now on, be silent", True), (False, "okay, turn on silent mode", True), (False, "no sound from now on", True),
                           (False, "Would you please be silent from now on?", True), (False, "Um, be silent from now on.", True), (False, "Be silent from now on, thanks.", True), (False, "Would you tell her to be silent from now on?", None),
                           (False, "be silent", None), (False, "be quiet from now on", None), (False, "tell Ada to be silent from now on", None), (False, "turn on Silent Hill from now on", None), (False, "talk to me again", None),
                           (True, "Talk to me again.", False), (True, "you can talk again", False), (True, "turn silent off", False), (True, "talk to me about Rome", None), (True, "you can talk to my sister", None), (True, "turn off the silent alarm", None)):
        silent.on = on; check(f"{said!r} while it is {'on' if on else 'off'}: {want}", silent.wish(said) is want, silent.wish(said))
    silent.on = True
    for text in ('"Talk to me again"', "“You can talk again”", "Turn off silent mode?", "Talk to me again？", "Talk to me again…", "Talk to me again..."):
        check(f"{text!r} leaves Silent on", silent.wish(text, live=False) is None)
    check("an explicit question can be a request", silent.wish("Can you turn off silent mode?", live=False) is False)
    silent.on = False
    check("a quoted example does not switch Silent on", silent.wish('“Be silent from now on”') is None)
    silent.on = False; check("typed without a call, \"be silent\" can only mean all of it", silent.wish("be silent", live=False) is True and silent.wish("be quiet", live=False) is None)
    tongue.use("de"); got = silent.wish("Sei ab jetzt still"); silent.on = True; got = got, silent.wish("Sprich wieder"), silent.told("Strg + Alt + K"); tongue.use("en"); check("in another language", got[:2] == (True, False) and "schreib" in got[2], got)
    for c, ein, aus in (("de", "Schalte den stillen Modus ein", "Schalte den stillen Modus aus"), ("es", "Activa el modo silencioso", "Desactiva el modo silencioso"), ("fr", "Active le mode silencieux", "Désactive le mode silencieux"), ("pt", "Ativa o modo silencioso", "Desativa o modo silencioso"), ("it", "Attiva la modalità silenziosa", "Disattiva la modalità silenziosa")):
        tongue.use(c); silent.on = False; got = silent.wish(ein); silent.on = True; got = got, silent.wish(aus); tongue.use("en"); check(f"on and off again: {c}", got == (True, False), got)
    for line, want in (('Say "undo that" for the old text', 'Type "undo that" for the old text'), ("Do it once, then say done.", "Do it once, then type done."), ("Scrolling by itself until you say stop", "Scrolling by itself until you type stop"),
                       ("Okay. Say make a lesson out of that when you want the file.", "Okay. Type make a lesson out of that when you want the file."),
                       ('I would say "hello" to her first', None), ("They say it again and again", None), ("Ada says: say yes", None)): check(f"the hint: {line}", silent.typed(line) == (want or line), silent.typed(line))
    setup = dict(brain=dict(use="claude", model="x"), thinker=dict(use="claude", model="x"), voice=dict(use="chatgpt")); where, parts.where = parts.where, lambda m: ("Claude", "127.0.0.1", 1)
    quiet = accounts.used(setup), parts.VOICE in parts.reaches(setup); silent.on = False; loud = accounts.used(setup), parts.VOICE in parts.reaches(setup); parts.where = where
    check("a sign-in and a server that only the voice needs are not waited for", quiet == (["claude"], False) and loud == (["chatgpt", "claude"], True), (quiet, loud))
    toast = [bell.looks("a", "b", stay, q) for q in (True, False) for stay in ("", True, "alarm")]; check("Windows shows it without a sound", all('<audio silent="true"/>' in x and "event" not in x for x in toast[:3]) and "Looping.Alarm" in toast[5], toast)
    names = [bell.Bell(S.OUT / "data", kind).group + bell.QUIET for kind in ("timer", "plan", "backup")]; check("the name of the quiet ones is no longer than an older Windows takes", max(map(len, names)) <= 16, names)
    # a call is open, and he says the sentence. Then nothing of a call, a dictation or his phrase begins any more
    s = S.session("chatgpt"); s.ears.close(); fed = []; s.ears = Fake(want=s.ears.want, model="m", up=Fake(is_set=lambda: True, wait=lambda *_: True), feed=fed.append, talking=False, close=lambda: None, sound=Fake(qsize=lambda: 0), level=1, peak=0); s.names.look = lambda: None
    sv = app.Server(port=S.free(), logs=S.OUT / "data/calls"); sv.session, sent = s, []; real = sv.push; sv.push = lambda **m: (sent.append(dict(m)), real(**m)); s.push = s.host.push = sv.push; sv.set(wake=True, talk=True); app.access.beside.write = "Ctrl + Alt + K"
    check("(his phrase is waited for, and a call opens)", s.wake.phrase == "Hey Terp" and s.start("v=0", None) and s.state == "live"); s.timers.set(dict(at="7:00", alarm=True))
    s.state, s.errand, real_errand = "idle", lambda text, *_, **k: got.append(text) or dict(status="done"), s.errand; got = []; s.wake.hand("be silent"); until(lambda: got and not s.wake.spoken); s.state, s.errand = "live", real_errand; check("\"Hey Terp, be silent\", while the call is still coming up, is for that call only", got == ["be silent"] and not silent.on, got)
    check("he says it in the call", s.moded("Be silent from now on.", "here")); check("the call is over, and what he asked for is not", until(lambda: [m["kept"] for m in sent if m["t"] == "ended"][-1:] == [True]) and s.state == "idle", sent[-4:])
    told = next(m["text"] for m in sent if m["t"] == "silent"); check("he reads how it goes on, how it ends, and that no alarm will wake him", all(x in told for x in ("Ctrl + Alt + K", "Talk to me again", "Alarms")), told)
    check("it is kept", json.loads((S.OUT / "data/settings.json").read_text("utf-8"))["silent"] is True and silent.kept(S.OUT / "data")); check("nobody waits for his phrase", s.wake.phrase == "" and not s.wake.listens())
    for invalid in ("true", "false", 1, 0, 1.0, "", None):
        sv.set(silent=invalid)
        check(f"only a boolean can switch silent off, ignoring {invalid!r}",
              silent.on and not s.wake.listens() and sv.settings["silent"] is True and silent.kept(S.OUT / "data"))
    try: s.start("v=0", None); shut = False
    except RuntimeError: shut = s.state == "idle"
    check("no call opens, whoever asks for it", shut); check("the held key is none", sv.talk(True) is False); s.key_held(True); check("nor does the key for dictation", not s.dictation.on and "Ctrl + Alt + K" in sent[-1].get("text", ""), sent[-1])
    n = len(fed); s.sound(bytes(4096)); check("sound that comes in all the same goes nowhere", len(fed) == n); said = s.timer(dict(at="7:30", alarm=True), None); check("an alarm says that it cannot wake him", "not wake you" in said, said)
    for part, do in (("hearsay", lambda a: a.again(dict(again=5))), ("listen", lambda a: a.read({}, None)), ("count", lambda a: a.serve({}, None))):
        kind = {"hearsay": "Hearsay", "listen": "Listen", "count": "Count"}[part]; a = object.__new__(getattr(__import__(part), kind)); a.host = Fake(s=s, live=False); a.__dict__.update(clip=None, on=False)
        try: do(a); why = ""
        except Exception as e: why = str(e)
        check(f"{part} says that Silent is on, and not \"press Talk\"", "Silent is on" in why, why)
    s.written("talk to me again"); check("typed, it ends", until(lambda: not silent.on) and s.wake.phrase == "Hey Terp" and s.start("v=0", None) and s.state == "live"); s.end("", s.call); sv.set(silent=True)
    other = app.Server(port=S.free(), logs=S.OUT / "data/calls"); check("the next start is silent again", other.settings["silent"] is True and silent.on); sv.set(silent=False)
    said = []; threading.Thread(target=lambda: said.append(s.approve("Delete 3 files", "a, b and c")), daemon=True).start(); there = until(lambda: s.pending); s.written("no sound from now on")
    check("typed into an open question it is no answer to that", there and until(lambda: silent.on) and s.pending and not said, said); s.clicked(False); check("  his no is one", until(lambda: said == [False]), said); sv.set(silent=False); s.close()
    # whoever adds something that opens the microphone or makes a sound finds this line, and asks silent.py first
    # phone.html is not one of them: it runs in a phone's browser, so its microphone and voice are the phone's
    pages = "".join(p.read_text("utf-8") for p in sorted((TOP / "ui").glob("*.html")) if p.name != "phone.html"); found = pages.count("getUserMedia("), re.findall(r"\b(?:speechSynthesis|new Notification)\b", pages); check("one place opens the microphone, and no page has another voice", found == (1, []), found)
    found = [p.name for p in sorted(TOP.glob("*.py")) if re.search(r"\bwinsound\.|\bMessageBeep\(|\bPlaySoundW?\(|\bsounddevice\b|\bpyaudio\b", p.read_text("utf-8"))]; check("and no part plays anything past the bar", not found, found)
    print(f"{len(S.failed)} failed: {S.failed}" if S.failed else "all good", flush=True); shutil.rmtree(S.OUT, ignore_errors=True); os._exit(bool(S.failed or S.died))


# ---- the whole way, by keys ------------------------------------------------------------
# The microphone and whatever makes a sound, as stand-ins that count. There is no microphone on this PC, says the first of them.
STAND = """window.N={mic:0,sound:0,what:[]};{const n=(k,w)=>{N[k]++;N.what.push(w)},no=w=>{n('mic',w);throw new DOMException('none','NotFoundError')};window.pretend=()=>no('open');
if(navigator.mediaDevices){navigator.mediaDevices.getUserMedia=async()=>no('getUserMedia');navigator.mediaDevices.enumerateDevices=async()=>[{kind:'audiooutput'}]}
for(const P of[AudioScheduledSourceNode,AudioBufferSourceNode,OscillatorNode])if(Object.hasOwn(P.prototype,'start')){P.prototype.start=function(){n('sound',this.constructor.name)};P.prototype.stop=()=>{}}
HTMLMediaElement.prototype.play=async()=>n('sound','play');speechSynthesis.speak=()=>n('sound','speech')}1"""
SAYS = re.compile(r"\b(?:[Ss]ay|[Tt]alk|[Ss]peak|[Cc]lick|[Hh]ear)\b")


def window(again):
    if again: tempfile.mkdtemp, make = lambda *a, **k: again, tempfile.mkdtemp
    import choices_test as C
    if again: tempfile.mkdtemp = make
    from choices_test import check, until
    import access, app, bar_test, parts, silent, speech, voice, workers
    OUT = Path(SCRATCH + "/silence") / ("again" if again else "first"); shutil.rmtree(OUT, ignore_errors=True); OUT.mkdir(parents=True); calls = []
    A, a = C.serve("Anna", "small-one"); C.choices.SERVERS = {a: "Ollama"}; C.accounts.state = lambda who: "out"; parts.VOICE = ("ChatGPT", "127.0.0.1", int(a.split(":")[2].split("/")[0]))        # nobody is signed in to ChatGPT, whose voice the setup asks for
    C.write(f'[brain]\nuse = "local"\naddress = "{a}"\nmodel = "small-one"\n[voice]\nuse = "chatgpt"\n[ears]\nuse = "off"\n[addons]\nuse = ["workers", "hello", "habits", "hearsay"]\n')
    def offline(self): calls.append("connect"); raise RuntimeError("nobody is signed in")
    voice.Voice.connect, voice.Voice.start, speech.Engine.wav = offline, lambda *a, **k: calls.append("start"), lambda *a, **k: calls.append("wav") or b""

    class Quiet:
        """Claude Code without Claude: it takes its orders and does nothing."""
        def __init__(self): self.orders, self.unread, self.worker, self.ready, self.p, self.n, self.box, self.job = [], set(), None, threading.Event(), self, -1, None, workers.bundle(); self.ready.set()
        def poll(self): return None
        def ask(self, *_, **__): pass
        def tell(self, text): self.orders.append(text)
        def close(self): pass
    workers.WORK, workers.Workers.hatch, workers.Workers.ready = C.HOME / "work", lambda team: Quiet(), lambda team: team.tools.set()
    (C.HOME / "data").mkdir(parents=True, exist_ok=True)
    if not again: (C.HOME / "data/settings.json").write_text(json.dumps(dict(wake=True, talk=True)), "utf-8")
    app.DATA = C.HOME / "data"; server = app.Server(port=20000 + zlib.crc32(("silence" + os.environ["TERPPILOT_LAB"] + "again" * bool(again)).encode()) % 20000, logs=C.HOME / "data" / "calls")
    js = lambda code, where="capsule": bar_test.ask(server, window=where, js=code)
    def key(k, *mod, where="capsule"): bar_test.ask(server, window=where, keys=[dict(type=t, keyCode=k, modifiers=list(mod)) for t in ["keyDown"] + ["char"] * (k in ("Enter", "Space") and not mod) + ["keyUp"]]); time.sleep(.06)
    def reach(what, where="capsule", most=90):
        """Tab, again and again, until the keyboard is there."""
        for _ in range(most):
            if js(f"!!document.activeElement&&!!({what})", where): return True
            key("Tab", where=where)
        return False
    def global_key(what): server.push(t=what); time.sleep(.45)            # as app.py does when Windows tells it of the key
    def ask(text, *plan):
        if plan: A.plan["say"] = list(plan)
        if not js("typing"): global_key("write")
        bar_test.ask(server, window="capsule", keys=[dict(type="char", keyCode=x) for x in text]); time.sleep(.1); key("Enter")
    bar = lambda: js("$('cap').innerText+'\\n'+$('chips').innerText+'\\n'+($('type').hidden?'':$('told').innerText)"); picture = lambda name, where="capsule": bar_test.ask(server, window=where, picture=str(OUT / f"{name}.png"))
    def look(name, want=lambda t: True, wait=8):
        """What he sees now: is it there, is there no word of talking in it, and has nothing been opened or played?"""
        until(lambda: want(bar()), wait); time.sleep(.3); t, n = bar(), js("N"); picture(re.sub(r"\W+", "-", name)); check(name, want(t) and not SAYS.search(t), t); check("  no microphone, no sound", n["mic"] == n["sound"] == 0 and not calls, (n, calls))
    def stand(): until(lambda: getattr(server, "windows", None) and server.socket, 20); js(STAND)
    def begin():
        try:
            stand(); check("the first start: only the voice wants the sign-in, and the bar says what to do without it", until(lambda: "Silent in Settings" in bar() and js("$('sub').scrollHeight<=$('sub').clientHeight+1"), 20), bar()); picture("start"); key("Tab"); check("the settings are reached by keys", reach("document.activeElement.id==='book'")); key("Enter")
            until(lambda: "panel" in server.others.values()); time.sleep(1); js(STAND, "panel"); reach("document.activeElement.dataset.page==='settings'", "panel"); key("Enter", where="panel"); time.sleep(.6)
            check("and so is the switch", reach("document.activeElement.dataset.k==='sw Silent'", "panel")); picture("settings-off", "panel"); key("Space", where="panel"); check("one key: it is on", until(lambda: silent.on and server.settings["silent"]))
            time.sleep(.6); picture("settings-on", "panel"); shown = js("$('main').innerText", "panel"); check("the settings speak of typing", not re.search(r"Hold to|Start with a phrase|Dictation|Say \"", shown), re.findall(r".*(?:Hold to|phrase|Dictation|Say \").*", shown)); js("window.close();1", "panel")
        except Exception:
            import traceback; traceback.print_exc(); C.bad += 1; server.closed.set()

    def day(s):
        look("it is up, without that sign-in", lambda t: "Ctrl + Alt + K" in t); s.ears.model = object()         # as if this PC had ears: his phrase and both keys would work
        global_key("toggle"); look("the key for a call opens the box", lambda t: js("typing&&document.activeElement===$('box')")); ask("what time is it", '{"do":"answer","say":"It is four."}'); look("asked and answered", lambda t: "It is four." in t)
        job, end = '{"do":"work","act":"start","name":"Invoices","ask":"delete the old invoices"}\n', '{"do":"done","say":"An agent is on it."}'
        for yes in (False, True):
            ask("look into my invoices and clean up", job + end); until(lambda: s.pending, 20); time.sleep(.8); look("it asks" + " again" * yes, lambda t: "delete the old invoices" in t and "Alt + Y" in t); A.plan["say"] = [end]; global_key("write"); check("  the keyboard is on the card", js("keys&&document.activeElement===$('ask')"))
            key("Y" if yes else "N", "alt"); check("yes: an agent has begun" if yes else "no: nothing has begun", until(lambda: not s.pending) and until(lambda: len(s.host.workers.all) == yes), len(s.host.workers.all)); until(lambda: not s.active); time.sleep(.5)
        A.plan["slow"] = .4; ask("find the blue folder", *['{"do":"answer",', '"say":', '"The blue', ' one."', "}"] * 1); until(lambda: s.active); time.sleep(.5); look("it works", lambda t: "Stop" in t); A.plan["slow"] = 0; ask("no, I meant the red one", '{"do":"answer","say":"The red one."}'); look("he corrects it", lambda t: "The red one." in t, 20); check("  the planner has read his words", any("I meant the red one" in json.dumps(g[2]) for g in A.got if g[2]))
        A.plan.update(slow=.3, say=["{"] * 80); ask("something long"); until(lambda: s.active); time.sleep(.6); key("Escape"); check("Escape stops it", until(lambda: not s.active, 8)); look("and it says so", lambda t: "topped" in t); A.plan["slow"] = 0; time.sleep(1.5)
        ask("something long again", *["{"] * 80); A.plan["slow"] = .3; ask("stop"); check("so does the word, typed", until(lambda: not s.active and s.jobs.empty(), 8)); A.plan["slow"] = 0; time.sleep(1)
        s.timers.add(1, "Tea"); look("a timer is over", lambda t: "Tea: time's up." in t and "Alt + O" in t); time.sleep(5.5); check("  it stays, and says nothing the second time either", js("!$('rang').hidden&&N.sound===0")); global_key("write"); look("with the box open it is still there", lambda t: "Tea" in t and "Alt + O" in t); key("O", "alt"); check("Alt + O: he has seen it", until(lambda: not s.timers.ringing)); s.host.say("Ada has answered you."); look("news comes while he types: it is over the box", lambda t: js("typing") and "Ada has answered you." in t); key("Escape")
        s.timers.add(1, "Alarm", "alarm"); look("an alarm", lambda t: "It's " in t); global_key("write"); key("S", "alt"); check("Alt + S: again in ten minutes", until(lambda: not s.timers.ringing and len(s.timers.list) == 1 and 580 < s.timers.list[0]["at"] - time.time() <= 600), s.timers.list); key("Escape")
        s.host.workers.all[-1].close_with("done", "All of them are gone."); look("an agent is done", lambda t: "Invoices" in t and "done" in t); time.sleep(6); look("six seconds later it is still there", lambda t: "Invoices" in t); global_key("write"); check("  by Tab to what it wrote", reach("document.activeElement.className==='chip'")); key("Enter"); check("  and there it is", until(lambda: "All of them are gone." in js("$('card').innerText"))); picture("agent"); key("Escape")
        s.key_held(True); look("the key for dictation says why not, and what to press", lambda t: "Silent is on" in t.replace("\n", " ")); s.key_held(False); check("  and nothing is written down", not s.dictation.on); check("the held key opens nothing", server.talk(True) is False)
        s.wake.look(); server.push(t="woke"); server.push(t="replay", n=1); server.push(t="speak", wav="AAAA", n=1); server.push(t="mode", to="dictate", text="Dictating"); server.push(t="again", back=True); js("arm();chime();blip();cue('fail');call();1"); time.sleep(1.2); key("Escape"); server.push(t="mode", to=""); server.push(t="rung"); time.sleep(.4); look("nor does anything else that could")
        try: got = js("mike().then(()=>'open',()=>'shut')")
        except RuntimeError as e: got = str(e)
        check("the microphone itself stays shut, whoever asks for it", got == "shut" and js("N.mic") == 0, got)

    def later(s):
        look("after a restart it is silent still, and wants no sign-in", lambda t: "Silent" in t or "Ctrl + Alt + K" in t); s.ears.model = object(); s.wake.look(); s.timers.add(1, "Tea"); look("what rings only shows", lambda t: "Tea" in t); global_key("write"); key("O", "alt"); until(lambda: not s.timers.ringing)
        ask("talk to me again"); check("\"talk to me again\" ends it", until(lambda: not silent.on and not js("quiet"))); check("  and that is kept", json.loads((C.HOME / "data/settings.json").read_text("utf-8"))["silent"] is False); check("  the bar says so", until(lambda: "are back" in js("text[0]")), bar()); picture("back")
        check("now his phrase opens the microphone again", until(lambda: js("N.mic") > 0), js("N")); s.timers.add(1, "Tea"); check("a timer is heard", until(lambda: js("N.sound") >= 9), js("N")); s.quieted(); check("and the voice is fetched", until(lambda: "connect" in calls), calls)
        server.set(wake=False); n = js("N.mic"); global_key("toggle"); check("the key for a call opens the microphone, and without one the bar says how it goes by keys", until(lambda: js("N.mic") > n) and until(lambda: "press Ctrl + Alt + K and type" in js("text.join(' ')")), js("text.join(' ')")); picture("no-microphone")
        js("plugged(true);1"); check("a PC without one offers to type by itself", until(lambda: js("deaf&&$('main').textContent==='Type'")), js("$('main').textContent")); n = js("N.mic"); global_key("toggle"); check("  and the key opens the box", js("typing") and js("N.mic") == n)

    def ready(server):
        try: stand() if again else None; access.beside.write = "Ctrl + Alt + K"; server.push(t="key", name="Ctrl + Alt + L", write="Ctrl + Alt + K"); time.sleep(.5); (later if again else day)(server.session)
        except Exception:
            import traceback; traceback.print_exc(); C.bad += 1
        server.closed.set()
    if not again: threading.Thread(target=begin, daemon=True).start()
    def left(code):
        print(f"{C.good}/{C.good + C.bad}", flush=True)
        if not again and "alone" not in sys.argv: r = subprocess.run([sys.executable, __file__, "window", str(C.HOME)], capture_output=True, encoding="utf-8"); print(r.stdout + r.stderr[-3000:], flush=True); code = code or r.returncode
        sys.exit(int(bool(code or C.bad or not C.good)))
    app.os._exit = left
    try: app.main(server, C.HOME / "data", ("--test",), ready)
    finally: shutil.rmtree(C.HOME, ignore_errors=True)


if __name__ == "__main__":
    if "window" not in sys.argv: rules()
    elif not os.environ.get("TERPPILOT_LAB"): sys.exit("run this through lab/aside.py")
    else: window(sys.argv[2] if sys.argv[-1] != "window" else "")
