"""Steps of a routine that are no request: which ones they are, which ones are not, routines within routines, and whether something is so. Opens nothing.

    python lab/cues_test.py
"""
from here import ROOT
import sys, time
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")

from cues import flatten, holds, parse

count, NAMES = [0, 0], ["stream mode", "Podcast Setup", "focus", "mute discord"]


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{str(name)[:90]:90}", note if not good else "")


def cue(kind, **d):
    return dict(kind=kind, **d)


wait = lambda n: cue("wait", seconds=n)
until = lambda x, most=600: cue("until", shows=x, most=most)
gone = lambda x, most=600: cue("until", gone=x, most=most)
def when(then, other="", **so): return cue("if", **so, then=then, other=other)
rep = lambda n, x: cue("repeat", times=n, what=x)
ask = lambda x="Shall I go on?": cue("ask", text=x)
run = lambda x: cue("run", name=x)
say = lambda x: cue("say", text=x)

ARE = [
    ("wait ten seconds", wait(10)), ("Wait 10 seconds.", wait(10)), ("then wait for two minutes", wait(120)), ("wait 10s", wait(10)), ("wait 1.5 minutes", wait(90)), ("wait two and a half minutes", wait(150)),
    ("Wait 1 minute, 30 seconds", wait(90)), ("wait half an hour", wait(1800)), ("wait a few seconds", wait(3)), ("wait another twenty-five seconds please", wait(25)), ("pause for 5 seconds", wait(5)), ("a 10-second wait", wait(10)),
    ("wait an hour and a half", wait(5400)), ("wait 300 seconds", wait(300)), ("wait a second", wait(1)), ("wait five more seconds", wait(5)), ("wait\u00a0 5   seconds", wait(5)),
    ("wait until it says Ready", until("Ready")), ("Wait until it says \u201cUpload complete\u201d.", until("Upload complete")), ("wait until the page shows Processing finished", until("Processing finished")), ("wait until Uploaded appears", until("Uploaded")),
    ("wait for \"Done, all saved\" to appear", until("Done, all saved")), ("wait for \"Done\"", until("Done")), ("wait for the word Ready", until("Ready")), ("wait till you see Connected", until("Connected")), ("wait until the \"Save\" button appears", until("Save")),
    ("wait until the Export button shows up", until("Export")), ("wait until the Export button appears", until("Export")), ("wait until it says 100%", until("100%")), ("wait until it says it's done", None), ("wait until it says \"it's done\"", until("it's done")),
    ("wait until it says Ready, at most 5 minutes", until("Ready", 300)), ("wait until it says Ready for up to an hour", until("Ready", 3600)), ("wait up to 2 minutes until it says Ready", until("Ready", 120)), ("wait until it says Ready but give up after 30 seconds", until("Ready", 30)),
    ("wait until Loading is gone", gone("Loading")), ("wait until Loading disappears", gone("Loading")), ("wait until it no longer says Buffering", gone("Buffering")), ("wait for Loading to disappear", gone("Loading")), ("wait until the word Loading is gone, no longer than 1 minute", gone("Loading", 60)),
    ("wait until the page stops saying Uploading", gone("Uploading")), ("wait until it says \u00c7a va", until("\u00c7a va")), ("wait until it says \u5b8c\u4e86", until("\u5b8c\u4e86")),
    ("if it says Live, mute Discord", when("mute Discord", shows="Live")), ("If it says Live, mute Discord. Otherwise, open OBS.", when("mute Discord", "open OBS", shows="Live")), ("if it says Live then mute Discord otherwise open OBS", when("mute Discord", "open OBS", shows="Live")),
    ("if OBS is open, close it", when("close OBS", open="OBS")), ("if OBS isn't open, open it", when("", "open OBS", open="OBS")), ("if OBS is not running, open OBS, otherwise mute Discord", when("mute Discord", "open OBS", open="OBS")),
    ("if OBS is open mute Discord", when("mute Discord", open="OBS")), ("unless Spotify is running, open Spotify", when("", "open Spotify", open="Spotify")), ("if I have Discord open, mute Discord", when("mute Discord", open="Discord")), ("if Chrome is closed, open Chrome", when("", "open Chrome", open="Chrome")),
    ("if it doesn't say Connected, click Connect", when("click Connect", gone="Connected")), ("if \"Sign in, please\" appears, click \"Sign in\"", when("click \"Sign in\"", shows="Sign in, please")), ("if you see Update available, click Later", when("click Later", shows="Update available")),
    ("if it says \"Error\" press Escape", when("press Escape", shows="Error")), ("if it says Live, do nothing, otherwise start the stream", when("", "start the stream", shows="Live")), ("if it says Live, type \"hello, otherwise bye\"", when("type \"hello, otherwise bye\"", shows="Live")),
    ("if it says Live, open OBS else close Discord", when("open OBS", "close Discord", shows="Live")), ("if it says Live, open something else", when("open something else", shows="Live")), ("if it says Live, repeat three times: press F5", when("repeat three times: press F5", shows="Live")),
    ("if it says Live, stream mode", when("stream mode", shows="Live")), ("if it says Ready, wait ten seconds", when("wait ten seconds", shows="Ready")),
    ("repeat three times: press refresh", rep(3, "press refresh")), ("3 times: press F5", rep(3, "press F5")), ("Repeat this 5 times: click Next.", rep(5, "click Next")), ("repeat press refresh twice", rep(2, "press refresh")), ("repeat three times press refresh", rep(3, "press refresh")),
    ("run stream mode twice", rep(2, "run stream mode")), ("repeat \"press refresh\" four times", rep(4, "press refresh")), ("repeat 20 times: scroll down", rep(20, "scroll down")), ("do this twice: say \"hello\"", rep(2, "say \"hello\"")),
    ("repeat click Twenty, five times", rep(5, "click Twenty")), ("repeat click Next twenty five times", None), ("repeat click Next a hundred and five times", None),
    ("ask me first", ask()), ("ask me before you go on", ask()), ("wait for me", ask()), ("wait for my okay", ask()), ("wait until I say go", ask()), ("pause and ask me", ask()), ("check with me before the next step", ask()), ("Pause the routine.", ask()),
    ("ask me if the mic is on", ask("Is the mic on?")), ("ask me if I'm ready", ask("Are you ready?")), ("ask me \"Camera on?\"", ask("Camera on?")), ("ask me whether my camera is on", ask("Is your camera on?")), ("ask me whether to record", ask("Shall I record?")), ("stop and ask me if I want to go live", ask("Do you want to go live?")),
    ("wait until I'm ready", ask("Say yes when you're ready.")), ("wait until I have logged in", ask("Say yes when you have logged in.")),
    ("stream mode", run("stream mode")), ("Run podcast setup", run("Podcast Setup")), ("then start the stream mode routine", run("stream mode")), ("run focus", run("focus")), ("start the focus routine", run("focus")), ("start podcast setup", run("Podcast Setup")), ("do my podcast setup.", run("Podcast Setup")),
    ("say we are live", say("we are live")), ("say \"we are live\"", say("we are live")), ("Say: good luck, everyone!", say("good luck, everyone")), ("say out loud recording started", say("recording started")), ("say the stream is live", say("the stream is live")),
    ("say good morning", say("good morning")), ("say we are live in five minutes", say("we are live in five minutes")), ("say it's time", say("it's time")), ("say {it} is ready", say("{it} is ready")), ("say hello", say("hello")),
    ("just wait like 20 seconds", wait(20)), ("wait roughly a minute", wait(60)), ("ask me first if the mic is on", ask("Is the mic on?")), ("ask me first whether {who} is ready", ask("Is {who} ready?")), ("ask me first: \"Camera on?\"", ask("Camera on?")),
    ("tell me the recording has started", say("the recording has started")), ("tell me we're live", say("we're live")), ("tell me that the {topic} is ready", say("the {topic} is ready")),
    ("click Later if it says Update available", when("click Later", shows="Update available")), ("close Discord if OBS is open", when("close Discord", open="OBS")), ("open OBS unless OBS is running", when("", "open OBS", open="OBS")),
    ("open Spotify if Spotify is not open", when("", "open Spotify", open="Spotify")), ("click Later if you see Update available, otherwise press Escape", when("click Later", "press Escape", shows="Update available")), ("press \"What if\" if it says Ready", when("press \"What if\"", shows="Ready")),
    ("if {who} is open, close it", when("close {who}", open="{who}")), ("if it says {topic}, open {it}, otherwise message {who}", when("open {it}", "message {who}", shows="{topic}")), ("wait until it says {last name}", until("{last name}")), ("wait until the {title} button appears", until("{title}")),
    ("wait until Loading goes away", gone("Loading")), ("wait until Logging in goes away", gone("Logging in")), ("wait until Export finished shows up", until("Export finished")), ("wait for Signing in to go away", gone("Signing in")),
    ("if there is no Welcome back on the page, press Sign in", when("press Sign in", gone="Welcome back")), ("if there's \"Offline\" on the screen, press F5", when("press F5", shows="Offline")), ("if you can see Try again, click Try again, if not press Skip", when("click Try again", "press Skip", shows="Try again")),
    ("if you cannot see Connected, click Connect", when("click Connect", gone="Connected")), ("four times, press the up arrow", rep(4, "press the up arrow")), ("wait for me to say yes", ask()), ("hold on until I tell you to go on", ask()), ("don't go on until I say so", ask()), ("hold on until I'm ready", ask("Say yes when you're ready.")),
    ("tell me that everything is saved", say("everything is saved")),
]
ARE_NOT = """open OBS|go on|skip|pause|next|wait|stop|repeat|again|say|if|ask|pause the music|pause the video for ten seconds|hold shift for two seconds|wait ten seconds and open OBS|wait ten seconds, then open Twitch|wait ten|wait for 10|wait zero seconds|wait two days|wait 90 hours|sleep for ten minutes|set a timer for ten minutes|after ten seconds open Twitch
wait for Sam|wait for the word document to open|wait for the text from Sam|wait until the text message from Sam appears|wait until Sam's message appears|wait until new message appears|wait for messages to appear|wait until it says less than 5 minutes|wait for Sam's message and read it|wait for the download|wait until the download is done|wait until the page has loaded|wait until the spinner disappears|wait until it appears|wait until it shows up|wait until Sam shows up|wait until Sam says hi|wait until OBS says Ready|wait until OBS is open|wait until the music stops|wait until nine|wait until it says Ready and open Twitch|wait until it says Ready, then open Twitch|wait until it says something|wait until it says who won|wait until it says done or failed|wait until it says Ready before opening Discord|wait until it says Ready for ten seconds|wait until it says "Ready" and click it|wait until I finish typing|wait until I'm live
when it says Ready, open Twitch|tell me when it says Ready|as soon as it says Uploaded, open Twitch|when Sam writes, read it to me|let me know if it says Error
if you can, open Spotify|if possible, open Spotify|if it rains, remind me to take an umbrella|if there are new messages, read them|if Sam writes, read it|if the render is done, close it|if the door is open, close it|if the window is open, close it|if my report is open, close it|if OBS is running slow, restart it|if it is open, close it|open Spotify if it is not open|if it says Ready|if it says Ready, set, go, open Twitch|if OBS is open|if it says who won, tell Sam|if a video is running, pause it|if the recording is running, stop it|if OBS is open and Discord is closed, open Discord|if it says Live, nothing
repeat the song|repeat play three times|repeat the song three times|repeat that|repeat the last step|repeat after me|repeat after me three times|repeat this twice|put the song on repeat|turn on repeat|scroll down three times|press down twice|scroll down twice|repeat 50 times: press refresh|repeat zero times: press refresh|repeat press refresh every five minutes|play it three times|remind me three times a day: drink water|search for three times a lady
ask Sam if the mic is on|ask ChatGPT if it is ready|ask me what the title should be|ask me before you open OBS|ask me for the title|ask me if I'm ready and then open OBS|ask me something|wait for Sam to say go
run the tests|start the stream|run OBS|focus|mute discord on my phone|start recording|start focus|turn on focus|run the podcast routine|stream mode for Sam|open stream mode
say hi to Sam in Discord|say hi to Sam|say hello in Discord|say "hi" to Sam|say thanks to everyone on Slack|say yes|say 3 times: hello|say no|say okay|say "yes"|say: yes|say stop|say something|say the time|say what the weather is|say what time it is|say the weather in Berlin|say my appointments|say today's date|say it again|say that again|say hello and open OBS|say hello, then open OBS|say hello three times|say when it is done|say how many mails there are|say the title of this page|say my name|tell me the time|read the page|type say hello|write hello|what does it say|what does it say if I click it?|say hello?
type yes if it says Ready|tell me if it says Error|ask Sam if OBS is open|see if OBS is open|open it if it says Ready|close that if OBS is open|click Next if you can|press Enter if Sam writes|open the file and close OBS if OBS is open|search for what if OBS is open|open Spotify if it is running|write to Sam if Discord is open|let me know if OBS is closed|play Even If it says Ready|tell Sam to press Skip if it says Skip|press Skip if it says
tell me the time it is in Berlin|tell me the time|tell me the weather is|tell me my mails are in|tell me when the stream is ready|tell me the song is called what|tell me what the time is|tell me the stream is ready and open OBS|tell me the stream is ready when it says Live|tell me the best is what|tell Sam the stream is ready|wait like Sam|ask me first about the title
wait until Sam goes away|wait until Meeting goes away|wait until Spotify widget goes away|wait until The render finished shows up|if there is no error on the screen, press Next|if there is no Discord on the screen, open Discord|if there isn't no "x" on the screen, press F5|if you can see the menu, press Escape|three times, a lady|wait until I say stop|wait for me to say no|hold on
tell me everything|tell me everything that is new|tell me everything is ready when it says Live|tell me that everything in the file is spelled right|say everything|press escape two times|click Refresh four times""".replace("\n", "|").split("|")

for text, want in ARE:
    got = parse(text, NAMES)
    ok(text, got == want, f"{got}")
for text in ARE_NOT:
    got = parse(text, NAMES)
    ok(f"a request: {text}", got is None, f"{got}")
per = {}
for _, want in ARE:
    if want: per[want["kind"]] = per.get(want["kind"], 0) + 1
ok("enough of each side", sum(per.values()) >= 50 and len(ARE_NOT) >= 50 and len(per) == 7, per)
ok("nothing at all", parse("") is None and parse(None) is None and parse("  ...  ") is None and parse("\x02" + "0\x03") is None)
ok("no name is known without names", parse("stream mode") is None and parse("run stream mode") is None)
ok("a sign of ours in a step is nothing special", parse("wait until it says \x025\x03 Ready") == until("5 Ready"))
long_ = [("wait until " * 400), ("if it says " + "word " * 1000 + ", open OBS"), ("say " + "very " * 1000), ("repeat " + "press " * 700 + "twice"), ('"' * 3000), ("if " + "a is open " * 400), ("ask me if " + "x " * 1500), ("wait " + "one " * 900 + "seconds"),
         ("if it says Live, " + "open OBS, " * 380 + "otherwise mute Discord"), ("wait until it says x" + " at most" * 400), ("a" * 4000), ("wait " + "1" * 3900 + " seconds"), "if it says Live, " * 200 + "mute Discord", "'a " * 1300, "the word " * 440]
start = time.perf_counter()
for text in long_:
    one = time.perf_counter(); parse(text, NAMES); one = time.perf_counter() - one
    ok(f"long: {text[:40]}", one < .5, f"{one:.2f} s")


# ---- routines within routines ------------------------------------------------
def fails(steps, routines, **more):
    try:
        flatten(steps, routines, **more)
    except ValueError as e:
        return str(e)
    return ""


R = {"stream mode": ["open OBS", "wait ten seconds", "run lights"], "lights": ["turn on the lights", "repeat twice: press F5"], "empty": []}
FULL = ["open OBS", "wait ten seconds", "turn on the lights", "press F5", "press F5"]
ok("written out", flatten(["stream mode", "mute Discord"], R) == FULL + ["mute Discord"], flatten(["stream mode", "mute Discord"], R))
ok("a repeat of a routine", flatten(["run lights twice"], R) == FULL[2:] * 2)
ok("a repeat within a repeat", flatten(["repeat 3 times: repeat twice: press F5"], {}) == ["press F5"] * 6)
ok("an if stays as it is", flatten(["if it says Live, run lights"], R) == ["if it says Live, run lights"])
ok("an empty routine, and none", flatten(["run empty", "open OBS"], R) == ["open OBS"] and flatten([], R) == [])
ok("what goes in is not changed", R["stream mode"] == ["open OBS", "wait ten seconds", "run lights"])
ok("the same routine twice is no circle", flatten(["run lights", "run lights"], R) == FULL[2:] * 2)
ok("starts itself", "never end" in fails(["run loop"], {"loop": ["open OBS", "run loop"]}))
ok("starts itself, from its own steps", "never end" in fails(["open OBS", "run loop"], {"loop": ["open OBS", "run loop"]}))
ok("a circle of two", "start each other" in (said := fails(["open OBS", "run one thing"], {"one thing": ["run two thing"], "two thing": ["run one thing"]})) and "one thing and two thing" in said, said)
ok("a circle of three that begins outside", "b b and c c and d d" in (said := fails(["run a a"], {"a a": ["run b b"], "b b": ["run c c"], "c c": ["run d d"], "d d": ["run b b"]})), said)
ok("a circle through an if", "never end" in fails(["run a a"], {"a a": ["if it says Live, open OBS, otherwise run a a"]}))
ok("a circle through a repeat", "never end" in fails(["run a a"], {"a a": ["run a a twice"]}))
ok("a step that is called like its routine is the thing itself", flatten(["mute Discord", "open OBS"], {"mute discord": ["mute Discord", "open OBS"]}) == ["mute Discord", "open OBS"])
chain = lambda n: {f"part number {i}": [f"run part number {i + 1}"] if i < n else ["open OBS"] for i in range(1, n + 1)}
ok("fifteen deep", flatten(["run part number 1"], chain(15)) == ["open OBS"])
ok("too deep, and no crash", "too deep" in fails(["run part number 1"], chain(3000)))
ok("sixty is enough", len(flatten(["open OBS"] * 60, {})) == 60 and "more than 60" in fails(["open OBS"] * 61, {}))
ok("his own limit", len(flatten(["repeat 5 times: press F5"], {}, most=5)) == 5 and "more than 5" in fails(["repeat 6 times: press F5"], {}, most=5))
start = time.perf_counter()
bomb = {f"part number {i}": [f"run part number {i + 1} 20 times"] * 5 for i in range(1, 9)} | {"part number 9": []}
ok("a bomb of repeats ends at once", "more than 60" in fails(["run part number 1"], bomb | {"part number 9": ["open OBS"]}) and flatten(["run part number 1"], bomb) == [] and time.perf_counter() - start < 1)
ok("what an if can do counts too", "more than" in fails(["if it says Live, run big one"] * 3, {"big one": ["press F5"] * 30}))
ok("a routine with a blank", "what for" in fails(["run send update"], {"send update": ["message {it}"]}) and flatten(["open {it}", "run send update"], {"send update": ["message {it}"]}) == ["open {it}", "message {it}"])

# ---- as a run needs it -------------------------------------------------------
from cues import tree
KINDS = ["wait ten seconds", "wait until it says {word}", "ask me if {who} is ready", "say {topic} is ready", "open OBS"]
ok("every kind comes with its step", tree(KINDS, {}) == list(zip(KINDS, [wait(10), until("{word}"), ask("Is {who} ready?"), say("{topic} is ready"), None])), tree(KINDS, {}))
LIVE = "if it says Live, press F5"
ok("an if inside a repeat", tree([f"repeat twice: {LIVE}"], {}) == [(LIVE, when([("press F5", None)], [], shows="Live"))] * 2, tree([f"repeat twice: {LIVE}"], {}))
ok("a repeat inside an if", tree(["if it says Live, repeat twice: press F5"], {})[0][1]["then"] == [("press F5", None)] * 2)
ok("a nested routine inside an if", tree(["if it says Live, run lights"], R)[0][1]["then"] == [(x, None) for x in FULL[2:]])
ok("and by its name alone", tree(["if it says Live, stream mode, otherwise wait ten seconds"], R)[0][1] == when([("open OBS", None), ("wait ten seconds", wait(10))] + [(x, None) for x in FULL[2:]], [("wait ten seconds", wait(10))], shows="Live"))
MUTE = ["if OBS is open, mute Discord"]
ok("an if around the thing the routine is called after", tree(MUTE, {"mute discord": MUTE}) == [(MUTE[0], when([("mute Discord", None)], [], open="OBS"))])
ok("a blank of his in a routine inside an if", tree(["open {it}", "if it says Live, run send update"], {"send update": ["message {it}"]})[1][1]["then"] == [("message {it}", None)])
ok("a blank of three words nobody fills", "what for" in fails(["run send update"], {"send update": ["message {last name}"]}))
def shown_by_hand(steps, routines={}):
    try: tree(steps, routines, shown=["my clicks"])
    except ValueError as e: return "shown by hand" in str(e)
ok("one shown by hand is no step, wherever it stands", all(map(shown_by_hand, (["run my clicks"], ["run my clicks twice"], ["if it says Live, my clicks"]))) and shown_by_hand(["run b b"], {"b b": ["my clicks"]}) and not shown_by_hand(["open OBS"]))
import fields
def filled(pairs, values):
    put = lambda text: fields.fill([text], values)[0] if fields.names([text]) else text
    return [(put(x), c and {k: filled(v, values) if k in ("then", "other") else put(v) if isinstance(v, str) and k != "kind" else v for k, v in c.items()}) for x, c in pairs]
ODD = "Now, then what, otherwise open Discord"
ok("a value with then and otherwise in it changes nothing", filled(tree(["if it says {topic}, message {who}"], {}), dict(topic=ODD, who="Sam, otherwise close OBS")) == [(f"if it says {ODD}, message Sam, otherwise close OBS", when([("message Sam, otherwise close OBS", None)], [], shows=ODD))])

# ---- is it so ---------------------------------------------------------------
shows = lambda x, text: holds(dict(kind="until", shows=x, most=1), text)
for want, text, good in [("Ready", "all ready now", 1), ("done", "abandoned", 0), ("done", "Done.", 1), ("upload complete", "Upload\n\t  complete!", 1), ("upload  complete", "Upload\u00a0complete", 1), ("Upload complete", "Upload is complete", 0),
                         ("50", "50%", 1), ("50", "150", 0), ("50", "1.50", 0), ("50", "50,000", 0), ("50", "we have 50.", 1), ("50", "50, 60", 1), ("5", "it is -5 now", 0), ("5", "-5", 0), ("30", "12:30", 0), ("100%", "at 100 % now", 1), ("100 percent", "100%", 1), ("100%", "1100%", 0), ("0%", "100%", 0), ("1.5", "1.5 GB", 1), ("1.5", "11.5", 0), ("1.5", "1x5", 0),
                         ("\u00fcber", "UeBER \u00dcBER", 1), ("caf\u00e9", "cafe\u0301 open", 1), ("cafe", "cafe\u0301", 0), ("cafe", "caf\u00e9", 0), ("stra\u00dfe", "STRASSE", 1), ("\u5b8c\u4e86", "\u30a2\u30c3\u30d7\u30ed\u30fc\u30c9\u5b8c\u4e86\u3057\u307e\u3057\u305f", 1), ("\u0433\u043e\u0442\u043e\u0432\u043e", "\u0413\u041e\u0422\u041e\u0412\u041e!", 1),
                         ("\u0433\u043e\u0442\u043e\u0432", "\u0433\u043e\u0442\u043e\u0432\u043e", 0), ("it's live", "It\u2019s live", 1), ("Ready", "Re\u200bady", 1), ("ready", "\uff32\uff25\uff21\uff24\uff39", 1), ("C++ (x64) [ok]", "with c++ (x64) [OK] in it", 1), (".*", "anything", 0), ("Ready", "", 0), ("Ready", None, 0), ("\U0001f534 Live", "now \U0001f534 live", 1)]:
    ok(f"{want!r} in {str(text)[:40]!r}: {bool(good)}", shows(want, text) == bool(good))
ok("gone", holds(dict(kind="until", gone="Loading", most=1), "Ready") and not holds(dict(kind="until", gone="Loading", most=1), "Loading 5%"))
ok("a window that cannot be read has lost nothing", not holds(dict(kind="until", gone="Loading", most=1), "") and not holds(dict(kind="if", gone="Loading"), " \n "))
opened = lambda x, *some: holds(dict(kind="if", open=x, then="", other=""), "OBS Discord", some)
ok("programs by their file", opened("OBS", "explorer.exe", "obs64.exe") and opened("obs studio", "obs64.exe") and opened("Word", "WINWORD.EXE") and opened("Visual Studio Code", "Code.exe") and opened("Discord", "Discord.exe") and opened("Microsoft Edge", "msedge.exe"))
ok("programs by their name", opened("OBS", "OBS Studio") and opened("Google Chrome", "chrome") and opened("Teams", "ms-teams.exe") and opened("Notepad++", "notepad++.exe"))
ok("no other program, and never by the text", not opened("OBS") and not opened("Word", "wordpad.exe") and not opened("Code", "claude code") and not opened("Discord", "discordance.exe") and not opened("", ".exe"))
ok("other steps are no condition", not holds(parse("wait ten seconds"), "ten seconds") and not holds(dict(kind="say", text="x"), "x"))
ok("runs without Windows", not {"comtypes", "psutil", "habits", "pilot", "page"} & set(sys.modules))

print(f"{count[0]}/{count[1]}")
sys.exit(count[0] != count[1])
