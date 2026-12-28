"""Against a pretend ntfy on this PC. Pass --offline for the approval and privacy checks without any sockets."""
import http.server
import json
import os
import socket
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

TOPIC, TOKEN = "pretend-topic-9f3kq27", "tk_pretend"
os.environ.update(PHONE_TEST_TOPIC=TOPIC, PHONE_TEST_TOKEN=TOKEN, PHONE_TEST_SHORT="phone", PHONE_TEST_BAD="a topic/with more", no_proxy="*", NO_PROXY="*")
got, how = [], {}


def offline():
    os.environ.update(PHONE_TEST_OTHER="pretend-topic-second", PHONE_TEST_MIXUP="tk_" + "a1" * 12)
    a, host = load(__file__)
    file = a.real.host.data / "phonenote.json"
    def topic(name):
        file.write_text(json.dumps(dict(server="https://push.invalid", topic=name, token="PHONE_TEST_TOKEN")), "utf-8")

    topic("PHONE_TEST_TOPIC")
    calls = []

    def send(where, text):
        calls.append(text)
        if text == "offline":
            raise RuntimeError("simulated failure")
        return "accepted by test"

    a.real.send = send
    host.yes = True

    def note(text, act="send"):
        return a.serve(dict(do="phonenote", act=act, text=text), None)

    for text in ("buy milk", "The password is in the drawer", "zip code 10115", "error code 404 on the printer",
                 "get basic groceries", "gate B12, boarding 9:40", "read https://example.invalid/guide"):
        assert note(text) == "accepted by test" and calls[-1] == host.cards[-1]["item"] == text
    assert "Nothing is sent yet" in note("The render is done.", "ready")
    before = list(host.cards), list(calls), dict(a.real.held)
    for text in ("the render is done, and the PIN is 4711", "４８２\u200d９１３", "the code is four eight two nine one three",
                 "password: swordfish", "the wifi password is hunter2", "4111 1111 1111 1111", "ghp_" + "a1" * 12,
                 "API_KEY=testonly", "Bearer example_value", '{"access_token":"example"}', "https://user:pw@example.invalid/",
                 "look https://example.invalid/reset?%74oken=example", "topic " + TOPIC, "use " + TOKEN, {"password": "test"}):
        for act in ("send", "ready"):
            try:
                note(text, act)
            except RuntimeError as e:
                assert ("I did not send it" in str(e) or "only send a text" in str(e)) and str(text) not in str(e)
            else:
                raise AssertionError("a sensitive note was accepted")
            assert (host.cards, calls, a.real.held) == before, "rejection must not ask, send or change prior approval"
    topic("PHONE_TEST_MIXUP")
    try:
        note("buy milk")
    except RuntimeError as e:
        assert "looks like an access token" in str(e) and "tk_" not in str(e)
    else:
        raise AssertionError("a token was used as a topic")
    assert (host.cards, calls, a.real.held) == before
    host.yes = False
    topic("PHONE_TEST_OTHER")
    assert note("the render is done") == "Not sent." and calls == before[1] and a.real.held == before[2]
    topic("PHONE_TEST_TOPIC")
    attempts = len(host.cards)
    assert note("the render is done") == "accepted by test" and calls[-1] == "The render is done."
    assert len(host.cards) == attempts and not a.real.held
    assert note("the render is done") == "Not sent." and len(calls) == len(before[1]) + 1
    host.yes = True
    note("offline", "ready")
    host.yes = False
    try:
        note("offline")
    except RuntimeError as e:
        assert str(e) == "simulated failure"
    else:
        raise AssertionError("the failure was not reported")
    assert note("offline") == "Not sent." and calls.count("offline") == 1 and not a.real.held
    assert not host.logged and not host.aloud and not host.known


offline()
if "--offline" in sys.argv:
    print("ok: offline")
    sys.exit(0)


class Ntfy(http.server.BaseHTTPRequestHandler):
    def answer(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        got.append((self.command, self.path, dict(self.headers), body))
        time.sleep(how.get("slow", 0))
        if how.get("cut"):
            return self.connection.close()
        m = json.loads(body or b"{}")
        out = how.get("says", json.dumps(dict(id="hwQ2YpKdmg", time=1, expires=2, event="message", topic=m.get("topic"), message=m.get("message"), **how.get("more", {}))).encode())
        if how.get("raw"):
            self.wfile.write(how["raw"])
            return self.connection.close()
        self.send_response(how.get("code", 200))
        if how.get("to"):
            self.send_header("Location", how["to"])
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)
    do_POST = do_GET = do_PUT = answer
    log_message = lambda *a: None


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Ntfy)
threading.Thread(target=server.serve_forever, daemon=True).start()
HERE = f"http://127.0.0.1:{server.server_port}"
a, host = load(__file__)
file = host.data / "addons-data" / "phonenote" / "phonenote.json"
file.parent.mkdir(parents=True, exist_ok=True)


def setup(**more):
    file.write_text(json.dumps(dict(dict(server=HERE, topic="PHONE_TEST_TOPIC"), **more)), "utf-8")


def do(text="buy milk", **more):
    return a.serve(dict(do="phonenote", text=text, **more), None)


def fails(says, *what, **more):
    n = len(got)
    try:
        r = do(*what, **more)
    except RuntimeError as e:
        assert says in str(e) and TOPIC not in str(e) and TOKEN not in str(e), e
        return len(got) - n
    raise SystemExit(f"{what} {more} should not have worked: {r}")


# a server on this PC is reached directly: a proxy of the network would get the note and the topic in plain text
os.environ["http_proxy"] = os.environ["HTTP_PROXY"] = "http://127.0.0.1:9"
os.environ.pop("no_proxy", None); os.environ.pop("NO_PROXY", None)

# not set up, or set up wrong: said before anybody is asked, and nothing goes out
fails("not set up")
file.write_text("{", "utf-8"); fails("cannot be read")
file.write_text("[]", "utf-8"); fails("cannot be read")
for bad in ("http://ntfy.example", "ftp://127.0.0.1", "https://me:secret@ntfy.example", "ntfy.sh", "https://", "https://x:port", "https://ntfy.example/a b", "https://ntfy.example/?a=1", "http://127.0.0.1.example.com"):
    setup(server=bad); fails("begins with https")
setup(topic=TOPIC); fails("not set")                     # the topic itself in the file: not used, and not said either
setup(topic="PHONE_TEST_NOBODY"); fails("not set")
setup(topic=5); fails("not set")
setup(token="PHONE_TEST_NOBODY"); fails("not set")
setup(topic="PHONE_TEST_SHORT"); fails("easy to guess")
setup(topic="PHONE_TEST_BAD"); fails("only have letters")
setup()
fails("say what", "  \n\u200b "); fails("too long", "x" * 1001)
fails("only send", act="read")
assert not host.asked and not got

# no yes, nothing sent. The question says where it goes and who can read it, not the topic
assert do() == "Not sent." and not got
assert len(host.asked) == 1 and "127.0.0.1" in host.asked[0] and "everyone who knows your topic" in host.asked[0] and TOPIC not in host.asked[0] and len(host.asked[0]) <= 200, host.asked
seen = []
host.approve = lambda what, item="", who="": seen.append((what, item, len(got))) or host.asked.append(what) or host.yes
host.yes = True

# a yes: exactly what the card showed, once, and in the body, so the topic is in no address
assert "The server has it" in do("buy\u202e milk \n\n and\tbread\u200b")
way, path, head, body = got.pop()
assert not got and (way, path) == ("POST", "/") and json.loads(body) == dict(topic=TOPIC, message="buy milk\nand bread") and seen[-1][1:] == ("buy milk\nand bread", 0), (body, seen)
assert "Authorization" not in head
do("Grüße 👋 \"1\" {it}"); assert json.loads(got.pop()[3])["message"] == 'Grüße 👋 "1" {it}'
do("\U0001f44b" * 1000); assert len(got[-1][3]) <= 8192 and json.loads(got.pop()[3])["message"] == "\U0001f44b" * 1000, "ntfy takes no more JSON than that"
setup(token="PHONE_TEST_TOKEN"); do(); assert got.pop()[2]["Authorization"] == "Bearer " + TOKEN
setup()

# the server says no, or something strange: never told as sent, never sent twice, never followed elsewhere
for h, says in ((dict(code=401), "token"), (dict(code=403), "does not let you"), (dict(code=429), "too much"), (dict(code=404), "refused it (404)"), (dict(code=503), "do not know"), (dict(says=b"<html>Welcome to the hotel</html>"), "do not know"), (dict(says=b"[]"), "do not know"),
                (dict(says=json.dumps(dict(id="x", event="message", topic=TOPIC, message="something else")).encode()), "do not know"), (dict(cut=True), "do not know"), (dict(raw=b"what is this\r\n\r\n"), "do not know"), (dict(says=b"[" * 60000), "do not know"), *((dict(code=c, to=HERE + "/elsewhere"), "do not follow") for c in (301, 302, 303, 307, 308))):
    how = h
    assert fails(says) == 1, h
how = dict(slow=1.5); a.module.WAIT = .5
assert fails("do not know") == 1
how, a.module.WAIT = {}, 10
with socket.socket() as s:
    s.bind(("127.0.0.1", 0)); setup(server=f"http://127.0.0.1:{s.getsockname()[1]}"); fails("cannot be reached")
setup(); got.clear()

# "tell my phone when the render is done": the yes comes first, counts once, and only for these words and this place
host.asked.clear(); host.yes = False
assert do("The render is done", act="ready") == "Not sent."
do("the render is done"); assert not got and len(host.asked) == 2, "a no beforehand counted as a yes"
host.yes = True
assert "Nothing is sent yet" in do("The render is done.", act="ready") and not got and "once within 24 hours" in host.asked[-1]
host.yes, n = False, len(host.asked)
assert fails("PIN", "the render is done, and the PIN is 4711") == 0 and len(host.asked) == n
assert do("the render is done, and the oven is off") == "Not sent." and do("the render is not done") == "Not sent." and not got and len(host.asked) == n + 2
setup(server=HERE + "/other"); assert do("the render is done") == "Not sent." and not got; setup()
assert "The server has it" in do("the render is done") and json.loads(got.pop()[3])["message"] == "The render is done." and len(host.asked) == n + 3
assert do("the render is done") == "Not sent." and not got and len(host.asked) == n + 4, "it counted twice"
for x, y in (("10%", "1.0%"), ("-5", "5"), ("3:10", "310"), ("5$", "5\u20ac"), ("\U0001f44d", "\U0001f525")):
    host.yes = True; do(f"it is at {x}", act="ready"); host.yes = False; assert do(f"it is at {y}") == "Not sent." and not got, (x, y)
host.yes = True; do("old", act="ready"); host.yes = False; a.module.HELD = 0
a.real.held = {k: (time.monotonic() - 1, *v[1:]) for k, v in a.real.held.items()}
assert do("old") == "Not sent." and not got, "a yes from yesterday counted"

a.module.HELD = 60; host.yes = True; do("from before", act="ready"); time.sleep(.05); then = time.time(); do("from now", act="ready"); host.yes = False
assert a.wipe(then) and [v[1] for v in a.real.held.values()] == ["from before"] and do("from now") == "Not sent.", "it kept what he had it forget"
assert a.wipe(0) and not a.real.held and do("from before") == "Not sent." and not got

# nothing of it is kept, logged or said by itself
assert [p.name for p in file.parent.iterdir()] == ["phonenote.json"] and not host.logged and not host.aloud and not host.known and TOPIC not in file.read_text("utf-8")
assert "milk" not in a.told(dict(do="phonenote", text="buy milk"))

SURE = {"Send this to my phone: buy milk.": "buy milk", "Hey TerpPilot, send to my phone: Call Anna when you are home": "Call Anna when you are home", "send a note to my phone saying: gate 14": "gate 14", "Tell my phone the render is done": "the render is done",
        "Tell my phone that the meeting moved to three, please.": "the meeting moved to three", "text my phone: buy milk": "buy milk", "please send this to my phone: \u201cEggs\u201d": "Eggs"}
for said, text in SURE.items():
    r = a.quick(said, None); assert (r or {}).get("text") == text and (not r or r["more"]), (said, r)
for said in ("Tell my phone when the render is done.", "Tell my phone the render is done when it is done.", "Send this to my phone.", "Send this to my phone, please.", "send this to my phone:", "send the PDF to my phone", "tell my phone to ring", "tell my phone about it", "tell my phone the link",
             "tell my phone in ten minutes the pasta is done", "Send this to my phone: buy milk, and then open Spotify", "Tell me when the render is done", "find my phone", "send this to my phone number", "send this to Sam", "text my phone number to Sam", "tell my phone company that the bill is wrong", "tell my phone at six to buy milk", "tell my phone tomorrow to buy milk", "what is on my phone", "She said, tell my phone the truth"):
    assert not a.quick(said, None), (said, a.quick(said, None))
server.shutdown()
print("ok")
