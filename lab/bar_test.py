"""The bar at the bottom in its real window, fed the messages the app sends: his words, its words, a yes, his agents and their card. No models, no microphone, no call.
    TERPPILOT_LAB=bar python lab/aside.py lab/bar_test.py"""
from here import LAB, ROOT, SCRATCH
import json, os, shutil, subprocess, sys, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]
import app, app_test, draw, host, native, stage
from types import SimpleNamespace
OUT = Path(SCRATCH + "/bar-test"); failed = []; n = 0


def check(name, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if more != "" else ""), flush=True); ok or failed.append(name)


def ask(server, **f):
    """Runs in the window itself, through the hooks the shell only has with --test."""
    global n
    n += 1; server.push(t="shell", do="test", id=n, **f); end = time.time() + 8
    while time.time() < end:
        for _, m in list(server.seen.queue):
            if m.get("t") == "test" and m.get("id") == n: return m["out"]
        time.sleep(.01)
    raise RuntimeError(f"no answer to {f}")


def screens(server, js, push):
    """Other monitors than this PC has: two, one pulled out, a taskbar elsewhere, a small one."""
    BIG, SIDE = dict(id=1, x=0, y=0, width=1920, height=1080, taskbar=dict(bottom=48)), dict(id=2, x=1920, y=0, width=1536, height=864, scale=1.25, taskbar=dict(bottom=48))
    def now(*some): ask(server, screens=some, changed=True); time.sleep(.6); return ask(server, state=True)
    at = lambda st: (round(st["at"]["x"]), round(st["at"]["y"]))
    ask(server, cursor=dict(x=5, y=5)); js("rest();1"); check("two screens: bottom middle of the main one", at(now(BIG, SIDE)) == (960, 1010), at(ask(server, state=True)))
    ask(server, move=dict(x=3200, y=780)); check("moved to the second one", at(ask(server, state=True)) == (3200, 780)); check("that one pulled out while it runs: the same corner of the main one", (p := at(now(BIG))) == (1600, 996), p)
    check("plugged in again: back where he had it", (p := at(now(BIG, SIDE))) == (3200, 780), p)
    check("the same screen at another size: the same corner", (p := at(now(BIG, dict(SIDE, width=1280, height=720, scale=1.5)))) == (2987, 636), p)
    ask(server, move=dict(x=960, y=1010)); now(BIG)
    for edge, want in (("top", (960, 1058)), ("left", (984, 1058)), ("right", (936, 1058))): check(f"taskbar at the {edge}", (p := at(now(dict(BIG, taskbar={edge: 48})))) == want, p)
    px = lambda s, x, y, k: dict(s, scale=k, px=dict(x=x, y=y, width=int(s["width"] * k), height=int(s["height"] * k)))       # in Electron's units the first of these two stands further left, in real pixels the other one
    now(px(BIG, 0, 0, 2), px(dict(id=6, x=-1200, y=0, width=1200, height=800), -1200, 0, 1), px(dict(id=7, x=-1100, y=-900, width=1100, height=900), -2200, -1800, 2)); check("the drawing pages are counted as host.screens() does, in real pixels", (o := [(o["screen"], o["x"]) for o in server.windows["overlays"]]) == [(0, 0), (1, -2200), (2, -1200)], o)
    small = dict(id=5, x=0, y=0, width=960, height=540, scale=2, taskbar=dict(bottom=48)); now(small); js("Object.defineProperty(screen,'availHeight',{value:492,configurable:true});1")          # a page asks the real screen, so it is told here
    push(t="agent", do="answer", app="Codex", id="long", name="Long", text="A long answer. " * 300); js("card('Codex/long');1"); time.sleep(.5); st = ask(server, state=True); check("a small screen: the card fits", st["at"]["y"] - st["box"]["h"] >= 0 and st["at"]["y"] <= 492, (st["at"], st["box"])); js("close();1")


MAIL = dict(t="hold", what='Send: "Noon at the usual place? I will bring the drawings."', does="It is sent", to="ada@practice.test", place="Inbox - Mail", item="", lines=["Subject: Lunch"])
RESTS = "clearTimeout(leave);pc={close(){}};mood='listening';fix='';cure=false;busy='';holding=false;typing=false;over=false;say('','','quiet');1"


def moves(server, js, push):
    """How the bar gets from one height to the next: its box in every frame, in the real window."""
    def film(code, watch=420): return js("(async()=>{const c=$('cap'),out=[],t0=performance.now();const see=()=>{const r=c.getBoundingClientRect();out.push([Math.round(performance.now()-t0),r.height,r.bottom,+c.dataset.tall])};see();" + code + f";for(;;){{await new Promise(requestAnimationFrame);see();if(performance.now()-t0>{watch})break}}return out}})()")
    def one(name, code, steps=5):
        rows = film(code); hs, first, last = [r[1] for r in rows], rows[0][1], rows[-1][1]; way = {round(h, 1) for h in hs if min(first, last) + 1 < h < max(first, last) - 1}
        there = next(r[0] for i, r in enumerate(rows) if all(abs(h - last) <= 1 for h in hs[i:])); up = 1 if last > first else -1
        check(f"{name}: {round(first)} to {round(last)} high, smoothly" if steps else name, (len(way) >= steps if steps else not way) and abs(last - first) > 5 and there <= 260 and max(r[2] for r in rows) - min(r[2] for r in rows) <= 1 and all((b - a) * up >= -.5 for a, b in zip(hs, hs[1:])) and all(abs(r[3] - last) < .5 for r in rows[1:]),
              f"{len(way)} heights between, there after {there} ms, largest step {max(abs(b - a) for a, b in zip(hs, hs[1:])):.0f}")
    js(RESTS); time.sleep(.5); hold = json.dumps(MAIL)
    for name, code in (("the mouse comes near", "near_(true)"), ("it goes away", "over=false;paint()"), ("a job", "on({t:'job',text:'Find the cheapest train from Utrecht to Berlin on Friday morning and put it in my calendar'})"), ("the mouse comes near while it works", "near_(true)"),
                       ("a question", f"on({hold})"), ("answered", "on({t:'held',yes:true})"), ("done", "over=false;on({t:'result',status:'done',text:'Done: Sent.',ms:900});say('','','quiet')")): one(name, code); time.sleep(.15)
    rows = film(f"on({hold});const back=()=>c.getBoundingClientRect().height>100?on({{t:'held',yes:false}}):requestAnimationFrame(back);back()"); hs = [r[1] for r in rows]; check("answered before it was all there: it turns round where it is", 100 < max(hs) < 200 and round(hs[-1]) == 56 and all(b - a > -1 for a, b in zip(hs[:hs.index(max(hs))], hs[1:])) and all(a - b > -1 for a, b in zip(hs[hs.index(max(hs)):], hs[hs.index(max(hs)) + 1:])), [[r[0], round(r[1])] for r in rows][:16])
    js(RESTS); time.sleep(.4); push(**MAIL); st = ask(server, state=True); box = js("(()=>{const r=$('cap').getBoundingClientRect(),n=$('no').getBoundingClientRect();return [r.height,n.x+n.width/2,n.y+n.height/2]})()")
    time.sleep(.4); check("the window knows at once where the card will end", abs(st["box"]["h"] - js("$('cap').getBoundingClientRect().bottom-Math.min(...[...document.querySelectorAll('[data-solid]')].map(e=>e.getBoundingClientRect()).filter(r=>r.width).map(r=>r.top))")) <= 1, (st["box"], box)); js("on({t:'held',yes:false});1"); time.sleep(.4)
    before = len(went(server, t="answer")); js(f"on({hold});1"); x, y = js("(()=>{const n=$('no').getBoundingClientRect();return [n.x+n.width/2,n.y+n.height/2]})()"); st = ask(server, state=True); ask(server, cursor=dict(x=round(st["at"]["x"] - 380 + x), y=round(st["at"]["y"] + 64 - 760 + y)))
    press(server, "capsule", x, y); time.sleep(.2); check("a click on No while the card is still opening counts", [m["yes"] for m in went(server, t="answer")[before:]] == [False], went(server, t="answer")[before:]); push(t="held", yes=False)
    n = len(went(server, t="answer")); js(f"on({hold});1"); x, y = js("(()=>{const n=$('yes').getBoundingClientRect();return [n.x+n.width/2,n.y+n.height/2]})()"); press(server, "capsule", x, y); time.sleep(.9); early = len(went(server, t="answer")) - n
    press(server, "capsule", x, y); time.sleep(.2); check("on Yes it does not, only when there was time to read", early == 0 and [m["yes"] for m in went(server, t="answer")[n:]] == [True], (early, went(server, t="answer")[n:])); push(t="held", yes=False)
    # Yes comes up where Stop was: a mouse that lay there does not say yes, and hears why
    spot = lambda i: js("(()=>{const r=$('%s').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()" % i); lies = lambda came=False: (press(server, "capsule", x, y, came), time.sleep(.2))
    for name, card, id, kind, why in (("a question", MAIL, "yes", "answer", "sub"), ("a bell", dict(t="ring", on=True, text="tea is ready", loud=60), "okay", "rung", "by")):
        js(RESTS); push(t="job", text="Send it"); time.sleep(.5); x, y = spot("main"); ask(server, window="capsule", keys=[dict(type="mouseMove", x=round(x) + k, y=round(y), globalX=round(st["at"]["x"] - 380 + x) + k, globalY=round(st["at"]["y"] + 64 - 760 + y)) for k in (-20, 0)]); time.sleep(.4)
        n = len(went(server, t=kind)); push(**card); time.sleep(1); on = js(f"document.elementFromPoint({x},{y}).id"); lies()
        check(f"{name} comes up under the mouse that lies on Stop: a click there is none, and it says why", on == id and len(went(server, t=kind)) == n and "Move it a little" in js(f"$('{why}').textContent"), (on, went(server, t=kind)[n:], js(f"$('{why}').textContent")))
        lies(True); check("  moved a little, it is one", len(went(server, t=kind)) == n + 1, went(server, t=kind)[n:]); push(t="held", yes=False); push(t="rung", text="")
    js(RESTS[:-1] + "pc=null;mood='idle';window.calls=0;window.real=call;call=()=>{calls++};1"); push(t="job", text="Send it"); time.sleep(.4); push(t="result", status="done", text="Done: Sent.", ms=900); js("0"); x, y = spot("main"); lies(); early = js("$('main').textContent+calls")
    time.sleep(.7); lies(); check("the work ends as he clicks on Stop: Talk there opens no call, a moment later it does", early == "Talk0" and js("calls") == 1, (early, js("calls"))); js("call=real;1")
    js(RESTS); ask(server, cursor=dict(x=5, y=5)); time.sleep(.4); ask(server, window="capsule", media=[dict(name="prefers-reduced-motion", value="reduce")]); one("less movement asked for in Windows: one step", "near_(true)", 0); ask(server, window="capsule", media=[]); js(RESTS); time.sleep(.4)
    rows = film(f"on({hold})"); check("a question over the small mark: one height from the first frame on, no overshoot", len({r[3] for r in rows[1:]}) == 1, sorted({r[3] for r in rows[1:]})); js(RESTS); time.sleep(.4)
    left = "(()=>{const r=$('%s').getBoundingClientRect();return [r.left,r.right,r.top,r.bottom].map(Math.round)})()"
    js("over=true;on({t:'job',text:'Put the garage appointment of next Thursday in my calendar'});1"); time.sleep(.4); stop, words = js(left % "main"), js("$('line').innerText"); js("since-=12000;1"); time.sleep(.5); check("the seconds come: the words stay as they are", js("$('time').textContent!==''&&$('line').innerText") == words, words)
    high = []
    for item in ("a.txt", "the quarterly report with a very long name that goes on and on and on, final version.docx", "b.txt"): js("on({t:'bulk',text:'Moving 37 files',item:%s});1" % json.dumps(item)); time.sleep(.3); high.append(js("$('cap').dataset.tall"))
    check("a long file name under the mouse: the buttons stay where they are", len(set(high)) == 1, high)
    js("on({t:'result',status:'done',text:'Done: Moved them.',ms:900});1"); time.sleep(.4); end = js(left % "end"); check("the work is done: End is not where Stop was", end[2] >= stop[3] or end[3] <= stop[2], (stop, end)); js(RESTS); time.sleep(.6)
    js("on({t:'agent',app:'Codex',id:'still',name:'Still',ok:true,do:'answer',text:'Done.'});for(const a of crew.values())a.until=0;crews();1"); time.sleep(.5)
    still = js("(async()=>{let n=0;const o=new MutationObserver(l=>n+=l.length);o.observe($('stage'),{subtree:true,childList:true,attributes:true,characterData:true});await new Promise(r=>setTimeout(r,1500));o.disconnect();return n})()"); check("nothing goes on, one dot of an agent: nothing on the page is touched", still == 0, still); js("crew.clear();crews();1")
    js("write(true);1"); time.sleep(.4); one("a second line typed", "$('box').value='one\\ntwo\\nthree';$('box').oninput()", 3); on = [m["on"] for m in went(server, t="drafting")][-1:]; js("$('box').value='';write(false);1"); push(t="ready", learned=9); js(RESTS); time.sleep(.4); on += [m["on"] for m in went(server, t="drafting")][-1:]
    check("  the app knows that words stand there unsent, so an update of itself waits, and that they are gone", on == [True, False], on)


def went(server, **f): return [m for _, m in list(server.seen.queue) if all(m.get(k) == v for k, v in f.items())]


def press(server, window, x, y, came=True):
    """A real click. came: the mouse comes from beside it, as a hand does it; without, it lies there already. Where it is on the screen is told as well: the bar goes by that."""
    at = ask(server, state=True)["at"] if window == "capsule" else dict(x=380, y=696); there = lambda t, x: dict(type=t, x=round(x), y=round(y), globalX=round(at["x"] - 380 + x), globalY=round(at["y"] + 64 - 760 + y))
    if came: ask(server, window=window, keys=[there("mouseMove", x - 20)]); time.sleep(.05)          # two moves within one picture are one for the page
    ask(server, window=window, keys=[there("mouseMove", x)] + [dict(there(t, x), button="left", clickCount=1) for t in ("mouseDown", "mouseUp")])


def clearing(server, js, push):
    """A drawing is up: the way to put it away, through the real drawing part and its real window."""
    class Room:
        addons, shown, clicked, push, desktop = {}, 0, host.Host.clicked, staticmethod(server.push), None
        def screens(self): return [dict(id=o["screen"], x=o["x"], y=o["y"], w=o["w"], h=o["h"], scale=o["scale"], main=not o["screen"]) for o in server.windows["overlays"]]
        def shell(self, do, **m): server.push(t="shell", do=do, **m)
        def brain(self, kind): return SimpleNamespace()
        def log(self, *a, **k): pass
    room = Room(); D = room.addons["draw"] = draw.Draw(room); server.session = SimpleNamespace(host=room, own=set(), wake=None, rings=lambda: None, line=SimpleNamespace(shown=False), back_again=lambda: None, end=lambda *a: None, unwanted=lambda n: None, dictation=SimpleNamespace(drop=lambda *a: None))
    there, over = "document.querySelector('#wipe')?document.querySelector('#wipe').textContent:''", "root.childElementCount"
    try:
        js(RESTS); time.sleep(.4); check("nothing drawn: no button for it", js(there) == "")
        flow = dict(do="draw", shapes=[dict(k="flow", nodes=[["a", "Browser"], ["b", "Server"]], edges=[["a", "b", "asks"]])]); D.serve(flow, None); time.sleep(.5)
        check("a drawing: a button beside the bar", js(there) == "Clear drawing" and js("$('cap').offsetWidth") == 58 and ask(server, window="overlay 0", js=over) > 1, js(there)); shutil.copy(app_test.OUT / "x.png", OUT / "drawn.png") if app_test.picture(server.windows["capsule"], "x") else None
        order, u = [], native.u; seen = native.c.WINFUNCTYPE(native.c.c_bool, native.w.HWND, native.w.LPARAM)(lambda h, _: order.append(h) or True); u.EnumDesktopWindows(None, seen, 0)
        check("the bar lies over the board", order.index(server.windows["capsule"]) < order.index(server.windows["overlays"][0]["hwnd"]))
        push(t="job", text="Open the mail"); time.sleep(.4); x, y = js("(()=>{const r=document.querySelector('#wipe').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()"); st = ask(server, state=True); ask(server, cursor=dict(x=round(st["at"]["x"] - 380 + x), y=round(st["at"]["y"] + 64 - 760 + y))); time.sleep(.25)
        check("the mouse on it: a click lands, and the bar stays as it is", ask(server, state=True)["solid"] is True and js("[$('cap').offsetHeight,over].join()") == "56,false", js("[$('cap').offsetHeight,over].join()"))
        t = time.perf_counter(); press(server, "capsule", x, y, False)
        while ask(server, window="overlay 0", js=over) and time.perf_counter() - t < 2: time.sleep(.005)
        ms = round(1000 * (time.perf_counter() - t)); time.sleep(.3); check("one click: the screen is clear, the button is gone, the work goes on", ms < 300 and not D.made and js(there) == "" and js("!!busy&&$('main').textContent") == "Stop" and not went(server, t="stop"), f"{ms} ms")
        push(t="result", status="done", text="Done: Opened it.", ms=5); ask(server, cursor=dict(x=5, y=5)); D.serve(flow, None); time.sleep(.3); push(**MAIL); check("a question comes first", js(there) == ""); push(t="held", yes=False); check("and after it the button is back", js(there) == "Clear drawing")
        D.serve(dict(do="draw", undo=True), None); time.sleep(.4); check("undone by voice: gone as well", js(there) == "")
        D.serve(flow, None); time.sleep(.2); full = server.windows["overlays"][0]; push(t="shell", do="full", box={k: full[k] for k in "xywh"}); js("pc=null;mood='idle';rest();1"); time.sleep(.3); check("over a film, with a drawing on it: it is there", js(there) == "Clear drawing" and js("$('wrap').offsetWidth>0"))
        n = len(went(server, t="draw bar")); js("setTimeout(()=>location.reload(),50);1"); end = time.time() + 10
        while len(went(server, t="draw bar")) == n and time.time() < end: time.sleep(.05)         # a question before that would go to the page that is just going
        time.sleep(.6)
        check("the bar's page starts anew: it still knows", js(there) == "Clear drawing"); push(t="shell", do="full", box=None)
        by = "document.querySelector('#undo')?document.querySelector('#undo').textContent:''"; js("ink(false);full=false;1"); push(t="job", text="Move it"); push(t="result", status="done", text="Done: Moved it.", ms=5); time.sleep(.2); none = js(by)
        push(t="job", text="Move it"); push(t="result", status="done", text="Done: Moved it.", ms=5, undo=7); time.sleep(.2); check("something to take back: Undo beside the bar, and only then", none == "" and js(by) == "Undo"); n = len(went(server, t="undo")); js("undo.click();1"); time.sleep(.2); early = len(went(server, t="undo")) - n; time.sleep(.6); js("undo.click();undo.click();1"); time.sleep(.2)
        check("a click as it comes up does nothing, and two later ones are one", early == 0 and len(went(server, t="undo")) == n + 1); time.sleep(.6); check("then it is gone", js(by) == "")
        push(t="teach", do="on", text="Watching you", end="done"); push(t="job", text="Save it"); push(t="teach", do="off", text="Stopped watching"); time.sleep(.2); check("it stops watching in the middle of a request: Stop is still there", js("$('main').hidden?'':$('main').textContent") == "Stop"); push(t="result", status="done", text="Done: Saved it.", ms=5)
        D.close(); time.sleep(.5); check("drawing switched off in the settings meanwhile: neither the drawing nor the button is left behind", js(there) == "" and not ask(server, window="overlay 0", js=over))
    finally: D.close(); server.session = None


def cues(js, push):
    """The short sounds for eyes that are elsewhere: it needs him, it is done, it did not work. Counted, never heard."""
    js("""window.beforeCues=[ctx,tones,sound,over,A,pc,gone];window.cues=[];tones=(c,n)=>cues.push(Object.keys(NOTES).find(k=>NOTES[k]===n));sound=()=>Promise.resolve();gone=true;over=false;pc=null;ctx=null;1""")
    def got(*messages, wait=.3):
        js("cues=[];1")
        for m in messages: push(**m)
        time.sleep(wait); return js("cues")
    ask = dict(t="hold", what="Post", item="Hi", who="", of="a"); done = dict(t="result", status="done", text="Done: Posted.", ms=9000, unsaid=True)
    check("no call was open yet: no sound, and nothing opens the loudspeakers for one", got(ask) == [] and js("ctx===null")); push(t="held", yes=False); js("cued='';ctx={suspend(){}};1")
    check("a question sounds once, also when it is shown again", got(ask, ask, dict(ask, quick=True), dict(ask, again=True)) == ["ask"], js("cues")); push(t="held", yes=True)
    check("done after a while, and done at once", (got(done), got(dict(done, ms=900))) == (["done"], []), js("cues")); check("it did not work, and it cannot tell", got(dict(done, status="error")) == got(dict(done, status="unproven")) == ["fail"], js("cues")); check("it asks which one he means", got(dict(done, status="ask", ms=900)) == ["ask"], js("cues"))
    check("what is said aloud, and what he stopped, has none", got(dict(done, unsaid=False)) == got(dict(done, status="stopped")) == [], js("cues"))
    js("quiet=true;1"); check("none with Silent on", got(dict(ask, of="b"), done) == []); push(t="held", yes=False); js("quiet=false;A={...A,mode:'text'};1"); check("none beside a screen reader", got(dict(ask, of="c")) == []); push(t="held", yes=False); js("A=window.beforeCues[4];1")
    js("own=true;1"); check("none into a dictation", got(dict(ask, of="d"), wait=.6) == []); js("own=false;1"); time.sleep(.4); check("the question sounds after it", js("cues") == ["ask"], js("cues")); push(t="held", yes=False)
    js("clearTimeout(due);[ctx,tones,sound,over,A,pc,gone]=window.beforeCues;delete window.beforeCues;say('','','quiet');1")


def stuck(js, push, server):
    """It could not start: all of the reason without a mouse, and one button that leads somewhere."""
    js("pc=null;busy='';holding=false;over=false;1")
    for name, m, button in (("no model", dict(head="Waiting for Ollama", why="Start Ollama, or pick another model", waiting=True), "Settings"), ("another PC", dict(head="Waiting for your model", why="Start the one at 192.168.178.120:8080, or pick another model", waiting=True), "Settings"), ("no internet", dict(why="I start by myself when it is back", waiting=True), "Settings"),
                            ("a mistake in the setup", dict(head="The setup file has a mistake", why="setup.toml: [brain] has no setting called modle", waiting=True), "Settings"), ("nobody signed in", dict(head="Sign in to ChatGPT", why="Once, in its own window. Then I start", waiting=True, fix="chatgpt"), "Sign in")):
        push(t="broken", **m); time.sleep(.3); got = js("(()=>{const s=$('sub'),b=[...document.querySelectorAll('#cap button,.chip')].filter(b=>b.offsetParent&&!b.disabled);return [s.textContent,s.scrollWidth<=s.clientWidth&&s.scrollHeight<=s.clientHeight,Math.round(s.clientHeight/18),b.map(b=>b.textContent).join()]})()")
        check(f"{name}: all of the reason, and one button", got[0] == m["why"] and got[1] is True and got[2] <= 2 and got[3] == button, got)
    push(t="broken", why="The model could not be read"); n = len(went(server, t="shell", do="open-panel")); js("$('main').click();1"); time.sleep(.2); check("that button opens the settings, at the model, with nothing else running", [m["page"] for m in went(server, t="shell", do="open-panel")[n:]] == ["settings/brain"])
    js("$('write').click();1"); time.sleep(.2); check("typing meanwhile: the button is still Settings", js("[$('main').textContent,$('main').disabled].join()") == "Settings,false"); js("write(false);1"); push(t="ready", learned=9)
    now = lambda: js("[$('line').textContent,$('sub').textContent,$('main').textContent,$('main').disabled].join('|')")
    push(t="broken", why="I start by myself when it is back", waiting=True); check("waiting for the internet is not shown as broken: it heals by itself", js("document.body.classList.contains('heals')&&!document.body.classList.contains('broken')"))
    push(t="broken", why="model.bin is missing. Put it back, or quit me and run install.cmd", more="It belongs in the folder models", again=True); far = now(); js("near_(true);1"); near = now(); js("near_(false);1"); check("a file is missing: where it belongs stands there only with the mouse", "folder" not in far and "folder" in near and far.endswith("Try again|false"), (far, near))
    n = len(went(server, t="draw bar")); js("setTimeout(()=>location.reload(),50);1"); end = time.time() + 10
    while len(went(server, t="draw bar")) == n and time.time() < end: time.sleep(.05)
    time.sleep(.6); check("the bar's page starts anew: it still says why, and still has the button", now() == far, now())
    n = len(went(server, t="retry")); js("$('main').click();1"); time.sleep(.2); check("Try again asks for that, once", len(went(server, t="retry")) == n + 1 and "Try again" not in now(), now()); push(t="ready", learned=9)
    opened, real = [], app.native.launch; app.native.launch = opened.append
    try: js("fail({name:'NotAllowedError'});1"); one = now(); js("$('main').click();1"); time.sleep(.3); check("a blocked microphone: Windows' page for it, and the button stays until it is allowed", one.startswith("Windows blocked the microphone") and one.endswith("|Settings|false") and opened == ["ms-settings:privacy-microphone"] and now() == "Windows blocked the microphone. Allow it in Settings, then try again.|Switch it on there, then press Talk|Settings|false", (one, opened, now()))
    finally: app.native.launch = real
    push(t="job", text="Stop me"); push(t="stopping"); time.sleep(.1); one = js("$('main').disabled"); push(t="step", text="Clicked Search"); time.sleep(.1); check("Stop is pressed once, and is there again if the work goes on", one is True and js("$('main').disabled") is False); push(t="result", status="stopped", text="Stopped.", ms=10); js("rest();1")


def main():
    shutil.rmtree(OUT, ignore_errors=True); (OUT / "data").mkdir(parents=True)
    (OUT / "data/settings.json").write_text('{"glow": 0.4, "record": true}')              # as an older version left it
    server = app.Server(port=app_test.port(47655), logs=OUT / "data/calls"); check("an old settings file with a glow in it loads", "glow" not in server.settings and server.settings["record"] is True, server.settings)
    server.run(); p = stage.shell(server.port, server.key, OUT / "data/shell.json", "--show-in-captures=1", "--test")
    def js(code):
        out = ask(server, window="capsule", js=code)
        if isinstance(out, dict) and set(out) == {"error"}:
            raise RuntimeError(f"{out['error']} in {code[:180]}")
        return out
    push = lambda **m: (server.push(**m), time.sleep(.12))
    went = lambda **f: [m for _, m in list(server.seen.queue) if all(m.get(k) == v for k, v in f.items())]
    cap = lambda: js("(()=>{const r=$('cap').getBoundingClientRect();return [Math.round(r.width),Math.round(r.height),[...document.querySelectorAll('#line div')].map(d=>d.textContent)]})()")
    shot = lambda name: (app_test.picture(server.windows["capsule"], "x"), shutil.move(app_test.OUT / "x.png", OUT / f"{name}.png"))
    try:
        end = time.time() + 15
        while not (getattr(server, "windows", None) and server.socket) and time.time() < end: time.sleep(.02)
        push(t="ready"); js("pc={};mood='listening';say('','','quiet');1"); time.sleep(.4)
        check("waiting: only the mark", cap()[:2] == [58, 42] and js("$('words').offsetWidth") == 0, cap())
        # his words: at most the newest two lines, steady width, no pile, no loose full stop
        said = ("Okay, so the garden first. The two apple trees by the fence need cutting back before the frost comes, and after that I would like a list of seeds for the spring, sorted by "
                "the week each of them goes into the ground. Oh, and the shed door still sticks, so put that on the list too, please")
        sizes, most, lead = set(), 0, False
        for k in range(12, len(said) + 1, 9):
            server.push(t="heard", text=said[:k], final=False); time.sleep(.012)
            if k % 3 == 0:
                w, h, lines = cap(); time.sleep(.01); most = max(most, len(lines)); lead |= lines[0][:1] in ".,"; sizes.add(js("$('cap').style.getPropertyValue('--w')"))
        check("he talks for long: two lines at most, one width, the newest words", most == 2 and sizes == {"380px"} and "".join(cap()[2]).replace(" ", "") in said.replace(" ", ""), cap())
        server.push(t="heard", text=said, final=False); time.sleep(1.6); push(t="heard", text=said + " .This is more talking out loud", final=False)
        check("after a pause only what is new, and no full stop in front", cap()[2] == ["This is more talking out loud"], cap()[2]); shot("he-talks")
        push(t="heard", text="", final=True); push(t="job", text="Go to Twitter"); push(t="result", status="done", text="Done: Home / X.", ms=185); push(t="heard", text="Go to Twi", final=False)
        check("words that were done already do not come back", cap()[2] == ["Home / X"], cap()[2])
        push(t="heard", text="Go to Twitter. What time is it", final=False); check("but what comes after them does", cap()[2] == ["What time is it"], cap()[2])
        push(t="heard", text="", final=True)
        # work, and a yes
        push(t="job", text="Post this"); check("while it works there is a Stop, and no other button", js("!$('main').hidden&&$('main').textContent==='Stop'&&$('tools').hidden"))
        push(t="hold", what="Post", item="Hello world"); time.sleep(.3); amber = js("getComputedStyle($('cap')).boxShadow"); check("a yes: amber on the bar only", "255, 181, 69" in amber and js("!$('ask').hidden"), amber[:60]); shot("needs-a-yes")
        for name, m, line, box in [
                ("a mail", dict(what='Send: "Noon at the usual place?"', does="It is sent", to="ada@practice.test", place="Inbox - Mail", lines=["Subject: Lunch"]), ["Send", "It is sent · To ada@practice.test · Inbox - Mail"], "Noon at the usual place?\nSubject: Lunch"),
                ("an OK", dict(what="Press OK: Delete 3 files for good?", does="Something is deleted or lost", place="Files"), ["Press OK?", "Something is deleted or lost · Files"], "Delete 3 files for good?"),
                ("a stranger", dict(what="Press Add member", new="mallory@evil.example", place="Project"), ["Press Add member?", "Project"], "Not in your request: mallory@evil.example"),
                ("an order", dict(what="Place your order", does="This costs money", cost="$49.00", place="Lamp shop"), ["Place your order?", "This costs money, $49.00 · Lamp shop"], "")]:
            push(t="held", yes=False); push(t="hold", item="", **m); time.sleep(.4); got = js("[$('line').innerText,$('sub').textContent,$('item').textContent]")
            check(f"the card for {name}: what happens, to whom, where, with what", line[1] == got[1] and box == got[2] and line[0].rstrip("?") in got[0], got); shot("yes-" + name.split()[1])
        got = js("[($('sub').querySelector('.sum')||{}).textContent,[...$('sub').querySelectorAll('b')].map(b=>b.textContent).join('|'),$('rest').hidden]"); check("the price stands out, where it is does not", got == ["$49.00", "This costs money|$49.00", True], got)
        push(t="press"); time.sleep(.3); got = js("$('sub').textContent"); check("somebody in a video can be heard: it asks for a press", "heard, so press \"" in got and js("!$('ask').hidden"), got); shot("yes-press")
        push(t="press", how="live"); time.sleep(.3); got = js("$('sub').textContent"); check("he streams: it says that this is why", "You are live, so press \"" in got, got)
        push(t="held", yes=False); push(t="hold", what="Post", item="Hi"); time.sleep(.3); got = js("$('sub').textContent"); check("and the next question does not, unless told so", "so press" not in got, got)
        push(t="held", yes=False); push(t="result", status="stopped", text="Left it.", ms=900)
        # one thing for a whole list: how far it is, and a yes with every item on it
        push(t="job", text="Unsubscribe from all"); push(t="bulk", text="4 of 12", item="Shop A sends you mail"); check("a list: how far it is", "4 of 12" in "".join(cap()[2]) and "Shop A" in js("$('cap').innerText"), js("$('cap').innerText")); shot("list-running")
        far = lambda: js("(()=>{const b=$('far'),r=b.getBoundingClientRect();return b.hidden?null:[100+parseFloat(b.firstChild.style.transform.slice(11))+'%',b.ariaValueNow,b.ariaValueMax,b.ariaValueText,r.height>0]})()")
        check("  no line without the numbers themselves", far() is None, far())
        push(t="bulk", text="4 of 12", item="Shop A sends you mail", n=4, of=12); check("  with them: three of twelve are done", far() == ["25%", "3", "12", "4 of 12", True], far()); shot("list-line")
        push(t="hold", what='Press "Unsubscribe" on each of these 30', item="\n".join(f"{k}. Shop number {k} sends you mail" for k in range(1, 31)), many=True); time.sleep(.3)
        box = js("(()=>{const p=$('item'),r=p.getBoundingClientRect(),w=$('ask').getBoundingClientRect();return [p.textContent.split('\\n').length,p.scrollHeight-p.clientHeight,r.top>=0&&w.bottom<=innerHeight,$('cap').innerText.includes('Unsubscribe')]})()")
        check("a yes for thirty: all thirty can be read without scrolling, and what will be pressed", box == [30, 0, True, True], box); shot("list-needs-a-yes")
        check("  and no line under a question", far() is None, far()); push(t="held", yes=True); check("  after the yes it is back", (far() or [""])[0] == "25%", far())
        push(t="result", status="done", text="Done, all 12.", ms=900); push(t="job", text="Something else"); check("  the next job begins without it", far() is None, far())
        push(t="held", yes=False); push(t="hold", what="Use your skill release notes", item="\n".join(f"Line {k} of a long text that takes two rows of the card, or a little more" for k in range(70)), many=True); time.sleep(.3)
        box = js("(()=>{const c=$('cap').getBoundingClientRect(),p=$('item');return [c.top>=0&&c.bottom<=innerHeight,p.scrollHeight>p.clientHeight,p.scrollTop]})()"); check("a longer one than the window is high: the question stays in sight, and the rest scrolls", box == [True, True, 0], box)
        push(t="held", yes=False); push(t="result", status="declined", text="Left it.", ms=900)
        # an agent: box, answer, dot, card, a line back
        js("say('','','quiet');1"); push(t="agent", do="sent", app="Grok Bot", id="g1", name="Research", ok=True, why="", waiting=True, text="Hi, this is a test")
        check("asked: a box says so", js("$('chips').textContent") == "Researchanswering", js("$('chips').textContent")); shot("agent-waiting")
        got = js("(()=>{const a=crew.get('Grok Bot/g1'),was=a.name;a.name='Fix the flaky upload test';crews();const n=$('chips').querySelector('b'),r=[n.textContent,n.scrollWidth<=n.clientWidth];a.name=was;crews();return r})()"); check("a name that fits stands there whole", got == ["Fix the flaky upload test", True], got)
        push(t="agent", do="answer", app="Grok Bot", id="g1", name="Research", text="Pulling it now", more=True); time.sleep(.2); check("an agent that is on it has not answered yet, and its words can be read", js("JSON.stringify([crew.get('Grok Bot/g1').state,crew.get('Grok Bot/g1').step,crew.get('Grok Bot/g1').log.at(-1).text])") == '["waiting","on it","Pulling it now"]', js("JSON.stringify(crew.get('Grok Bot/g1'))"))
        push(t="agent", do="answer", app="Grok Bot", id="g1", name="Research", text="**Hi Rob**, <img src=x onerror=alert(1)> it came through.")
        check("answered: the box says so", js("$('chips').textContent") == "Researchreplied" and js("$('dot').hidden"))
        time.sleep(5.6); check("then only a dot is left", js("$('chips').childElementCount===0&&!$('dot').hidden") and js("$('cap').offsetWidth") == 58); shot("agent-dot")
        spot = js("(()=>{const r=$('dot').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()"); st = ask(server, state=True)
        g = lambda x, y: dict(x=round(st["at"]["x"] - 380 + x), y=round(st["at"]["y"] + 64 - 760 + y))
        ask(server, cursor=g(*spot)); time.sleep(.2); on = ask(server, state=True)["solid"]; ask(server, cursor=g(spot[0], spot[1] - 200)); time.sleep(.2); off = ask(server, state=True)["solid"]
        check("a click on the dot lands on it, one beside it goes through", on is True and off is False, (on, off))
        js("$('dot').click();1"); time.sleep(.4); focus = js("[document.hasFocus(),document.activeElement.id]")
        check("the card: who, what he asked, all of the answer", js("$('card').innerText").split("\n")[0] == "Research" and "Hi, this is a test" in js("$('talk').innerText") and "<img src=x onerror=alert(1)> it came through." in js("$('talk').innerText"), js("$('card').innerText").replace("\n", " | "))
        check("what an agent writes stays text", js("document.querySelectorAll('#talk img').length") == 0 and js("document.querySelector('#talk b').textContent") == "Hi Rob"); shot("card")
        check("the app knows what he is reading", went(t="agent", do="card", id="g1", app="Grok Bot") != []); check("the cursor is in the answer line", focus[1] == "back", focus)
        js("$('back').value='Nice, thanks';$('back').oninput();1"); time.sleep(.5); on = [m["on"] for m in went(t="drafting")][-1:]; js("$('reply').requestSubmit();1"); time.sleep(.5); on += [m["on"] for m in went(t="drafting")][-1:]
        check("a half-written answer is known to the app as well, until it is sent", on == [True, False], on)
        check("an answer goes to that agent", [m["text"] for m in went(t="agent", do="send", id="g1")] == ["Nice, thanks"]); push(t="agent", do="sent", app="Grok Bot", id="g1", name="Research", ok=True, why="", waiting=True, text="Nice, thanks")
        check("and is there once", js("document.querySelectorAll('#talk .me').length") == 2)
        push(t="agent", do="sent", app="Codex", id="x1", name="Fix flaky test", ok=True, why="", waiting=True, text="Did it pass?"); push(t="agent", do="answer", app="Codex", id="x1", name="Fix flaky test", text="It passed.")
        check("a second agent: a tab, marked unread", js("[...document.querySelectorAll('#tabs button')].map(b=>b.textContent+(b.querySelector('.replied')?' *':'')).join()") == "Research,Fix flaky test *", js("$('tabs').innerText"))
        js("document.querySelectorAll('#tabs button')[1].click();1"); time.sleep(.2); check("switching reads it", "It passed." in js("$('talk').innerText") and not js("crew.get('Codex/x1').unread")); shot("card-two")
        js("dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}));1"); time.sleep(.2); check("Esc puts it away", js("$('card').hidden") and went(t="agent", do="card")[-1].get("id") is None)
        js("card('Codex/x1');1"); time.sleep(.3); js("dispatchEvent(new Event('blur'));1"); time.sleep(.2); check("so does a click elsewhere", js("$('card').hidden"))
        js("card('Grok Bot/g1');$('open').click();1"); time.sleep(.2); check("its app can be opened", went(t="agent", do="open", app="Grok Bot") != [])
        push(t="work", do="card", id="w1", name="Microphones", state="working", step="Reading", result="", files=[]); push(t="work", do="card", id="w1", name="Microphones", state="done", step="", result="The MV7+ fits.", files=["a.md"])
        js("card('work/w1');1"); time.sleep(.3); check("a background agent uses the same card", "The MV7+ fits." in js("$('talk').innerText") and js("$('reply').hidden") and js("$('open').textContent") == "Open the result"); js("close();1")
        push(t="agent", do="answer", app="Claude and Codex", id="compare", name="The comparison", alone=True, text="They disagree on the price: Claude says ten dollars, Codex says twelve.\n\n- price: Claude 10, Codex 12\n- support: only Codex mentions it")
        js("card('Claude and Codex/compare');1"); time.sleep(.3); check("a comparison can be read, not answered", "only Codex mentions it" in js("$('talk').innerText") and js("$('reply').hidden&&$('open').hidden")); shot("card-compared")
        js("card('Codex/x1');1"); time.sleep(.2); check("and the next agent can be answered again", js("!$('reply').hidden&&$('open').textContent") == "Open Codex"); js("close();1")
        long = "The build fails because of the clock. " * 40; push(t="hold", what=f'Send "What do you think?\n\nPricing page in Claude wrote this:\n\n{long}" to Billing in Codex', item="Billing", who="")
        time.sleep(.4); check("all of a long message is on the card, and the question says where it goes", js("$('item').textContent").count("The build fails") == 40 and "Send this to Billing in Codex?" in js("$('line').innerText").replace("\n", " "), js("$('line').innerText")); shot("hold-long"); push(t="held", yes=False)
        push(t="hold", what="Press Merge pull request", does="Others see it", place="Pull request 12", item="", who="Claude Code"); js("near_(true);1"); time.sleep(.5)
        room = js("(()=>{const w=$('line').getBoundingClientRect(),c=$('cap').getBoundingClientRect(),s=$('sub').getBoundingClientRect(),b=$('yes').getBoundingClientRect();return [w.top-c.top,b.top-s.bottom]})()"); check("a question with lines under it keeps off the edge and off the buttons", min(room) >= 7, room); push(t="held", yes=False)
        push(t="hold", what="Place order", does="This costs money", cost="$1,149.00 or $1,249.00 or $1,349.00", to="ada.lindt.with.a.long.name@practice-company.test, grace@practice-company.test ...", place="Re: Quarterly planning and the budget for next year - Outlook", item="", who=""); time.sleep(.5)
        check("a price, a long recipient and a long place: none of it is cut off", js("$('sub').scrollHeight-$('sub').clientHeight<=4||innerHeight<700&&$('sub').classList.contains('more')") is True, js("[$('sub').scrollHeight,$('sub').clientHeight,innerHeight].join()")); push(t="held", yes=False)
        push(t="hold", what="Send it", does="It is sent", to="ada@practice.test, " * 60 + "last", item="", who=""); time.sleep(.3); check("  more than there is room for fades out, like the box", js("$('sub').classList.contains('more')") is True); push(t="held", yes=False)
        # the question: all of it, and a click that was on its way to something else is not a yes
        js("near_(false);clearTimeout(leave);over=false;1"); place = "the shared folder Quarterly Reports 2026 with everything in it, for all 14 members of Contoso Engineering"
        push(t="job", text="Clean up"); push(t="hold", what=f"Delete {place} for good", item="report.xlsx, " * 60 + "last.xlsx", who="Claude Code"); before = len(went(t="answer")); js("$('yes').click();1"); time.sleep(.2)
        check("a long question is there to the last word", js("$('line').textContent") == f"Claude Code: Delete {place} for good?" and js("$('line').scrollHeight-$('line').clientHeight<=4"), js("[$('line').scrollHeight,$('line').clientHeight].join()")); shot("long-question")
        got = js("[$('rest').hidden,$('rest').textContent,($('line').querySelector('.who')||{}).textContent]"); check("and says how many lines are still to come; who asks is told apart from what", got[0] is False and got[1].endswith(" more lines") and got[2] == "Claude Code: ", got)
        check("a long list fades out where it goes on", js("$('item').classList.contains('more')") and js("$('item').scrollTop=1e6;1") and (time.sleep(.2) or not js("$('item').classList.contains('more')")) and js("$('item').textContent").endswith("last.xlsx"))
        check("a click the moment the card opens is not a yes", len(went(t="answer")) == before); time.sleep(.7); js("$('yes').click();1"); time.sleep(.2); check("a click after that is", [m["yes"] for m in went(t="answer")[before:]] == [True], went(t="answer")[before:])
        push(t="held", yes=True); check("after a yes it works on, and asks for nothing any more", js("$('sub').textContent") == "" and "?" not in js("$('line').textContent") and js("$('main').textContent") == "Stop")
        push(t="hold", what="Delete the old reports", does="Something is deleted or lost", item="", who=""); time.sleep(.8); push(t="hold", what="Delete the old reports", does="Something is deleted or lost", item="", who="", quick=True); js("$('yes').click();1"); time.sleep(.2)
        check("a yes too soon: the same question again, it says why, and the double click after it is none", "That was quick. Read it first" in js("$('sub').textContent") and js("$('line').textContent") == "Delete the old reports?" and len(went(t="answer")) == before + 1, js("$('sub').textContent")); shot("asked-once-more")
        time.sleep(.7); js("$('yes').click();1"); time.sleep(.2); check("then the yes goes out", len(went(t="answer")) == before + 2); push(t="held", yes=True)
        push(t="result", status="done", text="Done: Deleted it.", ms=2000); push(t="hold", what="Start the report agent", item="", who=""); push(t="held", yes=True)
        check("a yes for work in the background leaves no Stop behind", js("busy") == "" and js("$('main').hidden"), js("busy"))
        # everything else that can happen while it asks: the words over Yes stay the question
        push(t="hold", what="Delete the old report", item="", who="Research agent"); push(t="job", text="Open YouTube"); push(t="ring", text="Tea is ready"); push(t="result", status="done", text="Done: Opened YouTube.", ms=900); js("say('','','quiet');1"); push(t="ring", text="Tea is ready")
        check("whatever else happens, the words over Yes stay the question", js("$('line').textContent") == "Research agent: Delete the old report?" and js("!$('ask').hidden"), js("$('line').textContent"))
        push(t="held", yes=False); check("and what happened meanwhile is shown after it", js("$('line').textContent") == "Tea is ready", js("$('line').textContent"))
        js("pc={close(){}};1"); push(t="hold", what="Post", item="Hi", who=""); push(t="ended", why="The connection dropped"); push(t="held", yes=False); check("a call that drops in the middle of a question says so", js("$('line').textContent") == "The connection dropped", js("$('line').textContent")); js("pc={};mood='listening';say('','','quiet');1")
        push(t="job", text="Stop me"); push(t="stopping"); check("stopping is grey at once", js("document.body.classList.contains('stopped')")); push(t="result", status="stopped", text="Stopped.", ms=10)
        # how it ended: a shape, and a check only for what was seen to be done
        ends = {}
        for st in ("done", "unproven", "unverified", "fail", "error", "stopped", "declined", "answer", "ask", "a new word"): push(t="job", text="Try it"); push(t="result", status=st, text="Something came of it.", ms=10); ends[st] = js("['did','unsure','failed','halted'].filter(x=>document.body.classList.contains(x)).join()")
        check("each ending has its shape, and only done has the check", ends == {"done": "did", "unproven": "unsure", "unverified": "unsure", "fail": "failed", "error": "failed", "stopped": "halted", "declined": "halted", "answer": "", "ask": "", "a new word": "unsure"}, ends)
        for st, words in (("unproven", "Save it|Not sure it worked"), ("fail", "Save it|Did not work"), ("done", "Clicked Save|")): push(t="job", text="Save it"); push(t="step", text="Clicked Save", ok=True, do="click"); push(t="result", status=st, text="Something came of it.", ms=10); got = js("$('line').textContent+'|'+$('sub').textContent"); check(f"in a call, before the voice speaks: {st}", got == words, got)
        push(t="result", status="done", text="Claude: 3 steps done", ms=10, ran=True); check("steps that only ran get none", not js("document.body.classList.contains('ended')"))
        push(t="result", status="done", text="Done: Saved it.", ms=10); push(t="job", text="And close it"); check("new work takes it away", not js("document.body.classList.contains('ended')")); push(t="result", status="stopped", text="Stopped.", ms=10)
        push(t="mode", to="dictate", text="and the second point is that we really need all of the numbers before Friday"); check("typing along: the newest words", js("$('line').textContent").endswith("before Friday"), js("$('line').textContent")); push(t="mode", to="")
        # Talk stays under the mouse that is on its way to it
        mid = "(()=>{const r=$('main').getBoundingClientRect();return Math.round(r.x+r.width/2)})()"
        js(RESTS); js("near_(true);1"); push(t="job", text="Book a train"); push(t="step", text="Opened Trainline", ok=True); push(t="step", text="Clicked Search", ok=False); time.sleep(.5); spots = "['main','end'].map(i=>{const r=$(i).getBoundingClientRect();return [r.x,r.y]})"; rows = "$('trail').hidden?[]:[...$('trail').children].map(e=>[...e.children].map(x=>x.textContent))"; was = js(spots)
        for f in (dict(text="Scrolled down"), dict(text="Scrolled down"), dict(text="Opening Mail", doing="open"), dict(text="Opened Mail", do="open")): push(t="step", ok=True, **f)
        time.sleep(.5); check("the mouse on it while it works: what was asked and the last steps, a failed one with a word", (got := js(rows)) == [["Book a train"], ["Opened Trainline"], ["Clicked Search", "failed"], ["Scrolled down", "\u00d72"]], got); check("  Stop and End did not move for them", js(spots) == was, (was, js(spots)))
        both = "$('line').textContent+'|'+$('sub').textContent"; push(t="step", text="Clicked Buy", ok=False, do="click"); one = js(both); push(t="step", text="It is away. I go on when it is back.", ok=False); two = js("$('sub').textContent"); push(t="step", text="Clicked Next", ok=True, do="click"); check("a step that failed says so without the mouse, and only that one", (one, two, js(both)) == ("Clicked Buy|Did not work", "", "Clicked Next|"), (one, two, js(both)))
        push(t="hold", what="Send it", item="", who=""); time.sleep(.3); gone = js(rows); push(t="held", yes=True); push(t="result", status="done", text="Done: Sent.", ms=900); push(t="job", text="Open YouTube"); time.sleep(.4); check("  none of it under a question, nor with the next job", (gone, js(rows)) == ([], []), (gone, js(rows))); push(t="result", status="done", text="Done: x", ms=100); js(RESTS)
        js("pc=null;mood='idle';learned=3;rest();1"); time.sleep(.4); a = js(mid); js("near_(true);1"); time.sleep(.4); b = js(mid); check("Talk stays where it is when the mouse comes", a == b and js("!$('tools').hidden"), (a, b)); shot("ready-near"); js("near_(false);1"); time.sleep(.5)
        push(t="result", status="done", text="The shop on Mill Street is open until six today. " * 12, ms=900); js("near_(true);1"); time.sleep(.5); low = js("[document.body.classList.contains('long')||!!document.querySelector('.long'),$('cap').getBoundingClientRect().bottom-$('main').getBoundingClientRect().bottom]"); check("beside a long answer Talk stays at the bottom", low[0] and low[1] <= 14, low); js("near_(false);1"); time.sleep(.5)
        # errors, no sound
        push(t="broken", why="No such file: " + "C:" + "/somewhere/deep" * 9 + "/" + "model.bin"); js("near_(true);1"); time.sleep(.3); check("an error can be read to the end", js("$('sub').scrollTop=1e6;$('sub').scrollTop+$('sub').clientHeight>=$('sub').scrollHeight-2&&$('sub').clientHeight>60") and js("$('sub').textContent").endswith("model.bin")); js("near_(false);1"); time.sleep(.5)
        push(t="ready", learned=9); js("host.mic=async()=>'granted';ctx=new AudioContext();mic=pretend();ear=meter(mic);pc={};mood='listening';muted=false;say('','','quiet');listen();1"); time.sleep(13.5)
        check("a dead microphone is told", js("$('line').textContent+'|'+$('sub').textContent") == "Your microphone is silent|Is it muted or switched off?", js("$('line').textContent")); shot("no-sound"); js("ear=null;mic=null;say('','','quiet');1")
        # whose turn it is, by the outline of the mark alone: the middle against the two ends
        sound, tall = "({level:()=>%s,bands:()=>new Uint8Array(256).fill(200)})", "(()=>{const h=[...document.querySelectorAll('#mark i')].map(b=>b.offsetHeight);return [h[2],h[0],h[4]]})()"; js("pc={};busy='';held=false;1"); seen = {}
        for name, you, her in (("rest", 0, 0), ("his", .2, 0), ("its", 0, .3), ("both", .1, .3), ("after", 0, 0)): js(f"ear={sound % you};mouth={sound % her};stir();1"); time.sleep(1.2); seen[name] = js(tall)
        js("ear=null;mouth=null;1"); check("the mark: his voice is tall in the middle, its own at both ends, and it rests when nothing sounds", seen["his"][0] > 1.5 * max(seen["his"][1:]) and all(1.5 * seen[k][0] < min(seen[k][1:]) for k in ("its", "both")) and seen["rest"] == seen["after"] and len(set(seen["rest"])) == 1, seen)
        # a screen reader
        js("$('aloud').textContent='';1"); push(t="heard", text="and this is me talking", final=False); time.sleep(.6); quiet = js("$('aloud').textContent"); js("pc=null;1"); push(t="saying", text="It is four."); time.sleep(.6)
        check("a screen reader gets the answers, not his own words", quiet == "" and js("$('aloud').textContent") == "It is four." and js("$('cap').ariaLabel") == "TerpPilot, no call", (quiet, js("$('aloud').textContent"), js("$('cap').ariaLabel")))
        # he is in a video call, so what comes in is written, without the bell (lab/meetings_test.py)
        js("pc={};mood='listening';window.rang=0;chime=()=>{rang++};say('','','quiet');1"); push(t="saying", text="Said aloud anyway."); time.sleep(.3); spoken = js("$('line').textContent"); push(t="saying", text="You are in a call in Zoom, so I write it. Tea is ready", quiet=True); time.sleep(.4)
        check("in his video call it is written, and nothing rings", "Said aloud" not in spoken and "so I write it" in js("$('line').textContent+$('sub').textContent") and js("rang") == 0, (spoken, js("$('line').textContent"), js("rang"))); shot("written"); push(t="ring", text="Tea is ready"); time.sleep(.3); check("outside one it rings", js("rang") == 1); js("rang=0;1"); push(t="ring", on=True, text="Call Ben", alarm=False, loud=0, quiet=True); time.sleep(.6); check("a reminder stands there without a sound", js("rang") == 0 and "Call Ben" in js("$('bell').textContent"), js("rang")); push(t="rung", text=""); js("pc=null;1")
        cues(js, push); moves(server, js, push); clearing(server, js, push); stuck(js, push, server)
        # a film over the whole screen
        js("rest();1"); here = server.windows["overlays"][0]; box = dict(x=here["x"], y=here["y"], w=here["w"], h=here["h"]); push(t="shell", do="full", box=box); time.sleep(.3); st = ask(server, state=True)
        ask(server, cursor=dict(x=round(st["at"]["x"]), y=round(st["at"]["y"] - 20))); time.sleep(.3); check("resting over a film: gone, and clicks go to the film", js("$('cap').offsetWidth") == 0 and ask(server, state=True)["solid"] is False)
        push(t="hold", what="Post", item="Hi", who=""); time.sleep(.3); check("a question still comes", js("$('cap').offsetWidth") == 380); push(t="held", yes=False); js("rest();1"); push(t="shell", do="full", box=None); time.sleep(.3); check("and it is back after the film", js("$('cap').offsetWidth") == 208, js("[$('cap').offsetWidth,document.body.className,text.join()].join(' / ')"))
        screens(server, js, push)
        # the call drops while it works: the work stays on the bar, and it rings again by itself. A stand-in for the call and for every microphone
        js("""window.mics=[];window.other='A';const M=navigator.mediaDevices;M.getUserMedia=async()=>{ctx=ctx||new AudioContext();const s=ctx.createMediaStreamDestination().stream;if(window.other==='none')throw new DOMException('x','NotFoundError');mics.push(s);return s};
            M.enumerateDevices=async()=>[{kind:'audioinput',deviceId:'default',label:window.other,groupId:''}];
            window.RTCPeerConnection=class{constructor(){this.connectionState='new';this.iceGatheringState='complete';this.sent=[]}addTrack(t){this.sent.push({track:t,replaceTrack:async t=>{this.sent[0].track=t}})}getSenders(){return this.sent}createDataChannel(){return this.dc={readyState:'open'}}
            async createOffer(){return {}}async setLocalDescription(){this.localDescription={sdp:'v=0'}}close(){this.connectionState='closed'}state(s){this.connectionState=s;this.onconnectionstatechange()}};pc=null;mood='idle';ready=true;how='chatgpt';busy='';holding=false;call();1""")
        time.sleep(.5); js("pc.dc.onopen();1"); check("a call is open", js("live()") and js("mics.length") == 1); push(t="job", text="Post this"); push(t="hold", what="Post", item="Hello world")
        n0 = len(went(t="end", dropped=True)); js("pc.state('disconnected');pc.connectionState='connected';1"); time.sleep(5.3); check("a short gap in the wireless ends nothing", js("live()") and len(went(t="end", dropped=True)) == n0, went(t="end")[n0:])
        js("pc.state('failed');1"); time.sleep(.2); check("the call drops: the question stays open", js("!pc&&holding&&!$('ask').hidden") and len(went(t="end", dropped=True, back=True)) == 1, went(t="end")[-1:])
        push(t="held", yes=True); push(t="ended", why="The connection dropped. I call back when it is there", kept=True); check("and so does the Stop", js("!!busy&&$('main').textContent==='Stop'")); shot("dropped")
        push(t="again", back=True); time.sleep(.5); js("pc.dc.onopen();1"); check("it is back: the call opens again and the work is still there", js("live()&&!!busy") and js("mics.length") == 2)
        push(t="result", status="done", text="Posted.", ms=900)
        js("window.other='B';navigator.mediaDevices.dispatchEvent(new Event('devicechange'));1"); time.sleep(1.2); check("another microphone: the call goes on with that one", js("mics.length===3&&mic===mics[2]&&pc.sent[0].track===mics[2].getAudioTracks()[0]&&mics[1].getAudioTracks()[0].readyState==='ended'"), cap()[2])
        js("navigator.mediaDevices.dispatchEvent(new Event('devicechange'));1"); time.sleep(1); check("a device that is none of its business changes nothing", js("mics.length") == 3)
        js("$('mute').click();window.other='none';mic.getAudioTracks()[0].stop();navigator.mediaDevices.dispatchEvent(new Event('devicechange'));1"); time.sleep(1.2); check("unplugged and none left: it says so, and the call stays", "microphone is gone" in " ".join(cap()[2]) and js("live()"), cap()[2])
        js("window.other='C';navigator.mediaDevices.dispatchEvent(new Event('devicechange'));1"); time.sleep(1.2); check("plugged in again: it goes on, and stays muted", js("mics.length===4&&mic===mics[3]&&muted&&!mic.getAudioTracks()[0].enabled"))
        n0 = js("mics.length"); push(t="ended", why="The connection dropped. I call back when it is there", kept=True); push(t="again", back=True); time.sleep(.4); check("he was muted when it dropped: the microphone does not open by itself", js("!pc&&!mic") and js("mics.length") == n0 and "is back" in " ".join(cap()[2]), cap()[2])
        js("call();1"); time.sleep(.4); js("pc.dc.onopen();$('mute').click();1"); n0 = js("mics.length"); push(t="again", fresh=True); time.sleep(.5); check("a call he had muted comes back muted, with a new conversation", js("!!pc&&muted&&!keyed&&!mic.getAudioTracks()[0].enabled") and js("mics.length") == n0 + 1)
        js("pc.dc.onopen();1"); check("and it does not say that it listens", js("text[0]") == "", js("text[0]")); js("$('mute').click();1"); check("the button opens it", js("!muted&&mic.getAudioTracks()[0].enabled"))
        js("call();1"); time.sleep(.4); js("pc.dc.onopen();1"); n0 = js("mics.length"); push(t="ended", why="The PC was asleep, so the call ended. Press Talk to go on", kept=True); time.sleep(.3); check("after a sleep the microphone is off", js("!pc&&!mic") and js("mics.length") == n0)
        # calm
        loops = js("document.getAnimations().filter(a=>a.effect.getTiming().iterations===Infinity).length"); check("nothing runs on and on", loops == 0 and "infinite" not in (Path(app.HERE) / "ui/capsule.html").read_text("utf-8") + (Path(app.HERE) / "ui/overlay.html").read_text("utf-8"))
        check("no light is asked for any more", not went(t="glow") and not (Path(app.HERE) / "glow.py").exists())
        trouble = went(t="shell trouble") + went(t="shell crash"); check("no trouble in the window", not trouble, trouble[:2])
    finally:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
    print("FAILED: " + ", ".join(failed) if failed else "bar: all good"); os._exit(bool(failed))


if __name__ == "__main__":
    main()
