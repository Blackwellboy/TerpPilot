"""The add-on phonenote in the real app, with habits beside it: "tell my phone when the render is done". A pretend ntfy on this PC, a stand-in for the brain, no window.

    python lab/phonenote_test.py        addons/phonenote/test.py has the add-on by itself, and is run first
"""
import subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__" and subprocess.run([sys.executable, str(ROOT / "addons/phonenote/test.py")]).returncode: sys.exit(1)
import http.server, json, os, threading, time
import soak_test as soak
from soak_test import check

TOPIC, NOTE = "pretend-topic-7c1xw54", "tell my phone the render is done"; os.environ.update(PHONE_LAB_TOPIC=TOPIC, no_proxy="*", NO_PROXY="*"); sent, cards, yes = [], [], [True]


class PretendNtfy(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        m = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); sent.append(m); out = json.dumps(dict(m, id="x", time=1, event="message")).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
    log_message = lambda *a: None


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), PretendNtfy); threading.Thread(target=server.serve_forever, daemon=True).start()
    soak.how(); soak.parts.NOW = now = soak.parts.read("none"); now["voice"]["use"], now["ears"]["use"], now["addons"]["use"], now["addons"]["extra"] = "none", "off", ["agents", "habits", "lists", "pointat", "system"], ["phonenote"]
    s = soak.app.Session(soak.push, set(), soak.OUT / "data/calls"); h = s.host; check("phone: the app loads it beside its own", {"phonenote", "habits"} <= set(h.addons), h.failed)
    (h.addons["phonenote"].real.host.data / "phonenote.json").write_text(json.dumps(dict(server=f"http://127.0.0.1:{server.server_port}", topic="PHONE_LAB_TOPIC")), "utf-8")
    s.ask_him = lambda what, chosen, who="", *a, **k: cards.append((who, what, chosen)) or yes[0]

    r = s.errand("Send this to my phone: buy milk"); check("phone: at once, without the brain, after one card with the whole text", r["status"] == "done" and [m["message"] for m in sent] == ["buy milk"] and [(c[0], c[2]) for c in cards] == [("The add-on phonenote", "buy milk")], (r, sent, cards))
    yes[0] = False; r = s.errand("Send this to my phone: buy bread"); check("phone: a no sends nothing, and he hears so", len(sent) == 1 and "Not sent" in r["say"], (r, sent)); yes[0] = True

    n, asks = len(sent), len(cards); film = soak.OUT / "film.mp4"; film.write_bytes(b"1")
    soak.how(steps=[dict(do="phonenote", act="ready", text="The render is done"), dict(do="habit", act="watch", what="the render is done", file=str(film), then=NOTE), dict(do="done")])
    r = s.errand("Tell my phone when the render is done."); soak.how(); w = h.addons["habits"].state["watchers"]
    check("phone: one yes beforehand, one watcher, nothing sent yet", len(cards) == asks + 1 and cards[-1][2] == "The render is done" and [x.get("then") for x in w] == [NOTE] and len(sent) == n, (r, cards[asks:], w, sent[n:]))
    yes[0] = False; w and h.addons["habits"].fire(w[0]); soak.until(lambda: len(sent) > n, 10)          # nobody is there to say yes now
    check("phone: it happens: that text goes out once, and nobody is asked again", [m["message"] for m in sent[n:]] == ["The render is done"] and len(cards) == asks + 1, (sent[n:], cards[asks:]))
    h.do(NOTE); check("phone: the same once more asks again", len(sent) == n + 1 and len(cards) == asks + 2, (sent[n:], cards[asks:]))

    s.close(); time.sleep(.5); files = [p for p in soak.OUT.rglob("*") if p.is_file()]; read = lambda p: p.read_text("utf-8", "replace")
    check("phone: the topic is in no file and nothing the window was sent", files and not [p for p in files if TOPIC in read(p)] and TOPIC not in str(soak.seen), [p.name for p in files if TOPIC in read(p)])
    print("FAILED: " + ", ".join(soak.failed) if soak.failed else "all right", flush=True); soak.clear_up(); os._exit(bool(soak.failed))


if __name__ == "__main__":
    main()
