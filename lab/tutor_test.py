"""Teaching a routine by voice: how a lesson begins, what is a step, what is about the lesson and what is an ordinary request. No window, no model.

    python lab/tutor_test.py
"""
from here import LAB, ROOT
import sys, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import lesson, teach
from habits import key
from tutor import Lesson, start

count = [0, 0]


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name[:90]:90}", "" if good else str(note)[:300])


begins = lambda raw: start(key(raw), raw)
DONE, OPENED = dict(status="done", say="Done."), [dict(do="open")]


def on(*steps, name="", asks=False):
    x = Lesson(); x.begin(name)
    for s in steps: x.add(s, DONE)
    if asks: x.do(dict(act="done"))
    return x


def said(x, raw, now=None): return x.take(key(raw), raw, now)


print("-- how it begins")
for raw, name in {
        "Let me teach you a routine called podcast setup": "podcast setup", "Let me teach you a new routine called Podcast Setup.": "Podcast Setup", "Learn a new routine": "", "New routine: podcast setup": "podcast setup", "New routine": "",
        "A new routine called morning check": "morning check", "Hey Terp, let me teach you a routine": "", "I want to teach you a routine": "", "I'll teach you a new routine, call it stream mode": "stream mode", "Can I teach you a routine?": "",
        "Learn a routine called clean up": "clean up", "I want you to learn a new routine": "", "Can you learn a new routine called study time, please?": "study time", "Okay, new routine called OBS": "OBS", "Let me teach you my podcast routine": "podcast",
        "Let me teach you stream mode": "stream mode", "I'm going to teach you a new routine": "", "I'm gonna teach you a macro called end of day": "end of day", "Make a new routine called game night": "game night", "Let's make a new routine": "",
        "Create a routine": "", "Let me teach you a routine for the podcast": "podcast", "Start a new routine called deep work": "deep work", "Teach you a new routine called rise and shine": "rise and shine", "Let me teach you another routine": "",
        "New routine by voice": "", "Let me tell you the steps of a new routine called wrap up": "wrap up", "Let me teach you the routine called start stream": "start stream", "New routine, it's called Friday": "Friday", "Let me teach you a routine, it's called lights out": "lights out"}.items():
    got = begins(raw); ok(raw, got == dict(name=name), got)
    ok("    and it is not for teach.py or lesson.py", not teach.WATCH.fullmatch(key(raw)) and not any(r.fullmatch(key(raw)) for r in lesson.MAKE + lesson.PLAY))
for raw in ("Watch me do this", "Watch me do this: send the weekly report to Sam", "Let me show you how to file an invoice", "Let me teach you how to file an invoice", "Let me teach you how I do this", "Learn how I do this", "Learn this from me", "Learn from me",
            "I'll show you how I do it once", "Make a lesson out of that", "Record a lesson from this", "When I say stream mode, open OBS and mute Discord", "Make a routine called stream mode that opens OBS", "New routine called stream mode: open OBS, open Discord",
            "New routine: open OBS and mute Discord", "New routine: mute Discord", "Make a new routine called stream mode with OBS and Discord", "Let me teach you a routine called", "Let me teach you a routine called the", "How do I make a new routine?", "Do you know a routine for my back?",
            "What is a routine?", "Run my morning routine", "Start the morning routine", "Start stream mode", "Delete the routine stream mode", "Teach me French", "Teach me a new routine", "Let me teach you something", "Let me teach you chess", "Learn Spanish with me", "Play a new routine by Bo Burnham",
            "Search for a new workout routine", "Write a new routine in Python", "Open the routines page", "Add mute Discord to stream mode", "Remember what I just did as morning check", "Create a routine called stream mode, open OBS and then start the recording", "Find a skincare routine called glass skin",
            "Make a new page called routine", "Tell Sam I have a new routine", "New tab", "New folder called routine", "Learn a new routine with me on YouTube tonight and tell me", "Let me teach you a routine called stop", "a routine", "",
            "Let me teach you a routine called open the first three windows and then close them", "What routines do I have", "Let me teach you how the routine works", "Teach Sam a new routine", "Show me a new routine", "Turn that into a routine", "Save that as a routine", "Start a routine check on the PC", "Is there a new routine"):
    got = begins(raw); ok(f"no lesson: {raw}", got is None, got)

print("-- what is about the lesson")
WORDS = {
    "done": ["done", "Okay, done.", "I'm done", "We're done", "all done", "finished", "that's it", "That's all.", "that was it", "that's everything", "that's the whole routine", "that was the last step", "finish the routine", "save the routine", "end the lesson", "stop the lesson", "no more steps", "I'm done teaching you",
             "I'm done with the routine", "okay that's it, thanks"],
    "undo": ["ignore that", "Ignore that one.", "scratch that", "no, scratch that", "forget that step", "that was wrong", "that was a mistake", "don't note that", "don't count that one", "leave that out", "take that step out again", "that doesn't count", "strike that", "forget that one", "that was not a step",
             "ignore the last one", "take off the last step", "remove that step", "undo the last step", "take the last step off", "skip that step"],
    "told": ["what do you have so far", "What have you got so far?", "what have you noted", "what are the steps so far", "read me the steps", "read the steps back to me", "tell me the routine so far", "what's in the routine", "how many steps do you have", "which steps have you got so far", "where are we with the routine"],
    "drop": ["never mind the routine", "Forget the routine.", "forget about this routine", "cancel the lesson", "cancel this routine", "throw the routine away", "don't save the routine", "scrap that routine", "forget the whole thing", "never mind the whole thing"],
    "keep": ["note it anyway", "add that too", "make that a step", "count that as a step", "that's a step too", "keep that one as well", "make that the next step"]}
for act, all_ in WORDS.items():
    for raw in all_:
        got = said(on("open OBS", "open Discord"), raw); ok(f"{act}: {raw}", (got or {}).get("act") == act, got)
for raw, act, name in (("save it as podcast setup", "done", "podcast setup"), ("Save that as Podcast Setup.", "done", "Podcast Setup"), ("okay, save it as stream mode please", "done", "stream mode"), ("save the routine as podcast setup", "done", "podcast setup"), ("done, call it podcast setup", "done", "podcast setup"),
                       ("That's it, save it as Friday show", "done", "Friday show"), ("I'm done, save it under podcast setup", "done", "podcast setup"), ("call it podcast setup", "name", "podcast setup"), ("name it morning check", "name", "morning check"), ("it's called game night", "name", "game night"),
                       ("call the routine deep work", "name", "deep work"), ("this routine is called deep work", "name", "deep work"), ("the name is deep work", "name", "deep work"), ("done and call it wrap up", "done", "wrap up"), ("store it as my morning routine", "done", "morning")):
    got = said(on("open OBS"), raw); ok(raw, got == dict(act=act, name=name), got)
for raw, what in (("Just note it, don't do it: open Twitch", "open Twitch"), ("Just note it, don't do it yet, open Twitch.", "open Twitch"), ("Don't do it, just note it: type Hello, World! in the chat", "type Hello, World! in the chat"), ("Only note this, don't run it: start the recording", "start the recording"),
                  ("Just note it: go live", "go live"), ("Note it but don't do it: go live", "go live"), ("Open Twitch, but don't do it, just note it", "Open Twitch"), ("Go live, just note it", "Go live"), ("Add a step: mute Discord", "mute Discord"), ("Add another step without doing it: mute Discord", "mute Discord"),
                  ("Note the next step: and then mute Discord", "mute Discord"), ("Add mute Discord as a step", "mute Discord"), ("Okay, just write it down, don't do it: open Twitch", "open Twitch"), ("just note it don't do it open twitch", "open twitch"), ("Don\u2019t do it, just note: open Twitch", "open Twitch"),
                  ("Just note it, don't do it", "")):
    got = said(on("open OBS"), raw); ok(raw, got == dict(act="only", what=what), got)

ORDINARY = ("open OBS", "stop", "stop the music", "stop recording", "end the call", "pause", "next", "skip", "skip that", "skip this one", "go on", "go back", "continue", "never mind", "forget it", "cancel", "cancel that", "undo that", "undo", "delete that", "delete the last one", "delete the last email", "remove that",
            "take that off the list", "save", "save it", "save this", "save it as budget.xlsx", "save it as a draft", "save it as a PDF", "save it as budget in my documents", "save the file as budget", "save the page as a bookmark", "call Sam", "call that number", "call him", "call it a day", "name the file budget", "name that song",
            "rename the file to done", "done with the mail, open the next one", "is it done", "are you done", "tell me when it's done", "tell Sam I'm done", "mark it as done", "press done", "click done", "what's on the screen", "what is this", "what time is it", "read it to me", "read that back", "what did Sam write",
            "how many people are in the chat", "note that the meeting is on Tuesday", "just note that I need milk", "write down that Sam called", "make a note: buy milk", "add milk to the list", "add a step to stream mode: mute Discord", "add that song to my playlist", "remember that my dog is called Biscuit",
            "finish the song", "end", "start over", "that's it for the video, close it", "that's the one", "that's all I know", "write: I'm done", "type that's it", "type done", "never mind the volume", "forget the music", "drop the file there", "leave it", "keep it", "keep going", "it's called a day", "one more", "podcast setup",
            "send Sam a message saying don't do it, just note it", "wait", "close it", "no", "yes", "run stream mode", "ignore that email", "ignore that person", "that was wrong of him", "scratch that itch", "what do you have so far on the budget", "")
for raw in ORDINARY:
    got = said(on("open OBS", "open Discord"), raw); ok(f"a request: {raw}", got is None, got)
for raw in ("save it as budget", "call it budget", "it's called Wonderwall"):
    got = said(on("open Word", name="report"), raw); ok(f"it has a name, so this is about a file or a song: {raw}", got is None, got)
ok("but the routine can still get another", said(on("open Word", name="report"), "call the routine weekly report") == dict(act="name", name="weekly report") and said(on("open Word", name="report"), "save it as report") == dict(act="done", name="report"))
ok("before the first step there is nothing to save", said(on(), "save it as budget") is None)
ok("no lesson: nothing is taken", not any(Lesson().take(key(x), x) for all_ in WORDS.values() for x in all_))

print("-- asked for a name")
for raw, want in (("podcast setup", dict(act="done", name="podcast setup")), ("Podcast Setup.", dict(act="done", name="Podcast Setup")), ("call it podcast setup", dict(act="done", name="podcast setup")), ("morning", dict(act="done", name="morning")), ("never mind", dict(act="drop")), ("don't save it", dict(act="drop")),
                  ("wait, one more step", dict(act="more")), ("I'm not done yet", dict(act="more")), ("what do you have so far", dict(act="told")), ("open Spotify", None), ("what time is it", None), ("next song", None), ("yes", None), ("stop", None), ("louder", None), ("play some music", None), ("volume up", None), ("hmm", None),
                  ("what can I call it?", None), ("mute Discord", None), ("turn it down", None)):
    got = said(on("open OBS", asks=True), raw); ok(f"name? {raw}", got == want, got)
ok("much later bare words are no name", said(on("open OBS", asks=True), "podcast setup", time.time() + 200) is None)

print("-- what is a step")
for raw, result, want, why in (
        ("open OBS", DONE, True, ""), ("open OBS", dict(status="failed"), False, "did not work"), ("open OBS", dict(status="stopped"), False, ""), ("open OBS", dict(status="unproven"), False, "note it anyway"), ("open OBS", dict(status="error"), False, "did not work"), ("open OBS", None, False, "did not work"),
        ("what time is it", dict(status="answer", say="Nine."), False, ""), ("click 14", dict(status="done", steps=[dict(do="numbers", act="press")]), False, "name of the button"), ("click it", dict(status="done", steps=[dict(do="numbers", act="press")]), False, "name of the button"), ("click forty seven", DONE, False, "name of the button"),
        ("show numbers", dict(status="done", steps=[dict(do="numbers", act="show")]), True, ""), ("type my password hunter2", DONE, False, "never keep"), ("write 4111 1111 1111 1111 in the box", DONE, False, "never keep"), ("open my password manager", DONE, True, ""), ("no, the other one", DONE, False, "whole step"), ("try again", DONE, False, "whole step"),
        ("undo that", DONE, False, "take off the last step"), ("run stream mode", dict(status="done", steps=[dict(do="habit", act="run")]), True, ""), ("add mute Discord to stream mode", dict(status="done", steps=[dict(do="habit", act="add")]), False, ""), ("watch me do this", dict(status="done", steps=[dict(do="teach")]), False, ""),
        ("write " + "a long story " * 40, DONE, False, "too long"), ("start podcast setup", DONE, False, "itself"), ("ignore that", DONE, False, ""), ("let me teach you a routine called x ray", DONE, False, ""), ("", DONE, False, ""), ("next song", DONE, True, "")):
    x = on(name="podcast setup"); got = x.add(raw, result); ok(f"{raw[:50]} ({(result or {}).get('status')})", got is want and len(x.steps()) == want and (why in x.why if why else not x.why), (got, x.why))
for raw, want in (("Okay, and then open Twitch", "open Twitch"), ("First, open OBS.", "open OBS."), ("The first step is open OBS", "open OBS"), ("Step two: mute Discord", "mute Discord"), ("next tab", "next tab"), ("Hey Terp, please open OBS", "open OBS"), ("Now, go to twitch.tv", "go to twitch.tv"), ("Type So what?", "Type So what?"), ("so", "so")):
    x = on(); x.add(raw, DONE); ok(f"noted as: {want}", x.steps() == [want], x.steps())
x = on(*[f"open page number {n} of it" for n in range(25)]); ok("25 steps and no more", len(x.steps()) == 25 and not x.add("open OBS", DONE) and "room for 25" in x.why)

print("-- whole lessons")


def whole(*talk):
    """What he says, with what comes of it; None where it has to be about the lesson. Gives the lesson and all that was said to him."""
    x, heard = Lesson(), []
    for raw, result in talk:
        if not x.open():
            got = begins(raw); heard.append(x.begin(got["name"]) if got else "?")
        elif got := said(x, raw):
            heard.append(x.do(got) if result is None else f"?? {raw}")
        else:
            x.add(raw, result); heard.append(x.why if result is not None else f"?? {raw}")
        if x.state:
            before = x.steps(), x.state; x.add(raw, DONE if result is None else {}) if result is None else 0        # the host reports its own words about the lesson as finished requests too
            assert (x.steps(), x.state) == before, raw
    return x, heard


x, heard = whole(("Let me teach you a routine called Podcast Setup", None), ("Open OBS", DONE), ("What time is it?", dict(status="answer")), ("Then mute Discord", DONE), ("Open the wrong page", DONE), ("Ignore that", None), ("Just note it, don't do it: start the recording", None), ("What do you have so far?", None), ("Done", None))
ok("named at the start", (x.state, x.name, x.steps()) == ("ready", "Podcast Setup", ["Open OBS", "mute Discord", "start the recording"]), (x.state, x.name, x.steps()))
ok("  it was read back", "has 3 steps. One, Open OBS. Two, mute Discord. Three, start the recording." in heard[-2], heard[-2])
ok("  nothing unexpected was said", not any(h.startswith("?") for h in heard) and heard[2] == "" and "Took off: Open the wrong page" in heard[5], heard)
x, heard = whole(("Learn a new routine", None), ("Open OBS", DONE), ("Open Twitch", dict(status="failed")), ("Ignore that", None), ("Open Twitch", DONE), ("Save it as podcast setup", None))
ok("named at the end, and what failed is not in it", (x.state, x.name, x.steps()) == ("ready", "podcast setup", ["Open OBS", "Open Twitch"]), (x.state, x.name, x.steps()))
ok("  'ignore that' after a failure left the step before alone", "was not noted" in heard[3], heard[3])
x, heard = whole(("New routine", None), ("Open OBS", DONE), ("That's it", None), ("Wait, one more", None), ("Mute Discord", DONE), ("Done", None), ("Game night", None))
ok("asked for a name, then one more step", (x.state, x.name, x.steps()) == ("ready", "Game night", ["Open OBS", "Mute Discord"]) and "What should I call it" in heard[2], (x.state, x.name, x.steps(), heard))
x, heard = whole(("New routine", None), ("What's the weather?", dict(status="answer")), ("Make that a step", None), ("Send it off", dict(status="unproven")), ("Note it anyway", None), ("done, call it morning", None))
ok("a question is a step when he says so", (x.state, x.name, x.steps()) == ("ready", "morning", ["What's the weather?", "Send it off"]), (x.steps(), heard))
x, heard = whole(("New routine", None), ("Click 14", dict(status="done", steps=[dict(do="numbers", act="press")])), ("Note it anyway", None)); ok("a number is no step even then", not x.steps() and "nothing to note" in heard[-1], heard)
x, heard = whole(("Let me teach you a routine", None), ("Open OBS", DONE), ("Never mind the routine", None)); ok("dropped", not x.state and not x.steps() and "forgot" in heard[-1])
x, heard = whole(("New routine", None), ("Done", None)); ok("nothing in it: nothing is saved", not x.state and "nothing is saved" in heard[-1])
x, heard = whole(("New routine", None), ("Start focus", DONE), ("Save it as focus", None), ("deep work", None)); ok("it cannot start itself, so it needs another name", (x.state, x.name) == ("ready", "deep work") and "another name" in heard[2], (x.state, x.name, heard))
x.ask("That is taken."); ok("habits.py would not have the name: the steps stay", x.state == "asks" and x.steps() == ["Start focus"] and said(x, "quiet hour") == dict(act="done", name="quiet hour"))
x = on("open OBS"); ok("'ignore that' twice takes one off, 'the last step' the next", x.undo(False) == "open OBS" and x.undo(False) == "" and on("a b", "c d").undo() == "c d")

print("-- also said like this")
for raw, name in {"Okay, let's create a new routine called Work Day, I'll tell you the steps": "Work Day", "Teach you a new routine please, call it focus time": "focus time", "New routine, I'll give you the steps one by one": "",
                  "Can we set up a new routine together?": "", "I have a new routine for you to learn": "", "I've got a new routine for you, it's called Lights Out": "Lights Out", "Could you learn a routine for me, it's called Closing Time": "Closing Time"}.items():
    ok(raw, begins(raw) == dict(name=name), begins(raw))
for act, all_ in {"done": ["we're done here, thanks", "That's everything, you can save it", "done, save it", "that's it, now save the routine"], "drop": ["never mind, forget the whole thing", "no, cancel the lesson"], "undo": ["not that one, remove that step", "no, not that, scratch that"], "told": ["what are the steps up to now"],
                  "name": ["let's call this routine work day"], "only": ["only write the steps down, don't do them"]}.items():
    for raw in all_:
        got = said(on("open OBS", "open Discord"), raw); ok(f"{act}: {raw}", (got or {}).get("act") == act, got)
for act, all_ in {"done": ["there are no more steps", "okay, there's no more steps", "those were all the steps"], "drop": ["stop the lesson and don't save anything", "end the lesson without saving it", "actually never mind, throw it all away"],
                  "undo": ["take that back", "oops, take that back", "no, take that step back", "no, that last one was a mistake", "leave that last step out", "take that last one off"], "told": ["go over the steps again", "go through the steps with me", "read me the steps again"],
                  "only": ["from now on just write the steps down without doing them"], "name": ["give the routine the name laundry day", "the name of the routine is laundry day", "I want to call the routine laundry day"]}.items():
    for raw in all_:
        got = said(on("open OBS", "open Discord", name="show"), raw); ok(f"{act}: {raw}", (got or {}).get("act") == act and (act != "name" or got["name"] == "laundry day"), got)
ok("without a name yet it gets one", said(on("open OBS"), "give it the name Laundry Day") == dict(act="name", name="Laundry Day"))
for raw in ("take that picture back to full size", "take it back", "take that back to the first page", "throw it all away", "go over to the next tab", "go through the steps in the guide", "go over the steps of the recipe again", "stop the recording and don't save it", "don't save anything", "give it the name budget", "give Sam the name of the hotel", "there are no more tickets", "that last one was great", "write it down without looking"):
    got = said(on("open OBS", name="show"), raw); ok(f"a request: {raw}", got is None, got)
for raw in ("I have a new routine", "I have a new routine for Sam", "I have a workout routine for you to read", "Can we set up a new meeting together", "Could you learn a song for me", "Can we make a routine check on Monday"):
    ok(f"no lesson: {raw}", begins(raw) is None, begins(raw))
for raw in ("call it a night", "call it off", "let's call it off", "let's call Sam", "save it", "not that one", "never mind that", "that's everything I need from the store", "write the steps down", "we're done here, close Word", "done, save it as a PDF", "that's all, call Sam"):
    got = said(on("open OBS"), raw); ok(f"a request: {raw}", got is None, got)
x = on(); x.add("Open the chat", dict(status="failed")); got = x.do(said(x, "only write the steps down, don't do them")); ok("'the steps' does not note the one that failed", not x.steps() and "each step" in got, got)
x = on("open OBS"); x.add("message Sam", dict(status="ask")); had = x.why; got = x.add("Sam Lee", DONE); ok("the answer to a question is no step", had == "" and not got and "answer" in x.why and x.steps() == ["open OBS"] and x.add("Sam Lee", DONE), (had, x.why, x.steps()))
x = on("open OBS"); x.add("message Sam", dict(status="ask")); ok("but a whole step after a question is one", x.add("open the chat with Sam Lee", DONE), x.why)
x = on("open OBS"); ok("'stop' is no step", not x.add("stop", DONE) and not x.why and x.add("stop the recording", DONE), x.steps())
x = on("open OBS", name="one"); got = x.begin("two"); ok("a second lesson does not wipe the first", (x.name, x.steps()) == ("one", ["open OBS"]) and "still noting one, with 1 step." in got, got)
x = on(name="one"); x.begin("two"); ok("one with nothing in it gives way", x.name == "two" and not x.steps())
ok("asking what is left on a timer is no step", not on().add("how long is left on the timer", dict(status="done", steps=[dict(do="habit", act="timers", what="")])))

print("-- time")
x = Lesson(); x.begin("x ray", now=1000); ok("14 minutes later it still goes on", x.add("open OBS", DONE, now=1000 + 14 * 60) and x.open(now=1000 + 28 * 60))
ok("15 minutes without a step end it", not x.open(now=1000 + 30 * 60) and not x.steps() and not x.add("open Discord", DONE, now=1000 + 30 * 60) and x.take("done", "Done", now=1000 + 30 * 60) is None)
t = time.perf_counter(); x = on("open OBS")
for word in ("done", "type", "just note it", "that's all", "please", "a b,", "new routine", "forget", "password"):
    long = " ".join([word] * 1000); said(x, long); begins(long); x.bad(long); x.only(long[:5000]); x.add(long, DONE)
took = time.perf_counter() - t; ok("long sentences cost nothing", took < 1.5, f"{took:.2f} s")

print(f"{count[0]}/{count[1]}")
sys.exit(count[0] != count[1])
