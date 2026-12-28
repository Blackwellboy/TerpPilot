"""Sending a message in an AI chat that shows "Working for Ns" while answering, without weakening error detection.

    TERPPILOT_LAB=chat1 python lab/aside.py lab/chat_test.py
    TERPPILOT_LAB=chat1 python lab/aside.py lab/chat_test.py a,b
    TERPPILOT_LAB=chat1 python lab/aside.py lab/chat_test.py code=FOLDER
"""
import http.server, os, re, sys, threading, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc
CODE = next((a[5:] for a in sys.argv if a.startswith("code=")), None); sys.path[:0] = [CODE or str(HERE.parent / "src")]; CODE and sys.modules.pop("native", None)
from hands import Hands; from desktop import Desktop; from pilot import TerpPilot
PORT, TALK = lc.PORT + 1000, "-v" in sys.argv
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:700]}", flush=True)


class Sure:
    """Stand-in brain that writes scripted steps with the current control ids."""
    long, name, short, slow, dropped = 10 ** 9, "sure", True, False, False

    def __init__(self): self.answers, self.asked, self.ids = [], [], {}
    def ask(self, text, on_text=None, picture=None):
        self.asked.append(text)
        out = self.answers.pop(0) if self.answers else 'fail "I give up."'
        for k, n in re.findall(r'\[(\d+)\] \w+ "([^"]+)"', text): self.ids[n] = k
        TALK and print("      told", text[-1200:].replace("\n", " / "), "\n      says", out, flush=True)
        on_text(re.sub(r"<([^>]+)>", lambda m: self.ids.get(m[1], "0"), out))
        return dict(text=out, final=out, first=0, total=0)
    def gone(self): return False
    def drop(self): return False
    def close(self): pass


class Serve(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
        self.wfile.write((HERE / "chat.html").read_bytes())
    def log_message(self, *a): pass


MSG = "Explain how merge sort works"
DUP = "Summarize the quarterly report"
WHY = "Why does my upload stop halfway"
GOES = {"tab-other": "http://localhost:{}/chat/8?note", "chat-other": "http://127.0.0.1:{}/chat/9?note"}


class Other:
    """Another program that may press and type."""
    now = None
    def barred(self, step): return None
    def risk(self, step, window): return None


CASES = [
    # (name, path, msg, send_step, expect, want_done, max_s, want_heard)
    ("a-shows", "/chat/new?a", MSG, "click <Send>", f'shows "{MSG}"', True, 4.0, None),
    ("a-empty", "/chat/new?a", MSG, "click <Send>", '<Message> = ""', True, 4.0, None),
    ("a-enter", "/chat/new?a", MSG, "key enter", f'shows "{MSG}"', True, 4.0, None),
    ("b-shows", "/chat/1?b", MSG, "click <Send>", f'shows "{MSG}"', True, 4.0, None),
    ("b-empty", "/chat/1?b", MSG, "click <Send>", '<Message> = ""', True, 4.0, None),
    ("short-ok", "/chat/1?b", "OK", "click <Send>", "changed <Message>", True, 4.0, None),
    ("short-returned", "/chat/1?d", "OK", "click <Send>", "changed <Message>", False, 8.0, "Failed to send message"),
    ("short-queued", "/chat/1?queued", "OK", "click <Send>", "changed <Message>", None, 9.0, None),
    ("ctrl-queued", "/chat/1?queued", MSG, "key ctrl+enter", "changed <Message>", None, 9.0, None),
    ("ctrl-ok", "/chat/1?b", MSG, "key ctrl+enter", "changed <Message>", True, 4.0, None),
    ("existing-queued", "/chat/1?queued", MSG, "click <Send>", "changed <Message>", None, 9.0, None),
    ("existing-ok", "/chat/1?b", MSG, "click <Send>", "changed <Message>", True, 4.0, None),
    ("same-shows", "/chat/1?same", MSG, "click <Send>", f'shows "{MSG}"', True, 4.0, None),
    ("same-enter", "/chat/1?same", MSG, "key enter", '<Message> = ""', True, 4.0, None),
    ("think-shows", "/chat/1?think", MSG, "click <Send>", f'shows "{MSG}"', True, 4.0, None),
    ("c-shows", "/chat/1?c", MSG, "click <Send>", f'shows "{MSG}"', False, 8.0, "Could not send message"),
    ("d-shows", "/chat/1?d", MSG, "click <Send>", f'shows "{MSG}"', False, 8.0, "Failed to send message"),
    ("s-shows", "/chat/1?s", MSG, "click <Send>", f'shows "{MSG}"', False, 8.0, "Failed to send message"),
    ("sok-shows", "/chat/1?sok", MSG, "click <Send>", f'shows "{MSG}"', True, 5.0, None),
    ("dopt-shows", "/chat/1?dopt", MSG, "click <Send>", f'shows "{MSG}"', False, 8.0, "Failed to send message"),
    *((f"{x}-changed", f"/chat/1?{x}", MSG, "click <Send>", "changed <Message>", False, 8.0, "Failed to send message") for x in ("d", "dopt", "s")),
    ("e-fail", "/chat/1?e", DUP, "click <Send>", f'shows "{DUP}"', False, 8.0, "Could not send duplicate"),
    ("e-silent", "/chat/1?e2", DUP, "click <Send>", f'shows "{DUP}"', False, 8.0, "already held"),
    # as it always was: what says that it is busy gets its ten seconds
    *((f"{x}-waits", f"/chat/1?{x}", MSG, f"click <{'Upload' if x == 'up' else 'Send'}>", f'shows "{MSG}"', None, 9.0, None) for x in ("off", "queue", "queued", "uploading", "hold", "bare", "form", "up", "old", "side", "gone")),
    ("two-waits", "/chat/1?two", MSG, 'set <Subject> "Weekly agenda"\nclick <Send>', '<Message> = ""', None, 9.0, None),
    ("ready-waits", "/chat/1?ready", MSG, "click <Send>", 'shows "Results ready"', "ready", 5.5, None),
    # "Sent" is said early, so it is looked on, and what the chat takes back later is told
    ("back2-late", "/chat/1?back2", MSG, "click <Send>", f'shows "{MSG}"', "late", 4.0, "in its box again"),
    ("back7-late", "/chat/1?back7", MSG, "click <Send>", '<Message> = ""', "late", 4.0, "in its box again"),
    ("kept-late", "/chat/1?kept", MSG, "click <Send>", f'shows "{MSG}"', "late", 4.0, "was not sent"),
    ("nope-late", "/chat/1?nope", MSG, "click <Send>", f'shows "{MSG}"', "late", 4.0, "Message refused"),
    # an answer about errors is the answer, whether the page announces what is written in the chat or not
    *((f"{x}-{how}", f"/chat/1?{x}", WHY, "click <Send>", expect, True, 4.0, None) for x in ("why", "whylive", "whyfast") for how, expect in (("shows", f'shows "{WHY}"'), ("empty", '<Message> = ""'))[:1 + (x == "why")]),
    # he goes to another tab before the ten seconds are over, or to another chat of the same site: what stands there is not about his message
    ("tab-other", "/chat/1?b", MSG, "click <Send>", f'shows "{MSG}"', True, 4.0, None),
    ("chat-other", "/chat/1?b", MSG, "click <Send>", f'shows "{MSG}"', True, 4.0, None),
    # another program gets its answer as soon as the box is empty, as before
    ("guest-empty", "/chat/1?draft", MSG, "click <Send>", '<Message> = ""', True, 0.8, None),
]


def main():
    wanted = next((a.split(",") for a in sys.argv[1:] if "=" not in a and a != "-v"), None)
    picked = [c for c in CASES if not wanted or c[0] in wanted or c[0].split("-")[0] in wanted]
    server = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Serve); server.handle_error = lambda *a: None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}"
    h, brain, asked, pressed = Hands("chatlab"), Sure(), [], [0.0]
    h.call("set_agent_cursor_enabled", enabled=False)
    def approve(what, chosen):
        asked.append(what)
        return True
    def emit(kind, **f):
        if kind == "step" and f["step"].get("do") in ("click", "key"): pressed[0] = time.perf_counter()
        TALK and kind == "repair" and print("     ", kind, str(f)[:400], flush=True)
    L = TerpPilot(h, brain, approve, emit)
    d = None
    try:
        pid, hwnd = lc.reuse(h, base + "/chat/new?a")
        d = Desktop(h, only={pid}); d.front = hwnd; d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
        for name, path, msg, send_step, expect, want_done, max_s, want_heard in picked:
            lc.reuse(h, base + path)
            t = lc.Tab(next(p for p in lc.pages() if "/chat/" in p["url"])["webSocketDebuggerUrl"])
            try:
                asked.clear(); pressed[0] = 0.0
                brain.answers, brain.asked, brain.ids = [f'set <Message> "{msg}"\n{send_step}\ndone {expect} "Sent."'], [], {}
                if name.startswith("existing-"):
                    t.js(f'document.getElementById("box").value = "{msg}"')
                    brain.answers = [f'{send_step}\ndone {expect} "Sent."']
                if name == "e-silent": brain.answers *= 2       # the same check, and even the same message, again
                L.guest = Other() if name.startswith("guest") else None
                start = time.perf_counter()
                r = L.run(f'Send "{msg}"', d.current(), 6, d, [])
                L.guest = None
                took = time.perf_counter() - (pressed[0] or start)
                if name in GOES: lc.tab(GOES[name].format(PORT), False)
                late = L.late(lambda: True) if r["status"] == "done" and (want_done == "late" or want_done is True and expect.startswith("shows")) else ""      # ten seconds each, and what he expects makes no difference there
                s = t.js("Object.assign({}, S, {box: (document.getElementById('box')||{}).value||''})")
                heard = " ".join(brain.asked[1:] + [r["say"], str(L.told), late])
                once = s["presses"] == 1 and len(asked) == ("Send" in send_step or "enter" in send_step)         # to upload something, nobody is asked here
                print(f"      {name:11} status={r['status']:10} press->done={took:5.2f}s total={r['total_ms']/1000:5.2f}s calls={r['calls']} asked={len(asked)} sent={len(s['sent'])} failed={s['failed']} | {r['say'][:90]}", flush=True)
                if want_done is None:
                    check(f"{name}: no hurry, it may not have arrived ({took:.2f}s)", took > max_s and once and not s["sent"] and r["status"] != "done", (r["status"], round(took, 2), asked, s))
                elif want_done == "ready":
                    check(f"{name}: what is to come with the answer is waited for ({took:.2f}s)", r["status"] == "done" and took > max_s and r["calls"] == 1 and once, (r["status"], round(took, 2), r["calls"], s))
                elif want_done == "late":
                    check(f"{name}: taken back later, and he is told", r["status"] == "done" and took < max_s and want_heard in late and once and not s["sent"], (r["status"], round(took, 2), late, s))
                elif want_done:
                    check(f"{name}: sent quickly ({took:.2f}s) and asked approval", r["status"] == "done" and took < max_s and len(s["sent"]) == 1 and once and r["calls"] == 1 and not late, (r["status"], round(took, 2), r["calls"], asked, late, s))
                else:
                    hit = want_heard.casefold() in heard.casefold()
                    check(f"{name}: not reported as sent ({took:.2f}s)", r["status"] != "done" and len(s["sent"]) == 0 and hit and once, (r["status"], round(took, 2), r["say"], heard[:300], s))
            finally:
                t.close()
        print(f"{good}/{good + bad}")
    finally:
        L.brain.close(); d and setattr(d, "watching", False); h.close(); lc.stop()
    sys.stdout.flush(); os._exit(bool(bad))


main()
