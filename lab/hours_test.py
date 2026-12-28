"""The add-on that counts how long each program was in front, inside TerpPilot: the real session, host, privacy and planner's door. Windows is a stand-in, and no window is looked at.
    python lab/hours_test.py"""
import json, os, subprocess, sys, time
from types import SimpleNamespace as Fake
import soak_test as S                       # first: its stand-ins for the driver, the brain and the internet
import app, desktop, extras, parts, sent
check, how, ask, asked = S.check, S.how, S.ask, []

r = subprocess.run([sys.executable, str(extras.find("hours") / "test.py")], capture_output=True, text=True, encoding="utf-8", errors="replace"); check("the add-on by itself", r.returncode == 0, (r.stdout + r.stderr)[-900:])

# ---- which windows nothing is noted about
veiled, his = [False], [False]; look = Fake(private=lambda hwnd: his[0]); was, sent.BOOK.shut = sent.BOOK.shut, lambda hwnd: veiled[0]
seen = []
for veiled[0], his[0] in ((False, False), (True, False), (False, True)): seen.append(desktop.Desktop.shy(look, 7))
sent.BOOK.shut = was; check("a private window of a browser and one he keeps private are both left out", seen == [False, True, True], seen)

# ---- through the whole app
how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"], parts.NOW["addons"]["extra"] = "none", "off", ["privacy", "memory"], ["hours"]
s = app.Session(S.push, set(), S.OUT / "data/calls"); a = s.host.addons.get("hours"); check("it is there", isinstance(a, extras.Extra), s.host.failed)
yes = [False]; s.approve = s.host.approve = lambda what, item="", who="", many=(): asked.append((what, who)) or yes[0]
real, file = a.real, s.data / "addons-data/hours/hours.json"; m = sys.modules[type(real).__module__]; real.over = True; real.wake.set()
NOON = time.mktime((*time.localtime()[:3], 12, 0, 0, 0, 0, -1)) - time.time(); m.time = Fake(time=time.time, monotonic=time.monotonic, strftime=time.strftime, localtime=lambda at: time.localtime(at + NOON))        # or it fails just after midnight
m.front = Fake(quiet=lambda: 0, locked=lambda: False, window=lambda: 7, program=lambda hwnd: "excel")
r = ask(s, "count my hours"); check("a no: it counts nothing", asked == [("Count how long you use each program", "The add-on hours")] and not real.on and not file.exists(), (asked, r))
yes[0] = True; r = ask(s, "count my hours"); check("a yes: it counts", real.on and file.exists(), r)
def fill(): now = time.time(); real.add("winword", 1200, now - 900); real.add("excel", 300, now - 60); real.save()
day = lambda: {k: v for d in json.loads(file.read_text("utf-8"))["days"].values() for k, v in d["apps"].items()} if file.exists() else None
real.before = 0; fill(); how(claude="offline"); r = ask(s, "How long was I in Word today?"); check("the answer needs no model", r[0] == "done" and "20 minutes in Word today" in r[1], r)
r = ask(s, "Where did my time go today?"); check("and all of it", "Word 20 minutes" in r[1] and "Excel 5 minutes" in r[1], r); how()
log = "".join(p.read_text("utf-8", "replace") for p in (S.OUT / "data/calls").glob("*.jsonl")); check("what it told is in no log", "Word today" in log and "20 minutes" not in log and "winword" not in log, log[-600:])
r = ask(s, "forget the last ten minutes"); check("forget the last ten minutes takes what was counted in them, and only that", day() == {"winword": 1200} and "Done" in r[1], (day(), r))
forget, real.wipe = real.wipe, lambda since: 1 / 0; r = ask(s, "forget the last ten minutes"); check("one that cannot forget is named, and nobody says it was forgotten", "add-on hours" in r[1] and "Done" not in r[1], r); real.wipe = forget
fill(); r = ask(s, "delete everything you have on me"); real.add("excel", 60, time.time()); real.save(); real.look(); check("delete everything takes the file and ends the count", not file.exists() and not real.on, (day(), real.on, r))
s.host.close(); print("FAILED: " + ", ".join(S.failed) if S.failed else "hours: all good", flush=True); os._exit(bool(S.failed))
