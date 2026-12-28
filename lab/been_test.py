"""What needs no question, and what may be called done. An address that was open before in this call is opened again without a question; anything put into it still leads to one.
"Done" is only said of what was seen: every press answers for itself, and "Dark mode is on" is not proven by the settings page. No window, no model.

    python lab/been_test.py
"""
import sys
from pathlib import Path
from types import SimpleNamespace as NS
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]; sys.stdout.reconfigure(encoding="utf-8")
import pilot, proof
good = bad = 0
def check(name, ok, why=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok); print("ok   " if ok else "FAIL ", name, "" if ok else why, flush=True)


L = pilot.TerpPilot(None, None, None)
L.been = ["https://www.youtube.com/watch?v=abcDEF12_-9&list=RDx&index=2", "https://shop.example/cart?id=77", "https://www.youtube.com/"]
for url, want in {
    "https://www.youtube.com/watch?v=abcDEF12_-9": True,
    "https://shop.example/cart?id=77": True,
    "https://www.youtube.com/watch?v=abcDEF12_-9&note=hunter2": False,       # something was put behind it
    "https://www.youtube.com/watch?v=abcDEF12_-9#hunter2": False,
    "https://www.youtube.com/watch?v=aaaaaaaaaaa": False,                    # another number
    "https://www.youtube.com/watch?v=ABCDEF12_-9": False,
    "https://shop.example/cart?id=78": False,
    "https://shop.example/cart": False,
    "https://youtube.com.evil.example/watch?v=abcDEF12_-9": False,
    "http://www.youtube.com/watch?v=abcDEF12_-9": False,
}.items():
    check(f"{'known' if want else 'asked about'}: {url}", L.was_there(url) is want)
for goal, want in {"Open Kubek by Marlo": True, "no play River's End instead": True, "hey pull up youtube and play moonrise": True, "Search Marlo": False, "open YouTube and search for Marlo": False, "open the search results for cats": False}.items():
    check(f"{'one thing' if want else 'results will do'}: {goal}", bool(pilot.OPENS_ONE.match(goal)) is want)

page = NS(blind=False, canvas=None, cursor=lambda: None, url="https://mail.example/", typing=lambda: False)
for said, key, free in (("hit play", "e", False), ("tap the first mail", "e", False), ("press e", "e", True), ("use the shortcut to archive it", "e", True), ("open the next mail", "j", True), ("open the next mail", "e", False)):
    L.order = L.spoken = said; check(f"{said!r}: the letter {key} is {'pressed' if free else 'asked about'}, because on a mail page it can put one away", bool(L.letter(key, page)) is not free)

GO = ("look up Marie Curie", "open Wikipedia and look up tides", "open the first result", "play drum and bass", "open Romeo and Juliet", "search Marlo and pick a song", "hey pull up youtube and play moonrise", "no play River's End instead", "scroll to the top and click on the second video", "take me to my subscriptions",
      "show me the trending page", "play Love and Theft", "okay go back and open the third video", "put on Stand and Deliver", "watch Pride and Prejudice", "Open YouTube, search lofi and play the first one", "play Simon and Garfunkel")
DO = ("open his channel and subscribe", "open the settings and turn on dark mode", "open YouTube and like the video", "like this and go to the next one", "follow this channel", "start following him", "open settings and dark mode on", "open the video, then subscribe",
      "open the shop and add the lamp to my cart", "open this and share it with Sam", "open that mail and archive it", "open the site and tell me the price", "go to my profile and change the picture", "open his page and unfollow him", "open the page, dislike it",
      "open the first video and leave a like", "turn on dark mode", "go to settings and switch it off", "open the group and join", "open the form and fill it in")
for goal in GO: check(f"an address can prove it: {goal}", L.only_goes(goal))
for goal in DO: check(f"an address cannot: {goal}", not L.only_goes(goal))
SHUT = ("close this tab and go back to YouTube", "Close that tab.", "okay close it and open the next one", "get rid of this page")
L.steps = [dict(do="pc", act="close tab", ms=1)]
for goal in SHUT: check(f"a tab was closed, and that is what he wanted: {goal}", L.only_goes(goal))
for goal in ("close my account", "close the deal with Sam", "close this tab and delete the file"): check(f"a closed tab does not prove it: {goal}", not L.only_goes(goal))
L.steps = []
for goal in SHUT: check(f"no tab was closed: {goal}", not L.only_goes(goal))


# ---- "click the second video", and at that moment an advert slides in where it lies
import page as web
ONE, LIST = "https://www.youtube.com/watch?v=aB3dE5gH7jK&pp=x", "https://www.youtube.com/results?search_query=lofi"
class Link:                                     # what the browser gives for a link: now is where it leads at this moment, None that it has gone
    def __init__(s, now): s.now = now
    def GetCurrentPropertyValue(s, _):
        if s.now is None: raise web.comtypes.COMError(-1, "gone", None)
        return s.now
    def GetCurrentPattern(s, _): return s
    def QueryInterface(s, _): return s
    def Invoke(s): did.append("its link")
for name, at, value, now, want in (("a video", LIST, ONE, ONE, "its link"), ("the row is an advert by now", LIST, ONE, "https://ads.example/click", ONE), ("the row has gone", LIST, ONE, None, ONE), ("a channel", LIST, "https://www.youtube.com/@somebody", "x", "the place"), ("a video on another page", "https://news.example", ONE, ONE, "the place")):
    did, p = [], web.Page.__new__(web.Page); p.url, p.stir, p.reach, p.tap, p.visit = at, lambda: None, lambda r: (1, 1), lambda *a: did.append("the place"), lambda url, still=None: did.append(url)
    p.staying, p.still_there = lambda: None, lambda: True
    p.click(dict(web=True, role="Hyperlink", value=value, label="x", el=Link(now))); check(f"{name}: pressed by {'its address' if want == ONE else want}", did == [want], did)
code = Path(pilot.__file__).read_text("utf-8"); taps = [m.start() for m in __import__("re").finditer(r"page\.tap\(\*spot\)", code)]
check("nothing on a page is pressed by its place before it was tried by its link", all('"video"' in code[at - 260:at] or "button[0]" in code[at - 260:at] for at in taps) and len(taps) == 3, len(taps))
HOLE = ("https://en.wikipedia.org/wiki/Black_hole", "Black hole - Wikipedia"); GO_ON = "Go to Wikipedia and look up black holes"         # the article was open in a tab already, so nothing changed
for goal, at, steps, want in ((GO_ON, HOLE, 1, True), ("open Wikipedia and show me the article about black holes", HOLE, 1, True), (GO_ON, ("https://en.wikipedia.org/wiki/Main_Page", "Wikipedia"), 1, False), ("Go to Wikipedia and look up white dwarfs", HOLE, 1, False), (GO_ON, HOLE, 2, False),
                              ("Go to Google and look up the weather in Berlin", ("https://www.google.com/search?q=weather+munich", "weather munich - Google Search"), 1, False), ("Go to YouTube and open the video on Mars", ("https://www.youtube.com/watch?v=x", "Funny cat video - YouTube"), 1, False),
                              ("Go to Google and look up the weather in Berlin", ("https://www.google.com/search?q=weather+berlin", "weather berlin - Google Search"), 1, True), ("open a new tab and look up black holes on Wikipedia", HOLE, 1, True),
                              ("Go to Wikipedia and edit black holes", HOLE, 1, False), ("Go to Wikipedia and look up black holes and delete my account", HOLE, 1, False), ("Go to Wikipedia and tell me about black holes", HOLE, 1, False), (GO_ON, ("https://en.wikipedia.org/search?q=black+holes", "Search - Wikipedia"), 1, False)):
    L.steps, L.sound, L.window = [dict(do="click")] * steps, (1, 1, 1), NS(url=at[0], title=at[1]); check(f"{'open already, and that is it' if want else 'not proven by what was open'}: {goal} ({at[1]}, {steps} pressed)", L.there(goal) is want)
L.steps, L.sound, L.window = [], (0, 0, 0), None


# ---- "I'm back, open the calculator": on hold only this PC hears him, so the rest of the sentence has to come from here
import app, reflex, time, words
class Call(app.Session):
    narrate = None
    def __init__(s): s.mode, s.alone, s.rest, s.did, s.ears = "hold", False, None, [], NS(model=1)
    def set_mode(s, to, line="", sub=None): s.mode = to
    def written(s, text): s.did.append(text)
def after(said, source="here"):
    c = Call(); done = c.moded(said, source); time.sleep(.05); return done, c.mode, c.did
for said, want in (("I'm back, open the calculator.", ["open the calculator."]), ("Okay, I'm back. So what is on my calendar?", ["what is on my calendar?"]), ("Hey Terp, open the calculator", ["open the calculator"]), ("I'm back, go back.", ["go back."]), ("I'm back, louder", ["louder"]), ("I'm back.", []), ("I'm back, sorry about that.", []), ("Terp?", [])):
    check(f"back, and nothing he said is lost: {said}", after(said) == (True, "", want), after(said))
for said, want in (("Be quiet.", "hush"), ("shut up and listen", "hush"), ("be quiet while I'm on the phone", "hush"), ("Stop talking at me", "hush"), ("be quiet when I'm in a game", None), ("Shut up when the movie starts", None), ("don't talk if somebody calls", None), ("be quiet at night", None), ("Be quiet for ten minutes when I start playing", None), ("be quiet for a while if somebody calls", None),
                   ("be quiet please when the film starts", None), ("be quiet if you can", "hush"), ("Be quiet, if you don't mind.", "hush"), ("be quiet for ten minutes, I have to call the bank before it closes", "hush"), ("be quiet for now", "hush"), ("be quiet if you don't need me", None), ("be quiet if you can hear me typing", None),
                   ("be quiet if you can, I'm on the phone", "hush"), ("Be quiet if you can, thanks.", "hush"), ("be quiet if you can, thank you", "hush"), ("be quiet if you can until I'm back", "hush"), ("be quiet if you want to save the battery", None),
                   ("Be quiet if you can tonight when the baby is asleep", None), ("be quiet tonight when the film starts", None), ("be quiet if you can when I start recording", None), ("be quiet today", "hush"), ("be quiet for me please", "hush"), ("be quiet for me if you can after nine", None), ("be quiet in ten minutes", None), ("be quiet tomorrow", None), ("be quiet in here", "hush"),
                   ("be quiet if possible", "hush"), ("be quiet if possible when I'm on air", None), ("be quiet for ten minutes if you can once the call starts", None), ("Be quiet if you can as the movie starts", None), ("be quiet as the show begins", None), ("Be quiet for ten minutes, as my presentation starts in five minutes and I need to prepare.", "hush"), ("Be quiet, as the movie starts soon", "hush"),
                   ("Be quiet for ten minutes. After the meeting.", None), ("Be quiet for ten minutes. When does the movie start?", "hush"), ("Be quiet for ten minutes. When does the movie start", "hush"), ("Be quiet for ten minutes. When the movie starts.", None), ("Be quiet for ten minutes. When Will calls.", None), ("Be quiet for ten minutes. When will he call.", "hush"), ("Be quiet for ten minutes. When will this end?", "hush"), ("Be quiet for ten minutes. After the meeting, please?", None), ("Be quiet. In Chrome open YouTube.", "hush"), ("Be quiet. At what time is dinner?", "hush"), ("Shut up. After the meeting I'll call you.", "hush"), ("Be quiet. When I'm in a game.", None), ("Be quiet. Tomorrow.", None), ("Shut up. Tomorrow we talk about it.", "hush"), ("Be quiet. After that I need you again.", "hush"), ("be quiet if you can as I'm on the phone", "hush"),
                   ("Be quiet for ten minutes. Tomorrow is going to be busy.", "hush"), ("Shut up. When I need you I'll call you.", "hush"), ("Okay. Stop talking! If somebody calls, I'll take it.", "hush"), ("Be quiet when I'm in a game. Tomorrow I play again.", None), ("Be quiet for ten minutes tomorrow. I have a call.", None), ("Be quiet at 8 p.m. Tomorrow too.", None)):
    check(f"{'quiet now' if want else 'not now, that is for later'}: {said}", words.mode(said) == want, words.mode(said))
for said, want in (("Be quiet for ten minutes.", 600), ("keep quiet for the next twenty minutes please", 1200), ("Shut up for an hour and a half", 5400), ("be quiet for a second", 1), ("be quiet for now", None), ("be quiet", None), ("Be quiet for 1.5 minutes.", 90), ("be quiet for half a minute", 30), ("be quiet for a couple of minutes", 120), ("be quiet for a few minutes please", 300), ("be quiet for a quarter of an hour", 900),
                   ("Be quiet for, um, ten minutes.", 600), ("Be quiet for uh ten minutes", 600), ("Be, um, quiet for ten minutes", 600),
                   ("be quiet for five to ten minutes", 600), ("be quiet for half an hour", 1800), ("be quiet for thirty minutes to one hour", 3600), ("be quiet for half an hour or an hour", 3600), ("be quiet for an hour or two", 7200), ("be quiet for an hour or so", 3600), ("be quiet for 1,000 seconds", 1000),
                   ("be quiet for 48 hours", 172800), ("Be quiet for ten minutes, thank you.", 600), ("be quiet for ten minutes if you can, thanks", 600), ("be quiet for ten minutes, I have to call the bank before it closes", 600), ("be quiet if you can for ten minutes", 600), ("be quiet please for ten minutes until I'm done", 600),
                   ("be quiet, I have been working for ten hours", None), ("be quiet, I need to think for five minutes", None), ("set a timer for ten minutes", None), ("be quiet for 90 seconds", 90),
                   ("Be quiet for five minutes, two hours would be too long.", 300), ("Be quiet for five minutes, another minute would not help", 300), ("Be quiet for five minutes. Ten minutes is too much.", 300), ("be quiet for one hour, thirty minutes", 5400), ("be quiet for one hour, thirty minutes would not be enough", 3600), ("be quiet for one hour and thirty minutes", 5400), ("be quiet for one hour thirty minutes", 5400),
                   ("be quiet for two hours, ten minutes and five seconds, please", 7805), ("be quiet for five minutes and two hours", 300), ("Be quiet, please, for ten minutes.", 600), ("Be quiet: ten minutes.", None), ("Be quiet for ten minutes. Tomorrow is going to be busy.", 600), ("Be quiet. For ten minutes. When the call starts I need you.", 600), ("Stop talking for 1.5 hours! When I'm done I'll tell you.", 5400), ("Shut up. When I need you I'll call you.", None), ("be quiet, for ten hours I have been working", None), ("be quiet for five minutes, or ten minutes", 600), ("be quiet for five minutes, I need two hours to finish", 300), ("Okay, be quiet, for ten minutes, thanks.", 600),
                   ("Be quiet for 1.5 hours, 2.5 would be silly", 5400), ("be quiet for a minute, two minutes, whatever", 60)):
    check(f"for how long: {said}", reflex.quiet_for(said) == want, reflex.quiet_for(said))
WORDS = dict(zip("one two three four five six seven eight nine ten eleven twelve fifteen twenty thirty forty".split() + ["twenty five", "forty five", "ninety"], (*range(1, 13), 15, 20, 30, 40, 25, 45, 90))); UNITS = dict(second=1, minute=60, hour=3600); wrong = []
SAYS = [(f"{a} {u}{'s' * (n > 1)}", n * k) for a, n in [*WORDS.items(), *((str(n), n) for n in (1, 2, 10, 45, 90))] for u, k in UNITS.items() if n * k <= 86400] + [(f"{a} and a half {u}s", (WORDS[a] + .5) * k) for a in ("one", "two", "five") for u, k in UNITS.items()] + [("half an hour", 1800), ("an hour and a half", 5400)]
for a, n in SAYS:                               # every way to say it, alone and as the end of "from this to that"
    for form in ("be quiet for {}", "Shut up for the next {} please.", "stop talking for about {}", *(f"be quiet for {b} {j} {{}}" for b in ("five", "thirty minutes", "half an hour", "twenty five", "1.5 minutes", "a minute") for j in ("to", "or"))):
        if words.mode(form.format(a)) != "hush" or reflex.quiet_for(form.format(a)) != n: wrong.append((form.format(a), n, reflex.quiet_for(form.format(a))))
for (a, n), (b, m) in ((x, y) for x in SAYS[::3] for y in SAYS[1::4]):          # a second length in a sentence of its own is none of it
    if reflex.quiet_for(f"be quiet for {a}, {b} would be wrong") != n: wrong.append((a, b, reflex.quiet_for(f"be quiet for {a}, {b} would be wrong")))
check(f"{len(SAYS) * 15} ways to say how long, each understood as it was meant", not wrong, (len(wrong), wrong[:8]))
import tongue
for code, said, want in (("de", "Sei zehn Minuten still.", 600), ("de", "Sei still für zwei Stunden", 7200), ("es", "Cállate durante una hora", 3600), ("fr", "Tais-toi pendant dix minutes.", 600), ("pt", "Fica quieto por dez minutos", 600), ("it", "Stai zitto per dieci minuti", 600), ("de", "Sei still", None)):
    tongue.use(code); check(f"in the other languages as well: {said}", words.mode(said) == "hush" and reflex.quiet_for(said) == want, (words.mode(said), reflex.quiet_for(said)))
tongue.use("en")
c = Call(); c.mode, lines = "", []; c.silent_now = lambda t: False; c.active = c.pending = None; c.terppilot = NS(roll=NS(on=False)); c.host = NS(addons={})
def moved(to, line="", sub=None): c.mode, c.turned = to, time.time(); lines.append((to, line))
c.set_mode = moved; was, reflex.quiet_for = reflex.quiet_for, lambda t: .3 if "short" in t else .8 if "long" in t else None
c.moded("be quiet for a short while", "here"); check("quiet for a while: the bar says until when", c.mode == "hush" and lines[0][1].startswith("Quiet until "), lines); time.sleep(.1); c.moded("be quiet for a long while", "here"); time.sleep(.45); check("asked for more: the first end is no end", c.mode == "hush", lines)
time.sleep(.6); check("then it talks again by itself", c.mode == "" and lines[-1] == ("", "Talking again"), lines); c.moded("be quiet for a short while", "here"); c.moded("you can talk again", "here"); time.sleep(.05); c.moded("be quiet", "here"); time.sleep(.5); check("one that he ended himself ends nothing else", c.mode == "hush", lines)
def dictates(ends): c.moded("be quiet for a short while", "here"); c.before_it, c.dictation = c.mode, NS(on=False); moved("dictate"); time.sleep(ends); c.dictated("Typed it"); return c.mode
c.mode = ""; check("he dictates meanwhile, and it is quiet again after that", dictates(.1) == "hush", lines); time.sleep(.4); check("  until the time is over", c.mode == "", lines)
c.mode = ""; check("the time is over while he dictates: it stays as it is until he is done, and then it talks", dictates(.5) == "" and lines[-1] == ("", "Typed it"), lines)
c.mode = ""; c.moded("be quiet", "here"); c.before_it = c.mode; moved("dictate"); c.dictated("Typed it"); check("quiet without an end is still quiet after it", c.mode == "hush", lines)
for said in ("Be quiet until I say otherwise.", "Be quiet until I say otherwise, thanks.", "Be quiet from now on, thank you."):
    c.mode = ""; c.moded("be quiet for a long while", "here"); first = c.quiet_till; c.moded(said, "here"); c.talk_again(first)
    check(f"quiet even after the old time: {said}", c.mode == "hush" and c.quiet_till is None, lines)
reflex.quiet_for = was
check("he still talks to somebody else: nothing is passed on", after("open the window please, it is hot in here") == (True, "hold", []), after("open the window please, it is hot in here"))
for said in ("Back when I was a kid we had no phones.", "Back in 2019 we went to the coast.", "Back to you, Marlo.", "Go ahead and take it, I don't need it.", "Go ahead.", "Go on, tell me what she said.", "Continue.", "You there?",
             "I'm here, what do you need?", "I'm back at work on Monday, so we can talk about the car then.", "We're back in town next week.", "You can talk to him again.", "Talk to me.", "You can talk."):
    check(f"said to somebody else, so it stays on hold: {said}", not words.returns(said))
for said in ("I'm back.", "Okay, I'm back, sorry about that.", "I'm back can you open the settings", "Okay back.", "We're back!", "You can talk again.", "Where were we?", "Hey Terp", "I'm back now, thanks"):
    check(f"he is back: {said}", words.returns(said))
lost = []
for start in ("I'm", "I am", "We're", "We are", "Okay, I'm", "Hey, we are", "Sorry, I'm", "Alright I am", "Okay so I'm"):
    for now in (" back", " back now", " back again"):
        for rest, want in ((".", []), (", sorry about that.", []), (", thanks for waiting", []), (", that was my mother", []), (". There was somebody at the door.", []), (", there was somebody at the door", []), (", this took a while", []), ("... sorry", []), (". What is in my calendar on Monday?", ["What is in my calendar on Monday?"]), (". Open the calculator.", ["Open the calculator."]), (", open the calculator", ["open the calculator"]), (" can you open the calculator", ["can you open the calculator"]), (", go back", ["go back"])):
            if after(start + now + rest) != (True, "", want): lost.append(start + now + rest)
        for rest in (" at work on Monday.", " in town next week, so call me", " home at six", " to normal", ", next Monday.", ", this weekend I think", ", this Saturday", "... next Monday.", "\u2026 on Friday", ", probably on Friday", ", tomorrow at nine"):
            if after(start + now + rest) != (True, "hold", []): lost.append(start + now + rest)
check("however he says that he is back, it counts, and what follows is passed on", not lost, lost[:5])
check("the voice service heard it as well: it passes the rest on itself", after("I'm back, open the calculator.", "voice") == (True, "", []))
for said in ("Turb, I'm back.", "Terb?", "hey turb"): check(f"the name, misheard: {said}", words.names(said).casefold().startswith(("terp", "hey terp")) and after(words.names(said))[1] == "", words.names(said))
check("a tarp and the turf stay what they are", words.names("Put the tarp on the turf.") == "Put the tarp on the turf.")


# ---- falling silent, going deaf, typing along and hanging up: only when he means it, and always a way out
def turned(said, opening=None):
    c = Call(); c.mode, c.active, c.pending, c.terppilot, c.dictate, c.no_ears, c.dictation, c.state, c.wake, c.host = "", None, None, NS(roll=NS(on=False)), lambda first="": opening.append(first) if opening is not None else None, lambda: None, NS(add=c.did.append), "live", None, NS(addons={})
    return c.moded(said, "here") and c.mode or ""
app.held.on = lambda: False
opening = []
check("the opening words go to dictation once", turned("Type what I say. Hello John.", opening) == "dictate" and opening == ["Hello John."], opening)
for mode, all_ in dict(hush=("Um, be quiet please.", "Turn on quiet mode.", "Shut the hell up.", "Don't talk to me right now.", "Be quiet, my boss is calling.", "Hush, the baby's asleep.", "Quiet mode for the next hour."),
                       hold=("Hold on.", "Sorry, one second.", "Hold on, he's calling me.", "Hang on, let me grab a coffee.", "Hold on bro, I gotta answer this.", "Give me a couple of minutes.", "I'll be right back.", "Stop listening for a minute."),
                       dictate=("Um, start dictating.", "Turn on dictation.", "Dictation.", "Dictation mode, please.", "Start typing what I say.", "Just type everything I say till I say done.")).items():
    for said in all_: check(f"{mode}: {said}", turned(said) == mode, turned(said))
for said in ("Be quiet if you can.", "Be quiet in here.", "Be, um, quiet.", "Be quiet. When I need you, I will call you.", "Be quiet. As soon as you can.", "Be quiet. Unless it's urgent."): check(f"hush: {said}", turned(said) == "hush", turned(said))
for said in ("Hold on, my game crashed.", "Give me a sec, I'm healing."): check(f"hold: {said}", turned(said) == "hold", turned(said))
for said in ("Hold on, this is the wrong file.", "Hold on, I want you to click the blue button.", "Wait a second, this isn't the page I asked for.", "Hold on, just open Spotify.", "Hold on, my file is gone.", "Hold on, the phone number is wrong.", "Hang on, let me rephrase that, open the other folder.",
             "Stop talking so fast.", "Stop talking in Spanish.", "Don't say anything to Marlo about the party.", "Be quiet when I'm on a call.", "Be quiet. As soon as the meeting starts.", "Shut up, no way!", "Silent mode on my phone is broken.", "Hush money trial news, open that.",
             "Dictation is not working.", "Dictation off.", "Start dictation later, first open Word.", "Take a dictionary and look up ubiquitous.", "Silent mode off.", "Turn quiet mode off."):
    check(f"he goes on talking to it, so nothing is switched: {said}", turned(said) == "", turned(said))
check("while it talks it still falls quiet for these", all(map(words.quiets, ("Hold on, my file is gone.", "Stop talking so fast.", "Don't say anything to Marlo."))))
for said in ("Silent mode off.", "Turn the quiet mode off, please.", "Exit quiet mode.", "Stop being quiet.", "You don't have to be quiet anymore.", "Talk again."): check(f"it may talk again: {said}", words.mode(said) == "loud", words.mode(said))
for said in ("Okay, sorry about that, I'm back.", "Yeah, I'm back.", "Thanks for waiting, I'm back.", "Um, I'm back.", "Hello Terp?", "You can listen again."): check(f"he is back: {said}", words.returns(said))
for said in ("Yeah, I'm back in town next week.", "Thanks for waiting, come in.", "You can listen to it again.", "You don't have to be quiet, they're awake.", "Hello, who is this?"): check(f"to somebody else: {said}", not words.returns(said))
said_ = lambda rule, text: bool(rule.match(" ".join(words.clean(text))))
for said in ("Stop dictating, please.", "Turn dictation off.", "Exit dictation.", "Okay, stop.", "Done, thanks.", "That's it, I'm done.", "I am finished.", "You can stop typing now."): check(f"the dictation ends: {said}", said_(words.DONE, said))
for said in ("I'm done with him.", "Okay, stop the car.", "Done deal.", "Stop typing in the chat.", "That's all we need for Monday."): check(f"that is text: {said}", not said_(words.DONE, said))
check("the last sentence goes, however politely", all(said_(words.SCRATCH, x) for x in ("Scratch that, please.", "Sorry, delete the last sentence.", "Strike that.")) and not any(said_(words.SCRATCH, x) for x in ("Can you delete that?", "Strike that balance.", "Forget the last one was red.")))
for said, want in (("Let me dictate an email to Priya.", ""), ("Let me dictate an email to Priya: dear Priya, thank you.", "dear Priya, thank you."), ("Type what I say: dear Anna, thank you.", "dear Anna, thank you.")): check(f"what is typed of: {said}", words.behind(said) == want, words.behind(said))
for said in ("No, that's all, bye.", "Um, goodbye.", "Thanks for your help, bye.", "Bye for now.", "Goodnight, Terp."): check(f"he hangs up: {said}", words.is_goodbye(said))
for said in ("No, don't hang up yet.", "Thanks for your help.", "Nothing else for now.", "Goodnight Moon.", "Yeah, bye.", "See you tomorrow."): check(f"no end of the call: {said}", not words.is_goodbye(said))


# ---- "Go back" and then "play this one": the going back was still under way, took the page away again, and it said the song was playing
import tunes
SONG = "https://www.youtube.com/watch?v=abcDEF12_-9"
class Site:
    """A page that is on the song. leaves: when an earlier "back" takes it away again, in seconds."""
    at = dict(window_id=1)
    def __init__(s, leaves=None, returns=True): s.tabs, s.body, s.visits, s.until_, s.returns = [1], [], [], leaves is not None and time.perf_counter() + leaves, returns
    def steady(s): return s
    def sounding(s): return "watch" in s.url
    def visit(s, link): s.visits.append(link); s.until_ = False if s.returns else 0
    url = property(lambda s: SONG if s.until_ is False or time.perf_counter() < s.until_ else "https://www.youtube.com/results?search_query=x")
class Player(tunes.Tunes): check = lambda s: None
named, title = [0], tunes.pages.native.title; tunes.pages.native.title = lambda h: "Kubek - YouTube" if time.perf_counter() > named[0] else "YouTube"       # the tab gets the song's name last
def plays(site, late=.02): named[0] = time.perf_counter() + late; return Player.__new__(Player).plays(site, dict(role="Hyperlink", value=SONG), "Kubek", {}, False, False)
quiet = Site(); check("a song that stays is playing, and nothing is opened twice", plays(quiet) and not quiet.visits)
back = Site(.15); check("taken away again by a late \"back\": it is opened again, and then it plays", plays(back, 9) and back.visits == [SONG], back.visits)
back = Site(1); check("also when the \"back\" took a whole second", plays(back, 9) and back.visits == [SONG], back.visits)
slow = Site(); t = time.perf_counter(); check("a tab that never gets the name: it plays all the same", plays(slow, 9) and not slow.visits and time.perf_counter() - t < 3); tunes.pages.native.title = title


# ---- he is looking at a video and asks for a song: his video stops first, and goes on if no song came of it
import contextlib, deck
class Mine:
    playing, again, window, looks = True, 0, None, 0
    def press(s, play): s.playing = play; return True
    def look(s, *_):
        s.looks += 1
        if s.again and s.looks == 3: s.playing, s.again = True, 0         # it had only begun, and starts by itself once more
        return s
class Tabs:
    front, tabs, up = 1, {}, False
    def show(s, x, t): return NS(url=SONG, steady=lambda: NS(url=SONG), tap=None)
    def fresh(s, address): return "a new tab"
    def back(s): pass
def asks_for(comes, mine=None, begun=0):
    """Gives whether his video plays afterwards, and what was said to have happened."""
    his, spot, box = Mine(), Tabs(), Player.__new__(Player); his.again = begun; spot.tabs = {}; kept = deck.deck, tunes.Spot, native.lit; deck.deck, tunes.Spot, native.lit = lambda w: his, lambda *a: spot, contextlib.nullcontext
    box.last, box.host = mine, NS(desktop=None, asked="", approve=lambda *a: True, terppilot=NS(halted=False, spoken="", carries=lambda *a: ""))
    box.places = lambda on, sp: iter([("youtube", lambda address: box.goes((dict(window_id=1), dict(id=5, selected=True)), address, sp) or sp.fresh(address))])
    def start(name, get, *a):
        tab = get("https://www.youtube.com/results?search_query=x")
        if his.again: his.playing = True        # nobody looked, and by now it plays again
        said.append((tab, his.playing)); comes or miss()
    def miss(): raise tunes.Miss("nothing there")
    said, box.start = [], start; clock, deck.listen.Player = deck.listen.Player, lambda w: NS(look=lambda: NS(at=2 if begun else 90))
    try: box.serve(dict(what="Moonrise"), None); how = "plays"
    except tunes.Trouble as e: how = str(e)
    finally: deck.deck, tunes.Spot, native.lit = kept; deck.listen.Player = clock
    return his.playing, how, said
import native
check("his video stops before the song starts in a tab of its own", asks_for(True) == (False, "plays", [("a new tab", False)]), asks_for(True))
check("one that had only begun starts by itself again: it is stopped once more, before the song", asks_for(True, begun=1) == (False, "plays", [("a new tab", False)]), asks_for(True, begun=1))
check("no song was found: his video goes on", asks_for(False) == (True, "nothing there", [("a new tab", False)]), asks_for(False))


# ---- "Scroll to the comments" under a video whose name has that word in it
import page as pages, reflex
class Under(pages.Page):
    def __init__(s, *labels): s.body, s.at = [dict(role="Text", label=x) for x in labels], dict(window_id=0)
    def read(s, *a): return s
    steady = read
    def parts(s, turned=False): return []
    def told_of(s, *a): return False
heading = reflex.SECTION.fullmatch
check("the video's name is not the comments", Under("Reading Your Comments", "Kubek").find("Comments", test=heading) is None)
check("their heading is", (Under("Reading Your Comments", "1,204 Comments").find("Comments", test=heading) or {}).get("label") == "1,204 Comments")


# ---- Notepad++ is not Notepad: with both open, "close Notepad++" closed the other one
import desktop, reflex
D = desktop.Desktop.__new__(desktop.Desktop); both = [dict(window_id=1, app_name="Notepad.exe", title="Untitled - Notepad"), dict(window_id=2, app_name="notepad++.exe", title="new 1 - Notepad++")]; now = list(both)
D.windows, D.apps, titles, native.titles = lambda: now, {desktop.plain(n): dict(name=n) for n in ("Notepad", "Notepad++", "7-Zip File Manager")}, native.titles, lambda: []
closes = lambda said: (r := reflex.find(said, NS(at=dict(window_id=9), url="", tabs=[], body=[], tap=lambda: None), desktop=D)) and r.kind == "close" and r.value["window_id"]
for said, want in (("close Notepad++", 2), ("close Notepad", 1), ("Close notepad plus plus.", 2)): check(f"{said} closes window {want}", closes(said) == want, closes(said))
now[:] = both[:1]; check("close Notepad++ with only Notepad open: nothing is closed", not closes("close Notepad++"), closes("close Notepad++"))
now[:] = both[1:]; check("and the other way round", not closes("close Notepad"), closes("close Notepad"))
# ---- apps with names in other alphabets: each one was called nothing, so all of them were the same one, and none could be opened
E = desktop.Desktop.__new__(desktop.Desktop); there = [dict(window_id=1, app_name="WeChat.exe", title="文件传输助手")]; began = []
E.windows, E.listed, E.apps, E.front, E.front_of = lambda age=2: there, ([], [], 0.0), None, None, lambda x: x["title"]
E.hands = NS(call=lambda *a: dict(ok=True, data=dict(apps=[dict(name=n, launch_path=n) for n in ("Блокнот", "Калькулятор", "微信", "Paint")])))
E.start = lambda path: (began.append(path), there.append(dict(window_id=len(there) + 1, app_name="app.exe", title=f"1 - {path}")))
check("other alphabets: every app keeps its own name", len(E.installed()) == 4 and E.has("Блокнот") and not E.has("网易云音乐") and E.running("微信") is None, list(E.installed()))
def opens(name):
    try: return E.open(name)
    except desktop.Stop as e: return e
got = [opens(n) for n in ("Калькулятор", "блокнот", "微信")]; check("other alphabets: and is opened by it", got == ["1 - Калькулятор", "1 - Блокнот", "1 - 微信"] and began == ["Калькулятор", "Блокнот", "微信"], got)
E.apps["editor 2026"] = dict(name="Editor 2026", launch_path="Editor 2026")
E.hands.call = lambda *a, apps=list(E.apps.values()): dict(ok=True, data=dict(apps=apps))     # a miss refreshes the list of installed apps
check("an app of another year stays closed", isinstance(opens("Editor 2025"), desktop.Stop) and "Editor 2026" not in began and opens("Editr 2026") == "1 - Editor 2026", began)
import privacy
kept = privacy.Names(); kept.list, kept.tests = ["Notepad++"], [("Notepad++", *kept.test("Notepad++"))]; kept.all = lambda: kept.list
check("private: Notepad++, by its program and by its title, and not Notepad", kept.hides("notepad++.exe") and kept.hides(title="new 1 - Notepad++") and not kept.hides("notepad.exe", "new 1 - Notepad"), kept.tests)
kept.list, kept.tests = ["notepad plus plus"], [("notepad plus plus", *kept.test("notepad plus plus"))]; check("also when it was written down the way he says it", kept.hides("notepad++.exe") and not kept.hides("notepad.exe"))
check("both are apps of their own", len(D.apps) == 3 and D.has("Notepad++") and D.has("notepad plus plus") and D.has("notepad")); native.titles = titles


# ---- whole requests, with a model that says "done" and never what one should see
A, B, SIGN_IN = "https://a.example/1", "https://a.example/2", "https://a.example/login?next=2"
def run(goal, steps, say, quick=0, slow=False):
    """steps: where each press leads to, or None. slow: the address changes only when the page is read once more. Gives how it came out."""
    steps = [x for x in steps if x] if slow else steps
    first = [f'{{"do":"go","url":"{to[1]}"}}\n' if isinstance(to, tuple) else f'{{"do":"click","id":{1 if to is None else 2}}}\n' for to in steps]; leads, asked = [to for to in steps if not isinstance(to, tuple)], []
    def ask(text, on_text=None, picture=None):
        for line in (first if not asked else []) + [f'{{"do":"done","say":"{say}"}}\n']: on_text(line)
        asked.append(text); return dict(final="", text="")
    brain = NS(long=10 ** 9, name="b", drop=lambda: True, gone=lambda: False, ask=ask)
    win = NS(at=dict(window_id=1), read=lambda: None, rows={1: dict(id=1, role="Button", label="Like"), 2: dict(id=2, role="Hyperlink", label="Next")}, text="The town of Rivertown, 48,210 people, lies in the county of Marlow." if "live there" in goal else "", body=[1] * 40, describe=lambda: "A window.", title="A page", app="chrome.exe", url=A)
    M = pilot.TerpPilot(NS(call=lambda *a, **k: dict(ok=True, data={}, image=None)), brain, lambda *a: False); M.host = NS(owner=lambda do: None, quick=lambda *a: None); M.pointed = lambda g: ""; left = [quick]
    def reflex(piece, start, desktop):
        if not left[0]: return None
        left[0] -= 1; M.steps.append(dict(do="go", ms=1)); return dict(status="done", quick=True, say="")
    def act(step, w, meant=None):               # what the real one keeps of a press
        M.landed(); M.leads = object.__new__(proof.Press); M.leads.url, M.leads.rows, M.leads.step, M.leads.name = w.url, {}, {}, ""
        to = leads.pop(0) or w.url; M.steps.append(dict(step, ms=1))
        if slow: w.steady = lambda: setattr(w, "url", to)
        else: w.url = to
    M.reflex, M.act = reflex, act
    r = M.run(goal, win, 6, NS(describe=lambda w: "", current=lambda: None, go=lambda url, front, w: setattr(win, "url", url) or win), []); return r["status"], r["say"]
for name, want, *how in (
    ("a link that led there", "done", "open the next one", [B], "Here it is."),
    ("the quick half and then a link", "done", "open YouTube and play the first one", [B], "It is playing.", 1),
    ("a link that led nowhere", "unproven", "open the next one", [None], "Here it is."),
    ("only the quick half was done", "unproven", "open YouTube and like the video", [], "I liked the video.", 1),
    ("only the quick half was done, and the rest is an opening too", "unproven", "open YouTube and play the first one", [], "It is playing.", 1),
    ("a press that led nowhere, and one that did", "unproven", "click on that and open the next one", [None, B], "I did both."),
    ("a press that led nowhere, and then a page of its own", "unproven", "click on that and go to a.example/2", [None, ("go", B)], "I did both."),
    ("a link that led there, and then a page of its own", "done", "open the next one and go to a.example/1", [B, ("go", A)], "I did both."),
    ("the settings are open, and nothing in them was touched", "unproven", "open the settings and turn on dark mode", [B], "Dark mode is on."),
    ("it wanted a sign-in", "unproven", "open my feed", [SIGN_IN], "Your feed is open."),
    ("a thing no address tells", "unproven", "follow this channel", [B], "You follow it now."),
    ("what he wanted to know stands there", "done", "open the next one and tell me how many people live there", [B], "Rivertown has 48,210 people in the county of Marlow."),
    ("a number that does not stand there", "unproven", "open the next one and tell me how many people live there", [B], "Rivertown has 84,210 people in the county of Marlow."),
    ("nothing that could be compared", "unproven", "open the next one and tell me how many people live there", [B], "Quite a lot."),
    ("half of a number", "unproven", "open the next one and tell me how many people live there", [B], "Rivertown has 8,210 people in the county of Marlow."),
    ("a name at the beginning that does not stand there", "unproven", "open the next one and tell me how many people live there", [B], "Atlantis has 48,210 people in the county of Marlow."),
    ("how sure it is, at the beginning", "done", "open the next one and tell me how many people live there", [B], "Approximately 48,210 people live in Marlow. Officially it is a town."),
    ("a number written another way", "done", "open the next one and tell me how many people live there", [B], "The town has 48210 people, and it lies in Marlow."),
    ("he also wanted something done", "unproven", "open the next one, tell me how many people live there and save the page", [B], "Rivertown has 48,210 people in the county of Marlow."),
    ("the page was read before it had changed", "done", "open the next one", [B, None], "Here it is.", 0, True)):
    got = run(*how); check(f"{name}: {want}", got[0] == want, got)


# ---- an address that leads to the page he is on already. It came, and nothing looks different: that was "the page is taking too long to load", 10 to 25 seconds later
class Bar:
    CurrentClassName, CurrentBoundingRectangle = "OmniboxViewViews", NS(left=0, right=9, top=0, bottom=9); text = ""
    def GetCurrentPropertyValue(s, what): return s.text
def visits(url, loads=(), after=None, title_after=None):
    """loads: is it loading, look after look. Gives how it ended and how long it took."""
    bar, left = Bar(), list(loads); p = pages.Page.__new__(pages.Page); p.__dict__.update(at=dict(window_id=1), url="https://en.wiki.example/wiki/Cat", title="Cat", asks="", tap=lambda *a, **k: None, chord=lambda *a: None, quit=lambda: False, fox=False, which=lambda: None)
    p.chars = lambda t, *a: setattr(bar, "text", t); p.loading = lambda: left.pop(0) if left else False
    def key(k, stay=None):
        if k == "enter": bar.text = "en.wiki.example/wiki/Cat"; after and p.__dict__.update(url=after, title=title_after)
    p.key, p.steady = key, lambda: p
    kept, pages.tabs = (pages.client, pages.tabs), lambda hwnd: []; pages.client = lambda: NS(edit=1, tab=2, ControlViewWalker=NS(GetParentElement=lambda e: None), ElementFromHandle=lambda h: NS(FindAll=lambda *a: NS(Length=1, GetElement=lambda i: bar))); t = time.perf_counter()
    try: how = "the same" if p.visit(url) else "there"
    except pages.Stop as e: how = str(e)
    finally: pages.client, pages.tabs = kept
    return how, time.perf_counter() - t
again = "https://en.wiki.example/w/index.php?search=cat"
how, took = visits(again, [False, True, True]); check("a search that leads to the page he is on: done as soon as it has loaded", how == "the same" and took < 1, (how, took))
how, took = visits(again); check("the same, so fast that nobody saw it load", how == "the same" and took < 2.5, (how, took))
how, took = visits(again, after="https://en.wiki.example/wiki/Catfish", title_after="Catfish"); check("another page: done at once", how == "there" and took < 1, (how, took))
how, took = visits("https://other.example/", [True, True]); check("another site that does not come is still told", "too long" in how, (how, took))
class Found:
    """A page he looks something up on. same: the search leads to the page he is on."""
    title, url, tabs, at = "Cat", "https://en.wiki.example/wiki/Cat", [1], dict(window_id=1)
    def __init__(s, same): s.same, s.waited = same, 0
    def visit(s, address): return s.same
    def arrived(s, before): s.waited += 1
    def links(s): return ("a",)
    read = steady = lambda s: s
    which = lambda s: ""
for same, waits in ((True, 0), (False, 1)):
    site = Found(same); me = pilot.TerpPilot.__new__(pilot.TerpPilot); me.__dict__.update(first=None, window=site, halted=False, steps=[], host=NS(), past=NS(count=0), emit=lambda *a, **k: None); me.check = lambda: None
    kept, pilot.undo.went, pilot.undo.spot = (pilot.undo.went, pilot.undo.spot), lambda *a: None, lambda *a: None
    try: me.later(("search", (None, "cat", again), "results for cat"), site, None, lambda how, *a, **k: how, lambda: 1)
    finally: pilot.undo.went, pilot.undo.spot = kept
    check(f"looking something up waits for {'nothing when it is the page he is on' if same else 'the new page to be drawn'}", site.waited == waits, site.waited)
print(f"{good} of {good + bad}"); sys.exit(bool(bad))
