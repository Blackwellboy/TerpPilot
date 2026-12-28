"""What thousands of random sequences of starting, failing, stopping, changing, deleting and restarting routines found, each cut down to its smallest form.
The real Habits with a host that writes down what it is asked to do.

    python lab/runsfuzz_test.py
"""
from here import ROOT, SCRATCH
import json, shutil, sys, threading, time
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path

from habits import Habits, Trouble

HOME, count = Path(SCRATCH + "/runsfuzz"), [0, 0]
shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name:90}", "" if good else str(note)[:500])


class Host:
    def __init__(self, name):
        self.data, self.said, self.yes, self.desktop, self.addons = HOME / name, "", True, None, {}
        self.data.mkdir(exist_ok=True)
        self.told, self.did, self.answers, self.pushed = [], [], {}, []
    def push(self, **d): json.dumps(d); self.pushed.append(d)
    def say(self, text, exact=False): self.told.append(text)
    def quote(self, text): self.told.append(text)
    def log(self, kind, **d): pass
    def approve(self, what, item=""): return self.yes
    def do(self, text, **more):
        self.did.append(text)
        r = self.answers.get(text)
        return r.pop(0) if r else dict(status="done", steps=[dict(do="click")])


class Mine(Habits):
    window = ""
    def shown(self, hwnd=None): return self.window
    def programs(self): return set()


def begin(name, **routines):
    host = Host(name); h = Mine(host)
    h.write({n.replace("_", " "): dict(steps=s) for n, s in routines.items()})
    return host, h


def over(h):
    end = time.monotonic() + 8
    while (h.running or any(t.name.endswith("(go)") for t in threading.enumerate())) and time.monotonic() < end: time.sleep(.002)


def say(h, text):
    """His words, the short way if there is one, and then until nothing runs any more."""
    h.host.said, step = text, h.quick(text)
    if not step: h.touched = False; h.noted(text, dict(status="done", steps=[dict(do="click")])); return None
    try: back = h.serve(dict(step))
    except Trouble as e: back = e
    h.noted(text, dict(status="done", steps=[step])); over(h)
    return back


FAIL, LATE, STOPPED = dict(status="failed", say="it did not load"), dict(status="failed", say="too slow", late=True), dict(status="stopped")
OUTER = dict(morning=["open my mail", "run stream mode", "open Notepad"], stream_mode=["open OBS", "open Twitch"])

# ---- a routine inside another one, changed after the outer one stopped
for name, change in dict(changed=lambda h: say(h, "in stream mode, replace step two with open YouTube"), deleted=lambda h: h.clicked(dict(do="remove", name="stream mode"))).items():
    host, h = begin(f"inner-{name}", **OUTER); host.answers["open OBS"] = [LATE]; say(h, "start morning"); change(h); had = len(host.did); back = say(h, "go on with morning")
    ok(f"the routine inside was {name}: what it was before is not done any more", isinstance(back, Trouble) and "changed" in str(back) and host.did[had:] == [], (back, host.did)); h.close()
    if name == "changed":
        host, h = begin("inner-over", **OUTER); host.answers["open OBS"] = [LATE]; say(h, "start morning"); change(h); had = len(host.did); say(h, "start over")
        ok("and 'start over' does it as it is now", host.did[had:] == ["open my mail", "open OBS", "open YouTube", "open Notepad"], host.did[had:]); h.close()
host, h = begin("inner-if", morning=["open my mail", "if it says Offline, run stream mode"], stream_mode=["open OBS"]); h.window = "Offline"; host.answers["open my mail"] = [LATE]; say(h, "start morning")
h.write({"stream mode": dict(steps=["open YouTube"])}); back = say(h, "try again")
ok("the same where it runs inside an if", isinstance(back, Trouble) and host.did == ["open my mail"], (back, host.did)); h.close()
host, h = begin("inner-same", **OUTER, focus=["mute Discord"]); host.answers["open OBS"] = [LATE]; say(h, "start morning"); say(h, "remove step one from focus"); h.write({"focus": dict(steps=["close Slack"])}); h.close()
host = Host("inner-same"); h = Mine(host); say(h, "go on with morning")
ok("another routine was changed: it goes on, also after a restart", host.did == ["open OBS", "open Twitch", "open Notepad"], host.did); h.close()
host, h = begin("inner-half", morning=["if it says Offline, run stream mode, otherwise open Notepad", "mute Discord"], stream_mode=["open OBS", "open Twitch"]); h.window = "Offline"; host.answers["open Twitch"] = [FAIL]; say(h, "start morning"); h.close()
host = Host("inner-half"); h = Mine(host); h.window = "Online"; say(h, "try again")
ok("half of an if was done, and then a restart: the half that was done is not done again", host.did == ["open Twitch", "mute Discord"], host.did); h.close()
host, h = begin("inner-blank", send_update=["open the chat with {who}", "run stream mode", "write {topic} is ready"], stream_mode=["open OBS"]); host.answers["open OBS"] = [LATE]; say(h, "send update to Sam about the launch"); say(h, "try again")
ok("one with blanks goes on with the same words in them", host.did[-2:] == ["open OBS", "write the launch is ready"], host.did); h.close()

# ---- a new name for one that stopped
host, h = begin("rename", stream_mode=["open OBS", "open Twitch"]); host.answers["open Twitch"] = [LATE]; say(h, "start stream mode"); say(h, "rename stream mode to go live")
kept = json.loads((host.data / "habits.json").read_text("utf-8")); h.close()
ok("renamed after it stopped: the run has the new name in the file as well", kept["course"]["name"] == "go live" and list(kept["routines"]) == ["go live"], kept)
host = Host("rename"); h = Mine(host); back = say(h, "try again")
ok("so it goes on after a restart", host.did == ["open Twitch"], (back, host.did)); h.close()

# ---- what he is told about it
host, h = begin("planned", stream_mode=["open OBS", "open Twitch", "if it says Offline, stop", "mute Discord", "close Slack"]); h.window = "Offline"; host.answers["open OBS"] = [FAIL]; say(h, "start stream mode")
ok("one step failed and it ended as planned: what was left out is not counted as done", host.told and "2 of 5 done" in host.told[-1], host.told); h.close()
host, h = begin("one", stream_mode=["ask me before you go on", "open OBS", "open Twitch"]); host.yes = False; say(h, "start stream mode"); say(h, "do step three again")
ok("one step out of the middle was done and others wait: it is not 'ready'", host.did == ["open Twitch"] and "is ready" not in host.told[-1] and "step 1 of 3" in host.told[-1], host.told)
host, h2 = begin("two", stream_mode=["open OBS", "open Twitch", "mute Discord"]); host.answers["open Twitch"] = [FAIL]; say(h2, "start stream mode"); say(h2, "do step one again")
ok("nor where another one did not work", "is ready" not in host.told[-1] and "step 2, open Twitch, did not work" in host.told[-1], host.told); h.close()
say(h2, "try again"); ok("and once that is done it is", host.did[-1] == "open Twitch" and "is ready" in host.told[-1], host.told); h2.close()
host, h = begin("left", stream_mode=["ask me before you go on", "if it says Offline, stop", "open Twitch"]); host.yes = False; h.window = "Offline"; say(h, "start stream mode"); say(h, "do step three again"); say(h, "do step one again") if host.did else None
host.yes = True; say(h, "go on with stream mode"); state = h.state["course"]["state"]
ok("a step that was done does not count as left out when it ends as planned", host.did == ["open Twitch"] and state[2] == "done", (state, host.did, host.told)); h.close()
print(f"{count[0]}/{count[1]}"); sys.exit(count[0] != count[1])
