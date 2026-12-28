"""The page "Last request": is what it shows exactly what the models got, and does nothing private get onto it or into the report.

    python lab/sent_test.py                                             through a real session, with a model server of its own. No window, no real model
    TERPPILOT_LAB=sent python lab/aside.py lab/sent_test.py window         the whole app: a practice page, a private window and a private site in a test Chrome, and the panel itself
    python lab/hidden.py session_stop                                    typed requests, a mistaken finish and the real Stop button, on two practice pages
    python lab/hidden.py session_chess                                   the same bar, a full game and Stop during a replay
    TERPPILOT_LAB=sent python lab/sent_test.py copy                        the copy button of the real panel, with a clipboard of its own: never his
"""
from here import SCRATCH
import json, os, re, shutil, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace as Fake
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:1800], flush=True)


class AfterStop(str):
    """Only this response may find the client already gone."""


class Model(BaseHTTPRequestHandler):
    """A model server that writes down every question exactly as it came over the wire."""
    protocol_version, got, says, wait = "HTTP/1.1", [], [], 0
    def log_message(self, *_): pass
    def do_POST(self):
        if not self.path.endswith("/chat/completions"): self.rfile.read(int(self.headers["Content-Length"] or 0)); self.send_response(404); self.send_header("Content-Length", "0"); return self.end_headers()
        last = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["messages"][-1]["content"]
        text = last if isinstance(last, str) else "".join(p.get("text", "") for p in last); picture = None if isinstance(last, str) else next((p["image_url"]["url"].partition(",")[2] for p in last if "image_url" in p), None)
        say = '{"do":"look"}'
        if not text.startswith("Warm up"): self.got.append((text, picture)); say = self.says.pop(0) if self.says else '{"do":"answer","say":"Fine."}'; say = say(text) if callable(say) else say; time.sleep(self.wait)
        if say == "DOWN": self.send_response(400); self.send_header("Content-Length", "2"); self.end_headers(); return self.wfile.write(b"{}")
        try:
            self.stream(say)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            if not isinstance(say, AfterStop): raise

    def stream(self, say):
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Connection", "close"); self.end_headers(); self.close_connection = True
        half = len(say) // 2
        for choices, more in (([dict(index=0, delta=dict(content=say[:half]), finish_reason=None)], {}), ([dict(index=0, delta=dict(content=say[half:]), finish_reason=None)], {}), ([dict(index=0, delta={}, finish_reason="stop")], {}), ([], dict(usage=dict(prompt_tokens=30000, completion_tokens=2, total_tokens=3)))):
            self.wfile.write(b"data: " + json.dumps(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=choices, **more)).encode() + b"\n\n")
        self.wfile.write(b"data: [DONE]\n\n")


def served():
    m = ThreadingHTTPServer(("127.0.0.1", 0), Model); threading.Thread(target=m.serve_forever, daemon=True).start(); return m.server_port
steps = lambda *s: "\n".join(json.dumps(x) for x in s)
flat = lambda v: json.dumps(v, ensure_ascii=False)


def counts():
    """Only logical model attempts during the task, even after the timeline fills."""
    import sent
    book = sent.Book()
    def ask(role="plan"):
        return book.ask(dict(use="local", model="private-name", to="", role=role, rules=1), "private-question", None, 0)
    book.begin("")
    for _ in range(sent.CALLS + 3): ask()
    book.begin("spoken request")
    ask("web")
    ask("other")
    book.over("spoken request", "stopped", "", 271)
    ask()                                     # still on the timeline, after it was over
    v = book.view()
    check("spoken read-ahead and all later attempts through Stop count, even past the detail limit", v["attempts"] == dict(planner=sent.CALLS + 3, other=2) and v["left"] == 6 and len(v["parts"]) == sent.CALLS, v["attempts"])
    check("the shareable summary only adds numbers", f"Task duration 271 ms. Planner attempts {sent.CALLS + 3}. Other model attempts 2." in v["report"] and "Details omitted for 6 additional calls." in v["report"] and "private-" not in v["report"], v["report"][:600])
    book.begin("without a model")
    book.over("without a model", "done", "", 0)
    ask("other")
    v = book.view()
    check("later work cannot turn a local shortcut into a model request", v["attempts"] == dict(planner=0, other=0) and v["parts"][0]["after"] and "Task duration 0 ms." in v["report"], v)
    book.begin("still working")
    for _ in range(sent.CALLS + 2): ask()
    book.list[-1].calls[-1].wall = cutoff = time.time() + 1        # even where many calls share the same tick
    book.forget(cutoff)
    check("after a partial Forget the retained calls are not claimed as an exact total", book.view()["attempts"] is None)
    book.forget()
    ask("other")
    check("Forget clears even the calls without details", book.view()["attempts"] == dict(planner=0, other=1) and book.view()["left"] == 0)


def rules():
    import soak_test as soak, app, parts, privacy, sent
    mind = dict(use="local", model="qwen3.8-27b-of-berta.gguf", address=f"http://127.0.0.1:{served()}/v1", context=200000, sees=True, effort="", extra={}); parts.where = lambda m: ("here", "127.0.0.1", int(m["address"].split(":")[2][:-3]))
    soak.how(); parts.NOW = parts.read("none"); parts.NOW["brain"], parts.NOW["thinker"] = dict(mind), dict(mind); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["lists", "privacy"]
    s = app.Session(soak.push, set(), soak.OUT / "data/calls"); s.desktop.current = lambda: None; ask = lambda text: soak.ask(s, text); book = sent.BOOK; view = book.view; time.sleep(.5); Model.got.clear()

    # exactly what went over the wire, and nothing that did not
    check("before the first request the page is empty, warming up is no request", view()["of"] == 0, view())
    counts()
    for i in range(30):
        Model.says[:] = [[steps(dict(do="remember", note=f"thing {i}"), dict(do="look")), '{"do":"answer","say":"Noted."}'], ['{"do":"think","needs":"nothing"}', "It depends on you."], []][i % 3]; ask(f"request number {i}")
        kept = [(c.text, c.picture) for c in book.list[-1].calls]
        if kept != Model.got[-len(kept):] or len(kept) != (2, 2, 1)[i % 3]: check(f"request {i}: the same as the server got", False, (kept, Model.got[-3:])); break
    else: check(f"30 requests, {len(Model.got)} questions: every one kept is letter for letter what the server got", len(Model.got) == 50, len(Model.got))
    check("only the last ten are kept", len(book.list) == sent.KEEP and view()["of"] == sent.KEEP and view(9)["goal"] == "request number 20" and view(99)["n"] == 9, view()["of"])
    v = view(2); a, step, b = v["parts"]; check("a request, in order: asked, the step, asked again", [x["kind"] for x in v["parts"]] == ["call", "step", "call"] and v["goal"] == "request number 27" and v["status"] == "answer" and v["say"] == "Noted.", v)
    check("what he wanted, in words", any(p["title"] == "What you asked" and p["lines"][0] == "request number 27" for p in a["sent"]), a["sent"]); check("and what the model wrote", b["got"] == ["Say: Noted."] and a["got"][-1] == "Look again", (a["got"], b["got"]))
    check("the times fit together", 0 <= a["at"] <= a["at"] + a["first"] <= a["at"] + a["ms"] <= b["at"] + 50 and b["at"] + b["ms"] <= v["ms"] + 50 and a["at"] <= step["at"], (a["at"], a["first"], a["ms"], step["at"], b["at"], v["ms"]))
    check("one request with two planner attempts", v["attempts"] == dict(planner=2, other=0), v["attempts"])
    v = view(1); check("a hard question: who was asked", [x["role"] for x in v["parts"]] == ["plan", "other"] and v["parts"][1]["got"] == ["It depends on you."] and v["parts"][0]["to"] == "", v)
    check("the thinker counts separately from the planner", v["attempts"] == dict(planner=1, other=1), v["attempts"])
    n = len(Model.got); ask("Add milk to my shopping list"); v = view(); check("done without a model: the page says that", v["goal"].startswith("Add milk") and not [x for x in v["parts"] if x["kind"] == "call"] and len(Model.got) == n and "No model was asked." in v["report"], v)
    Model.says[:] = ["DOWN"]; ask("something"); v = view(); check("no answer: which one, and why", v["status"] == "error" and v["parts"][-1]["wrong"], v)
    check("an unanswered planner request counts", v["attempts"]["planner"] >= 1 and f"Task duration {v['ms']} ms." in v["report"], v["attempts"])
    Model.wait = 1.5; r = soak.later(s, "a slow one"); time.sleep(.7); v = view(); check("while it is at work", v["live"] and v["goal"] == "a slow one" and v["parts"][0]["ms"] is None, v); s.stop(); r(10); Model.wait = 0; check("stopped", view()["status"] == "stopped", view())
    check("an in-flight planner attempt still counts after Stop", v["attempts"] == view()["attempts"] == dict(planner=1, other=0), view()["attempts"])

    # a window he began to speak at, then the request
    book.begin(""); early = book.ask(dict(use="local", model="m", to="", role="plan", rules=1), "He has just begun to say something.", None, 0); early.end = time.perf_counter(); time.sleep(.02); book.begin("close it"); book.over("close it", "done", "Closed.", 5)
    book.begin(""); one = book.ask(dict(use="local", model="m", to="", role="plan", rules=1), "He has just begun to say something.", None, 0); one.end = time.perf_counter(); time.sleep(.02); book.over("open it", "done", "Opened.", 5, time.perf_counter()); check("and when the words came into the same request", view()["goal"] == "open it" and view()["parts"][0]["ahead"] and view()["parts"][0]["at"] < 0, view()); book.list.pop()
    check("what was read ahead belongs to what he then said", view()["goal"] == "close it" and view()["parts"][0]["ahead"] and view()["parts"][0]["at"] < 0, view()); check("and is no request of its own", view(1)["goal"] == "a slow one")

    # secrets, and what is private by now
    Model.says[:] = [steps(dict(do="answer", say="I put Swordfish7 in the box."))]; ask("my password is Swordfish7. log in"); v = view(); check("a password he said is nowhere, also not in the model's answer", "Swordfish7" in Model.got[-1][0] and "wordfish7" not in flat(v), v)
    ask("what does Chase say about my card"); check("before: a site is there", "Chase" in flat(view())); privacy.names.path = soak.OUT / "private.txt"; privacy.names.add("chase.com"); v = view(); check("private from now on: gone from what is there already", "chase" not in flat(v).lower(), v); privacy.names.write([])
    pic = "iVBOR" + "A" * 400; w = lambda h, app, title, url="": Fake(at=dict(window_id=h), app=app, title=title, url=url)
    def windowed(h, goal, prompt, answer="click 4", title="Shop", url="https://shop.example/x", app_="chrome.exe"):
        s.terppilot.window, s.desktop.front, s.desktop.numbers = w(h, app_, title, url), h, {h: 1, 77: 2}; book.begin(goal); c = book.ask(dict(use="local", model="berta.gguf", to="Anthropic", role="plan", rules=9), prompt, pic, 1); c.out, c.first, c.end = [answer], time.perf_counter(), time.perf_counter()
        s.on_step("step", step=dict(do="click", id=4), name="Alpenrose", ok=True, ms=12); book.over(goal, "done", "Bought Alpenrose.", 40); s.terppilot.window = None; return view()
    PAGE = 'Goal: "press it"\n\nWindow: "Shop"\nAddress: "https://shop.example/x"\nVisible part, top to bottom:\n"Edelweiss"\n[4] button "Alpenrose"\nOpen windows:\n{"window":1,"app":"chrome.exe","title":"Shop","current":true}\n{"window":2,"app":"chrome.exe","title":"Enzian and more","tabs":{"3":"Arnika"}}'
    real, sent.veiled = sent.veiled, lambda h: h in (77, 88)
    v = windowed(66, "press it", PAGE); check("a window in words, with its picture", v["parts"][0]["picture"] == pic and v["parts"][0]["got"] == ['Click button "Alpenrose"'] and any("Edelweiss" in l for p in v["parts"][0]["sent"] for l in p["lines"]), v)
    check("another window that is a private one: neither its title nor its tabs", "chrome.exe, (private)" in flat(v) and not re.search("Enzian|Arnika", flat(v)), v)
    v = windowed(88, "press it", PAGE.replace("Enzian and more", "News")); check("a private window itself: no text, no picture, no step, no answer", v["parts"][0]["shut"] and not v["parts"][0]["picture"] and not re.search("Alpenrose|Edelweiss|shop.example|iVBOR", flat(v)) and v["parts"][0]["chars"] > 100, v)
    windowed(88, "press it", PAGE); one = book.list[-1].calls[0]; one.windows = {88: ("chrome.exe", "Shop", "")}, {}; two = book.ask(one.what, 'Problem: it is still there.\nSteps that already ran:\n{"do":"click","name":"Gentian"}', None, 1); two.windows, two.out = ({66: ("chrome.exe", "Shop", "")}, {}), ["It says Gentian."]
    check("the next question of that request, asked at a normal window: it tells what was done in the private one, so it stays away too", "Gentian" not in flat(view()), view())
    class Broken: numbers = property(lambda self: 1 / 0)
    d, s.desktop = s.desktop, Broken(); book.begin("go on"); c = book.ask(dict(use="local", model="m", to="", role="plan", rules=1), 'Window: "Gentian"', None, 0); book.over("go on", "done", "", 5); s.desktop = d
    check("a window that cannot be asked anything stops no request, and counts as private", c.text and view()["goal"] == "go on" and "Gentian" not in flat(view()), view())
    v = windowed(66, "press it", PAGE, title="Statement", url="https://my.bank.example/a"); privacy.names.add("bank.example"); v = view(); check("a site made private later, known by its address only", v["parts"][0]["shut"] and not re.search("Alpenrose|Edelweiss|iVBOR", flat(v)), v); privacy.names.write([])
    sent.veiled = real; check("a window that is gone before anybody looked counts as private", sent.veiled(int(1e9)) is True)

    import reader; says = lambda x: sent.marked(x, reader.PRIVATE)
    check("a private window says so in any language, a window without a name counts as one", all(map(says, ("News - Google Chrome (Incognito)", "News - Google Chrome (Inkognito)", "ニュース - Google Chrome（シークレット モード）", "Новости - Google Chrome (Режим инкогнито)", "News - [InPrivate] - Microsoft\u200b Edge", "News — Mozilla Firefox Private Browsing", "Новости — Mozilla Firefox Приватный просмотр", ""))))
    check("and these are none", not any(map(says, ("News (3) - Google Chrome", "How private browsing works - Google Chrome - Berta", "Inbox (5) - Work - Microsoft\u200b Edge", "Mozilla Firefox", "What is incognito? — Mozilla Firefox", "Inbox - Mozilla Thunderbird"))))

    # the report: two requests that differ in every word of his and in nothing else give the same report
    def told(x, n):
        book.forget(0); book.list.clear(); d = [f"{x}{i}" for i in range(n, n + 20)]; d = [f"C:\\{d[0]}.docx", f"https://{d[1]}.example/{d[2]}", *d]
        s.terppilot.window, s.desktop.front = w(66, d[2], d[3], d[1]), 66; book.begin(f"type {d[4]} in {d[0]}")
        c = book.ask(dict(use="local", model=d[0], to=d[1], role="plan", rules=9), f'Problem: these checks do not hold: "{d[5]}".\nWindow: "{d[6]}"\n[1] {d[7]} "{d[0]}"\n[2] button "{d[8]}" = "{d[1]}"\n' + flat(dict(window=1, app=d[9], title=d[10])), None, 0)
        c.out = [f'set 2 "{d[11]}"\n' + flat({"do": d[12], "x": d[13]}) + f'\nopen "{d[3]}"']; e = book.ask(dict(use="api", model=f"gpt-6.2-{d[14]}", to="", role="other", rules=9), d[15], pic, 0); e.wrong = RuntimeError(d[0])
        for kind, f in (("step", dict(text=f"Typed {d[16]}", ok=True, ms=3)), ("step", dict(text=d[17], ok=False, ms=3)), ("hold", dict(what=d[0])), ("answer", dict(yes=True, how=d[1])), ("away", dict(why=d[2]))): book.note(kind, f)
        def fails():                    # an exception with his words in its text, its cause, its values and its name
            try: privacy.names.write(type(d[5], (), {d[6]: d[7]})())
            except Exception as e: raise type(d[8], (ValueError,), {})(d[9], d[0]) from e
        try: fails()
        except Exception as x_: book.note("fault", dict(error=x_, why=d[10], code=d[11]))
        book.note("fault", dict(error=d[12], code=d[13]))
        book.told(d[18]); book.over(book.list[-1].goal, d[19], d[0], 9)
        r = book.list[-1]; r.at = c.at = c.first = c.end = e.at = e.end = r.over = 5.0; r.marks = [(5.0, *m[1:]) for m in r.marks]; return view()["report"]
    one, two = told("Berta", 10), told("Wilma", 40); check("a report holds nothing of his: other names, addresses, files, texts and errors, the same report", one == two and not re.search("(?i)berta|docx|example/", one), (one, two)); print("\n".join("     " + x for x in one.split("\n")))
    check("and says what helps", all(x in one for x in ("set, another step, open", "its proof did not hold", "1 button", "with a picture", "step: typed, worked", "waits for a yes", "local model", "gpt 6.2")), one)
    check("which TerpPilot it was, and the place where it went wrong", re.search(r"^TerpPilot \d+\.\d[\d.]*, one request\.", one, re.M) and re.search(r"why: ValueError < \w+ privacy\.write:\d+$", one, re.M), one)
    Model.says[:] = ['{"do":"click","id":4711}', '{"do":"answer","say":"I could not."}']; ask("press the Alpenrose"); why = re.findall(r"why: (.*)", view()["report"]); check("through the real session: a step that failed says where", len(why) == 1 and re.match(r"\w+ pilot\.\w+:\d+", why[0]), view()["report"])
    Model.says[:] = ["DOWN"] * 3; ask("the Alpenrose again"); lines = view()["report"].split("\n"); why = [x for x in lines if "why: " in x]; check("and a request that ended with an error says why, without a word of it", why and re.search(r"why: \w+ brain\.\w+:\d+", why[-1]) and lines[-1].endswith("ended: error") and "Alpenrose" not in "".join(lines), lines); print("\n".join("     " + x for x in why)); Model.says[:] = []
    pondered = s.think; s.think = lambda goal, *_: {}[goal]; Model.says[:] = ['{"do":"think","needs":"nothing"}']; ask("why is the Alpenrose red"); s.think = pondered; lines = view()["report"].split("\n"); check("one that broke off in app.py as well", re.search(r"why: KeyError app\.carry_out:\d+", "\n".join(lines)) and "Alpenrose" not in "".join(lines), lines)

    report_privacy()

    # forgetting, room, speed
    Model.says[:] = []; ask("the plumber is called Hedwig"); ask("Forget the last ten minutes"); check("forget the last ten minutes takes it, through the real session", "Hedwig" not in flat([view(i) for i in range(view()["of"])]) and not any(c for r in book.list for c in r.calls), [view(i) for i in range(view()["of"])])
    log = "".join(p.read_text("utf-8", "replace") for p in soak.OUT.rglob("*") if p.is_file() and p.name != "mode.json.log"); check("nothing of what was sent is in a file", "Goal:" not in log and "Alpenrose" not in log.replace("Clicked Alpenrose", ""), re.findall(".{80}Goal:.{80}", log)[:2])
    big = "x" * 3_000_000; book.begin("many pictures"); [book.ask(dict(use="local", model="m", to="", role="other", rules=1), "t", big, 0) for _ in range(70)]; size = sum(c.size for r in book.list for c in r.calls)
    v = view(); check("room: 24 million characters at most, the newest pictures stay, and it says what is missing", size <= sent.MOST and v["parts"][-1]["picture"] == big and not v["parts"][0]["picture"] and v["parts"][0]["pictured"] and v["left"] == 10, (size, v["left"]))
    book.begin("long texts"); [book.ask(dict(use="local", model="m", to="", role="other", rules=1), big, None, 0) for _ in range(7)]; book.begin("one more"); book.ask(dict(use="local", model="m", to="", role="other", rules=1), big[:2_999_990] , None, 0); check("texts alone cannot fill it either: the oldest request goes", [r.goal for r in book.list][-1] == "one more" and sum(c.size for r in book.list for c in r.calls) <= sent.MOST, [r.goal for r in book.list]); book.forget(0); book.list.clear()
    ask_, prompt = sent.watch(Fake(ask=lambda text, on_text=None, picture=None: dict(text="")), mind, "").ask, "word " * 10000; s.desktop.numbers = {h: h for h in range(1000, 1030)}; ask_(prompt); t = []
    for _ in range(500): a = time.perf_counter(); ask_(prompt); t.append(time.perf_counter() - a)
    ms = 1000 * sorted(t)[250]; check("it costs a question next to nothing", ms < 1, ms); print(f"     {ms:.3f} ms a question, the middle of 500")
    check("no thread died", not soak.died, soak.died); s.close()


PAGE = """<!doctype html><title>%s</title><h1>%s</h1><p>%s</p><label>Password <input type=password value="Rhododendron99"></label><button onclick="document.querySelector('h1').textContent+=' %s'">%s</button>"""
SITE = {"/shop": ("Practice shop", "Shop", "Edelweiss is on the shelf", "watered", "Water Alpenrose"), "/secret": ("Secret garden", "Garden", "Enzian grows in the dark", "picked", "Pick Arnika"), "/bank": ("Statement", "Account", "Balance 9981", "paid", "Pay Hedwig")}
HIS = "Edelweiss|Alpenrose|Secret garden|Enzian|Arnika|Statement|9981|Hedwig|Rhododendron"


def report_privacy():
    """A failed request with a custom deployment name, a local filename and a pasted query token."""
    import parts, sent
    from unittest.mock import patch

    def failed(account):
        setup = parts.read(said=dict(brain=dict(use="local", model=rf"C:\Models\team-{account}backup.gguf"),
                                     thinker=dict(use="api", maker="openai", model=f"gpt-4.{account}")))
        secret = f"Bearer fake-{account} account-{account}@example.invalid notes-{account}.txt"
        book = sent.Book()
        book.begin("read the notes")
        call = book.ask(dict(use="api", model=f"gpt-6.2?access_token={account}b", role="plan", to=secret, rules=42), secret, None, 0)
        call.out = [secret]
        call.wrong = RuntimeError("authentication failed " + secret)
        book.note("fault", dict(error=call.wrong, code=secret))
        book.over("read the notes", "error", secret, 3250)
        request = book.list[-1]
        request.at = call.at = 1.0
        call.first, call.end, request.over = 1.25, 4.0, 4.25
        request.marks = [(4.0, *m[1:]) for m in request.marks]
        with patch.object(parts, "shown", return_value=setup):
            return book.view()["report"]

    first, second = failed("194030271821"), failed("479357281627")
    check("a report never copies account numbers from models, paths, credentials or failed replies",
          first == second and not re.search(r"194030271821|Bearer|example\.invalid|\.txt|access_token", first))
    check("safe error categories and timings remain", all(x in first for x in ("why: RuntimeError", "it is signed out", "+0.25 s  its first word", "+3.25 s  ended: error")))
    for name, want in [(r"C:\cache\qwen3.8-27b-of-berta.gguf", "qwen 3.8 27b"), ("gpt-6.2-sol", "gpt 6.2 sol"),
                       ("claude-sonnet-5-6", "claude sonnet 5 6"), ("custom-token=27b", ""), ("qwen-27backup", "qwen")]:
        check("a report only describes recognized model labels", sent.model(dict(use="local", model=name)) == ("local model " + want).rstrip())


class Site(BaseHTTPRequestHandler):
    def log_message(self, *_): pass
    def do_GET(self): body = (PAGE % SITE.get(self.path, SITE["/shop"])).encode(); self.send_response(200); self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)


def panel(server):
    """The page in the panel's real window. js runs in it."""
    import bar_test
    js = lambda code: bar_test.ask(server, window="panel", js=code); end = time.time() + 30
    while not getattr(server, "windows", None) and time.time() < end: time.sleep(.05)
    server.push(t="shell", do="open-panel", page="last")
    while "panel" not in server.others.values() and time.time() < end: time.sleep(.1)
    time.sleep(.5); return js


def app_(name, only):
    """The app with its own windows and a model of our own."""
    import app, app_test, parts, pc, privacy, stage
    pc.playing, pc.volume = lambda: {}, lambda: None            # what he listens to is nobody's business
    home = Path(SCRATCH) / name; shutil.rmtree(home, ignore_errors=True); (home / "data").mkdir(parents=True); privacy.names = privacy.Names(home / "private.txt"); parts.FILE = home / "setup.toml"
    mind = dict(use="local", model="qwen3.8-27b", address=f"http://127.0.0.1:{served()}/v1", context=200000, sees=True, effort="", extra={}); parts.where = lambda m: ("here", "127.0.0.1", int(m["address"].split(":")[2][:-3]))
    parts.NOW = parts.read("none"); parts.NOW["brain"], parts.NOW["thinker"] = dict(mind), dict(mind); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["privacy"]
    server = app.Server(port=app_test.port(47690), only=only, logs=home / "data/calls"); server.run(); return home, server, stage.shell(server.port, server.key, home / "data/shell.json", "--show-in-captures=1", "--test")


def session(chess=False):
    """A single running session. Only the practice browser is a target. The bar gives
    the orders, with synthetic voice events for the final switch during chess."""
    import aside, ctypes, tempfile
    desk = ctypes.create_unicode_buffer(128)
    aside.u.GetThreadDesktop.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(aside.u.GetThreadDesktop(aside.k.GetCurrentThreadId()))
    if not (os.environ.get("TERPPILOT_LAB") and aside.u.GetUserObjectInformationW(handle, 2, desk, ctypes.sizeof(desk), None) and desk.value == aside.NAME):
        raise RuntimeError("Run this on a separate desktop with python lab/hidden.py session_stop")
    outside = []
    def local_only(event, args):
        if event in ("socket.connect", "socket.getaddrinfo", "socket.gethostbyname", "socket.sendto"):
            at = args[1] if event in ("socket.connect", "socket.sendto") else args[0]
            if (at[0] if isinstance(at, tuple) else at) not in ("127.0.0.1", "::1", "localhost", None, ""):
                outside.append(event)
                raise OSError("The practice session is local only")
    sys.addaudithook(local_only)
    class Practice(Site):
        def do_GET(self):
            if not chess or self.path not in ("/chess", "/again"): return super().do_GET()
            import session_board
            body = session_board.HTML.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with tempfile.TemporaryDirectory(dir=SCRATCH, prefix="session-", ignore_cleanup_errors=True) as folder, \
            ThreadingHTTPServer(("127.0.0.1", 0), Model) as model, ThreadingHTTPServer(("127.0.0.1", 0), Practice) as site:
        for http in (model, site):
            threading.Thread(target=http.serve_forever, daemon=True).start()
        home = Path(folder)
        setup = home / "setup.toml"
        setup.write_text(f'[brain]\nuse = "local"\nmodel = "qwen3.8-27b"\naddress = "http://127.0.0.1:{model.server_port}/v1"\ncontext = 200000\n[voice]\nuse = "none"\n[ears]\nuse = "off"\n[addons]\nuse = ["privacy"]\n', "utf-8")
        os.environ.update(TERPPILOT_SETUP=str(setup), TERPPILOT_DATA=folder, NO_PROXY="127.0.0.1,localhost")
        (home / "settings.json").write_text('{"news":false,"language":"en","silent":true}', "utf-8")
        (home / "learned").write_text("3", "utf-8")
        import app, bar_test, lab_chrome as chrome, pc, stage
        app.Session.rehearse = app.Session.watch_escape = lambda self: None
        pc.player.glance, pc.volume = lambda *a: {}, lambda: None
        chrome.HOME, chrome.PROFILE = home, str(home / "profile")
        origin = f"http://127.0.0.1:{site.server_port}"
        entered, release, returned = threading.Event(), threading.Event(), threading.Event()
        server = app.Server(port=chrome.port(), only=set(), logs=home / "calls")
        shell = tab = None

        def wait(what, test, seconds=20):
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                if test(): return
                time.sleep(.05)
            raise AssertionError(f"Timed out waiting for {what}: {results()}, {len(Model.got)} provider requests")

        def messages(kind):
            with server.seen.mutex:
                return [m for _, m in server.seen.queue if m.get("t") == kind]

        def results():
            return [m["status"] for m in messages("result")]

        def bar(code):
            return bar_test.ask(server, window="capsule", js=code)

        def type_in(text, *answers):
            if server.session is not s or Model.says:
                raise AssertionError("session replaced or earlier request did not use its planned responses")
            Model.says[:] = answers
            s.desktop.front = hwnd
            server.push(t="write")
            wait("the input", lambda: bar("typing && document.activeElement === $('box')") is True)
            bar_test.ask(server, window="capsule", keys=[dict(type="char", keyCode=c) for c in text])
            wait("the complete typed request", lambda: bar("$('box').value") == text)
            bar_test.ask(server, window="capsule", keys=[dict(type=k, keyCode="Enter") for k in ("keyDown", "char", "keyUp")])
            wait("the request from the bar", lambda: any(m.get("page") and m.get("text") == text for m in messages("type")))

        def button(label, start=0):
            # A correction may only contain what changed since the previous look.
            for text, _ in reversed(Model.got[start:]):
                found = re.findall(r'(?:\[|"id":)(\d+)(?:\] button "|,"role":"button","name":")' + re.escape(label), text)
                if found: return int(found[-1])
            raise AssertionError(f"No control for {label!r} in this task")

        def press(label, proof):
            def respond(text):
                return steps(dict(do="click", id=button(label)), dict(do="done", expect=[dict(shows=proof)], say="Done."))
            return respond

        def late(answer):
            def respond(text):
                reply = answer(text)
                entered.set()
                if not release.wait(20) or not messages("stopping"): return "DOWN"
                returned.set()
                return AfterStop(reply)
            return respond

        def play():
            import session_board as board
            from horizon_script import GAME
            def clicks(start):
                def square(name):
                    return lambda text: steps(dict(do="click", id=button("Square " + name, start)), dict(do="look"))
                return list(map(square, board.PRESSES))
            turns = clicks(len(Model.got))
            # The check really holds after three moves, but the game isn't over.
            turns.insert(6, steps(dict(do="done", expect=[dict(shows="Your turn")], say="Game over.")))
            # The last press proves mate on the board. No extra planner call should be needed to announce it.
            type_in(GAME, *turns)
            wait("checkmate", lambda: results() and not s.active, 90)
            board.verify(tab, stopped=False)
            check("34 presses and 33 plies to mate, despite a false finish",
                  results() == ["done"] and len(Model.got) == len(turns) == 35 and not Model.says
                  and "a move is not the end of the game" in Model.got[7][0], (results(), len(Model.got), len(Model.says)))
            tab.js("location.assign('/again')")
            wait("a new board", lambda: heading() == "Your turn")
            replay = clicks(len(Model.got))
            type_in("Play chess to the end", *replay[:board.STOP], late(replay[board.STOP]))
            return len(turns) + board.STOP + 1

        def switch_game():
            """No microphone or remote service. An old planner request stays open
            until the answer to a different spoken request has reached the bar."""
            import session_board as board
            tab.js("location.assign('/again')")
            wait("another practice game", lambda: heading() == "Your turn")
            s.ring_up = lambda sdp, voice, before: "offline"
            if s.open(None, None) != "offline" or s.state != "live":
                raise AssertionError("The practice call did not open")
            entered.clear(); release.clear(); returned.clear()
            start = len(Model.got)

            def square(name):
                return lambda text: steps(dict(do="click", id=button("Square " + name, start)), dict(do="look"))

            def pending_move(text):
                move = square(board.PRESSES[board.STOP])(text)
                entered.set()
                if not release.wait(20):
                    return "DOWN"
                returned.set()
                return AfterStop(move)

            type_in("Play chess to the end", *map(square, board.PRESSES[:board.STOP]), pending_move)
            wait("the held move", entered.is_set, 45)
            live = s.terppilot.live_task
            for words in ("Without cheating.", "Faster, bro."):
                s.on_voice("heard", dict(text=words, final=True))
            check("both directions change the active game without a waiting chip",
                  live is s.terppilot.live_task and live.fast and all(live.hints)
                  and s.jobs.empty() and bar("queue.childElementCount") == 0)
            count = len(Model.got)
            Model.says[:] = [steps(dict(do="answer", say="The practice clock reads 10 AM."))]
            question = "What time is it?"
            s.on_voice("heard", dict(text=question, final=True))
            s.on_voice("handoff", dict(id="clock", text=question, talk=[], at=time.perf_counter()))
            wait("the replacement answer while the old reply is blocked", lambda: len(results()) >= 5 and not s.active, 5)
            check("one spoken switch finishes before the stale move returns",
                  live.switched and not returned.is_set() and results()[3:] == ["stopped", "answer"]
                  and s.outcome[1] == question and s.jobs.empty() and bar("queue.childElementCount") == 0
                  and len(Model.got) == count + 1 and not Model.says, results())
            release.set()
            wait("the server returning the stale move", returned.is_set)
            board.verify(tab, stopped=True)

        try:
            server.run()
            chrome.PORT = chrome.port()
            first = origin + ("/chess" if chess else "/shop")
            browser, hwnd = chrome.start(Fake(call=lambda *a, **k: None), first)
            if not hwnd: raise AssertionError("No practice window")
            server.only.add(browser.pid)
            tab = chrome.Tab(next(p["webSocketDebuggerUrl"] for p in chrome.pages() if p["url"] == first))
            heading = lambda: tab.js("document.querySelector('h1')?.innerText")
            server.session = s = app.Session(server.push, server.only, server.logs)
            shell = stage.shell(server.port, server.key, home / "shell.json", "--test")
            if shell is None: raise AssertionError("The Electron shell is missing")
            wait("the capsule", lambda: server.socket and getattr(server, "windows", None))
            wait("the ready bar", lambda: bar("ready") is True)
            if chess:
                before_next = play()
            else:
                if heading() != "Shop": raise AssertionError("Bad initial page")
                type_in("water one", steps(dict(do="done", expect=[dict(shows="watered")], say="Already watered.")), press("Water Alpenrose", "watered"))
                wait("the corrected result", lambda: results() and not s.active)
                check("a false done is challenged, then exactly one click", results() == ["done"] and len(Model.got) == 2 and "watered" in Model.got[1][0] and "Already watered" not in messages("result")[0]["text"] and heading() == "Shop watered", (results(), heading()))
                type_in("water another one", late(press("Water Alpenrose", "watered")))
                before_next = 3
            wait("the delayed provider request", entered.is_set, 45 if chess else 20)
            wait("the active Stop button", lambda: bar("!$('main').hidden && !$('main').disabled && $('main').textContent === 'Stop'") is True)
            bar("$('main').click();1")
            wait("Stop from the bar", lambda: any(m.get("page") for m in messages("stop")) and messages("stopping"), 5)
            release.set()
            wait("the stopped result", lambda: returned.is_set() and len(results()) >= 2 and not s.active)
            if chess:
                import session_board
                session_board.verify(tab, stopped=True)
            check("the late click did not run", results() == ["done", "stopped"] and heading() == ("Your turn" if chess else "Shop watered"), (results(), heading()))
            tab.js("location.assign('/secret')")
            wait("the second practice page", lambda: heading() == "Garden")
            type_in("pick one", press("Pick Arnika", "picked"))
            wait("the next result", lambda: len(results()) >= 3 and not s.active)
            check("the same session accepts the next task once", server.session is s and results() == ["done", "stopped", "done"] and len(messages("stop")) == 1 and len(Model.got) == before_next + 1 and not Model.says and heading() == "Garden picked", (results(), heading(), len(Model.got)))
            if chess:
                switch_game()
            check("all requests stayed on this PC and the microphone stayed off", not outside and not messages("offer") and not messages("ear"), outside)
        finally:
            release.set()
            if shell and shell.poll() is None:
                server.push(t="shell", do="quit")
                try: shell.wait(5)
                except subprocess.TimeoutExpired: subprocess.run(["taskkill", "/F", "/T", "/PID", str(shell.pid)], capture_output=True, timeout=10)
            if tab: tab.close()
            chrome.stop()
            if server.session: server.session.close()
            site.shutdown(); model.shutdown()


def window():
    import app, bar_test, ctypes, hands, lab_chrome as chrome, native, privacy, sent
    web = ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=web.serve_forever, daemon=True).start(); at = f"http://127.0.0.1:{web.server_port}"; H = hands.Hands(); p, shop = chrome.start(H, at + "/shop"); shell = None

    def made():
        found = []; native.u.EnumWindows(native.PROC(lambda h, _: found.append(h) or True), 0); pid = native.w.DWORD()
        return [h for h in found if native.kind(h) in ("Chrome_WidgetWin_1", "MozillaWindowClass") and native.u.IsWindowVisible(native.w.HWND(h)) and (native.u.GetWindowThreadProcessId(native.w.HWND(h), ctypes.byref(pid)), pid.value == p.pid)[1]]
    try:
        subprocess.Popen([chrome.CH, "--user-data-dir=" + chrome.PROFILE, "--incognito", at + "/secret"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); end = time.time() + 20
        while len(made()) < 2 and time.time() < end: time.sleep(.1)
        dark = next(h for h in made() if h != shop); time.sleep(2); home, server, shell = app_("sent-window", {p.pid}); s = server.session = app.Session(server.push, server.only, server.logs); d = s.desktop; time.sleep(1); Model.got.clear()
        check("a private window is told from a normal one, by the window itself", sent.veiled(dark) is True and sent.veiled(shop) is False, (sent.veiled(dark), sent.veiled(shop)))
        press = lambda name: lambda text: steps(dict(do="click", id=int(re.search(r'\[(\d+)\] button "' + name, text)[1])), dict(do="done", say=f"Pressed {name}.", expect=[dict(shows="picked" if "Pick" in name else "watered")]))
        def ask(front, text, *says): d.front = front; Model.says[:] = says; n = len(Model.got); r = s.errand(text, 60); v = sent.BOOK.view(); print("     asked after", [x["at"] for x in v["parts"] if x["kind"] == "call"], "ms, done after", v["ms"]); return r, v, Model.got[n:]
        r, v, got = ask(shop, "water one", press("Water Alpenrose")); calls = [x for x in v["parts"] if x["kind"] == "call"]; told = flat(calls and calls[0]["sent"])
        check("a normal page: what was sent and what was done, in words", r["status"] == "done" and len(calls) == len(got) and "Edelweiss" in told and calls[0]["got"][0] == 'Click button "Water Alpenrose"' and any(x["kind"] == "step" and x["ok"] and x["ms"] is not None for x in v["parts"]), (r, v))
        check("the page's own password is nowhere", "Rhododendron" not in flat(v) + flat(got), v); check("the private window beside it was told to the model, and is not on the page", "Secret garden" in flat(got) and "Secret garden" not in flat(v), (flat(got)[-600:], told[-600:]))
        r, v, got = ask(dark, "pick one", press("Pick Arnika")); check("in the private window: it works as before", r["status"] == "done" and "Enzian" in flat(got), (r, got)); check("and nothing of it is on the page", v["parts"][0]["shut"] and v["goal"] == "pick one" and not re.search("Enzian|Arnika|Secret garden|Rhododendron", flat(v)), v)
        r, v, got = ask(shop, "what did you do", '{"do":"answer","say":"It is done."}'); check("nor in the next request, which was told about it", not re.search("Enzian|Arnika|Secret garden", flat(v)) and "Edelweiss" in flat(v), (flat(got)[:900], v))
        chrome.tab(at + "/bank", False); time.sleep(2); privacy.names.add("Statement"); r, v, got = ask(shop, "pay it", '{"do":"answer","say":"I cannot see it."}'); check("a site on his private list: neither sent nor shown", not re.search("9981|Hedwig", flat(got) + flat(v)), (got, v)); privacy.names.write([])
        check(f"{sum(len(q.calls) for q in sent.BOOK.list)} questions kept, as many as the server got, and letter for letter", [(c.text, c.picture) for q in sent.BOOK.list for c in q.calls] == Model.got, len(Model.got))

        js = panel(server); text = lambda: js("$('main').innerText"); shot = lambda name: bar_test.ask(server, window="panel", picture=str(home / f"{name}.png")); check("the panel shows the newest request", "pay it" in text() and "It runs on this PC, so nothing was sent out" in text(), text())
        js("[...document.querySelectorAll('button')].find(b=>b.textContent==='Earlier').click();1"); time.sleep(.5); js("[...document.querySelectorAll('button')].find(b=>b.textContent==='Earlier').click();1"); time.sleep(.5); check("Earlier: the private one, and it says why there is so little", "pick one" in text() and "A private window was in view" in text() and not re.search(HIS, text()), text()); shot("private")
        js("[...document.querySelectorAll('button')].find(b=>b.textContent==='Earlier').click();1"); time.sleep(.5); js("document.querySelectorAll('details').forEach(d=>d.open=true);1"); time.sleep(.2); check("and the first one, opened", "water one" in text() and "Edelweiss" in text() and 'Click button "Water Alpenrose"' in text() and "Secret garden" not in text(), text()); shot("first")
        js("document.execCommand=x=>(window.copied=x+': '+getSelection().toString()||document.activeElement.value,true);[...document.querySelectorAll('button')].find(b=>b.textContent==='Copy for a report').click();1"); time.sleep(.3); report = js("$('report').value")
        check("the report is shown, marked and nothing of his is in it", js("window.copied||''").startswith("copy: What I asked for") and not re.search(HIS + "|water one|127.0.0.1", report) and "step: clicked, worked" in report and "1 button" in report, report); shot("report")
        js("$('report').value='What I asked for (please write it here): mine';$('report').oninput();$('report').focus();1"); s.errand("what did you do", 20); time.sleep(1); check("what he writes in it stays, also when another request comes in between", js("$('report').value").endswith("mine"))
        check("nothing sticks out", js("$('main').scrollWidth<=$('main').clientWidth")); js("document.activeElement.blur();1"); s.errand("Forget the last ten minutes", 20); time.sleep(1); check("forget the last ten minutes: gone from the open page as well", not re.search(HIS + "|water one|pick one|pay it", text()), text())
        check("nothing of it goes through the queue that keeps everything", not [m for _, m in list(server.seen.queue) if m.get("t") == "sent" and "parts" in m])
        s.close()
    finally:
        shell and subprocess.run(["taskkill", "/F", "/T", "/PID", str(shell.pid)], capture_output=True); chrome.stop(); H.close(); shutil.rmtree(chrome.PROFILE, ignore_errors=True)


def copy():
    """Makes a window station with a clipboard of its own, and starts the rest in there. As in system_test.py."""
    import aside, ctypes as c, msvcrt
    from ctypes import wintypes as w
    k, u = c.WinDLL("kernel32"), c.WinDLL("user32"); u.CreateWindowStationW.restype = u.CreateDesktopW.restype = w.HANDLE; u.CreateDesktopW.argtypes = [w.LPCWSTR, c.c_void_p, c.c_void_p, w.DWORD, w.DWORD, c.c_void_p]
    aside.alone(2.4); st = u.CreateWindowStationW(None, 0, 0x37F, None); assert st and u.SetProcessWindowStation(w.HANDLE(st)) and station() != "WinSta0"
    assert u.CreateDesktopW("d", None, None, 0, 0x10000000, None); s, p = aside.Startup(), aside.Made(); s.cb, s.desktop, s.flags = c.sizeof(s), station() + "\\d", 0x100
    hs = [msvcrt.get_osfhandle(f.fileno()) for f in (sys.stdin, sys.stdout, sys.stderr)]; [k.SetHandleInformation(w.HANDLE(x), 1, 1) for x in hs]; s.i, s.o, s.e = hs
    assert k.CreateProcessW(None, c.create_unicode_buffer(subprocess.list2cmdline([sys.executable, "-u", __file__, "inner"])), None, None, True, 0x08000000, None, None, c.byref(s), c.byref(p))
    k.WaitForSingleObject(w.HANDLE(p.process), 90000); code = w.DWORD(); k.GetExitCodeProcess(w.HANDLE(p.process), c.byref(code)); check("the copy button, in a place with its own clipboard", code.value == 0, code.value)


def station():
    import ctypes as c
    from ctypes import wintypes as w
    u = c.WinDLL("user32"); u.GetProcessWindowStation.restype = w.HANDLE; n = w.DWORD(); b = c.create_unicode_buffer(200); u.GetUserObjectInformationW(w.HANDLE(u.GetProcessWindowStation()), 2, b, 400, c.byref(n)); return b.value


def inner():
    if station() == "WinSta0": return check("this is not his own clipboard", False)
    import ctypes as c, sent
    home, server, shell = app_("sent-copy", set())
    try:
        b = sent.BOOK; b.begin("buy Alpenrose"); b.over("buy Alpenrose", "done", "Bought.", 5); js = panel(server)
        feedback = js("$('main').querySelector('.b.go').click();[$('main').querySelector('.b.go').textContent,$('update').textContent,$('told').textContent].join('|')")
        check("only the report button says it was copied", feedback == "Copied|Update|Copied", feedback)
        time.sleep(.5)
        u, k = c.WinDLL("user32"), c.WinDLL("kernel32"); u.GetClipboardData.restype = k.GlobalLock.restype = c.c_void_p; k.GlobalLock.argtypes = [c.c_void_p]; end = time.time() + 5
        while not u.OpenClipboard(None) and time.time() < end: time.sleep(.05)
        h = u.GetClipboardData(13); got = c.wstring_at(k.GlobalLock(h)) if h else ""; u.CloseClipboard(); want = js("$('report').value")
        check("the clipboard has the visible report and version, without his words", got.replace("\r\n", "\n") == want and want.startswith("What I asked for") and f"TerpPilot {sent.release()}, one request." in want and "Alpenrose" not in got, (got, want))
    finally: shell and subprocess.run(["taskkill", "/F", "/T", "/PID", str(shell.pid)], capture_output=True)


if __name__ == "__main__":
    part = (sys.argv[1:] or ["rules"])[0]
    try: dict(rules=rules, window=window, session=session, chess=lambda: session(chess=True), copy=copy, inner=inner)[part]()
    except Exception: import traceback; traceback.print_exc(); check(f"{part} ran", False)
    if "soak_test" in sys.modules:
        sys.modules["soak_test"].clear_up()
        shutil.rmtree(sys.modules["soak_test"].OUT, ignore_errors=True)
    print(f"{good} good, {bad} bad", flush=True); os._exit(bool(bad))
