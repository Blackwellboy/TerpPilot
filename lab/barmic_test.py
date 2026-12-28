"""The bar's page alone, in a Chrome without a window, while something is missing: the microphone is blocked, held or silent, or the program itself still waits. Windows and the microphone are made up here; nothing is opened and nothing is heard.
    python lab/barmic_test.py [folder for pictures]"""
from here import ROOT
import os, re, sys, tomllib
from pathlib import Path
from playwright.sync_api import sync_playwright
good = bad = 0; PAGE = Path(ROOT) / "ui/capsule.html"; MAIN = (Path(ROOT) / "shell/main.js").read_text("utf-8"); ONLY = [x for x in sys.argv[1:] if len(x) == 2]; SHOTS = "".join(x for x in sys.argv[1:] if len(x) != 2)         # languages of src/languages/, then only their lines are looked at; and a folder for pictures
FAKE = """window.OUT=[];window.ASKED=[];window.STATUS='granted';window.WRONG='';
window.shell={typing:async()=>true,muted(){},on(){},front(){},settings:p=>ASKED.push(p),mic:async()=>STATUS};
window.WebSocket=class{constructor(){window.S=this;this.readyState=1;setTimeout(()=>this.onopen&&this.onopen({}),20)}send(x){typeof x==='string'&&OUT.push(JSON.parse(x))}close(){}};
navigator.mediaDevices.enumerateDevices=async()=>[{kind:'audioinput',deviceId:'default',label:'Desk',groupId:'1'}];
navigator.mediaDevices.getUserMedia=async()=>{if(WRONG)throw new DOMException('no',WRONG);const c=new AudioContext(),o=c.createOscillator(),g=c.createGain(),d=c.createMediaStreamDestination();window.LOUD=g.gain;g.gain.value=0;o.connect(g).connect(d);o.start();return d.stream};"""


def check(name, ok, more=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok); print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f"   {more}"), flush=True)


class Bar:
    def __init__(self, chrome, learned=3):
        self.p = chrome.new_page(viewport=dict(width=760, height=420), device_scale_factor=2); self.wrong = []; self.p.on("pageerror", lambda e: self.wrong.append(str(e)))
        self.p.add_init_script(FAKE); self.p.goto(PAGE.as_uri() + "?k=x"); self.p.wait_for_timeout(100); self.learned = learned
    def say(self, **m): self.p.evaluate("m=>S.onmessage({data:JSON.stringify(m)})", m); return self
    def ready(self, voice="local"): self.say(t="ready", learned=self.learned, voice=voice).say(t="key", name="Ctrl + Alt + J", write="Ctrl + Alt + K"); return self
    def js(self, code): return self.p.evaluate(code)
    def wait(self, code, ms=4000):
        try: self.p.wait_for_function(code, timeout=ms); return True
        except Exception: return False
    def seen(self): return self.js("[$('line').innerText.replace(/\\s+/g,' '),$('sub').textContent,$('main').offsetParent?$('main').textContent:'']")
    def whole(self):
        """Can all of it be read? The bar grows to its new width first, and a busy PC takes its time for that."""
        before = self.seen()
        fits = "$('line').offsetWidth>0&&[$('line'),$('sub'),...$('line').children].every(e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1)&&!$('line').innerText.includes('\\u2026')&&!$('line').classList.contains('more')"
        return bool(before[0]) and self.wait(fits) and self.seen() == before
    def later(self, s): self.js(f"last-={1000 * s};1"); self.p.wait_for_timeout(700)      # as if he had looked away that long
    def picture(self, name):
        self.p.wait_for_timeout(350)
        if SHOTS: self.p.evaluate("document.body.style.background='#8b98a8'"); self.p.screenshot(path=str(Path(SHOTS) / f"{name}.png")); self.p.evaluate("document.body.style.background=''")


def blocked(chrome):
    b = Bar(chrome).ready(); b.js("STATUS='denied';WRONG='NotAllowedError';1"); b.say(t="toggle"); b.wait("$('main').textContent==='Settings'"); b.picture("blocked"); got = b.seen()
    check("blocked by Windows: what, how to type instead, and a button to the settings", got == ["Windows blocked the microphone. Allow it in Settings, then try again.", "Or press Ctrl + Alt + K and type", "Settings"], got)
    check("all of it can be read without a mouse", b.whole(), b.seen()); b.later(60); check("it is still there a minute later", b.seen() == got, b.seen())
    check("a screen reader hears it, with the way to type", "Allow it in Settings" in (t := b.js("$('aloud').textContent")) and "Ctrl + Alt + K" in t, t)
    b.js("$('main').click()"); check("the button asks for that page by its name, and starts no call", b.js("OUT.filter(m=>m.t==='microphone').length+ASKED.length") == 1 and b.js("!pc&&!opening"), b.js("ASKED"))
    b.say(t="write"); b.p.wait_for_timeout(150); b.p.keyboard.press("Tab"); b.p.wait_for_timeout(50); check("with the keyboard alone: the box, then Tab to the button", b.js("document.activeElement.id+$('main').textContent") == "mainSettings", b.js("document.activeElement.id+$('main').textContent"))
    b.js("$('box').focus()"); b.p.keyboard.type("open YouTube"); check("once he has typed something it is Send", b.js("$('main').textContent") == "Send"); b.js("$('box').value='';write(false)")
    b.p.wait_for_timeout(1200); b.js("STATUS='granted';WRONG='';1"); check("allowed: it says so by itself, with the key that is his", b.wait("$('line').innerText.includes('allowed now')") and b.seen()[1:] == ["Press Ctrl + Alt + J and talk", "Talk"], b.seen()); b.picture("allowed")
    check("and the microphone did not open by itself", b.js("!pc&&!mic&&!opening")); b.say(t="toggle"); check("the key works then", b.wait("pc&&mic"), b.wrong); check("nothing went wrong in the page", not b.wrong, b.wrong); b.p.close()
    b = Bar(chrome).ready(); b.js("STATUS='denied';WRONG='NotAllowedError';1"); b.say(t="toggle"); b.wait("ill()"); b.js("full=true;1"); b.later(60); check("over a film it does not stay", b.js("$('wrap').hidden"), b.seen()); b.p.close()
    b = Bar(chrome).ready(); b.js("STATUS='denied';WRONG='NotAllowedError';1"); b.say(t="wait", phrase="Hey Terp"); b.wait("ill()"); b.p.wait_for_timeout(400); check("waiting for his start phrase and blocked: the same line and the same button", b.seen()[2] == "Settings" and b.whole(), b.seen())
    b.wait("barred"); b.js("STATUS='granted';WRONG='';1"); check("and allowed again it waits for the phrase again, as he had chosen", b.wait("waiting", 8000), b.seen()); b.p.close()


def held(chrome):
    b = Bar(chrome).ready(); b.js("WRONG='NotReadableError';1"); b.say(t="toggle"); b.wait("ill()"); b.later(60); got = b.seen(); b.picture("held")
    check("another program holds it: it stays, and the button tries again", got == ["Another program holds the microphone. Close it, then try again.", "Or press Ctrl + Alt + K and type", "Talk"] and b.whole(), got)
    b.js("STATUS='denied';1"); check("it was Windows after all: then it says that", b.wait("$('main').textContent==='Settings'") and b.seen()[0].startswith("Windows blocked"), b.seen()); b.p.close()


def silent(chrome):
    b = Bar(chrome).ready(); b.say(t="toggle"); b.wait("mic"); b.say(t="answer"); check("a call with a microphone that gives not one bit of sound", b.wait("$('line').innerText.startsWith('Your microphone is silent')", 20000), b.seen()); b.picture("silent")
    b.later(60); got = b.seen(); check("it stays, all of it can be read, and the button opens the sound settings", got[2] == "Settings" and b.whole(), (got, b.js("[$('line').scrollWidth,$('line').clientWidth]"))); b.js("$('main').click()"); check("by its name, and the call goes on", b.js("ASKED") == ["sound"] and b.js("!!pc"), b.js("ASKED"))
    b.js("LOUD.value=.5;1"); check("the first sound takes it away", b.wait("!$('line').innerText.startsWith('Your microphone is silent')"), b.seen())
    b.js("OUT.length=0;const was=navigator.mediaDevices.enumerateDevices;navigator.mediaDevices.enumerateDevices=async()=>[{kind:'audioinput',deviceId:'default',label:'Headset',groupId:'2'}];changed();1"); b.p.wait_for_timeout(1200); b.js("LOUD.value=.5;1")
    check("another microphone in the middle of a call: the program still hears when he talks", b.wait("OUT.some(m=>m.t==='ear'&&m.on)"), b.js("OUT")); check("nothing went wrong in the page", not b.wrong, b.wrong); b.p.close()


def waiting(chrome):
    b = Bar(chrome); why = dict(t="broken", head="Sign in to Claude", why="Once, in its own window. Then I start", waiting=True, fix="claude"); b.js("window.READ=0;new MutationObserver(()=>READ++).observe($('aloud'),{childList:true});1")
    for _ in range(3): b.say(**why); b.p.wait_for_timeout(1700)
    check("the program says every few seconds what it waits for: a screen reader reads it once", b.js("READ") == 1 and "Sign in to Claude" in b.js("$('aloud').textContent"), b.js("READ")); check("and the button is there", b.seen() == ["Sign in to Claude", "Once, in its own window. Then I start", "Sign in"], b.seen())
    b.say(**dict(why, head="Sign in to ChatGPT", fix="chatgpt")); b.p.wait_for_timeout(500); check("something else is read, and shown", b.js("READ") == 2 and b.seen()[0] == "Sign in to ChatGPT", b.seen())
    b.say(t="warming"); b.p.wait_for_timeout(200); check("signed in, and the rest starts: no button to sign in once more", b.seen()[0] == "Waking up" and b.seen()[2] != "Sign in" and b.js("!fix"), b.seen()); b.p.close()


def refused(chrome):
    why = dict(t="failed", why="Sign in to ChatGPT to talk. Or press Ctrl + Alt + K and type", fix="chatgpt")
    b = Bar(chrome).ready("chatgpt").say(**why); b.later(60); check("the voice needs a sign-in: it stays, with the button", b.seen()[2] == "Sign in" and "to talk" in b.seen()[0], b.seen()); b.picture("refused")
    b.say(**dict(why, why="Talking needs Codex. Quit me and run install.cmd, or pick another voice in Settings. Or press Ctrl + Alt + K and type")); b.p.wait_for_timeout(400); check("a longer one is there to its end, without a mouse", b.seen()[0].endswith("and type") and b.whole(), b.seen())
    b.say(t="job", text="open YouTube").say(t="result", status="done", text="Done: YouTube is open", ms=900); b.later(60); check("he goes on typing: what was done does not stand there for good", b.seen()[0] == "Terp" and b.seen()[2] == "Talk", b.seen()); b.p.close()
    b = Bar(chrome).ready("chatgpt").say(**why); b.js("full=true;1"); b.later(60); check("over a film it goes away", b.js("$('wrap').hidden"), b.seen()); b.p.close()
    b = Bar(chrome).ready("chatgpt").say(**why).say(t="silent", on=True, text="Silent from now on"); b.later(60); check("with Silent nobody needs that sign-in", b.seen()[0] == "Silent" and b.seen()[2] == "Type", b.seen()); check("nothing went wrong in the page", not b.wrong, b.wrong); b.p.close()


def early(chrome):
    b = Bar(chrome); b.say(t="warming").say(t="toggle"); b.picture("early"); check("the key while it wakes up: it says that the press counts", b.seen()[:2] == ["Waking up", "I start as soon as I am ready"] and b.whole(), b.seen())
    b.ready(); check("and the call begins once it is ready", b.wait("pc&&mic"), b.wrong); b.p.close()
    b = Bar(chrome); b.say(t="warming").say(t="toggle").say(t="toggle"); check("pressed twice: it does not", b.seen()[1] == "", b.seen()); b.ready(); b.p.wait_for_timeout(600); check("the microphone stays closed", b.js("!pc&&!mic&&!opening")); b.p.close()
    for name, code in (("half a minute later", "const real=performance.now.bind(performance);performance.now=()=>real()+31000;1"), ("after it could not start", "S.onmessage({data:JSON.stringify({t:'broken',why:'Sign in',waiting:true})});1")):
        b = Bar(chrome); b.say(t="warming").say(t="toggle"); b.js(code); b.p.wait_for_timeout(300); b.ready(); b.p.wait_for_timeout(600); check(f"{name} nobody expects an open microphone any more", b.js("!pc&&!mic&&!opening"), b.seen()); b.p.close()
    b = Bar(chrome); b.say(t="warming").say(t="toggle"); b.say(t="ready", learned=3, voice="local", shut=True); b.p.wait_for_timeout(600); check("he locked the PC meanwhile: it stays closed", b.js("!pc&&!mic&&!opening")); b.p.close()
    b = Bar(chrome); b.say(t="warming").say(t="toggle").say(t="silent", on=True); b.ready(); b.p.wait_for_timeout(600); check("Silent was switched on meanwhile: it stays closed", b.js("!pc&&!mic&&!opening")); b.p.close()
    b = Bar(chrome); b.say(t="warming").say(t="toggle").say(t="write"); b.p.keyboard.type("open"); b.ready(); b.p.wait_for_timeout(600); check("he began to type instead: it stays closed", b.js("!pc&&!mic&&!opening&&typing"), b.seen()); b.p.close()
    b = Bar(chrome); b.say(t="warming").say(t="toggle"); b.js("const real=performance.now.bind(performance);performance.now=()=>real()+31000;ready=true;1"); b.p.wait_for_timeout(400); check("the PC slept in between and is ready at once: it stays closed", b.js("!pc&&!mic&&!opening&&!soon")); b.p.close()
    b = Bar(chrome); b.say(t="warming").say(t="toggle").ready("none"); check("without a voice it opens the box to type in", b.wait("typing") and b.js("!mic"), b.seen()); check("nothing went wrong in the page", not b.wrong, b.wrong); b.p.close()


def stuck(chrome):
    """Before the sign-in, or without a key, with the keyboard alone."""
    why = dict(t="broken", head="Sign in to Claude", why="Once, in its own window. Then I start", waiting=True, fix="claude"); keys = dict(t="key", name="Ctrl + Alt + J", write="Ctrl + Alt + K"); aloud = "$('aloud').textContent"
    b = Bar(chrome).say(**keys).say(t="warming").say(**why); b.p.wait_for_timeout(500); b.say(t="toggle"); b.p.wait_for_timeout(500); b.picture("sign-in-first")
    check("the call key before the sign-in: it says so, and how to get to the button", b.seen() == ["Sign in first", "Press Ctrl + Alt + K, then Tab and Enter", "Sign in"] and b.whole(), b.seen()); check("a screen reader hears that", b.js(aloud) == "Sign in first. Press Ctrl + Alt + K, then Tab and Enter", b.js(aloud))
    b.say(**why); check("the program says again what it waits for: the way to the button still stands there", b.seen()[0] == "Sign in first", b.seen()); check("a call does not begin", b.js("!pc&&!mic&&!opening&&!soon"))
    check("after a moment what it waits for is back", b.wait("text[0]==='Sign in to Claude'", 10000) and b.seen()[1:] == [why["why"], "Sign in"], b.seen())
    b.say(t="toggle").say(**dict(why, why="Finish it in its window")); check("something new to say does not wait for that", b.seen()[:2] == ["Sign in to Claude", "Finish it in its window"], b.seen()); b.say(**why)
    b.say(t="write"); b.p.wait_for_timeout(150); b.p.keyboard.type("open YouTube"); b.p.keyboard.press("Enter"); b.p.wait_for_timeout(100); told = b.js("$('told').innerText")
    check("Enter before the sign-in: no word of a moment", "Sign in first" in told and "Press Tab, then Enter" in told and "moment" not in told and b.js("$('box').value") == "open YouTube", told)
    b.p.keyboard.press("Tab"); b.p.wait_for_timeout(50); b.p.keyboard.press("Enter"); check("and that way leads to the sign-in", b.js("OUT.filter(m=>m.t==='signin').map(m=>m.who).join()") == "claude", b.js("OUT")); check("what he wrote is not sent, and still there", b.js("$('box').value") == "open YouTube" and not b.js("OUT.some(m=>m.t==='type')"))
    b.ready(); b.p.wait_for_timeout(100); check("signed in: one Enter sends it", b.js("$('main').textContent") == "Send"); b.p.close()
    b = Bar(chrome).say(**keys).say(t="broken", head="Your key is missing", why="Click New there, name it SOME_NAME", waiting=True, fix="key").say(t="toggle"); b.p.wait_for_timeout(350); check("without a key the same", b.seen() == ["Set your key first", "Press Ctrl + Alt + K, then Tab and Enter", "Set key"] and b.whole(), b.seen())
    b.say(t="write"); b.p.wait_for_timeout(150); b.p.keyboard.press("Tab"); b.p.wait_for_timeout(50); b.p.keyboard.press("Enter"); check("  and the way is right", b.js("OUT.filter(m=>m.t==='signin').map(m=>m.who).join()") == "key", b.js("OUT")); b.p.close()
    b = Bar(chrome).say(**keys).say(t="broken", head="Waiting for Ollama", why="Start Ollama, or pick another model", waiting=True).say(t="toggle"); b.p.wait_for_timeout(350); check("waiting for his model: the way to the settings", b.seen() == ["Waiting for Ollama", "For Settings, press Ctrl + Alt + K, then Tab and Enter", "Settings"] and b.whole(), b.seen())
    b.js("full=true;paint()"); check("over a film the key is answered as well", not b.js("$('wrap').hidden")); check("  and then the bar is gone again", b.wait("$('wrap').hidden", 10000), b.seen()); check("nothing went wrong in the page", not b.wrong, b.wrong); b.p.close()
    b = Bar(chrome).say(t="key", name="", write="").say(**why).say(t="toggle"); check("both keys belong to other programs: nothing is promised", b.seen() == ["Sign in first", why["why"], "Sign in"], b.seen()); b.p.close()


def twice(chrome):
    """A click too many on a button that is another one by then."""
    b = Bar(chrome).ready(); hit = lambda *n: [b.js(f"$('main').dispatchEvent(new MouseEvent('click',{{detail:{k},bubbles:true}}))") for k in n]; sent = lambda t: b.js(f"OUT.filter(m=>m.t==='{t}').length")
    b.say(t="job", text="open YouTube"); hit(1); b.say(t="result", status="stopped", text="Stopped", ms=900); was = b.seen()[2]; hit(2); b.p.wait_for_timeout(200)
    check("the second click on Stop is not for the Talk that stands there by then", was == "Talk" and sent("stop") == 1 and b.js("!pc&&!opening&&!mic"), (was, b.js("OUT")))
    b.say(t="job", text="open YouTube"); hit(1, 2); check("while it still is Stop each of them counts", sent("stop") == 3, sent("stop")); b.say(t="result", status="stopped", text="Stopped", ms=900)
    b.say(t="write"); b.p.wait_for_timeout(750); b.p.keyboard.type("open YouTube"); hit(1); b.say(t="job", text="open YouTube"); hit(2); check("a double click on Send does not stop what it sent", sent("type") == 1 and sent("stop") == 3, b.js("OUT")); b.say(t="result", status="stopped", text="Stopped", ms=900)
    b.say(t="job", text="open YouTube"); b.js("$('main').focus()"); b.p.keyboard.down("Enter"); b.say(t="result", status="stopped", text="Stopped", ms=900); b.p.keyboard.down("Enter"); b.p.wait_for_timeout(200); check("nor does an Enter that is held on Stop begin a call", sent("stop") == 4 and b.js("!pc&&!opening&&!mic"), sent("stop")); b.p.keyboard.up("Enter")
    b.p.wait_for_timeout(750); hit(1); check("and a click of its own does", b.wait("pc&&mic"), b.wrong); b.p.close()


def reader(chrome):
    """What a screen reader is told, and how often."""
    b = Bar(chrome, 0); b.js("window.READ=[];new MutationObserver(()=>READ.push($('aloud').textContent)).observe($('aloud'),{childList:true});1"); b.ready(); b.p.wait_for_timeout(500)
    for t in ("scroll down", "open YouTube", "scroll down"): b.say(t="tip", text=t); b.p.wait_for_timeout(500)
    b.js("passed.at=-1e9;1"); got = b.js("READ"); check("the thing to try is read once, not for every window he goes to", len(got) == 1 and "Ctrl + Alt + J" in got[0] and "scroll down" in b.seen()[0], (got, b.seen()))
    b.say(t="learned", n=1).say(t="tip", text="open the calculator"); b.p.wait_for_timeout(500); check("the next one is read again", len(b.js("READ")) == 2 and "calculator" in b.js("READ[1]"), b.js("READ"))
    b.say(t="write"); b.p.wait_for_timeout(100); b.js("READ.length=0;1"); b.say(t="job", text="open YouTube").say(t="result", status="ask", text="Which one?", ms=900); b.p.wait_for_timeout(500)
    check("an answer over the box: read out in one place only", b.js("$('told').innerText").strip().endswith("Which one?") and sum("Which one?" in x for x in b.js("READ")) == 1 and b.js("[...document.querySelectorAll('[aria-live],[role=status],[role=alert]')].filter(x=>x.textContent.includes('Which one?')).length") == 1, b.js("READ")); check("nothing went wrong in the page", not b.wrong, b.wrong); b.p.close()


def spoken(chrome):
    """The same trouble in each language, and the line that offers one. Every line is longer there, and has to be readable all the same."""
    for c, d in {k: v for f in (Path(ROOT) / "languages.toml", *sorted((Path(ROOT) / "languages").glob("*.toml"))) for k, v in tomllib.loads(f.read_text("utf-8")).items() if isinstance(v, dict) and "bar" in v and (k in ONLY if ONLY else f.stem == "languages")}.items():
        bar = d["bar"]; of = dict(of=c, text=bar["Shall we speak English?"], more=bar["That downloads {} once."].format("480 MB"), yes=bar["Yes, download"], no="English"); fill = lambda x, *w: bar[x].format(*w)
        b = Bar(chrome, 0).say(t="tongue", lines={}, offer=of).say(t="broken", head="Sign in to Claude", why="Once, in its own window. Then I start", waiting=True, fix="claude"); b.picture(f"{c}-offer")
        check(f"{c}: the offer stands over the bar, and the bar is still English", b.js("$('tongue').innerText.replace(/\\s+/g,' ')") == " ".join((of["text"], of["more"], of["yes"], "English")) and b.seen()[0] == "Sign in to Claude", b.js("$('tongue').innerText")); b.js("$('tongue').querySelector('.yes').click()")
        check("  a click says yes", b.js("OUT").count(dict(t="tongue", yes=True)) == 1, b.js("OUT")); b.say(t="tongue", lines=bar, offer=None)
        check("  then it is gone, and the bar speaks it", b.js("!$('tongue')") and b.seen() == [fill("Sign in to {}", "Claude"), bar["Once, in its own window. Then I start"], bar["Sign in"]] and b.whole(), b.seen())
        for head, why, fix, want in (("Your key is missing", "Click New there, name it OPENROUTER_API_KEY", "key", [bar["Your key is missing"], fill("Click New there, name it {}", "OPENROUTER_API_KEY"), bar["Set key"]]),
                                     ("Sign in to Claude", "First of two, in its own window. ChatGPT is next, for the voice", "claude", [fill("Sign in to {}", "Claude"), fill("First of two, in its own window. {} is next, for the voice", "ChatGPT"), bar["Sign in"]]),
                                     ("Waiting for your model", "Start Ollama", "", [fill("Waiting for {}", bar["your model"]), fill("Start {}", "Ollama"), bar["Settings"]])):
            b.say(t="broken", head=head, why=why, waiting=True, fix=fix); b.p.wait_for_timeout(350); check(f"  {head}", b.seen() == want and b.whole(), (b.seen(), want))
        for head, why in (("The setup file has a mistake", "setup.toml, line 12: Expected '=' after a key in a key/value pair"), ("Sign in to Claude", "Finish it in its window or your browser. Nothing there? Click again"), ("Sign in with ChatGPT", "Codex has an API key now, which costs per use"), ("Claude Code is missing", "Quit me, run install.cmd again, then start me")):
            b.say(t="broken", head=head, why=why, waiting=True, fix="" if "me" in why.split() or "line" in why else "claude"); b.p.wait_for_timeout(350); check(f"  {head}: all of it, without a mouse", b.whole(), b.seen())
        b.say(t="key", name="Ctrl + Alt + J", write="Ctrl + Alt + K")
        for fix, line, under in (("key", bar["Set your key first"], "Press {}, then Tab and Enter"), ("claude", bar["Sign in first"], "Press {}, then Tab and Enter"), ("", fill("Waiting for {}", "Ollama"), "For Settings, press {}, then Tab and Enter")):
            b.say(t="broken", head="Waiting for Ollama", why="Start Ollama, or pick another model", waiting=True, fix=fix).say(t="toggle"); b.p.wait_for_timeout(350); check(f"  the key then: {line}", b.seen()[:2] == [line, fill(under, "Ctrl + Alt + K")] and b.whole(), b.seen())
        b.say(t="warming").say(t="toggle"); check("  the key while it wakes up", b.seen()[:2] == [bar["Waking up"], bar["I start as soon as I am ready"]], b.seen()); b.say(t="toggle").ready(); b.say(t="tip", text=d["hello"]["try"]["open YouTube"]); b.picture(f"{c}-tip")
        check("  the first thing to try", b.seen() == [fill("Try \u201c{}\u201d", d["hello"]["try"]["open YouTube"]), fill("Press {}, then say it", "Ctrl + Alt + J"), bar["Talk"]] and b.whole(), b.seen())
        b.js("WRONG='NotFoundError';1"); b.say(t="toggle"); b.wait("kind==='it'"); b.p.wait_for_timeout(350); check("  no microphone: how to go on without one stands at the end, and is there", "Ctrl + Alt + K" in b.seen()[0] and b.whole(), b.seen())
        b.js("WRONG='NotReadableError';1"); b.say(t="toggle"); b.wait("ill()"); check("  the microphone is held", b.seen() == [bar["Another program holds the microphone. Close it, then try again."], fill("Or press {} and type", "Ctrl + Alt + K"), bar["Talk"]] and b.whole(), b.seen())
        b.js("STATUS='denied';WRONG='NotAllowedError';1"); check("  blocked: the button is there in his language as well", b.wait("ails(text[0])==='microphone'") and b.seen() == [bar["Windows blocked the microphone. Allow it in Settings, then try again."], fill("Or press {} and type", "Ctrl + Alt + K"), bar["Settings"]] and b.whole(), b.seen()); b.picture(f"{c}-blocked")
        b.js("$('main').click()"); check("  and it opens the settings of Windows", b.js("OUT.filter(m=>m.t==='microphone').length+ASKED.length") == 1, b.js("ASKED"))
        b.say(t="hold", what="Post", head="Sign in to GitHub", item=""); b.p.wait_for_timeout(200); check("  a question that waits for a yes is never one of these lines", b.seen()[0] == "Sign in to GitHub", b.seen()); check("  nothing went wrong in the page", not b.wrong, b.wrong); b.p.close()


def window(chrome):
    """The part of main.js that opens a page of Windows, with a made-up Windows."""
    names, act = re.search(r"^const WINDOWS = .*$", MAIN, re.M)[0], re.search(r"^  settings: (\(w, m\) => .*),$", MAIN, re.M)[1]; p = chrome.new_page()
    went = p.evaluate("""([names, act]) => { const out = [], w = {}, run = new Function('capsule', 'shell', 'say', names + '\\nreturn ' + act)(w, { openExternal: async u => { out.push(u) } }, () => {});
        for (const m of ['microphone', 'sound', 'https://example.com', 'ms-settings:windowsupdate', 'constructor', '__proto__', '', undefined, null, {}]) run(w, m); run({}, 'microphone'); return out }""", [names, act])
    check("the window opens those two pages and nothing else, and only for the bar", went == ["ms-settings:privacy-microphone", "ms-settings:sound"], went); check("and there is no other way out of it", MAIN.count("openExternal") == 1); p.close()


if __name__ == "__main__":
    with sync_playwright() as play:
        exe = os.environ.get("TERPPILOT_CHROMIUM"); chrome = play.chromium.launch(**(dict(executable_path=exe) if exe else dict(channel="chrome")), args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])
        for part in (spoken,) if ONLY else (blocked, held, silent, waiting, refused, early, stuck, twice, reader, spoken, window): part(chrome)
        chrome.close()
    print(f"{good} good, {bad} bad"); sys.exit(bool(bad))
