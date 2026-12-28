"""The same with the real speech model and in the bar's real page. Two Windows voices talk to files, music in between is made here, and it all comes in where Windows' own sound would.
Nothing real is recorded, no microphone, nothing is heard.

    python lab/hearsay_real_test.py mix [seconds] [cpu]     a name 12 times and 12 that sound like it, in ten minutes: how many are found, how soon, and what that costs his own commands
    python lab/hearsay_real_test.py windows                 Windows' own way in, with a program of this test that plays silence: nothing else is taken
    python lab/aside.py lab/hearsay_real_test.py page       the sign over the bar and the slow replay, in a hidden, muted Edge
"""
import base64, contextlib, json, os, shutil, statistics, subprocess, sys, tempfile, time, urllib.request, wave
from pathlib import Path
from types import SimpleNamespace as Fake
HERE = Path(__file__).resolve().parent
os.environ.setdefault("TERPPILOT_LAB", "hearsay")
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import hearsay_test as base
import ears, hearsay, listen, parts, pc
soak, check, until, FULL = base.soak, base.check, base.until, listen.FULL
NAME = ["Could Priya take a look at the slides before lunch?", "I think Priya has the numbers for that.", "Priya, are you still there?", "Let us ask Priya what she thinks about it.", "So the next one is for Priya, if she has time.", "Thanks, Priya.",
        "That was Priya's idea, and it worked.", "We can wait until Priya is back from the call.", "Okay. Priya, you go first.", "Has anybody heard from Priya today?", "Send it to Tom and Priya, please.", "And then Priya said we should try the other one."]
NEAR = ["Her career took off after that winter.", "The prior version was a lot slower.", "Maria will bring the coffee.", "We drove a Prius up to the lake.", "The carrier lost the parcel again.", "Freya wrote the second chapter.", "It is a priority for the whole team.", "Brianna is on holiday this week.",
        "He buys his bread at Pria's bakery.", "They flew to Korea in the spring.", "The friar lived behind the church.", "Pretoria is warm at this time of year."]
REST = ["We moved the meeting to Thursday because the room was taken.", "The green line went down a little, and the blue one stayed where it was.", "If it rains, we will do it inside.", "There were about forty people, and most of them stayed until the end.", "He painted the fence twice and it still looks grey.",
        "The second half is shorter, so we should be done by four.", "Nobody knew where the key was, so they called the landlord.", "It costs a bit more, but it lasts for years.", "She plays the cello in a small orchestra.", "You can find the form on the last page."]


def over():
    """What this test started ends with it."""
    for p in soak.psutil.Process().children(recursive=True):
        with contextlib.suppress(soak.psutil.Error): p.kill()


def spoken():
    """Every sentence by one of the two voices, at 16 kHz."""
    at, out = Path(tempfile.mkdtemp(dir=soak.OUT)), {}
    for k, voice in enumerate(("David", "Zira")):
        rows = {f"{kind}{i}": t for kind, some in (("name", NAME), ("near", NEAR), ("rest", REST)) for i, t in enumerate(some) if i % 2 == k}; (at / "lines.txt").write_text("\n".join(f"{n}\t{t}" for n, t in rows.items()), "utf-8")
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HERE / "voice/say.ps1"), "-Out", str(at), "-Lines", str(at / "lines.txt"), "-Voice", voice], check=True, creationflags=0x08000000, timeout=120)
        for n in rows:
            with wave.open(str(at / f"{n}.wav")) as f: x = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float32) / 32768
            loud = np.flatnonzero(np.abs(x) > .01); out[n] = x[loud[0]:loud[-1] + 1600]
    shutil.rmtree(at); return out


def up(x): return np.interp(np.arange(3 * len(x)) / 3, np.arange(len(x)), x).astype(np.float32)


def music(seconds, r):
    """Chords with a beat."""
    t = np.arange(int(seconds * FULL)) / FULL; x = np.zeros(len(t))
    for i in range(int(seconds) + 1):
        a = slice(i * FULL, (i + 1) * FULL); root = 110 * 2 ** (int(r.integers(12)) / 12)
        for step in (0, 4, 7, 12): x[a] += .05 * sum(np.sin(2 * np.pi * root * 2 ** (step / 12) * k * t[a]) / k for k in (1, 2, 3))
    beat = np.exp(-12 * (t % .5)); return (x + .12 * beat * np.sin(2 * np.pi * 60 * t) + .02 * beat * r.normal(size=len(t))).astype(np.float32)


def made(seconds, words):
    """(the sound, when each sentence with a name or something like it ends)."""
    r = np.random.default_rng(3); order = [f"{k}{i}" for k in ("name", "near") for i in range(12)]; r.shuffle(order); order = order[:max(4, int(24 * min(1, seconds / 600)))]; rest = [k for k in words if k.startswith("rest")]
    out, at, marks, room = [], 0, [], seconds / len(order)

    def add(x):
        nonlocal at
        out.append(x); at += len(x)
    for n, k in enumerate(order):
        begun = at
        add(up(words[rest[int(r.integers(len(rest)))]])); add(np.zeros(int(r.uniform(.2, .9) * FULL), np.float32)); a = at; add(up(words[k])); marks.append((k, a / FULL, at / FULL))
        add(np.zeros(int(r.uniform(.1, .6) * FULL), np.float32)); add(up(words[rest[int(r.integers(len(rest)))]])); left = room - (at - begun) / FULL
        if left > 1: add(music(left, r))
    x = np.concatenate(out); return np.stack((x, x), 1), marks


def mix():
    seconds, device = next((int(a) for a in sys.argv[2:] if a.isdigit()), 600), "cpu" if "cpu" in sys.argv else "auto"; words = spoken(); x, marks = made(seconds, words); begun = [0.0]

    class Plays(base.Tap):
        """Hands it over as fast as it would be played."""
        def __init__(self, *a, **k): super().__init__(*a, **k); self.at = 0; begun[0] = begun[0] or time.monotonic()
        def take(self): time.sleep(.01); to = min(len(x), int((time.monotonic() - begun[0]) * FULL)); got = x[self.at:to]; self.at = to; return got
    listen.Tap = Plays; soak.how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["addons"]["use"] = "none", ["listen", "hearsay"]; parts.NOW["ears"].update(use="small" if device == "cpu" else "auto", device=device); soak.seen.clear()
    s = soak.app.Session(soak.push, set(), soak.OUT / "data/calls"); (soak.OUT / "data").mkdir(exist_ok=True); (soak.OUT / "data/settings.json").write_text('{"listen": true}', "utf-8"); s.ears.up.wait(120); print("ears:", s.ears.model.model.device, s.ears.failed or "", flush=True)
    s.notes.add("The user's name is Priya"); h, told, looks = s.host.hearsay, [], []; tell, read = h.tell, h.read; hearsay.REST = 8      # here the next one may come sooner than in a meeting. More than hearsay.WINDOW, or the same word counts twice
    def heard(job, what, said): told.append((time.monotonic() - begun[0], said)); tell(job, what, said)
    def reads(sound, job): t = time.perf_counter(); r = read(sound, job); looks.append((time.perf_counter() - t, len(sound) / listen.RATE)); return r
    h.tell, h.read = heard, reads
    # his own words meanwhile: a short command said to other ears with the same model, as in a call
    came, waits = [], dict(off=[], on=[]); him = ears.Ears(lambda *a, **k: came.append(time.perf_counter()), s.ears.model, whole=True); him.up.wait(30); clip = (np.concatenate((words["rest2"], np.zeros(16000, np.float32))) * 32767).astype("<i2"); long = len(words["rest2"]) / 16000
    def command(kind):
        n = len(came); t = time.perf_counter()
        for i in range(0, len(clip), 512): him.feed(clip[i:i + 512].tobytes()); time.sleep(max(0, t + (i + 512) / 16000 - time.perf_counter()))
        if until(lambda: len(came) > n, 5): waits[kind].append(came[-1] - t - long)
    [command("off") for _ in range(1 + min(10, seconds // 30))]; waits["off"] = waits["off"][1:]; files = lambda: {p: p.stat().st_size for p in soak.OUT.rglob("*") if p.is_file()}; cpu = time.process_time()
    r = soak.ask(s, "tell me when they say my name"); check("it listens", h.on and r[0] == "done", r); was = files()
    while time.monotonic() - begun[0] < seconds + 4:
        if len(waits["on"]) < len(waits["off"]) and time.monotonic() - begun[0] > 5: command("on")
        time.sleep(1.5)
    cpu = time.process_time() - cpu; print("stopped by itself?", not h.on); right, late, wrong = [], [], [t for t in told if not any(k.startswith("name") and a < t[0] < b + 6 for k, a, b in marks)]
    for k, a, b in marks:
        hit = next((t for t, _ in told if a < t < b + 6), None)
        if k.startswith("name"):
            text = NAME[int(k[4:])]; word = a + (b - a) * (text.index("Priya") + 5) / len(text); right.append(bool(hit)); hit and late.append((hit - word, hit - b))
            if not hit: print("   missed:", text)
    for t, said in wrong: print("   false:", round(t, 1), said)
    n = len(right); check(f"the name: {sum(right)} of {n} found", sum(right) >= n - 1); check(f"false alarms: {len(wrong)} with {len(marks) - n} that sound like it", len(wrong) <= 1)
    if late: a, b = [x for x, _ in late], [y for _, y in late]; check(f"told after the word: middle {statistics.median(a):.2f} s, longest {max(a):.2f} s; after the end of the sentence: middle {statistics.median(b):.2f} s, longest {max(b):.2f} s", max(a) <= 2.5, [round(v, 1) for v in sorted(a)[-4:]])
    grown = {p.name: z - was.get(p, 0) for p, z in files().items() if z != was.get(p, 0)}; check("nothing of the sound on the disk", sum(grown.values()) < 60000 and not any(q in p.read_text("utf-8", "replace") for p in files() for q in ("slides before", "numbers for that")), grown)
    if waits["on"]: a, b = (statistics.median(waits[k]) for k in ("off", "on")); check(f"his own commands: {1000 * a:.0f} ms without, {1000 * b:.0f} ms with it ({len(waits['on'])} each, the middle one)", b - a < .05, {k: [round(1000 * v) for v in w] for k, w in waits.items()})
    print(f"looked {len(looks)} times, {1000 * statistics.median([t for t, _ in looks]):.0f} ms each in the middle, longest {1000 * max(t for t, _ in looks):.0f} ms; {100 * cpu / seconds:.1f} % of one processor core for all of this test"); h.end(); s.close()


def windows():
    """48 kHz, left and right, out of one program alone, and that one plays nothing but zeros."""
    code = "import time,numpy as np,sounddevice as sd;w=next(h for h in sd.query_hostapis() if 'WASAPI' in h['name'])['default_output_device'];r=int(sd.query_devices(w)['default_samplerate']);print('on',flush=True);sd.play(np.zeros((r*4,2),np.float32),r,device=w,blocking=True)"
    p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, creationflags=0x08000000); p.stdout.readline(); tap, got, thin, t = listen.Tap(p.pid, only=True, full=True), [], listen.Thin(), time.perf_counter()
    while time.perf_counter() - t < 2.5: got.append(tap.take())
    tap.close(); p.wait(9); x = np.concatenate([g for g in got if len(g)] or [np.zeros((0, 2))]); check("Windows hands it over left and right, 48,000 a second", x.ndim == 2 and x.shape[1] == 2 and 1.8 * FULL < len(x) < 2.8 * FULL and not x.any(), x.shape); y = np.concatenate([thin(g) for g in got if len(g)]); check("and a third of it for the ears", abs(len(y) - len(x) / 3) < 2, len(y))


def page():
    """The real server and the real page of the bar. What it plays is measured in the page, and goes nowhere."""
    from lab_chrome import Tab, port
    import app
    out = Path(tempfile.mkdtemp(dir=soak.OUT)); debug = port(); listen.Tap = base.Tap; ears.voices = lambda: None; hearsay.Hearsay.read = lambda self, x, job: ""; players = []; pc.playing = lambda: dict(playing=players[-1:] != ["pause"]); pc.media = players.append
    server = app.Server(port=port(), logs=out / "data/calls"); server.prepare = lambda: None; server.settings["listen"] = True; server.set(listen=True); server.run()
    soak.how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["listen", "hearsay"]; server.session = s = app.Session(server.push, server.own if hasattr(server, "own") else set(), out / "data/calls")
    s.ears = Fake(model=1, up=Fake(wait=lambda t: True), talking=False, since=0.0, feed=lambda data: None, close=lambda: None, failed=None); h = s.host.hearsay; app.edge(server.url, out / "profile", "--headless=new", "--mute-audio", f"--remote-debugging-port={debug}")
    try:
        until(lambda: server.socket, 20); t = Tab(next(p for p in json.loads(urllib.request.urlopen(f"http://127.0.0.1:{debug}/json").read()) if p["type"] == "page")["webSocketDebuggerUrl"]); js = t.js; server.push(t="ready", learned=9); time.sleep(.5)
        sign = "(()=>{const e=document.querySelector('#ears');return e&&e.offsetWidth?e.innerText.replace(/\\s+/g,' ').trim():''})()"; check("nobody asked: no sign", js(sign) == "")
        soak.ask(s, "tell me when they say Priya or the quarterly planning budget"); check("it listens: the sign is there", until(lambda: js(sign), 3) == "Listening for \u201cPriya\u201d or \u201cquarterly planning budget\u201d Stop", js(sign))
        look = js("(()=>{const e=document.querySelector('#ears'),r=e.getBoundingClientRect(),c=$('cap').getBoundingClientRect(),i=getComputedStyle(e.firstChild);return {fits:e.lastChild.getBoundingClientRect().right<=r.right-8&&r.left>=0&&r.right<=innerWidth,over:r.bottom<=c.top,dot:i.backgroundColor,name:e.ariaLabel,still:i.animationName}})()"); check("over the bar, all of it inside, a lime dot that stands still", look["fits"] and look["over"] and look["dot"] == "rgb(182, 255, 59)" and look["still"] == "none" and look["name"].endswith("Click to stop"), look)
        js("full=true;rest();1"); time.sleep(.3); check("a film over the whole screen: the bar stays, for this is no secret", js("$('wrap').hidden") is False and js(sign) != ""); js("full=false;paint();1"); (out / "sign.png").write_bytes(base64.b64decode(t.call("Page.captureScreenshot")["result"]["data"])) if "keep" in sys.argv else None
        js("location.reload();1"); time.sleep(2); check("the page starts anew: the sign is back", until(lambda: js(sign), 6))
        js("(()=>{ctx=new AudioContext();const real=ctx.createBufferSource.bind(ctx);ctx.createBufferSource=()=>{const s=real(),to=s.connect.bind(s);s.connect=d=>{const n=ctx.createAnalyser();n.fftSize=32768;to(n);window.an=n;return to(d)};return s}})();1")
        base.Tap.put(base.tone(6, 440)); base.Tap.put(np.zeros((FULL // 2, 2), np.float32)); until(lambda: s.host.listen.full.n > 6.4 * FULL, 5); r = soak.ask(s, "play the last four seconds again at 70 percent and loop it"); began = time.time(); check("it plays, slower, and the player waits", r[0] == "done" and h.now and players == ["pause"], r); time.sleep(1.2)
        peak = js("(()=>{const b=new Float32Array(an.frequencyBinCount);an.getFloatFrequencyData(b);let m=0;b.forEach((v,i)=>{if(v>b[m])m=i});return [m*ctx.sampleRate/an.fftSize,b[m],once.s.loop,once.s.buffer.duration]})()"); check("in the page: 440 Hz, 4 s are 5.71 s long, in a loop", abs(peak[0] - 440) < 4.4 and peak[1] > -40 and peak[2] is True and abs(peak[3] - 5.71) < .03, peak)
        time.sleep(max(0, 7 - (time.time() - began))); check("after the first round it goes on", js("!!once") and h.now); t0 = time.time(); r = soak.ask(s, "slower"); check("slower, meanwhile", h.speed == 50 and until(lambda: abs(js("once&&once.s?once.s.buffer.duration:0") - 8) < .05, 3), (h.speed, round(time.time() - t0, 2)))
        s.stop(); check("stop: silent at once", until(lambda: js("!once"), 1) and h.now is None and players == ["pause"]); players.clear(); r = soak.ask(s, "play the last second again at 150 percent"); check("once only: it ends, and then the player goes on", until(lambda: h.now is None, 5) and until(lambda: players[-1:] == ["play"], 2), (r, players))
        x, y = js("(()=>{const r=document.querySelector('#ears').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()"); js(f"document.elementFromPoint({x},{y}).click();1"); check("a click on the sign: it ends, and the sign goes", until(lambda: not h.on, 3) and until(lambda: js(sign) == "", 3) and until(lambda: not base.Tap.open, 2)); check("nothing went wrong in the page", js("$('line').textContent") is not None)
    finally: s.close(); over(); time.sleep(.5); shutil.rmtree(out / "profile", ignore_errors=True)


if __name__ == "__main__":
    t = time.time(); dict(mix=mix, windows=windows, page=page)[sys.argv[1] if len(sys.argv) > 1 else "page"]()
    print(f"\n{'all good' if not soak.failed and not soak.died else f'{len(soak.failed)} FAILED: {soak.failed} {soak.died}'}, {time.time() - t:.0f} s"); sys.stdout.flush(); over(); os._exit(bool(soak.failed or soak.died))
