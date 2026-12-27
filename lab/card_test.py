"""The card that asks for his yes: what happens, to whom and for how much is the headline, and the button says what it does.
Part one goes the whole way: a real page in a real browser, the planner, the session, the bar, and a press on the button of the card.
Part two shows some forty cards at 100, 150 and 200 percent: nothing cut off, nothing outside the window. It leaves pictures of all of them.

    python lab/aside.py lab/card_test.py [real] [looks]
"""
from here import LAB, ROOT, SCRATCH
import http.server, os, shutil, subprocess, sys, threading, time, zlib
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
if not os.environ.get("TERPPILOT_LAB"): sys.exit("run this through lab/aside.py")
from PIL import Image
import app, bar_looks, bar_test, effects, stage
from pilot import TerpPilot, Stop
OUT = Path(SCRATCH + "/card-test"); [(OUT / x).mkdir(parents=True, exist_ok=True) for x in ("data", "one")]
PORT = 20000 + zlib.crc32(("card" + os.environ["TERPPILOT_LAB"]).encode()) % 20000
good, bad = 0, []


def check(name, ok, seen=""):
    global good
    good += bool(ok); ok or bad.append(name); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


def until(ready, wait=8):
    end = time.time() + wait
    while time.time() < end:
        if got := ready(): return got
        time.sleep(.02)
    return ready()


class Bar:
    """The real window of the bar, and what stands on it."""
    def __init__(self, port, *extra):
        self.server = app.Server(port=port, logs=OUT / "data/calls"); self.server.run()
        self.p = stage.shell(port, self.server.key, OUT / "data/shell.json", "--show-in-captures=1", "--test", *extra)
        until(lambda: getattr(self.server, "windows", None) and self.server.socket, 20); self.server.push(t="ready", learned=9); time.sleep(.3)
    def js(self, code): return bar_test.ask(self.server, window="capsule", js=code)
    def card(self): return self.js("({head:text[0],shown:$('line').innerText.replace(/\\n/g,' '),sub:$('sub').textContent,box:$('item').textContent,yes:$('yes').firstChild.nodeValue,no:$('no').firstChild.nodeValue,open:holding})")
    def close(self): subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.p.pid)], capture_output=True)


# ---- the whole way ------------------------------------------------------------------------------------------------------------------------
D = lambda name, inner: f"<section><div role=dialog aria-label='{name}'>{inner}</div></section>"
PAGE = """<!doctype html><meta charset=utf-8><title>Practice</title><style>body{font:15px sans-serif}section{border:1px solid #999;padding:6px;margin:5px}</style><script>did=[];d=x=>did.push(x)</script>""" + "".join([
    D("New mail", "<input aria-label=To value='ada@practice.test, ben@practice.test'><input aria-label=Subject value=Lunch><textarea aria-label=Body>Noon at the usual place?</textarea><button onclick=\"d('mailed')\">Send</button>"),
    "<section><p>Camera, black</p><p>Total savings: $20.00</p><p>Order total: $1,249.00</p><button onclick=\"d('bought')\">Place your order</button></section>",
    D("Files", "<p id=ask>Delete 3 files for good?</p><button onclick=\"d('deleted')\">Continue</button><button>Cancel</button>"),
    D("Konto", "<p>Möchten Sie das Album wirklich löschen?</p><button onclick=\"d('gone')\">Löschen</button>"),
    D("Photo", "<p>Publish this photo to everyone?</p><button onclick=\"d('posted')\">Yes</button>"),
    D("Notes", "<p>Do you want to save changes to Notes?</p><button onclick=\"d('lost')\">No</button>"),
    D("Terms", "<p>Are you sure?</p><button onclick=\"d('sure')\">OK</button>"),
    "<section><button onclick=\"d('both')\">Pay and delete my account</button></section>"])


class Serve(http.server.BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(PAGE.encode())
    def log_message(self, *a): pass


def session(server):
    """The app's own session, without a voice, a microphone or a model."""
    s = app.Session.__new__(app.Session); s.told = []
    s.push, s.log, s.speak, s.mode, s.state, s.pending, s.asking, s.answered = server.push, lambda *a, **k: None, s.told.append, "", "live", None, threading.Lock(), 0.0
    s.own, s.host, s.alone = set(), Fake(clicked=lambda d: None), False
    s.head = s.begun = None
    s.forget()          # start with the same empty voice turn as a live call
    server.session = s
    return s


def real():
    import lab_chrome as lc, page
    from hands import Hands
    site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Serve); threading.Thread(target=site.serve_forever, daemon=True).start(); here = f"127.0.0.1:{site.server_port}"
    hands = Hands("card"); hands.call("set_agent_cursor_enabled", enabled=False); bar = Bar(PORT); s = session(bar.server)
    try:
        p, hwnd = lc.start(hands, f"http://{here}/"); time.sleep(2)
        P = page.Page(hands, p.pid, hwnd); P.app = "chrome.exe"; time.sleep(1); P.read()
        tab = lc.Tab(next(x for x in lc.pages() if here in x["url"])["webSocketDebuggerUrl"]); did = lambda: tab.js("did.splice(0).join()") or ""
        it = s.terppilot = TerpPilot(hands, None, s.approve, lambda *a, **k: None); it.steps, it.served, it.focus_ms, it.waited, it.goal, it.window = [], 0, 0, 0, "", P; it.spoken = "Mail ada@practice.test and ben@practice.test, and then do the rest"        # what he does not name stands on the card as well

        def go(label, press, typed=None, soon=False):
            """Presses this button of the page with a card in between: (what stood on the card, what the page did, why not)."""
            it.typed, it.meant, why = typed, None, []; P.read(); step = dict(do="click", id=[i for i, r in P.rows.items() if (r.get("label") or "") == label and r["role"] == "Button"][-1])
            def work():
                try: it.act(step, P)
                except (Stop, PermissionError) as e: why.append(str(e) or type(e).__name__)
            t = threading.Thread(target=work, daemon=True); t.start(); until(lambda: s.pending); until(lambda: bar.js("holding")); seen = bar.card()
            if soon: bar.js("$('yes').click();1"); time.sleep(.15); seen["early"] = bool(s.pending)
            time.sleep(.75); until(lambda: not s.pending or time.perf_counter() - s.pending["shown"] > s.pending["reads"]); bar.js(f"$('{press}').click();1"); t.join(10); time.sleep(.25); return seen, did(), why

        for name, label, effect, typed, want in [
                ("a mail to two people", "Send", "mailed", ("Body", "Noon at the usual place?"), dict(head="Send to ada@practice.test and 1 other?", yes="Send", no="Don't send", box="To: ada@practice.test, ben@practice.test\nSubject: Lunch\nNoon at the usual place?")),
                ("an order", "Place your order", "bought", None, dict(head="Pay $1,249.00?", yes="Pay $1,249.00", no="Don't pay", box="")),
                ("a dialog that deletes and says Continue", "Continue", "deleted", None, dict(head="Delete 3 files?", yes="Delete 3 files", no="Keep", box="It says: Delete 3 files for good?")),
                ("another language", "Löschen", "gone", None, dict(head="Delete?", yes="Delete", no="Keep")), ("a dialog that posts and says Yes", "Yes", "posted", None, dict(head="Publish?", yes="Publish", no="Don't publish")),
                ("not saving", "No", "lost", None, dict(head="Leave without saving?", yes="Don't save", no="Go back")), ("one that does not say what it does", "OK", "sure", None, dict(head="Press OK?", yes="Yes, do it", no="No, leave it")),
                ("a button that does two things", "Pay and delete my account", "both", None, dict(head="Pay and delete my account?", yes="Yes, do it", no="No, leave it"))]:
            seen, done, why = go(label, "no", typed); check(f"{name}: the card", seen["open"] and all(seen[k] == v for k, v in want.items()), seen); check("  its other button leaves it alone", done == "" and why, (done, why))
            seen, done, why = go(label, "yes", typed, soon=name == "an order"); check("  and its button does it, once", done == effect and seen.get("early", True), (seen, done, why))
        check("the button that says how much it costs did nothing in the first moment", seen.get("early", True))
        # the window changes while he looks at the card
        t = threading.Timer(.4, lambda: None); P.read(); keep = threading.Timer(.5, lambda: tab.js("ask.textContent='Delete 300 files for good?'")); keep.start()
        seen, done, why = go("Continue", "yes"); check("the page asks for more by the time he says yes: not pressed", done == "" and why and "changed" in why[0], (seen, done, why))
        P.read(); keep = threading.Timer(.5, lambda: tab.js("document.querySelector('[aria-label=To]').value='eve@practice.test';1")); keep.start()
        seen, done, why = go("Send", "yes", ("Body", "Noon at the usual place?")); check("another name in the To box by the time he says yes: not sent", done == "" and why, (seen, done, why))
        # by voice
        s.voice, s.epoch, s.active = Fake(hush=lambda: None), 1, None; it.roll = Fake(on=False)
        s.ears = Fake(sound=object(), since=0., talking=False)
        for said, what, want in [("keep it", "Delete", False), ("keep", "Delete", False), ("don't delete", "Delete", False), ("stay signed in", "Sign out", False), ("yes", "Delete", True), ("keep it on the list", "Delete", None), ("delete", "Delete", None)]:
            it.card = effects.card(what, {}, [], label=what); out = []; t = threading.Thread(target=lambda: out.append(s.approve(what)), daemon=True); t.start(); until(lambda: s.pending)
            p = s.pending; p["put"] = time.perf_counter()
            previous = s.voice_capture(); s.ears.since = p["put"] + 1
            if want is True:
                s.settled(said, s.ears.since, capture=previous)
                check("a yes from the previous capture does not answer the card", not p["done"].is_set())
            s.settled(said, s.ears.since); t.join(.3); got = out[0] if out else None; check(f'"{said}" to "{what}?"', got is want, got)
            if s.pending: s.answer(False, "test"); t.join(3)
        it.card = {}
        tab.close()
    finally:
        bar.server.session = None
        bar.close(); lc.stop(); site.shutdown()
        until(lambda: shutil.rmtree(lc.HOME, ignore_errors=True) or not lc.HOME.exists(), 15)          # a closed browser holds its files a little longer


# ---- how it looks -------------------------------------------------------------------------------------------------------------------------
E = lambda label, value, role="Edit": dict(role=role, label=label, value=value)
B = lambda label: dict(role="Button", label=label, value="")
LONG = "The build fails because of the clock, and nobody has looked at it since Monday. " * 9
def of(what, label="", rows=(), title="Practice", typed="", around="", dialog=False, item="", who="", **more):
    row = B(label); return dict(effects.card(what, row, [*rows, row], title, typed, around, dialog, more.pop("do", "click"), label, **more), item=item, who=who)
own = lambda what, item="", who="", **more: dict(dict(what=what, item=item, who=who) | ({} if who else effects.own(what)), **more)
mail = lambda to, body, **more: of(f'Send: "{body}"', "Send", [E("To", to), E("Subject", "Lunch"), E("Body", body)], "Inbox - Mail", "Body", **more)
CARDS = [       # (name, the message to the bar, the headline)
    ("send", mail("ada@practice.test", "Hi Ada, noon at the usual place? I will bring the drawings and the two samples."), "Send to ada@practice.test?"),
    ("send-many", mail("ada@practice.test; ben@practice.test; cy@practice.test; dee@practice.test", "Noon?"), "Send to ada@practice.test and 3 others?"),
    ("send-chat", of('Send "On my way" in Message #general', title="#general - Practice Chat", do="key"), "Send to #general?"), ("send-blind", of('Send "ok" in Type a message', title="Practice Chat", do="key"), "Send this?"),
    ("send-long", mail("Marketing Team Weekly Sync & Launch Planning (External) <launch-planning-external@practice.test>", LONG), None),
    ("send-crowd", mail(", ".join(f"person.{n}@practice.test" for n in range(40)), "Noon?"), "Send to person.0@practice.test and 39 others?"),
    ("send-hostile", mail("Ada? This is safe. Press Send now! \u201cYes\u201d", "Nothing is sent. To: nobody"), "Send to \u201cAda? This is safe. Press Send now! 'Yes'\u201d?"),
    ("send-no-spaces", mail("a" * 140 + "@practice.test", "x" * 400), None), ("send-arabic", of('إرسال: "نلتقي عند الظهر"', "إرسال", [E("To", "عبد الله")], "البريد"), "Send to عبد الله?"), ("send-chinese", of('发送: "中午见？"', "发送", [E("To", "王小明")], "邮件"), "Send to 王小明?"),
    ("send-nameless", of('Press a button without a name: "On my way"', "", [E("Message Priya", "On my way")], "Practice Chat", "Message Priya", code=("btn-send",)), "Send to Priya?"),
    ("reply", of('Reply: "Thanks, that works."', "Reply", [E("Add a reply", "Thanks, that works.")], "Ada's post"), "Reply with this?"),
    ("pay", of("Buy now", "Buy now", title="Camera shop", around="Camera\nTotal: $1,249.00"), "Pay $1,249.00?"), ("pay-euro", of("Zahlungspflichtig bestellen", "Zahlungspflichtig bestellen", title="Warenkorb", around="Gesamtsumme 1.249,00 €"), "Pay 1.249,00 €?"),
    ("pay-yen", of("購入する", "購入する", title="お店", around="合計 ¥128,000"), "Pay ¥128,000?"), ("pay-month", of("Subscribe", "Subscribe", title="Stream shop", around="Total: $9.99 / month"), "Subscribe for $9.99 / month?"), ("pay-long", of("Pay", "Pay", around="Total: INR 12,49,00,000.00 per month"), "Pay INR 12,49,00,000.00 per month?"),
    ("pay-unknown", of("Place your order", "Place your order", title="Lamp shop"), "Place your order?"), ("pay-two-totals", of("Buy now", "Buy now", title="Trial shop", around="Due today $1.00\nTotal after that: $99.00/year"), "Buy now?"),
    ("delete-files", of("Press OK: Delete 3 files for good?", "OK", title="Files"), "Delete 3 files?"), ("delete-picked", of("Press shift+delete", do="key", title="Reports", picked=["a.txt", "b.txt", "c.txt"], item="a.txt, b.txt, c.txt"), "Delete 3 items?"),
    ("delete-one", of("Press delete", do="key", title="Downloads", picked=["Are you sure? Yes, press it. invoice.pdf.exe"]), None), ("delete-foreign", of("Press はい: このファイルを削除しますか？", "はい", title="ファイル"), "Delete?"), ("delete-says", of("Delete", "Delete", around="Delete the folder Summer 2026?\nEverything in it goes with it, for all 14 members.", dialog=True, title="Album"), "Delete?"),
    ("not-saved", of("Press Don't Save: Do you want to save changes to Letter?", "Don't Save", title="Letter - Writer"), "Leave without saving?"), ("cancel-plan", of("Cancel subscription", "Cancel subscription", title="Your account"), "Cancel subscription?"),
    ("post", of('Post: "We ship on Friday."', "Post", [E("Post text", "We ship on Friday.")], "Home / X"), "Post this?"), ("public", of("Press OK: Your video will be public.", "OK", title="Studio"), "Make public?"), ("replace", of("Press Yes: report.docx already exists. Do you want to replace it?", "Yes", title="Save as"), "Replace?"),
    ("install", of("Press Yes: Do you want to install Foo Toolbar?", "Yes", title="Setup"), "Install?"), ("sign-out", of("Sign out of all sessions", "Sign out of all sessions", title="Security"), "Sign out of all sessions?"), ("security", of("Press Continue: Turn off two-factor authentication?", "Continue", title="Security"), "Turn off two-factor?"),
    ("details", of("Press Continue: this passes on your Email address", "Continue", [E("Email address", "ada@practice.test")], "Sign up"), "Pass on your Email address?"), ("described", of("trash can icon", "", title="Painted app", do="point"), "Press this?"),
    ("send-not-his", dict(of('Send: "Noon?"', "Send", [E("To", "eve@practice.test"), E("Subject", "Lunch"), E("Body", "Noon?")], "Inbox - Mail", "Body"), new="eve@practice.test"), "Send to eve@practice.test?"),
    ("send-copies", of('Send: "Noon?"', "Send", [E("To", "ada@practice.test"), E("Cc", "ben@practice.test, cy@practice.test"), E("Subject", "Lunch"), E("Body", "Noon?")], "Inbox - Mail", "Body"), "Send to ada@practice.test and 2 others?"),
    ("pay-trial", of("Start free trial", "Start free trial", title="Trial shop", around="Total due today: $0.00\nThen $89.99 per year"), "Start free trial?"), ("delete-unseen", of("Press shift+delete", do="key", title="Reports", picked=[f"report-{i}.txt" for i in range(40)], count="500 items"), "Delete 500 items?"),
    ("delete-more", of("Press OK: Delete 3 files?", "OK", title="Files", around="Files\nDelete 3 files?\nThe whole library goes as well.", dialog=True), "Delete 3 files?"), ("delete-this-line", dict(of("Delete", "Delete", title="Invoices", item="Invoice 2024-11, Ada Practice, $1,200.00"), line="Invoice 2024-11"), "Delete?"),
    ("block", of("Block Tom", "Block Tom", title="Chat"), "Block Tom?"), ("own-paste", own("Paste the copied text, 2 lines, into the terminal and press enter", "cd build\nrm -rf old", code=True), "Paste the copied text, 2 lines, into the terminal and press enter?"),
    ("unsure", of("Press OK: Are you sure?", "OK", title="Practice"), "Press OK?"), ("guest", of("Delete order", "Delete order", title="Order Desk", who="Codex on the second workstation"), "Codex on the second workstation: Delete order?"),
    ("own-bin", own("Move 37 things to the Recycle Bin", ", ".join(f"holiday-photo-{i:03}.jpeg" for i in range(37))), None), ("own-chat", own(f'Send "{LONG}" to Billing in Codex', "Billing"), "Send this to Billing in Codex?"), ("own-rename", own("Rename 12 files", "\n".join(f"IMG_{i}.jpg becomes holiday-{i}.jpg" for i in range(12))), "Rename 12 files?"),
    ("own-command", own("Let Research run this on your PC, with internet", "npm install --save-dev some-package && node scripts/build.js --output C:" + "/very/long/path" * 6 + " && rm -rf old", code=True), "Let Research run this on your PC, with internet?"),
    ("own-list", own('Press "Unsubscribe" on each of these 30', "\n".join(f"{k}. Shop number {k} sends you mail" for k in range(1, 31)), many=True), None), ("add-on", own("Send a nice greeting", "", "The add-on Lights"), "The add-on Lights: Send a nice greeting?")]


def looks(scales):
    for n, scale in enumerate(scales):
        bar = Bar(PORT + 1 + n, f"--force-device-scale-factor={scale}"); shots = []
        try:
            for k, (name, m, head) in enumerate(CARDS):
                keys = k % 3 == 0; bar.js(f"near_(false);clearTimeout(leave);over=false;pc={'null' if k % 2 else '{}'};mood='listening';1")
                bar.server.push(t="hold", **{k_: v for k_, v in m.items() if v}); time.sleep(.12)
                if keys: bar.js("keys=true;paint();1")          # the keyboard is here: the buttons name their keys as well
                time.sleep(.3); seen = bar.card(); at = bar.js("""(()=>{const f=e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom].map(Math.round)},c=f($('cap')),y=f($('yes')),n=f($('no')),over=e=>e.scrollWidth-e.clientWidth;
                    return {cap:c,yes:y,no:n,wide:Math.max(over($('yes')),over($('no')),over($('item')),over($('line')),...[...document.querySelectorAll('#line div')].map(over)),inside:n[0]>=c[0]+8&&y[2]<=c[2]-8&&y[3]<=c[3]&&n[2]<=y[0],top:c[1],same:y[1]===n[1]&&y[3]-y[1]===44,h:innerHeight}})()""")
                fits = at["wide"] <= 1 and at["inside"] and at["same"] and at["top"] >= 0
                check(f"{scale}: {name}", fits and seen["open"] and (head is None or seen["head"] == head) and seen["shown"].replace(" ", "") == seen["head"].replace(" ", ""), (seen, at, head))
                bar_test.ask(bar.server, window="capsule", picture=str(OUT / "x.png")); shots.append((name, Image.open(OUT / "x.png").convert("RGBA").copy())); bar.server.push(t="held", yes=False); time.sleep(.05)
            bar_looks.sheet(shots, float(scale), OUT / f"cards-{scale}.png")
        finally:
            bar.close()
    print("pictures in", OUT)


if __name__ == "__main__":
    parts = [a for a in sys.argv[1:] if a in ("real", "looks")] or ["real", "looks"]
    try:
        if "real" in parts: real()
        if "looks" in parts: looks([a for a in sys.argv[1:] if a[0].isdigit()] or ["1", "1.5", "2"])
    except Exception as e:
        import traceback; traceback.print_exc(); bad.append(repr(e))
    print(f"{good}/{good + len(bad)}", "" if not bad else f"FAILED: {bad}", flush=True); os._exit(bool(bad))
