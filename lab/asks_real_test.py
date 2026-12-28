"""The same questions as asks_test.py, on a real page and in a real window: what he is asked, and what a no, a yes and a change in between do.

    python lab/aside.py lab/asks_real_test.py
"""
from here import LAB, ROOT, SCRATCH
import http.server, os, statistics, sys, threading, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
if not os.environ.get("TERPPILOT_LAB"): sys.exit("run this through lab/aside.py")
import desk, lab_chrome as lc, page
from hands import Hands
from pilot import TerpPilot, Stop, Window
PAGE = """<!doctype html><title>Practice</title><style>body{font:16px sans-serif}section{border:1px solid #999;padding:10px;margin:8px}</style><script>did=[];d=x=>did.push(x)</script>
<section><div role=dialog aria-label="Album"><p id=ask>Delete the album Summer?</p><button onclick="d('deleted')">OK</button> <button>Cancel</button></div></section>
<section><p>Step 1 of 3: choose a layout</p><button onclick="d('next')">Next</button></section>
<section><h2>Priya</h2><input aria-label="Message Priya" value="On my way" onkeydown="if(event.key=='Enter')d('sent')"><button class="btn icon-send" onclick="d('sent')"><svg width=16 height=16><path d="M0 0L16 8L0 16"/></svg></button></section>
<section><p>Where should it go?</p><input aria-label="Email address" value="ada@practice.test"><button onclick="d('passed on')">Continue</button></section>
<section><a href="#" onclick="d('posted')">Post</a> <a href="#top">Top</a> <button onclick="d('löschen')">Löschen</button> <button onclick="d('menu')" class=menu><svg width=16 height=16><path d="M0 0h16"/></svg></button></section>
<section><div role=dialog aria-label="New mail"><p id=mail>New mail</p><div contenteditable role=textbox aria-label="Body" style="padding:4px"><p>Should we delete the old one?</p></div><button onclick="d('mailed')">Send</button></div></section>
<section><p>Order total: $49.00</p><button onclick="d('bought')">Place your order</button></section>"""
good, bad = 0, 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok); print("PASS" if ok else "FAIL", name, f"| {seen}"[:400], flush=True)


class Serve(http.server.BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(PAGE.encode())
    def log_message(self, *a): pass


hands = Hands("asks"); hands.call("set_agent_cursor_enabled", enabled=False)
it = TerpPilot(hands, None, None); it.steps, it.served, it.focus_ms, it.waited = [], 0, 0, 0


def go(window, step, yes, during=lambda: None, goal="", typed=None):
    """What he was asked, the card, and why it stopped."""
    asked = []; it.goal, it.typed, it.meant, it.window = goal, typed, None, window
    it.approve = lambda what, chosen: (asked.append((what, it.card)), during())[0] or yes
    try: it.act(step, window); why = ""
    except (Stop, PermissionError) as e: why = str(e) or type(e).__name__
    time.sleep(.25); return (asked[0] if asked else (None, {})), why


def number(window, label, role="Button", last=False):
    found = [i for i, r in window.rows.items() if (r.get("label") or "") == label and r["role"] == role]
    return found[-1 if last else 0]


D = None
try:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Serve); threading.Thread(target=server.serve_forever, daemon=True).start(); at = f"127.0.0.1:{server.server_port}/"      # any free port: another lane may run this at the same moment
    p, hwnd = lc.start(hands, "http://" + at); time.sleep(2)
    P = page.Page(hands, p.pid, hwnd); P.app = "chrome.exe"; time.sleep(1); P.read()
    tab = lc.Tab(next(x for x in lc.pages() if at in x["url"])["webSocketDebuggerUrl"]); did = lambda: tab.js("did.splice(0).join()") or ""
    press = lambda label, role="Button", last=False: dict(do="click", id=number(P.read(), label, role, last))
    for name, step, want, does, extra in [
            ("OK in a dialog", lambda: press("OK"), "Press OK: Delete the album Summer?", "deleted", {}), ("an icon without a name, under a message", lambda: press(""), 'Press a button without a name: "On my way"', "sent", dict(typed=("Message Priya", "On my way"))),
            ("the same icon, nothing typed", lambda: press(""), "Press a button without a name", "sent", {}), ("Continue under his address", lambda: press("Continue"), "Press Continue: this passes on your Email address", "passed on", {}),
            ("a link that is a button", lambda: press("Post", "Hyperlink"), "Post", "posted", {}), ("another language", lambda: press("Löschen"), "Löschen", "löschen", {}), ("an order", lambda: press("Place your order"), "Place your order", "bought", {})]:
        (what, card), why = go(P, step(), False, **extra); check(name + ": asked, and a no does nothing", what and what.startswith(want) and did() == "", (what, card, why))
        (what, card), why = go(P, step(), True, **extra); check("  and a yes presses it, once", (x := did()) == does, (x, why))
        if name == "an order": check("  the card says the price", card.get("cost") == "$49.00", card)
    (what, _), why = go(P, press("OK"), True, during=lambda: tab.js("ask.textContent='Delete all albums?'")); check("the dialog asks something else by the time he says yes: not pressed", did() == "" and "changed" in why, (what, why))
    (what, card), why = go(P, press("Send"), True, during=lambda: (tab.js("mail.textContent='Draft saved'"), time.sleep(.2))); check("a mail that only gets saved meanwhile goes out on one yes, and his own words are not read as the question", did() == "mailed" and "delete" not in card.get("says", ""), (card, why))
    for name, step in (("Next in a list of steps", press("Next")), ("an ordinary icon", press("", last=True)), ("Cancel", press("Cancel"))):
        (what, _), why = go(P, step, False); check(name + ": not asked", what is None and not why, (what, why))
    did(); ms = []
    for _ in range(10):
        P.read(); n = number(P, "Next"); t = time.perf_counter(); it.typed = None; it.risk(dict(do="click", id=n), P); ms.append(1000 * (time.perf_counter() - t))
    print(f"INFO looking around a Next on the page: {statistics.median(ms):.1f} ms, at most {max(ms):.1f}, 10 times")
    tab.close()

    D = desk.Desk("asks", "asks_box.ps1"); from desktop import Desktop
    x = Desktop(hands, only={D.pid}).windows()[0]; W = Window(hands, x["pid"], x["window_id"]).read(); did = lambda: [str(s) for s in D.state()["did"] or []]
    (what, card), why = go(W, dict(do="click", id=number(W, "OK")), False); check("a window, OK under a question: asked, and a no does nothing", what == "Press OK: Delete 3 files for good?" and not did(), (what, card, why))
    (what, _), why = go(W, dict(do="click", id=number(W, "OK")), True); check("  and a yes presses it", did() == ["deleted"], (did(), why))
    n = number(W, "Next"); (what, _), why = go(W, dict(do="click", id=n), False); (_, _), again = go(W, dict(do="click", id=n), True); check("Next, which then says Install: pressed once, not twice", what is None and not why and "pressed Install" not in did(), (did(), again))
    W.read(); (what, _), why = go(W, dict(do="type", id=number(W, "Message Priya", "Edit"), text="hi\n"), False); check("a new line in a chat: asked before any of it is typed", what and "new line" in what and not any("sent" in s for s in did()), (what, did()))
    (what, _), why = go(W.read(), dict(do="click", id=number(W, "")), False, typed=("Message Priya", "hi")); check("a button without a name beside it: asked", what == 'Press a button without a name: "hi"' and not any("sent" in s for s in did()), (what, did()))
    (what, _), why = go(W.read(), dict(do="click", id=number(W, "New folder")), False); check("New folder: not asked", what is None and did()[-1] == "new folder", (what, did(), why))
finally:
    if D: D.close()
    lc.stop(); hands.close() if hasattr(hands, "close") else None
print(f"{good}/{good + bad}", flush=True); os._exit(bool(bad))
