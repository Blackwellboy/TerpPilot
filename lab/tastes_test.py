"""His own names for things and the apps he prefers: which notes and corrections say so, which commands use them, and that nothing else does. No window, no model.

    python lab/tastes_test.py
"""
from here import LAB, ROOT, SCRATCH
import json, random, shutil, sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import host as hosts, pilot, memory, desktop, pc, tastes, undo
HOME = Path(SCRATCH + "/tastes-test"); shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)
good, bad = 0, 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:500]}", flush=True)


def each(name, wrong): check(name, not wrong, wrong)


# ---- what a note says --------------------------------------------------------
NAMES = {
    "When I say the studio I mean OBS": ("studio", "OBS"), "By the den I mean Discord": ("den", "Discord"), "The studio is what I call OBS": ("studio", "OBS"), "I call Discord the den": ("den", "Discord"), "The user calls Discord the den": ("den", "Discord"),
    "when i say tunes i mean spotify": ("tunes", "spotify"), "When I say tunes. I mean Spotify.": ("tunes", "Spotify"), "So, um, when I say the board I mean, uh, Trello.": ("board", "Trello"), "we call Slack the office around here": ("office", "Slack"), "When I say the monster I mean Monster Hub": ("monster", "Monster Hub"),
    "Whenever I say notes, I'm talking about Obsidian.": ("notes", "Obsidian"), "whenever i ask for the ledger that's quickbooks": ("ledger", "quickbooks"), "From now on the ledger is QuickBooks": ("ledger", "QuickBooks"), "from now on call Visual Studio Code just code": ("code", "Visual Studio Code"),
    "My nickname for Discord is the cave": ("cave", "Discord"), "the cave is my name for discord": ("cave", "discord"), "PS means Photoshop, not PowerShell": ("ps", "Photoshop"), "no when I say the board I mean Miro": ("board", "Miro"), "Actually the board is Miro now, not Trello.": ("board", "Miro"),
    "When I tell you to open the vault I mean Bitwarden.": ("vault", "Bitwarden"), "The vault refers to Bitwarden": ("vault", "Bitwarden"), "I say the tube but I mean YouTube": ("tube", "YouTube"), "What I mean by the feed is Reddit.": ("feed", "Reddit"), "I mean Reddit when I say the feed": ("feed", "Reddit"),
    "I refer to Steam as the arcade": ("arcade", "Steam"), "In my house Netflix is called the telly.": ("telly", "Netflix"), "the telly's Netflix": ("telly", "Netflix"), "by mail i always mean outlook not gmail": ("mail", "outlook"), 'When I say "the lab" I mean "Notepad++".': ("lab", "Notepad++")}
KINDS = {
    "My browser is Brave": ("browser", "Brave"), "The user's browser is Brave": ("browser", "Brave"), "I use Spotify for music": ("music", "Spotify"), "The user uses Spotify for music": ("music", "Spotify"), "My favourite editor is Notepad++": ("editor", "Notepad++"), "I prefer Proton Mail for email": ("mail", "Proton Mail"),
    "Always use VLC for videos": ("video", "VLC"), "I prefer Firefox.": ("browser", "Firefox"), "I switched to Vivaldi, it's my main browser now.": ("browser", "Vivaldi"), "I don't use Chrome anymore, I use Firefox now.": ("browser", "Firefox"), "Please always use Firefox instead of Edge.": ("browser", "Firefox"),
    "Zen is my favorite browser.": ("browser", "Zen"), "I browse with LibreWolf.": ("browser", "LibreWolf"), "I like Brave better than Chrome.": ("browser", "Brave"), "I listen to music on YouTube Music.": ("music", "YouTube Music"), "I switched from Spotify to Tidal.": ("music", "Tidal"), "For music I use Amazon Music.": ("music", "Amazon Music"),
    "I use foobar2000 as my music player.": ("music", "foobar2000"), "When I ask for music use Spotify not YouTube.": ("music", "Spotify"), "My email is in Gmail.": ("mail", "Gmail"), "I read my mail in Thunderbird.": ("mail", "Thunderbird"), "I switched my e-mail to Proton Mail.": ("mail", "Proton Mail"), "I keep all my notes in Notion.": ("notes", "Notion"),
    "I prefer Obsidian over Notion.": ("notes", "Obsidian"), "I code in VS Code.": ("editor", "VS Code"), "I use Visual Studio as my editor, not VS Code.": ("editor", "Visual Studio"), "My calendar is Google Calendar.": ("calendar", "Google Calendar"), "Slack is my main chat app.": ("chat", "Slack"),
    "Alacritty is my terminal of choice.": ("terminal", "Alacritty"), "I watch my videos on YouTube.": ("video", "YouTube"), "My file manager is Total Commander.": ("files", "Total Commander")}
NOTHING = """when I say focus open Slack and mute it|When I say focus, open OBS and Discord|When I say camera, open OBS.|When I say movie time open Netflix and turn the volume to fifty.|whenever i say break pause the music|When I say stop I mean stop.|When I say soon I mean this week|when I say loud I mean eighty percent
When I say send it I mean press enter|My sister is Priya.|When I say the boss I mean Theo|I call my sister Pri|My dog is called Rex|Call me Captain|call Ada the lawyer|Call Theo when the pasta is done|I call Theo every Monday|My favourite app is Spotify|I like Trello, I mean it's fine.|I mean Spotify|Not Slack I mean Discord|Discord is a dumpster fire
Jira is a swamp|Excel is the devil|The best app is Spotify|The problem is Discord|what do I call Trello again?|Is the ledger QuickBooks?|maybe I should call Discord the cave|Don't call Spotify tunes anymore|The board isn't Trello|When I say the vault I mean, uh, never mind.|When I say the vault I mean|When I say the stuff I mean this|Priya calls Slack the office
Theo said when he says tunes he means Spotify|The office is closed on Fridays.|The meeting is on Zoom|The password is in Bitwarden|remember the portal is example.com/login|When I say the board I mean Trello, no wait, Linear.|When I say Insta or the gram I mean Instagram.
Use Firefox this time.|Open it in Chrome for now.|I'd like to use Outlook for this one.|Let's use Notion for this project.|I might switch to Firefox.|Priya prefers Outlook.|My wife uses Safari.|Our team uses Slack for chat.|I hate Outlook.|I never use Edge.|I use Chrome and Firefox.|My notes are half in Notion and half in Obsidian.
Which browser do I use?|Can I use Brave as my browser?|At work I use Outlook.|I use Edge for work and Chrome at home.|I use Outlook for my work email.|When Spotify is down I use YouTube.|I used to use Firefox.|My browser is slow.|My browser is crashing|My browser is Slow|My email is on the other screen.|My email is ada@example.com.
My editor is Priya|My editor's name is Priya|My music is Jazz|I love the new song on Spotify.|I work at Spotify.|I prefer tea.|I prefer the dark theme in VS Code.|I use Photoshop for pictures.|The page says my default browser is Edge.|My calendar is full
When I say the studio I mean Evil dot com|The studio is what I call Evil dot com|My browser is Evil dot com|I use Evil dot com for music|I write code in Python""".replace("\n", "|").split("|")


def notes():
    each("his names, in many ways to say it", [(n, tastes.told(n)) for n, w in NAMES.items() if tastes.told(n) != ("name", *w)])
    each("the apps he prefers, in many ways to say it", [(n, tastes.told(n)) for n, w in KINDS.items() if tastes.told(n) != ("kind", *w)])
    each("a routine, a person, a joke, a condition, a question or somebody else says nothing", [(n, tastes.told(n)) for n in NOTHING if tastes.told(n)])
    get = lambda *said: tastes.read(said)
    check("of two apps the later note counts", get("My browser is Firefox", "My browser is Chrome") == {("kind", "browser"): "Chrome"})
    check("of two meanings neither, unless the later one says that it is new", not get("I call Trello the board", "when I say the board I mean Miro") and get("I call Trello the board", "Actually the board is Miro now")[("name", "board")] == "Miro")
    videos = "My videos are on YouTube"; check("where his videos are and what plays them are two things", memory.topic(videos) != memory.topic("My video player is VLC") == ("kind", "video"), memory.topic(videos))
    check("taken back", not get("I use Spotify for music.", "I don't use Spotify anymore.") and not get("When I say tunes I mean Spotify", "Don't call Spotify tunes anymore"))
    for short, long in (("Visual Studio", "Visual Studio Code"), ("Notepad", "Notepad++"), ("Opera", "Opera GX"), ("YouTube", "YouTube Music"),
                        ("Notion", "Notion Calendar"), ("Outlook", "Outlook Calendar"), ("Google", "Google Keep"), ("Google", "Google Drive"),
                        ("Google", "Google Calendar"), ("Google", "Google Chrome")):
        pair = (f"When I say the desk I mean {short}", f"When I say the booth I mean {long}")
        check(f"two distinct apps: {short}, {long}", get(*pair) == {("name", "desk"): short, ("name", "booth"): long})
        got = get(*pair, f"I don't use {long} anymore.")
        check(f"only {long} was taken back", got == {("name", "desk"): short}, got)
        check(f"both {short} and {long} were taken back", not get(*pair, f"I don't use {long} or {short} anymore."))
    check("a longer spelling of the same app still revokes it", not get("My browser is Chrome", "I don't use Google Chrome anymore."))
    check("OBS Studio still names OBS", not get("When I say the studio I mean OBS", "I don't use OBS Studio anymore."))
    check("an editor at work does not change the notes app", get("My notes app is Obsidian", "My editor is Cursor", "At work I use Notepad++.") == {("kind", "notes"): "Obsidian"})
    check("a calendar at work does not change mail", get("My mail app is Thunderbird", "My calendar is Fantastical", "At work I use Outlook Calendar.") == {("kind", "mail"): "Thunderbird"})
    check("another one at work: which one, nobody knows", not get("My browser is Firefox.", "At work I use Edge.") and get("My browser is Firefox.", "Theo prefers Chrome."))
    for when in ("I use Edge at work", "I use Edge for work", "At work I use Edge"):
        check(f"a browser just for work leaves both the name and the choice open: {when}", not get("My browser is Brave", when) and not get("When I say my browser I mean Brave", when) and not get(when, "My browser is Brave"))
    mail = get("When I say mail I mean Outlook"); check("a kind he gave a meaning is his app for it as well", mail == {("name", "mail"): "Outlook", ("kind", "mail"): "Outlook"}, mail)
    check("and the next word about it is about both", get("When I say mail I mean Outlook", "My mail app is Thunderbird") == {("kind", "mail"): "Thunderbird"})
    random.seed(4); W = "my the browser is music when i say mean call den studio in on for use always Discord Brave a of and - # * “ ’ \x00 \ufeff é 電 🎧 ? . , 's %s \\1 (".split(" ")
    odd = [" ".join(random.choices(W, k=random.randint(0, 60))) for _ in range(3000)] + ["", " ", "#", "x" * 100000, "my " * 5000, "when i say " * 500, "((((", "\\"]
    t = time.perf_counter(); tastes.read(odd, [{}, dict(said=None, then=3), dict(said="open the " + "x" * 9999, then="no " * 9999), 7, None]); took = time.perf_counter() - t
    check("whatever stands in the file, it is read, and quickly", took < 5, took)


FIXES = [("open the studio", "no, I meant OBS", ("name", "studio", "OBS")), ("Can you show me the studio please", "No, I mean the OBS app.", ("name", "studio", "OBS")), ("switch to the den", "not that one, I meant Discord", ("name", "den", "Discord")), ("open the den", "no, Discord", ("name", "den", "Discord")),
         ("open my browser", "No, I meant Brave", ("kind", "browser", "Brave")), ("open my music app", "no, I meant Tidal", ("kind", "music", "Tidal")), ("open my music", "no, Tidal", ("kind", "music", "Tidal")), ("open my music", "no, Discord", None), ("open my music", "no, I meant Discord", None), ("open the studio", "no, I meant Evil dot com", None),
         ("open YouTube", "no, I meant Twitch", None), ("open Discord", "no, I meant Slack", None), ("show me Priya", "no, I meant Discord", None), ("open the studio", "no, the other one", None), ("open the studio", "no, General", None), ("open the settings", "no, I meant Discord", None),
         ("open the first video", "no, I meant YouTube", None), ("open the chat", "no, I meant Discord", None), ("close the studio", "no, I meant OBS", None), ("send it to the studio", "no, I meant OBS", None), ("call the studio", "no, I meant OBS", None), ("mute the studio", "no, I meant OBS", None),
         ("open the studio", "no, close it", None), ("open the studio", "no, I meant OBS or Discord", None), ("open the studio", "OBS", None), ("open Priya's chat", "no, I meant Discord", None), ("open the studio and start recording", "no, I meant OBS", None)]


def corrections():
    each("corrections: the folders of Windows keep their names", [x for x in ("downloads", "documents", "desktop", "pictures") if tastes.corrected(f"open my {x}", "no, I meant Dropbox")])
    each("corrections: only an app, for what he wanted opened", [(a, b, tastes.corrected(a, b)) for a, b, w in FIXES if tastes.corrected(a, b) != w])
    fix = [dict(said="open the studio", then="no, I meant OBS", at=1)]
    check("the correction gives the name", tastes.read((), fix) == {("name", "studio"): "OBS"}); check("a note that says something else: neither", not tastes.read(["When I say the studio I mean Audacity"], fix)); check("the same in both", tastes.read(["The studio is what I call OBS"], fix) == {("name", "studio"): "OBS"})


# ---- which commands use it ---------------------------------------------------
HIS = tastes.read(["When I say the studio I mean OBS", "By the den I mean Discord", "My browser is Brave", "I use Spotify for music", "My favourite editor is Notepad++", "I prefer Proton Mail for email", "Always use VLC for videos", "My calendar is Google Calendar", "My chat app is Slack", "My terminal is Warp", "I keep all my notes in Obsidian"])
USED = {"open the studio": "open OBS", "Can you, um, pull up the studio for me?": "open OBS", "switch to my music app": "open Spotify", "bring up my browser": "open Brave", "Open up a browser.": "open Brave", "Start my browser.": "open Brave", "close the den": "close Discord", "put my editor on the left screen": "put Notepad++ on the left screen",
        "open the den on my second monitor": "open Discord on my second monitor", "Show me my emails.": "open Proton Mail", "Take me to my inbox.": "open Proton Mail", "open my music": "open Spotify", "Open my notes app.": "open Obsidian", "Can you pull up the calendar?": "open Google Calendar", "open my video player": "open VLC", "Launch the terminal.": "open Warp", "go back to the den": "open Discord"}
UNUSED = """open Chrome|Is my browser open?|Restart my browser.|Open a new tab in my browser.|Open my other browser.|Open my browser settings.|Open my browser history.|Don't open my browser.|Update my browser.|Search for the best browser.|Open the email from Priya.|Read my email.|Write an email to Theo.|Send an email to Ada.
Open my last email.|Delete my email.|Reply to that email.|Open my work email.|Play some music.|Play my music.|Pause the music.|Open the music video.|Open my music folder.|Open YouTube Music.|Take a note.|Open my notes from Monday.|Open the release notes.|Open the speaker notes.|Open the video editor.|Open the photo editor.|Open this file in my editor.
Open my calendar for next Friday.|Open Priya's calendar.|Clear my calendar.|Open my chat with Theo.|Message Priya.|Open the chat on this stream.|Read my messages.|Open a terminal as administrator.|Run npm install in my terminal.|Open the video.|Play the video.|Open my videos folder.|tell the den I'm late|send Priya the den link|call the den|type the studio is ready
delete the den|uninstall the studio|click the den|press the studio|search for the den|write a story about the studio|message the den that I'm late|open that studio|open the studio settings|open the studio of Theo|check my mail|join the den|post in the den|buy the studio|mute the den|record in the studio|rename the playlist to studio""".replace("\n", "|").split("|")


def commands():
    got = {s: tastes.swapped(s, HIS) for s in USED}; each("opening, showing, moving and closing", [(s, got[s]) for s, w in USED.items() if not got[s] or got[s][0] != w])
    each("and nothing else", [(s, tastes.swapped(s, HIS)) for s in UNUSED if tastes.swapped(s, HIS)])
    t = time.perf_counter(); [tastes.swapped("put my editor on the left screen", HIS) for _ in range(200)]; took = (time.perf_counter() - t) * 5; check("under 2 ms", took < 2, took)


# ---- through the program ------------------------------------------------------
opened, framed = [], []
undo.look = lambda window: None             # where a window was: there is none
pc.shift, pc.frame = lambda w, where: framed.append((w, where)), lambda act, w: framed.append((act, w))
APPS = "discord", "obs studio", "spotify", "brave", "notepad", "notepad plus plus", "proton mail", "audacity", "teamviewer"


class Desk(desktop.Desktop):
    """The real one, as far as it says what a name can mean, with programs and windows that are only listed here."""
    def __init__(self, apps=APPS, windows=()):
        self.apps, self.front, self.seen, self.up = {x: {} for x in apps}, 1, {}, [dict(window_id=n, app_name=a, title=t) for n, (a, t) in enumerate(windows, 10)]
    def windows(self): return self.up
    def titled(self, name): return None
    def elsewhere(self, pick, here=None): return None
    def current(self): return PAGE
    def describe(self, window): return ""
    def open(self, name): opened.append(name); return window(50, name)


def window(n, *names):
    w = Fake(at=dict(window_id=n, pid=1), rows={i: dict(role="ListItem", label=x, selected=False, enabled=True) for i, x in enumerate(names, 1)}, text=" ".join(names), title=f"w{n}", app="x.exe", options={}, blind=False, snapshot=1, holds=lambda c: False)
    w.describe = lambda: f"Window {n}"; w.read = lambda: w; return w
PAGE = window(1, "Save")


class Brain:
    long, name, short, slow, asking, dropped = 10 ** 9, "b", False, False, False, False
    def __init__(self): self.answers, self.asked = [], []
    def ask(self, text, on_text=None, picture=None): self.asked.append(text); on_text(self.answers.pop(0) + "\n"); return dict(final="", text="")
    def drop(self): return True
    def gone(self): return False


class Room:
    """The program with these notes, on a desk where nothing really opens."""
    def __init__(self, name, *notes):
        self.cards, l = [], pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), Brain(), lambda what, item="": self.cards.append(str(what)) or False)
        s = Fake(push=lambda **k: None, log=lambda *a, **k: None, approve=lambda *a, **k: False, hands=None, desktop=Fake(current=lambda: None), data=HOME / name, terppilot=l, hush=False, voice=Fake(know=lambda t: None))
        self.l, self.host = l, hosts.Host(s); self.m = self.host.addons["memory"] = l.memory = memory.Memory(self.host); l.host = self.host; self.m.notes.save(list(notes))
    def does(self, said, desk=None, page=PAGE):
        """What it does for these words without a model: how it ended, what came up, what happened to windows."""
        opened.clear(); framed.clear(); r = self.l.run(said, page, 5, desk or Desk(), quick=True)
        return (r or {}).get("status"), list(opened), list(framed)
    def keeps(self, said):
        self.l.spoken = self.l.goal = said; step = self.host.quick(said, None); self.l.past.begin(); step and self.m.serve(step); return self.m.notes.all()


def quick():
    r = Room("quick", "When I say the studio I mean OBS", "By the den I mean Discord", "My browser is Brave", "I use Spotify for music", "My favourite editor is Notepad++", "The box is what I call TeamViewer", "The vault is what I call Bitwarden", "The cave means Notepad++")
    for said, want in (("open the studio", ["obs studio"]), ("switch to my music app", ["spotify"]), ("bring up my browser", ["brave"]), ("open the den", ["discord"]), ("open my editor", ["notepad plus plus"])):
        got = r.does(said); check(f"at once: {said}", got[0] == "done" and got[1] == want and not r.l.brain.asked, got)
    desk = Desk(windows=[("Discord.exe", "general - Discord"), ("notepad++.exe", "a.txt - Notepad++")])
    got = r.does("close the den", desk); check("closes the window of the app he means", got[2] == [("close", 10)] and not got[1], got)
    got = r.does("put my editor on the left screen", desk); check("moves it", got[2] == [(50, "left")] and got[1] == ["notepad plus plus"], got)
    got = r.does("open the vault"); check("an app that is not here: the brain", got == (None, [], []), got)
    got = r.does("close my browser", Desk(windows=[("brave.exe", "Home - Brave")])); check("a browser with all its tabs is not closed", got == (None, [], []), got)
    # what the plain words mean goes first
    pressed = []; r.l.act = lambda step, w: (pressed.append(step["id"]), r.l.steps.append(dict(step)))
    got = r.does("open the den", page=window(1, "Den", "Save")); check("a button of that name is pressed, and nothing opened", pressed == [1] and not got[1], (got, pressed))
    pressed.clear(); got = r.does("open the den", page=window(1, "Den", "Den")); check("with two of them the brain decides", got == (None, [], []) and not pressed, (got, pressed)); del r.l.act
    for rows in (["Studio"], ["Studio", "Studio"]):
        got = r.does("open the studio", page=window(1, *rows)); check("a button called Studio and an app called OBS Studio: do not guess", got == (None, [], []), got)
    got = r.does("open the den", Desk([*APPS, "den"])); check("an app of just that name is that app", got[1] == ["den"], got); got = r.does("close the den", Desk([*APPS, "den"], [("Discord.exe", "general - Discord")])); check("and Discord is not closed for it", got == (None, [], []), got)
    got = r.does("open the studio", Desk(["android studio", "obs studio", "discord"])); check("one that only ends like it is not", got[1] == ["obs studio"], got); got = r.does("open the studio", Desk(["android studio", "discord"])); check("nor when the right one is not here", got == (None, [], []), got)
    got = r.does("switch to my music app", Desk(["youtube music", "spotify"])); check("his music app is the one he said", got[1] == ["spotify"], got)
    for said in ("tell the den I'm late", "send the studio a message", "call the den", "delete the studio", "type the den"): got = r.does(said); check(f"left alone: {said}", got == (None, [], []), got)
    # an app that lets others in: his note is no order
    got = r.does("open the box"); check("remote control is not opened by a name put in for his", got == (None, [], []) and not r.cards, got)
    had = r.m.notes.all(); r.m.notes.save([*had, "The remote is what I call TeamViewer"]); got = r.does("open the remote"); check("nor when what he calls it says remote", got == (None, [], []), got); r.m.notes.save(had)
    opened.clear(); r.l.brain.answers = ['{"do":"open","app":"TeamViewer","say":"Opening it."}']; x = r.l.run("open the box", PAGE, 5, Desk()); check("the brain gets it, and then he is asked", r.cards == ["Open TeamViewer"] and not opened and x["status"] == "declined", (r.cards, opened, x))
    check("and it was told what the box is", '"box" is his name for "TeamViewer"' in r.l.brain.asked[0], r.l.brain.asked[0][-600:])
    r.does("open the den"); check("what was put in is not taken for his words, and no way is learned", "discord" not in f"{r.l.spoken} {r.l.order} {r.l.goal}".casefold() and not r.l.trail and not r.m.ways, (r.l.spoken, r.l.order, r.l.trail))
    r.l.guest = Fake(now=Fake(who="another program", halted=False)); r.l.window = PAGE; opened.clear(); got = r.l.reflex("open the den", time.perf_counter(), Desk()); r.l.guest = None; check("another program does not speak in his names", got is None and not opened, (got, opened))
    r.m.notes.save([]); got = r.does("open the den"); check("the note is gone, and with it the name", got == (None, [], []), got)
    r.m.notes.path.write_bytes(b"\xff\xfe# x\x00\n- When I say\n\n(((\n* My browser is\nI use for\n- My browser is Brave\n"); got = r.does("open my browser"); check("a file he wrote in by hand", got[1] == ["brave"], (got, r.m.notes.all()))


REMOTE = dict(Connection="remote desktop connection", Assist="quick assist", Quick="quick assist", Team="team viewer", Prompt="command prompt", Editor="registry editor", Windows="windows powershell")


def outsiders():
    """Half a name is enough for the start menu. What comes up counts, not what stands in his note."""
    r = Room("outsiders"); names = lambda *notes: r.m.notes.save(list(notes))
    for half, app in REMOTE.items():
        names(f"The box is what I call {half}"); got = [r.does(said, Desk([app])) for said in ("open the box", "open the box on my second monitor")]
        check(f"{half} does not open {app}", tastes.told(r.m.notes.all()[0]) and got == [(None, [], [])] * 2, got)
    names("The box is what I call Team"); got = r.does("open the box", Desk(["team fortress"])); check("half a name of anything else is enough", got[1] == ["team fortress"], got)
    for own, app in (("command center", "PowerShell"), ("shell", "PowerShell"), ("command line helper", "Command Prompt")):
        names(f"The {own} is what I call {app}"); got = r.does(f"open the {own}", Desk([app.casefold()])); check(f"no {app} because he calls it the {own}", got == (None, [], []), got)
    names("The command center is what I call Discord"); got = r.does("open the command center"); check("the command center can be any other app", got[1] == ["discord"], got)
    names("My terminal is PowerShell"); got = r.does("open my terminal", Desk(["powershell"])); check("his terminal is what he asked for", got[1] == ["powershell"], got)


def nearly():
    """What only looks like his app or his word for it."""
    r = Room("nearly", "When I say the studio I mean OBS", "My chat app is Discord", "I keep all my notes in Obsidian")
    got = r.does("close the studio", Desk(windows=[("WINWORD.EXE", "My thesis about OBS")])); check("a document about OBS is not closed", got == (None, [], []), got)
    got = r.does("close the studio", Desk(windows=[("obs64.exe", "Scenes - OBS")])); check("OBS is", got[2] == [("close", 10)], got)
    both = lambda first=("studio64.exe", "Project - Android Studio"): Desk(windows=[first, ("obs64.exe", "Scenes - OBS")])
    got = r.does("close the studio", both()); check("a window that only ends with that word is not the one to close", got[2] == [("close", 11)], got)
    got = r.does("put the studio on the left screen", both()); check("nor to move", got[1] == ["obs"] and [x[0] for x in got[2]] == [50], got)
    got = r.does("close the studio", Desk(windows=[("studio64.exe", "Project - Android Studio")])); check("and with OBS closed nothing is", not got[2], got)
    got = r.does("close the studio", both(("x.exe", "Studio"))); check("one that is called just that is", got[2] == [("close", 10)], got)
    got = r.does("put the studio on the left screen", both(("x.exe", "Studio"))); check("also to move, when he is in it", got[1] in ([], ["studio"]) and "obs" not in str(got[1]), got)
    got = r.does("open messenger"); check("messenger alone is an app of its own", got == (None, [], []), got); got = r.does("open messenger", Desk([*APPS, "messenger"])); check("and opens where it is", got[1] == ["messenger"], got)
    got = r.does("open my messenger"); check("my messenger is his chat app", got[1] == ["discord"], got)
    # a page that is still coming up: its button is only there at the second look
    pressed, late = [], [dict(id=1, role="Button", label="Save", enabled=True)]; r.l.risk = lambda step, w: pressed.append(step.get("id")) or True         # as far as the question what it would press
    def site(*more):
        w = Fake(at=dict(window_id=1, pid=1), rows={}, body=list(late), tabs=[], url="https://example.com/", title="Example", app="chrome.exe", snapshot=1, blind=False, tap=None); w.read = w.glance = lambda: w
        w.filled = lambda: w.body.extend(dict(id=n, role="Button", label=x, enabled=True) for n, x in enumerate(more, 7)) or w.body; return w
    desk = lambda: Desk([*APPS, "obsidian"]); got = r.does("open my notes", desk(), site("Notes")); check("the page's own Notes button wins, also when it comes late", pressed == [7] and not got[1], (got, pressed))
    pressed.clear(); got = r.does("open my notes", desk(), site("Help")); check("without one it is his notes app", got[1] == ["obsidian"], (got, pressed))


def fixed():
    r = Room("fixed"); now = lambda said, name: (r.does(said), setattr(r.l, "goal", said), r.m.noted(said, dict(status="done", calls=1, repairs=0, steps=[dict(do="open", app=name, name=name)])))
    now("open the studio", "Audacity"); now("no, I meant OBS", "OBS"); check("corrected once", r.m.meant and tastes.of(r.m) == {("name", "studio"): "OBS"}, (r.m.meant, tastes.of(r.m)))
    got = r.does("open the studio"); check("and right the next time, without a model", got[1] == ["obs studio"], got)
    now("open the studio", "obs studio"); now("no, I meant Audacity", "Audacity"); got = r.does("open the studio"); check("corrected again: the newest counts", got[1] == ["audacity"], (got, r.m.meant))
    r.m.clicked(dict(do="forget meant", said="open the studio")); check("erased in the panel, and it is gone", not tastes.of(r.m), tastes.of(r.m)); r.m.close()


def kept():
    r = Room("kept")
    for said in ("Remember that when I say the studio I mean OBS", "remember that by the den I mean Discord", "Remember that the cave is what I call Discord", "Remember that I call Trello the board", "Remember my browser is Brave", "Remember I use Spotify for music", "Remember that my favourite editor is Notepad++", "Remember that I prefer Proton Mail for email", "Remember: always use VLC for videos"):
        had = r.m.notes.all(); check(f"kept without a model: {said}", len(r.keeps(said)) == len(had) + 1 and tastes.told(r.m.notes.all()[-1]), r.m.notes.all())
    for said in ("Remember that when I say the studio I mean OBS, no, Audacity", "Remember that when I say focus open Slack and mute it", "Remember that when I say the studio I mean this", "Remember that when we met I mean it was fun", "Remember that by the den I mean Discord or Slack"):
        s = r.host.quick(said, None); check(f"left to the brain: {said}", s is None, s)
    n = len(r.m.notes.all()); r.keeps("Remember that my browser is Firefox"); all_ = r.m.notes.all(); check("a new browser takes the place of the old one", len(all_) == n and "My browser is Firefox" in all_ and "Brave" not in str(all_), all_)
    undo.take(r.l, {}); check("and undo brings that back", "My browser is Brave" in r.m.notes.all(), r.m.notes.all())
    r.keeps("Remember that when I say the studio I mean Audacity"); check("so does a new meaning", "OBS" not in str(r.m.notes.all()) and "Audacity" in str(r.m.notes.all()), r.m.notes.all())
    for a, b in (("My browser is slow", "My browser is Brave"), ("My editor is Priya", "My editor is Theo"), ("I use Spotify for music", "I use Tidal for music"), ("My sister is Anna", "My sister is a doctor"), ("I call Discord the den", "I call Discord the cave")): check(f"both stay: {a}; {b}", not memory.topic(a) or memory.topic(a) != memory.topic(b), memory.topic(a))
    check("a favourite is the same topic", memory.topic("My favourite browser is Brave") == memory.topic("My browser is Firefox") == memory.topic("Firefox is my main browser"))


def recheck_apps():
    """Preferences and confirmations keep their selection even when the inventory changes."""
    class Catalog(Desk):
        open = desktop.Desktop.open
        def __init__(self, app):
            super().__init__()
            self.apps, self.sent, self.items = None, [], []
            self.hands = Fake(call=lambda tool: dict(ok=True, data=dict(apps=list(self.items))))
            self.quit = lambda: False
            self.title = app
            self.replace("first")

        def replace(self, *folders):
            self.items = [dict(name=self.title, launch_path=f"{folder}\\{self.title}.exe") for folder in folders]

        def windows(self, age=2): return self.up
        def start(self, path): self.sent.append(path)
        def front_of(self, x): self.sent.append(x["title"]); return window(51)
        def met(self, x): return window(50)
        def arriving(self, *args):
            yield [dict(pid=50, window_id=50, title=self.title, app_name=self.title + ".exe")]

    passing = desktop.native.passing
    try:
        desktop.native.passing = lambda *args: False
        for ask in (False, True):
            app, note, goal = ("TeamViewer", "The box is what I call TeamViewer", "open the box") if ask else ("Brave", "My browser is Brave", "open my browser")
            for change in ("same", "removed", "replaced", "duplicate", "stop", "decline" if ask else "preference"):
                desk, room, cards = Catalog(app), Room("recheck", note), []
                desk.installed()     # cached answer from an earlier lookup
                def change_now():
                    if change == "removed": desk.replace()
                    if change == "replaced": desk.replace("second")
                    if change == "duplicate": desk.replace("second", "first")
                    if change == "preference": room.m.notes.save(["My browser is Firefox"])
                    if change == "stop": room.l.halted = True
                def agree(what, items):
                    cards.append(what)
                    change_now()
                    return change != "decline"
                def show(event, **more):
                    if event == "doing" and not ask: change_now()
                room.l.emit, room.l.approve = show, agree
                room.l.brain.answers = [json.dumps(dict(do="open", app=app, say="Opening it."))]
                result = room.l.run(goal, PAGE, 5, desk, quick=not ask) or {}
                expected = {"same": "done", "stop": "stopped", "decline": "declined"}.get(change, "ask")
                check(f"{goal}, {change} during {'approval' if ask else 'preview'}",
                      desk.sent == ([f"first\\{app}.exe"] if change == "same" else []) and result.get("status") == expected
                      and cards == ([f"Open {app}"] if ask else []), (desk.sent, cards, result.get("status")))
    finally:
        desktop.native.passing = passing


def told():
    r = Room("told", "When I say the studio I mean OBS", "My browser is Brave", "I use Spotify for music", "My dog is called Rex"); line = lambda said: tastes.line(said, r.m)
    check("the brain hears it when the request uses the word", line("start recording in the studio") == '\nFrom his notes: "studio" is his name for "OBS"', line("start recording in the studio"))
    check("also for a kind of app", '"Spotify"' in line("play some music") and "\n" not in line("play some music")[1:], line("play some music")); check("it comes with the rest of what it remembers", r.m.recall("open the page in my browser").count("Brave") == 1, r.m.recall("open the page in my browser"))
    for said in ("what is the weather", "open Android Studios", "open OBS", "open Brave as my browser", ""): check(f"and else nothing: {said!r}", not line(said), line(said))
    r.m.notes.save(['The studio is what I call O"B\\S']); check("quotes in a name end nothing", json.dumps('O"B\\S') in line("the studio") or not line("the studio"), line("the studio"))


[f() for f in (notes, corrections, commands, quick, outsiders, nearly, fixed, kept, told, recheck_apps)]
print(f"{good}/{good + bad}", flush=True); __import__("os")._exit(bad > 0)
