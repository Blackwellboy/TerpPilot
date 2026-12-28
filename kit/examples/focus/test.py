"""The timer with a pretend Windows setting: the real one is only asked, never changed."""
import json
import time
import sys
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

a, host = load(__file__)
real = a.real
assert a.module.quiet.off() in (True, False)


class Quiet:                                    # the setting, and whether Windows listens to it
    value, listens = None, True
    setting = lambda self: self.value
    off = lambda self: self.value == 0 and self.listens

    def put(self, value):
        self.value = value


q = a.module.quiet = Quiet()


def fails(says, *what):
    try:
        a.serve(*what, None)
    except RuntimeError as e:
        assert says in str(e), e
    else:
        raise SystemExit(f"{what} should not have worked")


do = lambda **step: a.serve(dict(step, do="focus"), None)
wait = lambda minutes: (real.ring(minutes), time.sleep(60 * minutes + .3))

told = do(act="start", minutes=25, on="the report")
assert "on the report" in told and "Notifications are off" in told and q.value == 0, told
assert "25 minutes left" in a.around() and do(act="left") == "25 minutes left on the report."
assert do(act="more", minutes=10) == "35 minutes left."
a.stop()
assert real.end, "a stop meant for something else ended it"
wait(.005)
assert host.aloud == ["Focus time is over: 35 minutes on the report. Notifications are back on."], host.aloud
assert q.value is None and not real.was.exists() and a.around() == ""

# made longer at the last moment: the old end says nothing
do(act="start", minutes=1)
old = real.end
real.ring(5)
real.up(old)
real.up(real.end)                               # only a look at the clock, which has some minutes to go
assert len(host.aloud) == 1 and "Notifications are back on" in do(act="end") and q.value is None
fails("no focus time", dict(act="left"))
fails("between one minute", dict(act="start", minutes=0.2))
do(act="start", quiet=False)
fails("cannot dance", dict(act="dance"))
assert q.value is None, "notifications were touched although the user wanted them on"
do(act="end")

q.value = 0                                     # the user had them off before
do(act="start")
assert "back on" not in do(act="end") and q.value == 0
q.value = 1
do(act="start")
q.value = 1                                     # the user switched them on in the middle
assert "Notifications are off" in do(act="start") and q.value == 0, "it said off while they were on"
do(act="start")                                 # twice in a row: what it was before is not forgotten
assert "back on" in do(act="end") and q.value == 1
q.listens = False
assert "still come" in do(act="start") and q.value == 1 and not real.was.exists()
do(act="end")

q.listens = True                                # cut off in the middle: the next start puts it back
do(act="start")
real.bell.cancel()
assert json.loads(real.was.read_text("utf-8")) == 1 and q.value == 0
type(real)(real.host)
assert q.value == 1 and not real.was.exists()
do(act="start")
a.close()
assert q.value == 1

assert a.quick("focus for 25 minutes", None) == dict(do="focus", act="start", minutes=25)
assert a.quick("start a forty five minute focus session", None)["minutes"] == 45
assert a.quick("start a pomodoro", None)["minutes"] == 25
assert a.quick("stop focusing", None)["act"] == "end"
assert not any(a.quick(x, None) for x in ("set a timer for ten minutes", "focus", "focus the window", "stop"))
print("ok")
