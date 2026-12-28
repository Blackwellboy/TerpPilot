"""His phone gives orders: the real door with real TLS on 127.0.0.1, and a made-up PC behind it. No model, no window, no microphone.

    python lab/phones_test.py
"""
from here import LAB, ROOT, SCRATCH
import asyncio, http.client, json, os, re, shutil, socket, ssl, sys, tempfile, threading, time
from pathlib import Path
from types import ModuleType
from urllib.parse import unquote
sys.path[:0] = [ROOT, LAB]
import phones
HOME = Path(tempfile.mkdtemp(prefix="phones-", dir=SCRATCH)); began = time.time()
if not (Path(ROOT) / "qr.py").is_file():
    sys.modules["qr"] = ModuleType("qr"); sys.modules["qr"].rows = lambda text: ["01", "10"]
phones.PAGE = HOME / "phone.html"; phones.PAGE.write_text("<!doctype html><title>x</title><script>let a = 1;\n</script>", "utf-8")
phones.HOLD, phones.LOOK = 2, .3
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


def until(f, most=5):
    end = time.time() + most
    while time.time() < end and not f(): time.sleep(.01)
    return f()


def free():
    with socket.socket() as x: x.bind(("127.0.0.1", 0)); return x.getsockname()[1]


def trouble(f):
    try: f(); return ""
    except phones.Trouble as e: return str(e)


class Desk:
    """Stands where the PC is. A request runs until go is set or somebody stops it."""

    def __init__(self):
        self.shut, self.ears, self.yes, self.asked, self.asks, self.stops, self.nos, self.heard = False, True, True, [], [], 0, [], []
        self.answer, self.go, self.shot, self.halt = threading.Event(), threading.Event(), (b"\xff\xd8jpeg", "Bücher & more"), threading.Event(); self.answer.set()
        self.p, self.quiet = None, False
    def let(self, name, number): self.asked.append((name, number)); self.answer.wait(10); return self.yes
    def ask(self, text, name, job=None):
        self.asks.append((text, name)); self.halt.clear()
        if not self.quiet: self.p.saw(dict(t="working", text=text))
        while not self.go.wait(.01):
            if self.halt.is_set(): return dict(status="stopped", say="Stopped.")
        return dict(status="done", say="It is done.")
    def refuses(self, text): return "Not from a phone." if "password" in text else ""
    def hears(self): return self.ears
    def words(self, pcm): self.heard.append(len(pcm)); return "turn it down"
    def stop(self, job=None): self.stops += 1; self.halt.set()
    def no(self, of): self.nos.append(of); return True
    def picture(self): return self.shot
    def locked(self): return self.shut


loop = asyncio.new_event_loop(); threading.Thread(target=loop.run_forever, daemon=True).start()
def run(x): return asyncio.run_coroutine_threadsafe(x, loop).result(15)


class Phone:
    """A browser: it keeps the cookie, and sends what a page of that address would send."""

    def __init__(self, p, source="127.0.0.1"): self.p, self.port, self.jar, self.source, self.n = p, p.port, "", source, -1

    def __call__(self, method, path, body=None, wait=8, **more):
        tls = ssl.create_default_context(cafile=str(self.p.pem)) if self.p.pem.exists() else ssl._create_unverified_context()
        tls.verify_flags = ssl.VerifyFlags.VERIFY_X509_PARTIAL_CHAIN
        c = http.client.HTTPSConnection("127.0.0.1", self.port, timeout=wait, context=tls, source_address=(self.source, 0))
        head = {"X-TerpPilot": "1", "Cookie": self.jar} | ({"Origin": f"https://127.0.0.1:{self.port}"} if method == "POST" else {}) | {k.replace("_", "-"): v for k, v in more.items()}
        head = {k: v for k, v in head.items() if v is not None}
        data = body if isinstance(body, (bytes, type(None))) else json.dumps(body)
        try:
            c.putrequest(method, path, skip_host="Host" in head)
            for k, v in head.items(): c.putheader(k, v)
            c.putheader("Content-Length", str(len(data or b""))); c.endheaders((data.encode() if isinstance(data, str) else data) or None)
            r = c.getresponse(); self.head, raw = r.headers, r.read()
        finally: c.close()
        if (x := self.head.get("Set-Cookie")): self.set = x; self.jar = x.split(";")[0]
        try: return r.status, json.loads(raw)
        except ValueError: return r.status, raw

    def state(self, since=None):
        s = self("GET", f"/state?since={self.n if since is None else since}")
        if s[0] == 200: self.n = s[1]["n"]
        return s[1] if s[0] == 200 else s

    def comes(self, test, most=5):
        """Long polls until the state is like that."""
        end = time.time() + most; s = self.state(-1)
        while not test(s) and time.time() < end: s = self.state()
        return s


def later(f):
    """In a thread of its own; gives how to get what came of it."""
    out = []; t = threading.Thread(target=lambda: out.append((f(), time.time())), daemon=True); t.start()
    return lambda: (t.join(10), out[0] if out else (None, 0))[1]


def fresh(name="a", **more):
    d, told = Desk(), []
    p = phones.Phones(HOME / name, d, lambda **m: told.append(m), port=free(), address=more.pop("address", ("127.0.0.1", "255.255.255.255")))
    d.p, p.heard = p, told
    return p, d


def join(p, name="Pixel"):
    x = Phone(p); s, r = x("POST", "/pair", dict(code=p.pair()["code"], name=name)); assert s == 200, r
    s, r = x("POST", "/paired", dict(ticket=r["ticket"])); assert r["state"] == "yes", r
    return x


def off():
    """Before he switches it on, and what is made when he does."""
    p, d = fresh(); Path(p.file.parent).mkdir()
    check("off: no port is open and nothing is written", not p.state()["on"] and socket.socket().connect_ex(("127.0.0.1", p.port)) and not any(p.file.parent.iterdir()))
    check("off: there is no code", "switched off" in trouble(p.pair))
    code = "import sys; sys.path.insert(0, sys.argv[1]); import phones; print('cryptography' in sys.modules, 'psutil' in sys.modules)"
    import subprocess; out = subprocess.run([sys.executable, "-c", code, ROOT], capture_output=True, text=True).stdout.strip()
    check("the slow parts are not loaded at the start", out == "False False", out)
    with socket.socket() as x:
        x.bind(("127.0.0.1", p.port)); x.listen()
        check("a port that is taken is said, and nothing breaks", str(p.port) in trouble(lambda: run(p.open())) and not p.state()["on"] and str(p.port) in p.state()["why"], p.state())
    check("and it opens by itself once the port is free", until(lambda: p.state()["on"]), p.state()); run(p.close())
    q, _ = fresh("public", address=("8.8.8.8", "255.255.255.0")); check("a public address is never used", "private" in trouble(lambda: run(q.open())) and not q.pem.exists()); run(q.close())
    run(p.open()); s = p.state()
    check("on: the address and the fingerprint are told", s["on"] and s["address"] == f"https://127.0.0.1:{p.port}" and re.fullmatch("([0-9A-F]{2}:){31}[0-9A-F]{2}", s["print"]) and p.heard[-1] == dict(t="phones", **s), s)
    check("the key file is for him only", os.name == "nt" or p.pem.stat().st_mode & 0o777 == 0o600, oct(p.pem.stat().st_mode))
    from cryptography import x509
    cert = x509.load_pem_x509_certificate(p.pem.read_bytes()); check("the certificate lasts 397 days or less", (cert.not_valid_after_utc - cert.not_valid_before_utc).days <= 397)
    first = p.print; run(p.close()); run(p.open()); check("the certificate stays the same", p.print == first)
    run(p.close()); phones.certificate(p.pem, "127.0.0.2"); run(p.open()); check("one for another address is made anew", p.print != first)
    run(p.close()); p.pem.write_text("nonsense"); run(p.open()); check("and so is a damaged one", p.state()["on"])
    return p, d


def door(p, d):
    """Who gets in at all."""
    x, here = Phone(p), f"127.0.0.1:{p.port}"
    s, page = x("GET", "/", X_TerpPilot=None); csp = x.head["Content-Security-Policy"]
    check("the page comes without a sign-in", s == 200 and b"<script>" in page and "text/html" in x.head["Content-Type"], (s, page))
    import base64, hashlib
    check("and only its own script may run", base64.b64encode(hashlib.sha256(b"let a = 1;\n").digest()).decode() in csp and "default-src 'none'" in csp and "frame-ancestors 'none'" in csp and "script-src 'unsafe" not in csp, csp)
    def hard(): return x.head["X-Content-Type-Options"] == "nosniff" and x.head["Referrer-Policy"] == "no-referrer" and x.head["Cache-Control"] == "no-store" and "frame-ancestors 'none'" in x.head["Content-Security-Policy"] and not any(k.lower().startswith("access-control") for k in x.head) and "aiohttp" not in x.head["Server"]
    check("the page is not kept and not framed", hard(), dict(x.head))
    r = x("GET", "/state"); check("nobody without a cookie", r[0] == 401 and r[1]["why"] and hard(), r)
    for way in (("POST", "/ask"), ("POST", "/hear"), ("POST", "/stop"), ("POST", "/no"), ("POST", "/picture"), ("POST", "/leave"), ("GET", "/anything"), ("PUT", "/ask")):
        r = x(*way, {}, Origin=f"https://{here}"); check(f"not paired: {' '.join(way)} is 401", r[0] == 401 and list(r[1]) == ["why"], r)
    code = p.pair()["code"]
    for name, more in {"wrong host": dict(Host=f"evil.example:{p.port}"), "host without the port": dict(Host="127.0.0.1"), "wrong origin": dict(Origin="https://evil.example"), "http origin": dict(Origin=f"http://{here}"), "no origin": dict(Origin=None), "missing header": dict(X_TerpPilot=None)}.items():
        r = x("POST", "/pair", dict(code=code, name="x"), **more); check(f"{name} is refused, also with the right code", r[0] == 403 and r[1]["why"], r)
    r = x("GET", "/", Host=f"evil.example:{p.port}"); check("the page too only under its own address", r[0] == 403, r)
    r = Phone(p, "127.0.0.2")("GET", "/"); check("nobody from outside the subnet", r[0] == 403 and "network" in r[1]["why"], r)
    r = x("OPTIONS", "/ask", Origin="https://evil.example", Access_Control_Request_Method="POST", X_TerpPilot=None); check("no other site is told that it may", r[0] == 403 and hard(), r)
    r = x("POST", "/pair", b"[" * 2000); check("nonsense is refused", r[0] == 400, r)
    r = x("POST", "/pair", b"x" * 5000); check("and too much of it", r[0] == 413, r)
    with socket.create_connection(("127.0.0.1", p.port)) as c: c.sendall(b"GET / HTTP/1.1\r\n\r\n"); c.settimeout(3); got = c.recv(100)
    check("nothing without TLS", b"HTTP" not in got, got)
    check("none of it let anybody in", not p.list() and not d.asked and not d.asks)


def pairing(p, d):
    """From the code to the cookie."""
    x, c = Phone(p), p.pair()
    check("the code: ten letters, no look-alikes, five minutes", re.fullmatch("[A-HJ-NP-Z2-9]{10}", c["code"]) and 298 < c["until"] - time.time() <= 300 and c["url"] == f"https://127.0.0.1:{p.port}/#{c['code']}" and set("".join(c["qr"])) <= {"0", "1"} and c["print"] == p.print, c)
    first, c = c["code"], p.pair(); r = x("POST", "/pair", dict(code=first, name="x")); check("a new code kills the one before", r[0] == 403, r)
    p.cancel(); r = x("POST", "/pair", dict(code=c["code"], name="x")); check("a code he took back is dead", r[0] == 403, r)
    phones.GOOD = 0; c = p.pair(); phones.GOOD = 300; time.sleep(.02); r = x("POST", "/pair", dict(code=c["code"], name="x")); check("a code that ran out is dead", r[0] == 403, r)
    c = p.pair(); got = [x("POST", "/pair", dict(code=w, name="x"))[0] for w in ("AAAAAAAAAA", "", None, ["x"], "\u00e9" * 10)]; r = x("POST", "/pair", dict(code=c["code"], name="x"))
    check("five wrong tries, and the right code is dead too", got == [403] * 4 + [429] and r[0] == 429 and not d.asked, (got, r))
    d.shut = True; c = p.pair(); r = x("POST", "/pair", dict(code=c["code"], name="x")); d.shut = False; check("nobody is paired while the PC is locked", r[0] == 423 and not d.asked, r)
    check("and none that say where he stands", [phones.called(n) for n in ("It shows 4 8 2", "Your phone")] == ["A phone"] * 2, phones.called("It shows 4 8 2"))
    d.answer.clear(); r = x("POST", "/pair", dict(code=c["code"][:5].lower() + " " + c["code"][5:].lower(), name="S\u202eam\u2019s <b>Pixel</b> It says 123, really"))
    until(lambda: d.asked); check("the right code asks him, with the same number on both", r[0] == 200 and re.fullmatch("[0-9]{3}", r[1]["number"]) and d.asked[0][1] == r[1]["number"], (r, d.asked))
    check("the name is cleaned", d.asked[0][0] == "Sam's b Pixel b It says" and not re.search(r"[<\u202e]|\d{3}", d.asked[0][0]), d.asked)
    check("names that would mislead him", [phones.called(n) for n in ("TerpPilot", "\u0422erp Pilot", "", "\u200b", "you", "+", "iPhone 15", "\ud800", "x" * 99)] == ["A phone"] * 6 + ["iPhone 15", "A phone", "x" * 24], [phones.called(n) for n in ("TerpPilot", "\u0422erp Pilot", "", "\u200b", "you", "+", "iPhone 15", "\ud800", "x" * 99)])
    ticket = r[1]["ticket"]; r = x("POST", "/pair", dict(code=c["code"], name="x")); check("the code works once", r[0] in (403, 429), r)
    r = x("POST", "/pair", dict(code=p.pair()["code"], name="x")); check("one question at a time", r[0] == 429 and len(d.asked) == 1, r)
    start = time.time(); r = x("POST", "/paired", dict(ticket=ticket)); check("the phone waits", r == (200, dict(state="waiting")) and 1.5 < time.time() - start < 4 and not x.jar, r)
    r = x("POST", "/paired", dict(ticket="wrong")); check("another ticket gets nothing", r[1]["state"] == "no" and not x.jar, r)
    check("waiting is not being paired", x("GET", "/state")[0] == 401 and not p.list())
    y, z = Phone(p), Phone(p); a, b = (later(lambda q=q: q("POST", "/paired", dict(ticket=ticket))) for q in (y, z)); time.sleep(.3); start = time.time(); d.answer.set(); a, b = a(), b()
    check("his yes gets there at once", max(a[1], b[1]) - start < 1, (a, b))
    check("a yes that got lost on the way can be fetched again, and the key before it is void", y.jar != z.jar and sorted((y("GET", "/state")[0], z("GET", "/state")[0])) == [200, 401] and len(p.list()) == 1, (a, b))
    r = x("POST", "/paired", dict(ticket=ticket)); check("once a key was used, the ticket gets nothing", r[1]["state"] == "no" and not x.jar and len(p.list()) == 1, r)
    y = y if y("GET", "/state")[0] == 200 else z; r = y("POST", "/paired", dict(ticket=ticket)); check("but the phone that has the key is told yes again", r[1]['state'] == "yes" and y("GET", "/state")[0] == 200 and len(p.list()) == 1, r)
    flags = {f.strip().casefold() for f in y.set.split(";")[1:]}
    check("the cookie", y.jar.startswith("__Host-phone=") and {"secure", "httponly", "samesite=strict", "path=/", "max-age=2592000"} <= flags and not any(f.startswith("domain") for f in flags), y.set)
    kept = p.file.read_text("utf-8"); check("the token is not on the disk", y.jar.split("=", 1)[1] not in kept and list(json.loads(kept)[0]) == ["id", "name", "key", "since", "seen"], kept)
    s = y.state(); check("the phone is in", s["name"] == p.list()[0]["name"] and s["pc"] and s["locked"] is False and s["job"] is None, s)
    check("he is told", [q["id"] for q in p.heard[-1]["phones"]] == [q["id"] for q in p.list()], p.heard[-1])
    d.yes = False; r = x("POST", "/pair", dict(code=p.pair()["code"], name="Thief")); r = x("POST", "/paired", dict(ticket=r[1]["ticket"])); d.yes = True
    check("his no is a no", r[1]["state"] == "no" and "no" in r[1]["why"] and not x.jar and len(p.list()) == 1, r)
    p.pair(); [x("POST", "/pair", dict(code="WRONG", name="x")) for _ in range(20)]; r = y("GET", "/state"); check("wrong tries never keep out a phone that is paired", r[0] == 200, r)
    return y


def work(p, d, x):
    """One request from the beginning to the end, with a second phone next to it."""
    y = join(p, "Tablet"); x.state(-1); y.state(-1); wait = later(lambda: x.comes(lambda s: s["job"])); time.sleep(.2); start = time.time()
    r = x("POST", "/ask", dict(text="turn it\u202e down\x07\n please ")); check("a request is taken", r[0] == 200 and r[1]["id"], r)
    s, at = wait(); check("a long poll ends when something happens", at - start < 1 and s["job"]["text"] == "turn it down\nplease" and s["job"]["state"] in ("waiting", "working"), s)
    s = x.comes(lambda s: s["job"]["state"] == "working"); check("it runs", s["job"]["state"] == "working" and d.asks == [("turn it down\nplease", x.state(-1)["name"])], (s, d.asks))
    p.saw(dict(t="step", text="Opened Sound", ok=True)); p.saw(dict(t="meter", x=1)); s = x.comes(lambda s: s["job"]["steps"]); check("its steps", s["job"]["steps"] == [dict(text="Opened Sound", ok=True)], s)
    s = y.state(-1); check("another phone sees nothing of it", s["job"] is None, s)
    r = y("POST", "/ask", dict(text="mine")); check("and has to wait", r[0] == 409 and "another" in r[1]["why"], r)
    r = x("POST", "/ask", dict(text="more")); check("one request at a time", r[0] == 409, r)
    y("POST", "/stop", {}); time.sleep(.1); check("another phone cannot stop it", d.stops == 0 and x.state(-1)["job"]["state"] == "working")
    p.saw(dict(t="hold", what="Send it", item="to Sam", of="q1", who="")); s = x.comes(lambda s: s["job"]["state"] == "asking"); check("what he is asked is shown", s["job"]["question"] == dict(of="q1", what="Send it", item="to Sam"), s)
    r = [y("POST", "/no", dict(of="q1")), x("POST", "/no", dict(of="q2")), x("POST", "/no", {}), x("POST", "/no", dict(of=None))]; check("a no from another phone or to another question does nothing", all(a == (200, dict(ok=False)) for a in r) and not d.nos, r)
    r = [x("POST", path, dict(of="q1", yes=True, ok=True)) for path in ("/yes", "/answer", "/approve", "/ok", "/settings", "/history")]; check("there is no way to say yes", all(a[0] == 404 for a in r) and not d.nos and x.state(-1)["job"]["state"] == "asking", r)
    r = x("POST", "/no", dict(of="q1", yes=True)); check("a no is a no, whatever else is sent", r == (200, dict(ok=True)) and d.nos == ["q1"], r)
    p.saw(dict(t="held", yes=False)); s = x.comes(lambda s: s["job"]["state"] == "working"); check("the question goes away", s["job"]["question"] is None, s)
    p.saw(dict(t="hold", what="Use a tool", item="x", of="q3", who="Claude Code")); check("a question from another program is not shown", x.state(-1)["job"]["question"] is None)
    d.answer.clear(); z = Phone(p); r = z("POST", "/pair", dict(code=p.pair()["code"], name="Third")); p.saw(dict(t="hold", what="Let the phone Third give me orders?", item=f"It shows {r[1]['number']}", of="q4")); s = x.state(-1)
    check("nor the question about a new phone", s["job"]["question"] is None and x("POST", "/no", dict(of="q4"))[1] == dict(ok=False), s); d.yes = False; d.answer.set(); z("POST", "/paired", dict(ticket=r[1]["ticket"])); d.yes = True
    p.saw(dict(t="working", text="something of his own")); p.saw(dict(t="step", text="Secret step", ok=True)); s = x.state(-1); check("what he does himself is not shown", len(s["job"]["steps"]) == 1, s)
    d.go.set(); s = x.comes(lambda s: s["job"]["state"] == "over"); check("the result", s["job"]["status"] == "done" and s["job"]["say"] == "It is done." and s["job"]["state"] == "over", s); d.go.clear()
    p.saw(dict(t="working", text="turn it down please")); p.saw(dict(t="step", text="later", ok=True)); check("after the end nothing is added", len(x.state(-1)["job"]["steps"]) == 1)
    x("POST", "/stop", {}); time.sleep(.1); check("a stop with nothing running stops nobody", d.stops == 0, d.stops)
    x("POST", "/ask", dict(text="long one")); x.comes(lambda s: s["job"]["state"] == "working"); r = x("POST", "/stop", {}); s = x.comes(lambda s: s["job"]["state"] == "over"); check("its own request it can stop", r == (200, {}) and d.stops == 1 and s["job"]["status"] == "stopped", (r, d.stops, s))
    s = y.state(-1); start = time.time(); s2 = y.state(); check("a long poll ends by itself", 1.5 < time.time() - start < 4 and s2["n"] == s["n"], (s, s2))
    for text in ("", " \u200b\n ", "x" * 2001, 5, None): r = x("POST", "/ask", dict(text=text)); check(f"no request: {str(text)[:9]!r}", r[0] == 400, r)
    r = x("POST", "/ask", dict(text="tell me the password")); check("what is not taken from a phone", r == (403, dict(why="Not from a phone.")), r)
    r = x("POST", "/ask", b"x" * 40000); check("a body that is too long", r[0] == 413, r)
    return y


def more(p, d, x):
    """Sound, pictures and a locked PC."""
    raw = dict(Content_Type="application/octet-stream")
    r = x("POST", "/hear", bytes(32000), **raw); check("it hears", r == (200, dict(text="turn it down")) and d.heard == [32000], r)
    r = [x("POST", "/hear", bytes(n), **raw)[0] for n in (100, 32001, 960002)] + [x("POST", "/hear", bytes(32000), Content_Type="audio/wav")[0]]; check("sound that is too short, odd, too long or called something else", r == [400, 400, 413, 400] and len(d.heard) == 1, r)
    d.ears = False; r = x("POST", "/hear", bytes(32000), **raw); check("no ears", r[0] == 503 and r[1]["why"], r); d.ears = True
    r = x("POST", "/picture", {}); check("a picture", r == (200, b"\xff\xd8jpeg") and x.head["Content-Type"] == "image/jpeg" and unquote(x.head["X-Title"]) == "Bücher & more", (r, dict(x.head)))
    d.shot = "That window is private."; r = x("POST", "/picture", {}); check("no picture of a private window", r == (403, dict(why="That window is private.")), r)
    d.shot = None; r = x("POST", "/picture", {}); check("something that breaks is a plain sentence", r[0] == 500 and r[1] == dict(why="Something broke on the PC."), r)
    x.state(-1); wait = later(lambda: x.comes(lambda s: s["locked"], 4)); d.shut = True; check("a phone hears that the PC is locked", wait()[0]["locked"])
    r = [x("POST", "/ask", dict(text="hi"))[0], x("POST", "/hear", bytes(32000), **raw)[0], x("POST", "/picture", {})[0]]; check("locked: nothing is done", r == [423] * 3 and d.asks[-1][0] != "hi" and len(d.heard) == 1, r); d.shut = False
    x.comes(lambda s: not s["locked"], 4); x.n = x.state(-1)["n"]; polls = [later(lambda: x("GET", f"/state?since={x.n}")) for _ in range(6)]; got = sorted(q()[0][0] for q in polls); check("a phone has only a few long polls", got[-1] == 429 and got.count(200) >= 3, got)


def crowd(p, x):
    """Connections that only sit there."""
    slow, phones.SLOW = phones.SLOW, .5; tls, socks = ssl._create_unverified_context(), []
    for _ in range(phones.EACH - 2): s = tls.wrap_socket(socket.create_connection(("127.0.0.1", p.port))); s.sendall(b"GET / HTTP/1.1\r\nHo"); socks.append(s)
    raw = [socket.create_connection(("127.0.0.1", p.port)) for _ in range(20)]; time.sleep(.1); check("one address has only so many connections", len(p.lines) <= phones.EACH, len(p.lines))
    [s.close() for s in raw]
    check("those that say nothing are ended", until(lambda: len(p.lines) == 0, 4), len(p.lines)); r = x("GET", "/state?since=-1"); check("and the phone gets in again", r[0] == 200, r)
    c = tls.wrap_socket(socket.create_connection(("127.0.0.1", p.port))); start = time.time()
    c.sendall(f"POST /pair HTTP/1.1\r\nHost: 127.0.0.1:{p.port}\r\nOrigin: https://127.0.0.1:{p.port}\r\nX-TerpPilot: 1\r\nContent-Length: 50\r\n\r\n{{".encode()); got = c.recv(200); c.close(); check("a body that never comes is not waited for", b" 408 " in got and time.time() - start < 3, got)
    [s.close() for s in socks]; phones.SLOW = slow; until(lambda: not p.lines, 4); most, phones.LINES = phones.LINES, 6
    mute = [socket.create_connection(("127.0.0.1", p.port), source_address=(f"127.0.0.{n}", 0)) for n in range(2, 8)]; until(lambda: len(p.lines) == 6); r = x("GET", "/state?since=-1"); check("connections that never begin do not keep a phone out", r[0] == 200 and len(p.lines) <= 6, (r[0], len(p.lines)))
    [s.close() for s in mute]; phones.LINES = most


def gone(p, d, x, y):
    """Removed, left, switched off: at once, whatever is open."""
    x("POST", "/ask", dict(text="long")); x.comes(lambda s: s["job"]["state"] == "working"); stops, x.n = d.stops, x.state(-1)["n"]
    wait = later(lambda: x("GET", f"/state?since={x.n}")); time.sleep(.3); start = time.time(); p.remove(next(q["id"] for q in p.list() if q["name"] != "Tablet")); r, at = wait()
    check("a phone he removes is out in the middle of a long poll", r[0] == 401 and at - start < .5, (r, at - start))
    check("and its request is stopped", until(lambda: d.stops == stops + 1 and p.job is None), (d.stops, stops)); check("the others stay", [q["name"] for q in p.list()] == ["Tablet"] == [q["name"] for q in json.loads(p.file.read_text())] and y("GET", "/state")[0] == 200)
    check("it does not come back", x("GET", "/state")[0] == 401 and x("POST", "/ask", dict(text="a"))[0] == 401)
    z = join(p, "Tablet"); check("two of the same name can be told apart", [q["name"] for q in p.list()] == ["Tablet", "Tablet 2"], p.list())
    r = z("POST", "/leave", {}); check("a phone can leave", r == (200, {}) and "max-age=0" in z.set.casefold() and len(p.list()) == 1, (r, z.set))
    q = phones.Phones(p.file.parent, d); check("who is paired is still known after a restart", q.list() == p.list(), q.list())
    kept = p.file.read_text("utf-8"); row = json.loads(kept)[0]
    for name, text in {"nonsense": "{", "a list of nothing": "[1]", "a key that is none": json.dumps([dict(row, key="")]), "a time that is none": json.dumps([dict(row, seen=float("nan"))]), "something else": "5"}.items():
        p.file.write_text(text, "utf-8"); check(f"a damaged file lets nobody in: {name}", phones.Phones(p.file.parent, d).list() == [])
    p.file.write_text(kept, "utf-8"); it = next(iter(p.phones.values())); it.kept -= 7200; r = y("GET", "/state"); check("a phone that is used stays longer", r[0] == 200 and "Max-Age=2592000" in (y.head.get("Set-Cookie") or ""), dict(y.head))
    it.seen -= 31 * 86400; r = y("GET", "/state"); check("one that was not there for a month does not", r[0] == 401, r); until(lambda: not p.list(), 3); check("and is forgotten", not p.list())
    a = join(p, "One"); [join(p, f"No {n}") for n in range(phones.MOST - 1)]; check("five phones and no more", "Remove one" in trouble(p.pair), p.list())
    d.quiet = True; a("POST", "/ask", dict(text="long")); until(lambda: d.asks[-1][0] == "long" and p.job); a.n = a.state(-1)["n"]; stops = d.stops
    polls = [later(lambda: a("GET", f"/state?since={a.n}")), later(lambda: a("POST", "/hear", bytes(32000), Content_Type="application/octet-stream"))]; d.words = lambda pcm: time.sleep(3) or "late"; time.sleep(.3); start = time.time(); run(p.close()); took = time.time() - start; r = [q() for q in polls]
    check("switched off: a long poll ends at once with 401", r[0][0][0] == 401 and r[0][1] - start < .5, r); check("and the one that was running", took < 3, took); check("its request is stopped", until(lambda: d.stops > stops and p.job is None), d.stops)
    check("the port is closed", socket.socket().connect_ex(("127.0.0.1", p.port)) != 0 and not p.state()["on"], p.state())
    p.forget(); check("off deletes the files", not any(p.file.parent.iterdir()) and p.list() == [] and p.heard[-1]["phones"] == [], list(p.file.parent.iterdir()))
    run(p.open()); check("switched on again nobody is paired", a("GET", "/state")[0] == 401); d.quiet = False


def late(p, d):
    """A yes that comes after he has switched it off, and an address that changes."""
    x = Phone(p); d.answer.clear(); r = x("POST", "/pair", dict(code=p.pair()["code"], name="Late")); run(p.close()); p.forget(); run(p.open()); d.answer.set(); time.sleep(.1)
    r = x("POST", "/paired", dict(ticket=r[1]["ticket"])); check("a yes that comes too late is worth nothing", r[1]["state"] == "no" and not p.list(), r)
    a = join(p, "Mover"); first = p.print; p.address = ("127.0.0.3", "255.0.0.0"); check("it moves with the address of the PC", until(lambda: p.state()["address"] == f"https://127.0.0.3:{p.port}") and p.print != first and p.heard[-1]["address"] == p.state()["address"], p.state())
    check("the old address is closed", socket.socket().connect_ex(("127.0.0.1", p.port)) != 0 and [q["name"] for q in p.list()] == ["Mover"] and a.jar)
    p.address, phones.where = None, lambda: None; check("without a home network it is closed, and says so", until(lambda: "home network" in p.state()["why"]) and not p.state()["on"], p.state())
    kind = [1]; phones.where = lambda: ("127.0.0.1", "255.0.0.0") if kind[0] else public()
    def public(): raise phones.Trouble(phones.PUBLIC)
    a = until(lambda: p.state()["on"]); kind[0] = 0; check("it closes when Windows calls the network public, and says where to change that", a and until(lambda: "Private network" in p.state()["why"]) and not p.state()["on"] and socket.socket().connect_ex(("127.0.0.1", p.port)) != 0, p.state())
    check("no code there, but the phones stay paired", "public" in trouble(p.pair) and [q["name"] for q in p.list()] == ["Mover"], p.list())
    time.sleep(2 * phones.LOOK); check("it stays closed", not p.state()["on"], p.state()); kind[0] = 1; check("and opens again by itself at home", until(lambda: p.state()["on"]) and not p.state()["why"], p.state()); run(p.close())
    kind[0] = 0; check("it does not open in a public one", "public" in trouble(lambda: run(p.open())) and not p.state()["on"], p.state()); run(p.close())


def address():
    """Which of the addresses of a PC it is."""
    import psutil
    from types import SimpleNamespace as Fake
    real, kinds = (psutil.net_if_addrs, psutil.net_if_stats, phones.category), {}
    seen = [real[2](name) for name in psutil.net_if_addrs()]; print("INFO what Windows calls the networks here:", seen); check("Windows can be asked, and an adapter that is not there has no kind", set(seen) <= {None, 0, 1, 2} and real[2]("No such adapter") is None and real[2]("") is None, seen)
    phones.category = kinds.get
    def on(up=None, **nets):
        nets = {k.replace("_", " "): v for k, v in nets.items()}
        psutil.net_if_addrs = lambda: {k: [Fake(family=socket.AF_INET, address=v, netmask="255.255.255.0")] for k, v in nets.items()}; psutil.net_if_stats = lambda: {k: Fake(isup=k != up) for k in nets}
        return (where() or [None])[0]
    got = on(vEthernet_WSL="172.20.0.1", VMware_Network_Adapter_VMnet8="192.168.88.1", Tailscale="10.1.1.1", Ethernet="192.168.1.5"); check("not a virtual one, if there is another", got == "192.168.1.5", got)
    got = on(OpenVPN_TAP_Windows6="10.8.0.6", Wifi="93.184.216.34"); check("never a tunnel, also if there is nothing else", got is None, got)
    got = on(Loopback="127.0.0.1", Wifi="169.254.3.3", Ethernet="93.184.216.34", Shared="100.64.0.2", Other="172.32.0.1"); check("never loopback, link-local or public", got is None, got)
    got = on(up="Ethernet", Ethernet="192.168.1.5", Wifi="10.0.0.7"); check("not one that is down", got == "10.0.0.7", got)
    for kind, name in (1, "private"), (2, "a domain"), (None, "unknown"):
        kinds["Wifi"] = kind; got = on(Wifi="10.0.0.7"); check(f"it opens in a network that is {name}", got == "10.0.0.7", got)
    kinds["Wifi"] = 0; got = trouble(lambda: on(Wifi="10.0.0.7")); check("not in a public one", got == phones.PUBLIC, got)
    got = on(Wifi="10.0.0.7", Ethernet="192.168.1.5", up="Wifi"); check("only the network that it would use counts", got == "192.168.1.5", got); kinds.clear()
    class Usual(socket.socket):
        def connect(self, x): pass
        def getsockname(self): return "10.0.0.7", 1
    phones.socket = Fake(**{k: getattr(socket, k) for k in ("AF_INET", "SOCK_DGRAM")}, socket=Usual)
    try:
        got = on(Ethernet="192.168.1.5", Wifi="10.0.0.7"); check("the one with the way out comes first", got == "10.0.0.7", got)
        psutil_, sys.modules["psutil"] = sys.modules["psutil"], None; got = where(); sys.modules["psutil"] = psutil_; check("and it works without psutil", got == ("10.0.0.7", "255.255.255.0"), got)
    finally: phones.socket = socket; psutil.net_if_addrs, psutil.net_if_stats, phones.category = real


where = phones.where
try: address(); p, d = off(); door(p, d); x = pairing(p, d); y = work(p, d, x); more(p, d, x); crowd(p, x); gone(p, d, x, y); late(p, d)
except Exception as e: import traceback; traceback.print_exc(); check("the test itself went through", False, e)
check("it took less than 40 seconds", time.time() - began < 40, time.time() - began)
print(f"{good}/{good + bad} in {time.time() - began:.1f} s", flush=True)
shutil.rmtree(HOME, True); os._exit(bad > 0)
