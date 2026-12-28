"""The panel in the real app, on the hidden desktop: typed requests, a scripted planner, an agent that asks. No real model, no microphone, no call.
    TERPPILOT_LAB=panel python lab/aside.py lab/panel_look_test.py"""
from here import LAB, ROOT, SCRATCH
import json, shutil, sys, threading, time
from pathlib import Path
import choices_test as C                    # its pretend model server, and a setup file of its own
from choices_test import check, until
sys.path[:0] = [ROOT, LAB]
import app, app_test, bar_test, workers
OUT = Path(app_test.OUT).parent / "panel-look"; OUT.mkdir(parents=True, exist_ok=True); PORT = 47673
JOB = '{"do":"work","act":"start","name":"Invoices","ask":"delete the old invoices"}\n{"do":"done","say":"An agent is on it."}'          # he never said delete, so he is asked


class Fake:
    """Claude Code without Claude: it takes its orders and does nothing."""
    def __init__(self): self.orders, self.unread, self.worker, self.ready, self.p, self.n, self.box, self.job = [], set(), None, threading.Event(), self, -1, None, workers.bundle(); self.ready.set()
    def poll(self): return None
    def ask(self, *_, **__): pass
    def tell(self, text): self.orders.append(text)
    def close(self): pass


def old(path):
    """Yesterday's log: ten scrolls in a row, a long request, and one of which only the beginning was kept."""
    path.mkdir(parents=True, exist_ok=True); at, out = time.time() - 86400, []
    def row(goal, say="Done: Scrolled down.", **more):
        nonlocal at; at += 1; out.append(json.dumps(dict(at=at, kind="step", text="Scrolled down", ok=True))); out.append(json.dumps(dict(at=at, kind="result", status="done", say=say, ms=90))); out.append(json.dumps(dict(at=at, kind="trace", goal=goal, way="reflex", **more)))
    row("y" * 80); row("open the door " * 9, whole="open the door " * 9)
    for _ in range(10): row("scroll down")
    row("pause", "Done: Paused."); row("scroll down"); (path / "2026-01-01_typed.jsonl").write_text("\n".join(out) + "\n", "utf-8")


def agent_views(js):
    """An old form can still receive Enter before the panel redraws. Keep all sends in this page."""
    result = js("""(()=>{
      const saved=[ws,apps,writing,typed,sent,open,turns,$('told').textContent],messages=[];
      try{
        ws={readyState:1,send:s=>messages.push(JSON.parse(s))};apps=[];writing=null;
        typed=new Map();sent=new Map();open=new Set();turns=new Map();
        return ['OMP','Tern'].map(app=>{
          const id='same',key=app+'/'+id,
            list=view=>agentEvent({do:'list',apps:[{app,agents:[{id,name:'Notes',state:'working',view}]}]}),
            reply=(view,text)=>agentEvent({do:'answer',app,id,view,text}),
            field=()=>alike_('to ')[0],compose=()=>alike_('say ').find(b=>b.dataset.k==='say '+key).click(),
            type=text=>{field().value=text;field().oninput();return field().form};
          messages.length=0;list('first');draw();compose();const stale=type('Private draft');
          reply('first','Old answer');list('second');stale.requestSubmit();draw();
          if(messages.length||writing||typed.size||sent.has(key))return 'carried over';
          compose();if(field().value)return 'old text';
          type('Fresh question');list('second');draw();field().form.requestSubmit();
          const [m]=messages;
          if(messages.length!==1||m.do!=='send'||m.app!==app||m.id!==id||m.view!=='second'||m.text!=='Fresh question')return 'wrong send';
          const ack=view=>agentEvent({do:'sent',app,id,view,ok:true,name:'Notes',dispatch_only:app==='Tern'});
          ack('first');if(sent.get(key)!=='Sending')return 'stale delivery';
          ack('second');draw();
          const status=app==='Tern'?'Passed to Tern':'Delivered';
          if(!$('main').textContent.includes(status)||$('told').textContent!==(app==='Tern'?status:'Delivered to Notes'))return 'wrong status';
          reply('second','Fresh answer');reply('first','Late answer');reply(undefined,'No recipient');draw();
          return $('main').textContent.includes('Fresh answer')&&sent.get(key)
        })
      }finally{
        [ws,apps,writing,typed,sent,open,turns,$('told').textContent]=saved;draw()
      }
    })()""")
    check("a draft and a late reply stay with their recipient even when its ID is reused", result == ["Fresh answer"] * 2, result)


def main():
    A, a = C.serve("Anna", "small-one"); C.choices.SERVERS = {a: "Ollama"}; C.accounts.state, C.accounts.used = lambda who: "in", lambda s=None: []; A.plan.update(say=[JOB])
    C.write(f'[brain]\nuse = "local"\naddress = "{a}"\nmodel = "small-one"\n[voice]\nuse = "none"\n[ears]\nuse = "off"\n[addons]\nuse = ["habits", "workers"]\n')
    workers.WORK, workers.Workers.hatch, workers.Workers.ready = C.HOME / "work", lambda team: Fake(), lambda team: team.tools.set()
    old(C.HOME / "data" / "calls"); server = app.Server(port=PORT, logs=C.HOME / "data" / "calls"); app.DATA = C.HOME / "data"

    def ready(server):
        js = lambda code, where="panel": bar_test.ask(server, window=where, js=code); shot = lambda name: (time.sleep(.3), bar_test.ask(server, window="panel", picture=str(OUT / f"{name}.png")))
        bar = lambda code: js(code, "capsule"); go = lambda page: (js(f"location.hash='{page}';1"), time.sleep(.5)); text = lambda: js("$('main').innerText")
        press = lambda words, n=0: js(f"(()=>{{const b=[...document.querySelectorAll('#main button')].filter(b=>b.textContent==={json.dumps(words)})[{n}];if(!b)return false;b.focus();b.click();return true}})()")
        s = server.session; team = s.host.workers; code = 1
        try:
            until(lambda: getattr(server, "windows", None)); server.push(t="shell", do="open-panel", page="history"); until(lambda: "panel" in server.others.values()); until(lambda: js("rows!==null&&!!rows")); time.sleep(.5)
            # history
            check("ten times the same in a row is one line, and the one after another request is not", js("[...document.querySelectorAll('.head .t')].map(e=>e.innerText)")[:3] == ["scroll down", "pause", "scroll down10 times"], js("[...document.querySelectorAll('.head .t')].map(e=>e.innerText)"))
            js("document.querySelectorAll('.head')[2].click();1"); time.sleep(.1); check("a row opens: what was done, when else, and a button", js("document.querySelectorAll('.row')[2].querySelectorAll('.steps').length") == 1 and "Also at" in text() and "Do it again" in text(), text()[:500]); shot("1-history")
            js("document.querySelectorAll('.head')[2].click();document.querySelectorAll('.head')[4].click();1"); time.sleep(.1); check("no button on half a request", "Do it again" not in text() and "Only part of these words was kept" in text(), text()[-300:])
            js("document.querySelectorAll('.head')[4].click();1")
            js("window.kept_=rows;on({t:'history',rows:['done','answer','ask','turn','stopped','declined','unproven','unverified','fail','error'].map((s,i)=>({at:Date.now()/1000-i,goal:'thing '+i,say:'So it went.',status:s,ms:500,steps:[],again:true}))});1"); ends = "[...document.querySelectorAll('.row')].map(e=>e.className.trim()+'|'+(e.querySelector('.how')?e.querySelector('.how').textContent:''))"; look = js(ends)
            check("red is only what failed, and there is a word for it", look == ["row|"] * 4 + ["row stopped|Stopped", "row stopped|Not done"] + ["row unsure|Not certain"] * 2 + ["row bad|Failed"] * 2, look); js("document.querySelector('[data-k=slips]').click();1"); check("Went wrong shows only those", len(js(ends)) == 4, js(ends)); js("document.querySelector('[data-k=slips]').click();on({t:'history',rows:kept_});1")
            got = []; t = threading.Thread(target=lambda: got.append(s.errand("look into my invoices and clean up", 60))); t.start(); check("the first time it asks", until(lambda: s.pending) and "delete the old invoices" in until(lambda: bar("$('item').textContent")), s.pending)
            n = len(team.all); bar("$('yes').click();1"); time.sleep(.2); check("a yes in the first moment is none", s.pending is not None); time.sleep(.8); bar("$('yes').click();1"); t.join(20); check("after his yes the agent starts", len(team.all) == n + 1, got); until(lambda: team.all[-1].state == "working")
            until(lambda: "look into my invoices" in text()); js("document.querySelectorAll('.head')[0].click();1"); time.sleep(.2); n, asked = len(team.all), len(A.got); press("Do it again"); check("Do it again goes through the planner like new words", until(lambda: len(A.got) > asked) and until(lambda: "Asked again" in text(), 3), text()[:300])
            check("and is asked about again: the old yes is not used", until(lambda: s.pending) and len(team.all) == n, s.pending); press("Do it again"); press("Asked again"); shot("2-again"); time.sleep(.5); check("a second press does not ask twice", s.jobs.empty()); A.plan.update(say=[JOB.split("\n")[1]]); bar("$('no').click();1"); until(lambda: s.active is None); time.sleep(.3)
            check("after a no nothing has happened", len(team.all) == n, [w.name for w in team.all])
            # the window he was in stays the one that is meant, not this one
            here = s.desktop.current(); check("the panel is never the window a request is about", not here or here.at["window_id"] != server.windows.get("panel"), here and here.at)
            js("$('find').focus();$('find').value='scr';$('find').oninput();$('find').setSelectionRange(1,1);told('x','y');1"); check("somebody who is typing a search keeps his place", js("[document.activeElement.id,$('find').value,$('find').selectionStart].join()") == "find,scr,1", js("[document.activeElement.id,$('find').value,$('find').selectionStart].join()")); js("$('find').value='';$('find').oninput();1")
            # agents
            w = team.all[-1]; done = team.add("Desks", "compare"); done.begun = done.ended = time.time(); done.state, done.result = "done", "Three desks fit. " * 20; done.card(); fail = team.add("Export", "x"); fail.begun = fail.ended = time.time(); fail.state, fail.result = "failed", "The page asked for a sign-in."; fail.card(); busy = team.add("Music", "x"); busy.state, busy.begun, busy.step = "working", time.time(), "Reading rtings.com"; busy.card()
            answers = []; t = threading.Thread(target=lambda: answers.append(w.ask_him("Run this on your PC", "npm install --prefix invoices")), daemon=True); t.start(); until(lambda: s.pending); time.sleep(.7); go("agents")
            look = js("[...document.querySelectorAll('.item')].map(e=>[e.querySelector('.t').innerText,e.querySelector('.o').innerText,e.querySelector('.dot').className,getComputedStyle(e.querySelector('.dot')).backgroundColor,e.querySelector('.dot').ariaLabel])"); by = {x[0]: x for x in look}
            check("who waits is first, with what it wants", look[0][:2] == ["Invoices", "Run this on your PC: npm install --prefix invoices"], look); check("working is a ring, a new result is filled", by["Music"][3] == "rgba(0, 0, 0, 0)" and by["Desks"][3] == "rgb(182, 255, 59)" and (by["Music"][4], by["Desks"][4]) == ("Working", "New result"), look); check("the list says it at the side", js("$('n-agents').textContent+' '+$('n-agents').className") == "1 waiting ask"); shot("3-agents")
            agent_views(js)
            js("document.querySelector('[aria-label=\"Stop: Music\"]').focus();1"); busy.step = "Reading another page"; busy.card(); time.sleep(.4); check("a row is drawn anew: the keyboard stays on its button, and that says whose it is", js("document.activeElement.ariaLabel") == "Stop: Music", js("document.activeElement.ariaLabel"))
            bar("holding=false;keys=false;say('Terp','','quiet');1"); check("(the card is gone from the bar)", bar("$('ask').hidden")); press("Answer"); check("Answer puts the question in the bar", until(lambda: not bar("$('ask').hidden")) and "npm install --prefix invoices" in bar("$('item').textContent+$('line').textContent"), bar("$('item').textContent"))
            time.sleep(.4); check("the keyboard is on it, and on no button", bar("[document.hasFocus(),document.activeElement.id].join()") == "true,ask", bar("[document.hasFocus(),document.activeElement.id].join()")); check("nothing was answered", w.state == "needs_you" and s.pending and not answers and js("document.querySelector('.item .t').innerText") == "Invoices"); shot("4-answer")
            time.sleep(.5); bar_test.ask(server, window="capsule", keys=[dict(type="keyDown", keyCode="Return"), dict(type="keyUp", keyCode="Return"), dict(type="keyDown", keyCode="Space"), dict(type="keyUp", keyCode="Space")]); time.sleep(.3); check("Enter and Space on it are no yes", s.pending and not answers)
            bar_test.ask(server, window="capsule", keys=[dict(type="keyDown", keyCode="Y", modifiers=["alt"]), dict(type="keyUp", keyCode="Y", modifiers=["alt"])]); t.join(5); check("Alt + Y is", answers == [True] and w.state == "working", (answers, w.state))
            time.sleep(.7); until(lambda: js("document.querySelectorAll('.b.ask').length") == 0); press_ = "document.querySelector('[data-k=\"job %s\"]')" % done.id; js(press_ + ".click();1"); time.sleep(.2); check("a long result opens in full, and is not new any more", js(press_ + ".getAttribute('aria-expanded')") == "true" and js(press_ + ".closest('.item').querySelector('.dot').className") == "dot done", js(press_ + ".closest('.item').querySelector('.dot').className"))
            go("memory"); check("what he has seen is not new any more", js("[...work.values()].filter(fresh).length") == 0); go("agents"); check("but one that failed stays red", js("document.querySelectorAll('.dot.failed').length") == 1); go("memory"); w.stop(); busy.stop()
            # timers, with a clock of our own in the page
            s.errand("set a timer for 12 minutes for the tea", 20); s.errand("set a timer for 90 minutes for the oven", 20); go("routines"); left = lambda: js("[...document.querySelectorAll('.do .ms')].map(e=>e.innerText)"); check("a timer says what is left", left() == ["12 min left", "1 h 30 min left"], left()); check("and it can be seen from every page", js("$('n-routines').textContent") == "12 min", js("$('n-routines').textContent"))
            js("window.on_=0;window.real=Date.now;Date.now=()=>real()+on_;window.seen_=0;new MutationObserver(m=>{seen_+=m.length}).observe(document.body,{subtree:true,childList:true,characterData:true});on_=61000;1"); time.sleep(1.4); check("a minute later one less", left() == ["11 min left", "1 h 29 min left"], left()); n = js("seen_"); time.sleep(2.5)
            if js("seen_") != n: n = js("seen_"); time.sleep(2.5)             # a minute of them may just have ended: its line and the number beside "Routines"
            check("nothing is drawn while nothing changes", js("seen_") == n, (n, js("seen_"))); shot("5-timers")
            js("on_=720000-31000;1"); time.sleep(2.3); n = js("seen_"); check("in the last minute it counts seconds", left()[0].endswith(" s left") and n > 2, (left(), n)); server.push(t="shell", do="close-panel"); time.sleep(1); n = js("seen_"); time.sleep(2.5); check("nobody sees it: nothing runs", js("[document.hidden,seen_]") == [True, n], (js("[document.hidden,seen_]"), n))
            js("on_=0;1"); server.push(t="shell", do="open-panel", page="routines"); time.sleep(1); check("open again: right at once", left()[0] in ("12 min left", "11 min left"), left()); press("Remove", 0); time.sleep(.6); check("Remove asks once more", len(s.timers.list) == 2); press("Sure?"); until(lambda: len(s.timers.list) == 1); time.sleep(.3); check("Remove takes that one off", left() == ["1 h 30 min left"] or left() == ["1 h 29 min left"], left())
            check("what is not set up is one short text, not empty headings", js("[...document.querySelectorAll('h2')].map(e=>e.innerText)") == ["Alarms and timers"] and js("document.querySelectorAll('.empty').length") == 1, text())
            # settings
            go("settings"); until(lambda: "Planning" in text()); time.sleep(.5); check("nine groups", js("[...document.querySelectorAll('h2')].map(e=>e.innerText)") == ["Sound", "What it runs on", "Keys", "Dictation", "What it can do", "Limits", "Games and streams", "Privacy", "When something does not work"], js("[...document.querySelectorAll('h2')].map(e=>e.innerText)"))
            names = js("[...document.querySelectorAll('.set .t')].map(e=>e.innerText)"); want = ["Silent", "Planning", "Hard questions", "Voice", "Ears", "Language", "Start and end a call", "Hold to talk", "Start with a phrase", "Hold to dictate", "Tidy up after dictating", "Your words", "Add-ons", "Say every step out loud", "Size of Terp itself", "Hear what the PC plays", "Read my notifications", "Let other agents use this PC", "Use it from your phone", "Say when an agent waits", "So that nothing uses up your plan", "Leave games alone", "Short answers in a game", "Turn the game down while it talks", "No pop-ups while you stream", "Say when your stream has trouble", "A click for yes while you stream", "What leaves this PC", "Show in recordings and streams", "Look for new versions", "What is kept", "Always asks first", "Health check"]
            check("every setting is there once", [x for x in names if x != "Type instead of talking"] == want, sorted(set(names) ^ set(want)) or names); check("nothing sends him to a file", "setup.example" not in text())
            check("two lines at most under a name, but all of what leaves the PC", js("[...document.querySelectorAll('.set')].filter(e=>e.querySelector('.t').innerText!=='What leaves this PC'&&e.querySelector('p').offsetHeight>42).map(e=>e.innerText)") == [], js("[...document.querySelectorAll('.set')].map(e=>[e.querySelector('.t').innerText,e.querySelector('p').offsetHeight])")); print("     height closed:", js("$('main').scrollHeight"), "in a window of", js("innerWidth+' x '+innerHeight")); shot("6-settings")
            js("(b=>{b.focus();b.click()})(document.querySelector('[data-k=\"more Hear what the PC plays\"]'));1"); time.sleep(.2); check("More shows the rest, and the keyboard stays", "never on disk" in text() and js("document.activeElement.dataset.k||''") == "more Hear what the PC plays", js("document.activeElement.dataset.k||''"))
            js("document.querySelector('[data-k=\"open tongue\"]').click();1"); time.sleep(.1); js("document.querySelector('[data-k=\"tongue de\"]').click();1"); check("another language, from the closed row", until(lambda: server.settings["language"] == "de")); time.sleep(.3); check("and the row says so once it is closed", js("document.querySelector('[data-k=\"open tongue\"]').click(),$('main').innerText.includes('Deutsch')")); server.set(language="en")
            js("document.querySelector('[data-k=\"sw Let other agents use this PC\"]').click();1"); time.sleep(.4); check("switching other agents on shows the line for them", "claude mcp add" in text() and server.settings["agents"] is True); js("document.querySelector('[data-k=\"sw Let other agents use this PC\"]').click();1"); time.sleep(.3); check("and off takes it away", "claude mcp add" not in text() and server.settings["agents"] is False)
            zoom = js("devicePixelRatio")               # Windows counts in real pixels, the page in its own
            for wide, high in ((720, 480), (1040, 720), (1600, 1000)):
                app.ctypes.windll.user32.SetWindowPos(app.native.w.HWND(server.windows["panel"]), None, 0, 0, round(wide * zoom), round(high * zoom), 0x16); time.sleep(.5); check(f"the window is {wide} wide", abs(js("innerWidth") - wide) < 24, js("innerWidth+' x '+innerHeight"))
                for page in ("history", "agents", "routines", "lists", "memory", "settings"): go(page); check(f"{page} is the page that opens", js("$('main').querySelector('h1').textContent") == page.capitalize(), text()[:80]); check(f"{page} at {wide} x {high}: nothing sticks out", js("$('main').scrollWidth<=$('main').clientWidth&&document.documentElement.scrollWidth<=innerWidth&&[...document.querySelectorAll('nav button')].every(b=>b.scrollWidth<=b.clientWidth&&[...b.children].every(e=>e.offsetHeight<22))")); shot(f"size-{wide}-{page}")
            # the boxes over the bar: what an agent is doing can be read, however many there are
            for i, (name, step) in enumerate((("Microphones under 200 dollars", "Reading rtings.com"), ("Compare standing desks for me", "Comparing three offers"), ("Trip to Lisbon in the spring", "Looking for a hotel"))): server.push(t="work", do="card", id=f"c{i}", name=name, state="working", step=step, seconds=1, result="", files=[])
            time.sleep(.6); chips = bar("[...document.querySelectorAll('.chip em')].map(e=>{const c=document.createElement('canvas').getContext('2d'),t=e.textContent;c.font=getComputedStyle(e).font;let n=0;while(n<t.length&&c.measureText(t.slice(0,n+1)).width<=e.clientWidth)n++;return [t,n]})")
            check("three boxes: at least twelve letters of what each is doing", len(chips) == 3 and all(n >= 12 for _, n in chips), chips); bar_test.ask(server, window="capsule", picture=str(OUT / "7-chips.png"))
            trouble = [m for _, m in list(server.seen.queue) if m.get("t") in ("shell trouble", "shell crash")]; check("no trouble in the window", not trouble, trouble); code = int(C.bad > 0)
        except Exception:
            import traceback; traceback.print_exc()
        print(f"{C.good}/{C.good + C.bad}", "" if C.bad else "panel: all good"); server.result = code or int(C.bad > 0); server.closed.set()
    app.os._exit = lambda code: sys.exit(getattr(server, "result", 1))
    try: app.main(server, C.HOME / "data", ("--test",), ready)
    finally: shutil.rmtree(C.HOME, ignore_errors=True)


if __name__ == "__main__":
    main()
