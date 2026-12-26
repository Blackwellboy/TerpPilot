"""A run of a routine where it is hard: stopped, paused or closed in every kind of step, two at once, changed or forgotten while it runs, and a damaged file.
The real Habits and Teach with a host that writes down what it is asked to do. Nothing here goes by how fast the PC is: a step waits until the test lets it go.

    python lab/runstress_test.py
"""
from here import ROOT, SCRATCH
import ast, json, random, re, shutil, sys, threading, time, types
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
import course, door, extras, pc, privacy, runs, teach, words
from habits import Habits, Trouble

HOME, count = Path(SCRATCH + "/runstress"), [0, 0]
shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)
runs.LOOK = .02


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name:86}", "" if good else str(note)[:500])


def until(f, limit=8):
    end = time.monotonic() + limit
    while not (got := f()) and time.monotonic() < end: time.sleep(.005)
    return got


class Host:
    """gates: a step in here stands still until its gate is opened. began: it has got there."""
    def __init__(self, name):
        self.data, self.said, self.yes, self.desktop, self.addons = HOME / name, "", True, None, {}
        self.data.mkdir(exist_ok=True)
        self.pushed, self.told, self.did, self.asked, self.answers, self.gates, self.on_do = [], [], [], [], {}, {}, None
    def push(self, **d): json.dumps(d); self.pushed.append(d)
    def say(self, text, exact=False): self.told.append(text)
    def quote(self, text): self.told.append(text)
    def log(self, kind, **d): pass
    def approve(self, what, item=""):
        self.asked.append((what, item))
        if gate := self.gates.get("approve"): gate.wait(8)
        return self.yes
    def do(self, text, **more):
        if self.on_do: self.on_do(text)
        self.did.append(text)
        if gate := self.gates.get(text): gate.wait(8)
        r = self.answers.get(text)
        return r.pop(0) if isinstance(r, list) and r else r or dict(status="done", steps=[dict(do="click")])


class Mine(Habits):
    window = ""
    def kin(self, child, owner): return False
    def window_identity(self, hwnd): return hwnd
    def shown(self, hwnd=None): return self.window
    def programs(self): return set()


def begin(name, file=None, **routines):
    host = Host(name)
    if file is not None: (host.data / "habits.json").write_text(file if isinstance(file, str) else json.dumps(file), "utf-8")
    h = Mine(host)
    if routines:
        h.write({n.replace("_", " "): dict(steps=s) for n, s in routines.items()})
    return host, h


def over(h): return until(lambda: not h.running) and until(lambda: not any(t.name.endswith("(go)") for t in threading.enumerate()))


def say(h, text):
    h.host.said, step = text, h.quick(text)
    if not step: h.touched = False; h.noted(text, dict(status="done", steps=[dict(do="click")])); return None
    try: back = h.serve(dict(step))
    except Trouble as e: back = e
    h.noted(text, dict(status="done", steps=[step]))
    return back


def gives(f):
    """What it raises, or None."""
    try: f()
    except Exception as e: return e


FAIL = dict(status="failed", say="it did not load")
LATE = dict(FAIL, late=True)
FOUR = ["open OBS", "start the recording", "open Twitch", "mute Discord"]

# ---- stop and close, wherever it is
SLOW = dict(wait="wait 10 minutes", until="wait until it says Ready", ask="ask me before you go on", request="open Twitch", inner="if it says Offline, open Twitch, otherwise mute Discord")
for kind, step in SLOW.items():
    for how in ("stop", "close"):
        host, h = begin(f"{how}-{kind}", stream_mode=["open OBS", step, "say all set"]); h.window = "Offline"
        gate = threading.Event()
        if kind in ("ask", "request", "inner"): host.gates["approve" if kind == "ask" else "open Twitch"] = gate
        h.begin("stream mode"); until(lambda: h.state["course"]["at"] == 1 and (host.asked if kind == "ask" else "open Twitch" in host.did if kind in ("request", "inner") else True))
        host.yes = False; host.answers["open Twitch"] = dict(status="stopped"); h.stop() if how == "stop" else h.close(); gate.set(); done = over(h)
        run = json.loads((host.data / "habits.json").read_text("utf-8"))["course"]
        ok(f"{how} in the step {kind!r}: it ends there, and the file says so", done and run["how"] == ("stopped" if how == "stop" else "closed") and run["at"] == 1 and run["state"] == ["done", "", ""] and "all set" not in host.told, run)
        how == "stop" and h.close()
host, h = begin("busy", stream_mode=["wait 10 minutes", "open OBS"]); h.begin("stream mode")
ok("a long wait counts as busy, so that Escape and a typed stop reach it", h.busy() and h.running == {"stream mode"})
ok("another request of his in the meantime is an ordinary one", all(h.quick(x) is None for x in ("open Twitch", "try again", "go on", "skip it", "next song")))
say(h, "pause the routine"); over(h); ok("paused in a wait, and said so", h.state["course"]["how"] == "paused" and "paused" in host.told[-1], h.state["course"])
h.close()

# ---- a stop during the save or progress notice precedes dispatch
for point in ("written", "push"):
    host, h = begin("dispatch_" + point, stream_mode=["type hello", "press Enter"])
    written, push = h.written, host.push
    if point == "written":
        h.written = lambda run: (written(run), h.stop() if not run.get("how") else None)
    else:
        host.push = lambda **m: (push(**m), h.stop() if m.get("do") == "run" else None)
    h.begin("stream mode"); over(h)
    ok(f"Stop during {point} prevents dispatch", not host.did and h.state["course"]["how"] == "stopped", host.did)
    h.close()

# ---- a pause during a wait, even before the first match
host, h = begin("during_wait", stream_mode=["wait until it says Ready", "type hello"])
at, live, read, told, do = [7], {7, 9}, [], [], host.do
h.front, h.standing = lambda: at[0], lambda: set(live)
def reading(hwnd):
    read.append(hwnd)
    if len(read) == 1: h.pick_up("pause"); return "Loading"
    return "Ready"
h.shown = reading
host.do = lambda text, **more: (told.append(more["window"]), do(text, **more))[1]
h.begin("stream mode"); over(h); at[0] = 9; live.remove(7)
for action in ("resume", "skip"):
    refused = gives(lambda: h.pick_up(action)); over(h)
    ok(f"{action} cannot move an unfinished wait to a different window", isinstance(refused, Trouble) and read == [7] and not host.did and h.state["course"]["how"] == "paused", (refused, read, host.did))
live.add(7); h.pick_up("resume"); over(h)
ok("the original wait resumes at its window", read == [7, 7] and told == [7] and host.did == ["type hello"], (read, told))
h.close()

for pause in (True, False):
    host, h = begin(f"branch_{pause}", stream_mode=["wait until it says Ready", "if it says Ready, run tea", "press Enter"], tea=["press Tab", "type hello"])
    h.window, at, live, told, do = "Ready", [7], {7, 9}, [], host.do
    h.front, h.standing = lambda: at[0], lambda: set(live)
    def branch(text, **more):
        told.append(more["window"])
        if text == "press Tab":
            if pause: h.pick_up("pause")
            else: live.remove(7)
            at[0] = 9
        return do(text, **more)
    host.do = branch
    h.begin("stream mode"); over(h); live.discard(7)
    refused = gives(lambda: h.pick_up("resume")); over(h)
    ok(f"loss inside an if (paused: {pause}) cannot redirect its second step", isinstance(refused, Trouble) and host.did == ["press Tab"] and told == [7], (host.did, refused))
    live.add(7); h.pick_up("resume"); over(h)
    ok("the branch resumes once without repeating its first step", host.did == ["press Tab", "type hello", "press Enter"] and told == [7, 7, 7], (host.did, told))
    h.close()

# A condition can begin with no earlier wait. A wait inside it belongs to
# the branch, not to the window where the condition was first read.
for case in ("again", "nested", "changed", "closed", "continued"):
    nested = case in ("nested", "continued")
    export = ["open Twitch", "wait until it says Ready"] + ["ask me before you go on"] * (case == "continued") + ["press Enter"]
    host, h = begin("condition_" + case, stream_mode=["if it says Offline, run tea, otherwise type wrong", "ask me before you go on"],
                    tea=["if it says Offline, run export"] if nested else export, export=export)
    host.yes, at, live, read, told, do = False, [7], {7: 107, 9: 109}, [], [], host.do
    text_at = {7: "Offline", 9: "Ready"}
    h.front, h.standing, h.window_identity = lambda: at[0], lambda: set(live), live.get
    def shown(hwnd):
        hwnd = hwnd or at[0]
        read.append(hwnd)
        return text_at[hwnd]
    def launch(text, window=None, still=None):
        if not still(): return dict(status="stopped")
        told.append((text, window))
        if text == "open Twitch":
            at[0] = 9
            return dict(status="done", steps=[dict(do="open")])
        return do(text)
    h.shown, host.do = shown, launch
    h.begin("stream mode"); over(h)
    if case == "continued":
        at[0] = 7
        say(h, "go on"); over(h)
        host.yes = True
    expected = [7] * (1 + nested) + [9]
    ok(f"the branch waits in the app it opened ({case})", read == expected and told == [("open Twitch", None), ("press Enter", 9)], (read, told))
    at[0] = 9; told.clear(); read.clear()
    if case == "closed": live.pop(7)
    if case == "changed": text_at[7] = "Online"
    back = say(h, "go on from step one" if case == "nested" else "do step one again"); over(h)
    if case == "closed":
        ok("a missing condition window cannot redirect the branch", isinstance(back, Trouble) and not told and not read and h.state["course"].get("asked"), (back, read, told))
    elif case == "changed":
        ok("a replay reevaluates the original condition", read == [7] and told == [("type wrong", 7)], (read, told))
    else:
        ok(f"replaying the condition starts before its inner wait ({case})", read == expected and told == [("open Twitch", 7), ("press Enter", 9)], (read, told, back))
    h.close()

# Reading a condition is not a wait or an app switch. Only an actual
# switch without a new verified wait makes a later key unsafe to replay.
for case in ("say", "replay", "resume", "skip before", "skip after", "wait", "prior switch"):
    question = "ask me before you go on"
    tea = {"resume": [question, "say: all set"], "skip before": [question, "open Twitch"],
           "skip after": ["wait until it says Offline", "open Twitch", question],
           "wait": ["wait until it says Offline", "say: all set"]}.get(case)
    routine = ["if it says Offline, run tea" if tea else "if it says Offline, say connection is down", "press Tab"]
    if case == "prior switch":
        routine = ["wait until it says Offline", "open Twitch", "if it says Ready, say all set", "press Tab"]
    host, h = begin("bookmark_" + case, stream_mode=routine, **({"tea": tea} if tea else {}))
    host.yes, at, keys, do = False, [7], [], host.do
    h.front, h.standing = lambda: at[0], lambda: {7, 9}
    h.shown = lambda hwnd: "Offline" if (hwnd or at[0]) == 7 else "Ready"
    def action(text, window=None, still=None):
        if not still(): return dict(status="stopped")
        if text == "open Twitch":
            at[0] = 9
            return dict(status="done", steps=[dict(do="open")])
        if text == "press Tab": keys.append(window)
        return do(text)
    host.do = action
    h.begin("stream mode"); over(h)
    if case == "resume" or case.startswith("skip"):
        h.pick_up("resume" if case == "resume" else "skip"); over(h)
    if case == "resume":
        at[0] = 9
        say(h, "go on from step one"); over(h)
        h.pick_up("skip"); over(h)
    if case in ("replay", "wait", "prior switch"):
        say(h, "go on from step three" if case == "prior switch" else "go on from step one"); over(h)
    expected = [7 if case == "wait" else None] * (2 if case in ("replay", "resume", "wait", "prior switch") else 1)
    ok(f"only a wait binds the following key ({case})", keys == expected, keys)
    back = say(h, "do step four again" if case == "prior switch" else "do step two again"); over(h)
    if case in ("skip after", "prior switch"):
        ok(f"an actual app switch still blocks replay ({case})", isinstance(back, Trouble) and keys == expected, (back, keys))
    else:
        ok(f"a condition alone does not block replay ({case})", keys == expected + expected[:1], (back, keys))
    h.close()

# An app launch can be the first window change, even with no prior wait.
for case in ("bare", "condition", "dialog"):
    prefix = ["if it says Offline, say connection is down"] if case == "condition" else []
    middle = ["wait until it says Ready", "press save"] if case == "dialog" else []
    host, h = begin("launch_" + case, stream_mode=prefix + ["open Twitch"] + middle + ["press Tab"])
    at, live, keys = [7], {7: 107, 9: 109}, []
    h.front, h.standing, h.window_identity = lambda: at[0], lambda: set(live), live.get
    h.kin = lambda child, owner: (child, owner) == (12, 9)
    h.shown = lambda hwnd: "Offline" if hwnd == 7 else "Ready"
    def action(text, window=None, still=None):
        if not still(): return dict(status="stopped")
        if text == "open Twitch":
            at[0] = 9
            step = dict(do="open", name="Twitch") if case == "bare" else dict(do="open", app="Twitch")
            return dict(status="done", steps=[step], quick=case == "bare")
        if text == "press save":
            at[0], live[12] = 12, 112
            return dict(status="done", steps=[dict(do="click", id=1)])
        if text == "press Tab": keys.append(window or at[0])
        return dict(status="done", steps=[dict(do="key", keys="Tab")])
    host.do = action
    h.begin("stream mode"); over(h)
    at[0] = 7
    step = {"bare": "two", "condition": "three", "dialog": "four"}[case]
    back = say(h, f"do step {step} again"); over(h)
    if case == "dialog":
        ok("a wait after launch restores the verified dialog", keys == [12, 12], (keys, back))
    else:
        ok(f"no replay in the foreground app after launch ({case})", isinstance(back, Trouble) and keys == [9], (keys, back))
        say(h, "go on from step one" if case == "bare" else "go on from step two"); over(h)
        ok(f"restarting at the launch is safe ({case})", keys == [9, 9], keys)
    h.close()

# ---- a pause after a wait
host, h = begin("paused_window", stream_mode=["wait until it says Ready", "ask me before you go on", "type hello"])
h.window, host.yes, at, told, do = "Ready", False, [7], [], host.do
h.front, h.standing = lambda: at[0], lambda: {7, 9}
host.do = lambda text, **more: (told.append(more.get("window")), do(text, **more))[1]
h.begin("stream mode"); over(h); at[0] = 9; h.standing = lambda: {9}
ok("if the window is gone it cannot type into another one", isinstance(say(h, "go on"), Trouble) and not told)
h.standing = lambda: {7, 9}; say(h, "go on"); over(h)
ok("go on after a question keeps the window the routine waited for", told == [7], told); h.close()

for change in ("focus", "closed", "reused", "restart", "dialog", "background dialog"):
    host, h = begin("from_" + change, stream_mode=["wait until it says Ready", "ask me before you go on", "type hello"])
    host.yes, at, live, read, told, do = False, [7], {7: 107, 9: 109}, [], [], host.do
    h.front, h.standing, h.window_identity = lambda: at[0], lambda: set(live), live.get
    h.kin = lambda child, owner: (child, owner) == (12, 7)
    h.shown = lambda hwnd: read.append(hwnd) or "Ready"
    host.do = lambda text, **more: (told.append(more.get("window")), do(text, **more))[1]
    h.begin("stream mode"); over(h); at[0] = 9
    if change in ("closed", "restart"): live.pop(7)
    if change == "reused": live[7] = 207
    if "dialog" in change:
        live[12] = 112
        if change == "dialog": at[0] = 12
    host.yes = True
    back = say(h, "go on from step one" if change == "restart" else "go on from step three"); over(h)
    if change == "restart":
        ok("starting from the wait itself binds the new window", read == [7, 9] and told == [9], (read, told, back))
    elif change == "focus":
        ok("go on from step three keeps the original target", read == [7] and told == [7], (read, told, back))
    else:
        run = h.state["course"]
        ok(f"from step three refuses a {change} target before skipping", isinstance(back, Trouble) and not told and run.get("asked") and run["state"] == ["done", "", ""], (back, told, run))
        if "dialog" in change:
            again = say(h, "go on"); over(h)
            ok("the open question is still pending", isinstance(again, Trouble) and run.get("asked") and not told, (again, told))
            live.pop(12); at[0] = 9
            say(h, "go on"); over(h)
            ok("after the unexpected dialog closes, go on still answers the question", told == [7] and len(host.asked) == 1, told)
    h.close()

for change in ("recorded", "dismissed"):
    host, h = begin("paused_" + change, stream_mode=["wait until it says Ready", "press save", "ask me before you go on", "type hello"])
    host.yes, h.window, at, live, told, do = False, "Ready", [7], {7: 107, 9: 109}, [], host.do
    h.front, h.standing, h.window_identity = lambda: at[0], lambda: set(live), live.get
    h.kin = lambda child, owner: (child, owner) == (12, 7)
    h.can_return = lambda child, owner: child not in live
    def opened(text, window=None, still=None):
        if not still(): return dict(status="stopped")
        told.append(window)
        if text == "press save": at[0], live[12] = 12, 112
        return do(text)
    host.do = opened
    h.begin("stream mode"); over(h); at[0] = 9
    if change == "dismissed": live.pop(12)
    say(h, "go on"); over(h)
    ok(f"go on after a {change} Save As stays with this document", told == [7, 7 if change == "dismissed" else 12], told)
    h.close()

for change in ("live", "closed", "switch"):
    tail = "open Twitch" if change == "switch" else "say: done"
    host, h = begin("retry_" + change, stream_mode=["wait until it says Ready", "type hello", tail])
    h.window, at, live, told, do = "Ready", [7], {7: 107, 9: 109}, [], host.do
    h.front, h.standing, h.window_identity = lambda: at[0], lambda: set(live), live.get
    host.answers["type hello"] = [FAIL, dict(status="done")]
    host.answers["open Twitch"] = dict(status="done", steps=[dict(do="open")])
    def retry(text, window=None, still=None):
        if not still(): return dict(status="stopped")
        if text == "type hello": told.append(window)
        return do(text)
    host.do = retry
    h.begin("stream mode"); over(h); at[0] = 9
    run = h.state["course"]
    ok("a finished pass can have a failed step", run["how"] == "finished" and run["state"] == ["done", "failed", "done"], run)
    if change == "closed": live.pop(7)
    back = say(h, "try again"); over(h)
    if change == "closed":
        ok("retry cannot type into the foreground after the document closed", isinstance(back, Trouble) and told == [7] and run["state"][1] == "failed", (told, back))
    else:
        ok(f"the failed step keeps its own window ({change})", told == [7, 7] and run["state"] == ["done"] * 3, (told, back, run))
    h.close()

host, h = begin("retry_while_paused", stream_mode=["wait until it says Ready", "type hello", "open Twitch",
                                                  "wait until it says Ready", "ask me before you go on", "type goodbye"])
host.yes, h.window, at, told, do = False, "Ready", [7], [], host.do
h.front, h.standing = lambda: at[0], lambda: {7, 9}
host.answers["type hello"] = [FAIL, dict(status="done")]
host.answers["open Twitch"] = dict(status="done", steps=[dict(do="open")])
def switch(text, window=None, still=None):
    if not still(): return dict(status="stopped")
    if text == "open Twitch": at[0] = 9
    else: told.append((text, window))
    return do(text)
host.do = switch
h.begin("stream mode"); over(h)
say(h, "do step two again"); over(h)
host.yes, at[0] = True, 7
say(h, "go on"); over(h)
ok("redoing a failed step in one window cannot move a paused step from another", told == [("type hello", 7), ("type hello", 7), ("type goodbye", 9)], told)
h.close()

for change in ("later Find", "earlier Find", "reopen", "switch", "second wait"):
    # All these steps succeeded. Restarting one of them needs its original
    # destination, not the window in which the question was asked.
    middle = ["type hello", "press Find"]
    if change in ("earlier Find", "reopen"): middle = ["press Find", "type hello", "press Escape"]
    if change in ("switch", "second wait"): middle = ["type hello", "open Twitch"]
    if change == "second wait": middle += ["wait until it says Ready", "type goodbye"]
    host, h = begin("rewind_" + change, stream_mode=["wait until it says Ready", *middle, "ask me before you go on"])
    host.yes, h.window, at, live, told, do = False, "Ready", [7], {7: 107, 9: 109}, [], host.do
    h.front, h.standing, h.window_identity = lambda: at[0], lambda: set(live), live.get
    h.kin = lambda child, owner: (child, owner) in ((12, 7), (13, 7))
    h.can_return = lambda child, owner: child not in live
    host.answers["open Twitch"] = dict(status="done", steps=[dict(do="open")])
    def rewind(text, window=None, still=None):
        if not still(): return dict(status="stopped")
        told.append((text, window))
        if text == "press Find":
            at[0] = 13 if text in host.did else 12
            live[at[0]] = 100 + at[0]
        if text == "press Escape": live.pop(window); at[0] = 7
        if text == "open Twitch": at[0] = 9
        return do(text)
    host.do = rewind
    h.begin("stream mode"); over(h)
    run = h.state["course"]
    ok(f"paused after successful steps ({change})", run.get("asked") and run["state"] == ["done"] * (1 + len(middle)) + [""], run)
    told.clear(); at[0] = 7 if change == "later Find" else 9
    back = say(h, "go on from step three" if change == "earlier Find" else "go on from step two"); over(h)
    if change in ("later Find", "earlier Find"):
        ok(f"replay refuses a different target ({change}) before answering", isinstance(back, Trouble) and not told and run.get("asked"), (back, told, run))
        if change == "later Find":
            live.pop(12); at[0] = 9
            say(h, "go on from step two"); over(h)
            ok("closing Find makes the original editor available again", told == [("type hello", 7), ("press Find", 7)], told)
    elif change == "reopen":
        ok("replaying the opening follows the newly opened dialog", told == [("press Find", 7), ("type hello", 13), ("press Escape", 13)], told)
    else:
        expected = [("type hello", 7), ("open Twitch", 7)] + [("type goodbye", 9)] * (change == "second wait")
        ok(f"an earlier step stays with its own app ({change})", told == expected, told)
    h.close()

for change in ("failed dialog", "unverified app"):
    opening = "press Find" if change == "failed dialog" else "open Twitch"
    host, h = begin("replay_" + change, stream_mode=["wait until it says Ready", opening, "type hello", "say: done"])
    h.window, at, live, told, do = "Ready", [7], {7: 107, 9: 109}, [], host.do
    h.front, h.standing, h.window_identity = lambda: at[0], lambda: set(live), live.get
    h.kin = lambda child, owner: (child, owner) == (12, 7)
    h.can_return = lambda child, owner: child not in live
    def attempt(text, window=None, still=None):
        if not still(): return dict(status="stopped")
        if text == "press Find": at[0], live[12] = 12, 112
        if text == "open Twitch":
            at[0] = 9
            return dict(status="done", steps=[dict(do="open")])
        if text == "type hello":
            told.append(window)
            if live.pop(12, None):
                at[0] = 7
                return FAIL
        return do(text)
    host.do = attempt
    h.begin("stream mode"); over(h); at[0] = 7
    back = say(h, "try again" if change == "failed dialog" else "go on from step three"); over(h)
    ok(f"replay cannot fall back to the editor ({change})", isinstance(back, Trouble) and told == [12 if change == "failed dialog" else None], (told, back))
    h.close()

for change in ("gone", "recycled", "hidden", "sibling", "reparented", "queued"):
    host, h = begin("save_" + change, stream_mode=["wait until it says Ready", "press save", "press Enter", "type hello"])
    h.window, at, live, owners, told, do = "Ready", [7], {7: 107, 9: 109}, {12: 7, 13: 7}, [], host.do
    h.front, h.standing, h.window_identity = lambda: at[0], lambda: set(live), live.get
    h.kin = lambda child, owner: owners.get(child) == owner
    h.can_return = lambda child, owner: change != "hidden" and child not in live
    def save(text, window=None, still=None):
        if change == "queued" and text == "type hello": live[7] = 207
        if not still(): return dict(status="stopped")
        told.append(window)
        if text == "press save":
            at[0], live[12] = 12, 112
        if text == "press Enter":
            at[0] = 9
            if change == "reparented": owners[12] = 9
            else: live.pop(12)
            if change == "gone": live.pop(7)
            if change == "recycled": live[7] = 207
            if change == "sibling": live[13] = 113
        return do(text)
    host.do = save
    h.begin("stream mode"); over(h)
    ok(f"Save As refuses an uncertain handoff ({change})", told == [7, 12] and h.state["course"]["how"] == ("stopped" if change == "queued" else "failed"), (told, host.told))
    h.close()

# ---- a step that is still in line
host, h = begin("queue", stream_mode=FOUR); gate = host.gates["start the recording"] = threading.Event(); host.answers["start the recording"] = [dict(status="stopped")]
h.begin("stream mode"); until(lambda: len(host.did) == 2); h.stop(); why = say(h, "go on with stream mode")
ok("stopped, but its step has not come back: it does not run twice", h.running == {"stream mode"} and (why is None or "running" in str(why)) and len(host.did) == 2, (why, host.did))
gate.set(); over(h); say(h, "go on with stream mode"); over(h)
ok("and goes on once it has", host.did == ["open OBS", "start the recording", *FOUR[1:]], host.did); h.close()

# ---- the end of a run, and the next one at once
host, h = begin("end", stream_mode=FOUR); host.answers["open Twitch"] = [LATE]
seen, real = [], h.jot
def slow_jot():
    if not h.running and not seen: seen.append(h.state["course"]["how"]); h.pick_up("resume")
    real()
h.jot = slow_jot; h.begin("stream mode"); over(h); until(lambda: host.pushed[-1].get("do") == "ran"); h.jot = real; until(lambda: len(host.did) == 5); over(h)
until(lambda: any("stopped at step 3" in x for x in host.told), 2)
ok("picked up the moment it ends: what is said about the first one still fits", seen == [] or any("stopped at step 3 of 4" in x and "Say try again, or skip it" in x for x in host.told), (seen, host.told)); h.close()

# ---- two at once
host, h = begin("windows", stream_mode=["wait until it says Ready", "press Tab", "type hello"], focus=["say: all set"])
h.window, at, told, do = "Ready", [7], [], host.do
h.front, h.standing = lambda: at[0], lambda: {7, 9}
host.do = lambda text, **more: (told.append(more.get("window")), do(text, **more))[1]
gate = host.gates["press Tab"] = threading.Event(); h.begin("stream mode"); until(lambda: host.did)
at[0] = 9; h.begin("focus"); until(lambda: h.running == {"stream mode"}); gate.set(); over(h)
ok("starting another routine leaves the first one at the window it waited for", told == [7, 7], told); h.close()

host, h = begin("two", stream_mode=FOUR, focus=["close Discord", "close Twitch"]); gate = host.gates["start the recording"] = threading.Event(); host.answers["start the recording"] = [LATE]
h.begin("stream mode"); until(lambda: len(host.did) == 2); h.begin("focus"); until(lambda: h.running == {"stream mode"})
until(lambda: h.state["course"]["how"] == "finished")
look = host.pushed[-1]; h.show(); look = [x for x in host.pushed if x.get("do") == "course"][-1]
ok("one is through while the other runs: it is not shown as going", not (look["name"] == "focus" and look["going"]), look)
gate.set(); over(h); until(lambda: any("Say try again" in x for x in host.told)); had = say(h, "try again"); over(h)
ok("'say try again' is about the one that stopped, not the one that came between", host.did[-3:] == FOUR[1:] and not had, (had, host.told, host.did)); h.close()

# ---- changed, deleted or forgotten
host, h = begin("changed", stream_mode=FOUR); host.answers["open Twitch"] = LATE; h.begin("stream mode"); over(h)
h.store("stream mode", ["open OBS", "start the recording", "open YouTube", "mute Discord"]); had = len(host.did); say(h, "go on with stream mode"); over(h)
ok("changed since it stopped: the old step is not done any more", "open Twitch" not in host.did[had:], host.did[had:])
del host.answers["open Twitch"]; had = len(host.did); say(h, "start stream mode over"); over(h)
ok("and 'start over' does it as it is now", host.did[had:] == ["open OBS", "start the recording", "open YouTube", "mute Discord"], host.did[had:]); h.close()
host, h = begin("deleted", stream_mode=FOUR); gate = host.gates["open OBS"] = threading.Event(); h.begin("stream mode"); until(lambda: host.did); h.write({"stream mode": None}); h.show(); gate.set(); over(h)
ok("deleted while it runs: it goes to its end", host.did == FOUR and h.state["course"]["how"] == "finished", host.did); h.close()
host, h = begin("deleted2", stream_mode=FOUR); host.answers["open Twitch"] = LATE; h.begin("stream mode"); over(h); h.write({"stream mode": None}); had = len(host.did); say(h, "go on with stream mode"); over(h)
ok("deleted after it stopped: nothing of it is done any more", len(host.did) == had, host.did[had:]); h.close()


def method(file, cls, *names, **world):
    """Functions of a class in a file that cannot be loaded everywhere, on their own."""
    tree = ast.parse(Path(ROOT, file).read_text("utf-8"))
    body = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == cls and all(any(getattr(y, "name", "") == n for y in x.body) for n in names)).body
    code = ast.Module([x for x in body if getattr(x, "name", "") in names], [])
    exec(compile(code, file, "exec"), world)
    return [world[n] for n in names]


class Any:
    """Whatever it is asked for, there is nothing there."""
    def __init__(self, **d): self.__dict__.update(d)
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return Any()
    def __call__(self, *a, **k): return None
    def __bool__(self): return False
    def __enter__(self): return self
    def __exit__(self, *a): return False


host, h = begin("forget", stream_mode=["open OBS", "wait 10 minutes", "open Twitch"]); host.addons["habits"] = h
say(h, "Let me teach you a routine called Podcast Setup"); say(h, "open Audacity"); h.begin("stream mode"); until(lambda: h.state["course"]["at"] == 1)
forget, found = method("privacy.py", "Privacy", "wipe", "found", re=re, Path=Path, pc=pc, FILES=[x for x in privacy.FILES if x[0] == "habits.json"], Trouble=Trouble, unfinished=lambda *a: [], copies=lambda *a: [])
timers = types.SimpleNamespace(ringing=[], all=[], put=lambda x: None); host.s = types.SimpleNamespace(timers=timers, notes=types.SimpleNamespace(all=lambda *a: []), terppilot=Any())
me = types.SimpleNamespace(host=host, found=lambda: [], lately=lambda n: None, agents=lambda n: ("", 0), notes=lambda n: [], gone=lambda p: p.unlink(missing_ok=True) or True, elsewhere=lambda: "")
bad = gives(lambda: forget(me, {}, None)); until(lambda: not h.running, 2)
ok("forget everything: the run ends", bad is None and not h.running, (bad, h.running)); h.stop(); over(h)
ok("nothing of it is left, in the file either", not h.state["course"] and "OBS" not in "".join(p.read_text("utf-8") for p in host.data.glob("*.json")))
ok("and the lesson is gone too", not h.lesson.open() and not h.lesson.steps(), h.lesson.steps())
ok("no saved request is left to report", not found(me), found(me))
h.state["course"] = course.new("", ["message Sam", "open Twitch"]); h.save()
ok("one long request is kept as well, so he is told that there is something", found(me), found(me)); h.close()

# ---- the file
for name, bad in dict(null=None, text="x", list=[1], empty={}).items():
    host, h = begin(f"file-{name}", dict(routines={"stream mode": dict(steps=FOUR)}, course=bad))
    ok(f"a damaged run ({name}) does not cost him his routines", "stream mode" in h.state["routines"] and h.quick("open Twitch") is None and h.around() is not None, h.state); h.close()
RUN = course.new("stream mode", FOUR)
for name, more in dict(at=dict(at="2"), state=dict(state=["done", 7]), when=dict(when="now"), cues=dict(cues=[1, 2, 3, 4]), what=dict(what=[1]), steps=dict(steps="open OBS"), how=dict(how=5), taught=dict(taught=True)).items():
    host, h = begin(f"run-{name}", dict(routines={"stream mode": dict(steps=FOUR)}, course=dict(RUN, **more)))
    e = gives(lambda: (h.whole("open Twitch"), h.around(), h.show(), say(h, "where did stream mode stop"), h.clicked(dict(do="course", act="resume")), over(h)))
    ok(f"a run with a wrong {name!r} breaks nothing", e is None and not h.running, repr(e)); h.close()
host, h = begin("old", dict(routines={"stream mode": dict(steps=FOUR)}, watchers=[], schedules=[], missed=[], late=[], next=3))
ok("a file from before there were runs", h.state["course"] == {} and h.state["next"] == 3 and gives(h.show) is None); h.begin("stream mode"); over(h); ok("and it runs", host.did == FOUR); h.close()
host, h = begin("odd", dict(routines={"stream mode": dict(steps=FOUR), "bad": dict(), "worse": "open OBS", "none": dict(steps=[None, 3])}))
e = gives(lambda: h.whole("open Twitch")) if hasattr(h, "whole") else None
ok("one damaged routine does not break every other request (pilot.py asks whole() without door.py)", e is None, repr(e))
e = gives(lambda: say(h, "stream mode")); over(h); ok("and the sound one still runs", e is None and host.did == FOUR, (repr(e), host.did)); h.close()

# ---- one he showed by hand
FIELD = dict(do="set", name="To", label="To", role="Edit", app="chrome.exe", title="Mail", url="", side=[], near=[], other=False, asks=False, text="Sam Lee", add=False, empty=True, on=None, of=1, keys="", path=[])
PUT = "type Sam Lee into To"
SHOWN = dict(steps=[PUT, "click Next", "click Send"], order=["sam lee"], blanks={"sam lee": "Sam Lee"},
             taught={PUT: dict(FIELD, **{"as": "to"}), "click Next": dict(FIELD, do="click", name="Next", role="Button", **{"as": ""}), "click Send": dict(FIELD, do="click", name="Send", role="Button", asks=True, **{"as": ""})})
def by_hand(name):
    host, h = begin(name); h.write({"send the report to ...": json.loads(json.dumps(SHOWN))}); t = teach.Teach(host); host.teach, host.addons["teach"], host.habits, host.addons["habits"] = t, t, h, h
    host.took = []
    def step(text):                             # as teach.step does it: what was made ready is used up
        host.took.append(t.armed and t.armed[1]); t.armed = None
    host.on_do = step
    return host, h, t
host, h, t = by_hand("shown"); host.said = "Send the report to Priya Shah"; NAME = "send the report to ..."
e = gives(lambda: h.begin(NAME, {"sam lee": "priya shah"})); over(h)
ok("a routine he showed: every step is made ready", e is None and len(host.took) == 3 and all(host.took), (repr(e), host.took))
asks = list(host.did); host.did.clear(); host.took.clear(); send = asks[-1] if asks else ""
host.answers[send] = [FAIL]; host.said = "Send the report to Priya Shah"; h.begin(NAME, {"sam lee": "priya shah"}); over(h); until(lambda: t.armed is None)
host.said = "try again"; t.filled, t.typed = {}, None; had, e = len(host.took), gives(lambda: h.pick_up("resume")); over(h)
ok("it stopped, and is picked up at that step, with his capitals", e is None and host.did[-1] == send and len(host.took) == had + 1 and host.took[-1], (repr(e), host.did))
ok("before Send he still hears who it goes to", "Priya Shah" in str(t.filled) or "Priya Shah" in str(t.typed), (t.filled, t.typed))
ok("nothing stays made ready for his next words", t.armed is None)
h.close()

# ---- what app.py does while a step waits. It cannot be loaded everywhere, so its own functions are taken out of it
host, h = begin("app", stream_mode=["wait 10 minutes", "open OBS"]); host.addons["habits"] = h; h.begin("stream mode")
hung = []
host.busy, host.stop = h.busy, lambda *a, **k: h.stop()


class App(Any):
    """What these functions ask of the rest of the app: a small one about the routines is the real one, wherever it is, and of all else there is nothing."""
    def __getattr__(self, name):
        try: f, = method("app.py", "Session", name, door=door, words=words)
        except StopIteration: return super().__getattr__(name)
        return types.MethodType(f, self) if "habits" in f.__code__.co_consts and f.__code__.co_argcount == 1 else super().__getattr__(name)


app = App(host=host, terppilot=Any(roll=Any(on=False)), followed=lambda: None, his_part=lambda: "", active=None, pending=None)
running, = method("app.py", "Session", "running", words=words, extras=extras, door=door)
ok("he says 'stop' while a routine waits: there is something to stop", running(app, "stop") and running(app, "stop it"))
app.terppilot.roll.on = True; ok("also while a page scrolls by itself", running(app, "stop") and not running(app, "open Twitch")); app.terppilot.roll.on = False
ok("but 'cancel that, open Twitch' and other words are not about it", not running(app, "open Twitch"))
limits, end, finish = method("app.py", "Session", "limits", "end", "finish", time=time, extras=extras, door=door, COMPANY=7200, threading=threading, held=Any(), glide=Any(), spare_voice=Any(), silent=Any(), ASLEEP="",
                             meter=types.SimpleNamespace(limit=lambda data, name: dict(silence=3, longest=0)[name], book=Any()))
app = App(host=host, state="live", call=1, data=host.data, mode="", idle=0, wrote=time.perf_counter() - 400, moved=time.time() - 400, his=time.time() - 400, counted=time.monotonic(), warned=0, door=threading.RLock(),
          desktop=Any(eager=True), stop=lambda **k: h.stop(), his_part=lambda: "", active=None, pending=None, speaking=False)
app.end = lambda *a, **k: (hung.append(1), end(app, *a, **k)); app.finish = lambda *a, **k: finish(app, *a, **k)
e = gives(lambda: limits(app)); time.sleep(.3)
ok("nobody speaks for three minutes: the call hangs up, and the waiting routine goes on", e is None and hung and app.state == "idle" and h.running == {"stream mode"}, (repr(e), hung, h.state["course"]))
h.stop(); over(h); h.close()

# ---- how long it takes. door.py gives quick() half a second while he speaks, and four otherwise
draw = random.Random(3); pool = "open the chat with recording stream mode step move wait until says and then after to Sam Twitch Discord volume first second add remove".split()
host, h = begin("many", **{f"routine number {n}": [" ".join(draw.choices(pool, k=8)) + (" {who}" if n % 3 == 0 else "") for _ in range(25)] for n in range(100)})
h.state["course"] = dict(course.new("routine number 7", h.steps("routine number 7")), how="failed", at=3)
slowest = ("", 0)
for text in ["open Twitch", "in routine number 7 move step 4 to the start", "routine number 9 for Sam", " ".join(draw.choices(pool, k=60)), " ".join(draw.choices(pool, k=1000)), "First " + ", then ".join(["open Twitch"] * 200)]:
    took = min((lambda t: (h.quick(text), time.thread_time() - t)[1])(time.thread_time()) for _ in range(2)); slowest = max(slowest, (text[:40], took), key=lambda x: x[1])
print("slowest", slowest); ok("quick() with a hundred routines of 25 steps is far from the time limit", slowest[1] < .5, slowest); h.close()
print(f"{count[0]}/{count[1]}"); sys.exit(count[0] != count[1])
