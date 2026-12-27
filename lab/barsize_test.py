"""TerpPilot's own size and contrast: what he says for it, that it is kept and checked, that the window of the bar grows with it, and that every state of the bar stays on a small screen at 200 percent.

    python lab/barsize_test.py            the words, the setting, the window's place (needs Node.js), and the pages in Playwright's own Chromium, without a window
    python lab/barsize_test.py pictures   the same, with pictures of the bar and the settings page at 100 and 200 percent
"""
from here import LAB, ROOT, SCRATCH
import json, os, shutil, subprocess, sys, time, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
os.environ.setdefault("TERPPILOT_LAB", "barsize")
import access, app, barsize, digits, host, scene, undo
from pc import Trouble
OUT = Path(SCRATCH + "/barsize-test"); shutil.rmtree(OUT, ignore_errors=True); OUT.mkdir(parents=True); bad, n = [], 0
UI, SHELL = Path(ROOT) / "ui", Path(ROOT) / "shell"


def check(name, ok, seen=""):
    global n
    n += 1; ok or bad.append(name)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


SAYS = {
    "Make your text bigger.": "bigger", "make your text smaller": "smaller", "make the bar bigger": "bigger", "can you make the bar a bit bigger please": "bigger", "make the bar smaller": "smaller", "make yourself bigger": "bigger",
    "make TerpPilot bigger": "bigger", "make terp's text larger": "bigger", "make the letters on the bar bigger": "bigger", "your text is too small": "bigger", "the bar is too big": "smaller", "increase the size of the bar": "bigger",
    "enlarge your bar": "bigger", "make your text as big as possible": "most", "make the bar twice as big": 200, "make your bar 150 percent": 150, "set your text to two hundred percent": 200, "set the bar to one hundred and fifty percent": 150,
    "make your text normal": "normal", "put the bar back to normal size": "normal", "normal size for the bar": "normal", "reset the size of the bar": "normal", "make the bar bigger again": "bigger"}
CONTRAST = {"stronger contrast on the bar": "strong", "Turn on high contrast on the bar.": "strong", "more contrast on your text": "strong", "give the bar more contrast": "strong", "increase the contrast of the bar": "strong", "make the contrast on the bar stronger": "strong",
            "usual contrast on the bar": "usual", "turn off strong contrast on the bar": "usual", "back to normal contrast on the bar": "usual", "less contrast on the bar": "usual"}
NOT = """make the text bigger|make it bigger|bigger|make everything bigger|make the window bigger|make the taskbar bigger|make the task bar smaller|make the search bar bigger|make the bar chart bigger|make the scroll bar bigger|make the toolbar smaller
zoom in|zoom in on the bar|high contrast on|turn on high contrast|more contrast|raise the contrast of the photo|make the text on the page bigger|make the heading bigger|make this text bigger|make my text bigger|your text|the bar|make the bar|make your text
make your text bigger and bold|make your text bold|make your text shorter|make your point bigger|don't make the bar bigger|never make your text bigger|he said make the bar bigger|I told Sam to make the bar bigger|if you make the bar bigger I can read it
is the bar bigger|the bar is too far away|the bar is too loud|the bar is open until two|how big is the window|how big is the bar chart|what size is the file|raise the bar|lower the bar|we should raise the bar a bit|meet me at the bar|set the bar high
set the bar to 20 percent|set the bar to 300 percent|set the volume to 150 percent|make your text 150|normal size|normal size again|back to normal size|write make your text bigger|type make the bar bigger|read your text|the contrast on the bar is nice|terp is too slow""".replace("\n", "|").split("|")


def spoken():
    pushed = []; b = barsize.Barsize(types.SimpleNamespace(said="", push=lambda **m: pushed.append(m))); q = lambda t: b.quick(t, None) or {}
    wrong = {t: q(t) for t, v in SAYS.items() if q(t).get("size") != v} | {t: q(t) for t, v in CONTRAST.items() if q(t).get("contrast") != v}; check(f"{len(SAYS) + len(CONTRAST)} ways to say it", not wrong, wrong)
    wrong = {t: q(t) for t in NOT if q(t)}; check(f"{len(NOT)} others that sound like it are left alone", not wrong, wrong)
    check("how big is the bar", q("how big is the bar").get("act") == "tell")
    check("registered, after digits, and named on the settings page", list(host.ADDONS).index("digits") < list(host.ADDONS).index("barsize") and __import__("choices").part("barsize")[1])
    check("the planner hears of it only when his words are about it", not b.around() and not b.PROMPT); b.host.said = "I can barely read the letters on your bar"; line = b.around(); check("and then gets both steps", '"do":"barsize","size":"bigger"' in line and '"contrast":"strong"' in line, line)


def setting():
    """The real server: checked, kept in the file, in force at once, told to the windows."""
    server = app.Server(port=47693, logs=OUT / "calls"); pushed = []; push = server.push
    server.push = lambda **m: (pushed.append(m), push(**m)); b = barsize.Barsize(types.SimpleNamespace(said="", push=server.push)); kept = lambda: json.loads((OUT / "settings.json").read_text())
    def say(t):
        step = b.quick(t, None); return step and (b.serve(step) or b.outcome)
    check("usual at first", (access.wants["size"], access.wants["contrast"], access.large()) == (100, "usual", 1), access.wants); check("normal size again: nothing was changed, so it means something else", say("normal size again") is None)
    r = say("make your text bigger"); check("one step bigger, kept, and said", access.wants["size"] == 125 and kept()["size"] == 125 and "125 percent" in r, r); check("the bar and the panel are told", {m["t"] for m in pushed if m.get("size") == 125} == {"access", "settings"}, pushed)
    say("make the bar bigger"); say("make the bar bigger"); r = say("make the bar bigger"); check("four steps, and it says when that was all", access.wants["size"] == 200 and "no bigger" in r, r)
    r = say("normal size again"); check("normal size again, right after", access.wants["size"] == 100 and "normal" in r, r); r = say("make your text smaller"); check("it goes no smaller than usual", access.wants["size"] == 100 and "no smaller" in r, r)
    say("make your bar 200 percent"); b.changed -= 9999; check("much later the bare words are not taken for it", say("normal size again") is None and access.wants["size"] == 200)
    r = say("stronger contrast on the bar"); check("strong contrast", access.wants["contrast"] == kept()["contrast"] == "strong", r); check("twice: it says so", "already" in say("stronger contrast on the bar")); check("asked: size and contrast", say("how big is the bar") == "My bar and my text are at 200 percent, with strong contrast.")
    for f in (dict(size=130), dict(size=0), dict(size=1000), dict(size="big"), dict(size=None), dict(contrast="extreme"), dict(contrast=1)): server.set(**f)
    past = undo.Past(); b.host.terppilot = types.SimpleNamespace(past=past); say("usual contrast on the bar"); say("how big is the bar"); step = dict(do="barsize", act="tell"); b.host.owner = lambda do: b; undo.after(types.SimpleNamespace(past=past, host=b.host), step, None, (past.count, None))
    check("undo that: back to what it was, also after he asked for its size", len(past.done) == 1 and (past.done[-1].back(), access.wants["contrast"])[1] == "strong", [vars(x) for x in past.done])
    check("what is no choice is refused", (access.wants["size"], access.wants["contrast"], kept()["size"], kept()["contrast"]) == (200, "strong", 200, "strong"), access.wants)
    for step in (dict(size="enormous"), dict(size=None), dict(contrast="x"), dict()):
        try: b.serve(step); check(f"a planner's nonsense is told to it: {step}", False)
        except Trouble as e: check(f"a planner's nonsense is told to it: {step}", "can be" in str(e))
    b.serve(dict(size=140)); check("a planner's number is taken to the nearest one", access.wants["size"] == 150)
    (OUT / "settings.json").write_text(json.dumps(dict(size=175, contrast="strong", pace=4))); access.wants.update(size=100, contrast="usual"); app.Server(port=47693, logs=OUT / "calls"); check("a file with a size that is none: that one is as usual, the rest holds", (access.wants["size"], access.wants["contrast"], access.wants["pace"]) == (100, "strong", 4), access.wants)
    b.host.push = lambda **m: None; access.wants["size"] = 100
    try: b.serve(dict(size="bigger")); check("it did not take: that is not called done", False)
    except Trouble as e: check("it did not take: that is not called done", "could not" in str(e))


def drawn():
    """What it writes over the screen."""
    label = lambda k, board=False: next(p for p in scene.Scene(dict(screen=(0, 0, 1366, 768)), 1, board=board, large=k).place([dict(k="ring", on="#it", text="press here to go on")], find=lambda _: [(1200, 700, 1300, 740)])[0]["parts"] if p["k"] == "text")
    a, b = label(1), label(2); check("a label is twice as big, and on the screen", abs(b["s"] / a["s"] - 2) < .1 and b["y"] <= 768 and all(0 <= x <= 1366 for x in ((b["x"], b["x"] + b["w"]) if b["at"] == "start" else (b["x"] - b["w"], b["x"]) if b["at"] == "end" else (b["x"] - b["w"] / 2, b["x"] + b["w"] / 2))), (a, b))
    sent = []; d = digits.Digits(types.SimpleNamespace(said="", screens=lambda: [dict(id=0, x=0, y=0, w=1366, h=768, scale=1.0, main=True)], shell=lambda *a, **k: None, push=lambda **m: sent.append(m)))
    s = digits.Shown.__new__(digits.Shown)
    for size in (100, 200):
        access.wants["size"] = size; s.__dict__.update(grid=None, laid=None, frame=(0, 0, 1366, 768), marks={k: dict(at=(200 * k, 200, 200 * k + 90, 230), role="Button", label="Save") for k in (1, 2, 3)}); d.sent = {}; d.paint(s, types.SimpleNamespace(body=[]))
        check(f"the small numbers at {size} percent", sent[-1]["size"] == 12 * size / 100 and all(200 * k - 40 < x < 200 * k and 0 < y < 768 for k, x, y in sent[-1]["marks"]), sent[-1])
        s.grid = [(0, 0, 1366, 768)]; d.paint(s); check(f"the grid's at {size} percent", sent[-1]["size"] == 17 * size / 100, sent[-1]["size"])
    access.wants["size"] = 100


# ---- main.js itself, with a pretended Electron ------------------------------------------------------
NODE = r"""
const Module=require('module'),{EventEmitter}=require('events'),[,,main,width,height,bar]=process.argv,handlers={},wins=[];
const display={id:1,scaleFactor:1,bounds:{x:0,y:0,width:+width,height:+height},workArea:{x:0,y:0,width:+width,height:height-bar}};
class Win extends EventEmitter{constructor(o){super();this.b={x:o.x,y:o.y,width:o.width,height:o.height};this.webContents=Object.assign(new EventEmitter(),{setAudioMuted(){},setWindowOpenHandler(){},send(){},sendInputEvent(){},isAudioMuted:()=>true});wins.push(this)}
 getBounds(){return{...this.b}}setBounds(b){this.b={...b}}isDestroyed(){return false}isMaximized(){return false}isMinimized(){return false}getNativeWindowHandle(){return Buffer.alloc(8)}}
for(const k of['setContentProtection','loadURL','setAlwaysOnTop','setIgnoreMouseEvents','showInactive','moveTop','show','hide','destroy'])Win.prototype[k]=()=>{};
Win.fromWebContents=w=>w;Win.getAllWindows=()=>wins;process.getCreationTime=()=>Date.now();
const screen=Object.assign(new EventEmitter(),{getAllDisplays:()=>[display],getPrimaryDisplay:()=>display,getDisplayNearestPoint:()=>display,getDisplayMatching:()=>display,dipToScreenRect:(_,r)=>r,screenToDipRect:(_,r)=>r,getCursorScreenPoint:()=>({x:0,y:0})});
const app=Object.assign(new EventEmitter(),{setName(){},setAppUserModelId(){},setPath(){},commandLine:{appendSwitch(){}},requestSingleInstanceLock:()=>true,whenReady:()=>Promise.resolve(),exit(c){process.exit(9)}});
const ses={setSpellCheckerLanguages(){},setPermissionRequestHandler(){},setPermissionCheckHandler(){},setDevicePermissionHandler(){},webRequest:{onBeforeRequest(){}},on(){}};
const fake={app,BrowserWindow:Win,Menu:{setApplicationMenu(){},buildFromTemplate:()=>({})},Tray:class extends EventEmitter{setToolTip(){}setContextMenu(){}},ipcMain:{on:(k,f)=>{handlers[k]=f},handle(){}},nativeImage:{createFromPath(){}},nativeTheme:{},screen,session:{defaultSession:ses},systemPreferences:{getAnimationSettings:()=>({prefersReducedMotion:true})}};
const load=Module._load;Module._load=(n,...a)=>n==='electron'?fake:load(n,...a);global.WebSocket=class{};
const fs=require('fs'),read=fs.read;fs.read=(fd,b,o,l,p,f)=>{f(null,b.write('key 1\n'))};
process.argv=['electron','.','--port=1','--data='+process.env.OUT_FILE];require(main);
setTimeout(()=>{fs.read=read;const cap=wins[0],tell=(w,kind,data)=>handlers.shell({sender:w,senderFrame:{origin:'http://127.0.0.1:1'}},kind,data),out={first:cap.getBounds()};
 cap.emit('ready-to-show');
 const bar_=(z,w,h)=>{const b=cap.getBounds();tell(cap,'rects',[{x:(b.width-w)/2,y:b.height-64-h,w,h}]);const n=cap.getBounds();return{win:n,x:n.x+(n.width-w)/2,y:n.y+n.height-64-h,bottom:n.y+n.height-64,right:n.x+(n.width+w)/2}};
 out.usual=bar_(1,380,300);tell(cap,'grow',2);out.big=bar_(2,760,700);tell(cap,'grow',2);tell(cap,'grow','x');out.odd=cap.getBounds();tell(cap,'grow',2);tell(cap,'grow',99);out.most=cap.getBounds();tell(cap,'grow',1);out.back=bar_(1,380,300);
 tell(cap,'panel','settings');const p=wins.find(w=>w.name==='panel');out.panel=p.getBounds();tell(p,'grow',2);out.panelBig=p.getBounds();tell(p,'grow',1);out.panelBack=p.getBounds();
 console.log(JSON.stringify(out));process.exit(0)},80);
"""


def window():
    if not shutil.which("node"): return print("LOOK  no Node.js here, so the place of the window was left out")
    (OUT / "stand.cjs").write_text(NODE, "utf-8")
    def run(w, h, taskbar):
        r = subprocess.run(["node", str(OUT / "stand.cjs"), str(SHELL / "main.js"), str(w), str(h), str(taskbar)], capture_output=True, encoding="utf-8", timeout=30, env=dict(os.environ, OUT_FILE=str(OUT / "shell.json")))
        try: return json.loads(r.stdout.strip().splitlines()[-1])
        except (IndexError, ValueError): check("main.js runs beside a pretended Electron", False, r.stderr[-600:]); return None
    for w, h in ((1366, 768), (1920, 1080)):
        if not (o := run(w, h, 40)): return
        size = lambda k: (o[k]["win"] if "win" in o[k] else o[k])["width"]
        check(f"{w}x{h}: the window is twice as wide and high at 200 percent, and as before at 100", size("usual") == 760 and size("big") == 1520 and o["big"]["win"]["height"] == 1520 and size("back") == 760 and size("odd") == 760 and size("most") == 1520, o)
        check(f"{w}x{h}: the bar is on the screen, on the same spot at the bottom", all(o[k]["x"] >= 0 and o[k]["right"] <= w and o[k]["y"] >= 0 and o[k]["bottom"] <= h - 40 for k in ("usual", "big", "back")) and o["usual"] == o["back"] and abs(o["big"]["bottom"] - o["usual"]["bottom"]) <= 22, o)
        p = o["panelBig"]; check(f"{w}x{h}: the panel grows as far as the screen lets it, and goes back", p["width"] >= min(w, 2080) and p["x"] >= 0 and p["y"] >= 0 and p["x"] + p["width"] <= w and p["y"] + p["height"] <= h - 40 and o["panel"] == o["panelBack"], o)


# ---- the pages ----------------------------------------------------------------------------------------
STAND = """window.heard_=[];window.require=()=>({contextBridge:{exposeInMainWorld:(n,v)=>{window[n]=v}},ipcRenderer:{send:(c,k,d)=>heard_.push([k,d]),invoke:()=>Promise.resolve(true),on:()=>{}}});
for(const[k,v]of Object.entries({availWidth:%d,availHeight:%d,availLeft:0,availTop:0}))Object.defineProperty(screen,k,{value:v,configurable:true});(()=>{%s})();"""
RATIO = """els=>{const lum=c=>{const f=v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4};return .2126*f(c[0])+.7152*f(c[1])+.0722*f(c[2])},nums=s=>{const m=(s.match(/[\\d.]+/g)||[0,0,0,0]).map(Number);return m.length<4?[...m,1]:m};
 return els.filter(e=>e.offsetParent&&!e.disabled&&[...e.childNodes].some(n=>n.nodeType===3&&n.data.trim())).map(e=>{let layers=[];for(let p=e;p;p=p.parentElement)layers.push(nums(getComputedStyle(p).backgroundColor));let bg=[14,15,12];for(const l of layers.reverse())bg=bg.map((v,i)=>v*(1-l[3])+l[i]*l[3]);
 const c=nums(getComputedStyle(e).color),fg=bg.map((v,i)=>v*(1-c[3])+c[i]*c[3]),a=lum(fg),b=lum(bg);return[(Math.max(a,b)+.05)/(Math.min(a,b)+.05),e.id||e.className||e.tagName,e.textContent.slice(0,40)]}).sort((a,b)=>a[0]-b[0])}"""
NAMELESS = """()=>[...document.querySelectorAll('button,input,textarea,select,[role=dialog],[role=alertdialog],[role=tablist],[role=switch],[role=img],[role=meter]')].filter(e=>!e.closest('[hidden]')&&!(e.getAttribute('aria-label')||(e.getAttribute('aria-labelledby')||'').split(' ').some(i=>document.getElementById(i)?.textContent)||/BUTTON/.test(e.tagName)&&e.textContent.trim())).map(e=>e.outerHTML.slice(0,160))"""


def chromium(p):
    try: return p.chromium.launch()
    except Exception:
        here = Path("/opt/pw-browsers/chromium")            # a build server has one of its own version there
        if here.exists(): return p.chromium.launch(executable_path=str(here))
        raise


def pages(pictures):
    try:
        from playwright.sync_api import sync_playwright
        p = sync_playwright().start(); browser = chromium(p)
    except Exception as e: return print("LOOK  no Chromium of Playwright here, so the pages were left out:", str(e).splitlines()[0][:120])
    import bar_looks
    errors, preload = [], (SHELL / "preload.js").read_text("utf-8")
    def open_(name, w, h, screen, query="?preview", *, touch=False):
        page = browser.new_page(viewport=dict(width=w, height=h), reduced_motion="reduce", has_touch=touch); page.on("pageerror", lambda e: errors.append(str(e))); page.add_init_script(STAND % (*screen, preload)); page.goto((UI / name).as_uri() + query); return page
    small = 1366, 728           # 768 less the taskbar
    def look(page, size, contrast="usual"): page.evaluate("m=>preview(m)", dict(access.told(), size=size, contrast=contrast)); page.wait_for_timeout(40)
    BOX = "()=>{const m=[...document.querySelectorAll('[data-solid]')].filter(e=>e.offsetParent).map(e=>e.getBoundingClientRect()),c=$('cap').getBoundingClientRect(),q=m.filter(r=>r.left<c.right&&r.right>c.left);return[Math.max(...q.map(r=>r.width)),c.bottom-Math.min(...q.map(r=>r.top)),innerHeight-c.bottom]}"
    def states(size, screen, contrast="usual"):
        """Every state of lab/bar_looks.py, one after the other: how high it is, and whether the buttons are there."""
        page = open_("capsule.html", int(760 * size / 100), int(760 * size / 100), screen); look(page, size, contrast); high, wide, wrong = (0, ""), (0, ""), []
        for name, live, near, messages, code in bar_looks.STATES:
            if live: page.evaluate("()=>{pc=pc||{};mood='listening'}")
            elif name != "connecting": page.evaluate("()=>{pc=null;typing=false;busy='';holding=false}")
            page.evaluate("near=>{flash='';near_(near);clearTimeout(leave);over=near;paint();crews()}", bool(near))
            if code[:8] == bar_looks.CALL[:8]: page.evaluate("c=>{(0,eval)(c)}", code)
            for m in messages: page.evaluate("m=>preview(m)", m)
            if code and code[:8] != bar_looks.CALL[:8]: page.evaluate("c=>{(0,eval)(c)}", code)
            if name == "_": continue
            page.evaluate("near=>{over=near;paint()}", bool(near)); page.wait_for_timeout(25); w, h, pad = page.evaluate(BOX); high, wide = max(high, (h, name)), max(wide, (w, name))
            if abs(pad - 64) > 1: wrong.append((name, "room for the shadow", pad))
            if h > screen[1] - 16 or w > screen[0] - 16: wrong.append((name, round(w), round(h)))
            if out := page.evaluate("()=>{const c=$('cap').getBoundingClientRect();return ['yes','no','main','okay','later','end'].filter(i=>{const r=$(i).getBoundingClientRect();return r.width&&(r.left<c.left-1||r.right>c.right+1||r.top<c.top-1||r.bottom>c.bottom+1)})}"): wrong.append((name, out))
            if r := [x for x in page.evaluate(f"()=>({RATIO})([...document.querySelectorAll('#stage *')])") if x[0] < (7 if contrast == "strong" else 4.5)]: wrong.append((name, "hard to read", r[:3]))
            if r := page.evaluate(NAMELESS): wrong.append((name, "no name", r[:3]))
            if pictures and name in ("ready", "listening-near", "ask-mail", "ask-very-long", "said-long-near", "card-full", "type-answer", "type-many-lines"): page.screenshot(path=str(OUT / f"{size}-{contrast}-{name}.png"))
        page.close(); return high, wide, wrong
    for size, screen, contrast in ((100, small, "usual"), (200, small, "usual"), (150, small, "strong"), (200, (1093, 574), "usual")):
        high, wide, wrong = states(size, screen, contrast); check(f"every state at {size} percent, {contrast} contrast, on {screen[0]}x{screen[1]}: on the screen, readable, every button named (highest {high[0]:.0f}, {high[1]}; widest {wide[0]:.0f})", not wrong, wrong)
    page = open_("capsule.html", 760, 760, small); see = lambda js: page.evaluate(js); before = see("()=>$('cap').getBoundingClientRect().height"); look(page, 200)
    check("the page tells its window how much bigger", ["grow", 2] in see("()=>heard_"), see("()=>heard_")[-5:]); page.set_viewport_size(dict(width=1520, height=1520)); page.wait_for_timeout(350)
    r = see("()=>[$('cap').getBoundingClientRect(),heard_.filter(x=>x[0]==='rects').pop()[1][0]]"); check("twice as high, and the window is told where the clicks belong", abs(r[0]["height"] - 2 * before) < 3 and all(abs(r[0][a] - r[1][b]) < 1.5 for a, b in (("x", "x"), ("y", "y"), ("width", "w"), ("height", "h"))), r)
    look(page, 100); check("back: as it was", ["grow", 1] in see("()=>heard_") and abs(see("()=>$('cap').getBoundingClientRect().height") - before) < 1.5); page.close()
    page = open_("capsule.html", 1520, 1520, (1920, 1040)); page.emulate_media(reduced_motion="no-preference"); look(page, 200); page.wait_for_timeout(300)
    film = page.evaluate("async()=>{const c=$('cap'),out=[];preview({t:'hold',what:'Press Send',does:'It is sent',item:'Hello there',who:'',of:1});for(let i=0,t=performance.now();performance.now()-t<420;i++){await new Promise(requestAnimationFrame);const r=c.getBoundingClientRect();out.push([r.height,r.bottom,+c.dataset.tall])}return out}"); hs = [x[0] for x in film]
    check("it still grows smoothly, and ends where it said", len(set(round(h) for h in hs)) > 4 and all(b >= a - .6 for a, b in zip(hs, hs[1:])) and abs(hs[-1] - film[-1][2]) < 1.5 and max(x[1] for x in film) - min(x[1] for x in film) < 1.5, film[:3] + film[-2:]); page.close()
    keyboard(open_, look, small); panel(open_, pictures); check("no page made a mistake", not errors, errors[:4]); browser.close(); p.stop()


def keyboard(open_, look, small):
    """Tab goes round through all that can be pressed, in the order in which it stands there, and each shows that it has the keyboard."""
    page = open_("capsule.html", 760, 760, small); look(page, 100); page.evaluate("()=>{preview({t:'ready',learned:9});pc={};mood='listening';say('','','quiet');near_(true)}"); got = []
    for _ in range(8):
        page.keyboard.press("Tab"); got.append(page.evaluate("()=>{const e=document.activeElement,s=getComputedStyle(e),r=e.getBoundingClientRect();return[e.id,s.outlineStyle!=='none'&&parseFloat(s.outlineWidth)>=2,Math.round(r.top),Math.round(r.left)]}"))
    ids = [x[0] for x in got]; check("bar: Tab goes round in reading order, with a ring", ids[:4] == ["write", "book", "mute", "end"] and ids[4:] == ids[:4] and all(x[1] for x in got), got)
    page.evaluate("m=>preview(m)", dict(t="hold", what="Press Send", does="It is sent", item="", who="", of=1)); r = page.evaluate("()=>{aim(true);return new Promise(ok=>setTimeout(()=>ok([document.activeElement.id,$('ask').getAttribute('role'),$('line').textContent]),80))}"); check("a question gets the keyboard, and its name is the question", r[0] == "ask" and r[1] in ("dialog", "alertdialog") and "Send" in r[2], r)
    order = []
    for _ in range(3): page.keyboard.press("Tab"); order.append(page.evaluate("()=>document.activeElement.id"))
    check("No comes before Yes", order[:2] == ["no", "yes"], order)
    page.evaluate("()=>{preview({t:'held',yes:false});preview({t:'work',do:'card',id:'w1',name:'Microphones',state:'done',result:'Three.',files:[]});card('work/w1')}"); page.wait_for_timeout(80); page.keyboard.press("Shift")
    r = page.evaluate("()=>[document.activeElement.id,$('talk').getAttribute('role'),$('talk').getAttribute('aria-label')]"); check("an agent's answer that gets the keyboard says whose it is", r[0] == "talk" and r[1] and "Microphones" in (r[2] or ""), r); page.close()


SOME = dict(t="settings", record=True, listen=False, words="", language="en", steps=False, keep=30, silence=5, longest=60, agent_minutes=30, agent_steps=300, tongues=[["en", "English", True]], ears=True, client="terppilot.py", **access.wants)


def panel(open_, pictures):
    feed = [dict(SOME), dict(t="key", name="Ctrl + Alt + L", write="Ctrl + Alt + K"), dict(t="memory", do="list", notes=["My dog is called Biscuit", "I live in Utrecht"], meant=[], ways=[]), dict(t="lists", lists=[dict(name="shopping", title="Shopping", items=["milk", "eggs"])]),
            dict(t="history", rows=[dict(at=time.time(), goal="open YouTube", say="Done: Opened YouTube.", status="done", ms=900, again=True, steps=[])]), dict(t="habit", do="list", timers=[dict(name="tea", id=1, text="Tea", at=time.time() + 600, about="Rings at 5")], routines=[dict(name="stream mode", steps=["open OBS"])], watchers=[], schedules=[]),
            dict(t="work", do="card", id="w1", name="Microphones", state="working", step="Reading")]
    for size, contrast, w, h in ((100, "usual", 1040, 720), (200, "usual", 1366, 728), (200, "strong", 1366, 728), (200, "usual", 1920, 1040)):
        page = open_("panel.html", w, h, (w, h)); wrong = []
        for m in feed: page.evaluate("m=>on(m)", dict(m, version="0.5.0", size=size, contrast=contrast) if m["t"] == "settings" else m)
        page.evaluate("()=>on({t:'news',now:'0.5.0',to:'0.5.10'})")
        check(f"sidebar at {size} percent: installed and offered versions fit", page.evaluate("""()=>{
            const v=$('versions');
            return $('installed').textContent==='v0.5.0' && v.innerText.includes('0.5.10') &&
              [...v.querySelectorAll('button')].every(b=>b.offsetWidth && b.scrollWidth<=b.clientWidth+1) && v.scrollWidth<=v.clientWidth+1
        }"""))
        for name in ("history", "agents", "routines", "lists", "memory", "settings"):
            page.evaluate("p=>go(p)", name); page.wait_for_timeout(90)
            if out := page.evaluate("()=>{const m=$('main'),r=m.getBoundingClientRect();return[...m.querySelectorAll('*')].filter(e=>{const q=e.getBoundingClientRect();return q.width&&!e.closest('svg')&&(q.right>r.right+1||q.left<r.left-1)}).map(e=>e.outerHTML.slice(0,90))}"): wrong.append((name, "outside", out[:2]))
            if r := [x for x in page.evaluate(f"()=>({RATIO})([...document.querySelectorAll('body *')])") if x[0] < (7 if contrast == "strong" else 4.5)]: wrong.append((name, "hard to read", r[:3]))
            if r := page.evaluate(NAMELESS): wrong.append((name, "no name", r[:3]))
            if (r := page.evaluate("()=>[...$('main').querySelectorAll('button')].map(e=>e.getAttribute('aria-label')||e.textContent)")) and (twice := {x for x in r if r.count(x) > 1}): wrong.append((name, "two buttons of one name", twice))
            if pictures: page.screenshot(path=str(OUT / f"panel-{size}-{contrast}-{w}-{name}.png"))
        nav = page.evaluate("()=>{const n=document.querySelector('nav');n.scrollTop=9999;const b=[...n.querySelectorAll('button')].pop().getBoundingClientRect();return[b.bottom,innerHeight,b.right-b.left]}"); nav[0] > nav[1] and wrong.append(("the last page cannot be reached", nav))
        check(f"panel at {size} percent, {contrast} contrast, {w}x{h}: fits, readable, every button has a name of its own", not wrong, wrong)
        if size == 100:
            b = page.locator("[data-k='size 200']"); check("the settings page has the size beside the other choices", b.count() == 1 and b.get_attribute("aria-label") == "Size: 200 %" and page.locator("[data-k='size 100']").get_attribute("aria-pressed") == "true")
            page.evaluate("()=>{window.sent_=[];ws={readyState:1,send:t=>{const m=JSON.parse(t);if(m.t!=='meter')sent_.push(m)}}}")
            b.click(); page.locator("[data-k='contrast strong']").click(); check("and sends what he picked", page.evaluate("()=>sent_.filter(m=>m.t==='set')") == [dict(t="set", size=200), dict(t="set", contrast="strong")], page.evaluate("()=>sent_"))
            notices = page.get_by_role("switch", name="Look for new versions", exact=True)
            notices.click()
            check("turning notices off clears the offer even before a session or a settings reply",
                  page.evaluate("()=>sent_.at(-1)") == dict(t="set", news=False)
                  and page.locator('#news').is_hidden() and not page.inner_text('#releaseStatus') and page.locator('#installed').is_visible())
            page.evaluate("()=>on({t:'settings',news:false})")
            page.evaluate("()=>on({t:'news',to:'0.5.10'})")
            check("a late automatic notice stays hidden", page.locator('#news').is_hidden())
            page.evaluate("()=>on({t:'news',to:'0.5.10',requested:true})")
            check("asking aloud still offers the update", page.locator('#update').is_visible())
            notices.click()
            page.locator('#check').click()
            notices.click()
            check("turning off daily notices leaves a manual check in progress", page.locator('#check').is_disabled()
                  and page.evaluate("()=>sent_.slice(-2)") == [dict(t="check updates"), dict(t="set", news=False)])
            page.evaluate("()=>on({t:'checked version',to:'0.5.10',setup:true})")
            page.evaluate("()=>on({t:'settings',news:false})")
            check("before sign-in, a release has instructions instead of inactive buttons", page.locator('#news').is_hidden()
                  and "0.5.10" in page.inner_text('#releaseStatus') and "update.cmd" in page.inner_text('#updateHelp'))
            page.evaluate("()=>on({t:'ready'})")
            check("after sign-in, the same offer has working controls", page.locator('#updateHelp').is_hidden() and page.locator('#update').is_visible())
            page.locator('#check').press("Enter")
            check("checking is separate from the conversation and does not navigate", page.locator('#check').is_disabled()
                  and page.evaluate("()=>[page,sent_.at(-1)]") == ["settings", dict(t="check updates")])
            page.evaluate("()=>on({t:'checked version',failed:true})")
            check("a failed check offers another try and no update", page.locator('#check').is_enabled() and "Try again" in page.inner_text('#releaseStatus') and page.locator('#news').is_hidden())
            page.locator('#check').click()
            page.evaluate("()=>on({t:'checked version',now:'0.5.0',to:''})")
            check("nothing to install", page.inner_text('#releaseStatus') == "Up to date" and page.locator('#news').is_hidden())
            page.locator('#check').click()
            page.evaluate("()=>on({t:'checked version',now:'0.5.0',to:'0.5.10'})")
            page.locator('#changes').click(); page.locator('#update').click()
            check("even with daily checks off the buttons use the existing requests", page.evaluate("()=>sent_.filter(m=>m.t==='type')")
                  == [dict(t="type", text="what's new in the new version"), dict(t="type", text="update yourself")])
            notices.click()
            page.evaluate("()=>on({t:'news',to:'0.5.10',requested:true})")
            notices.click()
            check("changing daily notices neither dismisses the requested offer nor answers the update question",
                  page.locator('#update').is_visible() and page.evaluate("()=>sent_.slice(-2)") == [dict(t="set", news=True), dict(t="set", news=False)])
            for request in (dict(t="checked version", to="0.5.10"), dict(t="news", requested=True, to="0.5.10")):
                notices.click()
                page.evaluate("m=>on(m)", request)
                page.evaluate("()=>on({t:'news',to:'0.5.10'})")
                notices.click()
                check(f"the daily copy cannot take ownership of a {request['t']} offer",
                      page.locator('#update').is_visible() and page.locator('#changes').is_visible()
                      and "0.5.10" in page.inner_text('#releaseStatus'))
            notices.click()
            page.evaluate("()=>{on({t:'checked version',to:'0.5.10',setup:true});on({t:'news',to:'0.5.11'})}")
            check("a distinct newer daily release can still be shown", "0.5.11" in page.inner_text('#releaseStatus'))
            page.evaluate("()=>on({t:'ready'})")
            notices.click()
            check("the requested offer is still available after sign-in and a different daily notice",
                  page.locator('#update').is_visible() and page.locator('#updateHelp').is_hidden()
                  and "0.5.10" in page.inner_text('#releaseStatus'))
            notices.click()
            page.evaluate("()=>{on({t:'news',to:''});on({t:'news',to:'0.5.9'})}")
            check("a cached or empty daily result cannot displace the newer request",
                  page.locator('#update').is_visible() and "0.5.10" in page.inner_text('#releaseStatus'))
            page.locator('#check').click()
            page.evaluate("()=>{on({t:'checked version',to:''});on({t:'news',to:'0.5.11'})}")
            notices.click()
            check("an up-to-date reply retires the old request", page.locator('#news').is_hidden()
                  and "0.5.10" not in page.inner_text('#releaseStatus'))
            page.evaluate("()=>{go('memory')}"); page.wait_for_timeout(50); page.locator("[aria-label='Forget: I live in Utrecht']").focus(); page.evaluate("()=>draw()"); check("the keyboard stays on the button when the page is drawn anew", page.evaluate("()=>document.activeElement.getAttribute('aria-label')") == "Forget: I live in Utrecht")
            page.evaluate("m=>{on(m);draw()}", dict(t="memory", do="list", notes=["My dog is called Biscuit"], meant=[], ways=[])); check("when its button is gone it is on the page, and on no other button", page.evaluate("()=>document.activeElement.tagName!=='BUTTON'&&!!document.activeElement.closest('#main')"), page.evaluate("()=>document.activeElement.outerHTML.slice(0,200)"))
        page.close()

    page = open_("panel.html", 760, 535, (760, 535), touch=True)
    page.evaluate("m=>on(m)", dict(SOME, version="0.5.0", news=True))
    page.evaluate("()=>on({t:'news',now:'0.5.0',to:'0.5.10'})")
    heights = page.evaluate("()=>['check','update','changes'].map(id=>$(id).getBoundingClientRect().height)")
    check("on a tablet each update control is at least 44 pixels high", min(heights) >= 44, heights)
    page.close()


if __name__ == "__main__":
    spoken(); setting(); drawn(); window(); access.wants.update(size=100, contrast="usual", answer="usual", reader="off"); pages("pictures" in sys.argv)
    print(f"{n - len(bad)}/{n}", *bad, sep="\n  ", flush=True); os._exit(bool(bad))
