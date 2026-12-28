"""How long the live voice waits for this PC's own addresses before it calls. The function is taken out of the bar's page and runs in a browser that nobody sees; no microphone, no call.

    python lab/gathered_test.py
"""
from here import ROOT
import re, sys
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
from playwright.sync_api import sync_playwright
CODE = re.search(r"^const gathered=.*$", (Path(ROOT) / "ui/capsule.html").read_text("utf-8"), re.M)[0]
# made-up connections: what they say, and when
TRY = """async code=>{const gathered=new Function(code+';return gathered')(),c=p=>p.onicecandidate({candidate:{}}),at=(t,f)=>setTimeout(f,t);
const fake=plan=>{const p={iceGatheringState:'gathering',localDescription:{sdp:'v=0'}};plan(p);const t=performance.now();return gathered(p).then(()=>performance.now()-t)};
return Promise.all([p=>{p.iceGatheringState='complete'},p=>at(40,()=>{c(p);p.iceGatheringState='complete';p.onicegatheringstatechange()}),p=>at(40,()=>{c(p);p.onicecandidate({candidate:null})}),
 p=>at(20,()=>c(p)),p=>{at(20,()=>c(p));at(150,()=>c(p))},p=>{p.localDescription.sdp='v=0\\r\\na=candidate:1 1 udp'},p=>{}].map(fake))}"""
WANT = [("all were there already", 0), ("it says that these were all", 40), ("an empty one says so", 40), ("it never says so", 220), ("another one comes late", 350), ("one was there before", 200), ("there is none at all", 1500)]
with sync_playwright() as play:
    try: browser = play.chromium.launch(channel="chrome")
    except Exception: print("no Chrome here, so this was left out"); sys.exit(0)
    page = browser.new_page()
    for _ in range(3):                          # a busy PC is late, never early, and not three times running
        took = page.evaluate(TRY, CODE); bad = [f"{what}: {t:.0f} ms, not about {ms}" for (what, ms), t in zip(WANT, took) if not ms - 15 <= t <= ms + 400]
        if not bad: break
    browser.close()
for b in bad: print("WRONG", b)
print("good" if not bad else "not good"); sys.exit(bool(bad))
