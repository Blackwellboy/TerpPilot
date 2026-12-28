"""ElevenLabs as the ears, against a stand-in server on this PC. Nothing goes out, no microphone, no window, no key.    python lab/scribe_test.py"""
import asyncio, base64, os, sys, threading, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
from aiohttp import web
os.environ.setdefault("TERPPILOT_LAB", "scribe")
import ears, page, scribe

seen, mode, bad = [], dict(way="good"), 0


async def server(request):
    ws = web.WebSocketResponse()
    if mode["way"] == "sent on" and "again" not in request.query:
        return web.Response(status=302, headers={"Location": f"http://localhost:{mode['port']}/?again=1"})
    if mode["way"] == "refused":
        return web.Response(status=401)
    await ws.prepare(request); seen.append(("open", request.headers.get("xi-api-key"), dict(request.query))); size = 0
    if mode["way"] == "greets": await ws.send_json(dict(message_type="session_started"))
    if mode["way"] == "no key": await ws.send_json(dict(message_type="auth_error", error="x"))
    async for m in ws:
        m = m.json()
        if m["message_type"] == "update_keyterms":
            seen.append(("hints", m["keyterms"], size)); await ws.send_json(dict(message_type="keyterms_updated", keyterm_count=len(m["keyterms"]))); continue
        size += len(base64.b64decode(m["audio_base_64"]))
        if mode.get("early"): await ws.send_json(dict(message_type="committed_transcript", text=mode.pop("early")))
        if m["commit"]:
            seen.append(("sound", size)); size = 0
            if mode["way"] == "silent": continue
            if mode["way"] == "late": await asyncio.sleep(1.2)
            if mode["way"] == "cut": await ws.close(); break
            if mode["way"] == "key": await ws.send_json(dict(message_type="auth_error", error="x")); continue
            if mode["way"] == "quota": await ws.send_json(dict(message_type="quota_exceeded", error="x")); continue
            if not ws.closed: await ws.send_json(dict(message_type="committed_transcript", text=mode.get("text", "Click Kubek.")))
            if mode["way"] == "twice": await ws.send_json(dict(message_type="committed_transcript", text=mode.get("text")))
            if mode["way"] == "goes": await ws.close(); break
            if mode["way"] in ("leaves", "tells", "falls"):          # it answers, and some time later it ends the line by itself
                await asyncio.sleep(.2)
                if mode["way"] == "tells": await ws.send_json(dict(message_type="session_time_limit_exceeded", error="x"))
                if mode["way"] == "falls": request.transport.abort()
                else: await ws.close()
                break
    return ws


def serve():
    async def go():
        app = web.Application(); app.router.add_get("/", server); r = web.AppRunner(app); await r.setup(); s = web.TCPSite(r, "127.0.0.1", 0); await s.start()
        mode["port"] = s._server.sockets[0].getsockname()[1]; up.set(); await asyncio.Event().wait()
    asyncio.run(go())


def check(name, ok, more=""):
    global bad; bad += not ok; print("good" if ok else "BAD ", name, more)


up = threading.Event(); threading.Thread(target=serve, daemon=True).start(); up.wait(5)
new = lambda: scribe.Scribe("test-key", f"ws://127.0.0.1:{mode['port']}/")
frames = [np.zeros(512, np.float32) + .1] * 30


def once(s, names=lambda: ["Kubek"]):
    s.begin(frames[:8], names)
    for f in frames[8:]: s.more(f)
    return s.end()


def while_opening(s):
    usual, names = s.open, ["Marlo"]
    async def slow():
        await asyncio.sleep(.1)
        names.clear()                    # he went to a private window
        return await usual()
    s.open = slow
    try:
        seen.clear(); once(s, lambda: [*scribe.OWN, *names])
        check("the window became private while the line was opening", seen[0][:2] == ("hints", list(scribe.OWN)), seen[:1])
    finally:
        s.open = usual


got = scribe.hints(["MARLO - KUBEK", "Marlo - River's End", page.Typed("my private note"), "someone@example.com", "sk-ant-api03-" + "a" * 40, "4111 1111 1111 1111", "https://x.com/abc", "Marlo", "a sentence that is much too long to be a name of anything"])
check("hints", got == ["TerpPilot", "Terp", "Marlo", "Kubek", "River's End"], got)
many = scribe.hints([f"Song number {chr(65 + i // 26)}{chr(97 + i % 26)}{'xyz' * 3}" for i in range(400)]); check("never more than they take", len(many) <= 100 and sum(map(len, many)) <= 1000, (len(many), sum(map(len, many))))
s = new(); check("his words", once(s) == "Click Kubek.", f"{1000 * s.took:.0f} ms"); check("the hints come before the sound", [x[0] for x in seen] == ["open", "hints", "sound"] and seen[1][1:] == (["Kubek"], 0)); check("all of the sound", seen[2][1] == 30 * 512 * 2)
seen.clear(); once(s); check("the same line, the same hints are not told twice", [x[0] for x in seen] == ["sound"])
while_opening(s)
seen.clear(); once(s, lambda: time.sleep(.15) or ["Marlo"]); check("a slow page is waited for", seen[0][:2] == ("hints", ["Marlo"]) and seen[0][2] == 0)
seen.clear(); once(s, lambda: time.sleep(2) or ["Wrong"]); check("a very slow page: no hints rather than old ones", seen[0][:2] == ("hints", ["TerpPilot", "Terp"]), seen[:1])
mode["text"] = "(laughs) Open YouTube."; check("noises are no words", once(s) == "Open YouTube.", s.failed); mode.pop("text")
mode["way"] = "late"; t = time.perf_counter(); check("too late: None", once(s) is None and time.perf_counter() - t < 1.1); mode["way"], mode["text"] = "good", "Next one."; check("late words are never taken for the next ones", once(s) == "Next one."); mode.pop("text")
s.begin(frames, lambda: []); s.drop(); check("a dropped noise, then a request", once(s) == "Click Kubek.")
mode["way"] = "cut"; check("hung up: None", once(s) is None); mode["way"] = "good"; check("and back again", once(s) == "Click Kubek.")
# whose words: an answer belongs to one phrase, whatever else is on the line
def wrote(text, way="good", **more):
    mode.update(way=way, text=text, **more)
    try: return once(s)
    finally: mode.update(way="good"); mode.pop("text")
got = [wrote("First.", "twice")]; time.sleep(.05); got += [wrote("Second."), wrote("Third.")]; check("whose words: an answer that came twice is not the answer to the next phrase, and nothing after it is one behind", got == ["First.", "Second.", "Third."], got)
got = [wrote("send it.", early="Do not"), wrote("Next one.")]; check("whose words: half of them came too early: this PC's count, not \"send it\", and the next are his next", got == [None, "Next one."], got)
got = [wrote("One.", "goes")]; time.sleep(.1); got += [wrote("Two.")]; check("whose words: it hung up between two phrases, and nobody notices", got == ["One.", "Two."], got)
got = [wrote(None), wrote("")]; check("whose words: null is no answer, and nothing is one", got == [None, ""], got)
for text in ("Call (415) 555-0123.", "Send it (but not to Bob).", "Send it (cancel that).", "(stop)", "Verstuur het (niet nu)", "送って（送らないで）", "Post that (don't send it yet).", "Schick es (nicht an Bob).", "Play it (the live one)", "Pay it (up to a hundred and fifty dollars)", "Delete the file(s)", "Open :) please"): check(f"whose words: his own in brackets stay: {text}", wrote(text) == text)
for text, want in (("Open it (laughs).", "Open it."), ("Well (sighs), send it.", "Well, send it."), ("[phone ringing] Hello", "Hello"), ("（笑）開いて", "開いて"), ("[no speech]", "")): check(f"whose words: a noise in brackets goes: {text}", wrote(text) == want)
mode["way"] = "leaves"; once(s); time.sleep(.6); mode["way"] = "good"; seen.clear(); got = once(s); check("hung up while nobody spoke: the next sentence goes over a new line", got == "Click Kubek." and [x[0] for x in seen] == ["open", "hints", "sound"], (got, seen, s.failed))
mode["way"] = "tells"; once(s); time.sleep(.6); mode["way"] = "good"; check("or it said that the time is up, and then hung up", (got := once(s)) == "Click Kubek.", (got, s.failed)); mode["way"] = "falls"; once(s); time.sleep(.6); mode["way"] = "good"; check("or the connection was gone without a word", (got := once(s)) == "Click Kubek.", (got, s.failed))
mode["way"] = "quota"; check("no credits: None", once(s) is None); t = time.perf_counter(); check("then it is not asked at every sentence", once(s) is None and time.perf_counter() - t < .1)
mode["way"] = "refused"; s = new(); check("wrong key: None, and it says so", once(s) is None and "does not accept the key" in s.trouble() and "test-key" not in s.failed + s.trouble(), s.failed)
seen.clear(); mode["way"] = "sent on"; s = new(); check("sent on to another address: neither the key nor his voice goes there", once(s) is None and not seen and "another address" in (s.failed or ""), (seen, s.failed))
mode["way"] = "good"


# before it is chosen in the settings
def works(way, s=None):
    mode["way"] = way; seen.clear()
    try: (s or new()).works(); return ""
    except RuntimeError as e: return str(e)
    finally: mode["way"] = "good"
check("a key that works, with a greeting or without", works("greets") == works("good") == "" and [x[0] for x in seen] == ["open"], seen)
check("a key that does not, refused at the door or behind it", [works(w) for w in ("refused", "no key")] == ["ElevenLabs does not accept the key"] * 2, [works(w) for w in ("refused", "no key")])
check("nobody there", works("good", scribe.Scribe("test-key", "ws://127.0.0.1:9/")) == "ElevenLabs does not answer", works("good", scribe.Scribe("test-key", "ws://127.0.0.1:9/")))
s = new(); mode["way"] = "greets"; s.works(); mode["way"] = "good"; check("and his first words come over that same line", once(s) == "Click Kubek." and [x[0] for x in seen].count("open") == 1, seen)
s = new(); mode["way"] = "cut"; once(s); one = s.trouble(); once(s); two = s.trouble(); mode["way"] = "good"; once(s); check("one lost sentence is no trouble, two are, and then it is over", (one, two, s.trouble()) == ("", "ElevenLabs does not answer", ""), (one, two, s.trouble()))

import words
for a, b, want in (("Click Kubek.", "Click back", True), ("Click Kubek.", "Click Kubek", False), ("Open Kubek.", "Open G", True), ("Open YouTube for me.", "Open up YouTube for me", True), ("Click Kubek.", "Stop", False), ("Send it.", "Don't send it", False),
                   ("Next song.", "What's the weather in Paris today", False), ("Click Kubek.", "Click back and then open the settings of the page for me", False)):
    check(f"whose words: {a} / {b}", words.truer(a, b) == want)

# the ears as a whole: his sentence goes there, and the model on this PC steps in when it does not answer
class Local:
    pass
ears.read, asked = lambda model, what, names=None: asked.append(1) or "local words", []
heard = []; tone = (np.sin(np.arange(16000 * 1.2) * .05) * .3).astype(np.float32); ears.voices = lambda: (lambda frame: float(np.abs(frame).mean() > .05))
e = ears.Ears(lambda *a: heard.append((a[0], e.best)), Local(), want=dict(use="off", device="auto")); e.far = new()
def say():
    heard.clear(); a = np.concatenate((np.zeros(16000), tone, np.zeros(16000 * 2)))
    for i in range(0, len(a), 512): e.feed((a[i:i + 512] * 32767).astype(np.int16).tobytes()); time.sleep(.004)
    time.sleep(1.3); return list(heard)
check("ears: ElevenLabs' words", (g := say()) == [("Click Kubek.", True)], g)
tone = np.concatenate((tone, np.zeros(512 * 5, np.float32), tone)); seen.clear(); check("ears: a small gap in a word stays with ElevenLabs, and all of it is sent", (g := say()) == [("Click Kubek.", True)] and [x for x in seen if x[0] == "sound"][-1][1] > len(tone) * 2, g)
e.here = lambda: True; seen.clear(); check("ears: after \"hold on a second\" nothing he says leaves this PC", (g := say()) == [("local words", False)] and not seen, (g, seen)); e.here = lambda: False
e.here = lambda: True; e.longest = 16000; begins = "local"; e.waited = lambda: lambda text: text.startswith(begins)
check("ears: on hold, a long sentence that begins with \"I'm back\" is heard whole, here", (g := say()) == [("local words", False)], g)
begins = "other"; check("ears: on hold, a long sentence to somebody else is not", (g := say()) == [], g); e.here, e.longest, e.waited = lambda: False, ears.LONGEST, lambda: None
import tongue
lines = lambda: [x[2].get("language_code") for x in seen if x[0] == "open"]; other = []; ears.read = lambda model, what, names=None: other and setattr(tongue, "code", other[0]) or "local words"
broken, tone = tone, tone[:19200]; tongue.use("any"); seen.clear(); check("ears: any language, and he goes on in the same one", (g := say()) == [("Click Kubek.", True)] and not lines(), g)
other.append("de"); check("ears: now he speaks another one. ElevenLabs wrote that down as English, so this PC's words count", (g := say()) == [("local words", False)], g)
other[0] = "fr"; e.longest = 16000; check("ears: a long sentence in a third one: not half of it, the live voice hears that", (g := say()) == [] and e.far.language == "fr", (g, e.far.language)); e.longest = ears.LONGEST; other[0] = "de"; say()
seen.clear(); check("ears: from then on ElevenLabs is asked in that language, on a new line", (g := say()) == [("Click Kubek.", True)] and lines() == ["de"], (g, lines()))
other.clear(); tongue.use("es"); e.other = True; e.change(); seen.clear(); check("ears: from one language to the next in the settings", (g := say()) == [("Click Kubek.", True)] and lines() == ["es"], (g, lines()))
tongue.use("en"); e.other = False; e.change(); tone = broken
told = []; e.tell = lambda text, bad: told.append((text, bad)); mode["way"] = "silent"; check("ears: no answer, this PC's model", (g := say()) == [("local words", False)], g)
say(); mode["way"] = "good"; say(); check("ears: he is told once that it does not answer, and once that it does", told == [("ElevenLabs does not answer. This PC listens by itself meanwhile", "ElevenLabs"), ("ElevenLabs listens again", "")], told)
far = e.far; line = far.line[0]; e.close(); end = time.time() + 5
while time.time() < end and (far.loop.is_running() or e.model): time.sleep(.05)
check("ears: other ears take over, and the line to ElevenLabs is closed", e.far is None and line.closed and not far.loop.is_running(), (e.far, line.closed))

# which names go along: those of the window in front, and none of what he keeps private
import desktop, likely, privacy, tempfile
folder = tempfile.TemporaryDirectory(); lst = Path(folder.name) / "private.txt"; lst.write_text("chase\n", "utf-8"); privacy.names, was = privacy.Names(lst), privacy.names
page.modern, at, privacy.program = lambda hwnd: True, dict(names=["Kubek", "Chase Online", page.Typed("typed by him")], url="https://songs.example/"), lambda pid: "chrome.exe"
page.labels = lambda hwnd, inside=False: at["names"] + ([] if inside else ["Account overview", "Money folder"])         # the browser around the page: another tab and a bookmark
page.address = lambda hwnd: at["url"] if not at.get("next") else at["next"].pop(0)
class Desk:
    front, shy, inside = 7, desktop.Desktop.private, desktop.Desktop.inside
    def names(s, front): return page.labels(front)
def named(far=True, **k):
    at.update(k); a = likely.Around(Desk()); a.far = far; a.look(); time.sleep(.05); got = a.hints(); at.pop("next", None); return got
own = ["TerpPilot", "Terp"]
check("names: those on the page, none of a private site that is linked there, and none of other tabs or bookmarks", named() == own + ["Kubek"], named())
check("names: none of a private site", named(url="https://secure.chase.com/accounts") == own, named())
check("names: none of a password manager's page", named(url="https://vault.bitwarden.com/#/vault") == own, named())
check("names: none of a page that does not say where it is", named(url="") == own, named())
check("names: none when he left a private page while it was read", named(url="https://songs.example/", next=["https://secure.chase.com/", "https://songs.example/"]) == own)
check("names: and none when he came to one", named(next=["https://songs.example/", "https://secure.chase.com/"]) == own)
a = likely.Around(Desk()); a.far = True; at.update(url="https://songs.example/"); a.look(); time.sleep(.05); before = a.hints(); lst.write_text("chase\nsongs.example\n", "utf-8"); privacy.names = privacy.Names(lst)
check("names: none of a site that he has just made private", before == own + ["Kubek"] and a.hints() == own, (before, a.hints()))
check("names: with ears on this PC nothing is prepared for sending", named(far=False) == own); privacy.names = was; folder.cleanup()

# the setup says ElevenLabs, and there is no key: this PC's model is loaded, and once more when it fails
key, loads = os.environ.pop(scribe.KEY, None), []; told.clear(); ears.load = lambda use, *a: loads.append(use) or Local()
n = ears.Ears(lambda *a: heard.append((a[0], n.best)), None, want=dict(use="elevenlabs", device="auto"), tell=lambda *a: told.append(a)); n.up.wait(5)
check("ears: no key, so this PC's model hears, and he is told", loads == ["auto"] and n.model and not n.far and "no ElevenLabs key" in told[0][0], (loads, told))
def breaks(model, what, names=None):
    if len(loads) < 2: raise RuntimeError("the card forgot it")
    return "local words"
ears.read = breaks; e = n; say(); check("ears: a model that breaks is loaded again", loads == ["auto", "auto"] and e.model, (loads, e.failed))
mode["way"] = "silent"; n = ears.Ears(lambda *a: None, None, want=dict(use="elevenlabs", device="auto")); n.up.wait(5); check("ears: with nobody to tell it hears all the same", bool(n.model), n.failed)

# the model beside it is the best one on this PC: a setup for the processor has only small.en
import light
was, light.whisper = light.whisper, lambda *a: Fake(download_model=lambda name, **k: name in here or 1 / 0)
from types import SimpleNamespace as Fake
for here, use, device, want in ((["small.en"], "auto", "cpu", "small.en"), (["base.en", "small.en"], "auto", "cpu", "base.en"), (["distil-large-v3", "base.en"], "auto", "gpu", "distil-large-v3"), (["small.en"], "auto", "gpu", "small.en"), ([], "auto", "cpu", "base.en"), ([], "tiny", "cpu", "tiny.en")):
    check(f"model: {use} on the {device} with {here}: {want}", ears.whisper(use, device) == want, ears.whisper(use, device))
light.whisper = was

# chosen in the settings: the key is tried first, and the names on his screen go over to the new ears
import choices, parts
from types import SimpleNamespace as Fake
old = parts.now(); fresh = dict(old, ears=dict(use="elevenlabs", device="auto"))
def change(far):
    s = Fake(host=Fake(addons={}, failed={}, data=ROOT / "nowhere", minds={}), ears=Fake(names="the names", here="when", close=lambda: None), alone=old["voice"]["use"] == "local", door=threading.RLock(), state="off", log=lambda *a, **k: None, introduce=lambda: None)
    s.new_ears = lambda new: Fake(up=Fake(wait=lambda t: True), model=1, far=far, names=None, here=None, close=lambda: None)
    s.voice = None; swap, undo = choices.refit(s, fresh, lambda: False); swap(); return s.ears
parts.now, choices.wanted, choices.idle = lambda: dict(old, ears=dict(use="auto", device="auto")), lambda setup: [], lambda s: None; fresh["voice"] = old["voice"]
mode["way"] = "good"; g = change(new()); check("settings: the new ears know the names on the screen", (g.names, g.here) == ("the names", "when"), g)
def refused(far):
    try: change(far); return ""
    except choices.No as x: return str(x)
mode["way"] = "refused"; a = refused(new()); b = refused(None); check("settings: a key that does not work, or none, is not taken", a == "ElevenLabs does not accept the key." and b.startswith("There is no ElevenLabs key in"), (a, b))
if key: os.environ[scribe.KEY] = key
print("good" if not bad else f"{bad} not good"); sys.stdout.flush(); os._exit(bool(bad))
