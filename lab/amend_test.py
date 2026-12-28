"""Changing a routine by voice: which sentences are understood, which are left alone, and what the steps are afterwards. No window, no model.

    python lab/amend_test.py
"""
from here import LAB, ROOT
import sys, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import amend, words

count = [0, 0]
MODE = ["open OBS", "open Discord", "turn the volume to 30", "open Twitch"]
ALL = {"stream mode": MODE, "Morning Check": ["open Gmail", "read my new mail", "open my calendar"], "gaming": ["open Steam", "mute Discord", "open Discord"],
       "notes": ["open Notepad", "type hello"], "party mode": ["turn on the lights", "play some music"], "send update": ["message {who}", "say {topic} is ready"], "wind down": ["close OBS and Twitch"]}


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name[:90]:90}", "" if good else note)


def quick(text, recent=""):
    return amend.quick(" ".join(words.clean(text)), ALL, text, recent)


def is_(text, act, name="stream mode", recent="", **want):
    got = quick(text, recent)
    ok(text, got == dict(act=act, name=name, **want), got)


def becomes(text, *steps, name="stream mode", recent=""):
    got = quick(text, recent)
    try: new = got and got["name"] == name and amend.apply(ALL[name], got)
    except ValueError as e: new = str(e)
    ok(text, new == list(steps), f"{got} -> {new}")


O, D, V, T = MODE
print("-- put in")
becomes("Add mute Discord to stream mode.", O, D, V, T, "mute Discord")
becomes("Hey, can you please add open Spotify to my stream mode routine?", O, D, V, T, "open Spotify")
becomes("Add open Spotify to stream mode after the OBS step", O, "open Spotify", D, V, T)
becomes("Add open Spotify after the OBS step in stream mode", O, "open Spotify", D, V, T)
becomes("In stream mode, add open Spotify before step two", O, "open Spotify", D, V, T)
becomes("In stream mode, after step two, add open Spotify", O, D, "open Spotify", V, T)
becomes("After the Discord step in stream mode add open Spotify", O, D, "open Spotify", V, T)
becomes("Insert set the volume to 45% before the last step of stream mode", O, D, V, "set the volume to 45%", T)
becomes("Add start the recording to the end of stream mode", O, D, V, T, "start the recording")
becomes("Add close Chrome to the beginning of stream mode", "close Chrome", O, D, V, T)
becomes("Add close Chrome at the start of stream mode", "close Chrome", O, D, V, T)
becomes("Put close Chrome before opening OBS in stream mode", "close Chrome", O, D, V, T)
becomes("Add close Chrome as the first step of stream mode", "close Chrome", O, D, V, T)
becomes("Add close Chrome to stream mode as step 3", O, D, "close Chrome", V, T)
becomes("Add a step to stream mode that opens Spotify", O, D, V, T, "open Spotify")
becomes("Add a step to stream mode: Lights Off", O, D, V, T, "Lights Off")
becomes("Add a step after step two in stream mode that mutes Discord", O, D, "mute Discord", V, T)
becomes("Add a new step to open Spotify to stream mode", O, D, V, T, "open Spotify")
becomes("Insert open Spotify between step 2 and 3 of stream mode", O, D, "open Spotify", V, T)
becomes("Add open Spotify and mute Discord to stream mode", O, D, V, T, "open Spotify", "mute Discord")
becomes("Add open Spotify, start the recording and mute Discord to stream mode", O, D, V, T, "open Spotify", "start the recording", "mute Discord")
becomes("Add search for salt and pepper to stream mode", O, D, V, T, "search for salt and pepper")
becomes("Add write Hello, World and Good Night to stream mode", O, D, V, T, "write Hello, World and Good Night")
becomes('Add "open C:/Work/My Files" to stream mode', O, D, V, T, "open C:/Work/My Files")
becomes("Add 'open McAfee' to stream mode", O, D, V, T, "open McAfee")
becomes("add open Notepad++ to stream mode", O, D, V, T, "open Notepad++")
becomes("Add go to #general in Discord to stream mode", O, D, V, T, "go to #general in Discord")
becomes("Add open Müller’s Café page to stream mode", O, D, V, T, "open Müller’s Café page")
becomes("Put open Spotify first in stream mode", "open Spotify", O, D, V, T)
becomes("Put open Spotify last in stream mode", O, D, V, T, "open Spotify")
becomes("Add play some jazz and then dim the lights to stream mode", O, D, V, T, "play some jazz", "dim the lights")
becomes("Stream mode should also open Spotify", O, D, V, T, "open Spotify")
becomes("Add run morning check to stream mode", O, D, V, T, "run morning check")
becomes("Add wait 10 seconds to stream mode after opening Twitch", O, D, V, T, "wait 10 seconds")
becomes("Add open Slack to the notes routine", "open Notepad", "type hello", "open Slack", name="notes")
becomes("add open Spotify after step two", O, D, "open Spotify", V, T, recent="stream mode")
becomes("Add open Spotify to the routine", O, D, V, T, "open Spotify", recent="stream mode")
becomes("Add a step that opens Spotify", O, D, V, T, "open Spotify", recent="stream mode")

print("-- move and swap")
becomes("Move step 3 before step 1 in stream mode", V, O, D, T)
becomes("Move the Twitch step to the top of stream mode", T, O, D, V)
becomes("In stream mode move the first step to the end", D, V, T, O)
becomes("Move the OBS step after the Discord step in stream mode", D, O, V, T)
becomes("Move step one to position three in stream mode", D, V, O, T)
becomes("Move the volume step up in stream mode", O, V, D, T)
becomes("Move step two down one in stream mode", O, V, D, T)
becomes("Make the Twitch step the first step in stream mode", T, O, D, V)
becomes("Put Discord before OBS in stream mode", D, O, V, T)
becomes("Move step one to the end", D, V, T, O, recent="stream mode")
becomes("Move stream mode's last step to the start", T, O, D, V)
becomes("Swap step two and three in stream mode", O, V, D, T)
becomes("Swap steps 2 and 3 of stream mode", O, V, D, T)
becomes("Swap the first and the last step of stream mode", T, D, V, O)
becomes("Swap OBS and Discord in stream mode", D, O, V, T)
becomes("Switch step one and step two around", D, O, V, T, recent="stream mode")
becomes("Swap the first two steps in stream mode", D, O, V, T)

print("-- replace")
becomes("Replace step 2 with open Kick in stream mode", O, "open Kick", V, T)
becomes("Change step two of stream mode to open Kick", O, "open Kick", V, T)
becomes("In stream mode, change the Twitch step to open Kick instead", O, D, V, "open Kick")
becomes("Change open Twitch to open Kick in stream mode", O, D, V, "open Kick")
becomes("Replace Twitch with Kick in stream mode", O, D, V, "open Kick")
becomes("Replace 30 with 45 in stream mode", O, D, "turn the volume to 45", T)
becomes("Change stream mode's second step to open Slack", O, "open Slack", V, T)
becomes("Make step two of stream mode open Kick", O, "open Kick", V, T)
becomes("replace the last step with open Kick and mute Discord", O, D, V, "open Kick", "mute Discord", recent="stream mode")
becomes("Swap Twitch for Kick in stream mode", O, D, V, "open Kick")

print("-- take out")
becomes("Remove the OBS step from stream mode", D, V, T)
becomes("Take OBS out of stream mode", D, V, T)
becomes("Remove step two from stream mode, please", O, V, T)
becomes("Delete the last step of stream mode", O, D, V)
becomes("Drop the second to last step from stream mode", O, D, T)
becomes("Get rid of the step that opens Twitch in stream mode", O, D, V)
becomes("Remove open Discord from gaming", "open Steam", "mute Discord", name="gaming")
becomes("Take the second Discord step out of gaming", "open Steam", "mute Discord", name="gaming")
becomes("Remove step 3", O, D, T, recent="stream mode")
becomes("take step to out of stream mode", O, V, T)

print("-- he corrects himself")
becomes("Add open Slack, no sorry, open Teams to the end of stream mode", O, D, V, T, "open Teams")
becomes("add open Slack no wait open Teams to stream mode", O, D, V, T, "open Teams")
becomes("Add open Slack, no, Teams to stream mode", O, D, V, T, "open Teams")
becomes("Add open Slack, no, open Teams, no, open Zoom to stream mode", O, D, V, T, "open Zoom")
becomes("Add open Slack, scratch that, add open Teams to stream mode", O, D, V, T, "open Teams")
becomes("Add open Slack to gaming, I mean stream mode", O, D, V, T, "open Slack")
becomes("Remove step two from stream mode, no wait, step three", O, D, T)
becomes("remove step two no sorry three from stream mode", O, D, T)
becomes("Remove the OBS step, I mean the Discord step, from stream mode", O, V, T)
becomes("Remove step two from stream mode, no, remove step one", D, V, T)
becomes("Remove step nine, I mean step two", O, V, T, recent="stream mode")
becomes("Move step one after step two, I mean step three in stream mode", D, V, O, T)
becomes("Add open Slack after step two, no, before step two in stream mode", O, "open Slack", D, V, T)
becomes("Change step two of stream mode to open Kick, no, to open Slack", O, "open Slack", V, T)
becomes("Add turn the volume to 40, no, 50 to stream mode", O, D, V, T, "turn the volume to 50")
is_("Rename stream mode to go home, no wait, go online", "rename", new="go online")
becomes("Um, can you uh remove the the Twitch step from stream mode", O, D, V)
becomes("Add open Slack and wait ten seconds to stream mode", O, D, V, T, "open Slack", "wait ten seconds")
becomes("Add say sorry to stream mode", O, D, V, T, "say sorry")
becomes("Add turn on do not disturb to stream mode", O, D, V, T, "turn on do not disturb")
for x in """add open Slack to stream mode, never mind|add open Slack to stream mode, no don't|add open Slack to stream mode, wait|remove step two from stream mode, scratch that|remove step two from stream mode no|remove step three, not step two, from stream mode
replace step two in stream mode with open Paint. Do not do that.|rename stream mode to work, do not do it|replace step two in stream mode with open Paint, dont do that
add open Slack not Teams to stream mode|add open Microsoft Word, no, Excel to stream mode|add open Slack after step two, no wait, open Teams to stream mode|rename stream mode to big show no wait podcast|copy stream mode as late show, no, early show|add tell Sam sorry, running late to stream mode
add tell Sam no worries to stream mode|delete, I mean, don't delete step two from stream mode|add open Slack instead of Discord to stream mode|remove step two from stream mode, wait, I'm not sure|add turn the lights off, I mean on to stream mode""".replace("\n", "|").split("|"):
    ok("not certain: " + x, quick(x) is None, quick(x))

print("-- said the other way round")
becomes("Stream mode should also open Slack at the start", "open Slack", O, D, V, T)
becomes("Stream mode should also open Slack after the OBS step", O, "open Slack", D, V, T)
becomes("In stream mode Twitch should come before Discord", O, T, D, V)
becomes("In stream mode the OBS step should be last", D, V, T, O)
becomes("In stream mode, instead of open Twitch, open Kick", O, D, V, "open Kick")
becomes("In stream mode open Kick instead of Twitch", O, D, V, "open Kick")
becomes("Stream mode should turn the volume to 50 instead of 30", O, D, "turn the volume to 50", T)
becomes("I don't want Discord in stream mode anymore", O, V, T)
becomes("Stream mode doesn't need the Twitch step any more, take it out", O, D, V)
becomes("Stream mode no longer needs the OBS step", D, V, T)
is_("Which steps does stream mode have again?", "tell")
is_("Tell me what's in stream mode", "tell")
for x in "stream mode doesn't open Discord anymore|stream mode no longer opens Twitch|stream mode doesn't work anymore|stream mode doesn't need Discord|stream mode should also open Slack at nine|I don't want anything in stream mode anymore|Twitch should come before Discord|open Kick instead of Twitch|in stream mode open Slack instead of Spotify|in stream mode mute Slack instead of Twitch".split("|"):
    ok("left alone: " + x, quick(x) is None, quick(x))

print("-- names, copies, reading")
is_("Rename stream mode to Go Live", "rename", new="Go Live")
is_("Rename my notes routine to Scratch Pad", "rename", "notes", new="Scratch Pad")
is_("Rename the routine called gaming to Game Night", "rename", "gaming", new="Game Night")
is_("Call stream mode Go Live from now on", "rename", new="Go Live")
is_("Change the name of stream mode to Go Live", "rename", new="Go Live")
is_("Rename this routine to Go Live", "rename", recent="stream mode", new="Go Live")
is_("Copy stream mode as Night Stream", "copy", new="Night Stream")
is_("Make a copy of stream mode called Night Stream", "copy", new="Night Stream")
is_("Duplicate Morning Check and call it Evening Check", "copy", "Morning Check", new="Evening Check")
for x in ("What's in stream mode?", "What does stream mode do?", "Read me the steps of stream mode", "What are the steps in stream mode?", "How many steps does stream mode have?", "Read stream mode out loud", "What's step two of stream mode?", "What's stream mode's last step?", "List stream mode's steps"):
    is_(x, "tell")
is_("what is in the notes routine", "tell", "notes")
is_("Read me the steps of this routine", "tell", recent="stream mode")

print("-- two steps fit")
w = quick("Remove the Discord step from gaming")
ok("asks which one", w and w["act"] == "which" and w["choices"] == [1, 2] and w["say"] == "Which one do you mean: step 2, mute Discord, or step 3, open Discord?", w)
ok("each choice is a finished edit", amend.apply(ALL["gaming"], w["edits"][1]) == ["open Steam", "mute Discord"])
for said, n in (("step three", 1), ("the second one", 1), ("the first one please", 0), ("the mute one", 0), ("open discord", 1), ("i mean step 2", 0), ("the last one", 1), ("three", 1)):
    ok(f"answer: {said}", amend.pick(w, said) == w["edits"][n], amend.pick(w, said))
for said in ("step one", "discord", "yes", "the fourth one", "never mind", "both"):
    ok(f"no answer: {said}", amend.pick(w, said) is None, amend.pick(w, said))
w = quick("Add open Spotify after the Discord step in gaming")
ok("a place that fits twice", w and w["act"] == "which" and [x["at"] for x in w["edits"]] == [2, 3], w)
w = quick("Move step one after the Discord step in gaming")
ok("moved behind one of two", w and [amend.apply(ALL["gaming"], x) for x in w["edits"]] == [["mute Discord", "open Steam", "open Discord"], ["mute Discord", "open Discord", "open Steam"]], w)
w = quick("Swap step one and the Discord step in gaming")
ok("swapped with one of two", w and [x["to"] for x in w["edits"]] == [1, 2], w)

print("-- whole sentences about it")
is_("I'd like stream mode to finish with dim the lights", "insert", at=4, steps=["dim the lights"])
is_("Stream mode should start with open Slack", "insert", at=0, steps=["open Slack"])
is_("Stream mode should start with open Twitch", "move", step=3, to=0)
is_("Tack lock the PC onto the end of stream mode", "insert", at=4, steps=["lock the PC"])
is_("Add a new second step to stream mode: open Slack", "insert", at=1, steps=["open Slack"])
is_("In stream mode, do the Discord step first", "move", step=1, to=0)
is_("Move the last step of stream mode up to second place", "move", step=3, to=1)
is_("Make steps two and three of stream mode trade places", "swap", step=1, to=2)
is_("Stream mode has OBS and Discord the wrong way round, swap them", "swap", step=0, to=1)
is_("Step two of stream mode should be open Slack instead", "replace", step=1, steps=["open Slack"])
is_("For the last step of stream mode, use open YouTube instead", "replace", step=3, steps=["open YouTube"])
is_("Swap out open Twitch for open Kick in stream mode", "replace", step=3, steps=["open Kick"])
is_("Leave out step four of stream mode from now on", "remove", step=3)
is_("I want to rename stream mode to go live", "rename", new="go live")
is_("Give stream mode a new name, Showtime", "rename", new="Showtime")
is_("From now on stream mode is called Showtime", "rename", new="Showtime")
is_("Make another routine just like stream mode and name it Late Night", "copy", new="Late Night")
is_("Copy stream mode to late mode", "copy", new="late mode")
is_("Go through the steps of stream mode for me", "tell")
is_("How many steps are in stream mode and what are they?", "tell")
for x in ("Stream mode should end with a bang", "Stream mode should start with open OBS", "Stream mode should start with open Slack at nine", "Tack a photo onto the end of my essay", "Tack a line onto the end of my notes", "In stream mode do the dishes first",
          "Add a new second step to stream mode", "Stream mode has OBS and Discord the wrong way round", "Step two of stream mode should be faster", "Step two of stream mode should be open by now", "Swap out open OBS for open Twitch in stream mode", "Leave out step four of stream mode today",
          "Give stream mode a new name", "Give stream mode a new name that is shorter", "Stream mode is called showtime", "I want to change stream mode", "Copy stream mode to my notes", "Copy stream mode to the desktop", "Go through stream mode", "Run through the steps of stream mode", "Make a routine like stream mode"):
    ok("left alone: " + x, quick(x) is None, quick(x))

print("-- left alone")
ALONE = """add milk to my shopping list|move the window to the left|remove the last paragraph|remove the last word|add a comment to this cell|swap the two columns|rename this file to report|rename the folder to stream mode|copy this to the clipboard|copy the last line
delete stream mode|stream mode|start stream mode|run stream mode|stop stream mode|do stream mode again|open stream mode|is stream mode on|how do I add a step to stream mode|why is OBS in stream mode|don't add OBS to stream mode
add Discord to stream mode|add milk to stream mode|add something to stream mode|add a step to stream mode|add open|add it to stream mode|remove Spotify from stream mode|remove everything from stream mode|remove it from stream mode|remove OBS from wind down
turn the volume down in stream mode|move the window to the left in stream mode|switch the lights and the music in party mode|move Discord to the front in stream mode|put some music on in party mode|take a screenshot in stream mode|play music in party mode
add call Sam to my notes|add open the door to my notes|remove the last line from my notes|rename notes to old notes|what's in my notes|read my notes|copy notes to the desktop|add buy bread to my notes|delete the last message from my notes
rename stream mode to something else|rename stream mode to stream mode|copy stream mode to the desktop|rename stream mode to go live and start it|rename stream mode to final.docx|call stream mode|what is stream mode|who made stream mode
remove step two|swap step two and three|move step one to the end|add open Spotify after step two|read me the steps|rename the routine to go live|add mute Discord to the routine|change step two to open Kick
add mute Discord to stream mode and start it|remove step two from stream mode and open Spotify|when I say stream mode open OBS|add mute Discord to stream mode at nine|every day at nine add open mail to stream mode|add open Spotify after the Chrome step to stream mode
add show notes to stream mode|add playing cards to party mode|add running shoes to stream mode|change stream mode|edit stream mode|make stream mode faster|stream mode should also open at nine|stream mode should also be quicker|replace OBS in stream mode
add open Spotify to stream mode in party mode|add open Spotify to stream mode and party mode|remove the third Discord step from gaming|type add mute Discord to stream mode|make sure step two opens in stream mode|replace step one with step two in stream mode
go on|skip|next|pause|add a new tab|insert a table with three rows|move the second slide to the end|make the first one bold|put the kettle on|swap Discord and Spotify|replace all commas with dots|change the first word to hello|take that out|undo the last step"""
for x in ALONE.replace("\n", "|").split("|"):
    ok(x, quick(x) is None, quick(x))
RECENT = """remove the last paragraph|move the window to the left|add milk to my shopping list|remove the last one|swap Discord and OBS|take OBS out of it|remove OBS|move Discord to the end|replace Twitch with Kick|remove the third step from the recipe|add salt after step two in my recipe|change step two to say mix the flour|add a step that says mix the flour|change step two to bold
go to step three|skip step two|do step three|next step|what is step two|go on from step three|add open Spotify|rename it to go live|read me the steps|remove the last message|try step two again|start with step two|undo the last step|mark step two as done|add a step|the next step is to open Spotify|do step three first"""
for x in RECENT.replace("\n", "|").split("|"):
    ok("(stream mode was the last one) " + x, quick(x, "stream mode") is None, quick(x, "stream mode"))
ok("no routines, nothing", amend.quick("remove step two from stream mode", {}) is None)
ok("a recent one that is gone", amend.quick("remove step two", ALL, recent="old mode") is None)
ok("without the raw text", amend.quick("add mute discord to stream mode", ALL)["steps"] == ["mute discord"])
ok("a raw text that is another one", amend.quick("add mute discord to stream mode", ALL, "something else")["steps"] == ["mute discord"])
BOTH = {"stream": ["open OBS"], "stream mode": MODE}
ok("the longer name counts", amend.quick("add mute discord to stream mode", BOTH)["name"] == "stream mode")
ok("and the short one by itself", amend.quick("remove step one from stream", BOTH)["name"] == "stream")

print("-- done or refused")
def refused(steps, edit, names=()):
    try: return amend.apply(steps, edit, names)
    except ValueError as e: return str(e)
for text, say in (("remove step nine from stream mode", "Stream mode has only 4 steps, so there is no step 9."), ("add open Spotify after step nine in stream mode", "Stream mode has only 4 steps, so I cannot put it there."),
                  ("remove the only step from wind down", None), ("remove step one from wind down", "That is its only step. Delete the routine instead."), ("move step one up in stream mode", "That is already the first step."),
                  ("move step four down in stream mode", "That is already the last step."), ("swap step one and seven in stream mode", "Stream mode has only 4 steps, so there is no step 7.")):
    e = quick(text); got = refused(ALL[e["name"]], e) if e else None
    ok(text, got == say, got)
e = quick("remove the discord step from gaming")
ok("a question is not carried out", refused(ALL["gaming"], e) == e["say"])
ok("no more than 25 steps", refused(["open OBS"] * 25, dict(act="insert", name="x", at=0, steps=["a"])) == "That would be 26 steps, and a routine can have 25.")
ok("a step that is too long", refused(MODE, dict(act="replace", name="x", step=0, steps=["type " + "a" * 300])) == "That is too long for one step.")
ok("a name that is taken", refused(MODE, quick("rename stream mode to Gaming"), ALL) == "There is already a routine called Gaming.")
ok("other capitals are a new name", refused(MODE, dict(act="rename", name="stream mode", new="Stream Mode"), ALL) == MODE)
ok("the old list stays as it was", MODE == [O, D, V, T] == ALL["stream mode"])
ok("read out", amend.told("stream mode", MODE[:3]) == "Stream mode has 3 steps. One, open OBS. Two, open Discord. Three, turn the volume to 30.", amend.told("stream mode", MODE[:3]))
ok("read out, one step", amend.told("go live", ["open OBS."]) == "Go live has one step: open OBS.")
ok("read out, with blanks", amend.told("x", ["message {who}", "open {it}"]) == "X has 2 steps. One, message who. Two, open something.")
ok("read out, many", "Twenty one, a." in amend.told("x", ["a"] * 25) and "Ten, a." in amend.told("x", ["a"] * 25))
t = time.perf_counter()
for x in ("add " + "open spotify after step two and " * 160 + "to stream mode", "add " + "before after the first step to " * 18 + "stream mode", "move " + "step two to " * 35 + "stream mode", "swap " + "the first and " * 35 + "last step in stream mode",
          "add " + "open Slack, no sorry, " * 28 + "open Teams to stream mode", "in stream mode " + "the um step " * 30 + "should come before step two", "in stream mode " + "open Slack instead " * 30 + "of Discord", "remove " + "the first no the " * 28 + "step from stream mode"):
    quick(x)
took = time.perf_counter() - t
ok("long sentences are quick", took < 1, f"{took:.2f} s")
print(f"{count[0]}/{count[1]}")
sys.exit(count[0] != count[1])
