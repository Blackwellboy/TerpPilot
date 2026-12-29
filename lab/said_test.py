"""Everything the documents tell people to say, said to the real app: README, CHANGELOG and every page in docs, read from the files as they are now.

    python lab/said_test.py             each sentence, plain and the way people say it: is it understood, by which part, and does it ask where it has to? No model, no window
    python lab/said_test.py claude      asks the real planner once for each sentence that said.json does not know yet, and writes down what it would do. Nothing of it is done
    python lab/said_test.py claude all  the same for every sentence that goes to the planner

A real session with all its parts runs here. Only the hands, the desktop, the PC's sound and clipboard and the model are stand-ins, and what a part would do is written down instead of done.
A new sentence that is promised without a model and needs one fails at once. One for the planner is named here until a model has shown that it knows what to do; more than LATE of them fail. A quote that nobody is meant to say goes into QUOTES, with the reason."""
import json, os, re, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
import accounts
PROGRAM = accounts.program              # the real one, before the stand-in below takes its place
import soak_test as soak
from soak_test import app, check, failed, parts, pc
import agents, agents_test, brain, course, tongue, silent, dictate, digits, gaming, host, injection_test, listen, pilot, native, obs as studio, pins, privacy, programs, pulse, reflex, rewrite, skills, steps, styles, system, undo, when, words, workers
from injection_test import button, link
MAKE = brain.make; box = lambda label, value="": dict(role="Edit", label=label, value=value)

HERE = Path(__file__).resolve().parent; KNOWN = HERE / "said.json"
PUBLIC = HERE.parent / "release/public" if (HERE.parent / "release/public").is_dir() else HERE.parent
key = lambda t: " ".join(re.findall(r"[\w'$]+", t.lower().replace("\u2019", "'")))
keys = lambda t: [key(x) for x in t.split("|")]

# ---- what stands in quotes and is not for saying to it --------------------------
QUOTES = {
    "a button or a switch": "Your words|Read my notifications|Show in recordings and streams|Streaming Start|Streaming Stop|Hear what the PC plays|Tidy up after dictating|Hold to talk|Start with a phrase|web|Sign in|Talk|Look again|Download|Like|Save|Your yes|Show it anyway|Private while others watch|Answer Claude Code here|Say when an agent waits|What it runs on|Knowing your apps",
    "what the app shows, or its name": "That was too much at once for ...|has no model loaded|no model is asked at that address|is busy|Ollama does not answer|Ready for the plane|Online|No connection to Claude|TerpPilot|Could not start|Could not start. My brain stopped working on that.|Should I still do it?|saved|Waiting for Ollama|Not running here: llama.cpp|Nothing answers at ...|only read a part of what I sent|Hear it|Try|Your speech server ... does not work|is signed out on this PC|plan is used up for now|has no credit left|There is no credit left for this key|did not accept the key|does not have the model I use|has no model called|that is too much right now|is overloaded right now|has a problem of its own right now|That was too much at once|cannot be reached|does not answer. Is it running?|is still loading|There is not enough memory|cannot use the chat template|does not trust the connection|Your network wants you to sign in first|is missing on this PC|is too old|stopped by itself|took too long to answer|broke off in the middle|does not take what I send it|Your plan's voice is used up|The voice did not start|My brain stopped working on that|Your key is missing|Windows blocked the microphone|Your microphone is silent|TerpPilot could not start|Waiting for the internet|Claude is billed to your API key, not to your plan|Taken by another program|Your screen is shared in ...|You are live|Say Hey Terp|failed|40 of these went in earlier|Claude Code cannot run here|The microphone did not open|Another program holds the microphone|No sound from your microphone|No program for models runs on this PC|has no model|wants a key|does not accept the key in ...|gives ... only ... tokens",
    "answered only while he is new, hello_test.py has it": "what now?|how does this work?",
    "only an example of a name on the screen": "click Subscriptions",
    "a heading": "Delete everything|my antivirus stopped it|it mishears me|That was wrong|It is slow|Dictation fits the program",
    "a word on a page, or a sound": "gears|um|OK|Yes|Next|Trip|Road trip|block Tom|type|environment variables|by clicking you agree to pay|Click Kubek|Click back|Numbers as digits",
    "what counts only while a certain app is in front, see appbook_test.py": "Jump to a channel|Show the word count|Next unread channel.",
    "what he counts into a table, see count_test.py": "blue mugs, fourteen, tea towels, six, no, sixteen",
    "what it does not do": "Remember my password",
    "what the add-on home is told, which is off here: lab/home_addon_test.py has it": "Turn off the office lights|Dim the desk lamp to 40 percent|Is the garage door open?|Set the bedroom to 20 degrees|Lower the blinds in the living room|Unlock the front door",
    "what the add-on reckon is asked, which is off here: its own test in addons/reckon has it": "What's 18 percent of 240?|72 Fahrenheit in Celsius.|3 PM in Tokyo, my time.|2 plus 3 times 4",
    "what the add-on phonenote is told, which is off here: lab/phonenote_test.py has it": "Send this to my phone: buy milk.|Tell my phone when the render is done.|send this to my phone: hello|Sent",
    "what the add-on seen is asked, which is off here: lab/seen_test.py has it": "Where did I see that article about heat pumps?|Which page did I read on Tuesday about sourdough?",
    "what the add-on hours is told, which is off here: lab/hours_test.py has it": "Count my hours.|How long was I in Excel today?|Where did my time go today?|Forget my hours",
    "what the add-on steps is told, which is off here: lab/steps_test.py has it": "Break this down, I can't start: tidy the kitchen.|smaller|skip the step|what was I doing?|stop the steps",
    "what it says or shows itself": "Go on with your own model?|Still on it. Last finished: clicked Add.|not described|use my mouse|clicked a link",
    "another word for a sentence beside it, see receipts_test.py": "yesterday|this week",
    "it counts only right behind a request that opened the wrong app, see tastes_test.py": "no, I meant OBS",
    "half a sentence, as an example": "my editor|my music app|send the invoice|in Paint|This|these three|there|even when you are closed",
    "needs a list of results that he saw before, or one with several pages: see trail_test.py and gather_test.py": "Next result|Back to the results|Go through all the pages and find the cheapest",
    "a word for a kind of model": "uncensored",
    "a step inside a routine, see cues_test.py and runs_test.py": "wait 10 seconds|wait until it says Ready|Wait until it says Ready, at most 2 minutes|if it says Offline, press Connect, otherwise open Twitch|ask me before you go on|repeat 3 times: press Refresh|say: we are live|if OBS is open, mute Discord|otherwise|open the chat with {who}|write {topic} is ready",
    "what he says while he dictates, see dictate_test.py": "All caps urgent|quote no way unquote|bullet point eggs|add Katrin to my words|add Y-A-V-U-Z to my words|We meet at three thirty pm.|It costs twenty five dollars and fifty cents.|I need twenty five chairs and two tables.|Write to sam dot lee at example dot com.|Smith ampersand Sons|Bring milk and slash or eggs.|The plan, open parenthesis, see page 4, close parenthesis, is good.|Snake case user name|Number one, buy milk. Number two, call the bank.|Bullet point fruit, sub bullet apples, next bullet bread.|Send it to the marketing team, no, to the sales team.|nineteen ninety nine|thumbs up emoji|literal comma|Numbered list|next item|end list|To-do item|heading|Tuesday, no, make that Thursday|to the marketing team, no, to the sales team|Catherine, that's K-A-T-H-R-Y-N",
    "what counts only with a text marked, changed or dictated a moment ago, see rewrite_test.py, onward_test.py, joins_test.py": "make the last sentence friendlier|all caps|title case|sort them alphabetically|number these lines|remove the emojis|How many words is this?|even shorter|no, warmer|try again|back to the original|the first version|paste what I said",
    "what counts only while a video is followed, see follow_test.py": "go back a step|which step is this?|let it play",
    "what counts only in the window of T3 Code, or right after it named a thread, see t3_test.py": "Switch back.|Go there.",
    "what counts only when a thread in T3 Code has such a pull request, see pulls_test.py": "How are my PRs doing?|Which of my PRs are failing?|Is PR 133 merged yet?|Are the checks green on PR 133?|How's the PR for the login thread?|Tell me when PR 133 is merged.|Tell me when the checks are done on PR 133.|Go to the thread for PR 133.|Open PR 133.",
    "what counts only while a test runs, see quiz_test.py": "Give me a hint|skip it|stop the quiz",
    "what was said in the clip on top of the README": "On my right monitor, draw me a diagram of how a rocket gets to orbit.",
    "what needs OBS, which is not here: obs_test.py has one": "Switch to the gaming scene.|Hide the webcam in OBS.|Mute my mic in OBS.|Start the replay buffer|Clip that|Clip that and make it vertical with subtitles|Any dropped frames?|Go live|End the stream|Start recording.|Pause the recording.|Stop recording.",
    "what counts only in or after a call, see meetings_test.py": "What came in?|Talk anyway",
    "what counts only once there is a timer, a backup, a note or a lesson: alarms_test.py, backup_test.py, pins_test.py, lesson_test.py": "Cancel the timer.|Run my backup now.|Stop my backup.|Hide my sticky notes.|Forget the note on Maria Lopez|Copy the lesson|open the lesson",
    "what the Minecraft teammate is told, which is off here: its own tests in addons/mate have it": "Build a wall from here to there, three high.|a bridge over this water|a house like that one, over there|make the roof from spruce|copy this side to the other side|tear that down|here|Higher|not there|a bit to the left|follow me|Get us ready for the night|Put 20 cobblestone in my chest|take two dirt out of my chest|Guard me",
}
QUOTES = {k: why for why, all_ in QUOTES.items() for k in keys(all_)}

WHOLE = {"the last hour": "Forget the last hour", "today": "Forget today", "this conversation": "Forget this conversation", "that was wrong you should have": "That was wrong, you should have clicked home."}         # a document that names only the part that changes


# A question back is right here, and the document does not say otherwise.
BACK = {k: why for why, all_ in {"it cannot know which repository": "Make an issue of this error in GitHub.", "the practice page names nobody": "who wrote it?", "the order page has no box for a town; pdfform_test.py has the PDF it is about": "Fill in this form, my name is Ada Lovelace and I live in Oslo.",
                                 "nothing here says what, or where Sam is to be found": "Send this to Sam.", "no console window here; terminal_test.py has one": "Run git status in this window and tell me what it says.",
                                 "that add-on is off until he switches it on; mate_test.py has it on": "Have my teammate in the practice world get ten iron.|Get ten iron|have my teammate get ten iron|Start the practice world with my Minecraft teammate and have it get ten iron."}.items() for k in keys(all_)}


LATE = 12           # so many new sentences may wait for a model: fifty lanes write into the documents, and none should be held up because another one did


def documents():
    """The pages he reads. Five left out are for whoever builds on it: what they quote is a rule or a task of a model test. KNOWN.md is written from src/book, and appbook_test.py says every phrase of that. CODING.md is about add-ons that are off here: devaddons_test.py has them on and says its sentences. Half of HANDSFREE.md means something only after something else: handsfree_guide_test.py says all of it, with that before it."""
    return [p for p in (PUBLIC / "README.md", PUBLIC / "CHANGELOG.md", *sorted((PUBLIC / "docs").glob("*.md"))) if p.is_file() and p.name not in ("AGENTS.md", "BENCHMARK.md", "MODELS.md", "KNOWN.md", "CODING.md", "HANDSFREE.md")]


CODERS = "### (?:code|terminal)"          # they need a terminal or an editor in front, so devaddons_test.py says their sentences


def quotes(paths):
    """(file:line, sentence, is this where it promises "without an AI model") for all that stands in quotes, each sentence once."""
    out = {}
    for p in paths:
        whole = re.sub(r"(?s)```.*?```|<[^>]*>|`[^`\n]*`", lambda m: "\n" * m[0].count("\n"), p.read_text("utf-8-sig"))
        head = ""
        for n, line in enumerate(whole.splitlines(), 1):
            head = line if line.startswith("#") else head
            if p.name == "CHANGELOG.md" and re.match(r"### (?:Fixed|Known gaps|Thanks)", head): continue          # tells what went wrong, in the words it went wrong with
            if "CODING.md" in line: continue        # these too are for those add-ons
            if p.name == "GALLERY.md" and re.fullmatch(CODERS, head): continue          # and so are these
            for m in re.finditer(r'["\u201c]([^"\u201c\u201d]+)["\u201d]', line):
                k = key(m[1])
                if k:
                    out[k] = (*out[k][:2], out[k][2] or "without an AI model" in head) if k in out else (f"{p.name}:{n}", WHOLE.get(k, m[1]), "without an AI model" in head)
    return out


# ---- the stand-ins -----------------------------------------------------------------
DID, HEARD, ASKED = [], [], []          # what a part would have done; what the brain was asked; what he was asked


class Quiet:
    """Takes every call and does nothing."""
    def __init__(s, *a, **k): pass
    def __getattr__(s, n):
        if n.startswith("__"): raise AttributeError(n)
        return lambda *a, **k: None


class Clip(Quiet):
    past, now = [], ("nothing", 0)
    def look(s): return "nothing", ""


class Hands:
    def __init__(s, *a, **k): pass
    def call(s, what, **k): return dict(ok=True, ms=1, text="", data=dict(windows=[], apps=[]))
    def close(s): pass


FINE = '{"do":"answer","say":"Fine."}\n'


class Brain:
    long, cut, kind = 10 ** 9, 0, "stand-in"
    def warm(s, *a): return s
    def gone(s): return False
    says = FINE
    def ask(s, asked, on_text=None, picture=None):
        HEARD.append(asked); out, Brain.says = Brain.says, FINE          # what a test puts there is said once
        if on_text: on_text(out)
        return dict(final=out, ms=1)
    def close(s): pass
    kill = drop = close


class Page(injection_test.Page):
    tabs = [dict(id=20 + n, label=label, selected=not n, role="TabItem") for n, label in enumerate(("Home / X", "lofi hip hop - YouTube", "Invoice 2231 - Billing"))]
    snapshot = None         # nothing here is still loading
    def links(s): return set()
    def aloud(s): return None


class Window(Page):
    """A program that is no browser."""
    tabs, tap = [], property(lambda s: (_ for _ in ()).throw(AttributeError("tap")))


class Desktop:
    page, more = None, None
    def __init__(s, *a, **k): s.front, s.numbers, s.seen, s.watching, s.eager, s.apps = 7, {7: 1}, {}, False, False, {}
    def current(s, *a): return s.page
    known = go = open = tab = at = front_of = view = current
    def windows(s): return [dict(window_id=h, pid=h, app_name=exe, title=title, is_on_screen=True, minimized=False, z_index=h, bounds=dict(x=0, y=0, width=900, height=700)) for h, _, exe, title in OPEN(s)]
    def describe(s, w=None): return "Open windows:\n" + "\n".join(json.dumps(dict(window=n + 1, app=x["app_name"], title=x["title"], **(dict(current=True) if x["window_id"] == s.front else {}))) for n, x in enumerate(s.windows())) + s.more()
    def installed(s): return {}
    def allowed(s, pid): return True
    def has(s, n): return n in ("discord", "calculator", "obs", "chrome", "spotify")
    def running(s, n): return next((w for w in s.windows() if n in w["title"].casefold()), None)
    def titled(s, n): return None
    def elsewhere(s, pick, here=None): return None
    def names(s, f): return []
    def close(s): pass


OPEN = lambda desktop: [(7, 7, Desktop.page.app, Desktop.page.title), (8, 8, "Discord.exe", "#general - Discord"), (9, 9, "CalculatorApp.exe", "Calculator"), (10, 10, "soffice.bin", "Orders.ods - LibreOffice Calc")]
def put(page, **more): vars(page).update(more); return page
tabbed = lambda *labels: [dict(role="TabItem", label=x) for x in labels]
PAGES = dict(
    social=lambda: Page(link("Home"), link("Notifications (3 unread)"), *tabbed("For you"), button("Subscribe"), button("Export"), button("Post"), box("Search"), box("What is happening?"), button("Like, my cat Miso"), button("Like, cats of Lisbon"), button("Like, a bike ride"),
                        text="My cat Miso sleeps all day. Cats of Lisbon, a thread. A bike ride along the river. Refund policy: thirty days.", title="Home / X", url="https://x.com/home"),
    video=lambda: Page(*(link(x, value=f"https://www.youtube.com/watch?v=abcdef{n}") for n, x in enumerate(("lofi hip hop radio 3 hours", "Jazz for a rainy day 1 hour", "How candles are made 12 minutes"))), box("Search"), button("Subscribe"), text="lofi hip hop radio. The price of a candle. 1.2M views", title="lofi hip hop radio - YouTube - Google Chrome", url="https://www.youtube.com/results?search_query=lofi"),
    watch=lambda: Page(link("Home"), box("Search"), button("Pause"), button("Subscribe"), text="How candles are made. 12 minutes. 1.2M views", title="How candles are made - YouTube - Google Chrome", url="https://www.youtube.com/watch?v=abcdef2"),
    letter=lambda: Window(dict(role="Edit", label="Untitled 1", value="", focused=True), text="", title="Untitled 1 - LibreOffice Writer", url="", app="soffice.bin"),
    upload=lambda: Page(button("Cancel"), text="talk.mp4 Uploading, 62 percent", title="Upload - Google Chrome", url="https://upload.example/"),
    shop=lambda: put(Page(*tabbed("Three laptops - Shop", "Laptop test 2026 - Reviews"), *(button(f"Add {x} to the cart") for x in ("Aero 14", "Brook 15", "Core 13")), text="Laptops. Aero 14, 16 GB, 999 dollars. Brook 15, 32 GB, 1,299 dollars. Core 13, 8 GB, 749 dollars.", title="Three laptops - Shop - Google Chrome", url="https://shop.example/laptops"),
                      tabs=[dict(id=20, label="Three laptops - Shop", selected=True, role="TabItem"), dict(id=21, label="Laptop test 2026 - Reviews", selected=False, role="TabItem")]),
    orders=lambda: Page(button("New order"), box("Customer"), box("Item"), box("Quantity"), dict(role="ComboBox", label="Priority", value="Normal"), dict(role="CheckBox", label="Gift wrap"), button("Save order"), button("Duplicate Maya Ruiz, desk lamp"), button("Edit Maya Ruiz, desk lamp"), link("Invoices"),
                        text="Orders. Maya Ruiz, desk lamp, 1, 48.00. Kim Osei, two seats, 120.00. Order 1041, 1042, 1043.", title="Order desk - Google Chrome", url="https://orders.example/"),
    mail=lambda: Page(button("Reply"), button("Send"), box("To", "priya@example.com"), box("Subject", "March"), box("Message body"), *(button(f"Unsubscribe from {x}") for x in ("Shoe Shop", "My Bank", "Travel Deals")), text="Priya: can you send me the March figures? Newsletters: Shoe Shop, My Bank, Travel Deals.", title="Inbox - Mail - Google Chrome", url="https://mail.example/"),
    board=lambda: Page(button("Card: film"), button("Card: invoice"), *(dict(role="List", label=x) for x in ("To do", "Doing", "Done")), text="To do: film, invoice. Doing: nothing. Done: site.", title="Studio - Board - Google Chrome", url="https://board.example/"),
    error=lambda: Page(button("Retry"), link("Docs"), text="Error 0x80070057: the parameter is incorrect. Build failed in login.ts line 12.", title="Build 812 - Google Chrome", url="https://ci.example/812"),
    sheet=lambda: Window(dict(role="DataItem", label="A1", value="Date"), dict(role="DataItem", label="C1", value="Total"), dict(role="DataItem", label="C2", value="48"), text="Date, Name, Total. 3 March, Ada, 48. 1 March, Kim, 120.", title="Orders.ods - LibreOffice Calc", url="", app="soffice.bin"),
    game=lambda: Window(text="Sword of Dawn. +12 fire damage.", title="Sword of Dawn", url="", app="dawn.exe"))


# ---- the moment a sentence belongs to ---------------------------------------------------
def deed(s, kind, said): s.terppilot.past.begin(); s.terppilot.past.add(kind, said, back=lambda: None, do="sys")
def found(s, *names): s.host.system.found = s.host.system.every = [str(soak.OUT / n) for n in names]; s.host.system.fresh = time.time()
def routine(s, name, **more): h = s.host.habits; h.state["routines"][name] = dict(dict(steps=["open OBS", "open Discord"]), **more); h.names = {" ".join(words.clean(n)): n for n in h.state["routines"]}
def shows(s, steps=("open OBS", "start the recording", "open Twitch", "mute Discord")): routine(s, "stream mode", steps=list(steps))
def ran(s, how="stopped", going=False):
    """Stream mode, that has got to its third step."""
    shows(s); h = s.host.habits; run = course.new("stream mode", h.steps("stream mode")); [course.mark(run, n, "done") for n in (0, 1)]
    h.state["course"] = run; h.running, h.since_run = {"stream mode"} if going else set(), False
    if not going: course.stop(run, 2, how)
def taught(s): s.host.habits.lesson.begin("podcast setup"); s.host.habits.lesson.add("open OBS", dict(status="done", say="Done.", steps=[dict(do="open")]))
def timer(s, what, **k): s.timers.put(s.timers.list + [dict(dict(at=time.time() + 600, what=what), **k)])
def ringing(s): s.timers.ringing = [dict(at=time.time(), what="tea", rang=time.time())]; s.rang = 0
def lesson(s): s.host.guide.lesson = Fake(open=True, lending=None, request="", n=2, past=[Fake(say="Open Settings")], goal="turn on dark mode", step=None, finish=lambda *a: None)
def reading(s, on): b = listen.Book("Candles", "https://a.example/", [(True, "Wax"), (False, "Wax melts. It burns."), (True, "Price"), (False, "Four euros.")]); b.at = 2; s.host.listen.book, s.host.listen.reading = b, on
def drawing(s): d = s.host.draw; d.made, d.drawn_at = [dict(k="ring", batch=1, glue=None, id="a"), dict(k="arrow", batch=1, glue=None, id="b")], time.time()
def agent(s): s.host.workers.all = [Fake(id="a", name="laptop", state="working", boss=None, ended=None, private=False, step="reading", result="", files=[], begun=time.time(), stop=lambda *a: None, fields=dict)]
def answered(s):
    s.host.agents.latest = a = dict(conv=dict(app="codex", id="read-out", title="Login"), told=time.time(), text="One. Two. Three.", at=time.time(), pos=0, heard=True)
    s.host.agents.answers = {("codex", "read-out"): a}
def tidied(s): s.host.system.kept["done"] = [dict(id=1, at=time.time(), what="Tidied downloads", did=[], made=[])]
def running(s): s.active = "a long job"
def rolling(s): s.terppilot.roll.on = True
def quiet(s): s.mode = "hush"
def held(s): s.mode = "hold"
def marked(s): s.host.chores.near = lambda *a: True
def lined(s): s.line.rows, s.line.act = lambda *a: [("open my calendar", None), ("tell me the weather", None)], lambda *a: ("Okay.", False)
def cut(s): s.rest = dict(text="And the rest of it.", at=time.time(), after=s.saying)
def heard(s): s.host.hearsay.clip, s.host.hearsay.over = b"", time.monotonic()
def chat(s): s.host.onair.state.update(site="twitch"); s.host.onair.on = True
def played(s): s.host.tunes.last = Fake(at=time.time(), job=s.terppilot.past.last, what="jazz", on="", some=True, had=[], tab=None, song="", name="")
def match(game, **more):
    """A match is running, and the game says how it stands."""
    now = dict(started=True, over=False, alive=True, us=7, them=5, round=13, phase="live", bomb="planted", back=0,
               mine=dict(health=80, most=600, armor=50, helmet=True, money=4000, kills=3, deaths=1, assists=2, clip=12, spare=90, side="CT", level=6, buyback=500, buyback_wait=0, ult=dict(level=1, wait=20, can=False)))
    def set_(s): g = s.host.gamefeed; g.front, g.open, g.last, g.tells = lambda: game, lambda: (game, ""), {game: dict(now, at=time.monotonic())}, [dict(more, game=game)] if more else []
    return set_
def hears(s): s.host.listen.on = lambda: True; s.host.listen.ring.loud = time.monotonic()
def captioned(s): s.host.captions.on = True
def talk(*said): return lambda s: s.recent.extend(("assistant" if n % 2 else "user", x) for n, x in enumerate(said))
def after(*said): return lambda s: [talk(*said)(s), timer(s, "the pasta")]
def diagram(s): drawing(s); s.host.draw.script = dict(title="How a website works", batch=1); talk("draw me a diagram of how a website works", "There it is: the browser, the server and the database.")(s)
def quicklist(s): s.host.hello.level = lambda: 0
def calendar(s): s.host.agenda.feeds = [Fake(home="cal.example", key="k", secret="s")]
def notices(s): s.host.inbox.on = lambda: True
def obs(s): s.host.obs.there = lambda: True
def filming(s):
    """OBS answers: two scenes, a webcam, music and a chat overlay, and it streams and records."""
    items = [dict(sourceName=n, sceneItemId=i, sceneItemEnabled=True, inputKind=k) for i, (n, k) in enumerate((("Webcam", "dshow_input"), ("Chat overlay", "browser_source"), ("Music", "ffmpeg_source")))]
    says = dict(GetSceneList=dict(scenes=[dict(sceneName="Game", sceneIndex=1), dict(sceneName="BRB", sceneIndex=0)], currentProgramSceneName="Game"), GetSceneItemList=dict(sceneItems=items),
                GetInputList=dict(inputs=[dict(inputName=x["sourceName"], inputKind=x["inputKind"]) for x in items]))
    obs(s); s.host.obs.reach = lambda: Fake(ask=lambda what, **k: says.get(what, dict(outputActive=True)))
def skill(s):
    d = soak.OUT / "skills/release-notes"; d.mkdir(parents=True, exist_ok=True); (d / "SKILL.md").write_text("---\nname: release-notes\ndescription: Writes release notes from a list of changes.\n---\nWrite them short.\n", "utf-8")
    s.host.skills.there = lambda: [skills.Skill(d)]
def deeds(s): [deed(s, k, x) for k, x in (("sound", "the volume"), ("files", "the name of invoice.pdf"), ("text", "the text in Notes"))]


WEB_GOAL = "Use web search to explain how to reset the Windows print queue."
WEB_REPLY = "Practice web answer."
WEB_PRIOR = "My private project is Garden"


SCENES = [      # the page, what else is there, and the sentences
    ("social", talk(WEB_PRIOR, "Understood."), WEB_GOAL),
    ("orders", None, "Add an order for Ada, two brass gears, high priority.|Add an order for Ada, two brass gears, high priority, gift wrapped.|Add an order for Ada, two brass gears.|Duplicate Maya's order, then change the copy to a floor lamp.|Put the rows I copied into this form.|"
                     "Copy the order numbers and totals from this page into the spreadsheet.|Make a pie chart of these numbers."),
    ("orders", talk("add an order for Ada, two brass gears", "Added Ada's order for two brass gears."), "No wait, make that four."),
    ("social", after("set a timer for ten minutes for the pasta", "Okay, ten minutes, for the pasta."), "No wait, make that twelve."),
    ("social", calendar, "What does my day look like?|When is my next meeting?|Find 45 minutes tomorrow, leaving ten minutes around each meeting.|Find 45 minutes tomorrow from nine to noon, leaving ten minutes around each meeting."), ("social", notices, "What did I miss?|Tell me when Sam writes.|When Sam writes, read it to me.|Anything from Sam?"),
    ("social", filming, "Switch to the BRB scene.|Go back to the previous scene.|What scenes do I have in OBS?|Hide my webcam on stream.|Show the chat overlay in OBS.|Mute my mic in OBS.|Mute the music on stream.|Start the replay buffer.|Clip that.|"
                        "clip that and make it vertical with subtitles|Go live.|End the stream.|Am I live, and how many dropped frames?|Mark that: great fight.|mark that"),
    ("social", lambda s: timer(s, "the pasta"), "Five more minutes on the pasta.|Take two minutes off.|Pause the timer.|Carry on with the timer.|pause all timers"),
    ("social", obs, "Am I live?"), ("social", skill, "Use my release notes skill on this page."), ("social", quicklist, "Skip the tips"),
    ("social", talk("I am making a video course for streamers", "Nice. What will be in it?", "forty short lessons about editing"), "Ask Claude and Codex what we should charge, and tell me where they disagree."),
    ("social", talk("find the newest file in my downloads", "The newest is lease.pdf."), "Ask Codex what we did last"),
    ("shop", None, "Have an agent compare these three laptops while I keep working.|Compare these two tabs."),
    ("watch", None, "What is this video about?|Follow this video with me|Give me the short version of this video.|Jump to where he talks about the price.|Skip ahead 30 seconds|Rewind.|jump to 2:30|start it over|Skip the ad|rewind ten seconds|Skip ahead thirty seconds."), ("social", lambda s: tongue.use("de"), "Weck mich morgen um halb acht."), ("social", lambda s: tongue.use("fr"), "Mets du lait sur la liste de courses"),
    ("social", lambda s: setattr(silent, "on", True), "Talk to me again"), ("watch", hears, "What did he just say?"), ("watch", None, "Put captions on this video."), ("watch", captioned, "Make the captions bigger|Save these captions|Stop the captions"),
    ("mail", None, "Unsubscribe from all of these except my bank.|unsubscribe from all of these|Reply to this mail with the March figures from the ledger.|Check this before I send it.|Attach the newest screenshot."),
    ("mail", lambda s: routine(s, "send the weekly report to ...", order=["who"], taught={}), "Send the weekly report to Priya."),
    ("video", None, "Play the second video.|Pause.|Next song."),
    ("board", None, "Put the film card under Doing."),
    ("error", None, "What does this error mean?|What is this error and how do I fix it?|Make an issue of this error in GitHub.|Ask Codex what broke the build."),
    ("sheet", None, "Put 45 in C7.|Put a total under column C.|Sort by date.|Make this row bold."), ("letter", None, "Write a heading and two paragraphs about our move to Utrecht in May."), ("upload", None, "As soon as it says Uploaded, open Twitch."),
    ("game", match("cs"), "How much health do I have?|What's the score?|Tell me when I respawn.|How much money and ammo do I have?|What's my KDA?|When do I respawn?|Is the bomb planted?|Tell me when the next round starts.|Tell me when I have 4,000 gold.|Tell me when the match starts."),
    ("game", match("dota"), "When is my ult ready?|Can I buy back?"), ("game", match("cs", what="alive"), "Stop waiting"), ("social", played, "Something else"), ("social", marked, "Make these small enough to send.|Make a PDF out of these pictures."), ("social", cut, "Go on."), ("social", lined, "skip that one|do the last one first"), ("social", heard, "Play that again"),
    ("orders", None, "Fill in this form, my name is Ada Lovelace.|Fill in this form, my name is Ada Lovelace and I live in Oslo."), ("mail", None, "Find the email from Katrin about the deposit.|Write her that Friday works."),
     ("social", chat, "Read me chat|what's chat saying|tell me when chat asks a question|stop reading chat|Tell chat I'll be right back"), ("mail", None, "Send this to Sam."), ("orders", None, "Double-click the first row."),
    ("game", None, "What does this item do?|This is a game|This is not a game"),
    ("social", rolling, "faster|slower|that's good"),
    ("social", running, "Stop.|Stop"),
    ("social", quiet, "You can talk again"), ("social", held, "I'm back"), ("social", ringing, "okay|snooze"),
    ("social", drawing, "Cross that out.|make it red|clear the drawings|Erase that."), ("social", diagram, "Make it simpler.|Move the diagram to my other screen.|Take the last one away.|Add a cache in front of the database."),
    ("social", lesson, "Again.|Why?|Back.|Go back.|Skip this.|Do this one for me.|Do the rest."),
    ("social", deeds, "Undo|Undo that.|undo the last three|undo everything|undo the rename|put the volume back"),
    ("social", lambda s: found(s, "invoice.pdf"), "open it|show me where it is|rename it to invoice March|move it to Documents|Zip this folder."),
    ("social", lambda s: [found(s, "invoice.pdf"), talk("find the newest file in my downloads", "The newest is invoice.pdf, from today.")(s)], "Delete it."),
    ("social", lambda s: found(s, "photos.zip"), "Unzip it."), ("social", lambda s: found(s, "talk.mp4"), "Make it vertical and small enough for Discord, 10 MB.|Take the silent parts out.|Turn the last five seconds into a GIF.|Get me a good picture for the thumbnail."),
    ("social", tidied, "Put my downloads back.|Put my downloads back"),
    ("social", lambda s: s.host.system.kept["layouts"].update(streaming=[]), "Put up my streaming setup."),
    ("social", lambda s: [routine(s, n) for n in ("stream mode", "movie night")], "stream mode|Movie night.|Add mute Discord to stream mode."),
    ("social", lambda s: [routine(s, "stream mode"), talk("add mute Discord to stream mode", "Okay, stream mode mutes Discord too.")(s)], "Take OBS out of it."),
    ("social", shows, "What are the steps of stream mode?|In stream mode, move step 4 to the start.|Rename stream mode to show time.|Add mute Slack to stream mode after the OBS step.|Swap step two and three in stream mode.|Copy stream mode as game night.|Stream mode without Discord|stream mode, but skip step two|add wait until it says Ready to stream mode"),
    ("social", ran, "Where did you stop?|Start over.|Go on from step three.|Go on with stream mode.|forget that run"), ("social", lambda s: ran(s, going=True), "Pause the routine."),
    ("social", taught, "Ignore that|just note it, don't do it: open Twitch|Forget the routine"),
    ("social", lambda s: routine(s, "send update", steps=["open the chat with {who}", "write {topic} is ready"]), "send update to Sam about the launch"),
    ("social", lambda s: timer(s, "the pasta"), "How long is left on the timer?|How long is left?"),
    ("social", lambda s: s.timers.set(when.asked("set an alarm for 7 am")), "What alarms do I have?|Cancel my 7 am alarm."),
    ("social", agent, "Stop the laptop one.|Tell the laptop one to leave out anything over two thousand."),
    ("social", lambda s: [agent(s), vars(s.host.workers.all[0]).update(state="done", ended=time.time(), result="The Aero 14 is the best buy.", files=["report.md"])], "Show me the result."),
    ("social", lambda s: [agent(s), vars(s.host.workers.all[0]).update(state="failed", ended=time.time(), result="The page did not load.")], "Try again."),
    ("social", lambda s: reading(s, True), "Skip this part."), ("social", lambda s: reading(s, False), "Go on where you stopped."),
    ("social", answered, "Read me the rest."),
    ("social", lambda s: s.notes.add("My dog is called Biscuit"), "forget that my dog is called Biscuit|What do you know about my dog?"),
    ("social", lambda s: [s.notes.add(x) for x in ("My dog is called Biscuit", "My dog is afraid of thunder")], "Forget everything about my dog."),
    ("social", lambda s: [s.notes.add(x) for x in ("When I say the den I mean Discord", "When I say the studio I mean OBS", "My browser is Chrome", "I use Spotify for music", "My code editor is Discord")], "open the den|close the den|open the studio|bring up my browser|switch to my music app|put my editor on the left screen"),
    ("social", lambda s: privacy.names.add("Chase"), "You can look at Chase again"),
]
MOMENT = {k: (page, set_) for page, set_, all_ in SCENES for k in keys(all_)}


# ---- what is said to the dictation, or to a question ----------------------------------------
MARKED = "Dear Anna, the meeting is on Tuesday at four, and we need the numbers by then."
STOPS = {"oh no stop"}              # a stop is one only while something runs
TYPED = {**{k: lambda t: words.is_stop(t) for k in STOPS}, "new line": lambda t: "\n" in dictate.written(f"Dear Anna {t} see you there"), "new paragraph": lambda t: "\n\n" in dictate.written(f"Dear Anna {t} see you there"), "done": lambda t: words.DONE.match(key(t)),
         "scratch that": lambda t: "Tuesday" not in dictate.written(f"See you Tuesday. {t}. Call me."), "no make that thursday": lambda t: dictate.written("See you Tuesday, " + t) == "See you Thursday",
         "you sure": lambda t: all(words.verdict(s) is None and words.asks_back(s) for s in (t, t.rstrip("?"))),
         "all done": lambda t: words.DONE.fullmatch(key(t)), "stop dictating": lambda t: dictate.STOP.fullmatch(key(t)),
         "type the words all done": lambda t: dictate.as_words(t) == "All done",
         "tidy that up": lambda t: dictate.Dictation(Quiet()).command(t), "no": lambda t: words.verdict(t) is False, "insert my address": lambda t: snippets(t), "click 14": lambda t: digits.PRESS.fullmatch(t), "type hello into 7": lambda t: digits.TYPE.search(t), **dict.fromkeys(("shorter", "more polite", "shorter and more polite", "make it a list", "in spanish"), lambda t: rewrite.order(t, MARKED))}


def snippets(t):
    k = styles.Kept(); k.texts = {"my address": "Main Street 1"}; m = k.phrases().search(t); return m and m["b"]


# ---- one real session, and what comes of a sentence --------------------------------------
REAL = {"undo"}                     # these run for real: what they put back are stand-ins, see deeds()
SPLIT = {"app": "open", "app on": "open", "site": "go", "search": "go"}


def world(follow=False):
    app.Desktop, app.Hands = Desktop, Hands
    app.brains.make = host.make = lambda *a, **k: Brain()
    pulse.Boxes, system.Clip, system.Sound, system.Power, system.Display = Quiet, Clip, Quiet, Quiet, Quiet
    app.Session.bell = lambda s, kind: Fake(keep=lambda rows: None, shown=lambda: ())
    pc.frame = pc.shift = pc.sound = pc.media = lambda *a, **k: None; pc.covers = lambda *a: False
    app.Session.no_ears, app.Session.dictate = lambda s: None, lambda s, key=False, first="": DID.append("type what he says")
    talk = lambda app_, *names: agents_test.App(app_, [(f"{app_}{n}", name, agents_test.IDLE, 30 + n, "") for n, name in enumerate(names)])
    agents.Hub = lambda: agents_test.Hub(dict(claude=talk("claude", "Website", "Video edit"), codex=talk("codex", "Shop"), t3=talk("t3", "Login page", "Price list")))
    pins.Pins.front, workers.Workers.ready, workers.WORK = lambda s: None, lambda s: None, soak.OUT / "work"
    native.launch = os.startfile = lambda *a: DID.append("started " + str(a))
    listen.Listen.keep, studio.Obs.reach, studio.there = lambda s: None, lambda s: None, lambda: False         # what this PC plays is not listened to here, and nobody knocks at his OBS
    listen.Listen.tube = lambda s, w: w is not None and "youtube" in w.url
    gaming.closed, system.System.windows = lambda *a, **k: None, lambda s: OPEN(s.host.desktop)
    parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"] = "none", "off"
    app.Session.approve = lambda s, what, chosen="", *a, **k: ASKED.append(f"{what} {chosen or ''}") and False          # he says no to everything
    s, L = app.Session(soak.push, set(), soak.OUT / "data/calls"), pilot.TerpPilot
    look, short, serve, hit = reflex.find, L.reflex, L.serve, []

    def find(goal, page, *a, **k):
        if r := look(goal, page, *a, **k): hit.append(r)

    def quick(self, goal, start, desktop=None):
        """A short command counts when it is certain, and then it is only written down."""
        hit.clear(); r = short(self, goal, start, desktop)
        if r or not hit: return r
        h = hit[0]
        if h.kind == "erase" and not self.draft: return None         # there is nothing it wrote
        if h.kind == "click" and self.risk(dict(do="click", id=h.value["id"]), self.window): return None         # the brain has it asked
        DID.append(SPLIT.get(h.kind, h.kind)); STEP.append((h.kind, h.name)); self.steps.append(dict(do=h.kind))
        return dict(status="done", say="Done.", steps=self.steps, calls=0, repairs=0, first_action_ms=1, total_ms=1, focus_ms=0, quick=True, proof=["seen"])

    def served(self, step, window):
        if follow and step["do"] == "habit" and step.get("act") == "long":
            # This only dispatches its steps. Count what they actually do and
            # what the planner is asked, still in this same simulated world.
            s.ran.clear()
            return serve(self, step, window)
        DID.append(step["do"]); STEP.append(step); self.steps.append(dict(step, ms=1)); self.served += 1
        if step["do"] in REAL: serve(self, step, window)
    reflex.find, L.reflex, L.serve = find, quick, served
    think = s.think
    def thinking(question, talk, needs):
        # A direct web question still needs a model. A planner handoff stays on the original path.
        if needs != "web" or HEARD:
            return think(question, talk, needs)
        check("the web thinker gets only the new question", talk == [] and WEB_PRIOR.casefold() not in question.casefold() and not DID)
        DID.append("web search"); STEP.append(dict(do="think", needs="web"))
        return WEB_REPLY
    s.think = thinking
    s.stop = lambda *a, **k: DID.append("stop"); s.goodbye = lambda t: DID.append("goodbye"); s.enough = lambda t: DID.append("stop scrolling")
    lined = s.in_line; s.in_line = lambda *a, **k: lined(*a, **k) and not DID.append("the line")       # what waits is told, or changed, without a request
    mode = s.set_mode; s.set_mode = lambda to, *a, **k: (DID.append("mode " + (to or "off")), mode(to, *a, **k))
    hush = s.silent_now; s.silent_now = lambda text: hush(text) and not DID.append("silent")
    s.quieted = lambda later=0: (DID.append("rung"), s.timers.answer(later))
    s.real = L; s.state = "live"
    if follow:
        s.ran = threading.Event(); s.ran.set()
        go = s.host.habits.go
        def run(*args, **kwargs):
            try: return go(*args, **kwargs)
            finally: s.ran.set()
        s.host.habits.go = run
    return s


STEP = []           # the whole step behind the last word in DID
ATLAS = {key("Watch my Codex sessions for project Atlas until I say stop."): ("codex", False),
         key("Manage my sessions for project Atlas until I say stop"): (None, True)}


def atlas(s, said, app_id, manage):
    """Only the guide's project examples have this folder open. A title alone is a decoy."""
    codex = s.host.agents.hub["codex"]
    target = dict(app="codex", id="build", title="Compiler fix", extra=r"C:\work\Atlas",
                  state=agents_test.IDLE, status="idle", updated=time.time(), steps=1)
    other = dict(target, id="invoice", title="Atlas", extra=r"C:\work\Billing", state=agents_test.NEEDS_YOU, status="active")
    with patch.object(codex, "list", lambda limit: [dict(other), dict(target)][:limit]):
        s.written(said)
    w = s.standing
    check(f"only the verified Atlas session: {said}",
          w and w.scope and w.scope.app == app_id and w.scope.home == ("folder", "c:/work/atlas")
          and w.managing == manage and w.local_alerts != manage
          and {n: rows for n, rows in w.last.items() if rows} == {"codex": {("build", agents_test.IDLE, None)}}
          and not ASKED and not HEARD, (w and w.last, ASKED, soak.seen))


def before(s, page="social", what=None):
    """As if nothing had been said yet, and then what this sentence needs."""
    s.standing = None       # a watch belongs to the sentence that started it
    tongue.use("en"); silent.on = False; h = s.host; s.state, s.mode, s.active, s.recent, s.terppilot.open, s.terppilot.roll.on, s.timers.ringing = "live", "", None, [], False, False, []
    h.agenda.feeds, h.draw.script, h.tunes.last, h.gamefeed.last, h.gamefeed.tells = [], None, None, {}, []; [vars(h.gamefeed).pop(n, None) for n in ("front", "open")]
    h.onair.state, h.onair.on, h.hearsay.clip, s.rest = {}, None, None, None; vars(h.chores).pop("near", None); vars(s.line).pop("rows", None); vars(s.line).pop("act", None)
    [vars(a).pop(n, None) for a, n in ((h.inbox, "on"), (h.obs, "there"), (h.obs, "reach"), (h.listen, "on"), (h.hello, "level"), (h.skills, "there"))]
    s.terppilot.past, h.guide.lesson, h.listen.book, h.listen.reading, h.agents.latest, h.agents.answers, h.workers.all = undo.Past(), None, None, False, None, {}, []
    h.system.found, h.system.every, h.system.kept, h.draw.made, h.teach.watch, h.teach.draft = [], [], dict(layouts={}, done=[]), [], None, None
    h.habits.state.update(routines={}, watchers=[], schedules=[], course={}); h.habits.names, h.habits.lately = {}, ("", 0); h.habits.running = set(); h.habits.lesson.end()
    s.notes.save([])
    h.listen.ring.loud, h.captions.on = 0, False
    if s.timers.list: s.timers.put([])
    Desktop.page = PAGES[page]()
    if what: what(s)


def say(s, said, k=None, page="social"):
    """(what it did at once, was the planner asked, what he saw) for one sentence in the moment it belongs to."""
    scene = k or key(said)
    before(s, *MOMENT.get(scene, (page, None))); [x.clear() for x in (DID, STEP, HEARD, ASKED, soak.seen)]
    if scene in ATLAS:
        atlas(s, said, *ATLAS[scene])
    elif k == key("Weck mich morgen um halb acht."):
        # "Tomorrow" after midnight needs a question. Try the guide's example in the daytime.
        morning = time.mktime((*time.localtime()[:3], 10, 0, 0, 0, 0, -1))
        with patch.object(when, "time", Fake(time=lambda: morning)):
            s.written(said)
    else:
        s.written(said)
    if hasattr(s, "ran") and not s.ran.wait(10):
        raise AssertionError(f"not all the steps of {said!r} came back")
    if "web search" in DID:
        announced = any(m.get("t") == "result" and m.get("status") == "answer" and m.get("text") == WEB_REPLY for m in soak.seen)
        check(f"web answer without a planner: {said}", announced and not HEARD and DID == ["web search"])
    # A quiet project can also start in the worker without a planner.
    # Count it only when the watch is live and the user got the matching result.
    if s.standing and (s.standing.local_alerts or s.standing.scope and s.standing.managing and not HEARD):
        announced = any(m.get("t") == "result" and m.get("status") == "watching" for m in soak.seen)
        check(f"watching locally without a planner: {said}", announced and not HEARD and not DID, (DID, soak.seen))
        DID.append("watch sessions"); STEP.append(("watch", s.standing.kind))
    return list(DID), [h for h in HEARD if "said" in h.casefold() or "goal" in h.casefold()], [m for m in soak.seen if m["t"] in ("note", "result", "mode")]


def asks(s):
    """What the documents say waits for a yes. The parts work for real here, and he says no each time."""
    programs.ask = lambda what, *a: (0, "Name             Id           Version Source\n---------------------------------------------\nVLC media player VideoLAN.VLC 3.0.21  winget" if what == "search" else "Found VLC media player [VideoLAN.VLC]\nVersion: 3.0.21\nPublisher: VideoLAN\nLicense: GPL" if what == "show" else "")
    lease = soak.OUT / "lease.pdf"; lease.write_bytes(b"%PDF"); MOMENT[key("Delete everything you have on me.")] = ("social", lambda s: s.notes.add("I like tea")); privacy.names.add("Chase")
    button_ = lambda page, name: next(i for i, r in PAGES[page]().rows.items() if r["label"] == name)
    REAL.update(("sys", "program", "privacy", "click"))
    s.terppilot.draft = (7, 1, "typed before"); s.terppilot.serve(dict(do="privacy", act="list"), None)
    check("after anything else was done, \"delete it\" is not about what was typed before", s.terppilot.draft is None, s.terppilot.draft)
    for said, k, plan, asked, left in (
            ("Write a post that says good morning, and post it.", None, dict(do="click", id=button_("social", "Post")), "post", lambda: not Desktop.page.did),
            ("Reply to this mail and send it.", key("Attach the newest screenshot."), dict(do="click", id=button_("mail", "Send")), "send", lambda: not Desktop.page.did),
            ("Delete it.", key("open it"), dict(do="sys", act="file", how="delete"), "lease.pdf", lease.exists), ("Install VLC.", None, None, "vlc", lambda: True),
            ("Delete everything you have on me.", None, None, "delete everything", lambda: "I like tea" in s.notes.all()), ("You can look at Chase again", None, None, "chase", lambda: "Chase" in privacy.names.all())):
        Brain.says = json.dumps(plan) + "\n" if plan else FINE
        MOMENT[key("open it")] = ("social", lambda s: found(s, "lease.pdf")); say(s, said, k)
        check(f"asks first, and a no is a no: {said}", len(ASKED) == 1 and asked in ASKED[0].casefold() and left(), (ASKED, STEP))


def stops(s):
    """"The PC shuts down in ten seconds. Say stop if you changed your mind." No request runs any more then, and it has to work in every way he can say it."""
    def typed(): s.written("stop")
    def heard(): t = time.perf_counter(); s.turn_here("stop", t - .5, t)
    def service(): s.over = 0.0; s.settled("stop", time.perf_counter())
    def escape(): down[:] = [1, 1]; press(); time.sleep(.06); press()
    press, s.escape, s.watch_order = s.escape, lambda: None, lambda tick: None           # the app looks at the key all the time, on a thread of its own, and here only we press it
    down, was = [], native.u; native.u = SimpleKeys(was, down)
    for name, way in (("typed", typed), ("by the microphone", heard), ("by the voice service", service), ("Escape twice", escape)):
        for what, on in (("while the PC is about to shut down", lambda: setattr(s.host.system, "down", time.time())), ("while he dictates", lambda: setattr(s.dictation, "on", True)), ("with nothing at work", lambda: None)):
            if what == "while he dictates" and way in (heard, service): continue          # then it is a word for the dictation, see dictate_test.py
            before(s); on(); DID.clear(); soak.seen.clear(); way(); s.host.system.down, s.dictation.on = 0, False
            check(f"stop {what}, {name}", DID == ([] if "nothing" in what else ["stop"]) and (way is not typed or bool(soak.texts("note")) == ("nothing" in what)), (DID, soak.texts("note")))
    native.u = was


class SimpleKeys:
    """Windows, but with an Escape key of our own."""
    def __init__(s, u, down): s.u, s.down = u, down
    def __getattr__(s, n): return getattr(s.u, n)
    def GetAsyncKeyState(s, key): return s.down.pop() if key == 0x1B and s.down else 0


def learn(s, thought, every, known, everything):
    """What the real planner writes for each of these, once. Only its first answer, and nothing of it is done."""
    todo = [k for k in thought if everything or k not in known]
    accounts.program = PROGRAM; system_, mind = pilot.SYSTEM + pilot.DESK + s.host.prompt() + parts.about(), None
    for n, k in enumerate(todo):
        if n % 12 == 0:                 # a clean memory now and then, as in the app
            if mind: mind.close()
            mind = MAKE("brain", system_, setup=parts.read("none")).warm('Warm up. Reply with {"do":"look"} only.')
        t, read = time.time(), steps.Steps(); read.add(mind.ask(thought[k])["final"] + "\n"); read.end()
        known[k] = "+".join(dict.fromkeys(str(x.get("do")) for x in read.all)) or "nothing"
        print(f"{every[k][0]:16}{every[k][1]}\n      {time.time() - t:.1f} s  " + " | ".join(steps.brief(x) for x in read.all)[:600], flush=True)
        KNOWN.write_text("{\n" + ",\n".join(f"{json.dumps(a, ensure_ascii=False)}: {json.dumps(b)}" for a, b in sorted(known.items())) + "\n}\n", "utf-8", newline="\n")
    if mind: mind.close()


# ---- the way people say it --------------------------------------------------------------
NUMBERS = {str(n): w for w, n in reflex.NUMBERS.items() if 0 < n < 100}


def spoken(said, now):
    """The same request as it comes out of a microphone: what is changed, and the words. now: it is to work at once, so every way is tried."""
    low = re.sub(r"(?<!\d)[.,!?;:](?!\d)|[.,!?;]$", "", said.lower()).strip()
    first = low.split()[0]; asks = said.rstrip().endswith("?") or first in ("what's", "that's", "stop")
    slip = re.sub(r"^(\S+ \S+) ", r"\1 uh ", low) if len(low.split()) > 2 else low
    if not now: yield "everything at once", f"hey terra pilot {slip} thanks" if asks else f"hey terra pilot can you {slip} please"; return
    yield "no capitals", low; yield "by name", "hey terra pilot " + low; yield "thanks", low + " thanks"; yield "a slip in the middle", slip
    if not asks: yield "please", "please " + low; yield "um", "um okay " + low; yield "can you", "can you " + low + " please"
    if re.search(r"\b[1-9]\d?\b(?!:)", low): yield "a number as a word", re.sub(r"\b[1-9]\d?\b(?!:)", lambda m: NUMBERS.get(m[0], m[0]), low)


same = lambda: (list(DID), re.sub(r', "more": (?:true|false)|"more": (?:true|false),? ?', "", re.sub(r'"ids": \[[^]]*\], ', "", json.dumps(STEP, default=str).lower())))          # more: whether it waits a moment for the rest of the sentence


def tries(s, every):
    """Every sentence once, plain. Gives what each came to, and those that went to the planner with what it was asked."""
    came, thought = {}, {}
    for k, (at, said, now) in every.items():
        if k in TYPED:
            came[k] = "typed"; check(f"understood while {'it works' if k in STOPS else 'he dictates'}: {said}", TYPED[k](said), at)
            continue
        t = time.perf_counter(); did, asked, saw = say(s, said, k); ms = 1000 * (time.perf_counter() - t)
        came[k] = "planner" if asked else "+".join(did)
        if k == key(WEB_GOAL):
            check("explicit web question goes straight to the web thinker", came[k] == "web search" and not HEARD, (at, came[k]))
        if k in (key("Search my Work vault for Roadmap 42."), key("Find the Markdown note Roadmap 42 in Documents/Work.")):
            check(f"local note lookup without a planner or web model: {said}", did == ["sys"] and not HEARD
                  and STEP[0].get("act") == "find" and STEP[0].get("kind") == "markdown note", (at, came[k], STEP))
        if k in MOMENT and MOMENT[k][1] is lesson:
            check(f"the guide takes it: {said}", came[k] == "guide", (at, came[k], STEP))
        if asked: thought[k] = asked[-1]
        if "-v" in sys.argv: print(f"      {at:16}{said[:72]:74}{came[k]:14}{ms:5.0f} ms  {'' if asked else str(STEP)[:150]}", flush=True)
        if now: check(f"at once, as promised: {said}", did and not asked and "web search" not in did, (at, came[k], saw))
        elif not did and not asked: check(f"understood: {said}", False, (at, saw))
    return came, thought


def main():
    every = {k: v for k, v in quotes(documents()).items() if k not in QUOTES}
    known = json.loads(KNOWN.read_text("utf-8")) if KNOWN.is_file() else {}
    s = world(); check("every part starts", not s.host.failed, s.host.failed); start = time.time()
    check("nothing is at work before anything was asked", not s.host.busy(), [n for n, a in s.host.addons.items() if getattr(a, "busy", bool)()])
    # A failed web lookup cannot silently fall back to the desktop planner.
    unavailable = "The chosen model cannot search."
    with patch.object(s.desktop, "current", side_effect=AssertionError("read the window")) as front, \
         patch.object(s, "think", side_effect=app.NoSearch(unavailable)) as lookup:
        did, asked, saw = say(s, WEB_GOAL)
        lookup.assert_called_once_with(WEB_GOAL, [], "web")
        check("the web model declined and the desktop stayed private", not did and not asked and not front.called
              and any(m.get("status") == "fail" and m.get("text") == unavailable for m in saw), saw)
    came, thought = tries(s, every)
    web = sum(route == "web search" for route in came.values())
    print(f"      {len(every)} sentences in {time.time() - start:.1f} s: {len(came) - len(thought)} without the planner (including {web} direct to a web model), {len(thought)} for the planner")
    if "claude" in sys.argv: return learn(s, thought, every, known, "all" in sys.argv)
    offered = set(re.findall(r'"do": ?"(\w+)"', pilot.SYSTEM + pilot.DESK + s.host.prompt() + parts.about()))
    new = [k for k in thought if k not in known]
    for k in new: print(f"new   {every[k][1]}   {every[k][0]}: no model has tried it yet")
    check(f"no more than {LATE} sentences wait for a try with a model", len(new) <= LATE, f"{len(new)}. Run lab/said_test.py claude, read what it wrote, and mend the code or the document")
    for k in thought:
        if k in new: continue
        at, said, _ = every[k]; kinds = known[k].split("+")
        check(f"it does not only ask back: {said}", known[k] not in ("ask", "fail", "nothing") or k in BACK, f"{at}: {known[k]}")
        check(f"the planner knows what to do: {said}", set(kinds) <= offered, f"{at}: it wrote {known[k]}, which it is not offered any more")
    worse = {}
    for k, (at, said, now) in every.items():
        if k in thought or came[k] in ("typed", "rung") or came[k].startswith("type "): continue
        say(s, said, k); plain = same()
        # A forwarded message is literal. The microphone variant also changes the message
        # (including a final "please"), so require the same address AND the exact new words.
        forward = (len(STEP) == 1 and isinstance(STEP[0], dict) and STEP[0].get("do") == "agent"
                   and STEP[0].get("act") in ("ask", "new") and STEP[0].get("text") == said.partition(" to ")[2]
                   and re.match(r"(?i)(?:ask|start) (?:a (?:new )?)?(?:hermes|t3 code)\b", said))
        for how, text in spoken(said, now):
            heard = words.names(text)
            _, asked, _ = say(s, heard, k)
            if forward:
                body = heard.partition(" to ")[2]
                expected = json.loads(plain[1])
                expected[0]["text"] = body.lower()
                check(f"same agent, literal message: {text}", not asked and body and same() == (plain[0], json.dumps(expected))
                      and STEP[0]["text"] == body, (at, plain, STEP))
                continue
            if same() != plain: worse[text] = f"{how}: {'planner' if asked else same()} instead of {plain}"
            check(f"said another way: {text}", same() == plain if now else asked or same() == plain, worse.get(text, ""))
    for x in worse.items(): print("     ", *x)
    for text, to in (("terra pilot stop", "stop"), ("hey terp pilot quiet mode", "mode hush"), ("hold on a second terra pilot", "mode hold"), ("goodbye terra pilot", "goodbye")):
        before(s, what=running if to == "stop" else None); DID.clear(); t = time.perf_counter(); s.turn_here(text, t - .5, t); check(f"heard by the microphone: {text}", DID == [to], DID)
    stops(s); asks(s); print(f"{time.time() - start:.1f} s")
    print("failed:" if failed else "all good", *failed, sep="\n  " if failed else " ")


if __name__ == "__main__":
    main(); sys.stdout.flush(); os._exit(bool(failed))
