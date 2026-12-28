"""The page that a paired phone opens, src/ui/phone.html: what must never get into it, and that it and phones.py speak the same language. Then the page itself in a Chrome without a window,
against the real door on 127.0.0.1 with a made-up PC behind it. No model, no microphone, nothing on the screen.

    python lab/phonepage_test.py              all of it; without a Chrome the second half is left out, and a line says so
    python lab/phonepage_test.py read         only what needs no Chrome
"""
from here import LAB, ROOT, SCRATCH
import asyncio, http.client, io, json, os, re, shutil, socket, ssl, sys, tempfile, threading, time
from html.parser import HTMLParser
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import phones
HOME = Path(tempfile.mkdtemp(prefix="phonepage-", dir=SCRATCH)); began = time.time()
TEXT = phones.PAGE.read_text("utf-8")
YES = re.compile(r"(?i)\b(?:yes|allow|approve|accept|confirm|agree|ok|okay|sure|go ahead|do it|permit|grant|continue)\b")
NASTY = '<img src=x onerror="window.bad=1"><b>bold</b>'
UNREAD = {"/paired": {"name"}}          # sent for whoever looks at the answer; the page takes its name from /state
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


# ---- a made-up PC behind the real door --------------------------------------------
class Desk:
    """Stands where the PC is. A request runs until go is set or the phone stops it."""

    def __init__(self):
        from PIL import Image
        self.asked, self.asks, self.nos, self.heard, self.stops, self.yes = [], [], [], [], 0, True
        self.answer, self.go, self.halt, out = threading.Event(), threading.Event(), threading.Event(), io.BytesIO(); Image.new("RGB", (320, 200), "navy").save(out, "JPEG"); self.shot = out.getvalue(), NASTY
    def let(self, name, number): self.asked.append((name, number)); self.answer.wait(15); return self.yes
    def ask(self, text, name, job=None):
        self.asks.append((text, name)); self.halt.clear(); self.p.saw(dict(t="working", text=text))
        while not self.go.wait(.01):
            if self.halt.is_set(): return dict(status="stopped", say="")
        return dict(status="done", say=NASTY)
    def refuses(self, text): return ""
    def hears(self): return True
    def words(self, pcm): self.heard.append(len(pcm)); return "turn it down"
    def stop(self, job=None): self.stops += 1; self.halt.set()
    def no(self, of): self.nos.append(of); return True
    def picture(self): return self.shot
    def locked(self): return False
    def asking(self, of, what="Send it?", item="to Ada"): self.p.saw(dict(t="hold", of=of, what=what, item=item))


loop = asyncio.new_event_loop(); threading.Thread(target=loop.run_forever, daemon=True).start()
def run(x): return asyncio.run_coroutine_threadsafe(x, loop).result(15)


def until(f, most=8):
    end = time.time() + most
    while time.time() < end and not f(): time.sleep(.01)
    return f()


def opened(name):
    with socket.socket() as x: x.bind(("127.0.0.1", 0)); port = x.getsockname()[1]
    d = Desk(); d.p = p = phones.Phones(HOME / name, d, port=port, address=("127.0.0.1", "255.255.255.255")); run(p.open()); return p, d


# ---- what is found by reading ---------------------------------------------------------
class Page(HTMLParser):
    """The elements of the page, and what each button says."""

    def __init__(self, text): super().__init__(); self.all, self.buttons, self.open = [], [], None; self.feed(text)
    def handle_starttag(self, tag, attrs):
        a = dict(attrs); self.all.append((tag, a))
        if tag == "button": self.open = dict(ids=set(), says=[a.get("aria-label") or ""]); self.buttons.append(self.open)
        if self.open and a.get("id"): self.open["ids"].add(a["id"])
    def handle_endtag(self, tag): self.open = None if tag == "button" else self.open
    def handle_data(self, data): self.open and self.open["says"].append(data)


def parts(text):
    """The script without its comments, and a way to one top-level piece of it by how it begins. What belongs to a piece is on its line or set in below it."""
    script = "\n".join(re.findall(r"(?s)<script>(.*?)</script>", text)); script = re.sub(r"(?s)/\*.*?\*/|(?<=;) +// .*?$", "", script, flags=re.M); pieces = re.split(r"\n(?=\S)", script)
    return script, lambda *begins: "\n".join(x for b in begins for x in pieces if x.startswith(b))


def sends(script):
    """Every request the page can make: (method, path) and the fields it puts in, None where that cannot be read."""
    out, seen = {}, 0
    for m in re.finditer(r"\b(?:call\('(\w+)',|press\()'([^'?]+)(?:\?(\w+)=[-\d]*)?'(?:\+since)?(?:,(\{[^{}]*\}|[\w$]+(?:\([^()]*\))?(?:\.\w+)?))?", script):
        seen += 1; body = m[4] or ""; fields = set(re.findall(r"(?:^\{|,)\s*(\w+)(?=[:,}])", body)) if body.startswith("{") else set() if body in ("", "null") else {"raw"}
        out.setdefault((m[1] or "POST", m[2]), set()).update(fields | ({m[3]} if m[3] else set()))
    hidden = len(re.findall(r"\b(?:call|press)\(", script)) - len(re.findall(r"function (?:call|press)\(|call\('POST',path,body\)", script)) - seen
    return out, hidden


def takes():
    """The same from the other side, read from the routes of phones.py."""
    import inspect
    out = {}
    for way, do in (phones.Phones.WAYS | phones.Phones.STRANGERS).items():
        code = inspect.getsource(do); out[way] = set(re.findall(r"""(?:\bd|query|fields\([^()]*\)\))\.get\("(\w+)"\)""", code)) | ({"raw"} if "self.body(" in code else set())
    return out


def reads(script, piece):
    """What the page looks for in an answer, by path; the parts of a request on their own, because /state has them inside."""
    find = lambda what, where: set(re.findall(what, where)); job, work = piece("function take(", "function paint(", "function work(", "const ends="), piece("function work(")
    return {"/state": find(r"(?<![\w$.])(?:S|in_\.data)\.(\w+)", script) | find(r"\br\.data\.(\w+)", piece("async function news(")), "job": find(r"\bS\.job\.(\w+)", script) | find(r"\b[jo]\.(\w+)", job),
            "question": find(r"\bquestion(?:\|\|\{\}\))?\.(\w+)", script) | find(r"\bq\.(\w+)", work + piece("$('leave-it')")), "steps": find(r"\bs\.(\w+)", work), "/pair": find(r"\br\.data\.(\w+)", piece("$('pair').onsubmit")), "/paired": find(r"\br\.data\.(\w+)", piece("async function waitForYes(")),
            "/ask": find(r"\br\.data\.(\w+)", piece("async function ask(")), "/hear": find(r"\ba\.data\.(\w+)", piece("async function hear(")), "/no": find(r"\br\.(\w+)", piece("$('leave-it')"))}


def answers():
    """What the PC really sends, asked for once each, as the page would."""
    p, d = opened("answers"); jar, at, out = "", f"127.0.0.1:{p.port}", {}; d.answer.set(); tls = ssl.create_default_context(cafile=str(p.pem)); tls.verify_flags = ssl.VerifyFlags.VERIFY_X509_PARTIAL_CHAIN

    def post(path, method="POST", **body):
        nonlocal jar
        c = http.client.HTTPSConnection("127.0.0.1", p.port, timeout=10, context=tls); raw = body.pop("raw", None)
        c.request(method, path, raw or json.dumps(body), {"X-TerpPilot": "1", "Cookie": jar, "Origin": f"https://{at}", "Content-Type": "application/octet-stream" if raw else "application/json"}); r = c.getresponse(); jar = (r.headers.get("Set-Cookie") or jar).split(";")[0]; got = json.loads(r.read()); c.close()
        out.setdefault(path.split("?")[0], set()).update(got); return got
    ticket = post("/pair", code=p.pair()["code"], name="Pixel")["ticket"]; until(lambda: p.pairing.state != "waiting"); post("/paired", ticket=ticket); post("/ask", text="open my mail"); until(lambda: p.job and p.job.mine); p.saw(dict(t="step", text="Opened it", ok=True)); d.asking("q1")
    job = post("/state?since=-1", "GET")["job"]; post("/no", of="q1"); post("/hear", raw=b"\1\0" * 8000); d.go.set(); out |= dict(job=set(job), question=set(job["question"]), steps=set(job["steps"][0])); run(p.close()); return out


ENDS = {"done", "answer", "unproven", "unverified", "ask", "declined", "stopped"}           # what pilot.py gives, apart from what did not work


def faults(text, sent):
    """Everything in a page that must not be, as {what holds: what was found against it}. It gets the page as text, so that a broken one can be put to it as well."""
    page, (script, piece) = Page(text), parts(text); style = "\n".join(re.findall(r"(?s)<style>(.*?)</style>", text)); style = re.sub(r"(?s)/\*.*?\*/", "", style); ids = [a["id"] for _, a in page.all if a.get("id")]; out = {}
    out["what the PC sends goes in as text only"] = re.findall(r"\w*(?:innerHTML|outerHTML|insertAdjacentHTML|createContextualFragment|DOMParser|setHTML|srcdoc|document\.write|\beval\b|new Function|javascript:)\w*", text) + re.findall(r"set(?:Timeout|Interval)\(\s*['\"`]", script)
    out["the script makes no elements but plain ones, and no attributes but for screen readers"] = [x for x in re.findall(r"createElement(?:NS)?\(([^)]*)\)", script) if x not in ("'button'", "'li'")] + [x for x in re.findall(r"setAttribute\(([^,]*),", script) if not re.fullmatch(r"'aria-[a-z]+'", x)] + [x for x in re.findall(r"\.(?:src|href|action|formAction|srcset)=(?!=)([^;,)}]*)", script) if x != "url"]
    out["no address of anywhere else is in it"] = re.findall(r"(?i)\b(?:https?|wss?|ftp):[^\s'\"<]*|['\"(=]\s*//[\w.-]+[^\s'\"<]*|@import[^;]*|(?<!\w)url\([^)]*\)", re.sub(r"(?s)<!--.*?-->", "", text).replace(script, "") + script)
    out["nothing is loaded beside the page itself"] = [(t, k, a[k]) for t, a in page.all for k in ("src", "href", "action", "srcset", "data", "poster", "ping", "formaction", "http-equiv") if a.get(k) and a[k] != "data:,"]
    out["there is one way out to the PC, and all requests take it"] = re.findall(r"\bfetch\((?!path,)[^)]*\)|XMLHttpRequest|WebSocket|EventSource|sendBeacon|\bimport\b|importScripts|WebTransport|RTCPeer\w*|serviceWorker|window\.open|location(?:\.(?:href|assign|replace)\b|\s*=[^=]).{0,30}", script) + ["more than one fetch"] * (script.count("fetch(") != 1)
    out["no style or handler attributes: a strict policy must be enough"] = [(t, k) for t, a in page.all for k in a if k == "style" or k.startswith("on")]
    ways, hidden = sends(script); wanted = takes()
    out["each request can be read here"] = ["%d cannot" % hidden] * bool(hidden)
    out["the page asks for nothing that the PC does not have"] = sorted(set(ways) - set(wanted)); out["the PC has nothing that the page does not use"] = sorted(set(wanted) - set(ways))
    out["both name the fields of a request alike"] = [(w[1], sorted(ways[w] ^ wanted[w])) for w in ways if w in wanted and ways[w] != wanted[w]]
    known = reads(script, piece); out["the page reads nothing that the PC does not send"] = [(k, sorted(x)) for k in known if (x := known[k] - sent.get(k, set()) - {"why"})]
    out["the PC sends nothing that the page does not read"] = [(k, sorted(x)) for k in known if (x := sent.get(k, set()) - known[k] - {"why"} - UNREAD.get(k, set()))]
    used = set(re.findall(r"(?:\$|\bput|\bshow|\boff|\bgetElementById)\('([\w-]+)'", script)) | {x for group in re.findall(r"(?:\$\(|of)\[('[\w',-]+')\]", script) for x in re.findall(r"'([\w-]+)'", group) if group.startswith(("'stop'", "'load'"))} | set(re.findall(r"\bgo\('([\w-]+)'\)", script))
    out["each id in the script is in the page"] = sorted(used - set(ids)); out["no id is there twice"] = sorted({x for x in ids if ids.count(x) > 1})
    spoken = {x for _, a in page.all for k in ("for", "aria-labelledby", "aria-describedby", "aria-controls") for x in (a.get(k) or "").split()}; drawn = set(re.findall(r"#([\w-]+)", re.sub(r"\{[^{}]*\}", " ", style)))
    out["each id that a label or the style names is in the page"] = sorted((spoken | drawn) - set(ids)); out["and no id is there for nothing"] = sorted(set(ids) - used - spoken - drawn)
    made = {id: re.findall(r"'([^']*)'", what) for id, what in re.findall(r"\bput\('([\w-]+)',([^;]*)", script)}; label = {id: re.findall(r"'([^']*)'", what) for id, what in re.findall(r"\$\('([\w-]+)'\)\.setAttribute\('aria-label',([^;]*)", script)}
    says = [x.strip() for b in page.buttons for x in [" ".join(b["says"]), *(y for i in b["ids"] for y in made.get(i, []) + label.get(i, []))] if x.strip()]
    out["no button says yes"] = [x for x in says if YES.search(x)] + ["hardly any buttons were found"] * (len(says) < 12)
    question = re.search(r'(?s)<div id="question".*?</div>', text); inside = Page(question[0]) if question else None
    out["below a question there is one button, and it is the no"] = [] if inside and [" ".join(b["says"]).strip() for b in inside.buttons] == ["No, leave it"] and not [t for t, _ in inside.all if t in ("a", "input", "form", "select", "textarea")] else [question and question[0]]
    asks = [x for x in re.split(r"\n(?=\S)", script) if "'/no'" in x]; out["only that button answers, and only with which question it was"] = [] if len(asks) == 1 and asks[0].startswith("$('leave-it').onclick=") and ways.get(("POST", "/no")) == {"of"} else asks
    named = re.search(r"const ends=.*", script); named = set(re.findall(r"(\w+):\[", named[0])) if named else set(); out["each way a request can end has words of its own"] = sorted(ENDS - named)
    code = piece("function fromAddress("); begins = script.find("\ncode=fromAddress()"); out["the code is taken out of the address before anything is sent"] = [] if "history.replaceState(null,'',location.pathname)" in code and script.count("location.hash") == code.count("location.hash") and 0 < begins < script.rfind("listenToPc()") else [code]
    out["the code is written down nowhere"] = [x for x in re.findall(r"\bkeep\([^()]*\)|(?:session|local)Storage[^;}]*", script) if re.search(r"\bcode\b|\bc\b", x)]
    return out


BROKEN = [        # what somebody could do to the page, and the check that has to see it
    ("what the PC sends goes in as text only", "li.textContent=t;li", "li.innerHTML=t;li"), ("the script makes no elements but plain ones, and no attributes but for screen readers", "createElement('li')", "createElement('iframe')"),
    ("no address of anywhere else is in it", "system-ui,-apple-system,sans-serif;font-weight", "x;background:url(//fonts.example/a.png);font-weight"), ("nothing is loaded beside the page itself", '<link rel="icon" href="data:,">', '<link rel="stylesheet" href="look.css">'),
    ("there is one way out to the PC, and all requests take it", "hush();stopping=true", "hush();navigator.sendBeacon('/stop');stopping=true"), ("no style or handler attributes: a strict policy must be enough", '<div id="pane">', '<div id="pane" onclick="place()">'),
    ("each request can be read here", "await call('POST','/leave',{})", "await call('POST',way,{})"), ("the page asks for nothing that the PC does not have", "'/picture'", "'/photo'"), ("the PC has nothing that the page does not use", "await press('/stop',{of:S.job.id}", "await press('/ask',{text:S.job.id}"),
    ("each way a request can end has words of its own", "unverified:[", "unverified_:["), ("both name the fields of a request alike", "{code:c,name}", "{key:c,name}"), ("the page reads nothing that the PC does not send", "j.text||''", "j.words||''"), ("the PC sends nothing that the page does not read", "a.data.text", "a.data.heard"),
    ("each id in the script is in the page", 'id="hush"', 'id="hushed"'), ("no id is there twice", '<p id="item">', '<p id="what">'), ("each id that a label or the style names is in the page", 'aria-describedby="hint"', 'aria-describedby="hints"'), ("and no id is there for nothing", '<p id="taken">', '<p id="taken"><i id="left"></i>'),
    ("no button says yes", "'Telling your PC':'No, leave it'", "'Telling your PC':'Allow it'"), ("no button says yes", ">Close</button></dialog>\n<dialog", ">OK</button></dialog>\n<dialog"), ("below a question there is one button, and it is the no", ">No, leave it</button>", '>No, leave it</button><button type="button">Go on</button>'),
    ("only that button answers, and only with which question it was", "press('/no',{of:q.of}", "press('/no',{of:q.of,say}"), ("the code is taken out of the address before anything is sent", "if(location.hash)history.replaceState(null,'',location.pathname);", ""), ("the code is written down nowhere", "keep('name',name);wait", "keep('code',c);wait")]


def read():
    sent = answers(); found = faults(TEXT, sent)
    for name, wrong in found.items(): check(name, not wrong, wrong)
    for name, was, now in BROKEN:                # each of them has to be able to fail, or it says nothing
        check(f"a broken page is caught: {name}", TEXT.count(was) == 1 and faults(TEXT.replace(was, now), sent)[name], "nothing found" if TEXT.count(was) == 1 else f"{was} is there {TEXT.count(was)} times")
    check("and every check has such a page", set(found) == {x[0] for x in BROKEN}, set(found) ^ {x[0] for x in BROKEN})


# ---- the page itself --------------------------------------------------------------------
def alive():
    """A phone's way through it, from the code to the last press. Nothing here opens the microphone: what it would have heard is handed to the page."""
    try:
        from playwright.sync_api import Error, sync_playwright
        play = sync_playwright().start()
    except Exception as e: print(f"LOOK  Playwright does not start here ({type(e).__name__}), so the page itself was not tried"); return
    try: chrome = play.chromium.launch(channel="chrome", headless=True)
    except Error as e: print("LOOK  no Chrome here, so the page itself was not tried:", str(e).splitlines()[0][:120]); play.stop(); return
    p, d = opened("page"); at = f"https://127.0.0.1:{p.port}"; went, wrong = [], []; g = chrome.new_page(viewport=dict(width=390, height=780), has_touch=True, is_mobile=True, ignore_https_errors=True); g.set_default_timeout(6000)
    g.on("request", lambda r: went.append((r.method, r.url, r.post_data_buffer or b""))); g.on("pageerror", lambda e: wrong.append(str(e))); g.on("console", lambda m: m.type == "error" and "the server responded with a status of 401" not in m.text and wrong.append(m.text))
    g.add_init_script("window.mics=0;if(navigator.mediaDevices)navigator.mediaDevices.getUserMedia=()=>{mics++;return Promise.reject(new Error('not in a test'))}")
    see = lambda id: g.locator("#" + id).is_visible(); text = lambda id: g.locator("#" + id).inner_text()

    def comes(ok, most=6):
        """Looks at the page until it is like that. Playwright's own events come in while it waits."""
        end = time.time() + most
        while not (r := ok()) and time.time() < end: g.wait_for_timeout(20)
        return r
    buttons = lambda: [b.inner_text().strip() or b.get_attribute("aria-label") or "" for b in g.locator("button:visible").all()]

    # ---- pairing
    code = p.pair()["code"]; g.goto(at + "/#" + code); check("the code from the address: it asks only for a name", comes(lambda: see("pair-go")) and not see("code") and not p.phones, g.content()[-300:])
    kept = g.evaluate("JSON.stringify([location.href,document.body.innerText,{...localStorage},{...sessionStorage},[...document.querySelectorAll('input')].map(x=>x.value)])"); check("the code is not in the address bar, on the page or kept", g.url == at + "/" and code not in kept, kept)
    g.fill("#name", "Test phone"); g.click("#pair-go"); check("both show the same number", comes(lambda: see("three") and d.asked) and d.asked == [("Test phone", text("three"))], d.asked)
    check("the code went out once, to be paired", [(m, u) for m, u, b in went if code.encode() in b or code in u] == [("POST", at + "/pair")], went); check("while it waits it can only be cancelled", buttons() == ["Cancel"] and not p.phones, buttons())
    d.answer.set(); check("a yes on the PC lets it in", comes(lambda: see("text")) and "Paired" in text("tell") and [x["name"] for x in p.list()] == ["Test phone"], p.list())
    trail = g.evaluate("navigation.entries().map(x=>x.url)"); check("and the way back does not lead to the code", trail and not any(code in x for x in trail), trail)

    # ---- asking, and a question
    g.fill("#text", "send it to Ada"); g.click("#send"); check("what he types arrives, word for word", comes(lambda: d.asks) == [("send it to Ada", "Test phone")], d.asks); comes(lambda: see("stop"))
    p.saw(dict(t="step", text=NASTY, ok=True)); p.saw(dict(t="step", text="Pressed Send", ok=False)); d.asking("q1", "Send " + NASTY, NASTY); check("a question is shown", comes(lambda: see("question")), g.inner_text("#main"))
    check("steps and a question are only text, whatever is in them", g.locator("#steps li").all_inner_texts() == [NASTY, "Pressed Send (did not work)"] and text("what") == "Send " + NASTY and text("item") == NASTY and not g.evaluate("document.querySelectorAll('#main img,#main #job b').length||window.bad||0"), g.inner_html("#job"))
    got = buttons(); check("no button on the screen says yes now", "No, leave it" in got and not any(YES.search(x) for x in got), got)
    g.click("#leave-it"); g.wait_for_timeout(150); check("a tap in the first moment does not count: it was meant for something else", not d.nos and not [1 for _, u, _ in went if u.endswith("/no")] or g.evaluate("Date.now()-fresh[1]") > 750, d.nos)
    if not d.nos: g.wait_for_timeout(700); g.click("#leave-it")
    check('"No, leave it" says no to that question, once', comes(lambda: d.nos) == ["q1"] and [json.loads(b) for _, u, b in went if u.endswith("/no")] == [dict(of="q1")], (d.nos, went[-3:]))
    p.saw(dict(t="held")); check("then the question is gone", comes(lambda: not see("question")) and see("stop")); d.go.set(); check("the result is there, and only as text", comes(lambda: text("state") == "Done") and text("say") == NASTY and not g.evaluate("document.querySelectorAll('#main img').length||window.bad||0"), g.inner_html("#job"))

    # ---- stop, a picture, and what he says
    d.go.clear(); g.fill("#text", "a long one"); g.click("#send"); comes(lambda: len(d.asks) == 2 and see("stop") and p.job and p.job.mine); g.click("#stop"); check("Stop ends it", comes(lambda: text("state") == "Stopped") and d.stops == 1, (d.stops, text("state")))
    g.click("#show"); check("the window in front: the picture and its title", comes(lambda: see("look")) and text("title") == NASTY and g.evaluate("pic.img.naturalWidth") == 320 and not g.evaluate("window.bad||0"), g.inner_html("#look header")); g.click("#look-shut"); check("closed, it is gone from the page", comes(lambda: not see("look")) and not g.locator("#pane img").count())
    d.go.set(); g.evaluate("hear({count:48000,parts:[new Float32Array(24000).fill(.1),new Float32Array(24000).fill(.1)]},48000)"); check("a second of speech goes to the PC as 16000 samples, and what it heard is asked", comes(lambda: len(d.asks) == 3) and d.heard == [32000] and d.asks[2][0] == "turn it down", (d.heard, d.asks)); comes(lambda: text("state") == "Done")

    # ---- out, a no, and thrown out
    g.click("#more"); g.click("#unpair"); check("unpairing asks once, on the phone itself", see("sure-yes") and len(p.phones) == 1); g.click("#sure-yes"); check("unpaired: the PC has forgotten it, and the page starts anew", comes(lambda: see("pair-go")) and not p.phones and see("code") and not any("phone" in c["name"] for c in g.context.cookies()), p.list())
    d.yes = False; g.fill("#code", (lambda c: c[:5].lower() + "-" + c[5:])(p.pair()["code"])); g.click("#pair-go"); check("a no on the PC, with a code that was typed: it stays out, and says why", comes(lambda: see("pair-no")) and text("pair-no") == "The PC said no." and not p.phones and len(d.asked) == 2, (text("pair-no"), d.asked))
    d.yes = True; g.fill("#code", p.pair()["code"]); g.click("#pair-go"); comes(lambda: see("text")); g.reload(); check("paired again, it is still in after the page is loaded anew", comes(lambda: see("text")) and len(p.phones) == 1); p.remove(p.list()[0]["id"]); check("removed on the PC: the page says so at once", comes(lambda: see("pair-title")) and "not paired any more" in text("pair-title"), text("pair-title"))

    # ---- over all of it
    check("everything it loaded came from the PC", not [u for _, u, _ in went if not u.startswith((at + "/", "data:", f"blob:{at}/"))], [u for _, u, _ in went]); used = {(m, u[len(at):].split("?")[0]) for m, u, _ in went if u.startswith(at)}
    check("each way the PC has was used", used == {("GET", "/"), *phones.Phones.WAYS, *phones.Phones.STRANGERS}, used); check("no script broke, and the page keeps to its own strict policy", not wrong, wrong); check("the microphone was never asked for", g.evaluate("mics") == 0)
    chrome.close(); play.stop(); run(p.close())


try: read(); "read" in sys.argv[1:] or alive()
except Exception as e: import traceback; traceback.print_exc(); check("the test itself went through", False, e)
print(f"{good}/{good + bad} in {time.time() - began:.1f} s", flush=True)
shutil.rmtree(HOME, True); os._exit(bad > 0)
