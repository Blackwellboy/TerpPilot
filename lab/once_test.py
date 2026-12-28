"""A routine run differently just this once: which sentences are understood, and which are left to the model. No window, no model.

    python lab/once_test.py
"""
from here import ROOT
import sys, time
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import amend, course, once, words

count = [0, 0]
MODE = ["open OBS", "start the recording", "open Twitch", "mute Discord", "turn the volume to 30"]
ALL = {"stream mode": MODE, "Morning Check": ["open Gmail", "read my new mail", "open my calendar"], "focus": ["mute Discord", "close Steam", "play some music"], "notes": ["open Notepad", "type hello"],
       "work": ["open Slack", "open Outlook"], "call Sam": ["open Discord", "press the call button"], "start my day": ["open Gmail", "open Spotify"], "party mode": ["open Discord", "mute Discord", "open OBS and Spotify", "if it says Offline, open Twitch"]}


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name[:90]:90}", "" if good else note)


def clean(text): return " ".join(words.clean(text))


def does(texts, *steps, name="stream mode"):
    """steps as he counts them, from 1"""
    for text in texts.split("|"):
        got = once.quick(clean(text), ALL, text)
        ok(text, got and got["name"] == name and got["steps"] == [n - 1 for n in steps] and got["says"], got)
        new = amend.quick(clean(text), ALL, text)
        ok(f"   and it changes nothing: {text}", new is None, new)


def none(texts):
    for text in texts.split("|"):
        got = once.quick(clean(text), ALL, text)
        ok(f"none: {text}", got is None, got)


print("-- without")
does("Stream mode without Discord.|Start stream mode without Discord|Hey, can you start stream mode without Discord please?|Run my stream mode routine without the Discord step|stream mode without muting Discord|"
     "Stream mode but not Discord|start stream mode, but skip Discord|Start stream mode and skip the Discord step|stream mode except step four|Stream mode, everything except Discord|do everything in stream mode except Discord|"
     "All of stream mode except the Discord step|start stream mode but leave Discord out|just this once, stream mode without Discord|start stream mode without Discord this time|Stream mode without the fourth step|"
     "stream mode without the second to last step|stream mode minus Discord|start stream mode but don't mute Discord|stream mode without the Discord part|start stream mode again without Discord|without Discord, start stream mode|"
     "um start stream mode without the the Discord step", 1, 2, 3, 5)
does("stream mode but skip the Twitch step|stream mode without the step that opens Twitch|start stream mode without number three", 1, 2, 4, 5)
does("stream mode except step two|stream mode without the recording", 1, 3, 4, 5)
does("stream mode without Discord and Twitch|stream mode without steps three and four|start stream mode without step three and four|stream mode without the Twitch and Discord steps|start stream mode but skip steps three to four|stream mode without the third and fourth step|stream mode without Twitch or Discord", 1, 2, 5)
does("stream mode without the last two steps|start stream mode without the last couple of steps", 1, 2, 3)
does("stream mode without the last step", 1, 2, 3, 4)
print("-- from")
does("start stream mode from step three|start stream mode at step 3|Stream mode from the third step|start stream mode from the Twitch step|start with step three of stream mode|start from step 3 in stream mode|"
     "stream mode but start at step three|start stream mode and skip to step three|stream mode, go straight to the Twitch step|stream mode from Twitch on|start stream mode with step three|start stream mode and skip everything before step three|stream mode starting from step three", 3, 4, 5)
print("-- only")
does("only the first two steps of stream mode|just the first two steps of stream mode|run the first two steps of stream mode|stream mode but only the first two steps|Stream mode, just the first two steps|do only step one and two of stream mode|just do stream mode's first two steps|"
     "stream mode up to the recording|start stream mode up to step two|stream mode but stop after the recording|start stream mode and stop after step two|stream mode but stop before Twitch|start stream mode and skip everything after step two|just everything before step three of stream mode|start stream mode through step two", 1, 2)
does("just the OBS step of stream mode|only do the OBS step of stream mode|run step one of stream mode|do the first step of stream mode|in stream mode only do step one|just the OBS part of stream mode|start stream mode but only the OBS step", 1)
does("only steps two to four of stream mode|run steps two through four of stream mode|start stream mode from step two to step four|stream mode from step two to four|only steps 2, 3 and 4 of stream mode", 2, 3, 4)
does("only the last two steps of stream mode", 4, 5)
print("-- other names")
does("morning check without the calendar|Start the morning check without the calendar", 1, 2, name="Morning Check")
does("start focus without Discord|focus but skip step one", 2, 3, name="focus")
does("start my day without Spotify", 1, name="start my day")
does("run the notes routine without step two|start notes but skip step two", 1, name="notes")
does("call Sam without step one", 2, name="call Sam")
does("party mode without step two|start party mode without the second Discord step", 1, 3, 4, name="party mode")

does("stream mode without step one and without step two", 3, 4, 5)
print("-- left to the model")
none("stream mode only step one and not step two|only the OBS step and not the Twitch step of stream mode|stream mode only step one and without step two|only step one or two of stream mode|stream mode but skip step one and not step two")
none("stream mode|start stream mode|open stream mode settings without Discord|open stream mode without Discord|what is stream mode without Discord|stream mode without|stream mode without it|stream mode without that|stream mode without you|"
     "stream mode without Slack|stream mode without step nine|start stream mode from step six|start stream mode from the beginning|start stream mode from my phone|start stream mode from Discord|start stream mode at nine|start stream mode at three|"
     "start stream mode in ten minutes without Discord|start stream mode without Discord at nine|start stream mode without Discord tomorrow|every day at nine start stream mode without Discord|start stream mode without Discord every day|"
     "stream mode without Discord from now on|save stream mode without Discord|make stream mode without Discord|make a copy of stream mode without Discord|rename stream mode without Discord|don't start stream mode without Discord|"
     "never start stream mode without Discord|why does stream mode run without Discord|does stream mode work without Discord|Stream mode without Discord?|I don't want stream mode without Discord|tell Sam that stream mode without Discord is great|"
     "write stream mode without Discord|search for stream mode without Discord|remove the Discord step from stream mode|skip the Twitch step in stream mode|stream mode should skip Discord|remove step two from stream mode|"
     "start stream mode and skip the song|start stream mode and skip this|start stream mode and mute Discord|start stream mode and open Twitch|start stream mode without Discord and open Twitch|start stream mode without Discord and play some music|"
     "start stream mode without Discord and then close Steam|stream mode without Discord, no wait, without Twitch|start stream mode without Discord never mind|start stream mode from step two no step three|stream mode until step three|"
     "start stream mode until nine|stream mode up to 30|start stream mode up to volume 30|stream mode without 30|start stream mode and stop the recording|start stream mode and stop after the recording|start stream mode after step two|start stream mode with Discord|"
     "stream mode with OBS|only stream mode|just stream mode|only the first part of stream mode|the first two steps of stream mode|what are the first two steps of stream mode|read me the first two steps of stream mode|the OBS step of stream mode|"
     "only the first nine steps of stream mode|only steps four to two of stream mode|without Discord|only the first two steps|start from step three|skip the Twitch step|go on with stream mode without step two|"
     "party mode without Discord|party mode without Spotify|party mode without Twitch|party mode without opening Discord and Spotify|focus without Discord|start work without Slack|work without Slack|call Sam without Discord|"
     "start the notes without hello|notes without step nine|play the stream without Discord|start stream mode without asking me|start stream mode without a sound|start stream mode without closing Discord|start stream mode but don't close Discord|"
     "start stream mode but leave Discord open|start stream mode but keep Discord|start stream mode and leave Discord|start stream mode when the recording starts|if Discord is open start stream mode without Discord|"
     "start focus without Discord when Sam calls|start stream mode or skip step two|morning check without mail and calendar and Discord")
for bad in ("", "a", "stream mode without " * 40, "stream mode without " + "discord and " * 400, "only step " * 25 + "of stream mode"):
    was = time.perf_counter(); got = once.quick(clean(bad), ALL, bad); ok(f"long or empty: {bad[:30]}", got is None and time.perf_counter() - was < .2, got)
ok("no routines", once.quick("stream mode without discord", {}) is None)
ok("two routines with the same words: neither", once.quick("start stream mode without step one and step two of party mode", ALL) is None)
says = lambda text: once.quick(clean(text), ALL, text)["says"]
ok("he hears what is left out", says("stream mode without Discord") == "Stream mode without step 4, mute Discord.", says("stream mode without Discord"))
ok("or what is done", says("stream mode from step three") == "Stream mode, only steps 3 to 5 of 5." and says("run step one of stream mode") == "Stream mode, only step 1, open OBS.", says("stream mode from step three"))
run = course.new("stream mode", MODE); run["when"] -= course.SOON; course.stop(run, 1, "stopped")
ok("a run that stopped is picked up by course.py, not here", once.quick("go on with stream mode without step two", ALL) is None and course.quick("go on with stream mode without step two", run))
print(f"{count[0]}/{count[1]}"); sys.exit(count[0] != count[1])
