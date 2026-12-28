"""Microphones and loudspeakers that are not like those of the PC this was made on: another one for calls, a Bluetooth headset that is there twice,
one that takes seconds to begin, an output that goes in the middle of a call.

    python lab/pc_mic_test.py          stand-ins only: no microphone is opened, nothing is played and no setting of this PC is changed
    python lab/pc_mic_test.py page     only what the bar does, which needs Node.js"""
from here import SCRATCH
import json, shutil, subprocess, sys, types
from pathlib import Path
SRC = Path(__file__).resolve().parent.parent / "src"
SRC = SRC if SRC.is_dir() else SRC.parent
sys.path[:0] = [str(SRC)]; sys.stdout.reconfigure(encoding="utf-8")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def tried(do):
    try: return do()
    except Exception as e: return e


# ---- Windows' own list of devices ----------------------------------------------------------------
def devices():
    import comtypes, page, pc, system, undo
    from pycaw.utils import AudioUtilities

    class Mic:
        def __init__(s, id, muted=0): s.id, s.muted = id, muted
        def GetId(s): return s.id
        def Activate(s, *a): return s
        def QueryInterface(s, *a): return s
        def GetMute(s): return s.muted
        def SetMute(s, on, why): s.muted = int(on)
    def windows(*roles):
        """What Windows answers for its three roles: sound, media, calls."""
        def one(flow, role):
            if flow != 1 or roles[role] is None: raise comtypes.COMError(-2147023728, "Element not found", (None,) * 5)
            return roles[role]
        AudioUtilities.GetDeviceEnumerator = staticmethod(lambda: types.SimpleNamespace(GetDefaultAudioEndpoint=one))
        AudioUtilities.GetMicrophone = staticmethod(lambda: one(1, 1))
    kept = AudioUtilities.GetDeviceEnumerator, AudioUtilities.GetMicrophone, page.client
    page.client = lambda *a: None
    host, past = types.SimpleNamespace(addons={}), undo.Past(); host.terppilot = types.SimpleNamespace(past=past)
    me = types.SimpleNamespace(sound=system.Sound(), host=host)
    mic = lambda to=None: tried(lambda: system.System.do_mic(me, dict(to=to), None))
    back = lambda: tried(past.done.pop().back)
    try:
        cam, head = Mic("webcam"), Mic("headset"); windows(cam, cam, head)
        said = mic("mute"); check("the headset is the one for calls, the webcam's the usual one: mute means both", cam.muted and head.muted and "everywhere" in str(said), (cam.muted, head.muted, said))
        check("asked, it says muted", "is muted" in str(mic()), mic()); back(); check("taken back: both hear him again", not cam.muted and not head.muted, (cam.muted, head.muted))
        head.muted = 1; check("one of the two is open: it does not say muted", "is on" in str(mic()), mic()); mic("mute"); back(); check("taken back: the one that he had muted himself stays muted", not cam.muted and head.muted, (cam.muted, head.muted))
        cam.muted = 1; mic("unmute"); check("unmute opens both", not cam.muted and not head.muted, (cam.muted, head.muted))
        windows(cam, cam, cam); check("one for everything, as on most PCs", "everywhere" in str(mic("mute")) and cam.muted and mic("unmute") is None and not cam.muted, cam.muted)
        windows(None, None, None); e = mic("mute"); check("no microphone at all: he is told so", isinstance(e, pc.Trouble) and "no microphone" in str(e), e)

        # a Bluetooth headset on Windows 10: one for music, one that sounds like a telephone
        class Sound:
            def __init__(s, *names): s.names, s.now = names, {0: 0, 1: 10}
            def all(s, flow=0): return [(i, n, i == s.now[flow]) for i, n in enumerate(s.names, 10 * flow)]
            def use(s, id): s.now[id // 10] = id
        def out(to, *names, flow=0):
            me.sound = Sound(*names); e = tried(lambda: system.System.do_output(me, dict(to=to), None, flow)); return e or me.sound.names[me.sound.now[flow] % 10]
        TWICE = "Speakers (Realtek(R) Audio)", "Headset (WH-1000XM4 Hands-Free AG Audio)", "Headphones (WH-1000XM4 Stereo)"
        for to in ("headset", "WH-1000XM4", "headphones"): check(f"a Bluetooth headset that is there twice, {to!r}: the one for music", out(to, *TWICE) == TWICE[2], out(to, *TWICE))
        again = "Speakers (Realtek(R) Audio)", "Headset (WH-1000XM4 Hands-Free AG Audio)", "Headphones (2- WH-1000XM4 Stereo)"
        check("  also after Windows has put a number in front of one of them", out("headset", *again) == again[2], out("headset", *again))
        check("  the other one if he names it", out("hands-free", *TWICE) == TWICE[1], out("hands-free", *TWICE))
        check("  as a microphone it stays what it is", out("headset", "Microphone (Webcam)", TWICE[1], flow=1) == TWICE[1], out("headset", "Microphone (Webcam)", TWICE[1], flow=1))
        check("  only the telephone is there: then that", out("headset", *TWICE[:2]) == TWICE[1], out("headset", *TWICE[:2]))
        two = "Speakers (Realtek(R) Audio)", "Headset (Jabra Hands-Free AG Audio)", "Headphones (Jabra Stereo)", "Headset (Bose Hands-Free AG Audio)", "Headphones (Bose Stereo)"
        check("  two of them: it still asks which", isinstance(e := out("headset", *two), pc.Trouble) and "Jabra Stereo" in str(e) and "Bose Stereo" in str(e), e)
        past.done.clear(); out("headset", "Microphone (Webcam)", "Headset (Arctis)", flow=1); e = back()
        check("another microphone taken back: the first one again", not e and me.sound.now[1] == 10, (e, me.sound.now))
    finally:
        AudioUtilities.GetDeviceEnumerator, AudioUtilities.GetMicrophone, page.client = kept


# ---- the bar ------------------------------------------------------------------------------------
PAGE = r"""
const vm=require('vm'),fs=require('fs'),code=fs.readFileSync(process.argv[2],'utf8').match(/<script>([\s\S]*)<\/script>/)[1];
let clock=0,due=[],n=0;const at=(f,ms,every)=>{due.push({id:++n,f,at:clock+(+ms||0),every});return n},off=id=>{due=due.filter(t=>t.id!==id)};
const pass=async ms=>{const end=clock+ms;for(;;){await new Promise(r=>setImmediate(r));const t=due.filter(t=>t.at<=end).sort((a,b)=>a.at-b.at||a.id-b.id)[0];if(!t)break;clock=Math.max(clock,t.at);if(t.every)t.at=clock+t.every;else off(t.id);t.f()}clock=end};
/* a page in which everything is there and nothing happens */
const thing=()=>{const own={dataset:{},textContent:'',className:''};return new Proxy(function(){},{get:(_,k)=>k in own?own[k]:k===Symbol.toPrimitive?()=>0:k===Symbol.iterator?function*(){}:k==='length'?0:k==='then'?undefined:(own[k]=thing()),set:(_,k,v)=>(own[k]=v,true),apply:()=>thing(),construct:()=>thing()})};
const heard={};let sent=0,noise=.001,told=[],mics=[],other='A',wrong='';const rooms=[];
class Room{constructor(o={}){this.none=o.sinkId?.type==='none';this.state='running';this.currentTime=0;this.sampleRate=o.sampleRate||48000;rooms.push(this)}
 async resume(){this.state='running'}async suspend(){this.state='suspended'}async close(){this.state='closed'}createScriptProcessor(){return this.tap={connect:x=>x}}
 createMediaStreamSource(s){this.from=s;return{connect:x=>x}}createAnalyser(){return{connect:x=>x,getFloatTimeDomainData(b){b.fill(noise)},getByteFrequencyData(){}}}createMediaStreamDestination(){return{stream:{}}}}
const talk=()=>{const was=sent;for(const r of rooms)if(r.tap?.onaudioprocess&&r.state==='running')r.tap.onaudioprocess({inputBuffer:{getChannelData:()=>new Float32Array(512).fill(.1)}});return sent-was};
const open=async()=>{if(wrong)throw Object.assign(new Error('x'),{name:wrong});const t={readyState:'live',enabled:true,stop(){t.readyState='ended'}},s={of:other,getTracks:()=>[t],getAudioTracks:()=>[t]};mics.push(s);return s};
const g={console,Math,JSON,Date,URLSearchParams,Intl,setTimeout:(f,ms)=>at(f,ms),setInterval:(f,ms)=>at(f,ms,ms||1),clearTimeout:off,clearInterval:off,requestAnimationFrame:f=>at(f,16),performance:{now:()=>clock},
 location:{search:'?preview=1',port:1,href:'http://127.0.0.1:1/'},localStorage:{},document:thing(),devicePixelRatio:1,innerWidth:900,innerHeight:300,outerWidth:900,outerHeight:300,resizeTo(){},screen:{availHeight:900,availWidth:1600},matchMedia:()=>({matches:false,addEventListener(){}}),
 addEventListener(){},getComputedStyle:()=>thing(),ResizeObserver:class{observe(){}},MutationObserver:class{observe(){}},Audio:class{},WebSocket:class{},AudioContext:Room,
 navigator:{mediaDevices:{getUserMedia:open,enumerateDevices:async()=>[{kind:'audioinput',deviceId:'default',label:other,groupId:''}],addEventListener:(k,f)=>{heard[k]=[...heard[k]||[],f]}}}};
g.window=g;g.document.querySelectorAll=()=>[];vm.createContext(g);vm.runInContext(code,g);const js=x=>vm.runInContext(x,g),plug=(o,w='')=>{other=o;wrong=w;for(const f of heard.devicechange)f({type:'devicechange'})};
g.heardOf=x=>{if(x instanceof ArrayBuffer||x?.byteLength)sent++;else if(/"ear"/.test(x))told.push(JSON.parse(x).on)};js("window.why=deafWhy;ws={readyState:1,send:heardOf};ready=true;how='local';phrase='';pen.measureText=t=>({width:7*t.length})");
const shown=()=>js('text.join(" ")'),out={};
(async()=>{
 js('call()');await pass(1000);out.call=[js('!!pc&&!!mic'),talk()];
 for(const r of rooms)if(!r.none)r.state='suspended';          // what Chromium does when the output it plays on is gone
 out.deaf=talk();await pass(1500);out.mute=js('ctx.state');
 js('hang()');await pass(100);js("ctx.state='suspended'");await pass(3000);out.rest=js('ctx.state');
 const now=()=>js('mic?mic.of+" "+mic.getAudioTracks()[0].readyState:"none"'),fresh=async()=>{js('hang()');wrong='';other='A';await pass(3000);js('call()');await pass(1000);js("say('','','quiet')")};
 await fresh();plug('B','NotReadableError');await pass(1500);out.slow=[now(),shown()];wrong='';await pass(3000);out.slow.push(now(),shown());
 await fresh();plug('B','NotReadableError');await pass(60000);out.never=[now(),shown(),mics.length];
 await fresh();js('mic').getTracks()[0].stop();plug('B','NotReadableError');await pass(1000);out.held=[now(),shown()];await pass(21500);out.held.push(shown());
 await fresh();js('mic').getTracks()[0].stop();plug('','NotFoundError');await pass(1000);out.gone=shown();plug('C');await pass(1000);out.back=now();
 js("hang();phrase='Hey Terp';");await pass(3000);out.waits=[js('waiting'),now()];plug('D','NotReadableError');await pass(1500);out.waits.push(js('waiting'),now());wrong='';await pass(3000);out.waits.push(js('waiting'),now());
 js("hang();phrase=''");await pass(3000);
 /* in a call with the voice service, whose connection needs a moment for the new track: he hangs up, or Silent begins, just then */
 const slow=()=>js("(()=>{window.given=[];const p={close(){},getSenders:()=>[{replaceTrack:t=>{given.push(t);return new Promise((y,n)=>setTimeout(()=>p.shut?n(new Error('closed')):y(),300))}}]};p.close=()=>{p.shut=true};pc=p})()"),live=()=>mics.filter(m=>m.getTracks()[0].readyState==='live').length;
 g.given=[];for(const[k,do_]of[['hung',"hang()"],['silent',"silence({on:true})"]]){await fresh();slow();plug('B');await pass(850);js(do_);await pass(3000);out[k]=live();js("silence({on:false})")}
 await fresh();slow();js('catching=true');plug('B');await pass(3000);out.caught=[now(),js('given').filter(Boolean).length];js('catching=false;voiced()');await pass(500);out.caught.push(js('given').filter(Boolean).length);
 await fresh();js("mood='listening';listen()");plug('B');await pass(1500);told=[];noise=.1;await pass(500);noise=.001;await pass(1000);out.talks=told;
 out.why=['NotReadableError','AbortError'].map(name=>g.why({name,message:'Timeout starting audio source'}));
 const TELL='Remote Desktop leaves your microphone there. '+'x'.repeat(150),none=()=>g.why({name:'NotFoundError'}),far=f=>g.on({t:'key',name:'L',write:'K',far:f});js('window.on=on');far('');out.here=none();far(TELL);
 js("hang();phrase='';fail").call(0,none());out.far=[none()===TELL,js('text[0]')===TELL,js('kind')];
 const ids={},rows=[{textContent:''},{textContent:''}];g.document.getElementById=i=>ids[i]??=thing();const box=g.document.getElementById('told');box.children=rows;box.lastElementChild=rows[1];
 const over=()=>{js("deaf=true;busy='';typing=true;above()");return rows[1].textContent===TELL};
 out.far.push(over());js('write(false)');out.far.push(over());far('');out.far.push(none()===out.here);
 console.log(JSON.stringify(out));process.exit()
})().catch(e=>{console.log(String(e.stack));process.exit(1)})
"""


def bar():
    if not shutil.which("node"): return print("LOOK  no Node.js here, so what the bar does was left out")
    at = Path(SCRATCH) / "pc_mic.cjs"; at.write_text(PAGE, encoding="utf-8")
    r = subprocess.run(["node", str(at), str(SRC / "ui/capsule.html")], capture_output=True, encoding="utf-8", timeout=60)
    if r.returncode: return check("the bar's page runs with stand-ins", False, r.stdout[-600:] + r.stderr[-600:])
    out = json.loads(r.stdout)
    check("a call: the ears on this PC get the microphone", out["call"] == [True, 1], out["call"])
    check("the headphones are pulled out in a call: the ears still get it", out["deaf"] == 1, out["deaf"])
    check("  and the voice goes on a second later", out["mute"] == "running", out["mute"])
    check("  without a call nothing is woken", out["rest"] == "suspended", out["rest"])

    a, said, b, then = out["slow"]
    check("a Bluetooth headset that takes three seconds: the other microphone goes on meanwhile, and nothing is said to be gone", a == "A live" and "gone" not in said, out["slow"])
    check("  then the call has it", b == "B live" and "other microphone" in then, out["slow"])
    check("one that never opens: the old one stays, without a word", out["never"][0] == "A live" and "gone" not in out["never"][1], out["never"])
    check("  and with no other one he is told that it did not open, not that there is none", "Waiting for" in out["held"][1] and "Another program holds the microphone" in out["held"][2], out["held"])
    check("the only one unplugged: told at once, and the next one is taken", "microphone is gone" in out["gone"] and out["back"] == "C live", (out["gone"], out["back"]))
    check("it waits for the start phrase, and such a headset comes: it goes on waiting, then with that one", out["waits"] == [True, "C live", True, "C live", True, "D live"], out["waits"])
    check("he hangs up, or Silent begins, while the call changes over to another microphone: none stays open", (out["hung"], out["silent"]) == (0, 0), (out["hung"], out["silent"]))
    check("his start phrase was just heard and the microphone changes: the voice service gets the new one only after that", out["caught"] == ["B live", 0, 1], out["caught"])
    check("after another microphone the program still hears when he begins and stops talking", out["talks"] == [True, False], out["talks"])
    check("over Remote Desktop with no microphone: all of where to let it through, not to plug one in", "Plug one in" in out["here"] and out["far"][:3] == [True, True, "it"], (out["here"], out["far"]))
    check("  it stands over the text box too, until he has read it once; back at the PC itself it is as before", out["far"][3:] == [True, False, True], out["far"])
    check("one that did not begin gets a sentence, not Chromium's own words", all("Another program holds the microphone" in x and len(x) < 140 for x in out["why"]), out["why"])


if __name__ == "__main__":
    if "page" not in sys.argv: devices()
    bar(); print(f"{good}/{good + bad}"); sys.exit(bool(bad))
