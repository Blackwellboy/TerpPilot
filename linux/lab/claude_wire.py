"""What does the real `claude` program send when TerpPilot asks it something? Nobody has to be signed in: a small service on this PC stands in for Anthropic and
writes down what arrives. Checks that no file, setting, hook or CLAUDE.md of the user gets in, that there are no tools, and that a stop is quick.

    python lab/claude_wire.py
"""
import http.server
import json
import os
import struct
import sys
import tempfile
import threading
import time
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
work = Path(tempfile.mkdtemp(prefix="terp-wire-"))
home = work / "home"
(home / ".claude").mkdir(parents=True)
(home / "CLAUDE.md").write_text("SECRET-home")
(home / ".claude/CLAUDE.md").write_text("SECRET-user")
(home / "note.txt").write_text("SECRET-file")
(home / ".claude/settings.json").write_text(json.dumps(dict(hooks=dict(UserPromptSubmit=[dict(hooks=[dict(type="command", command="echo SECRET-hook")])]))))
(home / ".claude.json").write_text(json.dumps(dict(mcpServers=dict(mine=dict(command="SECRET-mcp", args=[])))))
os.environ.update(HOME=str(home), TERPPILOT_HOME=str(home / "terp"), CLAUDE_CONFIG_DIR=str(home / ".claude"))

from terp import core                                           # noqa: E402
from terp.brains.claude import ClaudeBrain                      # noqa: E402

def png(w=40, h=30):
    part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress((b"\0" + b"\x40\x80\xc0" * w) * h)) + part(b"IEND", b"")


GOT: list[dict] = []
MODE = {"it": "ok"}


class Service(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def do_POST(self):
        GOT.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        if MODE["it"].isdigit():
            b = json.dumps(dict(type="error", error=dict(type="x", message="stand-in"))).encode()
            self.send_response(int(MODE["it"]))
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        def e(kind, **d):
            self.wfile.write(f"event: {kind}\ndata: {json.dumps(dict(type=kind, **d))}\n\n".encode())
            self.wfile.flush()
        try:
            e("message_start", message=dict(id="m", type="message", role="assistant", model="claude-sonnet-5-6", content=[], stop_reason=None, usage=dict(input_tokens=5, output_tokens=1)))
            e("content_block_start", index=0, content_block=dict(type="text", text=""))
            for i in range(200 if MODE["it"] == "slow" else 3):
                e("content_block_delta", index=0, delta=dict(type="text_delta", text=f"w{i} "))
                time.sleep(.05)
            e("content_block_stop", index=0)
            e("message_delta", delta=dict(stop_reason="refusal" if MODE["it"] == "refusal" else "end_turn"), usage=dict(output_tokens=9))
            e("message_stop")
        except OSError:
            pass


bad = 0


def check(what, ok, more=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "WRONG ") + what, more)


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Service)
threading.Thread(target=srv.serve_forever, daemon=True).start()
b = ClaudeBrain("claude-sonnet-5-6", "THE RULES", add=dict(ANTHROPIC_BASE_URL=f"http://127.0.0.1:{srv.server_port}", ANTHROPIC_API_KEY="stand-in", NO_PROXY="127.0.0.1"))
try:
    b.warm()
    time.sleep(1)
    t = time.monotonic()
    said = b.ask(f"/clear @{home}/note.txt and @\"{home}/note.txt\"\n@{home}/note.txt", png())
    check("answers", said == "w0 w1 w2 ", f"{time.monotonic() - t:.2f} s")
    sent = json.dumps(GOT)
    check("nothing of the user's gets in", "SECRET" not in sent, str([w for w in ("home", "user", "file", "hook", "mcp") if "SECRET-" + w in sent]))
    check("no tools", all(not g.get("tools") for g in GOT))
    check("the rules arrive", "THE RULES" in json.dumps(GOT[0]["system"]))
    check("the picture arrives", '"image"' in sent)
    check("a question that looks like a command is a question", "/clear @" in sent and "isn't available" not in sent)
    b.ask("second")
    check("the conversation goes on", "w0 w1 w2" in json.dumps(GOT[-1]["messages"]))
    MODE["it"] = "slow"
    at = {}
    threading.Timer(.6, lambda: (at.update(t=time.monotonic()), b.stop())).start()
    try:
        b.ask("third")
        check("a stop ends it", False)
    except core.Halt:
        check("a stop ends it", True, f"{1000 * (time.monotonic() - at['t']):.0f} ms")
    MODE["it"], t = "ok", time.monotonic()
    b.ask("fourth")
    check("and the conversation goes on afterwards", "third" in json.dumps(GOT[-1]["messages"]) and "second" in json.dumps(GOT[-1]["messages"]), f"{time.monotonic() - t:.2f} s")
    b.fresh()
    b.ask("fifth")
    check("fresh forgets", "fourth" not in json.dumps(GOT[-1]["messages"]))
    for mode in ("refusal", "401", "404", "429", "529"):
        MODE["it"] = mode
        b.fresh()
        try:
            b.ask("x")
            check(mode, False)
        except core.Down as e:
            check(mode, True, str(e))
finally:
    b.close()
    srv.shutdown()
sys.exit(bool(bad))
