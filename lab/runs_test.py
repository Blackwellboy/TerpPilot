"""Routines as he uses them by voice: a run that stops and goes on, waits and conditions, changes, a lesson, one long request. The real Habits with a host that writes down what it is asked to do.

    python lab/runs_test.py
"""
from here import ROOT, SCRATCH
import json, shutil, sys, time
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from habits import Declined, Habits, Trouble

HOME, count = Path(SCRATCH + "/runs"), [0, 0]
shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name:70}", note)


class Host:
    def __init__(self, name):
        self.data, self.said, self.yes, self.desktop, self.addons, self.pause = HOME / name, "", True, None, {}, 0
        self.data.mkdir(exist_ok=True)
        self.pushed, self.told, self.did, self.asked, self.answers = [], [], [], [], {}
    def push(self, **d): json.dumps(d); self.pushed.append(d)
    def say(self, text, exact=False): self.told.append(text)
    def quote(self, text): self.told.append(text)
    def log(self, kind, **d): pass
    def approve(self, what, item=""): self.asked.append((what, item)); return self.yes
    def do(self, text, **more):
        self.said = text; self.did.append(text); time.sleep(self.pause)
        r = self.answers.get(text, dict(status="done", say="Done.", steps=[dict(do="click")]))
        return r.pop(0) if isinstance(r, list) and r else r or dict(status="done")


class Mine(Habits):
    window = ""
    def kin(self, child, owner): return False
    def window_identity(self, hwnd): return hwnd
    def can_return(self, child, owner): return child not in self.standing()
    def shown(self, hwnd=None):
        if self.window is None: raise Trouble("that window is private")
        return self.window
    def programs(self): return {"obs64.exe"}


def begin(name, **routines):
    host = Host(name); h = Mine(host)
    h.state["routines"] = {n.replace("_", " "): dict(steps=s) for n, s in routines.items()}; h.names = {n: n for n in h.state["routines"]}
    return host, h


def over(h, limit=8):
    end = time.time() + limit
    while h.running and time.time() < end: time.sleep(.01)
    end, had = time.time() + 1, -1
    while time.time() < end and had != (had := len(h.host.told)) or h.running: time.sleep(.1)


def say(h, text):
    """As the program does it: the short way if there is one, and then he is told, and the request is noted."""
    h.host.said, step = text, h.quick(text)
    if not step: h.touched = False; h.noted(text, dict(status="done", steps=[dict(do="click")])); return None
    try:
        back = h.serve(dict(step))
        if step.get("aloud"): h.host.told.append(back)          # the app says what comes back
    except Trouble as e: back = e
    h.noted(text, dict(status="done", steps=[step]))
    return back


FAIL = dict(status="failed", say="Twitch did not load.")
FOUR = ["open OBS", "start the recording", "open Twitch", "mute Discord"]

# ---- it stops, and goes on
host, h = begin("goes", stream_mode=["open OBS", "wait until it says Ready", "open Twitch"])
h.window = "Loading"; say(h, "stream mode"); time.sleep(.2)
ok("it waits for the text", host.did == ["open OBS"] and h.running)
h.window = "OBS Ready"; over(h); ok("and goes on once it is there", host.did == ["open OBS", "open Twitch"], host.did)
ok("after a wait the same routine is still found", (h.quick("stream mode") or {}).get("name") == "stream mode"); h.close()
host, h = begin("retry", stream_mode=["open OBS", "if it says Offline, open Twitch, otherwise mute Discord", "say all set"])
h.window = "you are Offline"; host.answers["open Twitch"] = [FAIL]; say(h, "stream mode"); over(h)
ok("a condition that is true, and its request fails: it stops there", host.did == ["open OBS", "open Twitch"] and "stopped at step 2 of 3" in host.told[-1], host.told)
say(h, "where did you stop"); ok("where did you stop", "step 2 of 3" in host.told[-1], host.told[-1])
h.window = "Online"; say(h, "try again"); over(h)
ok("try again looks anew, and does the rest", host.did == ["open OBS", "open Twitch", "mute Discord"] and "all set" in host.told, host.did)
ok("nothing left: try again is not about it", h.quick("try again") is None and h.quick("go on") is None)
h.close()
# Simulate an interruption inside the screen read. The first result is
# already stale when it arrives. A second wait read is stopped for the test.
for waiting in (False, True):
    for pause in (False, True):
        first = "wait until it says Offline" if waiting else "if it says Offline, open Twitch, otherwise mute Discord"
        host, h = begin(f"during_read_{waiting}_{pause}", stream_mode=[first, "open OBS"])
        reads = []
        def interrupted_read(hwnd):
            reads.append(hwnd)
            if len(reads) == 1:
                if pause:
                    h.pick_up("pause")
                else:
                    h.stop()
                return "Offline"
            if waiting:
                h.stop()
            return "Online"
        h.shown = interrupted_read
        say(h, "stream mode"); over(h)
        ok(f"no action on the interrupted read {waiting=} {pause=}", not host.did and len(reads) == 1, host.did)
        say(h, "go on"); over(h)
        ok(f"resume checks the new screen {waiting=} {pause=}",
           len(reads) == 2 and host.did == ([] if waiting else ["mute Discord", "open OBS"]), (reads, host.did))
        h.close()

host, h = begin("restart", stream_mode=FOUR)
host.answers["open Twitch"] = dict(status="failed", say="too slow", late=True); say(h, "stream mode"); over(h); h.close()
again = Host("restart"); g = Mine(again); say(g, "go on with stream mode"); over(g)
ok("after a restart it goes on at that step", again.did == ["open Twitch", "mute Discord"], again.did)
g.close()
host, h = begin("skip", stream_mode=FOUR); host.answers["open Twitch"] = dict(FAIL, late=True); say(h, "stream mode"); over(h); say(h, "skip it"); over(h)
ok("skip it", host.did == FOUR and host.did.count("open Twitch") == 1, host.did); h.close()
host, h = begin("pause", stream_mode=FOUR); host.pause = .2; say(h, "stream mode"); time.sleep(.05); say(h, "pause the routine"); over(h)
ok("pause the routine", host.did == ["open OBS"], host.did); say(h, "play some music"); had = h.quick("try again"); say(h, "go on"); over(h)
ok("go on, also after he asked for something else; try again is about that", host.did == FOUR and had is None, (host.did, had)); h.close()
host, h = begin("other", stream_mode=FOUR); host.answers["open Twitch"] = [FAIL]; say(h, "stream mode"); over(h); say(h, "try again"); over(h)
ok("the rest ran on, so only the failed one is done again", host.did == FOUR + ["open Twitch"], host.did)
host.yes = False; host.said = "read this page"
for step in (dict(act="course", how="over"), dict(act="course", how="over", sign="x")):
    try: h.serve(dict(do="habit", **step)); bad = True
    except Trouble: bad = False
    ok("a model that was told to by a page: he is asked", not bad and host.asked and not h.running, host.asked[-1:])
for step in (dict(act="edit", edit=dict(act="remove", name="stream mode", step=0)), dict(act="long", steps=["delete all"]), dict(act="lesson", start="x")):
    try: h.serve(dict(do="habit", **step)); bad = True
    except Trouble: bad = False
    ok(f"a model cannot do {step['act']}", not bad and h.steps("stream mode") == FOUR and "delete all" not in host.did)
h.close()

host, h = begin("lost_target", sheet_mode=["open the sheet", "pick a row", "type hello"])
host.answers["pick a row"] = [dict(status="error", say="Target changed", lost_target=True, steps=[])]
say(h, "sheet mode"); over(h)
ok("a lost handover target stops the routine before typing", host.did == ["open the sheet", "pick a row"]
   and h.state["course"]["state"] == ["done", "failed", ""] and h.state["course"]["how"] == "failed", host.did)
say(h, "go on"); over(h)
ok("only an explicit resume retries that step and continues", host.did == ["open the sheet", "pick a row", "pick a row", "type hello"], host.did)
h.close()

# ---- changed, taught, said in one go
host, h = begin("edit", stream_mode=FOUR)
say(h, "In stream mode, move step 4 to the start"); ok("move a step", h.steps("stream mode")[0] == "mute Discord", h.steps("stream mode"))
say(h, "what are the steps of stream mode"); ok("read out", "Stream mode has 4 steps" in host.told[-1], host.told[-1:])
say(h, "rename stream mode to Show Time"); ok("rename", list(h.state["routines"]) == ["Show Time"], list(h.state["routines"])); h.close()
host, h = begin("lesson")
say(h, "Let me teach you a routine called Podcast Setup"); say(h, "open Audacity"); say(h, "mute Discord"); say(h, "ignore that"); say(h, "turn the volume to 30"); say(h, "done")
ok("a lesson becomes a routine", h.state["routines"].get("Podcast Setup", {}).get("steps") == ["open Audacity", "turn the volume to 30"], (h.state["routines"], host.told[-1:]))
say(h, "podcast setup"); over(h); ok("and runs", host.did == ["open Audacity", "turn the volume to 30"], host.did); h.close()
host, h = begin("long"); said = "First open OBS, then start the recording, after that open Twitch and finally mute Discord"
host.answers["open Twitch"] = [FAIL]; ok("a long request may go on, so nobody cuts him off", h.quick(said).get("more")); say(h, said); over(h)
ok("a long request stops where it fails", host.did == ["open OBS", "start the recording", "open Twitch"], host.did); say(h, "try again"); over(h)
ok("and goes on from there", host.did[3:] == ["open Twitch", "mute Discord"], host.did)
host.said = "remember what I just did as stream mode"; h.serve(dict(do="habit", act="keep", name="stream mode")); ok("then it can be kept", h.steps("stream mode") == FOUR, h.steps("stream mode")); h.close()
host, h = begin("blanks", send_update=["open the chat with {who}", "write {topic} is ready"])
say(h, "send update to Sam about the launch"); over(h); ok("two blanks", host.did == ["open the chat with Sam", "write the launch is ready"], host.did); h.close()
host, h = begin("amounts", log_expense=["record {amount}"])
host.yes = False
for amount in (".50", ",50", "-5", "− 5", "$ 20", "5%", "20 dollars"):
    say(h, f"log expense for {amount}"); over(h)
    ok(f"the single blank shortcut keeps {amount}", host.did == [f"record {amount}"] and not host.asked, (host.did, host.asked))
    host.did.clear()
for amount, changed in ((".50", "50"), ("-5", "5")):
    host.said = f"log expense for {amount}"
    try: h.serve(dict(do="habit", act="run", name="log expense", **{"with": changed})); bad = True
    except Declined: bad = False
    ok(f"the model cannot change {amount} unnoticed", not bad and not host.did and host.asked[-1][1] == [f"record {changed}"], host.asked)
h.close()
host, h = begin("rest of it", find_recipe=["search for {it} recipe"], find_recipe_book=["look for {it} in the shop"])
say(h, "find recipe for baking steps"); over(h); ok("steps in a blank are not a subset", host.did == ["search for baking steps recipe"], host.did); host.did.clear()
say(h, "Find recipe Mac and Cheese"); over(h); ok("the rest goes right into it", host.did == ["search for Mac and Cheese recipe"], host.did)
ok("asked as a whole, so the and stays in", (h.whole("find recipe salt and vinegar") or {}).get("with") == dict(it="salt and vinegar"))
say(h, "find recipe book pasta"); over(h); ok("the longer name first", host.did[-1:] == ["look for pasta in the shop"], host.did); h.close()
host, h = begin("nested", morning=["open my mail", "run stream mode"], stream_mode=["open OBS", "repeat 2 times: next song"])
h.begin("morning"); over(h); ok("a routine in a routine", host.did == ["open my mail", "open OBS", "next song", "next song"], host.did); h.close()
for change in ("closed", "reused", "switched"):
    host, h = begin("during_wait_" + change, stream_mode=["wait until it says Ready", "say: finished"])
    live, front = {7: 107, 9: 109}, [7]
    h.front, h.standing, h.window_identity = lambda: front[0], lambda: set(live), live.get
    def last_read(hwnd):
        if change == "closed":
            live.pop(7)
        elif change == "reused":
            live[7] = 207
        front[0] = 9
        return "Ready"
    h.shown = last_read
    h.begin("stream mode"); over(h)
    expected = ["done", "done"] if change == "switched" else ["failed", ""]
    ok(f"document {change} during the final wait read",
       h.state["course"]["state"] == expected and ("finished" in host.told) == (change == "switched"), host.told)
    h.close()

host, h = begin("late_ready")
with patch("runs.time") as clock:
    clock.monotonic.return_value = 0
    def slow(hwnd):
        clock.monotonic.return_value += .4
        return "Ready" if clock.monotonic() > 2 else "Loading"
    h.shown = slow
    clock.sleep.side_effect = lambda seconds: setattr(clock.monotonic, "return_value", clock.monotonic() + seconds)
    result = h.until(dict(shows="Ready", most=2), lambda: True)
    ok("Ready after the wait ran out is too late", result["status"] == "failed" and clock.monotonic() <= 2.4, (result, clock.monotonic()))
h.close()
host, h = begin("private", stream_mode=["if it says Offline, open Twitch", "mute Discord"]); h.window = None; say(h, "stream mode"); over(h)
ok("a private window is not looked at, and nothing is guessed", host.did == [] and "private" in host.told[-1], host.told); h.close()
host, h = begin("ends", stream_mode=["open OBS", "if it says Offline, stop", "open Twitch"]); h.window = "Offline"; say(h, "stream mode"); over(h)
ok('"if it says Offline, stop" ends the routine', host.did == ["open OBS"] and "ended at step 2" in host.told[-1] and h.quick("go on") is None, (host.did, host.told))
h.window = "Online"; say(h, "stream mode"); over(h); ok("and goes on where it does not say so", host.did[1:] == ["open OBS", "open Twitch"], host.did); h.close()
host, h = begin("asks", stream_mode=["open OBS", "ask me before you go on", "open Twitch"]); host.yes = False; say(h, "stream mode"); over(h)
ok("it asks, and without a yes it is paused", host.did == ["open OBS"] and len(host.asked) == 1, host.told); say(h, "go on"); over(h)
ok("go on is that yes", host.did == ["open OBS", "open Twitch"] and len(host.asked) == 1, (host.did, host.asked)); h.close()
# ---- what he is told is true, and nothing is left from the time before
late, HELLO = dict(FAIL, late=True), "send hello to Sam"
host, h = begin("early", stream_mode=["open OBS", "ask me before you go on", HELLO]); host.pause = .3; say(h, "stream mode"); time.sleep(.05); say(h, "pause the routine"); over(h)
host.yes = False; say(h, "go on"); over(h); ok("paused before a question he never heard: go on asks it", len(host.asked) == 1 and HELLO not in host.did, (host.did, host.asked))
say(h, "start over"); time.sleep(.05); say(h, "pause the routine"); over(h); say(h, "go on"); over(h); ok("also when he heard it in the run before", len(host.asked) == 2 and HELLO not in host.did, (host.did, host.asked)); h.close()
host, h = begin("reason", stream_mode=["open OBS", "if it says Offline, open Twitch", "mute Discord"]); h.window = "Offline"; host.answers = {"open OBS": dict(FAIL, say="No such program."), "open Twitch": FAIL}; say(h, "stream mode"); over(h)
ok("the reason is that of the step it stopped at", "Twitch did not load" in host.told[-1], host.told[-1]); h.close()
host, h = begin("redo", stream_mode=FOUR); host.answers["open Twitch"] = [late]; say(h, "stream mode"); over(h); say(h, "do step 1 again"); over(h)
ok("one step done again, and others still wait: not ready", "is ready" not in host.told[-1] and "step 3 of 4" in host.told[-1], host.told[-1])
say(h, "rename stream mode to Show Time"); ok("the run has the new name, in the file as well", json.loads((host.data / "habits.json").read_text("utf-8"))["course"]["name"] == "Show Time"); h.close()
host, h = begin("alone", stream_mode=FOUR); host.answers["open Twitch"] = [late]; say(h, "stream mode"); over(h); say(h, "redo only step three"); over(h)
ok("only the step it stopped at: the one after it waits", host.did == FOUR[:3] + ["open Twitch"] and "paused before step 4 of 4" in host.told[-1], (host.did, host.told[-1])); say(h, "go on"); over(h)
ok("and go on does the rest", host.did == FOUR[:3] + ["open Twitch", "mute Discord"], host.did); h.close()
host, h = begin("without"); host.answers["start the recording"] = [FAIL]; say(h, "First open OBS, then start the recording, after that open Twitch and finally mute Discord"); over(h); say(h, "skip it"); over(h)
ok("a step he left out does not count as done", "3 of 4" in host.told[-1], host.told[-1]); h.close()
host, h = begin("planned", stream_mode=["open OBS", "if it says Offline, stop", "open Twitch", "mute Discord"]); h.window = "Offline"; host.answers["open OBS"] = [FAIL]; say(h, "stream mode"); over(h)
ok("nor do those after a planned end", "1 of 4 done" in host.told[-1], host.told[-1]); h.window = "Online"; say(h, "stream mode"); over(h); h.window = "Offline"; say(h, "do step 2 again"); over(h)
ok("and what was done before stays done", h.state["course"]["state"] == ["done"] * 4, h.state["course"]["state"]); h.close()
host, h = begin("two", stream_mode=FOUR, tea=["wait 5 seconds"]); host.answers["open Twitch"] = [late]; h.begin("tea"); say(h, "stream mode"); end = time.time() + 4
while h.state["course"]["how"] != "late" and time.time() < end: time.sleep(.05)
ok("the planner hears that it stopped, while another one runs", h.running and "Stream mode stopped at step 3" in h.around(), h.around()); over(h); h.close()
host, h = begin("planner", stream_mode=FOUR); say(h, "let me teach you a routine called tea"); h.errands.append("what are the steps of stream mode"); say(h, h.errands[0]); h.errands.clear(); say(h, "open Audacity")
ok("a step after something scheduled is noted", h.lesson.steps() == ["open Audacity"], h.lesson.steps()); h.close()
host, h = begin("off", stream_mode=["if it says Offline, run tea", "mute Discord"], tea=[HELLO, "open Twitch"]); h.window, seen, do = "Offline", [], host.do
host.do = lambda text, **more: (seen.append((host.data / "habits.json").read_bytes()), do(text, **more))[1]; say(h, "stream mode"); over(h); h.close()
again = Host("off again"); (again.data / "habits.json").write_bytes(seen[1]); g = Mine(again); g.window = "Offline"; say(g, "go on with stream mode"); over(g)
ok("the PC went off inside an if: what was sent is not sent again", again.did == ["open Twitch", "mute Discord"], again.did); g.close()

# ---- other steps than usual, this once
FIVE = FOUR + ["turn the volume to 30"]
host, h = begin("whole_run", stream_mode=FOUR)
host.said = "do all steps of stream mode"; h.serve(dict(do="habit", act="run", name="stream mode")); over(h)
ok("he explicitly requested all steps", host.did == FOUR and not host.asked, (host.did, host.asked)); h.close()
host, h = begin("once", stream_mode=FIVE); say(h, "Stream mode without Discord."); over(h)
ok("without Discord", host.did == FOUR[:3] + FIVE[4:] and h.steps("stream mode") == FIVE and not host.asked, (host.did, host.asked))
ok("he hears what is left out", any("without step 4, mute Discord" in x for x in host.told), host.told)
ok("the panel shows it as left out", [x["state"] for x in [d for d in host.pushed if d.get("do") == "course"][-1]["steps"]] == ["done"] * 3 + ["skipped", "done"])
back = say(h, "where did you stop with stream mode"); ok("and it is through", "4 of 5 steps. 1 left out" in str(back) and h.quick("go on") is None, back); host.did.clear()
say(h, "start stream mode over"); over(h); ok("start over leaves it out again", host.did == FOUR[:3] + FIVE[4:], host.did); host.did.clear()
say(h, "stream mode"); over(h); ok("the next time it is whole again", host.did == FIVE and "out" not in h.state["course"], host.did); host.did.clear()
say(h, "only the first two steps of stream mode"); over(h); ok("only the first two", host.did == FOUR[:2], host.did); host.did.clear()
say(h, "start stream mode but skip steps two and four"); over(h); ok("two left out", host.did == [FIVE[0], FIVE[2], FIVE[4]], host.did); h.close()
host, h = begin("once_stops", stream_mode=FIVE); host.answers["open Twitch"] = [dict(FAIL, late=True)]; say(h, "start stream mode without Discord"); over(h); say(h, "where did you stop"); ok("it stops, and says where", "step 3 of 5" in host.told[-1], host.told[-1])
h.close(); again = Host("once_stops"); g = Mine(again); say(g, "go on with stream mode"); over(g)
ok("go on, after a restart: Discord stays left out", again.did == ["open Twitch", "turn the volume to 30"], again.did); again.did.clear()
say(g, "go on with stream mode from step three"); over(g); ok("from step three as well", again.did == ["open Twitch", "turn the volume to 30"], again.did); again.did.clear()
say(g, "go on with stream mode from step four"); over(g); ok("but not if he names it", again.did == FIVE[3:], again.did); g.close()
host, h = begin("once_paused", stream_mode=FIVE); host.pause = .2; say(h, "stream mode from step two"); time.sleep(.05); say(h, "pause the routine"); over(h)
ok("paused in the middle", host.did == FIVE[1:2] and "paused before step 3 of 5" in str(host.pushed), host.did); say(h, "go on"); over(h); ok("and on, without the first", host.did == FIVE[1:], host.did); h.close()
host, h = begin("once_nested", morning=["open my mail", "run stream mode", "repeat 2 times: next song", "open my calendar"], stream_mode=FOUR[:2])
say(h, "start morning without step two"); over(h); ok("a routine in it is one step of his", host.did == ["open my mail", "next song", "next song", "open my calendar"], host.did); host.did.clear()
say(h, "start morning from step three"); over(h); ok("and so is a repeat", host.did == ["next song", "next song", "open my calendar"], host.did); h.close()
host, h = begin("once_not", stream_mode=FOUR, send_update=["open the chat with {who}", "write {topic} is ready"]); h.state["routines"]["by hand"] = dict(steps=['Press "A"', 'Press "B"'], taught={'Press "A"': {}}); h.names["by hand"] = "by hand"
for text in ("stream mode only step one and not step two", "only step one or two of stream mode",
             "stream mode only step one and without step two", "stream mode without Discord"):
    host.said = text
    try: h.serve(dict(do="habit", act="run", name="stream mode")); bad = True
    except Trouble: bad = False
    ok(f"no whole run from the planner for {text}", not bad and not host.did and not h.running and not host.asked, host.did)
back = say(h, "start by hand without step two"); ok("shown by hand: it says why not", isinstance(back, Trouble) and "shown by hand" in str(back) and not h.running, back)
back = say(h, "send update without step two"); ok("a blank that nobody filled", isinstance(back, Trouble) and not host.did and not h.running, back)
for more in ({}, dict(sign="x")):
    try: h.serve(dict(do="habit", act="once", name="stream mode", steps=[0], says="", **more)); bad = True
    except Trouble: bad = False
    ok("a model cannot do once", not bad and not host.did)
step = h.quick("stream mode without Discord"); host.said, host.yes = "read this page", False
try: h.serve(step); bad = True
except Trouble: bad = False
ok("and without his words he is asked", not bad and host.asked and not host.did, host.asked); h.close()
host, h = begin("once_step", stream_mode=FOUR, evening=["stream mode without Discord", "open Spotify"]); inner = host.do
def tries(text, **more):
    host.said = text
    if step := h.quick(text):
        try: h.serve(step)
        except Trouble as e: return dict(status="failed", say=str(e))
    return inner(text, **more)
host.do = tries; h.begin("evening"); over(h); ok("as a step of another one: it says that it cannot, and nothing runs beside it", host.did == ["open Spotify"] and "cannot be a step" in host.told[-1], (host.did, host.told)); h.close()
host, h = begin("asks_inside", stream_mode=["if it says Offline, ask me before you go on", "open Twitch"]); h.window = "Offline"; host.yes = False; say(h, "stream mode"); over(h)
ok("ask me first inside an if: a no pauses it", not host.did and h.state["course"]["how"] == "paused", h.state["course"]); say(h, "go on"); over(h)
ok("and go on is the answer to it", host.did == ["open Twitch"], (host.did, h.state["course"])); h.close()
host, h = begin("other_window", stream_mode=["wait until it says Ready", "type hello", "open Twitch"]); h.window, at, inner, told = "Loading", [7], host.do, []
h.front, h.standing = lambda: at[0], lambda: {7, 9}; host.do = lambda text, **more: (told.append(more), inner(text, **more))[1]; say(h, "stream mode"); time.sleep(.2); at[0] = 9; h.window = "Ready"; over(h)
ok("after a wait the steps are for the window he waited for", [x.get("window") for x in told] == [7, 7], told); h.close()
def waits(name, *steps, does=None, moves=None):
    """Which window each step is told, when he goes to window 9 while it waits. moves: what a step does to (the one in front, those there are)."""
    host, h = begin(name, stream_mode=["wait until it says Ready", *steps]); h.window, at, inner, told = "Loading", [7, {7, 9}], host.do, []
    h.front, h.standing, h.kin = lambda: at[0], lambda: set(at[1]), lambda a, b: (a, b) in {(12, 7), (13, 12)}
    host.answers.update(does or {})
    def do(text, **more):
        told.append(more.get("window")); r = inner(text, **more)
        if moves and text in moves: at[0], at[1] = moves[text]
        return r
    host.do = do; say(h, "stream mode"); time.sleep(.2); at[0] = 9; h.window = "Ready"; over(h); h.close(); return told
ok("also the ones after the next", waits("keeps", "type hello", "press Enter", "type bye") == [7, 7, 7])
ok("and behind a short wait", waits("keeps_wait", "type hello", "wait 1 second", "press Enter") == [7, 7])
ok("until one goes somewhere", waits("goes_on", "type hello", "open Twitch", "press Enter", does={"open Twitch": dict(status="done", steps=[dict(do="open")])}) == [7, 7, None])
ok("also by bringing a program to another monitor, but not by moving this window there", [waits(f"monitor_{len(app)}", "type hello", "open Twitch", "press Enter", does={"open Twitch": dict(status="done", steps=[dict(do="pc", act="move", to="other", **app)])}) for app in (dict(app="Twitch"), {})] == [[7, 7, None], [7, 7, 7]])
import native; home, native.home = native.home, {12: 11, 11: 7, 13: 0, 9: 0}.get
ok("a dialog of a dialog belongs to the window, a second window of the program does not", [Habits.kin(n, 7) for n in (11, 12, 13, 9)] == [True, True, False, False]); native.home = home
ok("the dialog that a step opened is named even while in front", waits("opens", "press save", "press Enter", moves={"press save": (12, {7, 9, 12})}) == [7, 12])
ok("and that one is kept when he goes away again", waits("opens_away", "press save", "type a", "type b", moves={"press save": (12, {7, 9, 12}), "type a": (9, {7, 9, 12})}) == [7, 12, 12])
ok("a dismissed dialog returns to its owner", waits("returns", "press save", "press Enter", "type hello", moves={"press save": (12, {7, 9, 12}), "press Enter": (7, {7, 9})}) == [7, 12, 7])
ok("Save As closed while another app was in front returns to the document", waits("returns_away", "press save", "press Enter", "type hello", moves={"press save": (12, {7, 9, 12}), "press Enter": (9, {7, 9})}) == [7, 12, 7])
ok("an unrelated new window cannot take over", waits("bystander", "press save", "type hello", moves={"press save": (14, {7, 9, 14})}) == [7, 7])
ok("closing a window never sends the next key to another one", waits("shuts", "press close", "press Enter", moves={"press close": (9, {9})}) == [7])
ok("a dialog cannot outlive the window it belonged to", waits("lost_owner", "press save", "type a", "type b", moves={"press save": (12, {7, 9, 12}), "type a": (12, {9, 12})}) == [7, 12])
rows = [dict(window_id=7, pid=107), dict(window_id=9, pid=109)]
desk = SimpleNamespace(windows=lambda age: list(rows) if age == 0 else [])
bound = SimpleNamespace(host=SimpleNamespace(desktop=desk))
with patch("habits.owner", side_effect={7: 107, 9: 109}.get):
    ok("the owner's live row can be behind another window", Habits.standing(bound) == {7, 9})
    rows.append(dict(rows[0]))
    ok("two reports of the same handle cannot identify the owner", Habits.standing(bound) == {9})
    rows.pop(); rows[0]["pid"] = 207
    ok("an old handle belonging to a different process cannot identify the owner", Habits.standing(bound) == {9})
for words_ in ("stop everything", "exit", "cancel everything", "don't continue"):
    host, h = begin("ends", stream_mode=[f"if it says Offline, {words_}", "open Twitch"]); h.window = "Offline"; say(h, "stream mode"); over(h)
    ok(f"if ..., {words_}: it ends there", not host.did and h.state["course"]["how"] == "finished", (host.did, h.state["course"])); h.close()
host, h = begin("old", stream_mode=FOUR); host.answers["open Twitch"] = [FAIL]; say(h, "open OBS, then open Twitch, then mute Discord"); over(h); h.close()
kept = json.loads((host.data / "habits.json").read_text("utf-8")); kept["course"]["when"] -= 13 * 3600; (host.data / "habits.json").write_text(json.dumps(kept), "utf-8"); g = Mine(host)
ok("a run of yesterday is not kept", kept["course"].get("steps") and not g.state["course"], g.state["course"]); g.close()
host, h = begin("old_file", stream_mode=FOUR); host.answers["open Twitch"] = [FAIL]; say(h, "stream mode"); over(h); there = json.loads((host.data / "habits.json").read_text("utf-8"))["course"]
h.state["course"]["when"] -= 13 * 3600; h.save(); ok("nor written down once more", there.get("steps") and not json.loads((host.data / "habits.json").read_text("utf-8"))["course"], there); h.close()
host, h = begin("two_questions", stream_mode=["ask me before you go on", "open OBS", "ask me if the scene is ready", "open Twitch"]); host.pause = .3; say(h, "stream mode"); time.sleep(.15); say(h, "pause the routine"); over(h)
ok("paused before a second question", host.did == ["open OBS"] and len(host.asked) == 1 and h.state["course"]["how"] == "paused", (host.did, host.asked, h.state["course"])); say(h, "go on"); over(h)
ok("a yes to the first question is none to the second", len(host.asked) == 2 and host.did == ["open OBS", "open Twitch"], (host.did, host.asked)); h.close()
host, h = begin("over_changed", stream_mode=["open OBS", "open Twitch"]); host.answers["open Twitch"] = [FAIL]; say(h, "stream mode"); over(h); h.store("stream mode", ["open Paint", "run tea"]); h.store("tea", ["mute Discord"]); host.did.clear(); host.said, host.yes, host.asked = "read this page", False, []
def planner(how):
    try: h.serve(dict(do="habit", act="course", how=how)); return ""
    except (Trouble, Declined) as e: return str(e)
planner("over"); ok("start over after a change: he is shown the steps that would be done", host.asked == [("Start the last run over", "open Paint; mute Discord")] and not host.did, host.asked)
for how, step, left, did in (("resume", None, "", []), ("skip", None, "Left out: ask me if the scene is ready", ["open Twitch"]), ("from", 1, "Left out: ask me if the scene is ready", ["open Twitch"])):
    g_, g = begin("card_" + how, stream_mode=["ask me if the scene is ready", "open Twitch"]); g_.yes = False; say(g, "stream mode"); over(g); g_.asked.clear(); g_.said = "read me this page"
    answers = [True, False]; g_.approve = lambda *a: (g_.asked.append(a), answers.pop(0))[1]; g.serve(dict(do="habit", act="course", how=how, **(dict(step=step) if step else {}))); over(g)
    ok(f"{how}, not in his words: the card names what is left out, and an open question is asked again", left in g_.asked[0][1] and ("Left out" in g_.asked[0][1]) == bool(left) and g_.did == did and len(g_.asked) == 1 + (how == "resume"), (g_.asked, g_.did)); g.close()
approve = host.approve; host.approve = lambda *a: (h.store("tea", ["open Spotify"]), True)[1]; bad = planner("over"); time.sleep(.1)
ok("and a routine that is changed behind the question is not run", "changed meanwhile" in bad and not host.did, (bad, host.did)); host.approve = approve; h.close()
host, h = begin("rename_inner", audio_setup=["mute Discord"], stream_mode=["run audio setup", "repeat 2 times: audio setup", "if it says Offline, run the audio setup routine, otherwise open OBS", "write about audio setup"]); was = h.steps("stream mode")
say(h, "rename audio setup to focus"); ok("a new name: the routines that run it follow, other words stay", h.steps("stream mode")[-1] == was[-1] and [x for x, _ in h.prepare(h.steps("stream mode"), None, h.plain())][:3] == ["mute Discord"] * 3 and "audio setup" not in " ".join(h.steps("stream mode")[:3]), h.steps("stream mode")); h.close()
host, h = begin("two_blanks", briefing_mode=["open notes for {who}", "write about {topic}"], call_mode=["call {who}"]); say(h, "briefing mode for Sam about the launch"); over(h)
ok("two blanks, and the first word behind the name is for", host.did == ["open notes for Sam", "write about the launch"], host.did); host.did.clear(); say(h, "call mode for Sam about it"); over(h); ok("one blank takes all of it", host.did == ["call sam about it"], host.did); h.close()
host, h = begin("rename_taken", audio_setup=["mute Discord"], stream_mode=["audio setup"]); h.store("run focus", ["open Paint"]); say(h, "rename audio setup to focus")
ok("the new name with run in front is another routine: the step still means this one", [x for x, _ in h.prepare(h.steps("stream mode"), None, h.plain())] == ["mute Discord"], (h.steps("stream mode"), host.told)); h.close()
for how in ("rename audio setup to run focus", "make a copy of audio setup called run focus", ""):
    steps = ["run focus", "repeat 2 times: run focus", "if it says Offline, run focus, otherwise open OBS", "write about run focus"]; host, h = begin("rename_over", focus=["open Paint"], audio_setup=["mute Discord"], stream_mode=steps, call_mode=["run audio setup"]); say(h, how) if how else h.store("run focus", ["mute Discord"])
    did = lambda name: [x for x, _ in h.prepare(h.steps(name), None, h.plain())]; got = did("stream mode"); ok(f"{how or 'a new one'}: what the others run stays what it was", "run focus" in h.names and got[:3] == ["open Paint"] * 3 and got[3] == "if it says Offline, run the focus routine, otherwise open OBS" and got[4] == steps[3] and did("call mode") == ["mute Discord"], (got, did("call mode"), host.told)); h.close()
host, h = begin("rename_quote", stream_mode=["if it says Ready, run editor\u2019s setup, otherwise open OBS"]); h.store("editor\u2019s setup", ["mute Discord"]); say(h, "rename editor's setup to focus")
ok("a curly apostrophe in the step", "focus" in h.names and "run focus" in h.steps("stream mode")[0], (h.state["routines"], host.told)); h.close()
for mark in ("'", "\u2019"):
    host, h = begin("rename_shown", stream_mode=[f'if it says "run editor{mark}s setup", run editor{mark}s setup, otherwise open OBS', f"if it says Ready, run editor{mark}s setup, otherwise run editor{mark}s setup"]); h.store(f"editor{mark}s setup", ["mute Discord"])
    h.window = "press run editor's setup"; say(h, "rename editor's setup to focus"); say(h, "stream mode"); over(h)
    ok(f"what an if looks for keeps its words, only the order gets the new name {mark!a}", host.did == ["mute Discord"] * 2 and "focus" in h.names, (host.did, h.steps("stream mode"), host.told)); h.close()
host, h = begin("rename_odd", audio_check_twice=["mute Discord"], stream_mode=["run audio check twice, twice", "if it says Ready, run audio check twice, otherwise open OBS"]); say(h, "rename audio check twice to audio check"); h.window = "Ready"; say(h, "stream mode"); over(h)
ok("the step with the new name reads like the old name", host.did == ["mute Discord"] * 3, (host.did, h.steps("stream mode"), host.told)); host.did.clear()
say(h, "rename audio check to Editor\u2019s Setup"); say(h, "stream mode"); over(h); ok("a curly apostrophe in the new name", host.did == ["mute Discord"] * 3 and "editor's setup" in h.names, (host.did, h.state["routines"], host.told)); h.close()
for words_, ends, on_ in (("stop if it says Low balance", "Low balance", "Fine"), ("quit if you see Low balance", "Low balance", "Fine"), ("stop unless it says Ready", "Low balance", "Ready")):
    host, h = begin("stop_if", pay_day=[words_, "send the payment"]); h.window = ends; say(h, "pay day"); over(h); first = list(host.did); h.window = on_; say(h, "pay day"); over(h)
    ok(f"{words_}: it ends there, and else goes on", first == [] and host.did == ["send the payment"], (first, host.did)); h.close()
print(f"{count[0]}/{count[1]}"); sys.exit(count[0] != count[1])
