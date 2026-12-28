"""Pictures of the bar in every state, on a light and a dark wallpaper, at three sizes. For eyes: it checks nothing itself (lab/bar_test.py does).
    python lab/aside.py lab/bar_looks.py [1 1.5 2] [plain contrast still]"""
from here import LAB, ROOT, SCRATCH
import os, subprocess, sys, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]
from PIL import Image, ImageDraw, ImageFont
import app, app_test, bar_test, stage
OUT = Path(SCRATCH) / os.environ.get("LOOKS", "looks")
LONG = ("The shop on Mill Street is open until six today and until one on Saturday. They have the part you asked about in stock, it costs 24 euro, and they will keep one behind the counter "
        "for you until Friday if you call before noon. The number is on the page that is open now, and I put the address in your notes as well. ") * 2
POST = "Big news: we ship on Friday. " * 14
CALL = "learned=LESSONS;pc={};mood='listening';say('','','quiet');1"
AGENT = dict(t="agent", app="Codex", id="x1", name="Fix the flaky upload test", ok=True, why="")
STATES = [                                   # name, in a call?, mouse on it?, messages, code
    ("waking", 0, 0, [dict(t="warming")], ""), ("waking-local", 0, 0, [dict(t="warming", local=True)], ""),
    ("ready", 0, 0, [dict(t="ready", learned=9)], ""), ("ready-near", 0, 1, [dict(t="ready", learned=9)], ""), ("ready-tip", 0, 0, [dict(t="ready", learned=0), dict(t="key", name="Ctrl + Alt + L")], ""),
    ("tip-near", 0, 1, [], ""), ("connecting", 0, 0, [dict(t="ready", learned=9)], "mood='calling';say('Connecting','','quiet');1"),
    ("no-net", 0, 0, [dict(t="ready", learned=9), dict(t="limited", on=True, text="No connection to Claude", sub="Short commands work, the rest when it is back")], ""), ("no-net-rest", 0, 0, [], "rest();1"), ("net-back", 0, 0, [dict(t="limited", on=False, text="Everything works again")], ""), ("broken", 0, 0, [dict(t="broken", why="model.bin is missing. Put it back, or quit me and run install.cmd", more="It belongs in C:" "/Users" "/someone/AppData/Local/TerpPilot/models/large-v3", again=True)], ""),
    ("broken-near", 0, 1, [], ""), ("sign-in", 0, 0, [dict(t="broken", head="Sign in to ChatGPT to talk", why="A browser page opens, you click once", waiting=True, fix="chatgpt")], ""),
    ("no-mic", 0, 0, [dict(t="ready", learned=9)], "fail({name:'NotFoundError'});1"),
    ("mic-blocked", 0, 1, [], "deaf=false;fail({name:'NotAllowedError'});1"),
    ("listening", 1, 0, [], CALL), ("listening-near", 1, 1, [], CALL), ("muted", 1, 0, [], "muted=true;say('','','quiet');1"), ("muted-near", 1, 1, [], "muted=true;say('','','quiet');1"),
    ("heard-short", 1, 0, [dict(t="heard", text="open YouTube", final=False)], CALL.replace("mood", "muted=false;mood", 1)), ("heard-long", 1, 0, [dict(t="heard", text="and then I want you to look for the video about the red boat that we talked about yesterday evening", final=False)], ""),
    ("heard-near", 1, 1, [], ""), ("job", 1, 0, [dict(t="heard", text="", final=True), dict(t="job", text="Find the cheapest train from Utrecht to Berlin on Friday morning and put it in my calendar")], ""),
    ("job-3s", 1, 1, [], "since-=12000;1"), ("step", 1, 0, [dict(t="step", text="Clicked Search", ok=True)], ""), ("thinking", 1, 0, [dict(t="thinking", web=True)], ""), ("stopping", 1, 0, [dict(t="stopping")], ""),
    ("done", 1, 0, [dict(t="result", status="done", text="Done: Put it in your calendar.", ms=4210)], ""), ("said-long", 1, 0, [dict(t="said", text=LONG)], ""), ("said-long-near", 1, 1, [], ""),
    ("ask-short", 1, 0, [dict(t="job", text="Post it"), dict(t="hold", what="Post", item="Hello world", who="")], ""), ("held", 1, 0, [dict(t="held", yes=False), dict(t="result", status="stopped", text="Left it.", ms=900)], ""),
    ("ask-send", 1, 1, [dict(t="job", text="Send it"), dict(t="hold", what='Send to Marketing Team Weekly Sync & Launch Planning (External) in Discord: "' + POST[:260] + '"', item="", who="")], ""),
    ("ask-names", 1, 0, [dict(t="held", yes=False), dict(t="hold", what="Click Permanently delete the shared folder Quarterly Reports 2026 and everything in it for all 14 members in OneDrive - Contoso Engineering Department", item="Delete forever", who="Claude Code on the second workstation")], ""),
    ("_", 0, 0, [dict(t="held", yes=False)], "pc=null;1"), ("ask-files", 0, 0, [dict(t="hold", what="Move 37 things to the Recycle Bin", item=", ".join(f"holiday-photo-{i:03}-final-edit.jpeg" for i in range(12)), who="")], ""),
    ("hold-mode", 1, 0, [dict(t="held", yes=False), dict(t="result", status="stopped", text="Left it.", ms=900), dict(t="mode", to="hold")], CALL), ("dictate", 1, 0, [dict(t="mode", to="dictate", text="and the second point is that we need the numbers before Friday")], ""),
    ("yours", 0, 0, [dict(t="mode", to=""), dict(t="job", text="Show me my invoice"), dict(t="turn", text="Your turn: type your password."), dict(t="result", status="turn", text="Your turn: type your password.", ms=900)], "pc=null;1"),
    ("yours-long", 1, 0, [dict(t="turn", text="Your turn: this window runs as administrator, so only you can press anything in it. Say done when I should go on.")], CALL), ("yours-near", 1, 1, [], ""), ("yours-over", 1, 0, [dict(t="turn", text="")], ""),
    ("chip", 1, 0, [dict(t="mode", to="")], CALL), ("chip2", 1, 0, [dict(AGENT, do="sent", waiting=True, text="Did it pass?")], ""), ("dot", 1, 0, [dict(AGENT, do="answer", text="It passed.")], "for(const a of crew.values())a.until=0;crews();1"),
    ("card", 1, 0, [], "card('Codex/x1');1"), ("card-full", 1, 0, [dict(AGENT, do="answer", text="## Result\nIt **passed** now. " + LONG + "\n- one\n- two with `code`\n```\nnpm test\n```")], ""),
    ("type", 1, 0, [], "close();write(true);1"), ("type-text", 1, 1, [], "$('box').value='open the settings of this app and turn on dark mode';1"), ("app-gone", 0, 0, [], "write(false);pc=null;ready=false;mood='broken';say('TerpPilot stopped','Open it again from its shortcut');1"),
    # money, long questions, and the other ways to a yes
    ("ask-money", 1, 0, [dict(t="ready", learned=9), dict(t="job", text="Order the lamp"), dict(t="hold", what="Place your order", does="This costs money", cost="$49.00", place="Lamp shop", item="", who="")], ""),
    ("ask-mail", 1, 0, [dict(t="held", yes=False), dict(t="hold", what='Send: "Noon at the usual place?"', does="It is sent", to="ada@practice.test", place="Inbox - Mail", lines=["Subject: Lunch"], item="", who="")], ""),
    ("ask-very-long", 1, 0, [dict(t="held", yes=False), dict(t="hold", what='Send to Ada Lindt in Outlook: "' + POST * 12 + '"', item="", who="", does="It is sent", to="ada.lindt@practice.test", place="Outlook")], ""),
    ("ask-many", 1, 0, [dict(t="held", yes=False), dict(t="hold", what='Press "Unsubscribe" on each of these 30', item="\n".join(f"{k}. Shop number {k} sends you mail" for k in range(1, 31)), many=True, who="")], ""),
    ("_", 0, 0, [dict(t="held", yes=False), dict(t="key", name="Ctrl + Alt + L", write="Ctrl + Alt + K")], "pc=null;1"), ("ask-other-program", 0, 0, [dict(t="hold", what="Press Merge pull request", does="Others see it", place="Pull request 12 - GitHub", item="", who="Claude Code")], ""),
    ("ask-keys", 0, 0, [dict(t="hold", what="Press Merge pull request", does="Others see it", place="Pull request 12 - GitHub", item="", who="Claude Code")], "aim(true);1"), ("ask-ok-text", 0, 0, [dict(t="held", yes=False), dict(t="hold", what="Press OK: Delete 3 files for good?", does="Something is deleted or lost", place="Files", item="", who="")], ""),
    # without a call: typing, and what comes of it
    ("answer-no-call", 0, 0, [dict(t="held", yes=False), dict(t="result", status="done", text=LONG, ms=3100)], ""), ("answer-near", 0, 1, [], ""),
    ("type-answer", 0, 0, [dict(t="job", text="Is the shop open"), dict(t="result", status="done", text=LONG, ms=3100)], "write(true);1"), ("type-working", 0, 0, [dict(t="job", text="Find the cheapest train to Berlin on Friday"), dict(t="step", text="Clicked Search", ok=True)], "write(true);1"),
    ("type-many-lines", 0, 0, [dict(t="result", status="stopped", text="Stopped.", ms=900)], "write(true);$('box').value='Write to Ada:\\nthe first point is the budget\\nthe second is the date\\nthe third is who brings the cake and the plates and everything else we need\\nthe fourth\\nthe fifth\\nthe sixth';1"),
    ("dictate-key", 0, 0, [], "$('box').value='';write(false);own=true;mic={getTracks:()=>[],getAudioTracks:()=>[{}]};1"), ("dictate-key2", 0, 1, [dict(t="mode", to="dictate", text="Listening", sub="Let go to type it")], ""),
    ("read-aloud", 1, 0, [dict(t="mode", to="")], "own=false;mic=null;" + CALL), ("read-aloud2", 1, 0, [dict(t="saying", text="Reading the page to you. Say stop, slower, or skip this part")], "way='hush';on({t:'saying',text:'Reading the page to you. Say stop, slower, or skip this part'});1"),
    ("web", 1, 0, [dict(t="mode", to=""), dict(t="job", text="How tall is the Eiffel Tower"), dict(t="thinking", web=True)], ""), ("bulk", 1, 0, [dict(t="bulk", text="4 of 12", item="Shop A sends you mail")], ""),
    ("guide", 1, 0, [dict(t="result", status="done", text="Done: x", ms=100), dict(t="guide", do="step", n=2, say="Click Notifications, on the left")], ""), ("teach", 1, 0, [dict(t="teach", do="step", n=3, text="Clicked Export")], ""), ("routine", 1, 0, [dict(t="teach", do="off"), dict(t="habit", do="run", text="Stream mode", step=2, of=5)], ""),
    ("ring", 0, 0, [dict(t="habit", do="ran", text="Stream mode is ready.", ok=True), dict(t="mode", to="")], "pc=null;1"), ("ring2", 0, 0, [], "say('Call Sam');1"), ("note", 0, 0, [dict(t="note", text="Nothing is running")], ""),
    ("dropped", 0, 0, [dict(t="ended", why="I do not call back now. Press Talk to go on", kept=True)], ""), ("dropped2", 0, 0, [dict(t="ended", why="The connection did not come back. Press Talk to go on", kept=True)], ""),
    ("again", 1, 0, [], "mood='calling';say('One second, reconnecting','Please say that again');1"), ("sign-in-claude", 0, 0, [dict(t="broken", head="Sign in to Claude", why="Once, in its own window. Then I start", waiting=True, fix="claude")], ""), ("setup-wrong", 0, 0, [dict(t="broken", head="The setup file has a mistake", why="setup.toml, line 12: Expected '=' after a key in a key/value pair", waiting=True)], ""),
    ("agents-many", 1, 0, [dict(t="ready", learned=9)] + [dict(t="agent", app=a, id=n, name=n, do="answer", text="Done.", ok=True, why="") for a, n in (("Codex", "Fix the flaky upload test on Windows"), ("Claude Code", "Release notes"), ("Grok Bot", "Research"), ("Codex", "Docs"))], CALL),
    ("card-tabs", 1, 0, [], "card('Codex/Docs');1"), ("card-work", 1, 0, [dict(t="work", do="card", id="w1", name="Microphones under 200 dollars", state="working", step="Reading three reviews", result="", files=[])], "close();card('work/w1');1"),
    ("card-failed", 1, 0, [dict(t="agent", app="Codex", id="Docs", name="Docs", do="sent", ok=False, why="Codex is not open", text="Is it done?")], "close();card('Codex/Docs');1"),
    ("chips-long", 1, 0, [dict(t="agent", app="Codex", id=n, name=n, do="answer", text="Done.", ok=True, why="") for n in ("Fix the flaky upload test on Windows before the release goes out on Friday", "Compare three microphones under 200 dollars", "Write the release notes")], "close();1"),
    # questions side by side: a harmless one, one that loses something, one that costs money, one that is final, and one that came up a second time
    ("ask-post", 1, 0, [dict(t="job", text="Post it"), dict(t="hold", what="Post", does="Others will see it", place="Practice Chat", item="", who="")], "close();1"),
    ("ask-delete", 1, 0, [dict(t="held", yes=False), dict(t="hold", what="Press Remove folder", does="Something is deleted or lost", place="Files", item="", who="")], ""),
    ("ask-undo", 1, 0, [dict(t="held", yes=False), dict(t="hold", what="Press OK: Apply this to all?", does="It may not be possible to undo this", place="Practice", item="", who="")], ""),
    ("ask-gone", 1, 0, [dict(t="held", yes=False), dict(t="hold", what="Press shift+delete", does="Something is deleted or lost", place="Files", head="Delete 3 items?", yes="Delete 3 items", no="Keep", sub=["For good, not to the Recycle Bin", "Files"], picked="a.docx, b.docx, c.docx", item="", who="")], ""),
    ("ask-prices", 1, 0, [dict(t="held", yes=False), dict(t="hold", what="Place order", does="This costs money", place="Lamp shop", head="Place order?", yes="Order", no="Don't order", sub=["The window names $49.00 and $5.00", "Lamp shop"], item="", who="")], ""),
    ("ask-quick", 1, 0, [dict(t="held", yes=False), dict(t="hold", what="Place your order", does="This costs money", cost="$49.00", place="Lamp shop", item="", who="", quick=True)], ""),
    ("ask-add-on", 0, 0, [dict(t="held", yes=False), dict(t="hold", what="Send a nice greeting", item="", who="The add-on Lights", by="Somebody else wrote it, and these are its own words. It may use the internet")], ""), ("_", 1, 0, [dict(t="held", yes=False)], ""),
    # what went wrong, and the button that helps
    ("mic-blocked-far", 0, 0, [dict(t="ready", learned=9)], "close();crew.clear();crews();fail({name:'NotAllowedError'});1"), ("mic-blocked-after", 0, 0, [], "$('main').click();1"), ("mic-dictation", 0, 0, [], "on({t:'mode',to:'',text:deafWhy({name:'NotAllowedError'})});1"),
    ("mic-busy", 0, 0, [], "fail({name:'NotReadableError'});1"), ("call-odd", 0, 0, [], "fail(new TypeError('x is undefined'));1"), ("call-slow", 0, 0, [], "fail('The voice did not connect. Press Talk to try again');1"),
    ("fail-ears", 0, 0, [dict(t="failed", why="My ears on this PC did not start. You can type to me", page="type")], ""), ("fail-used", 0, 0, [dict(t="failed", why="Your plan's voice is used up. Choose another one", page="settings/voice")], ""),
    ("fail-codex", 0, 0, [dict(t="failed", why="Codex is missing. Choose another voice", page="settings/voice")], ""), ("fail-tools", 0, 0, [dict(t="failed", why="Codex kept its own tools on. Choose another voice", page="settings/voice")], ""),
    ("fail-start", 0, 0, [dict(t="failed", why="The voice did not start. Press Talk to try again")], ""), ("fail-out", 0, 0, [dict(t="failed", why="ChatGPT is signed out. Sign in once, then press Talk.", fix="chatgpt")], ""),
    ("fail-key", 0, 0, [dict(t="failed", why="Codex runs on an API key now. Sign in, or each call costs", fix="chatgpt")], ""), ("dropped-back", 0, 0, [dict(t="ready", learned=9), dict(t="ended", why="The connection dropped. I call back when it is there", kept=True)], ""),
    ("slept", 0, 0, [dict(t="ended", why="The PC was asleep, so the call ended. Press Talk to go on", kept=True)], ""), ("billed", 0, 0, [dict(t="note", text="Claude is billed to your API key, not to your plan", page="settings/brain")], ""),
    ("broken-odd", 0, 0, [dict(t="broken", why="Something in me broke. If it stays, quit me and run install.cmd", more="PermissionError: [Errno 13] Permission denied", again=True)], ""), ("broken-odd-near", 0, 1, [], ""),
    ("broken-slow", 0, 0, [dict(t="broken", why="The model took too long", again=True)], ""), ("broken-out", 0, 0, [dict(t="broken", head="Claude is signed out", why="Sign in once, then try again", fix="claude", again=True)], ""), ("broken-out-after", 0, 0, [], "$('main').click();1"),
    ("broken-limit", 0, 0, [dict(t="broken", why="You've hit your limit \u00b7 resets 3pm.")], ""), ("broken-server", 0, 0, [dict(t="broken", head="Waiting for your model", why="Hard questions need the one at 192.168.178.120:8080", waiting=True, page="settings/thinker")], ""),
    # how it ended, in a call and without one
    ("_", 0, 0, [dict(t="ready", learned=9), dict(t="job", text="Save it"), dict(t="step", text="Clicked Save", ok=True)], "close();way='';muted=false;1"), ("end-unsure", 1, 0, [dict(t="job", text="Save it"), dict(t="step", text="Clicked Save", ok=True), dict(t="result", status="unproven", text="I pressed Save, but nothing shows that it is saved.", ms=4210)], ""),
    ("end-failed", 1, 0, [dict(t="job", text="Save it"), dict(t="result", status="fail", text="There is no Save here.", ms=2100), dict(t="said", text="There is no Save button in this window.")], ""), ("end-stopped", 1, 0, [dict(t="job", text="Save it"), dict(t="result", status="stopped", text="Stopped before I changed anything.", ms=900)], ""),
    ("end-done-typed", 0, 0, [dict(t="job", text="Save it"), dict(t="result", status="done", text="Done: Saved report.docx.", ms=2100)], ""), ("end-unsure-typed", 0, 0, [dict(t="job", text="Save it"), dict(t="result", status="unverified", text="I pressed Save, but nothing shows that it is saved.", ms=4210)], ""),
    ("end-failed-typed", 0, 0, [dict(t="job", text="Save it"), dict(t="result", status="error", text="Something broke on the way. Nothing was changed.", ms=2100)], ""), ("end-stopped-typed", 0, 0, [dict(t="job", text="Save it"), dict(t="result", status="stopped", text="Stopped. 2 steps had already run.", ms=900)], ""),
    # how much of it is done: a line where the end is known, none where it is not
    ("far-list", 1, 0, [dict(t="job", text="Unsubscribe from all"), dict(t="bulk", text="4 of 12", item="Shop A sends you mail", n=4, of=12)], "close();1"), ("far-list-near", 1, 1, [], ""), ("far-list-last", 1, 0, [dict(t="bulk", text="12 of 12", item="Shop L sends you mail", n=12, of=12)], ""), ("far-unknown", 1, 0, [dict(t="bulk", text="3 of 5", item="Shop C sends you mail")], ""),
    ("far-routine", 1, 0, [dict(t="habit", do="run", text="Open the stream dashboard", step=3, of=5), dict(t="job", text="Open the stream dashboard"), dict(t="step", text="Clicked Go live", ok=True)], ""), ("far-ran", 1, 0, [dict(t="result", status="done", text="Done: Open the stream dashboard", ms=900), dict(t="habit", do="ran", text="Stream mode is ready.", ok=True)], ""),
    ("far-lesson", 1, 0, [dict(t="guide", do="step", n=2, of=6, say="Click Notifications, on the left")], ""), ("far-first", 1, 0, [dict(t="guide", do="step", n=1, of=6, say="Open the menu at the top")], ""),
    ("turn-his", 1, 0, [], "close();on({t:'result',status:'stopped',text:'',ms:1});flash='';window.sound=v=>({level:()=>v,bands:()=>new Uint8Array(256).fill(215)});ear=sound(.2);" + CALL), ("turn-its", 1, 0, [], "ear=null;mouth=sound(.3);1"), ("turn-work", 1, 0, [dict(t="job", text="Open YouTube")], "mouth=null;1"), ("turn-rest", 1, 0, [], "busy='';say('','','quiet');1"),
    ("mic-dead", 1, 0, [], "say('Your microphone is silent','Is it muted or switched off?');1"),
    # with the mouse on it while it works: what he asked, and the steps before this one
    ("trail-first", 1, 1, [dict(t="held", yes=False), dict(t="result", status="done", text="Done: x", ms=100), dict(t="job", text="Find the cheapest train from Utrecht to Berlin on Friday morning and put it in my calendar"), dict(t="step", text="Opened Trainline", ok=True)], "close();write(false);1"),
    ("trail", 1, 1, [dict(t="step", text="Set From to Utrecht Centraal", ok=True), dict(t="step", text="Clicked Search", ok=False), dict(t="step", text="Scrolled down", ok=True), dict(t="step", text="Scrolled down", ok=True), dict(t="step", text="Clicked Friday 8 January, 08:04, Utrecht Centraal to Berlin Hbf, one change", ok=True), dict(t="step", text="Opening Calendar", ok=True, doing="open")], ""),
    ("trail-away", 1, 0, [], ""), ("trail-ask", 1, 1, [dict(t="hold", what="Save the appointment", item="", who="")], ""), ("trail-done", 1, 1, [dict(t="held", yes=True), dict(t="result", status="done", text="Done: Put it in your calendar.", ms=14210)], ""), ("trail-next", 1, 1, [dict(t="job", text="Open YouTube")], ""),
    ("undo", 0, 0, [dict(t="ready", learned=9), dict(t="job", text="Move the report to my documents"), dict(t="result", status="done", text="Done: Moved report.pdf to Documents.", ms=2100, undo=7)], "crew.clear();close();1"), ("undo-near", 0, 1, [], ""), ("undo-long", 0, 0, [dict(t="job", text="Tidy my downloads"), dict(t="result", status="answer", text="I moved 14 files into four folders and left the two installers where they were, because one of them was still open.", ms=9100, undo=8)], ""),
    ("undo-live", 1, 0, [dict(t="job", text="Volume to 30"), dict(t="result", status="done", text="Done: Volume 30.", ms=300, undo=9)], ""), ("undo-theirs", 0, 0, [dict(t="working", text="Codex: fill in the form"), dict(t="result", status="done", text="Codex: 3 steps done", ms=900, undo=10, theirs=True)], ""), ("undo-theirs-near", 0, 1, [], ""),
    # a step that failed, without the mouse; and the microphone rests while a screen reader talks
    ("step-failed", 1, 0, [dict(t="job", text="Buy it"), dict(t="step", text="Clicked Buy", ok=False, do="click")], ""), ("reader-talks", 1, 0, [dict(t="result", status="answer", text="", ms=100)], "mic={getAudioTracks:()=>[{}],getTracks:()=>[]};on({t:'access',mode:'voice',talks:true,shut:true,answer:'usual',pace:2,press:''});say('Listening','','quiet');1"),
    ("reader-quiet", 1, 0, [dict(t="access", mode="", talks=False, shut=False, answer="usual", pace=2, press="")], "mic=null;1"),
    # a click where the mouse lay already, as Yes and Okay come up where Stop was
    ("yes-lain", 1, 0, [dict(t="job", text="Send it"), dict(t="hold", what='Send: "Noon at the usual place?"', does="It is sent", to="ada@practice.test", place="Inbox - Mail", item="", who="")], "lain={x:9,y:9};lying({detail:1,screenX:9,screenY:9});1"),
    ("okay-lain", 0, 0, [dict(t="held", yes=False), dict(t="result", status="stopped", text="Left it.", ms=900)], "quiet=true;on({t:'ring',on:true,text:'tea is ready',loud:60});quiet=false;lain={x:9,y:9};lying({detail:1,screenX:9,screenY:9});1"),
]


def wallpaper(kind, w, h):
    a, b = {"light": ((250, 250, 252), (206, 220, 238)), "dark": ((10, 11, 14), (30, 33, 40))}[kind]
    im = Image.linear_gradient("L").resize((w, h)); return Image.composite(Image.new("RGB", (w, h), b), Image.new("RGB", (w, h), a), im)


def main():
    scales = [a for a in sys.argv[1:] if a[0].isdigit()] or ["1", "1.5", "2"]; modes = [a for a in sys.argv[1:] if not a[0].isdigit()] or ["plain"]
    OUT.mkdir(parents=True, exist_ok=True); (OUT / "data").mkdir(exist_ok=True); (OUT / "one").mkdir(exist_ok=True)
    for i, scale in enumerate(scales):
        server = app.Server(port=app_test.port(47670) + i, logs=OUT / "data/calls"); server.run(); p = stage.shell(server.port, server.key, OUT / "data/shell.json", "--show-in-captures=1", "--test", f"--force-device-scale-factor={scale}")
        ask = lambda **f: bar_test.ask(server, window="capsule", **f)
        try:
            end = time.time() + 15
            while not (getattr(server, "windows", None) and server.socket) and time.time() < end: time.sleep(.02)
            for mode in modes:
                shots = []; S = float(scale)
                if mode != "plain": print(mode, ask(media=[dict(name="forced-colors", value="active")] if mode == "contrast" else [dict(name="prefers-reduced-motion", value="reduce")]))
                for name, live, near, messages, code in STATES:
                    if live: ask(js="pc=pc||{};mood='listening';1")
                    elif live == 0 and name not in ("connecting",): ask(js="pc=null;typing=false;busy='';holding=false;1")
                    ask(js=f"flash='';near_({'true' if near else 'false'});clearTimeout(leave);over={'true' if near else 'false'};paint();crews();1")
                    if code[:8] == CALL[:8]: ask(js=code)
                    for m in messages: server.push(**m); time.sleep(.04)
                    if code and code[:8] != CALL[:8]: ask(js=code)
                    if name == "_": continue            # only a step on the way to the next one
                    ask(js=f"over={'true' if near else 'false'};paint();1"); time.sleep(.42); ask(picture=str(OUT / "x.png")); shots.append((name, Image.open(OUT / "x.png").convert("RGBA").copy()))
                sheet(shots, S, OUT / f"{mode}-{scale}.png")
        finally:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
    print("pictures in", OUT); os._exit(0)


def sheet(shots, S, to):
    font = ImageFont.truetype("segoeui.ttf", 12); tiles = []
    for name, im in shots:
        im.save(to.parent / "one" / f"{to.stem}-{name}.png")
        solid = im.getchannel("A").point(lambda v: 255 if v > 200 else 0).getbbox() or (0, 0, 10, 10); m = round(26 * S)
        cut = im.crop((round(im.width / 2 - 262 * S), max(0, solid[1] - m), round(im.width / 2 + 262 * S), solid[3] + m)); both = Image.new("RGB", (cut.width, cut.height * 2))
        for i, kind in enumerate(("light", "dark")): w = wallpaper(kind, *cut.size); w.paste(cut, (0, 0), cut); both.paste(w, (0, i * cut.height))
        ImageDraw.Draw(both).text((4, 2), name, (0, 0, 0), font); tiles.append(both)
    wide = 3; page, k = [], 0
    for at in range(0, len(tiles), 9):
        some = tiles[at:at + 9]; rows = [some[i:i + wide] for i in range(0, len(some), wide)]; H = sum(max(t.height for t in r) + 6 for r in rows); im = Image.new("RGB", (wide * (tiles[0].width + 6), H), (120, 120, 120)); y = 0
        for r in rows:
            for x, t in enumerate(r): im.paste(t, (x * (tiles[0].width + 6), y))
            y += max(t.height for t in r) + 6
        im.save(to.with_name(f"{to.stem}-{k}.png")); k += 1


if __name__ == "__main__":
    main()
