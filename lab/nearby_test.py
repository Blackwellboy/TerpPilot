"""Speech servers: hearing and talking with models that run somewhere else, and what happens when they fail. The servers are pretend ones on this PC, some of them
quite rude. No microphone, no loudspeaker, no model, and no real setup file is touched.

    python lab/nearby_test.py            everything behind the settings page
    python lab/nearby_test.py window     the page itself, clicked through in a Chrome without a window
    python lab/nearby_test.py page       only that part, or any other by its name below
"""
import io, json, os, socket, struct, sys, tempfile, threading, time, types, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
HOME = Path(tempfile.mkdtemp()); FILE = HOME / "data" / "setup.toml"; os.environ["TERPPILOT_SETUP"] = str(FILE); FILE.parent.mkdir()
for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY"): os.environ.pop(k, None)
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import accounts, choices, dictate, ears, nearby, parts, privacy, speech, tongue
good = bad = 0; P = time.perf_counter


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


def raises(do, *a, **k):
    try: return "", do(*a, **k)
    except (OSError, nearby.Failed, choices.No, parts.Wrong) as e: return (nearby.plainly(e) if isinstance(e, (OSError, nearby.Failed)) else str(e)), None


def until(ok, wait=10):
    end = time.time() + wait
    while time.time() < end and not ok(): time.sleep(.01)
    return ok()


def wav(sound=None, rate=24000, kind="<i2", code=1, wide=1, size=None, extra=b"", extensible=False):
    """A WAV file of any sort. sound: -1 to 1."""
    x = np.sin(np.arange(rate // 2) / 9) * .5 if sound is None else sound; x = np.repeat(x[:, None], wide, 1).ravel()
    data = (x * {"<i2": 32767, "<i4": 2 ** 31 - 1}.get(kind, 1)).astype(kind).tobytes(); bits = 8 * np.dtype(kind).itemsize; step = wide * bits // 8
    form = struct.pack("<HHIIHH", 0xFFFE if extensible else code, wide, rate, rate * step, step, bits) + (struct.pack("<HHIH", 22, bits, 0, code) + b"\0" * 14 if extensible else b"")
    return b"RIFF" + struct.pack("<I", 0xFFFFFFFF if size is not None else 36 + len(data)) + b"WAVEfmt " + struct.pack("<I", len(form)) + form + extra + b"data" + struct.pack("<I", len(data) if size is None else size) + data


class Pretend(BaseHTTPRequestHandler):
    """A speech server. `plan` says how it behaves, `got` keeps what came in: (path, fields or JSON, port of the other side)."""
    protocol_version = "HTTP/1.1"
    def log_message(self, *_): pass

    def give(self, status, out, kind="application/json"):
        out = out if isinstance(out, bytes) else json.dumps(out).encode(); self.send_response(status); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
        self.close_connection = bool(self.plan.get("rude")) or self.close_connection        # hangs up without having said so

    def parse_request(self):
        ok = super().parse_request()
        if ok: self.keys.append(self.headers.get("Authorization"))
        return ok

    def do_GET(self):
        self.got.append((self.path, None, self.client_address[1])); lists = self.plan.get("lists", {})
        self.give(200, lists[self.path]) if self.path in lists else self.give(404, dict(detail="Not Found"))

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"])); hears = self.path.endswith("/transcriptions"); fields = json.loads(body) if not hears else {}
        if hears:
            mark = b"--" + self.headers["Content-Type"].partition("boundary=")[2].encode()
            for piece in body.split(mark)[1:-1]:
                top, _, value = piece[2:-2].partition(b"\r\n\r\n"); name = top.partition(b'name="')[2].partition(b'"')[0].decode(); fields[name] = value if name == "file" else value.decode()
        self.got.append((self.path, fields, self.client_address[1])); p = self.plan; time.sleep(p.get("slow", 0))
        if p.get("raw") is not None:
            self.wfile.write(p["raw"]); self.close_connection = True; return
        if p.get("drip"):                       # byte by byte, for ever: in the middle of the answer, or of its headline
            try:
                self.wfile.write(p["drip"])
                while True: self.wfile.write(b" "); time.sleep(.05)
            except OSError: self.close_connection = True; return
        if p.get("endless"):
            self.send_response(200); self.send_header("Connection", "close"); self.end_headers()
            try:
                while True: self.wfile.write(b"x" * 1_000_000)
            except OSError: self.close_connection = True; return
        if p.get("status"): return self.give(p["status"], p.get("why", dict(error=dict(message="no"))))
        if hears and p.get("echo"): self.give(200, dict(text=p["echo"])); self.wfile.flush(); time.sleep(.03)      # the same answer twice
        if hears and p.get("echo"): return self.give(200, dict(text=p["echo"]))
        if hears and p.get("odd") is not None: return self.give(200, p["odd"])
        if hears and any(fields.get(k) in no for k, no in p.get("refuses", {}).items()): return self.give(400, dict(error=dict(message="I do not know that")))
        if hears:
            text = p.get("text", "open the calculator"); sure = fields.get("response_format") == "verbose_json"
            return self.give(200, dict(text=text, **(dict(language=p.get("language", "english"), segments=p.get("segments", [dict(id=0, text=text, avg_logprob=-.1, no_speech_prob=.01)])) if sure else {})))
        self.give(200, p.get("sound") if p.get("sound") is not None else wav(), "audio/wav")


def serve(port=0, **plan):
    kind = type("Server", (Pretend,), dict(plan=plan, got=[], keys=[])); s = ThreadingHTTPServer(("127.0.0.1", port), kind); s.daemon_threads, s.handle_error = True, lambda *_: None        # who hangs up on it is part of the test
    threading.Thread(target=s.serve_forever, kwargs=dict(poll_interval=.02), daemon=True).start(); kind.at, kind.site, kind.port = f"http://127.0.0.1:{s.server_port}/v1", s, s.server_port
    return kind


def gone(kind): kind.site.shutdown(); kind.site.server_close()
class Whisper:
    """Stands for the model on this PC."""
    made = 0
    def __init__(self, text="heard on this PC"): Whisper.made += 1; self.text, self.model, self.many = text, types.SimpleNamespace(device="cuda"), False
    def transcribe(self, sound, **_): return [types.SimpleNamespace(text=self.text, no_speech_prob=0., avg_logprob=0., tokens=[])], None


SOUND = np.sin(np.arange(16000) / 20).astype(np.float32) * 2          # too loud on purpose


def hearing():
    A = serve(); far = nearby.Hears(dict(address=A.at + "/", model="parakeet"))
    check("the words come back, with how sure it is", (r := far.ask(SOUND, "en")) and r[0][0].text == "open the calculator" and r[0][0].avg_logprob == -.1 and r[1] == "english", r)
    path, sent, _ = A.got[-1]
    with wave.open(io.BytesIO(sent["file"])) as f: shape = f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getnframes(); high = np.abs(np.frombuffer(f.readframes(16000), "<i2")).max()
    check("it got a proper sound file, the model and the language", path == "/v1/audio/transcriptions" and shape == (1, 2, 16000, 16000) and high == 32767 and (sent["model"], sent["language"]) == ("parakeet", "en"), (path, shape, high))
    n = len(A.got); [far.ask(SOUND, "en") for _ in range(5)]; check("one connection for all of it", len({p for _, _, p in A.got[n - 1:]}) == 1, A.got[n:])
    A.plan["rude"] = True; far.ask(SOUND, "en"); time.sleep(.1); n = len(A.got); r = raises(far.ask, SOUND, "en"); check("it had hung up between two sentences: nobody notices", r[0] == "" and len(A.got) == n + 1, r); A.plan.pop("rude")
    out = []; many = [threading.Thread(target=lambda: out.append(far.ask(SOUND, "en")[0][0].text)) for _ in range(12)]; [t.start() for t in many]; [t.join(10) for t in many]; check("the ears and the dictation at once", out == ["open the calculator"] * 12, out)
    # not every server knows everything
    for name, refuses, sure, tongues in (("how sure it is", dict(response_format=["verbose_json"]), False, True), ("languages", dict(language=["en"]), True, False), ("either", dict(response_format=["verbose_json"], language=["en"]), False, False)):
        B = serve(refuses=refuses); one = nearby.Hears(dict(address=B.at)); r = raises(one.ask, SOUND, "en"); one.ask(SOUND, "en"); n = len(B.got); one.ask(SOUND, "en")
        check(f"a server without {name}: found out twice, then remembered", r[0] == "" and (one.sure, one.tongues) == (sure, tongues) and len(B.got) == n + 1, (r, one.sure, one.tongues, len(B.got) - n)); gone(B)
    B = serve(refuses=dict(language=["en"], response_format=["verbose_json"])); one = nearby.Hears(dict(address=B.at)); one.ask(SOUND); one.ask(SOUND); n = len(B.got); one.ask(SOUND); check("the same where no language is asked for", len(B.got) == n + 1 and one.tongues and not one.sure, len(B.got) - n)
    one.ask(SOUND, "en"); one.ask(SOUND, "en"); check("and languages are still tried later", one.tongues is False); gone(B)
    B = serve(status=503); one = nearby.Hears(dict(address=B.at)); raises(one.ask, SOUND, "en"); r = len(B.got); B.plan.update(status=500); raises(one.ask, SOUND, "en"); B.plan.clear(); B.plan["refuses"] = dict(response_format=["verbose_json"]); one.ask(SOUND, "en"); B.plan.clear(); one.ask(SOUND, "en"); check("busy, or one bad moment, is no reason to ask for less from then on", r == 1 and (one.sure, one.tongues, one.less) == (True, True, 0), (r, one.sure, one.tongues)); gone(B)
    # what comes back
    for name, odd, want in (("only the text", dict(text=" hello "), [" hello "]), ("nothing", dict(text=""), []), ("blank", dict(text=" \n"), []), ("parts without a word on how sure", dict(text="a b", segments=[dict(text="a"), dict(text="b")]), ["a b"]), ("parts that are none", dict(text="a", segments="no"), ["a"]), ("null for the parts", dict(text="a", segments=None, language=None), ["a"]),
                            ("a line for each part", dict(text=" Hello there.\n The second part.\n"), [" Hello there. The second part. "]), ("two parts", dict(text="a b", segments=[dict(text="a", avg_logprob=-.2), dict(text="b", avg_logprob=-.3, no_speech_prob=None)]), ["a", "b"]), ("one part without a word on how sure", dict(text="Do not send.", segments=[dict(text="Do not"), dict(text=" send.", avg_logprob=-.1)]), ["Do not", " send."]), ("no text at all, and a part without a word on how sure", dict(text="", segments=[dict(text="send")]), []), ("no text at all, and only one of the parts says how sure", dict(text="", segments=[dict(text="Do not"), dict(text=" send.", avg_logprob=-.1)]), []), ("null for how sure one part is", dict(text="Do not send.", segments=[dict(text="Do not", avg_logprob=None), dict(text=" send.", avg_logprob=-.1)]), ["Do not", " send."]), ("another alphabet", dict(text="Öffne den Taschenrechner 計算機"), ["Öffne den Taschenrechner 計算機"])):
        A.plan["odd"] = odd; r = raises(far.ask, SOUND, "en"); check(f"an answer with {name}", r[0] == "" and [x.text for x in r[1][0]] == want, r)
    A.plan["odd"] = dict(text="Thanks for watching", segments=[dict(text="Thanks for watching", avg_logprob=-.3, no_speech_prob=.9)]); check("what it makes up out of breathing counts as nothing", ears.read(far, SOUND) == "")
    A.plan["odd"] = dict(text="Do not send.", segments=[dict(text="Do not"), dict(text=" send.", avg_logprob=-.1)]); check("a negation is never lost on the way", ears.read(far, SOUND) == "Do not send.", ears.read(far, SOUND)); A.plan["odd"]["segments"][1]["avg_logprob"] = -2; check("  and one unsure part makes all of it unsure", ears.read(far, SOUND) == "")
    # whose words: the parts and the text do not agree, noises, and what comes in between two sentences
    part = lambda *texts, sure=-.1: [dict(text=x, avg_logprob=sure) for x in texts]; nan = float("nan")
    for name, text, rows, want in (("the first part is missing", "Do not send it.", part(" send it."), "Do not send it."), ("the last one is", "Send it. No, don't.", part("Send it."), "Send it. No, don't."), ("one part is null", "Do not send it.", [None] + part("send it."), "Do not send it."), ("a part comes twice", "Next song.", part("Next song.", "Next song."), "Next song."), ("in another order", "Do not send it. Delete it.", part("Delete it.", "Do not send it."), "Do not send it. Delete it."),
                                   ("cut inside a word", "Open the calculator", part(" Open the calcu", "lator"), "Open the calculator"), ("no spaces between words", "計算機を開いて。音楽を止めて。", part("計算機を開いて。", "音楽を止めて。"), "計算機を開いて。音楽を止めて。"), ("the parts say more", "send it.", part("Do not", " send it."), "Do not send it."), ("a part is missing, and it is not sure", "Do not send it.", part("send it.", sure=-2), ""), ("no number for how sure", "Send it", [dict(text="Send", avg_logprob=nan)] + part(" it", sure=-2), ""),
                                   ("nobody talked", " [BLANK_AUDIO]", part(" [BLANK_AUDIO]"), ""), ("the wind", "(wind blowing)", part("(wind blowing)"), ""), ("a cough", "*coughs*", part("*coughs*"), ""), ("a noise beside words", "[BLANK_AUDIO] Open it.", part("[BLANK_AUDIO]", " Open it."), "Open it."), ("his own brackets", "Call (415) 555-0123 (but not now)", part("Call (415) 555-0123 (but not now)"), "Call (415) 555-0123 (but not now)"), ("brackets and nothing else", "(415)", part("(415)"), "(415)"), ("a yes beside music is none", "[Music] Yes, do it.", part("[Music]", " Yes, do it."), "[Music] Yes, do it."), ("said twice", "Next. Next.", part("Next.", " Next."), "Next. Next.")):
        A.plan["odd"] = dict(text=text, segments=rows); got = ears.read(far, SOUND); check(f"whose words, {name}", got == want, got)
    A.plan.pop("odd"); A.plan["echo"] = "First."; got = [far.ask(SOUND)[0][0].text]; A.plan["echo"] = None; time.sleep(.15)
    for A.plan["text"] in ("Second.", "Third."): got.append(far.ask(SOUND)[0][0].text)
    check("whose words: an answer sent twice is not the answer to the next sentence", got == ["First.", "Second.", "Third."], got); A.plan.pop("text"); A.plan.pop("echo")
    A.plan["odd"] = dict(text="Thank you."); check("also when it does not say how sure it is", ears.read(far, SOUND) == ""); A.plan.pop("odd")
    for name, plan, says in (("an error with 200", dict(odd=dict(error="failed to read audio")), "failed to read audio"), ("a web page", dict(odd=b"<html>hi</html>"), "error 200"), ("a list", dict(odd=[]), "error 200"), ("a number as text", dict(odd=dict(text=5)), "error 200"), ("a riddle in a riddle", dict(odd=b"[" * 200_000), "error 200"), ("an error like that", dict(status=500, why=b'{"error":' * 100_000), "error 500"), ("another place", dict(status=404, why=b"nope"), "/v1?"),
                             ("no such model", dict(status=404, why=dict(error=dict(message="Model 'x' not found"))), "Model 'x' not found"), ("the form of FastAPI", dict(status=422, why=dict(detail=[dict(loc=["body"], msg="Field required")])), "Field required"), ("an error of its own", dict(status=500, why=b""), "error 500"), ("a redirect", dict(status=307, why=b""), "error 307"),
                             ("something that is not the web", dict(raw=b"SSH-2.0-OpenSSH_9\r\n"), "no web server"), ("half an answer", dict(raw=b"HTTP/1.1 200 OK\r\nContent-Length: 999\r\n\r\n{\"text\""), "cut off"), ("nothing at all", dict(raw=b""), "cannot be reached")):
        keep = dict(A.plan); A.plan.update(plan); one = nearby.Hears(dict(address=A.at)); r = raises(one.ask, SOUND, "en"); check(f"{name}: said plainly", says in r[0], r); A.plan.clear(); A.plan.update(keep); check(f"{name}: and the next sentence is fine again", raises(one.ask, SOUND, "en")[0] == "")
    keep, nearby.MOST = nearby.MOST, 3_000_000; A.plan["endless"] = True; start = P(); r = raises(far.ask, SOUND, "en"); check("a radio station", "stop sending" in r[0] and P() - start < 5, (r, P() - start)); A.plan.pop("endless"); nearby.MOST = keep
    A.plan["slow"] = 1; two = [threading.Thread(target=lambda: out.append(raises(far.ask, SOUND, "en", .5))) for _ in range(4)]; start = P(); [t.start() for t in two]; [t.join(9) for t in two]; check("four at once at one that hangs do not wait for each other", P() - start < 1.6 and all("too long" in r[0] for r in out[-4:]), (P() - start, out[-4:]))
    A.plan.update(slow=.5, status=500); start = P(); r = raises(far.ask, SOUND, "en", .8); check("one that thinks for long before it says no is not asked in every way there is", r[0] == "no" and P() - start < 1.4, (r, P() - start)); A.plan.pop("status")
    A.plan["slow"] = 2; start = P(); r = raises(far.ask, SOUND, "en", .3); check("one that thinks forever is left after its time", "too long" in r[0] and P() - start < 1, (r, P() - start))
    A.plan.clear()
    for name, head in (("an answer", b"HTTP/1.1 200 OK\r\nContent-Length: 99999\r\n\r\n"), ("one without an end", b"HTTP/1.0 200 OK\r\n\r\n"), ("a headline", b"HTTP/1.1 200 OK\r\nX: ")):
        A.plan["drip"] = head; start = P(); r = raises(far.ask, SOUND, "en", .4); check(f"{name} that comes in drops is left after its time", "too long" in r[0] and P() - start < .8, (r, P() - start)); one = nearby.Hears(dict(address=A.at)); t = threading.Thread(target=lambda: out.append(raises(one.ask, SOUND, "en"))); t.start(); time.sleep(.3); start = P(); one.close(); t.join(5); check(f"{name} in drops: closed is closed", P() - start < .5 and out[-1][0], (out[-1], P() - start))
    A.plan.pop("drip"); check("and it is fine again", raises(far.ask, SOUND, "en")[0] == ""); A.plan["slow"] = .7; far.ask(SOUND, "en"); r = far.slow; A.plan["slow"] = 0; far.ask(SOUND, "en"); check("it is known to be slow as long as it is", (r, far.slow) == (True, False), far.took)
    A.plan["segments"] = [dict(text="on TV", avg_logprob=-.1, start=1.5, compression_ratio=1.1)]; rows, _ = far.transcribe(SOUND, language=None, beam_size=1); check("what the PC plays is written down as well, with when it was", [(x.text, x.start, x.compression_ratio) for x in rows] == [("on TV", 1.5, 1.1)] and "language" not in A.got[-1][1], rows); A.plan.clear(); A.plan["slow"] = 2
    t = threading.Thread(target=lambda: out.append(raises(far.ask, SOUND, "en"))); t.start(); time.sleep(.3); start = P(); far.close(); t.join(5); check("closed: whoever waits is told now", P() - start < .5 and out[-1][0], (out[-1], P() - start)); check("and nothing goes there any more", raises(far.ask, SOUND)[0] != "")
    A.plan.pop("slow"); gone(A)
    one = nearby.Hears(dict(address=f"http://localhost:{(B := serve()).port}/v1")); B.plan["rude"] = True; one.ask(SOUND, "en"); took = []
    for _ in range(3): time.sleep(.05); start = P(); one.ask(SOUND, "en"); took.append(P() - start)
    check("a name with two addresses costs its two seconds once at most", max(took) < .5, took); gone(B)
    start = P(); check("nobody there: told at once", "nothing is running" in raises(nearby.Hears(dict(address=B.at)).ask, SOUND)[0] and P() - start < 1.4, P() - start)
    check("a name that cannot be", not parts.web("http://my..server:8000/v1") and nearby.offers("http://my..server:8000/v1") is None and raises(nearby.Hears(dict(address="http://my..server:8000/v1")).ask, SOUND)[0] != ""); check("no such PC", "no PC with that name" in raises(nearby.Hears(dict(address="http://no-such-pc.invalid:1/v1")).ask, SOUND)[0])
    B = serve(); check("https to one that has none", raises(nearby.Hears(dict(address=B.at.replace("http:", "https:"))).ask, SOUND)[0] == "it does not speak https"); gone(B)


def names():
    import likely, page
    A = serve(text="Click Kubek."); desk = types.SimpleNamespace(front=7, private=lambda h: False, inside=lambda h: ["Kubek", page.Typed("His draft"), "somebody@example.com", "Send it"], names=lambda h: ["Other tab"])
    desk.shy = lambda h: desk.private(h)
    around = likely.Around(desk, own=lambda: ["His notes"], taught=lambda: ["Marlo"])
    far = nearby.Hears(dict(address=A.at)); heard = []; voices, ears.voices = ears.voices, lambda: lambda frame: abs(frame).mean() > .05
    e = ears.Ears(lambda *a: heard.append(a[0]), far, want=dict(use="server", device="cpu")); e.names = around; e.up.wait(5)
    def ask(model=far):
        ears.read(model, SOUND, around, prompt=True)
        return A.got[-1][1].get("prompt", "")
    try:
        e.feed(nearby.clip(SOUND)[44:]); until(lambda: e.talking and around.at == 7 and not around.busy.locked(), 2); e.feed(bytes(32000))
        prompt = A.got[-1][1].get("prompt", "") if until(lambda: heard, 3) else ""
        check("a call: names from this page and Your words, nothing typed, private or from another tab", heard == ["Click Kubek."] and prompt == "TerpPilot, Terp, Marlo, Kubek", (heard, prompt))
        ears.read(far, SOUND, around); check("outside a call: even the last window read stays here", "prompt" not in A.got[-1][1])
        desk.private = lambda h: True; check("he made it private while speaking: no names at all", not ask())
        desk.private = lambda h: False; desk.front = 8; check("another window is in front", "Kubek" not in ask()); desk.front = 7
        inside, desk.inside = desk.inside, lambda h: ["New page"]
        check("another tab in the same window: no old names", (got := ask()) and "Kubek" not in got, got); desk.inside = inside
        taught, around.taught = around.taught, lambda: []
        check("he took a name out of Your words", "Marlo" not in ask()); around.taught = taught
        around.closed = lambda: True; check("waiting for a yes: no help", not ask()); around.closed = lambda: False
        with around.busy: check("a window still being read costs no wait", not ask())
        slow = threading.Event(); desk.private = lambda h: slow.wait(3); start = P()
        check("a privacy check that hangs: still heard, without names", not ask() and P() - start < 2)
        slow.set(); until(lambda: not around.busy.locked()); desk.private = lambda h: False
        for address in ("http://other-pc:8000/v1", "https://speech.example/v1"):
            for allowed in ("", address + "/elsewhere", address):
                model = nearby.Hears(dict(address=address, names_at=allowed)); model.way = far.way     # the pretend server, even for another PC
                check("only the address he agreed to gets names", ("Kubek" in ask(model)) == (allowed == address), (address, allowed))
        A.plan.update(odd=dict(text="TERPPILOT. Terp, Marlo, Kubek!"))
        check("a server repeats the list into the quiet", not ears.read(far, np.zeros_like(SOUND), around, prompt=True))
        A.plan.update(odd=dict(text="", segments=[dict(text="TerpPilot, Terp", avg_logprob=-.1), dict(text="Marlo, Kubek", avg_logprob=-.1)]))
        check("also in the parts alone", not ears.read(far, SOUND, around, prompt=True))
        A.plan.update(status=503, why=dict(error=prompt)); why, _ = raises(far.ask, SOUND, likely=around)
        check("a server error cannot show the names", "503" in why and "Kubek" not in why, why)
        A.plan.clear(); A.plan.update(refuses=dict(prompt=[prompt])); n = len(A.got)
        check("a server without prompts gets that same sound again and keeps the language", ears.read(far, SOUND, around, prompt=True) == "open the calculator" and len(A.got) == n + 2 and "prompt" not in A.got[-1][1] and A.got[n][1]["file"] == A.got[-1][1]["file"] and A.got[-1][1]["language"] == "en")
        n = len(A.got); check("then it is asked only once", not ask() and len(A.got) == n + 1 and not far.watch.why)
    finally: e.close(); ears.voices = voices; gone(A)


def failing():
    """The server goes and comes back. Somebody always hears."""
    nearby.AGAIN = .3; Whisper.made = 0; A = serve(); told = []; port = A.port; before, parts.NOW = parts.NOW, None
    far = nearby.Hears(dict(address=A.at), Whisper, lambda text, bad: told.append((bad, text))); say = lambda: ears.read(far, SOUND)
    check("while it works, nothing is loaded here", say() == "open the calculator" and Whisper.made == 0 and far.device == "server" and not told)
    gone(A); far.way.drop(); first = say(); check("it goes: this very sentence is heard on this PC", first == "heard on this PC" and Whisper.made == 1 and far.device == "cuda", first)
    check("he is told once, with the reason", len(told) == 1 and told[0][0] and "nothing is running at that address" in told[0][1] and "127.0.0.1" in told[0][1], told)
    start = P(); rest = [say() for _ in range(50)]; check("nobody waits for it meanwhile, and the model is loaded once", set(rest) == {"heard on this PC"} and P() - start < .5 and Whisper.made == 1 and len(told) == 1, (P() - start, told))
    check("the dictation hears as well", dictate.hear(far, SOUND) == "heard on this PC")
    near = types.SimpleNamespace(mend=lambda said, judge, spare: f"{said} by {judge}"); far.mine.judge = "its judge"; check("the names on the screen help the model on this PC", ears.read(far, SOUND, near) == "heard on this PC by its judge", ears.read(far, SOUND, near))
    A = serve(port); check("it is back: found without anybody asking", until(lambda: not far.watch.why, 5) and told[-1] == ("", "Your speech server 127.0.0.1:%d works again" % port), told); check("and is used again, and the memory here is given back", say() == "open the calculator" and far.mine is None and far.device == "server"); check("and the names stay here", ears.read(far, SOUND, near) == "open the calculator")
    A.plan.update(status=503, why=dict(error="busy")); check("an error for one sentence: the same", say() == "heard on this PC" and "busy" in told[-1][1], told[-1]); n = len(A.got); time.sleep(1); check("while it goes on failing it is asked now and then", 1 <= len(A.got) - n <= 12, len(A.got) - n); A.plan.clear(); until(lambda: not far.watch.why, 5)
    A.plan["slow"] = 5; keep, nearby.WAIT = nearby.WAIT, .3; far.ask.__func__.__defaults__ = ("", .3); start = P(); r = say(); check("one that hangs: heard here after its time", r == "heard on this PC" and P() - start < 1.5, (r, P() - start)); nearby.WAIT = keep; far.ask.__func__.__defaults__ = ("", keep)
    nearby.shut(far); time.sleep(.2); A.plan.clear(); n = len(told), len(A.got); time.sleep(1); check("other ears took over: it is left alone, and nobody hears about it", (len(told), len(A.got)) == n, (told[n[0]:], len(A.got) - n[1])); nearby.shut(Whisper())
    A.plan.update(status=500); told.clear(); none = []
    def nothing(): none.append(1); raise RuntimeError("no model on this PC")
    far = nearby.Hears(dict(address=A.at), nothing, lambda text, bad: told.append(text)); r = [say() for _ in range(5)]; check("no model here either: silence, but no end, and he is told", r == [""] * 5 and len(told) == 2 and "nobody hears you" in told[1] and len(none) == 1 and far.device == "nowhere", (r, told, none))
    import gc, weakref; made = []; gc.disable()
    def held(): m = Whisper(); m.judge = types.SimpleNamespace(model=m); made.append(weakref.ref(m)); return m         # as likely.Judge does with a real one
    B = serve(status=500); one = nearby.Hears(dict(address=B.at), held); ears.read(one, SOUND); B.plan.clear(); until(lambda: not one.watch.why, 5); ears.read(one, SOUND); r = made[0]() is None; one.own(stays=True); one.close(); check("what stood in is gone from the graphics card at once, and what stayed when it is closed", r and len(made) == 2 and made[1]() is None, (r, made)); gc.enable(); gone(B)
    A.plan.clear(); until(lambda: not far.watch.why, 5); check("and when the server is back, he is heard", say() == "open the calculator"); far.close()
    A.plan.update(status=500); far = nearby.Hears(dict(address=A.at), Whisper, lambda text, bad: 1 / 0); check("a note that cannot be shown is no reason to hear nothing", say() == "heard on this PC"); far.close()
    Whisper.made = 0; slow = lambda: (time.sleep(.3), Whisper())[1]; told.clear(); far = nearby.Hears(dict(address=A.at), slow, lambda text, bad: told.append(text)); out = []; two = [threading.Thread(target=lambda: out.append(say())) for _ in range(6)]; [t.start() for t in two]; [t.join(5) for t in two]
    check("six at once when it fails: one model, one note", out == ["heard on this PC"] * 6 and Whisper.made == 1 and len(told) == 1, (out, Whisper.made, told)); far.close(); gone(A)
    # through the real ears
    A = serve(); real = ears.load; loads = []
    ears.load = lambda use="auto", *a: real(use, *a) if use == "server" else (loads.append(use), Whisper())[1]
    try:
        heard = []; e = ears.Ears(lambda *a: heard.append(a), want=dict(use="server", device="auto", address=A.at), tell=lambda text, bad: told.append(text)); check("the ears start with it", e.up.wait(5) and isinstance(e.model, nearby.Hears) and not e.failed and not loads, e.failed)
        old = e.model; tongue.pick = "de"; e.change(); e.up.wait(5); check("another language: another connection, the old one is closed", until(lambda: old.way.shut) and e.model is not old and isinstance(e.model, nearby.Hears)); tongue.pick = "en"; old = e.model; e.close(); check("closed with the ears", until(lambda: old.way.shut and e.model is None))
        gone(A); told.clear(); e = ears.Ears(lambda *a: None, want=dict(use="server", device="auto", address=A.at), tell=lambda text, bad: told.append(text)); check("not there at the start: this PC's model gets ready at once", e.up.wait(8) and e.model.device == "cuda" and loads == ["auto"] and len(told) == 1, (e.failed, loads, told)); e.close()
    finally: ears.load, parts.NOW, nearby.AGAIN = real, before, 20


def always():
    """What listens all the time does it with the model on this PC. The server gets only what he says to TerpPilot."""
    import hearsay, wake
    Fake = types.SimpleNamespace; Whisper.made = 0; A = serve(); told = []; before, parts.NOW, nearby.AGAIN = parts.NOW, None, .3; sent = lambda: len(A.got)
    far = nearby.Hears(dict(address=A.at), Whisper, lambda text, bad: told.append(text)); mine = ears.own(far); check("the model on this PC comes along when something needs it", isinstance(mine, Whisper) and not sent() and ears.own(mine) is mine)
    near = Fake(mend=lambda said, judge, spare: f"{said} by {judge}"); mine.judge = "its judge"; check("he himself is still heard by the server, and nothing here has a say in it", ears.read(far, SOUND, near) == "open the calculator" and sent() == 1); check("     and it stays, for the next word", ears.own(far) is mine and Whisper.made == 1)
    # the start phrase, with the real thread that waits for it
    pushed, looks, asks = [], [], []; voices, ears.voices = ears.voices, lambda: None; phrase, wake.Phrase = wake.Phrase, lambda model, what: Fake(model=model, phrase=what, code=tongue.code, hears=lambda sound: looks.append(model) or len(looks) > 2); locked, wake.native.locked = wake.native.locked, lambda: False
    s = Fake(ears=Fake(model=far, feed=lambda d: None), names=None, state="idle", pending=None, voice=Fake(kind="none"), speakers=Fake(theirs=lambda *a: False), push=lambda **m: pushed.append(m), brief=lambda: None, survive=lambda *a: pushed.append(a), played=lambda *a: False, log=lambda *a, **k: None, written=asks.append, speak=lambda t: None)
    w = wake.Wake(s); w.use(True, "Hey Terp"); n = sent()
    def hear(level, seconds): [w.takes(np.full(ears.FRAME, level * 32767, np.int16).tobytes()) for _ in range(int(seconds * 16000 / ears.FRAME))]; until(lambda: w.sound.empty()); time.sleep(.05)
    for _ in range(2): hear(0, .6); hear(.2, 1); hear(0, .6)
    check("waiting for the start phrase: this PC looks, and nothing goes to the server", looks == [mine] * 2 and sent() == n, (len(looks), sent() - n)); hear(.2, 1); hear(0, 1.2); check("     after the phrase it does", until(lambda: sent() == n + 1) and until(lambda: len(asks) == 1), (sent() - n, asks, pushed)); w.close()
    # the model here loads for long, somebody talks in the room, and only then he presses the key
    load, long, wake.LONG, slow = threading.Event(), wake.LONG, 60, nearby.Hears(dict(address=A.at), lambda: load.wait(5) and mine); s.ears.model, s.names = slow, Fake(look=lambda: None, mend=lambda said, *_: said); w = wake.Wake(s); w.use(True, "Hey Terp"); time.sleep(.1); n = sent()
    [w.takes(np.full(ears.FRAME, 3000, np.int16).tobytes()) for _ in range(90)]; w.press(); [w.takes(np.full(ears.FRAME, 9000, np.int16).tobytes()) for _ in range(20)]; load.set(); w.release(True); until(lambda: w.mode == "" and w.sound.empty()); loud = [np.abs(np.frombuffer(g[1]["file"][44:], "<i2")).min() for g in A.got[n:]]
    check("what was said before the key went down reaches nobody, however long the model here takes to load", len(loud) == 1 and loud[0] > 8000, loud); w.close(); slow.close(); s.ears.model, s.names, wake.LONG = far, None, long
    h = hearsay.Hearsay.__new__(hearsay.Hearsay); h.host = Fake(s=s); n = sent(); check("a name in what the PC plays: found here as well", h.read(SOUND, Fake(likely=None)) == "heard on this PC" and sent() == n, sent() - n)
    A.plan.update(status=500); check("the server fails: the same model stands in", ears.read(far, SOUND) == "heard on this PC" and Whisper.made == 1); A.plan.clear(); until(lambda: not far.watch.why, 5); far.close()
    # there is no model on this PC
    def nothing(): raise RuntimeError("no model on this PC")
    told.clear(); pushed.clear(); far = s.ears.model = nearby.Hears(dict(address=A.at), nothing, lambda text, bad: told.append(text)); w = wake.Wake(s); w.use(True, "Hey Terp"); check("no model here: he is told that the phrase cannot work, and it does not pretend to wait", until(lambda: any("start phrase needs" in m.get("text", "") for m in pushed)) and (w.look(), w.told)[1] == "" and not told, (pushed, told)); w.close()
    check("     the server hears him all the same", ears.read(far, SOUND) == "open the calculator"); A.plan.update(status=500); ears.read(far, SOUND); check("     and when that fails too, he is told", any("nobody hears you" in t for t in told), told); far.close(); gone(A)
    ears.voices, wake.Phrase, wake.native.locked, parts.NOW, nearby.AGAIN = voices, phrase, locked, before, 20


def captions_too():
    """Captions write down all this PC plays, so they are not for a server either, whatever they need a model for."""
    import captions; A = serve(text="open the calculator"); far = nearby.Hears(dict(address=A.at), Whisper); table = dict(use="server", address=A.at, device="cpu")
    host = types.SimpleNamespace(data=FILE.parent, s=types.SimpleNamespace(ears=types.SimpleNamespace(model=far, failed=False)))
    c = captions.Captions(host)
    was, parts.now = parts.now, lambda: dict(ears=dict(table), brain=dict(use="local"))
    try:
        c.on, c.hears = True, "en"
        lent, want = c.here()
        check("captions with a speech server as his ears: the model on this PC writes them", isinstance(lent, Whisper) and c.model(False) is lent and want["use"] == "auto" and want["device"] == "cpu", (lent, want))
        c.on = False
        stopped = False
        try: c.model(False)
        except captions.Trouble as e: stopped = "reading has ended" in str(e)
        check("a stopped caption reading cannot borrow the model", stopped)
        check("and the server hears none of it", not A.got, len(A.got))
    finally: parts.now = was; far.close(); gone(A)


def languages():
    A = serve(); far = nearby.Hears(dict(address=A.at), Whisper); long = np.tile(SOUND, 3); was = tongue.pick, tongue.code
    try:
        tongue.use("de"); ears.take(far, SOUND); check("the language he chose is asked for", A.got[-1][1]["language"] == "de")
        tongue.use("any"); A.plan.update(language="german", text="Öffne den Rechner"); r = ears.take(far, long); check("any: a long sentence tells which one", r[1] == "de" and tongue.code == "de" and "language" not in A.got[-1][1], r)
        ears.take(far, SOUND); check("a short one does not", A.got[-1][1]["language"] == "de"); A.plan.update(language="en"); check("a server that gives letters", ears.take(far, long)[1] == "en"); A.plan.update(language="de-AT"); n = len(A.got); check("and one that gives the country as well", ears.take(far, long)[1] == "de" and len(A.got) == n + 1); A.plan.update(language="en-US"); ears.take(far, long)
        A.plan.update(language="klingon"); n = len(A.got); check("one that is not known here: read again in the one in force", ears.take(far, long)[1] == "en" and len(A.got) == n + 2 and A.got[-1][1]["language"] == "en", A.got[n:])
        tongue.asked = True; A.plan.update(language="german"); check("while a question is open it stays", ears.take(far, long)[1] == "en")
        tongue.asked = False; A.plan.update(refuses=dict(response_format=["verbose_json"])); check("a server that never says which: it stays as well", ears.take(far, long)[1] == "en")
    finally: tongue.asked = False; tongue.use(was[0]); gone(A)


def sounds():
    x = np.sin(np.arange(12000) / 9) * .5
    for name, data, rate in (("16 bits", wav(x), 24000), ("32 bits", wav(x, kind="<i4"), 24000), ("fractions", wav(x, kind="<f4", code=3), 24000), ("long fractions", wav(x, kind="<f8", code=3), 24000), ("two channels", wav(x, wide=2), 24000), ("the extended form", wav(x, kind="<f4", code=3, extensible=True), 24000), ("48,000 a second", wav(x, rate=48000), 48000),
                             ("no length, sent while it talks", wav(x, size=0xFFFFFFFF), 24000), ("length nought", wav(x, size=0), 24000), ("more length than there is", wav(x, size=10 ** 8), 24000), ("notes in front of the sound", wav(x, extra=b"LIST" + struct.pack("<I", 5) + b"INFO?\0"), 24000)):
        r = raises(nearby.samples, data); check(f"sound with {name}", r[0] == "" and r[1][1] == rate and r[1][0].dtype == np.int16 and abs(len(r[1][0]) - 12000) < 2 and abs(int(np.abs(r[1][0]).max()) - 16383) < 40, (r[0], r[1] and (len(r[1][0]), r[1][1], r[1][0].max())))
    for name, data, says in (("nothing", b"", "no sound"), ("an MP3", b"ID3\x04" + b"\0" * 99, "something else"), ("an error", b'{"error": {"message": "voice not found"}}', "voice not found"), ("silence", wav(np.zeros(9000)), "silence"), ("no sound in it", wav(np.zeros(0)), "silence"), ("8 bits", wav(x, kind="<i1"), "not known"), ("a cut file", wav(x)[:30], "not known"), ("no form", b"RIFF\0\0\0\0WAVEdata\x04\0\0\0abcd", "not known"),
                             ("no channels", wav(x).replace(struct.pack("<HH", 1, 1), struct.pack("<HH", 1, 0), 1), "not known")):
        r = raises(nearby.samples, data); check(f"{name} is no sound", says in r[0], r)
    r = raises(nearby.samples, wav(np.array([np.nan, np.inf, -np.inf, .5] * 99), kind="<f4", code=3)); check("numbers that are none", r[0] == "" and np.abs(r[1][0].astype(int)).max() <= 32767, r)


class Windows(speech.Reader):
    """Stands for Windows' own voice, so nothing is started. It knows English and German."""
    made = []
    def __init__(self, name="", speed=0): self.name, self.title, self.speed = name, "Windows", speed; Windows.made.append((name, threading.get_ident()))
    def speaks(self, code): return code in ("en", "de")
    def sound(self, text): return (np.sin(np.arange(4000) / 5) * 9000).astype(np.int16), 22050


speech.names = lambda: Windows.names            # and what Windows would list


def grok_first_start():
    """The installer was open before he added the variable. Its next child still has the old environment."""
    from unittest.mock import Mock, patch
    address, key, fake = "https://api.grok.com/v1", "XAI_API_KEY", "pretend-first-start"
    child, server = {}, Mock()
    response = server.getresponse.return_value
    response.status, response.length, response.will_close = 200, 0, True
    response.read.return_value = b"pretend audio"
    with patch.object(nearby, "os", types.SimpleNamespace(environ=child)), patch.object(parts, "looked_up", return_value=fake) as lookup, \
            patch.object(nearby.Line, "open", return_value=server) as opened, patch.object(nearby, "grok_samples", return_value=True):
        voice = nearby.Says(dict(address=address, key=key))
        check("first start sees the new Windows key", not nearby.problem(address, key) and voice.ask("Hello"))
        method, path, body, headers = server.request.call_args.args
        check("only the Grok reply header gets the key", method == "POST" and path == "/v1/tts" and
              json.loads(body) == dict(text="Hello", voice_id="eve", language="auto") and
              headers.get("Authorization") == "Bearer " + fake and not child and all(c.args == (key,) for c in lookup.call_args_list))
        lookup.reset_mock()
        child[key] = "explicit-process-value"
        voice.ask("Next")
        check("an explicit process key still wins", server.request.call_args.args[-1]["Authorization"] == "Bearer " + child.pop(key) and not lookup.called)
        for copied in ('"' + fake + '"', ' \u201c' + fake + '\u201d\r\n'):
            with patch.dict(child, {key: copied}):
                check("Grok uses the same key as the picker", not nearby.problem(address, key) and voice.ask("Next") and
                      server.request.call_args.args[-1]["Authorization"] == "Bearer " + fake and child[key] == copied and not lookup.called)
        with patch.dict(child, {key: '"quoted"'}):
            nearby.Line("https://example.org/v1", key).ask("/tts", b"{}")
            check("other speech servers keep their own key format",
                  server.request.call_args.args[-1]["Authorization"] == 'Bearer "quoted"' and not lookup.called)
        with patch.dict(child, {key: " \t"}):
            check("an empty process value leaves the new Windows key available", not nearby.problem(address, key) and
                  voice.ask("Next") and server.request.call_args.args[-1]["Authorization"] == "Bearer " + fake and lookup.called)
        lookup.reset_mock()
        opened.reset_mock()
        for at, variable, path, body in ((address + ".other", key, "/tts", b"{}"), ("https://api.grok.com.example.org/v1", key, "/tts", b"{}"),
                                         (address, "OTHER_KEY", "/tts", b"{}"), (address, key, "/audio/transcriptions", b"{}"),
                                         (address, key, "/models", None)):
            why = raises(nearby.Line(at, variable).ask, path, body)[0]
            check("no borrowed key for " + at + path, variable in why and fake not in why and not opened.called and not lookup.called)
        nearby.Line(address).ask("/models")
        check("an anonymous probe stays anonymous", "Authorization" not in server.request.call_args.args[-1] and not lookup.called)
        lookup.return_value = ""
        opened.reset_mock()
        check("a missing key fails before connection", key in raises(voice.ask, "Hello")[0] and not opened.called and not child)


def grok():
    from unittest.mock import patch
    import av
    grok_first_start()
    buffer = io.BytesIO()
    with av.open(buffer, mode="w", format="mp3") as output:
        stream = output.add_stream("mp3", rate=24000)
        stream.layout = "mono"
        pulse = np.zeros((1, 2400), dtype=np.int16)
        pulse[0, 900:1100] = 3000
        frame = av.AudioFrame.from_ndarray(pulse, format="s16", layout="mono")
        frame.sample_rate = 24000
        for packet in [*stream.encode(frame), *stream.encode(None)]:
            output.mux(packet)
    engine = nearby.Says(dict(address="https://api.grok.com/v1", key="XAI_API_KEY"))
    with patch.object(engine.way, "ask", return_value=(200, buffer.getvalue())) as send:
        sound, rate = engine.ask("test")
        path, data = send.call_args.args
        check("Grok receives reply text, the selected voice and automatic language", path == "/tts" and json.loads(data) == dict(text="test", voice_id="eve", language="auto"))
        check("spoken replies decode to mono PCM", rate == 24000 and sound.dtype == np.int16 and sound.ndim == 1 and max(sound) > 150)
    check("no key, no speech request", raises(nearby.Says(dict(address="https://api.grok.com/v1")).ask, "test")[0])
    check("an error body is never speech", raises(nearby.grok_samples, b"{}")[0])


def talking():
    real, speech.Engine, nearby.AGAIN = speech.Engine, Windows, .3; T = serve(); want = dict(use="local", engine="server", address=T.at, model="kokoro", speaker="af_heart", name="Zira", speed=125); notes = []
    rate = lambda w: struct.unpack("<I", w[24:28])[0]
    try:
        one = speech.choose(notes.append, want); w = one.wav("It is $5."); sent = T.got[-1]; check("a voice on a server", isinstance(one, speech.Server) and rate(w) == 24000 and sent[0] == "/v1/audio/speech" and sent[1] == dict(model="kokoro", voice="af_heart", input="It is 5 dollars.", response_format="wav", speed=1.25), sent)
        n = len(T.got); back = speech.choose(notes.append, dict(want, use="chatgpt")); back.wav("Mat, 14."); check("back at the live voice, its address stays in the file: what is said beside that (count.py) does not go there", not isinstance(back, speech.Server) and len(T.got) == n, (back, T.got[n:]))
        speech.Server(dict(address=T.at)).wav("Hi."); check("only what he has set is sent", T.got[-1][1] == dict(model="tts-1", input="Hi.", response_format="wav"), T.got[-1]); tongue.code = "de"; one.wav("Es kostet $5."); check("in another language nothing is read the English way", "dollars" not in T.got[-1][1]["input"], T.got[-1]); tongue.code = "en"
        T.plan.update(status=500, why=dict(detail="out of memory")); w = one.wav("Hello there."); check("it fails: Windows' voice says this very sentence", rate(w) == 22050 and Windows.made[-1][0] == "Zira" and one.spare.speed == 125 and len(notes) == 1 and "out of memory" in notes[0], notes)
        n = len(Windows.made); start = P(); [one.wav("Hello.") for _ in range(20)]; check("and the next ones, without waiting", P() - start < .5 and len(Windows.made) == n); check("then only Windows' languages count", one.speaks("de") and not one.speaks("fr"))
        T.plan.clear(); check("it is back, and talks again", until(lambda: not one.watch.why, 5) and rate(one.wav("Hello.")) == 24000 and one.speaks("fr")); one.close(); n = len(T.got); time.sleep(.7); check("closed, it is left alone", len(T.got) == n)
        # in a call
        pushed, said = [], []; FILE.write_text('[voice]\nuse = "local"\nname = "Mark"\n', "utf-8"); parts.NOW = None
        v = speech.make(lambda k, d: said.append((k, d)), lambda **m: pushed.append(m), want); v.start(""); v.say("This is the first sentence. And here is a second sentence."); check("a call talks with it", until(lambda: len([p for p in pushed if "wav" in p]) == 2) and "And here is a second sentence." in T.got[-1][1]["input"], (pushed[:1], T.got[-2:]))
        T.plan.update(status=500); pushed.clear(); v.say("Now it fails."); check("and goes on when the server does not", until(lambda: any("wav" in p for p in pushed)) and until(lambda: any(k == "served" and "does not work" in d[0] and d[1] == speech.nearby.name(T.at) for k, d in said)), said); v.close(); T.plan.clear()
        n = len(Windows.made); v = speech.make(lambda *_: None, lambda **_: None, dict(use="local", name="Zira")); check("a voice just chosen is taken, not the one from before", until(lambda: len(Windows.made) > n) and Windows.made[-1][0] == "Zira", Windows.made[n:]); v.close()
        import app; S = app.Session; one = S.__new__(S); one.mode = None; shown, logged = [], []; one.push, one.log = lambda **m: shown.append(m["text"]), lambda kind, text: logged.append(text); one.on_voice("served", ("a fails", "a")); S.served(one, "a fails", "a"); check("his ears and his voice on one server: he is told once", shown == ["a fails"] and logged == ["a fails"] * 2, (shown, logged))
        S.served(one, "b fails", "b"); S.served(one, "b works again", ""); S.served(one, "b fails", "b"); check("another one, and one that fails again: he is told", shown == ["a fails", "b fails", "b fails"] and logged[-2] == "b works again", (shown, logged)); one.fell = one.fell[0], one.fell[1] - 61; S.served(one, "b fails", "b"); check("and once more after a minute", len(shown) == 4, shown)
    finally: speech.Engine, nearby.AGAIN = real, 20; gone(T); FILE.write_text("", "utf-8"); parts.NOW = None


def offering():
    A = serve(); has = lambda **lists: (A.plan.update(lists={"/v1/" + k.replace("_", "/"): v for k, v in lists.items()}), nearby.offers(A.at))[1]; ids = lambda *x: dict(object="list", data=[dict(id=i) for i in x])
    check("one that lists nothing is there all the same", nearby.offers(A.at) == dict(hears=[], says=[], voices=[], ears=None, voice=None), nearby.offers(A.at))
    r = has(models=ids("Systran/faster-whisper-small", "speaches-ai/Kokoro-82M-v1.0-ONNX", "llama-3-8b")); check("a server for everything: each where it belongs", (r["hears"], r["says"]) == (["Systran/faster-whisper-small"], ["speaches-ai/Kokoro-82M-v1.0-ONNX"]), r)
    r = has(models=ids("my-model")); check("a name that says nothing is offered for both", (r["hears"], r["says"]) == (["my-model"], ["my-model"]), r); r = has(models=ids("whisper-1", "other")); check("what hears is not offered as a voice", r["says"] == ["other"], r)
    for name, voices in (("names", dict(voices=["a", "b"])), ("a bare list", ["a", "b"]), ("rows with a name", dict(voices=[dict(name="a", language="en"), dict(name="b")])), ("rows with an id", dict(data=[dict(voice_id="a", name="Anna"), dict(id="b")]))): r = has(audio_voices=voices, models=ids("tts-1")); check(f"voices as {name}", r["voices"] == ["a", "b"], r)
    r = has(models=dict(data=[dict(id="qwen-tts", speech=dict(voices=[dict(name="aiden"), dict(name="ryan")]))])); check("voices that stand with the model", r["voices"] == ["aiden", "ryan"], r)
    for name, odd in (("null", None), ("a text", "x"), ("a number", 5), ("rows of rubbish", dict(data=[None, 5, [], {}, dict(id=5), dict(id=""), dict(id="ok"), dict(id="ok"), dict(id="x" * 999)])), ("no JSON", b"<html>"), ("a dict for a list", dict(data={}))): r = raises(has, models=odd, audio_voices=odd); check(f"a list that is {name} does no harm", r[0] == "" and r[1]["hears"] in ([], ["ok"]), r)
    gone(A); check("nobody there is None", nearby.offers(A.at) is None and nearby.offers("http://127.0.0.1:99999/v1") is None)
    s = socket.create_server(("127.0.0.1", 0)); threading.Thread(target=lambda: [(c := s.accept()[0]).sendall(b"SSH-2.0-x\r\n") or c.close() for _ in range(3)], daemon=True).start(); check("something that is no web server is None", nearby.offers(f"http://127.0.0.1:{s.getsockname()[1]}/v1") is None)


def keys():
    import doctor
    A = serve(); key, secret = "TEST_SPEECH_KEY", "only-a-pretend-password"; want = dict(address=A.at, key=key)
    hear, say = nearby.Hears(want), nearby.Says(want)
    try:
        os.environ[key] = secret
        hear.ask(SOUND); say.ask("Hello")
        check("the key goes to both speech services, only in a header", A.keys == ["Bearer " + secret] * 2 and secret not in str(A.got))
        A.plan.update(status=401, why=dict(detail="bad key " + secret)); n = len(A.got); r = raises(hear.ask, SOUND, "en")[0]
        check("a refused key: no second try, and no key in the message", len(A.got) == n + 1 and "key" in r and secret not in r)
        A.plan.update(status=500); r = raises(say.ask, "Hello")[0]; check("another mistake cannot give away the key either", r and secret not in r)
        A.plan.update(status=200); r = raises(say.ask, "Hello")[0]; check("a mistake in place of the sound cannot give away the key either", r and secret not in r)
        n = len(A.got); os.environ.pop(key)
        check("no key: told which variable, and nothing sent", key in raises(hear.ask, SOUND)[0] and len(A.got) == n)
        os.environ[key] = secret + "\r\nMore: x"; check("a key with a line break stays here", key in raises(say.ask, "Hello")[0] and len(A.got) == n)
        os.environ[key] = secret
        far = dict(want, address="http://other-pc:8000/v1"); one = nearby.Says(far); one.way.open = lambda: (_ for _ in ()).throw(AssertionError("went out"))
        check("no key leaves the PC over plain http", "https://" in raises(one.ask, "Hello")[0])
        for table in ("ears", "voice"):
            r = raises(parts.read, said={table: dict(want, key="sk-" + secret)})[0]
            check(f"[{table}] refuses the key itself", "variable" in r and secret not in r)
        doctor.SHORT = True; doctor.rows.clear(); doctor.speech_keys(parts.read(said=dict(ears=dict(far, use="server"), voice=dict(want, use="local", engine="server", key="MISSING_SPEECH_KEY"))))
        check("the check says to use https and which key is missing", len(doctor.rows) == 2 and "https://" in str(doctor.rows) and "MISSING_SPEECH_KEY" in str(doctor.rows) and secret not in str(doctor.rows))
    finally:
        hear.close(); say.close(); gone(A); os.environ.pop(key, None)


def setup():
    import tomllib
    s = lambda t: parts.read(said=tomllib.loads(t)); home = '[brain]\nuse = "local"\nmodel = "q"\n'; far = '\naddress = "http://nas:9080/v1"\n'; here = '\naddress = "http://127.0.0.1:9080/v1"\n'
    for t in ('[ears]\nuse = "server"', '[ears]\nuse = "server"\naddress = "nas:9080"', '[ears]\nuse = "server"\naddress = "http://nas:99999"', '[ears]\nuse = "server"\naddress = "file:///c:/x"', '[ears]\nuse = "server"\naddress = "http://me:secret@nas/v1"', '[voice]\nengine = "server"'): r = raises(s, t); check(f"told plainly: {t[7:60]!r}", "say where the speech server" in r[0] and "secret" not in r[0], r)
    check("an address that is not in use may be anything", s('[ears]\naddress = "x"')["ears"]["use"] == "auto")
    ears_far, voice_far = home + '[voice]\nuse = "local"\n[ears]\nuse = "server"' + far, home + '[voice]\nuse = "local"\nengine = "server"' + far
    check("a server on this PC keeps everything here", parts.stays(s(ears_far.replace("nas", "127.0.0.1"))) and "leaves this PC" in parts.leaves(s(ears_far.replace("nas", "localhost"))))
    check("another PC that hears is named", not parts.stays(s(ears_far)) and "Your voice goes to your speech server, nas." in parts.leaves(s(ears_far)) and "stays on this PC. If" not in parts.leaves(s(ears_far)), parts.leaves(s(ears_far)))
    told = s(ears_far + 'names_at = "http://nas:9080/v1"\n')
    check("the names that go with his voice are mentioned only where he chose them", "Your words" in parts.leaves(told) and "Your words" not in parts.leaves(s(ears_far)))
    check("and so when he asks aloud", "nas" in privacy.leaves(s(ears_far)) and "Nothing" not in privacy.leaves(s(ears_far)), privacy.leaves(s(ears_far)))
    check("one that talks as well", not parts.stays(s(voice_far)) and "Your voice stays on this PC. What it says aloud goes to your speech server, nas, to be spoken." in parts.leaves(s(voice_far)), parts.leaves(s(voice_far)))
    check("with the live voice both hear him", "goes to OpenAI" in parts.leaves(s('[ears]\nuse = "server"' + far)) and "speech server, nas, as well" in parts.leaves(s('[ears]\nuse = "server"' + far))); check("typing only: what he dictates", "What you dictate goes to your speech server, nas" in parts.leaves(s(home + '[voice]\nuse = "none"\n[ears]\nuse = "server"' + far)))
    check("a voice that is not in use sends nothing", parts.stays(s(home + '[voice]\nuse = "none"\nengine = "server"' + far))); t = parts.told(s(voice_far + 'model = "kokoro"\n[ears]\nuse = "server"' + here)); check("what it runs on", (t["voice"], t["ears"]) == ("your speech server, on another PC: kokoro", "your speech server, on this PC"), t)
    import doctor; t = parts.about(s(voice_far + 'model = "kokoro"\n[ears]\nuse = "server"' + far)); check("the model that plans does not get the name of his other PC", "on another PC: kokoro" in t and "nas" not in t.rpartition("This copy")[2], t[-200:])
    t = [doctor.clean(x) for x in (f"voice: {parts.told(s(voice_far))['voice']}", speech.Server(dict(address="http://nas:9080/v1", speaker="anna")).title, "Your speech server nas:9080 does not work: no", "nothing at http://nas:9080/v1 writes down")]; check("nor does the report for a public issue", not any("nas" in x for x in t) and "127.0.0.1:9080" in doctor.clean("anna on the speech server 127.0.0.1:9080"), t)


class Quiet:
    """The server without its windows: keeps what it would have sent to them."""
    def __init__(self): self.out, self.session, self.stuck, self.learned, self.closed, self.data = [], None, None, 3, threading.Event(), HOME
    def push(self, **m): self.out.append(json.loads(json.dumps(m)))
    last = property(lambda self: next(m for m in reversed(self.out) if m["t"] == "choices"))


def page():
    real, speech.Engine = speech.Engine, Windows; Windows.names = ["Zira", "Mark"]; choices.SERVERS.clear(); usual, choices.SPEECH[:] = choices.SPEECH[:], []; accounts.state = lambda who: "missing"; choices.heard_by = lambda use: True; card, choices.card = choices.card, lambda: [20.5, 24]
    models = dict(data=[dict(id="whisper-1"), dict(id="parakeet"), dict(id="kokoro")]); A = serve(lists={"/v1/models": models, "/v1/audio/voices": dict(voices=["anna", "bert"])}); B = serve(text="hello from B"); a, b = "at " + A.at, "at " + B.at
    now = lambda: parts.read(); put = lambda text: (FILE.write_text(text, "utf-8"), setattr(parts, "NOW", None)); w = Quiet(); p = choices.Choices(w); ask = lambda **d: (p.asked(d), w.last)[1]; use = lambda what, id=a, **d: ask(do="use", what=what, id=id, **d); row = lambda m, what="ears", id=a: next((x for x in m["speech"][what] if x["id"] == id), {}); text = lambda: FILE.read_text("utf-8")
    try:
        nearby.REACH = .4                       # Windows takes two seconds to say that nobody is there
        put('# mine\n[voice]\nuse = "local"   # he likes this one\nname = "Mark"\n\n[ears]\ndevice = "cpu"\n'); m = ask(do="look"); check("without a server there is no row", m["speech"] == dict(ears=[], voice=[]), m["speech"]); check("what is free on the card is there", m["card"] == [20.5, 24] and (card() is None or 0 <= card()[0] <= card()[1]), (m["card"], card()))
        m = ask(do="address", what="ears", id=f" 127.0.0.1:{A.port} "); check("typed the way people do: found, with the models that hear", (row(m)["models"], row(m)["fix"], row(m)["on"], m["last"]) == (["whisper-1", "parakeet"], "", False, {}) and not m["speech"]["voice"], m["speech"]); check("looking changes nothing", "address" not in text())
        for typed, says in (("http://127.0.0.1:9", "Nothing answers"), ("file:///c:/x", "not an address"), ("http://a b", "not an address"), ("http://127.0.0.1:99999", "not an address"), ("http://@127.0.0.1", "not an address"), ("http://127.0.0.1/v1#other", "not an address"), ("http://", "not an address"), ("x" * 3000, "")): m = ask(do="address", what="ears", id=typed); check(f"typed wrong: {typed[:24]!r}", m["last"].get("wrong") and says in m["last"]["wrong"] and len(m["speech"]["ears"]) == 1 and m["doing"] is None, m["last"])
        m = ask(do="try", what="ears", id=a, model="parakeet"); check("trying: what it heard and how long it took", m["tried"]["ears " + a]["said"] == "open the calculator" and m["tried"]["ears " + a]["ms"] >= 0 and A.got[-1][1]["model"] == "parakeet" and now()["ears"]["use"] == "auto", m["tried"])
        m = use("ears", model="parakeet"); check("choosing: in force, in the file, and his notes stay", now()["ears"] == dict(device="cpu", address=A.at, model="parakeet", use="server") and parts.now()["ears"]["use"] == "server" and m["ears"] == "server" and row(m)["on"] and "# mine" in text() and "# he likes this one" in text(), text())
        use("ears", model="para\x7fkeet\n[brain]"); check("nothing odd gets into the file through a name", now()["ears"]["model"] == "parakeet[brain]"); use("ears", model="parakeet")
        A.plan["text"] = ""; before = text(); m = use("ears", model="whisper-1"); check("one that hears nothing is not taken", "wrote down nothing" in m["last"]["wrong"] and text() == before, m["last"]); A.plan.pop("text")
        A.plan.update(status=404, why=dict(error=dict(message="no model x"))); m = use("ears", model="x"); check("one it does not have is not taken", "No model x" in m["last"]["wrong"] and text() == before, m["last"]); A.plan.pop("status"); A.plan.pop("why")
        m = ask(do="use", what="ears", id="large"); check("back to this PC, and the row stays", now()["ears"]["use"] == "large" and row(m)["model"] == "parakeet" and not row(m)["on"], m["speech"]); use("ears", model="parakeet"); check("and to the server again, one click", now()["ears"]["use"] == "server")
        m = ask(do="address", what="ears", id=B.at); check("another address: another row, nothing switched", [x["id"] for x in m["speech"]["ears"]] == [a, b] and row(m, id=b)["model"] == "" and now()["ears"]["address"] == A.at and row(m)["on"], m["speech"]); m = use("ears", b, model=""); check("and it is taken, without a model's name", now()["ears"]["address"] == B.at and m["last"]["said"] == "hello from B" and B.got[-1][1]["model"] == "whisper-1", now()["ears"])
        check("a model of the old address does not come along", "model" not in now()["ears"], now()["ears"]); check("one is on, the other stays to be chosen", [(x["id"], x["on"]) for x in m["speech"]["ears"]] == [(b, True), (a, False)], m["speech"]["ears"])
        home, parts.at_home = parts.at_home, lambda m: False; r = row(w.last), p.served(now())["ears"][0]["about"]; parts.at_home = home; check("ears on another PC: he is told where his voice goes, and that its word counts as his yes", "goes to that PC" in r[1] and "also a yes" in r[1] and "yes" not in r[0]["about"], r)
        check("and the page does not say that this PC hears him then", "Hear short commands on this PC" not in (Path(__file__).resolve().parents[1] / "src/ui/panel.html").read_text("utf-8"))
        # the voice
        m = ask(do="address", what="voice", id=A.at); check("its voices", (row(m, "voice")["models"], row(m, "voice")["voices"]) == (["kokoro"], ["anna", "bert"]), m["speech"]); n = len(w.out)
        m = ask(do="try", what="voice", id=a, model="kokoro", speaker="bert"); check("hear it: that voice, and nothing is changed", any(x["t"] == "sample" and len(x["wav"]) > 1000 for x in w.out[n:]) and A.got[-1][1]["voice"] == "bert" and A.got[-1][1]["input"] == choices.SOUNDS and "engine" not in now()["voice"] and "wav" not in m["tried"]["voice " + a], (m["tried"], now()["voice"]))
        n = len(w.out); m = use("voice", model="kokoro", speaker="bert"); check("choosing: everything else stays as with this PC's voice", now()["voice"] == dict(use="local", name="Mark", address=A.at, model="kokoro", speaker="bert", engine="server") and (m["voice"], m["engine"], row(m, "voice")["on"]) == ("local", "server", True) and not any(x["t"] == "sample" for x in w.out[n:]), now()["voice"])
        m = ask(do="use", what="voice", id="local", name="Zira"); check("back to Windows' voice, the server's is kept", now()["voice"] == dict(use="local", name="Zira", address=A.at, model="kokoro", speaker="bert") and row(m, "voice")["speaker"] == "bert" and not row(m, "voice")["on"], now()["voice"]); use("voice", model="kokoro", speaker=""); check("no voice chosen: then the server decides", "speaker" not in now()["voice"] and "voice" not in A.got[-1][1], now()["voice"])
        put(text().replace('engine = "server"', 'engine = "windows"')); use("voice", model="kokoro"); ask(do="use", what="voice", id="local", name="Zira"); check("what talked on this PC before talks there again", now()["voice"]["engine"] == "windows", now()["voice"]); p.engine = None; use("voice", model="kokoro", speaker="bert")
        m = ask(do="use", what="voice", id="none"); check("typing only: no server is on", not row(m, "voice")["on"] and now()["voice"]["engine"] == "server", now()["voice"]); use("voice", model="kokoro", speaker="bert")
        A.plan["sound"] = b"ID3 this is an mp3"; before = text(); m = use("voice", model="kokoro", speaker="anna"); check("one that sends no WAV is not taken", "something else than a WAV" in m["last"]["wrong"] and text() == before, m["last"]); A.plan["sound"] = wav(np.zeros(9000)); m = use("voice", model="kokoro"); check("nor one that sends silence", "silence" in m["last"]["wrong"], m["last"]); A.plan.pop("sound")
        put('[voice]\nuse = "chatgpt"\n[ears]\nuse = "off"\n'); use("voice", model="kokoro"); check("it needs ears, so they are switched on", (now()["voice"]["use"], now()["ears"]["use"]) == ("local", "auto"), now()["ears"])
        # what is found by itself
        choices.SPEECH[:] = [A.at, B.at, "http://127.0.0.1:9/v1"]; put('[voice]\nuse = "local"\n'); p = choices.Choices(w); m = ask(do="look"); check("found on this PC, without typing anything", [x["id"] for x in m["speech"]["ears"]] == [a] and [x["id"] for x in m["speech"]["voice"]] == [a] and row(m)["about"] == "Stays on this PC", m["speech"]); check("one that does not say what it is, is not offered", not row(m, id=b))
        m = use("ears", model="whisper-1"); check("and taken with one click", now()["ears"]["address"] == A.at and row(m)["on"] and len(m["speech"]["ears"]) == 1, m["speech"]["ears"]); put(f'[voice]\nuse = "local"\n[ears]\nuse = "server"\naddress = "http://localhost:{A.port}/v1"\n'); m = ask(do="look"); check("written another way it is still the same one", [x["id"] for x in m["speech"]["ears"]] == [f"at http://localhost:{A.port}/v1"], m["speech"]["ears"])
        chat, keep = dict(data=[dict(id="llama-3-8b"), dict(id="qwen")]), A.plan["lists"]; A.plan["lists"] = {"/v1/models": chat}; put(""); m = ask(do="look"); check("a server with nothing but chat models is none of these", m["speech"] == dict(ears=[], voice=[]), m["speech"])
        kobold = lambda **has: A.plan.update(lists={"/v1/models": dict(data=[dict(id="koboldcpp/glimmer", owned_by="koboldcpp")]), "/v1/audio/voices": dict(voices=["kobo", "cheery"]), "/api/extra/version": dict(result="KoboldCpp", **has)}); kobold(tts=True, transcribe=False); m = ask(do="look")
        check("KoboldCpp with a voice: offered as a voice, by its voices, and no model to choose", not m["speech"]["ears"] and (row(m, "voice")["voices"], row(m, "voice")["models"], row(m, "voice")["one"]) == (["kobo", "cheery"], [], True), m["speech"]); m = ask(do="address", what="ears", id=A.at); check("typed for the ears, it says what is missing", row(m)["fix"] == "It runs without a model that hears", m["speech"]["ears"])
        kobold(tts=False, transcribe=True); m = ask(do="look"); check("and the other way round", row(m)["fix"] == "" and row(m)["one"] and not m["speech"]["voice"], m["speech"]); m = use("ears"); check("it can be taken", (now()["ears"]["use"], now()["ears"]["address"], "model" in now()["ears"]) == ("server", A.at, False), now()["ears"]); A.plan["lists"] = keep; choices.SPEECH.clear(); put("")
        # at a bad moment
        A.plan["slow"] = 5; before = text(); t = threading.Thread(target=use, args=("ears",), kwargs=dict(model="parakeet")); t.start(); time.sleep(.5); doing = w.last["doing"]; busy = ask(do="use", what="brain", id="claude"); start = P(); ask(do="stop"); t.join(5); check("stopped in the middle: nothing changed, and at once", doing["id"] == a and "One moment" in busy.get("note", "") and not t.is_alive() and P() - start < 1 and "Stopped" in w.last["last"]["wrong"] and text() == before, (doing, w.last["last"], P() - start))
        keep, choices.WAITS["speech"] = choices.WAITS["speech"], 1; start = P(); m = use("ears"); check("one that hangs is given up", "too long" in m["last"]["wrong"] and P() - start < 3 and m["doing"] is None, (m["last"], P() - start)); choices.WAITS["speech"] = keep; A.plan.pop("slow")
        w.session = types.SimpleNamespace(state="live", host=types.SimpleNamespace(failed={}), log=lambda *_, **__: None); m = ask(do="try", what="ears", id=a, model="parakeet"); check("in a call it can be tried", m["tried"]["ears " + a].get("said") == "open the calculator", m["tried"])
        seen = []; t = threading.Thread(target=lambda: (use("ears", model="parakeet"), seen.append(1))); t.start(); time.sleep(.5); check("but it changes when the call ends", w.last["note"] == "Changes when this call ends" and now()["ears"]["use"] == "auto" and not seen); w.session = None; t.join(8); check("then it does", now()["ears"]["use"] == "server", now()["ears"])
        nearby.REACH = 3; gone(A); m = ask(do="look"); check("the server is off: the row says so", row(m)["fix"] == "Not running" and row(m)["models"] == [] and row(m)["on"] and m["ears"] == "server", m["speech"]); before = text(); m = use("ears", model="parakeet"); check("and choosing it says why not", "othing is running" in m["last"]["wrong"] and text() == before, m["last"])
        q = choices.Choices(Quiet()); q.asked(dict(do="look")); check("after a restart it is all still there", row(q.server.last)["model"] == "parakeet" and row(q.server.last)["on"], q.server.last["speech"])
        had = FILE.read_text("utf-8"); put('[voice]\nuse = "local"\n[ears]\nuse = "small"\naddress = "x"\n'); q = choices.Choices(Quiet()); q.asked(dict(do="look")); check("an address that is not in use may be half written, and the settings open all the same", q.server.last["t"] == "choices" and not any("//x" in x["id"] or x["id"] == "at x" for x in q.server.last["speech"]["ears"]), q.server.last["speech"])
        import app; far = Quiet(); has, ears.many = ears.many, lambda *a: None; hears = lambda ears_: (put(f'[voice]\nuse = "local"\n[ears]\n{ears_}\n'), app.Server.other_ears(far))[1]; check("a speech server hears other languages, whatever this PC can", (got := [hears(f'use = "server"\naddress = "{A.at}"'), hears('use = "small"')]) == [None, False], (got, parts.shown())); ears.many = has; put(had)
        for d in (dict(do="use", what="ears", id="nonsense"), dict(do="use", what="ears", id="at "), dict(do="use", what="ears", id="at file:///c:/x"), dict(do="use", what="voice", id="server"), dict(do="try", what="ears", id=a, model=["x"], speaker={}), dict(do="address", what="ears"), dict(do="address", what="voice", id=None), dict(do="use", what="voice", id=a, model="m" * 9999)): m = ask(**d); check(f"rubbish from the page does no harm: {str(d)[:60]}", m["doing"] is None and text() == before and parts.read(), (m.get("last"), text()))
    finally: speech.Engine, choices.SPEECH[:], choices.card, nearby.REACH = real, usual, card, 3; gone(B)


def window():
    """The real page in front of the real choices. Pictures of it go to the folder in TERPPILOT_PICTURES, if there is one."""
    from playwright.sync_api import sync_playwright
    real, speech.Engine = speech.Engine, Windows; Windows.names = ["Microsoft Zira - English", "Microsoft Mark - English"]; choices.SERVERS.clear(); usual, choices.SPEECH[:] = choices.SPEECH[:], []; accounts.state = lambda who: "in"; choices.heard_by = lambda use: use != "tiny"; choices.card, card = lambda: [20.5, 24], choices.card
    nasty = '<img src=x onerror="document.title=1">whisper'; long = "Systran/faster-whisper-" + "very-long-" * 17
    A = serve(lists={"/v1/models": dict(data=[dict(id=n) for n in ("whisper-1", "parakeet", nasty, long, "kokoro", "tts-1")]), "/v1/audio/voices": dict(voices=["anna", "bert"])}); B = serve(text="hello from B"); a, b = "at " + A.at, "at " + B.at
    FILE.write_text('[brain]\nuse = "claude"\n[voice]\nuse = "local"\nname = "Mark"\n', "utf-8"); parts.NOW = None; w = Quiet(); p = choices.Choices(w); sent, came = [], [0]; pictures = os.environ.get("TERPPILOT_PICTURES")
    with sync_playwright() as play:
        chrome = play.chromium.launch(channel="chrome", headless=True); g = chrome.new_page(viewport=dict(width=1000, height=900)); wrong = []
        g.on("pageerror", lambda e: wrong.append(str(e))); g.on("console", lambda m: m.type == "error" and wrong.append(m.text))
        def heard(t):
            m = json.loads(t); sent.append(m)
            if m["t"] == "choose": threading.Thread(target=p.asked, args=(m,), daemon=True).start()
        g.expose_function("heard", heard); g.goto((Path(__file__).resolve().parents[1] / "src" / "ui" / "panel.html").as_uri() + "?preview#settings"); g.evaluate("ws={readyState:1,send:t=>heard(t)};window.played=0;HTMLMediaElement.prototype.play=function(){played++;return Promise.resolve()};0")
        def pump(ok=lambda: True, wait=10):
            """Hands the page what the program sends, until that is so."""
            end = time.time() + wait
            while True:
                while came[0] < len(w.out): m = w.out[came[0]]; came[0] += 1; g.evaluate("m=>on(m)", m)
                if ok(): return True
                if time.time() > end: return False
                g.wait_for_timeout(20)
        k = lambda x: g.locator('[data-k="' + x.replace('"', '\\"') + '"]'); row = lambda x: k(x).locator("xpath=.."); idle = lambda: w.last["doing"] is None; shows = lambda x, t: pump(lambda: k(x).count() == 1 and t in row(x).inner_text(), 6)
        def after(do, ok=lambda: True): n = len(w.out); do(); return pump(lambda: len(w.out) > n and idle() and came[0] == len(w.out) and ok())
        def picture(name): pictures and g.screenshot(path=str(Path(pictures) / f"{name}.png"), full_page=True)
        def tidy(where):
            out = g.evaluate("""()=>{const c=[...document.querySelectorAll('[data-k^="open "],.picks button,.picks select,.picks input')],ks=c.map(e=>e.dataset.k).filter(Boolean);return {wide:document.documentElement.scrollWidth-innerWidth,out:c.filter(e=>{const r=e.getBoundingClientRect();return r.width&&(r.right>innerWidth+1||r.left<0)}).map(e=>e.dataset.k||e.textContent),
              twice:ks.filter((k,i)=>ks.indexOf(k)!==i),mute:c.filter(e=>!(e.getAttribute('aria-label')||e.textContent.trim())).map(e=>e.outerHTML.slice(0,120)),squeezed:[...document.querySelectorAll('.picks .use')].filter(e=>e.offsetWidth<150).map(e=>e.dataset.k)}}"""); check(f"{where}: nothing sticks out, every control has a name and a key of its own", out["wide"] <= 0 and not (out["out"] or out["twice"] or out["mute"] or out["squeezed"]), out)
        now = lambda: parts.read(); p.asked(dict(do="look")); pump()
        k("open ears").click(); pump(); check("ears: the usual ones, and a box for an address", k("ears auto").count() == 1 and k("address ears").count() == 1 and k("ears at").count() == 0 and "20.5 of 24 GB" in g.locator(".picks").inner_text()); tidy("without a server"); picture("1-ears-empty")
        # typing an address
        k("address ears").fill("ftp://nas/x"); after(lambda: k("address ears").press("Enter")); check("a wrong address: it says so, and what he typed stays", "not an address" in g.locator(".picks").inner_text() and k("address ears").input_value() == "ftp://nas/x", g.locator(".picks").inner_text()[-300:])
        k("address ears").fill("127.0.0.1:9"); after(lambda: g.locator('form:has([data-k="address ears"]) button').click()); check("nobody there: it says so", "Nothing answers at http://127.0.0.1:9/v1" in g.locator(".picks").inner_text(), g.locator(".picks").inner_text()[-300:]); n = len(sent); k("address ears").fill("  "); k("address ears").press("Enter"); g.wait_for_timeout(50); check("nothing typed, nothing asked", len(sent) == n)
        k("address ears").fill(f"127.0.0.1:{A.port}"); after(lambda: k("address ears").press("Enter")); check("found: a row of its own", shows("ears " + a, "Stays on this PC") and k("ears " + a).get_attribute("aria-pressed") == "false", w.last["speech"])
        model = f"model ears {a}"; check("with its models, and none that talks", k(model).locator("option").all_inner_texts()[:3] == ["whisper-1", "parakeet", nasty] and k(model).locator("option").count() == 4, k(model).locator("option").all_inner_texts()); check("a name out of the internet is only a name", g.title() != "1" and g.locator(".picks img").count() == 0); tidy("with a very long name")
        # trying and choosing
        k(model).select_option("parakeet"); after(lambda: k("try ears " + a).click()); check("Try: what it heard, and nothing changes", shows("ears " + a, "open the calculator") and A.got[-1][1]["model"] == "parakeet" and now()["ears"]["use"] == "auto" and k("ears auto").get_attribute("aria-pressed") == "true", w.last["tried"]); picture("2-ears-tried")
        after(lambda: k("ears " + a).click()); check("a click on the row: chosen, and only that one is on", now()["ears"]["use"] == "server" and now()["ears"]["model"] == "parakeet" and g.locator('.picks .use[aria-pressed=true]').count() == 1 and k("ears " + a).get_attribute("aria-pressed") == "true", now()["ears"])
        n = len(sent); k("ears " + a).click(); g.wait_for_timeout(80); check("a click on what is on already does nothing", len(sent) == n); k(model).select_option("whisper-1"); after(lambda: k("ears " + a).click()); check("with another model it does", now()["ears"]["model"] == "whisper-1", now()["ears"])
        k(model).select_option(nasty); after(lambda: k("ears " + a).click()); check("any name gets there and back as it is", now()["ears"]["model"] == nasty and A.got[-1][1]["model"] == nasty and k(model).input_value() == nasty, now()["ears"])
        # one that does not list anything
        k("address ears").fill(B.at); after(lambda: k("address ears").press("Enter")); other = f"model ears {b}"; check("one that lists nothing: a box for the name", shows("ears " + b, "Stays") and k(other).evaluate("e=>e.tagName") == "INPUT", w.last["speech"])
        k(other).click(); k(other).type("my-mod"); p.show(); pump(); k(other).type("el"); check("what he types stays while the page is drawn again, and so does the cursor", k(other).input_value() == "my-model" and g.evaluate("document.activeElement.dataset.k") == other, (k(other).input_value(), g.evaluate("document.activeElement.dataset.k")))
        after(lambda: k(other).press("Enter")); check("Enter takes it", now()["ears"]["model"] == "my-model" and B.got[-1][1]["model"] == "my-model" and k("ears " + b).get_attribute("aria-pressed") == "true" and k("ears " + a).get_attribute("aria-pressed") == "false", now()["ears"]); check("two servers, one row each", g.locator('[data-k^="ears at "]').count() == 2); picture("3-ears-two"); tidy("with two servers")
        # stopping
        A.plan["slow"] = 6; k("try ears " + a).click(); check("while it tries: Stop", pump(lambda: k("try ears " + a).inner_text() == "Stop", 4), k("try ears " + a).inner_text()); n = len(sent); k("ears large").click(); k("try ears " + b).click(); g.wait_for_timeout(80); check("and nothing else can be started", len(sent) == n, sent[n:]); start = P(); after(lambda: k("try ears " + a).click()); check("it stops at once, and says so", P() - start < 2 and "Stopped" in row("ears " + a).inner_text() and now()["ears"]["address"] == B.at, (P() - start, row("ears " + a).inner_text())); A.plan.pop("slow")
        A.plan.update(status=500, why=dict(error=dict(message="CUDA out of memory"))); after(lambda: k("ears " + a).click()); check("an error is said in the row, and what was on stays on", "CUDA out of memory" in row("ears " + a).inner_text() and k("ears " + b).get_attribute("aria-pressed") == "true", row("ears " + a).inner_text()); A.plan.pop("status"); A.plan.pop("why"); picture("4-ears-error")
        gone(B); after(lambda: k("again ears").click(), lambda: "Not running" in row("ears " + b).inner_text()); check("switched off: it says so, cannot be chosen, and stays the one that is set", "Not running" in row("ears " + b).inner_text() and k("ears " + b).get_attribute("aria-disabled") == "true" and k("try ears " + b).count() == 0 and k("ears " + b).get_attribute("aria-pressed") == "true", row("ears " + b).inner_text())
        after(lambda: k("ears large").click()); check("back to this PC", now()["ears"]["use"] == "large"); k("open ears").click()
        # the voice
        k("open voice").click(); pump(); check("voice: no server was found for it", g.locator('[data-k^="voice at "]').count() == 0 and k("voice name").input_value() == "Mark", (k("voice name").input_value(), k("voice name").inner_text(), w.last["name"], w.last["voices"])); k("address voice").fill(A.at); after(lambda: k("address voice").press("Enter")); at = f"voice {a}"
        check("its models and voices", k("model " + at).locator("option").all_inner_texts() == ["kokoro", "tts-1"] and k("speaker " + at).locator("option").all_inner_texts() == ["anna", "bert"], w.last["speech"]); k("speaker " + at).select_option("bert"); after(lambda: k("try voice " + a).click()); check("Hear it: that voice is played, and nothing changes", g.evaluate("played") == 1 and A.got[-1][1]["voice"] == "bert" and now()["voice"].get("engine") != "server", (g.evaluate("played"), len([m for m in w.out if m["t"] == "sample"]), now()["voice"])); picture("5-voice")
        after(lambda: k("voice " + a).click()); check("chosen: one is on, without a sound", (now()["voice"]["engine"], now()["voice"]["speaker"], now()["voice"]["model"]) == ("server", "bert", "kokoro") and g.locator('.picks .use[aria-pressed=true]').count() == 1 and k("voice " + a).get_attribute("aria-pressed") == "true" and g.evaluate("played") == 1, now()["voice"]); picture("6-voice-on"); tidy("the voice")
        n = len(sent); k("voice name").select_option("Zira"); g.wait_for_timeout(80); check("another Windows voice in the list does not take the server's place by itself", len(sent) == n and now()["voice"]["engine"] == "server"); after(lambda: k("voice local").click()); check("a click on this PC does", now()["voice"]["name"] == "Zira" and now()["voice"].get("engine", "auto") != "server" and k("voice local").get_attribute("aria-pressed") == "true", now()["voice"])
        after(lambda: k("voice name").select_option("Mark")); check("and now the list changes it at once", now()["voice"]["name"] == "Mark", now()["voice"])
        # with the keyboard, and on small windows
        k("voice " + a).focus(); after(lambda: g.keyboard.press("Enter")); check("with the keyboard", now()["voice"].get("engine") == "server" and g.evaluate("document.activeElement.dataset.k") == "voice " + a, g.evaluate("document.activeElement.dataset.k"))
        A.plan["lists"] = {"/v1/models": dict(data=[dict(id="inactive", owned_by="koboldcpp")]), "/v1/audio/voices": dict(voices=["kobo", "cheery"]), "/api/extra/version": dict(result="KoboldCpp", tts=True, transcribe=False)}; choices.SPEECH[:] = [A.at]; FILE.write_text('[voice]\nuse = "local"\n', "utf-8"); parts.NOW = None; p.at = dict(ears=[], voice=[]); after(lambda: k("again voice").click(), lambda: k("speaker " + at).count() and "kobo" in k("speaker " + at).inner_text()); check("KoboldCpp, found by itself: its voices, and no model to choose", k("voice " + a).count() == 1 and k("model " + at).count() == 0 and k("speaker " + at).locator("option").all_inner_texts() == ["kobo", "cheery"], w.last["speech"]); after(lambda: k("voice " + a).click()); check("chosen as well", now()["voice"].get("speaker") == "kobo" and "model" not in now()["voice"], now()["voice"]); picture("7-koboldcpp")
        k("open ears").click(); k("open brain").click(); pump(); check("the free memory stands where a model at home is chosen", g.locator(".picks").all_inner_texts()[0].count("20.5 of 24 GB") == 1); k("address ears").fill(A.at); after(lambda: k("address ears").press("Enter")); check("no ears there: said, and not to be chosen", "It runs without a model that hears" in row("ears " + a).inner_text() and k("ears " + a).get_attribute("aria-disabled") == "true", row("ears " + a).inner_text())
        # Try only asks; the row says so, and has a button for the rest
        held, choices.trial = choices.trial, lambda role, m, halt: dict(said="Because blue light is scattered more.", ms=1700); r = "brain chatgpt"; take = k("take " + r)
        asked = []; trial = choices.trial; choices.trial = lambda role, m, halt: (asked.append(m.get("model")), trial(role, m, halt))[1]
        check("nothing was tried: nothing says that it works", take.count() == 0 and "Works" not in g.locator(".picks").all_inner_texts()[0])
        after(lambda: k("try " + r).click()); check("Try on a model: it works, that is said, and the other one is still in use", shows(r, "Works.") and "1.7 s" in row(r).inner_text() and now()["brain"]["use"] == "claude" and k(r).get_attribute("aria-pressed") == "false" and take.inner_text() == "Use it", row(r).inner_text()); tidy("after a try"); picture("9-tried")
        after(lambda: take.click()); check("and one press takes it", now()["brain"]["use"] == "chatgpt" and k(r).get_attribute("aria-pressed") == "true" and take.count() == 0, now()["brain"]); picture("9-taken")
        # a server with two models: what one of them did says nothing about the other
        A.plan["lists"] = {"/v1/models": dict(data=[dict(id="small"), dict(id="large")])}; k("address brain").fill(A.at); after(lambda: k("address brain").press("Enter")); r = next("brain " + x["id"] for x in w.last["brains"] if x.get("models") == ["small", "large"]); m, take = k("model " + r), k("take " + r)
        after(lambda: k("try " + r).click()); check("Try on one model of a server: it works", "Works." in row(r).inner_text() and take.count() == 1, row(r).inner_text())
        m.select_option("large"); check("another one is picked: it stays picked, and nothing says that it works", m.input_value() == "large" and "Works" not in row(r).inner_text() and take.count() == 0, row(r).inner_text()); m.select_option("small"); check("  and back: it is true again", "Works." in row(r).inner_text() and take.count() == 1, row(r).inner_text())
        after(lambda: take.click()); check("it is taken", now()["brain"].get("model") == "small" and take.count() == 0, now()["brain"]); m.select_option("large"); after(lambda: k("try " + r).click()); check("the other one of the server in use: tried, and not taken yet", "Works." in row(r).inner_text() and take.count() == 1 and now()["brain"].get("model") == "small" and asked[-3:] == ["small", "small", "large"], (asked, row(r).inner_text())); after(lambda: take.click()); check("  and now it is", now()["brain"].get("model") == "large" and take.count() == 0, now()["brain"])
        A.plan["lists"] = {"/v1/models": dict(data=[dict(id="small"), dict(id="tiny")])}; p.asked(dict(do="look")); pump(lambda: "tiny" in m.inner_text()); check("it has left the list of the server: the page still shows the one that would be asked", m.input_value() == "large", (m.input_value(), m.inner_text())); m.select_option("tiny"); after(lambda: row(r).locator("button.use").click()); check("  and a click on the row takes the one that is picked", now()["brain"].get("model") == "tiny", now()["brain"])
        held_key, os.environ["OPENROUTER_API_KEY"] = os.environ.get("OPENROUTER_API_KEY"), "nothing"; p.asked(dict(do="look")); r, e = "brain key OPENROUTER_API_KEY", k("model brain key OPENROUTER_API_KEY"); pump(lambda: e.count() == 1)
        e.evaluate("(e,v)=>{e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}", "some/model"); after(lambda: k("try " + r).click()); check("the name of a model that he types is the one that is asked", asked[-1] == "some/model" and "Works." in row(r).inner_text(), (asked[-1], row(r).inner_text()))
        e.evaluate("(e,v)=>{e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}", "some/other"); check("  and as soon as he types another, nothing says that it works", "Works" not in row(r).inner_text(), row(r).inner_text()); os.environ.pop("OPENROUTER_API_KEY"); held_key is None or os.environ.update(OPENROUTER_API_KEY=held_key)
        def fails(*_): raise RuntimeError("no room on the card")
        choices.trial = fails; after(lambda: k("try brain claude").click()); check("one that fails says why, and cannot be taken", "no room on the card" in row("brain claude").inner_text() and k("take brain claude").count() == 0 and "Works" not in row("brain claude").inner_text(), row("brain claude").inner_text()); choices.trial = held
        for width in (1400, 860, 720): g.set_viewport_size(dict(width=width, height=900)); g.wait_for_timeout(120); tidy(f"{width} wide"); picture(f"8-{width}")
        check("the page never made a mistake", not wrong, wrong); chrome.close()
    speech.Engine, choices.SPEECH[:], choices.card = real, usual, card; gone(A)


if __name__ == "__main__":
    for part in [globals()[n] for n in sys.argv[1:] if n in globals()] or (hearing, names, failing, always, captions_too, languages, sounds, talking, grok, offering, keys, setup, page):
        start = P()
        try: part()
        except Exception as e:
            import traceback; traceback.print_exc(); check(f"{part.__name__} went through", False, repr(e))
        print(f"  -- {part.__name__}: {P() - start:.1f} s", flush=True)
    print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(int(bad > 0))
