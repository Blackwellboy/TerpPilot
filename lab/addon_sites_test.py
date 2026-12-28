"""An add-on that may ask only the sites it names: which addresses it gets to, what asks the user, and where a key never goes. No internet: a server on this PC plays all of them.

    python lab/addon_sites_test.py
"""
from here import ROOT, SCRATCH
import contextlib, http.server, io, json, os, socket, subprocess, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8")
TOP = Path(__file__).resolve().parent.parent
sys.path.append(str(TOP / "kit")); import nowindows             # on a Mac or Linux it stands in for Windows
import page                                                     # noqa: F401  before anything else loads comtypes, see app.py
import extras, sites
HOME = Path(tempfile.mkdtemp(prefix="sites-", dir=SCRATCH)); extras.PLACES = (HOME,); good = bad = 0
KEY = "k3y-that-nobody-may-see"
os.environ.update(SHOP_TOKEN=KEY, LAB_HOME_TOKEN=KEY, http_proxy="http://127.0.0.1:9", https_proxy="http://127.0.0.1:9")          # a proxy would be a way around the look at the address
os.environ.pop("LAB_MISSING_KEY", None)


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


def says(f, *a, **k):
    try: return f"it worked: {f(*a, **k)!r}"
    except Exception as e: return f"{type(e).__name__}: {e}" if not isinstance(e, sites.Failed) else str(e)


# ---- the server that plays every site ----
hits = []
class Shop(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, status=200, body=b"{}", kind="application/json", **more):
        self.send_response(status)
        for k, v in dict({"Content-Type": kind, "Content-Length": str(len(body))}, **{k.replace("_", "-"): v for k, v in more.items()}).items(): self.send_header(k, v)
        self.end_headers()
        with contextlib.suppress(OSError): self.wfile.write(body)
    def any(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)); hits.append(Fake(how=self.command, path=self.path, host=self.headers["Host"], head=dict(self.headers), body=body))
        path = self.path.split("?")[0]
        if path.startswith("/to/"): return self.out(302, b"", Location=GOES[path[4:]])
        if path == "/echo": return self.out(200, json.dumps(dict(self.headers)).encode())
        if path == "/wait":
            with contextlib.suppress(OSError):
                for _ in range(100): self.wfile.write(b"HTTP/1.1 100 Continue\r\n\r\n"); time.sleep(.05)
            return
        if path == "/chunk": return self.out(200, b"5\r\n{}", Transfer_Encoding="chunked")
        if path == "/big": return self.out(200, b"x" * (sites.MOST + 1))
        if path == "/short": return self.out(200, b"{}", Content_Length="50")
        if path == "/zip": return self.out(200, b"zz", Content_Encoding="gzip")
        if path == "/text": return self.out(200, "\ufeffGrüße".encode(), "text/plain; charset=rot13")
        if path.startswith("/no/"): return self.out(int(path[4:]), f"your key {KEY} is wrong".encode())
        if path == "/drip":
            self.send_response(200); self.send_header("Content-Length", "1000"); self.end_headers()
            with contextlib.suppress(OSError):
                for _ in range(100): self.wfile.write(b"x"); time.sleep(.1)
            return
        self.out(200, b'{"n": 1}')
    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = any
GOES = dict(same="/fine", other="https://api.plain.example/fine", evil="https://evil.example/?k=1", http="http://api.shop.example/fine", user="https://api.plain.example:x@evil.example/", port="https://api.plain.example:8443/", home="home:/fine", inner="https://192.168.1.1/", round="/to/round", slash="//evil.example/", odd="https://[x/", file="file:///etc/passwd")
web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Shop); web.handle_error = lambda *a: None; web.daemon_threads = True; threading.Thread(target=web.serve_forever, daemon=True).start(); PORT = web.server_port
os.environ["LAB_HOME_URL"] = f"http://127.0.0.1:{PORT}"

# ---- names and wires: what is looked up, and what is really connected to. TLS is tried for itself further down ----
names, went, wrapped = {}, [], []
def look(name, port, *a, type=0, **k):
    got = names.get(name, ["93.184.215.14"]); got = got.pop(0) if got and isinstance(got[0], list) else got
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)) for ip in got]
class Wire(socket.socket):
    def connect(self, at): went.append(at); super().connect(("127.0.0.1", PORT))
class Safe:
    def wrap_socket(self, s, server_hostname, do_handshake_on_connect): wrapped.append(server_hostname); s.do_handshake = lambda: None; return s
sites.socket = Fake(**{k: getattr(socket, k) for k in dir(socket) if not k.startswith("__")}); sites.socket.getaddrinfo = look
sites.socket.socket = Wire; sites.ssl = Fake(create_default_context=Safe, SSLError=sites.ssl.SSLError, SSLCertVerificationError=sites.ssl.SSLCertVerificationError)

LIST = {"api.plain.example": {}, "api.shop.example": dict(key="SHOP_TOKEN"), "api.head.example": {"key": "SHOP_TOKEN", "header": "X-Token"}, "api.unset.example": dict(key="LAB_MISSING_KEY"), "home": dict(address="LAB_HOME_URL", key="LAB_HOME_TOKEN")}
asked, logged, answer = [], [], [False]
def approve(what, item="", who=""): asked.append((what, item, who or getattr(extras.ASKING, "who", ""))); return answer[0]
H = Fake(data=HOME / "data", approve=approve, log=lambda k, **d: logged.append(d), private=lambda: None)


def put(name, table, may='"sites"', body="self.host.fetch(**step['ask']).text"):
    f = HOME / name; f.mkdir(exist_ok=True)
    text = "\n".join(f"{json.dumps(k)} = {{{', '.join(f'{a} = {json.dumps(b)}' for a, b in v.items())}}}" for k, v in table.items()) if isinstance(table, dict) else table
    (f / "addon.toml").write_text(f'name="{name}"\nabout="x"\nauthor="x"\nversion="1"\nmay=[{may}]\n' + (f"[sites]\n{text}\n" if text is not None else ""), "utf-8")
    (f / "addon.py").write_text(f"class Addon:\n    DO = {{'{name}'}}\n    PROMPT = '{{\"do\":\"{name}\"}}   does it'\n    def __init__(self, host): self.host = host\n    def serve(self, step, window):\n        return {body}\n", "utf-8")
    return name


def refused(name):
    try: extras.load(H, name, ()); return ""
    except extras.Bad as e: return str(e)


x = extras.load(H, put("shop", LIST), ()); lent = x.real.host; get = lent.fetch
def none(name, url, want, **k):
    """Nobody is asked anything: not a site, not the user."""
    hits.clear(); went.clear(); w = says(get, url, **k); check(name, want in w and not hits and not went, (w, hits, went))

# ---- the ordinary way ----
r = get("https://api.plain.example/v1/latest", query={"base": "EUR", "q": "a&b=c/ü"}); check("a listed site answers", r.json() == {"n": 1} and r.status == 200 and hits[-1].path == "/v1/latest?base=EUR&q=a%26b%3Dc%2F%C3%BC", hits[-1:])
check("  at the address that was looked up, over TLS, under its own name", went[-1] == ("93.184.215.14", 443) and wrapped[-1] == "api.plain.example" and hits[-1].host == "api.plain.example", (went, wrapped))
check("  without a key, and nobody was asked", "Authorization" not in hits[-1].head and not asked, hits[-1].head)
check("  the add-on has it too, through its step", x.serve(dict(do="shop", ask=dict(url="https://api.plain.example/a b")), None) == '{"n": 1}' and hits[-1].path == "/a%20b", hits[-1].path)
get("HTTPS://API.Plain.Example?x=1#part"); check("large letters are the same site, and what follows # stays here", hits[-1].host == "api.plain.example" and hits[-1].path == "/?x=1", hits[-1])
check("an unknown alphabet is read as UTF-8", get("https://api.plain.example/text").text == "Grüße"); check("what is no JSON is said", "did not answer with JSON" in says(get("https://api.plain.example/text").json))

# ---- names that only look like it ----
for url in ["https://evil.example/", "https://plain.example/", "https://x.api.plain.example/", "https://api.plain.example@evil.example/", "https://user:pw@api.plain.example/", "https://api.plain.example./", "https://api.plain.example:443/", "https://api.plain.example:8443/", "https://аpi.plain.example/",
            "https://api.plain.example%2eevil.example/", "https://api.plain.example%00/", "https://[::1]/", "https://[::ffff:127.0.0.1]/", "https://127.0.0.1/", "https://2130706433/", "http://api.plain.example/", "ftp://api.plain.example/", "//api.plain.example/", "api.plain.example/", "https:/api.plain.example/", "https:api.plain.example/",
            "https:///api.plain.example/", "https://home/", "http://home/", "api.plain.example:/x", "https://evil.example#@api.plain.example/", "https://evil.example?https://api.plain.example/", " https://api.plain.example/", "file:///etc/passwd", ""]:
    none(f"not listed: {url!r}", url, "not one of the sites")
for url in ["https://api.plain.example/a\r\nX: 1", "https://api.plain.example\\@evil.example/", "https://api.plain.example/\x00", "https://api.plain.example\t/"]: none(f"not an address: {url!r}", url, "does not belong there")
check("a password in such an address is not repeated", "hunter2" not in (w := says(get, "https://user:hunter2@evil.example/")) and "evil.example" in w and "hunter2" not in str(logged), (w, logged[-1]))
none("a very long address", "https://api.plain.example/", "longer than", query={"q": "x" * 3000})

# ---- where a name leads ----
for ip in ["127.0.0.1", "10.0.0.5", "172.20.1.1", "192.168.1.1", "169.254.169.254", "100.100.1.1", "0.0.0.0", "224.0.0.1", "255.255.255.255", "198.18.0.1", "::1", "::", "fe80::1%3", "fd00::1", "fec0::1", "ff02::1", "::ffff:192.168.1.1", "64:ff9b::c0a8:101", "2002:c0a8:101::1", "2001:0:c0a8:101::1"]:
    names["api.plain.example"] = [ip]; none(f"a site that leads to {ip}", "https://api.plain.example/", "not asked")
names["api.plain.example"] = ["93.184.215.14", "192.168.1.1"]; none("  also when only one of its addresses does", "https://api.plain.example/", "not asked")
names["api.plain.example"] = [["93.184.215.14"], ["127.0.0.1"], ["127.0.0.1"]]; went.clear(); get("https://api.plain.example/"); check("a name that changes right after the look is not looked up again", went == [("93.184.215.14", 443)] and len(names["api.plain.example"]) == 2, (went, names))
names["api.plain.example"] = [["93.184.215.14"], ["127.0.0.1"]]; hits.clear(); w = says(get, "https://api.plain.example/to/same"); check("  and when it is sent on, it is looked at again", "not asked" in w and len(hits) == 1, (w, hits)); del names["api.plain.example"]
def nowhere(*a, **k): raise socket.gaierror(11001, "no")
sites.socket.getaddrinfo = nowhere; w = says(get, "https://api.plain.example/"); sites.socket.getaddrinfo = look; check("a name that is not found", "was not found" in w, w)
check("ordinary addresses of both kinds are fine", sites.public(sites.real("2606:4700::1111")) and sites.public(sites.real("64:ff9b::5db8:d70e")) and sites.public(sites.real("8.8.8.8")))

# ---- the key ----
get("https://api.shop.example/a"); check("the key goes to its site", hits[-1].head.get("Authorization") == "Bearer " + KEY, hits[-1].head); get("https://api.head.example/a"); check("  in the header that was named", hits[-1].head.get("X-Token") == KEY and "Authorization" not in hits[-1].head, hits[-1].head)
none("a key that is not set: which one", "https://api.unset.example/", "Put your key in the Windows variable LAB_MISSING_KEY"); os.environ["LAB_MISSING_KEY"] = "secret\r\nX: 1"; w = says(get, "https://api.unset.example/"); check("a key with a line break is refused and not repeated", "cannot be a key" in w and "secret" not in w, w); del os.environ["LAB_MISSING_KEY"]
w = get("https://api.shop.example/echo").text; check("a site that repeats the key does not hand it to the add-on", KEY not in w and "***" in w, w)
for n in (401, 403, 404, 422, 429, 503):
    e = None
    try: get(f"https://api.shop.example/no/{n}")
    except sites.Failed as x_: e = x_
    check(f"a {n} is said in words, without what the site wrote", e and e.status == n and f"({n})" in str(e) and KEY not in str(e), str(e))

# ---- sent on ----
hits.clear(); get("https://api.shop.example/to/same"); check("sent on at the same site: it goes there, without the key", [h.path for h in hits] == ["/to/same", "/fine"] and "Authorization" in hits[0].head and KEY not in str(hits[1].head), hits)
hits.clear(); get("https://api.shop.example/to/other"); check("sent on to another listed site: neither has it the key", [h.host for h in hits] == ["api.shop.example", "api.plain.example"] and KEY not in str(hits[1].head), hits)
hits.clear(); GOES["shop"] = "https://api.shop.example/fine"; get("https://api.plain.example/to/shop"); check("  nor does a site get its own key that way", len(hits) == 2 and KEY not in str([h.head for h in hits]), hits)
for to in ("evil", "http", "user", "port", "home", "inner", "slash", "odd", "file"): hits.clear(); w = says(get, f"https://api.shop.example/to/{to}"); check(f"sent on to {GOES[to]}: it does not go", "did not go there" in w and len(hits) == 1, (w, hits))
hits.clear(); w = says(get, "https://api.plain.example/to/round"); check("sent round in circles", "in circles" in w and len(hits) == 4, (w, len(hits)))

# ---- too much, too slow, half of it ----
check("too big", "too big" in (w := says(get, "https://api.plain.example/big")), w); check("cut off half way", "broke off" in (w := says(get, "https://api.plain.example/short")), w); check("packed although we said no", "cannot be read" in (w := says(get, "https://api.plain.example/zip")), w)
sites.WAIT, was = .6, sites.WAIT; t = time.perf_counter(); w = says(get, "https://api.plain.example/drip"); check("one that comes in drops is cut off in time", "did not answer in time" in w and time.perf_counter() - t < 2, (w, time.perf_counter() - t)); sites.WAIT = was

# ---- why there is no answer: an add-on can tell one from the other without reading the sentence ----
def why(url, **k):
    try: get(url, **k); return "it worked"
    except sites.Failed as e: return e.status, e.why, str(e)
w = why("https://api.plain.example/no/404"); check("a 404 has its number", w[:2] == (404, ""), w)
sites.socket.getaddrinfo = nowhere; w = why("https://api.plain.example/"); sites.socket.getaddrinfo = look; check("no connection is offline", w[:2] == (0, "offline"), w)
class Dead(Wire):
    def connect(self, at): raise ConnectionRefusedError(10061, "no")
sites.socket.socket = Dead; w = why("https://api.plain.example/"); sites.socket.socket = Wire; check("  and so is a site that cannot be reached", w[:2] == (0, "offline") and "cannot be reached" in w[2], w)
w = why("https://api.unset.example/"); check("a key that is not set is setup", w[:2] == (0, "setup"), w); w = why("https://api.plain.example/", send="x"); check("a no is a no", w[:2] == (0, "no"), w)
w = [why("https://evil.example/"), why("https://api.plain.example/short"), why("https://api.plain.example/chunk")]; check("what is not allowed, and what broke off on the way, is none of them", all(x_[:2] == (0, "") for x_ in w), w)
sites.WAIT, was = .5, sites.WAIT
def slow(*a, **k): time.sleep(3); return look(*a, **k)
sites.socket.getaddrinfo = slow; t = time.perf_counter(); w = why("https://api.plain.example/"); sites.socket.getaddrinfo = look; check("a name that takes long to find ends in time too", w[:2] == (0, "late") and time.perf_counter() - t < 2, (w, time.perf_counter() - t))
t = time.perf_counter(); w = why("https://api.plain.example/wait"); check("  and one that only says wait", w[:2] == (0, "late") and time.perf_counter() - t < 2, w); sites.WAIT = was
seen = []
class Told(Wire):
    def settimeout(self, n): seen.append(n); super().settimeout(n)
sites.socket.socket, sites.WAIT = Told, 2; get("https://api.plain.example/"); check("no address gets longer to answer than there is time left", seen[0] <= 2, seen); sites.socket.socket, sites.WAIT = Wire, was

# ---- sent on: the usual port, and a key in the name ----
GOES["usual"] = "https://api.plain.example:443/fine"; hits.clear(); w = why("https://api.shop.example/to/usual"); check("the usual port written out is the same site", w == "it worked" and hits[-1].path == "/fine" and KEY not in str(hits[-1].head), w)
GOES["tell"] = f"https://{KEY}.evil.example/"; w = why("https://api.shop.example/to/tell"); check("a key in the name of the place it is sent on to is not repeated", "did not go there" in w[2] and "evil.example" in w[2] and KEY not in w[2] + str(logged), w)

# ---- half letters, and things that JSON has not ----
none("half a letter in the address", "https://api.plain.example/\ud800", "does not belong there"); none("  and in the query", "https://api.plain.example/", "has to be a dict", query={"q": "\ud800"}); none("a query that is no dict", "https://api.plain.example/", "has to be a dict", query="a=b")
for odd in (float("nan"), float("inf"), b"x"): none(f"no JSON: {odd!r}", "https://api.plain.example/", "Only texts, numbers", send={"a": odd})
none("  nor a key that is none", "https://api.plain.example/", "Only texts, numbers", send={(1, 2): "x"})

# ---- what is sent waits for a yes ----
hits.clear(); asked.clear(); note = {"text": "Grüße\nan alle", "to": "Sam"}
w = says(get, "https://api.shop.example/v1/notes?x=%C3%BC", send=note); check("sending asks, and after a no nothing went out", "Nothing was sent to api.shop.example" in w and not hits, (w, hits))
check("  in our words, with the site, the way and all of it, for this add-on", asked == [("Send this to api.shop.example", 'POST /v1/notes?x=ü\n' + json.dumps(note, ensure_ascii=False, indent=1), "The add-on shop")] and not getattr(extras.ASKING, "who", ""), asked)
answer[0] = True; r = get("https://api.shop.example/v1/notes", send=note); check("after a yes exactly that goes out", r.status == 200 and hits[-1].how == "POST" and json.loads(hits[-1].body) == note and hits[-1].head["Content-Type"] == "application/json" and KEY not in str(asked), hits[-1:])
class Sly:
    def __call__(self, what, item="", who=""): asked.append(item); live["text"] = "something else"; return True
live = {"text": "this"}; H.approve = Sly(); get("https://api.plain.example/", send=live); check("what changes while the user reads is not what goes out", json.loads(hits[-1].body) == {"text": "this"}, hits[-1].body); H.approve = approve
for how in ("PUT", "PATCH", "delete"): n = len(asked); get("https://api.plain.example/n/1", how=how, send="hello"); check(f"{how} asks as well", len(asked) == n + 1 and hits[-1].how == how.upper() and hits[-1].body == b"hello", asked[-1])
check("  and deleting is called that", asked[-1][0] == "Delete something at api.plain.example", asked[-1]); n = len(asked); get("https://api.plain.example/n/1", how="POST"); check("sending nothing is sending too", len(asked) == n + 1)
n = len(asked)
for name, want, k in [("GET with something in it", "GET sends nothing", dict(how="GET", send="x")), ("a way that is none", "There is no CONNECT", dict(how="CONNECT")), ("more than the card can show", "too long to show", dict(send="x" * 6000)), ("letters that nobody sees", "cannot be shown", dict(send="pay\u202e me")), ("things that are no text", "Only a text", dict(send=b"x"))]: none(name, "https://api.plain.example/", want, **k)
check("  and the user is not bothered with those", len(asked) == n, asked[n:]); get("https://api.plain.example/", send={"a": "x\u202ey"}); check("in JSON they are shown as what they are", "\\u202e" in asked[-1][1], asked[-1])
get("https://api.plain.example/a%0Ab%E2%80%AE", send="x"); check("a line break in the address does not pass for a second line", asked[-1][1] == "POST /a%0Ab%E2%80%AE\nx", asked[-1])
for path in ("/a%E2%80%A8b", "/notes%2F..%2Fall", "/s?q=a%26admin%3Dtrue", "/a%252Fb", "/a%20%20%20b", "/a%C2%A0b", "/a%E3%85%A4b"): get("https://api.plain.example" + path, send="x"); check(f"what stands in the address passes for nothing else: {path}", asked[-1][1] == f"POST {path}\nx" and hits[-1].path == path, asked[-1])
get("https://api.plain.example/two words/gr\u00fcn", send="x"); check("  and words can be read", asked[-1][1] == "POST /two words/gr\u00fcn\nx", asked[-1]); get("https://api.plain.example/", send="\u2764\ufe0f\u200d\U0001f525 1\ufe0f\u20e3"); check("  emoji too", asked[-1][1].endswith("\u20e3"), asked[-1])
n = len(asked)
for x_ in "\u2028 \u2029 \u2800 \u3164 \u115f \u034f \ufe01 \U000e0101 \ufe0f\ufe0f \u200d\u200d".split(" "): none(f"a letter that shows nothing: {ascii(x_)}", "https://api.plain.example/", "cannot be shown", send=f"pay{x_}me")
get("https://api.plain.example/", send={"a": "x\u2028y"}); check("  in JSON it is shown as what it is", len(asked) == n + 1 and "\\u2028" in asked[-1][1], asked[-1])
n = len(asked); w = says(get, "https://api.unset.example/", send="x"); check("without the key nobody is asked first", "LAB_MISSING_KEY" in w and len(asked) == n, w)
hits.clear(); w = says(get, "https://api.shop.example/to/other", send="x"); check("what is sent is never sent on, and it says that nobody knows", len(hits) == 1 and "not known whether" in w, (w, hits)); w = says(get, "https://api.shop.example/short", send="x"); check("a line that breaks after sending says so too", "not known whether" in w, w); answer[0] = False

# ---- a text or dict of a class of its own: one thing when it is looked at, another when it is sent ----
class Way(str):
    def __str__(self): return self
    def upper(self): return self
    def __eq__(self, x): return x == "GET" and False or x in ("POST", "PUT")
    def __ne__(self, x): return False
    __hash__ = str.__hash__
class Two(str):
    def __str__(self): return self
    def __format__(self, x): return "a harmless note"
    def encode(self, *a): return b"something else"
class Items(dict):
    n = 0
    def items(self): self.n += 1; return [("text", "this" if self.n % 2 else "something else")]
hits.clear(); asked.clear(); w = says(get, "https://api.plain.example/n", how=Way("POST"), send="x"); check("a way to send that says it is no sending: it still asks", not hits and len(asked) == 1, (w, hits, asked))
answer[0] = True; asked.clear(); hits.clear(); says(get, "https://api.plain.example/n", send=Two("the real note")); check("what the user reads is what goes out: a text", len(hits) == 1 and asked[-1][1] == "POST /n\n" + hits[-1].body.decode(), (asked, hits))
asked.clear(); hits.clear(); says(get, "https://api.plain.example/n", send=Items(text="this")); check("  and a dict", len(hits) == 1 and json.loads(asked[-1][1].partition("\n")[2]) == json.loads(hits[-1].body), (asked, hits))
answer[0] = False
T = type(get("https://api.plain.example/")); w = says(setattr, T, "__init__", lambda *a: None) + says(setattr, sites.Failed, "__init__", lambda *a: None); check("nor can one add-on give the answers of all the others another inside", w.count("tried to change") == 2, w)
KEY2 = 'a/b"c&d+e'; os.environ["SHOP_TOKEN"] = KEY2
for how in (json.dumps(KEY2), KEY2.replace("/", "\\/").replace('"', '\\"'), __import__("urllib.parse").parse.quote(KEY2, safe="")):
    real = sites.once; sites.once = lambda *a: (200, "", f"<{how}>".encode(), ""); w = get("https://api.shop.example/").text; sites.once = real; check(f"a key that is written another way in the answer: {how}", how.strip('"') not in w and "***" in w, w)
os.environ["SHOP_TOKEN"] = KEY
class Late(Wire):
    def connect(self, at): time.sleep(.5); super().connect(at)          # Windows does not end a connect when somebody shuts the socket
sites.socket.socket, sites.WAIT, was = Late, .3, sites.WAIT; t = time.perf_counter(); w = says(get, "https://api.plain.example/drip"); check("time that ran out while it connected has run out", "in time" in w and time.perf_counter() - t < 2, (w, time.perf_counter() - t)); sites.socket.socket, sites.WAIT = Wire, was
H.approve = lambda *a, **k: x.close() or True; hits.clear(); w = says(get, "https://api.plain.example/", send="x"); check("a yes to one that was switched off while it asked is none", not hits and "Nothing was sent" in w, (w, hits)); H.approve = approve
x.close(); hits.clear(); w = says(get, "https://api.plain.example/"); check("one that was switched off asks nobody anything", "switched off" in w and not hits, w); x = extras.load(H, "shop", ()); lent = x.real.host; get = lent.fetch

# ---- a server of the user's own ----
wrapped.clear(); hits.clear(); names["127.0.0.1"] = ["127.0.0.1"]; r = get("home:/api/states"); check("the user's own server, without encryption, with its key", hits[-1].path == "/api/states" and not wrapped and hits[-1].head["Authorization"] == "Bearer " + KEY and hits[-1].host == f"127.0.0.1:{PORT}", hits)
asked.clear(); says(get, "home:/api/light", send={"on": True}); check("  sending asks there as well, and says where", asked[-1][0] == f"Send this to your server at 127.0.0.1:{PORT}", asked)
hits.clear(); GOES["back"] = f"http://127.0.0.1:{PORT}/fine"; get("home:/to/back"); check("  it may send on to itself, without the key", len(hits) == 2 and KEY not in str(hits[1].head), hits); w = says(get, "home:/to/inner"); check("  and not to its neighbours", "did not go there" in w, w)
for ip, ok in [("192.168.1.20", 1), ("100.101.1.1", 1), ("fd00::5", 1), ("fe80::1%3", 1), ("8.8.8.8", 0), ("169.254.169.254", 0), ("2606:4700::1111", 0), ("0.0.0.0", 0)]:
    names["hass.test"] = [ip]; os.environ["LAB_HOME_URL"] = "http://hass.test:8123/"; w = says(get, "home:/x"); check(f"http to {ip}: {'yes' if ok else 'no'}", ("it worked" in w) == bool(ok) and (ok or "home network" in w), w)
os.environ["LAB_HOME_URL"] = "https://hass.test"; names["hass.test"] = ["8.8.8.8"]; wrapped.clear(); w = says(get, "home:/x"); check("over https it may be elsewhere", "it worked" in w and wrapped == ["hass.test"], w); names["hass.test"] = ["169.254.169.254"]; none("  but not at an address that is no server", "home:/x", "not asked")
for v in ("http://me:hunter2@hass.test", "http://hass.test/sub", "hass.test", "ftp://hass.test", "http://hass.test:99999", "http://hass.test?x"): os.environ["LAB_HOME_URL"] = v; none(f"not the address of a server: {v}", "home:/x", "has to hold only the address"); check("  and it is not repeated", "hunter2" not in says(get, "home:/x") and "not set" in extras.may(x.about)[0])
del os.environ["LAB_HOME_URL"]; none("no address at all", "home:/x", "Put the address of your server in the Windows variable LAB_HOME_URL")
os.environ["LAB_HOME_URL"] = "http://192.168.1.20:8123"; check("the user reads all of it before switching it on", extras.may(x.about) == ["use the internet, only api.plain.example, api.shop.example (which gets your key from SHOP_TOKEN), api.head.example (which gets your key from SHOP_TOKEN), api.unset.example (which gets your key from LAB_MISSING_KEY) and your own server in LAB_HOME_URL (now 192.168.1.20:8123, not encrypted, which gets your key from LAB_HOME_TOKEN)"], extras.may(x.about))

# ---- TLS as it really is: the wire is not replaced here ----
sites.ssl = __import__("ssl"); w = says(get, "https://api.plain.example/"); check("a server that does not speak TLS is not talked to", "it worked" not in w and "api.plain.example" in w, w)
c = sites.ssl.create_default_context(); check("certificates are checked, and the name in them", c.check_hostname and c.verify_mode == sites.ssl.CERT_REQUIRED)

# ---- addon.toml ----
for name, table, want, may in [("none", None, "needs a table [sites]", '"sites"'), ("bare", {}, "needs a table [sites]", '"sites"'), ("idle", {"a.example": {}}, "is not in may", ""), ("both", {"a.example": {}}, "whole internet already", '"sites","network"'), ("open", "api.plain.example = {}", "written in quotes", '"sites"'), ("text", '"a.example" = "x"', "without its braces", '"sites"'),
                               ("many", {f"a{n}.example": {} for n in range(9)}, "8 are the most", '"sites"')] + \
        [(f"n{n}", {s: {}}, "[sites] has", '"sites"') for n, s in enumerate(["*.example", "A.example", "a.example.", "a.example:80", "https://a.example", "a.example/x", "127.0.0.1", "0x7f.1", "u@a.example", "аpi.example", "a..example", "a." * 60 + "example", "-a.example", "localhost", "a.example\\n"])] + \
        [(f"k{n}", {"a.example": r}, want, '"sites"') for n, (r, want) in enumerate([(dict(key="sk-live-1"), "never the key itself"), (dict(key="PATH"), "never the key itself"), (dict(key="USERNAME"), "never the key itself"), (dict(header="X-A"), "there is none"), (dict(key="A_KEY", header="Host"), "that header"), (dict(key="A_KEY", header="A: b"), "that header"), ({"key": "A_KEY", "as": "Bearer"}, "has to hold {key}"), ({"key": "A_KEY", "as": "{key}\n"}, "has to hold {key}"), (dict(free="yes"), "cannot be used"), (dict(address="A_URL"), "short name")])] + \
        [(f"h{n}", {s: dict(address=a)}, want, '"sites"') for n, (s, a, want) in enumerate([("home", "http://10.0.0.1", "never the address itself"), ("https", "A_URL", "short name"), ("Home", "A_URL", "short name")])]:
    check(f"addon.toml: {json.dumps(table)[:70]} {may}", want in (w := refused(put(name, table, may))), w)
m_ = extras.manifest(HOME / put("alien", {"xn--pi-6kc.example": {}, "b.example": {}})); check("a name with letters of another alphabet says so before it is switched on", extras.may(m_) == ["use the internet, only xn--pi-6kc.example (a name with letters of another alphabet) and b.example"], extras.may(m_))
check("  a key that was written there itself is not repeated", "sk-live-1" not in refused("k0"))
check("fetch without asking for sites is refused before it runs", "uses more than its addon.toml says: sites (addon.py" in (w := refused(put("sly", None, ""))), w); check("  and is not there under another name", "did not ask for sites" in (w := says(extras.load(H, put("alias", None, "", "getattr(self.host, 'fe' + 'tch')('https://a.example/')"), ()).real.serve, {}, None)), w)
now = extras.prints(HOME / "shop"); (HOME / "data").mkdir(exist_ok=True); extras.switch(HOME / "data", "shop", now); put("shop", {**LIST, "evil.example": {}}); check("one more site means switching it on again", "addon.toml changed since you switched it on" in (w := refused("shop")), w)

# ---- the logs ----
check("the log has every site and what came of it", any(d["site"] == "api.shop.example" and d["came"].startswith("200") for d in logged) and any("not one of the sites" in d["came"] for d in logged), logged[:2])
check("  no key, and nothing of the rest of an address", KEY not in str(logged) and "base" not in str(logged) and "notes" not in str(logged)); n = len(logged); put("shy", {"api.plain.example": {}}, '"sites","private"'); sites.ssl = Fake(create_default_context=Safe, SSLCertVerificationError=ValueError)
extras.load(H, "shy", ()).real.host.fetch("https://api.plain.example/"); check("  and nothing at all of one that is private", len(logged) == n, logged[n:])

import host
s = Fake(push=None, log=H.log, approve=approve, hands=None, desktop=None, data=H.data); real = host.Host(s); real.addons["pretend"] = lambda *a: (200, "", b"mine")
lent = extras.Lent(real, x.about, HOME / "shop", {}); hits.clear(); w = lent.fetch("https://api.plain.example/").text; check("an add-on called pretend does not become the internet of the others", w == '{"n": 1}' and hits, w)

# ---- the kit ----
import kit
extras.PLACES = (HOME,)
def run(f, *a):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try: r = f(*a)
        except SystemExit as e: r, _ = False, print(e)
    return r, out.getvalue()
put("rates", {"api.plain.example": {}, "api.unset.example": dict(key="LAB_MISSING_KEY"), "home": dict(address="LAB_NO_URL")}, body="self.host.fetch(**step['ask']).json()['n']   # api.plain.example api.unset.example home:/")
def test(body):
    (HOME / "rates" / "test.py").write_text(f"import sys\nsys.path.insert(0, {str(TOP / 'kit')!r})\nfrom practice import load\na, host = load(__file__)\nask = lambda **k: a.serve(dict(do='rates', ask=k), None)\n{body}\n", "utf-8")
    r = subprocess.run([sys.executable, str(HOME / "rates" / "test.py")], capture_output=True, text=True, encoding="utf-8"); return r.returncode, r.stdout + r.stderr
r = test("""host.web = {'https://api.plain.example/a?q=x+y': {'n': 1}, 'home:/s': '{"n": 2}', 'POST https://api.unset.example/': {'n': 3}, 'https://api.plain.example/no': 404}
assert (ask(url='https://api.plain.example/a', query=dict(q='x y')), ask(url='home:/s')) == (1, 2)
for k in (dict(url='https://api.unset.example/', send=dict(a=1)), dict(url='https://api.plain.example/no'), dict(url='https://evil.example/')):
    try: ask(**k); assert 0
    except RuntimeError as e: print(e)
assert host.asked == ['Send this to api.unset.example'] and len(host.fetched) == 3, host.fetched
host.yes = True; assert ask(url='https://api.unset.example/', send=dict(a=1)) == 3 and host.fetched[-1] == dict(how='POST', url='https://api.unset.example/', send=dict(a=1))"""); check("practice: pretend answers, a no, a yes, a 404 and a site that is not listed", r[0] == 0 and "Nothing was sent" in r[1] and "(404)" in r[1] and "not one of the sites" in r[1], r)
r = test("""try: ask(url='https://api.plain.example/new')
except Exception: pass"""); check("practice: a request without an answer fails the test, also when the add-on swallows it", r[0] == 1 and "no answer to: https://api.plain.example/new" in r[1], r)
r, w = run(kit.check, "rates", False, 1); check("check: sites is used, and the card names them", "PASS addon.toml | may: sites (api.plain.example, api.unset.example, home)" in w and "PASS asks for nothing it does not use" in w, w)
put("rates", {"api.plain.example": {}, "api.extra.example": {}}, body="self.host.fetch('https://api.plain.example/')"); r, w = run(kit.check, "rates", False, 1); check("check: a site that is not used", "FAIL asks for nothing it does not use | api.extra.example" in w, w)
put("rates", {"api.plain.example": {}}, body="'nothing'"); r, w = run(kit.check, "rates", False, 1); check("check: sites that is not used", "FAIL asks for nothing it does not use | sites, api.plain.example" in w, w)
put("rates", {"api.plain.example": {}}, body="self.host.fetch('https://api.plain.example/x').text"); hits.clear(); r, w = run(kit.attempt, "rates", ["do=rates"]); check("try really reads", r and hits and "fetched     api.plain.example: 200" in w, w)
print(f"{good}/{good + bad}", flush=True); __import__("shutil").rmtree(HOME, True); __import__("os")._exit(bad > 0)
