"""The pages of src/ui in a browser that nobody sees: what they do when the program, Windows or he himself comes at a bad moment. No window, no microphone, no model.
    python lab/pages_test.py"""
from here import LAB, ROOT, SCRATCH
import os, shutil, socket, sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
from playwright.sync_api import Error, sync_playwright
UI, OUT, bad, count = Path(ROOT) / "ui", Path(SCRATCH) / "pages-test", [], [0]


def check(name, ok, seen=""):
    count[0] += 1; print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True); ok or bad.append(name)


def browser(play):
    """Chrome, or Edge, which every Windows has, or the one that came with Playwright."""
    for how in (dict(channel="chrome"), dict(channel="msedge"), {}):
        try: return play.chromium.launch(headless=True, **how)
        except Error as e: why = e
    raise why


def opened(b):
    g = b.new_page(viewport=dict(width=1000, height=900)); g.wrong = []; g.on("pageerror", lambda e: g.wrong.append(str(e))); return g


def tray(b):
    """Windows ticks Mute in the tray's menu by itself, whatever the page makes of the click."""
    g = opened(b); g.add_init_script("window.ticks=[];window.shell={typing(){},front(){},muted:x=>ticks.push(x),on:f=>{window.fromShell=f}}"); g.goto((UI / "capsule.html").as_uri() + "?preview")
    g.evaluate("preview({t:'ready',voice:'local',learned:3});fromShell({do:'mute'})")
    check("Mute in the tray while no microphone is open: the tick goes off again, because nothing is muted", g.evaluate("[ticks,muted]") == [[False], False], g.evaluate("[ticks,muted]"))
    g.evaluate("pc={close(){}};mood='listening';preview({t:'job',text:'Guarda el informe'});preview({t:'step',text:'Guardando...',ok:true,do:'key'});preview({t:'result',status:'done',text:'Listo: Informe.',ms:600,unsaid:true})")
    check("in a call, when nobody says the result: the check stands beside it, not the last step", g.inner_text("#line") == "Listo: Informe.", g.inner_text("#line")); check("  and no error", not g.wrong, g.wrong); g.close()


def boxes(b):
    """The settings ask five parts of the program how things are, and some answer only seconds later: he is typing by then."""
    g = opened(b); g.clock.install(); g.goto((UI / "panel.html").as_uri() + "?preview#settings")
    g.evaluate("window.out=[];ws={readyState:1,send:t=>out.push(JSON.parse(t))};on({t:'settings',words:'',skip:'',inbox:true,phrase:'',language:'en',tongues:[['en','English',true]]})")
    g.fill("#own", "acme = Acme Inc."); g.fill("#sentence", "acme"); g.wait_for_function("out.some(m=>m.t==='try words')", timeout=3000)
    got = g.evaluate("out.filter(m=>m.t==='set'||m.t==='try words')"); check("trying a spelling before it is saved", len(got) == 1 and got[0]["words"] == "acme = Acme Inc." and got[0]["text"] == "acme", got)
    g.evaluate("on({...out.find(m=>m.t==='try words'),text:'Acme Inc.'})"); check("the spelling beside the sentence", g.inner_text("#spelling") == "Acme Inc.")
    g.evaluate("on({t:'veil',why:'sharing'});on({t:'veil',why:''});on({...out.find(m=>m.t==='try words'),text:'Late'})")
    check("screen sharing clears the sample and a late reply stays gone", g.evaluate("!$('sentence').value&&!$('spelling').textContent&&!out.some(m=>m.t==='set')"))
    g.focus("#own"); g.focus("#skip"); check("leaving both boxes saves just the words", g.evaluate("out.filter(m=>m.t==='set')") == [dict(t="set", words="acme = Acme Inc.")])
    g.evaluate("C={brains:[],told:{ears:'ElevenLabs',voice:'Windows',brain:'On this PC',thinker:'On this PC'},addons:[],speech:{ears:[],voice:[]},hears:[{id:'elevenlabs',name:'ElevenLabs'},{id:'auto',name:'On this PC'}],voice:'local',ears:'elevenlabs',voices:[],tried:{},leaves:''};open.add('set voice');draw()")
    voice = lambda: g.inner_text('[data-k="voice local"]')
    check("with Windows speaking and ElevenLabs listening, the voice row says where his sound goes", "ElevenLabs" in voice() and "No sound leaves" not in voice(), voice())
    g.evaluate("C.ears='auto';draw()"); check("only with his own ears as well does the sound stay here", "No sound leaves" in voice(), voice())
    for late, seen in ((dict(t="access", name="Reader <b>One</b>", mode="text"), "Reader <b>One</b> reads"),
                       (dict(t="key", name="Ctrl+Alt+F8"), "Ctrl+Alt+F8")):
        g.evaluate("out.length=0"); g.fill("#own", "Siob"); g.evaluate("m=>on(m)", late); g.clock.run_for(150)
        got = g.evaluate("[document.activeElement.id,document.activeElement.value,out.filter(m=>m.t==='set')]")
        check(f"{late['t']} leaves the word alone until he finishes it", got == ["own", "Siob", []], got)
        g.keyboard.type("han"); g.evaluate("document.activeElement.blur()"); g.clock.run_for(1200)
        got = g.evaluate("out.filter(m=>m.t==='set')")
        check(f"{late['t']} catches up on its own, and the whole word is sent once", seen in g.inner_text("#main") and got == [dict(t="set", words="Siobhan")], got)
    g.evaluate("C=null;draw()")
    for box in ("own", "skip", "own-phrase"):
        for late in ("{t:'obs',say:'OBS is open',has:true,port:4455}", "{t:'skills',rows:[],more:0}", "{t:'agenda',rows:[]}", "{t:'agent',do:'hook',on:false}"):
            g.evaluate("()=>{set.words=set.skip=set.phrase='';draw();out.length=0}"); g.focus("#" + box); g.keyboard.type("Siob"); g.evaluate(f"on({late})"); g.clock.run_for(150); g.keyboard.type("han")
            got = g.evaluate("[document.activeElement.id,document.activeElement.value,out.filter(m=>m.t==='set')]"); check(f"{late[4:late.index(',') - 1]} comes while he types in {box}: he types on, and no half word is kept", got == [box, "Siobhan", []], got)
    g.evaluate("document.activeElement.blur()"); g.evaluate("on({t:'obs',say:'OBS is closed',has:true,port:4455})"); g.clock.run_for(150); check("out of the box: what came is shown", "OBS is closed" in g.inner_text("#main"))
    g.focus("#own"); g.evaluate("on({t:'settings',record:false});document.activeElement.blur()"); g.clock.run_for(250)
    check("he only looked in the box: a switch changed elsewhere still catches up when he leaves it", g.get_attribute('[aria-label="Show in recordings"]', 'aria-checked') == "false"); check("  and no error", not g.wrong, g.wrong); g.close()


def spelling(b):
    """Only the latest sentence in this panel, on this connection, may appear."""
    g = opened(b); g.clock.install()
    g.add_init_script("""window.out=[]; window.WebSocket=class {
        static OPEN=1;
        constructor(){this.readyState=1;queueMicrotask(()=>this.onopen?.())}
        send(t){out.push(JSON.parse(t))}
    }""")
    g.goto((UI / "panel.html").as_uri() + "?preview#settings")
    g.evaluate("connect();on({t:'settings',words:'',language:'en',tongues:[['en','English',true]]})")
    g.fill("#own", "acme = Old"); g.fill("#sentence", "acme"); g.clock.fast_forward(500)
    g.fill("#own", "acme = New"); g.clock.fast_forward(500)
    got = g.evaluate("out.filter(m=>m.t==='try words')")
    check("editing only the word list asks for a fresh spelling", [m["words"] for m in got] == ["acme = Old", "acme = New"], got)
    g.evaluate("""()=>{const [first,last]=out.filter(m=>m.t==='try words');
        on({...last,text:'New <b>literal</b> & $5',note:'<i>note</i>'});on({...first,text:'Old'})}""")
    check("a late reply loses and both the spelling and the note are plain text",
          g.evaluate("[$('spelling').textContent,$('spelling').childElementCount]") == ["New <b>literal</b> & $5\n<i>note</i>", 0])
    g.focus("#sentence"); g.evaluate("on({t:'key',name:'F9'})"); g.clock.fast_forward(500)
    check("a key status update while trying a sentence neither erases nor saves the draft",
          g.evaluate("[$('own').value,$('sentence').value,out.filter(m=>m.t==='set')]") == ["acme = New", "acme", []])
    g.keyboard.press("Tab")
    check("leaving the two fields saves only the edited words",
          g.evaluate("out.filter(m=>m.t==='set')") == [dict(t="set", words="acme = New")])
    g.evaluate("on({t:'settings',words:'acme = New'});on({t:'key',name:'F10'})")
    g.clock.fast_forward(1000)
    check("saving the words preserves the local sample and result without another request",
          g.evaluate("[$('sentence').value,$('spelling').textContent,out.filter(m=>m.t==='try words').length]") ==
          ["acme", "New <b>literal</b> & $5\n<i>note</i>", 2])
    g.fill("#sentence", "acme twice"); g.keyboard.press("Tab")
    g.evaluate("on({t:'settings',words:'acme = New'})"); g.clock.fast_forward(500)
    check("a redraw during the preview delay still requests the new sentence once",
          g.evaluate("out.filter(m=>m.t==='try words').map(m=>m.text)") == ["acme", "acme", "acme twice"])
    g.evaluate("""()=>{const last=out.filter(m=>m.t==='try words').at(-1);
        on({t:'settings',words:'acme = New'});on({...last,text:'New twice'})}""")
    check("an in-flight reply reaches its sentence after a redraw", g.inner_text("#spelling") == "New twice")
    g.evaluate("""()=>{const last=out.filter(m=>m.t==='try words').at(-1);go('history');go('settings');
        on({t:'settings',words:'acme = New'});on({...last,text:'Late'})}""")
    check("leaving Settings discards the sample and prevents a late result on return",
          g.evaluate("!$('sentence').value&&!$('spelling').textContent"))
    g.fill("#sentence", "private"); g.clock.fast_forward(500)
    cleared = g.evaluate("""()=>{const m=out.filter(m=>m.t==='try words').at(-1);on({...m,text:'Private'});
        const shown=$('spelling').textContent==='Private';ws.readyState=3;ws.onclose();on({...m,text:'Late'});out.length=0;
        const e=$('sentence'),gone=!e.value&&!$('spelling').textContent;
        if(!e.readOnly&&!e.disabled){e.value='offline';e.dispatchEvent(new Event('input'))}return shown&&gone}""")
    check("losing the connection clears the sample and its reply", cleared)
    g.clock.fast_forward(1000)
    check("nothing typed offline goes to a new session", g.evaluate("ws.readyState===1&&!out.some(m=>m.t==='try words')"))
    check("  and no error", not g.wrong, g.wrong); g.close()


def undo_time(b):
    """The bar goes back to rest by itself. A short answer needs the same eight seconds for Undo as a long one."""
    g = opened(b); g.clock.install(); g.goto((UI / "capsule.html").as_uri() + "?preview&test")
    for call in (False, True):
        g.evaluate("call=>{preview({t:'ready',voice:'local',learned:3});if(call){pc={close(){}};mood='listening'}preview({t:'job',text:'Move it'});preview({t:'result',status:'done',text:'Done: Moved it.',ms:600,undo:7})}", call)
        g.clock.fast_forward(6800); there = g.is_visible("#undo"); g.clock.fast_forward(2000)
        check(f"Undo stays eight seconds, then goes (in a call: {call})", there and not g.is_visible("#undo"), (there, g.is_visible("#undo")))
    check("  and no error", not g.wrong, g.wrong); g.close()


def link(b):
    """A pasted link, a key or a picture as text: one word of thousands of letters."""
    g = opened(b); g.goto((UI / "capsule.html").as_uri() + "?preview"); g.evaluate("preview({t:'ready',voice:'none',learned:3})")
    took = g.evaluate("(()=>{const t=performance.now();preview({t:'job',text:'open https://practice.test/?a='+'aB3%'.repeat(990)});paint();return performance.now()-t})()"); check("a link of 4000 letters does not hold the bar and its Stop", took < 1500, f"{took:.0f} ms")
    rows = g.evaluate("(()=>{const t='aW.%i'.repeat(80);const r=wrap(t,300);return [r.join('')===t,r.every(x=>wide(x,15)<=300),r.slice(0,-1).every((x,i)=>wide(x+r[i+1][0],15)>300),wrap('i',20),wrap('two words',300)]})()"); check("each line of it is as full as it can be, and nothing is left out", rows == [True, True, True, ["i"], ["two words"]], rows); g.close()


def models(b):
    """He chose one to try, but Look again finds only the other one."""
    g = opened(b); g.goto((UI / "panel.html").as_uri() + "?preview#settings")
    g.evaluate("""window.out=[];ws={readyState:1,send:t=>out.push(JSON.parse(t))};open.add('set brain');
        window.offerModels=models=>on({t:'choices',brains:[{id:'at home',name:'Home',models,model:{brain:'one'}},
          {id:'editor',name:'Editor',types:true,models:['suggestion'],model:{brain:'suggestion'}}],
          absent:[],told:{brain:'Home',thinker:'Home',voice:'Typing',ears:'auto'},addons:[],bad:[],voices:[],hears:[],
          speech:{ears:[],voice:[]},tried:{},leaves:''});offerModels(['one','two'])""")
    g.fill('[data-k="model brain editor"]', 'my-model')
    g.select_option('[data-k="model brain at home"]', 'two'); g.evaluate("offerModels(['one'])")
    g.click('[data-k="try brain at home"]'); g.click('[data-k="try brain editor"]')
    got = g.evaluate("out.filter(m=>m.t==='choose')")
    check("the only one shown is the one tried, but a suggestion never replaces the model he typed",
          got == [dict(t="choose", do="try", what="brain", id=i, model=m) for i, m in (("at home", "one"), ("editor", "my-model"))], got)
    for button, action in (("try brain at home", "try"), ("brain at home", "use")):
        g.evaluate("offerModels(['one','two'])"); g.select_option('[data-k="model brain at home"]', 'two')
        # The click that leaves the box can come before the deferred redraw.
        got = g.evaluate("""k=>{out.length=0; $('own').focus(); const b=document.querySelector('[data-k="'+k+'"]');
            offerModels(['one']); const focused=document.activeElement.id; $('own').blur(); if(b.isConnected)b.click();
            return [focused,out.filter(m=>m.t==='choose')]}""", button)
        check(f"the new list leaves the box alone and the old {action} cannot start a request", got == ["own", []], got)
        g.wait_for_function("!document.querySelector('[data-k=\"model brain at home\"]')", timeout=3000)
        g.evaluate("out.length=0"); g.click(f'[data-k="{button}"]')
        got = g.evaluate("out.filter(m=>m.t==='choose')")
        check(f"a new click can {action} the remaining model", got == [dict(t="choose", do=action, what="brain", id="at home", model="one")], got)
    check("  and no error", not g.wrong, g.wrong); g.close()


def old_press(b):
    """A question is answered elsewhere while the mouse is still down on Yes. The same button is now on a different card."""
    g = opened(b); g.emulate_media(reduced_motion="reduce"); g.goto((UI / "capsule.html").as_uri() + "?preview&test")
    g.evaluate("window.sentHere=[];ws={readyState:1,send:t=>sentHere.push(JSON.parse(t))};preview({t:'ready',voice:'none',learned:3});preview({t:'hold',of:'a',head:'Send A?'})")
    g.wait_for_function("!tooSoon()"); r = g.locator("#yes").bounding_box(); x, y = r["x"] + 32, r["y"] + 20; g.mouse.move(x, y); g.mouse.down()
    g.evaluate("preview({t:'held',gone:true});preview({t:'hold',of:'b',head:'Send B?'})"); g.wait_for_function("!tooSoon()"); g.mouse.move(x + 20, y); g.mouse.up()
    answers = lambda: g.evaluate("sentHere.filter(m=>m.t==='answer').map(m=>m.yes)")
    check("letting go on the next question is no answer to it", not answers(), answers()); g.mouse.click(x + 20, y); check("a new click answers it", answers() == [True], answers()); check("  and no error", not g.wrong, g.wrong); g.close()


def again(b):
    """The real program behind the real page, and the line between them cut, as with every sleep of the PC."""
    import app, handover, teach, type_test
    logs = OUT / "calls"; shutil.rmtree(OUT, ignore_errors=True); logs.mkdir(parents=True)
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); free = s.getsockname()[1]
    server = app.Server(port=free, logs=logs); server.run(); s = type_test.session(server, []); h = s.host; h.push, h.log, h.live, h.s = server.push, lambda *a, **k: None, False, s
    his = handover.Handover(h); his.watch = lambda turn: None; eyes = teach.Teach(h); h.addons = dict(handover=his, teach=eyes); h.clicked = lambda d: app.Host.clicked(h, d); server.session = s
    say = "Your turn: sign in, then I go on"; wait = lambda: his.wait(Fake(rounds=1, say=say, steps=[], kind="password", page=False, window=None), "Show me my invoice", "", Fake(put=lambda r: None), 1)
    g = opened(b); g.goto(f"http://127.0.0.1:{free}/?k={server.key}"); line = lambda: g.evaluate("$('line').textContent")
    def until(ok, most=5):
        end = time.time() + most
        while time.time() < end and not ok(): g.wait_for_timeout(40)
        return ok()
    def there(): check("the page is there", until(lambda: g.evaluate("ready"), 10))
    def cut(meanwhile=lambda: None): g.evaluate("ready=false;ws.close();1"); until(lambda: server.socket is None); meanwhile(); there(); g.wait_for_timeout(500)
    there(); wait(); check("it is his turn, and the bar says so", until(lambda: line() == say), line())
    cut(); check("the line was cut, and he has not done it yet: it still says so", until(lambda: line() == say), line())
    cut(his.take); check("it was over while the line was cut: the bar does not wait for him for ever", until(lambda: "Your turn" not in line()), line())
    wait(); g.reload(); there(); check("a page that begins anew says it as well", until(lambda: line() == say), line()); his.take()
    for rows, end in ((False, "say done"), (True, "say you do the rest")):
        eyes.watch = Fake(on=True, rows=rows, steps=[], end=lambda: []); h.push(t="teach", do="on", text="Watching you", **(dict(end="you do the rest") if rows else {})); until(lambda: line() == "Watching you")
        cut(); check("he is watched, and the bar says so after a cut as well", until(lambda: line() == "Watching you") and end in g.evaluate("text[1]"), (line(), g.evaluate("text[1]")))
        cut(eyes.end); server.push(t="result", status="done", text="Done: Opened.", ms=5); g.wait_for_timeout(300); check("nobody watches any more: the bar does not say so after the next request", "Watching" not in line(), line())
    check("no error in the page", not g.wrong, g.wrong); g.close()


PARTS = [tray, boxes, spelling, undo_time, link, models, old_press, again]

if __name__ == "__main__":
    with sync_playwright() as play:
        b = browser(play)
        for part in PARTS: part(b)
        b.close()
    print(f"{count[0] - len(bad)}/{count[0]}", bad or "", flush=True); os._exit(bool(bad))
