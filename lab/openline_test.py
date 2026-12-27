"""Does a brain with a key keep its line to the service open between two requests? A small server on this PC counts how often somebody calls. No key, no model, nothing leaves the PC.

    python lab/openline_test.py
"""
from here import ROOT
import json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import brain, parts
PAUSE = 5.5                                     # the libraries' own clients hang up after five


class Server(ThreadingHTTPServer):
    daemon_threads, calls, asked = True, 0, 0
    def handle_error(self, *_): pass            # somebody hung up: that is what is looked at here


class Service(BaseHTTPRequestHandler):
    """Answers "look" to everybody, in the way of Anthropic or of OpenAI."""
    protocol_version = "HTTP/1.1"
    def setup(self): self.server.calls += 1; super().setup()
    def log_message(self, *_): pass
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"])); self.server.asked += 1
        if self.path.endswith("/messages"):
            use = dict(input_tokens=1, output_tokens=1)
            said = [dict(type="message_start", message=dict(id="m", type="message", role="assistant", model="x", content=[], stop_reason=None, stop_sequence=None, usage=use)), dict(type="content_block_start", index=0, content_block=dict(type="text", text="")),
                    dict(type="content_block_delta", index=0, delta=dict(type="text_delta", text="look\n")), dict(type="content_block_stop", index=0), dict(type="message_delta", delta=dict(stop_reason="end_turn", stop_sequence=None), usage=dict(output_tokens=1)), dict(type="message_stop")]
            body = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in said)
        else:
            piece = lambda **c: dict(id="c", object="chat.completion.chunk", created=1, model="x", choices=[dict(index=0, **c)])
            body = "".join(f"data: {json.dumps(e)}\n\n" for e in (piece(delta=dict(role="assistant", content="look\n"), finish_reason=None), piece(delta={}, finish_reason="stop"))) + "data: [DONE]\n\n"
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Transfer-Encoding", "chunked"); self.end_headers()
        self.wfile.write(b"%x\r\n%s\r\n" % (len(body), body.encode())); time.sleep(.05); self.wfile.write(b"0\r\n\r\n")         # the end by itself, a moment later, as the services do it


def calls(make):
    """How often it called for two requests with a pause between them, and what it was told."""
    s = Server(("127.0.0.1", 0), Service)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    b = make(f"http://127.0.0.1:{s.server_port}"); said = [b.ask("one")["text"]]; time.sleep(PAUSE); said.append(b.ask("two")["text"]); b.kill(); s.shutdown()
    return s.calls, s.asked, said


def cut():
    """An answer nobody wants any more: the line is closed at once, so that the service stops writing."""
    gone = threading.Event()
    class Writes(Service):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"])); self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
            try:
                for _ in range(400): self.wfile.write(b'data: {"id":"c","object":"chat.completion.chunk","created":1,"model":"x","choices":[{"index":0,"delta":{"content":"click 5 "},"finish_reason":null}]}\n\n'); time.sleep(.01)
            except OSError: gone.set()
    s = Server(("127.0.0.1", 0), Writes); threading.Thread(target=s.serve_forever, daemon=True).start()
    b = others(f"http://127.0.0.1:{s.server_port}"); b.ask("one", lambda text: b.drop()); ended = gone.wait(1); b.kill(); s.shutdown()
    return ended


def endless(closed):
    """A service that says DONE and then neither ends its answer nor hangs up. Nothing may wait for it: no thread, and no line once the brain is closed."""
    gone = threading.Event()
    class Stays(Service):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"])); self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Transfer-Encoding", "chunked"); self.end_headers()
            body = b'data: {"id":"c","object":"chat.completion.chunk","created":1,"model":"x","choices":[{"index":0,"delta":{"content":"look"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'
            self.wfile.write(b"%x\r\n%s\r\n" % (len(body), body)); self.connection.settimeout(20)
            try: self.connection.recv(1) or gone.set()
            except OSError: pass
            self.close_connection = True
    s = Server(("127.0.0.1", 0), Stays); threading.Thread(target=s.serve_forever, daemon=True).start()
    b = others(f"http://127.0.0.1:{s.server_port}"); start = time.time(); said = b.ask("one")["text"]; quick = time.time() - start < 1.5; b.kill() if closed else time.sleep(getattr(brain, "REST", 2)); ended = gone.wait(1); b.kill(); time.sleep(.2); s.shutdown()
    return said == "look" and quick and ended and not [t for t in threading.enumerate() if "finish" in t.name]


def switch(after_headers):
    """A new request must finish before the old server sends a single token."""
    waiting, release, returned = threading.Event(), threading.Event(), threading.Event()
    old, errors = [], []

    class Slow(Service):
        def do_POST(self):
            if self.server.asked:
                return super().do_POST()
            self.rfile.read(int(self.headers["Content-Length"]))
            self.server.asked += 1
            if after_headers:
                self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
            waiting.set()
            release.wait(6)
            try:
                if not after_headers:
                    self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
                self.wfile.write(b'data: {"id":"c","object":"chat.completion.chunk","created":1,"model":"x","choices":[{"index":0,"delta":{"content":"stale"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')
            finally:
                returned.set()
                self.close_connection = True

    with Server(("127.0.0.1", 0), Slow) as s:
        threading.Thread(target=s.serve_forever, daemon=True).start()
        b = others(f"http://127.0.0.1:{s.server_port}")
        def ask():
            try:
                b.ask("play", old.append)
            except Exception as e:
                errors.append(str(e))
        t = threading.Thread(target=ask, daemon=True)
        try:
            t.start()
            if not waiting.wait(3):
                return False
            b.drop()
            t.join(1)
            if t.is_alive() or errors or old or b.ask("switch")["text"] != "look\n" or returned.is_set():
                return False
            release.set()
            return returned.wait(2) and b.ask("again")["text"] == "look\n" and not old and s.asked == 3 and "stale" not in str(b.talk)
        finally:
            release.set(); t.join(2); b.kill(); s.shutdown()


def abandoned():
    """A server can send comments indefinitely without a single SDK chunk.
    More cancellations than the number of slots must leave room for another ask."""
    waits = [threading.Event() for _ in range(5)]
    gone = [threading.Event() for _ in waits]
    errors = []

    class Silent(Service):
        def do_POST(self):
            n = self.server.asked
            if n >= len(waits):
                return super().do_POST()
            self.server.asked += 1
            self.rfile.read(int(self.headers["Content-Length"]))
            if n % 2:
                self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
                self.wfile.write(b": keepalive\n\n")
            waits[n].set()
            self.connection.settimeout(4)
            try:
                if not self.connection.recv(1):
                    gone[n].set()
            except ConnectionResetError:
                gone[n].set()
            self.close_connection = True

    with Server(("127.0.0.1", 0), Silent) as s:
        threading.Thread(target=s.serve_forever, daemon=True).start()
        b = brain.OpenBrain("x", "rules", f"http://127.0.0.1:{s.server_port}/v1")
        def ask():
            try:
                b.ask("play")
            except Exception as e:
                errors.append(str(e))
        try:
            for waiting, ended in zip(waits, gone):
                t = threading.Thread(target=ask, daemon=True)
                t.start()
                if not waiting.wait(3):
                    return False
                b.drop(); t.join(1)
                if t.is_alive() or errors or not ended.wait(1):
                    return False
            return b.ask("again")["text"] == "look\n" and s.asked == len(waits) + 1
        finally:
            b.kill(); s.shutdown()


def reused():
    """A second request can block before headers without a new connect event."""
    waiting, ended = threading.Event(), threading.Event()

    class Held(Service):
        def do_POST(self):
            if self.server.asked != 1:
                return super().do_POST()
            self.rfile.read(int(self.headers["Content-Length"]))
            self.server.asked += 1
            self.close_connection = True
            self.connection.settimeout(4)
            waiting.set()
            try:
                if not self.connection.recv(1):
                    ended.set()
            except ConnectionResetError:
                ended.set()

    with Server(("127.0.0.1", 0), Held) as s:
        threading.Thread(target=s.serve_forever, daemon=True).start()
        b = others(f"http://127.0.0.1:{s.server_port}")
        results = []
        try:
            if b.ask("first")["text"] != "look\n":
                return False
            time.sleep(.2)  # let the delayed chunk terminator return the line to the pool
            t = threading.Thread(target=lambda: results.append(b.ask("second")["text"]), daemon=True)
            t.start()
            if not waiting.wait(3) or s.calls != 1:
                return False
            b.drop(); t.join(1)
            return (results == [""] and ended.wait(1) and b.ask("third")["text"] == "look\n"
                    and (s.calls, s.asked) == (2, 3))
        finally:
            b.kill(); s.shutdown()


def buffered():
    """Dropping from a callback also cuts off the remainder of that same chunk."""
    class Burst(Service):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
            self.wfile.write(b'data: {"id":"c","object":"chat.completion.chunk","created":1,"model":"x","choices":[{"index":0,"delta":{"content":"first<think>hidden</think>stale"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')
            self.close_connection = True

    with Server(("127.0.0.1", 0), Burst) as s:
        threading.Thread(target=s.serve_forever, daemon=True).start()
        b = others(f"http://127.0.0.1:{s.server_port}")
        got = []
        def first(text):
            got.append((threading.get_ident(), text))
            b.drop()
        try:
            answer = b.ask("play", first)
            return got == [(threading.get_ident(), "first")] and answer["text"] == "first" and b.dropped
        finally:
            b.kill(); s.shutdown()


def claude(address):
    os.environ["ANTHROPIC_BASE_URL"] = address
    return brain.AnthropicBrain("x", "rules", key="OPENLINE_KEY")


def others(address):
    parts.at_home = lambda *a, **k: False       # as if it were far away
    return brain.OpenBrain("x", "rules", address + "/v1", key="OPENLINE_KEY")


os.environ.update(OPENLINE_KEY="none", NO_PROXY="127.0.0.1", no_proxy="127.0.0.1"); bad = 0
got = {}; crew = [threading.Thread(target=lambda f=f: got.update({f.__name__: calls(f)})) for f in (claude, others)]
[t.start() for t in crew]; [t.join() for t in crew]
for name in ("claude", "others"):
    ok = got.get(name) == (1, 2, ["look\n", "look\n"]); bad += not ok; print("ok   " if ok else "WRONG", name, "(calls, requests, answers):", got.get(name))
ended = cut(); bad += not ended; print("ok   " if ended else "WRONG", "an answer that is given up is cut off at the service too")
for closed in (True, False): ended = endless(closed); bad += not ended; print("ok   " if ended else "WRONG", "a service that never ends its answer holds neither a thread nor a line,", "once the brain is closed" if closed else "after a moment")
ok = abandoned(); bad += not ok
print("ok   " if ok else "WRONG", "five dropped HTTP waits release their connections and allow a sixth request")
ok = reused(); bad += not ok
print("ok   " if ok else "WRONG", "drop before headers releases the reused connection and leaves the next reply intact")
ok = buffered(); bad += not ok
print("ok   " if ok else "WRONG", "no stale callback even in the same chunk")
for headers in (False, True):
    ok = switch(headers); bad += not ok
    print("ok   " if ok else "WRONG", "a dropped reply never stalls or writes into the next request", "after headers" if headers else "before headers")
print("all good" if not bad else "not good"); sys.exit(bool(bad))
