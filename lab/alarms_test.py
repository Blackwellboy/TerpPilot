"""Alarms and reminders at clock times: what he says, when it rings, and what he answers. No model, no window, no sound, and nothing on Windows' list.

    python lab/alarms_test.py [part ...]      parts: words clock ringing answers habits planner down odd moved
"""
from here import LAB, ROOT, SCRATCH
import datetime as dt, json, os, shutil, subprocess, sys, threading, time
sys.path[:0] = [ROOT, LAB]; LAB_DIR = LAB; sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
from types import SimpleNamespace as Fake
LAB = os.environ.setdefault("TERPPILOT_LAB", "alarms"); HOME = Path(SCRATCH + "/alarms-test") / LAB
import app, habits, injection_test, pc, reflex, when
PAGE = injection_test.Page()
PARTS, count = sys.argv[1:], [0, 0]


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1; print("PASS" if good else "FAIL", f"{name:74}", note if note != "" and not good else "", flush=True)


def until(test, wait=3.0):
    end = time.time() + wait
    while not test() and time.time() < end: time.sleep(.005)
    return test()


class Clock:
    """The time as the program sees it. Real waiting is not touched, so whoever sets it has to poke the timers."""
    def __init__(self, *at): self.at = dt.datetime(*at).timestamp()
    def time(self): return self.at
    def __getattr__(self, name): return getattr(time, name)
    def __enter__(self): when.time = pc.time = app.time = habits.time = self; return self
    def __exit__(self, *_): when.time = pc.time = app.time = habits.time = time
    def go(self, timers, *at): self.at = dt.datetime(*at).timestamp() if at else self.at; pc.k.SetEvent(timers.poke); time.sleep(.03)


# It is Wednesday, December 23, 2026, two in the afternoon
SAID = {
    "Wake me up at 6:30.": ("12-24 06:30", "alarm"), "wake me up at six thirty": ("12-24 06:30", "alarm"), "wake me at seven": ("12-24 07:00", "alarm"), "Wake me at 0700": ("12-24 07:00", "alarm"),
    "Wake me up tomorrow at half past six in the morning": ("12-24 06:30", "alarm"), "can you wake me up at 6 please": ("12-24 06:00", "alarm"), "wake me at noon": ("12-24 12:00", "alarm"), "Wake me at half past six.": ("12-24 06:30", "alarm"),
    "Set an alarm for 7 a.m.": ("12-24 07:00", "alarm"), "set an alarm for quarter to seven tomorrow": ("12-24 06:45", "alarm"), "set an alarm for 5 pm called laundry": ("12-23 17:00", "alarm", "laundry"),
    "set a 6 am alarm": ("12-24 06:00", "alarm"), "Set an alarm for every weekday at 6:45": ("12-24 06:45", "alarm", "Alarm", [0, 1, 2, 3, 4]), "set a daily alarm for 8": ("12-24 08:00", "alarm", "Alarm", [0, 1, 2, 3, 4, 5, 6]),
    "wake me every Saturday at ten": ("12-26 10:00", "alarm", "Alarm", [5]), "Remind me at five to call Mom": ("12-23 17:00", "reminder", "to call Mom"), "Remind me to call mom at five o'clock": ("12-23 17:00", "reminder", "to call mom"),
    "remind me at 17:30 to take out the trash": ("12-23 17:30", "reminder", "to take out the trash"), "remind me tomorrow at nine to send the invoice": ("12-24 09:00", "reminder", "to send the invoice"),
    "Remind me tomorrow to call at nine in the morning": ("12-24 09:00", "reminder", "to call"), "remind me on Friday at 3 to pick up the kids": ("12-25 15:00", "reminder", "to pick up the kids"),
    "remind me on Friday to pick up the kids at 3": ("12-25 15:00", "reminder", "to pick up the kids"), "remind me on Friday to pay the rent": ("12-25 09:00", "reminder", "to pay the rent"),
    "remind me on December 31st at noon to order the cake": ("12-31 12:00", "reminder", "to order the cake"), "remind me on the 31st to pay the rent": ("12-31 09:00", "reminder", "to pay the rent"),
    "remind me on 24 December at 5 pm to wrap the presents": ("12-24 17:00", "reminder", "to wrap the presents"), "remind me on March 3 at 10:15 to renew the domain": ("2027-03-03 10:15", "reminder", "to renew the domain"),
    "remind me on February 29 at 9 to celebrate": ("2028-02-29 09:00", "reminder", "to celebrate"), "Remind me every day at nine to take my pills": ("12-24 09:00", "reminder", "to take my pills", [0, 1, 2, 3, 4, 5, 6]),
    "every day at nine remind me to take my pills": ("12-24 09:00", "reminder", "to take my pills", [0, 1, 2, 3, 4, 5, 6]), "remind me every day to take my pills at nine": ("12-24 09:00", "reminder", "to take my pills", [0, 1, 2, 3, 4, 5, 6]),
    "remind me every weekday at nine to check the mail": ("12-24 09:00", "reminder", "to check the mail", [0, 1, 2, 3, 4]), "remind me every Monday and Thursday at 6 pm to go to the gym": ("12-24 18:00", "reminder", "to go to the gym", [0, 3]),
    "remind me on Tuesdays at 8 pm to put the bins out": ("12-29 20:00", "reminder", "to put the bins out", [1]), "remind me every hour to drink water": ("12-23 15:00", "reminder", "to drink water"),
    "remind me every 45 minutes to stand up": ("12-23 14:45", "reminder", "to stand up"), "remind me in three days to call the bank": ("12-26 14:00", "reminder", "to call the bank"),
    "remind me in two weeks at 10 am to call the bank": ("2027-01-06 10:00", "reminder", "to call the bank"), "remind me tonight at eight to watch the game": ("12-23 20:00", "reminder", "to watch the game"),
    "remind me this evening at 7 to call grandma": ("12-23 19:00", "reminder", "to call grandma"), "remind me at midnight to post it": ("12-24 00:00", "reminder", "to post it"),
    "remind me the day after tomorrow at 4 pm about the dentist": ("12-25 16:00", "reminder", "the dentist"), "tomorrow at 10 remind me to call the plumber": ("12-24 10:00", "reminder", "to call the plumber"),
    "set a reminder to feed the cat at 6 pm": ("12-23 18:00", "reminder", "to feed the cat"), "remind me at twenty past four that the oven is on": ("12-23 16:20", "reminder", "the oven is on"),
    "remind me at 1 in the morning to check the upload": ("12-24 01:00", "reminder", "to check the upload"), "remind me tomorrow night at 12 to go to bed": ("12-25 00:00", "reminder", "to go to bed"),
    "remind me at 5 to be home at 6": ("12-23 17:00", "reminder", "to be home at 6"), "remind me to buy a ticket for Friday at five": ("12-23 17:00", "reminder", "to buy a ticket for Friday"), "remind me on Wednesday at 1 pm to call": ("12-30 13:00", "reminder", "to call"),
}
BRAIN = ["remind me at nine to call Ana in the evening", "remind me at 9 to water the plants at night", "remind me in the morning to check the page and tell me what it says", "Remind me at nine to check the page and tell me what it says", "remind me tomorrow to call", "remind me to send the video to Sam in the morning", "remind me at five to call mom and buy milk",
         "remind me every day to take my pills", "set an alarm", "wake me up", "remind me next Friday at 3 to call", "remind me every month on the 3rd to pay rent", "remind me to pay rent every 1st at nine", "remind me about this at five", "remind me at 25:00 to call",
         "remind me on February 30 at 9 to call", "wake me at 7 and play music", "remind me at five to turn off the alarm", "remind me tomorrow morning at 7 pm to call", "set the alarm on the page to seven", "play the alarm song at 7", "remind me when the download is done",
         "remind me at five", "remind me to buy four tickets", "remind me at five to call mom tomorrow", "remind me on Friday at midnight to post", "remind me every other day at nine to run", "set the time to 7", "wake me when it is done", "what is a wake word"]

# A wrong time that is set without a word is the worst of all. Said at two in the afternoon, like the others
SAID_SLIPS = {
    "Set an alarm for 0630": ("12-24 06:30", "alarm"), "wake me at ten to seven": ("12-24 06:50", "alarm"), "set an alarm for 20 minutes to seven pm": ("12-23 18:40", "alarm"), "remind me tomorrow at ten to noon to eat": ("12-24 11:50", "reminder", "to eat"),
    "remind me at a quarter to midnight to go to bed": ("12-23 23:45", "reminder", "to go to bed"), "remind me at quarter past midnight to go to bed": ("12-24 00:15", "reminder", "to go to bed"), "wake me up at quarter to 12 at night": ("12-23 23:45", "alarm"),
    "Okay so, um, wake me up at like seven": ("12-24 07:00", "alarm"), "Set a reminder for tomorrow at 10 a.m. to water the plants.": ("12-24 10:00", "reminder", "to water the plants"), "remind me to go to the ER at 5 pm": ("12-23 17:00", "reminder", "to go to the ER"),
    "remind me to call her at 6 pm": ("12-23 18:00", "reminder", "to call her"), "set a laundry alarm for 5 pm": ("12-23 17:00", "alarm", "laundry"), "7 am alarm": ("12-24 07:00", "alarm"),
}
BRAIN_SLIPS = ["wake me at quarter to 12 pm", "remind me to leave at 5 or 5:30 pm", "Set an alarm for 6 AM, no, 7 AM.", "Remind me to call mom at 4 pm, no, 5 pm", "Remind me to call mom at 4 pm, I mean 5 pm", "remind me to call mom at 4 actually 5 pm", "remind me at 5 to call mom, actually at 6", "remind me to leave at 3 or 3:30 pm",
               "wake me up at six, seven", "wake me up at six to seven", "wake me up at quarter to 12 am", "remind me tomorrow at quarter to 12 pm to eat", "no alarm at seven", "cancel alarm at 7", "delete alarm at 7 am", "snooze alarm for ten minutes", "change alarm for 7 am",
               "the alarm at seven", "my 7 am alarm", "the fire alarm at 3 am", "set the other alarm for 5 pm", "remind me that the store closes at 9 pm", "remind me that the meeting is at 3 pm", "remind me to take the bus that leaves at 6 pm", "remind me about my 3 pm",
               "remind me to phone home at half seven tonight", "remind me to check the post tomorrow arvo at four", "remind me to pay rent Friday week at noon", "remind me to book a cab a week on Monday at ten",
               "remind me to ring Mum in a fortnight at five", "remind me to call in a week's time at nine", "remind me to call on Diwali at ten", "remind me to check in on Anzac Day at five", "remind me to call on Hogmanay at six",
               "remind me about the 3 pm meeting on Friday",
               "remind me to see médico el viernes at 10 am", "remind me to pay rent mañana at 5 pm", "remind me at 5 pm to call home demain", "remind me to call home am Mittwoch at 6 pm"]
SAID |= SAID_SLIPS; BRAIN += BRAIN_SLIPS


def odd_():
    """What a planner writes besides the forms it was shown, and the quarter hour before twelve."""
    at = lambda r: dt.datetime.fromtimestamp(r["at"]).strftime("%m-%d %H:%M")
    with Clock(2026, 12, 23, 9, 0) as c:
        for text, want in {"remind me at quarter to twelve at night to lock up": "12-23 23:45", "remind me at quarter to 1 pm to eat": "12-23 12:45"}.items():
            hit = reflex.find(text, PAGE); got = hit and at(when.row(hit.value, c.at)); ok(text, got == want, got)
        for days, want in (("mon, wed", [0, 2]), ("Mon-Fri", [0, 1, 2, 3, 4]), ("monday through thursday", [0, 1, 2, 3]), (["fri-mon"], [0, 4, 5, 6]), (["weekdays"], [0, 1, 2, 3, 4]), (["weekends", "wed"], [2, 5, 6]), ("every day", list(range(7))), ("Tuesdays and Thursdays", [1, 3]), ([0, 6], [0, 6]), ("mon", [0])):
            try: got = when.row(dict(at="09:00", days=days), c.at)["days"]
            except ValueError as e: got = str(e)
            ok(f"days {days!r}", got == want, got)
        for days in ("monthly", ["mon", "someday"], "sometimes", ["mon", 9]):
            try: got = when.row(dict(at="09:00", days=days), c.at)["days"]
            except ValueError as e: got = ""
            ok(f"days {days!r}: refused, not half of it", not got, got)
        ok("7 AM needs no minutes", at(when.row(dict(at="7 AM"), c.at)) == "12-24 07:00")
        host = Fake(data=HOME / "odd", said="open my calendar every weekday at five past six", desktop=None, push=lambda **k: None, log=lambda *a, **k: None, approve=lambda *a, **k: True, private=lambda: None); (HOME / "odd").mkdir(parents=True, exist_ok=True); h = habits.Habits(host)
        for step, want in ((dict(at="6:05 PM", days="weekdays"), ("18:05", [0, 1, 2, 3, 4])), (dict(at="09:00", days="mon, wed"), ("09:00", [0, 2])), (dict(at="09:00:00", days=["Mon-Fri"]), ("09:00", [0, 1, 2, 3, 4]))):
            h.state["schedules"].clear()
            try: h.schedule(dict(step, request="open my calendar"), None); got = [(x["at"], x["days"]) for x in h.state["schedules"]]
            except (pc.Trouble, KeyError) as e: got = str(e)
            ok(f"a request on a schedule: {step}", got == [want], got)
        h.close(); import backup; got = backup.Backup.times(dict(at="7 PM", days="mon, wed")); ok("a backup reads them the same way", got == dict(at="19:00", days=[0, 2]), got)


def words_():
    find = lambda text: reflex.find(text, PAGE)
    def took(do, *a): t = time.perf_counter(); do(*a); return time.perf_counter() - t
    with Clock(2026, 12, 23, 14, 0) as c:
        times, bad = [], 0; find("wake me at 7")
        for text, want in SAID.items():
            hit, got = find(text), None; times.append(1000 * min(took(find, text) for _ in range(3)))         # what is slow is slow each time; one of three alone may only have waited for its turn
            if hit and hit.kind == "timer" and ("at" in hit.value or "every" in hit.value):
                r = when.row(hit.value, c.at); got = (dt.datetime.fromtimestamp(r["at"]).strftime("%Y-%m-%d %H:%M"), r["kind"], r["what"], r.get("days"))
            want = ("2026-" * (len(want[0]) == 11) + want[0], *want[1:], *("Alarm", None)[len(want) - 2:]); bad += got != want
            if got != want: ok(text, False, (got, want))
        ok(f"{len(SAID)} ways to say it: {len(SAID) - bad} at the right moment", not bad and len(SAID) >= 40); ok("each in less than 5 ms", max(times) < 5, max(times)); print(f"     slowest {max(times):.2f} ms, median {sorted(times)[len(times) // 2]:.2f} ms")
        for text in ("wake me every 30 minutes", "set an alarm every 2 hours", "wake me every 10 minutes for 30 minutes", "set an alarm every 2 hours until noon"):
            ok("no indefinite alarm: " + text, not when.asked(text))
        for text in ("remind me every 10 minutes for 30 minutes to stretch", "remind me every ten minutes to drink water for thirty minutes",
                     "set a reminder every 5 minutes for 90 mins", "remind me every hour to check the oven for 1.5 hours",
                     "remind me every 5 minutes to move for another 30min", "remind me every minute to check for a few minutes",
                     "remind me every 5 minutes for 3 times to move", "every 5 minutes remind me to stretch three times"):
            hit = find(text)
            ok("no indefinite reminder: " + text, not (hit and hit.kind == "timer"), hit)
        for text in ("set a reminder for every 10 minutes to stretch", "remind me every ten minutes to check for updates",
                     "remind me to call Sam every ten minutes", "remind me every ten minutes to wait for the second bus",
                     "remind me to go for a walk every ten minutes"):
            hit = find(text)
            ok("an open interval: " + text, hit and hit.kind == "timer" and hit.value.get("every") == 10, hit)
        for job in ("wait for a second bus", "ask for a second opinion"):
            ok("ordinal in reminder subject", when.asked("remind me every ten minutes to " + job) == {"every": 10, "for": "to " + job})
        ok("a second alone is still a limit", not when.asked("remind me every ten minutes for a second"))
        for text in BRAIN:
            hit = find(text); ok("for the brain: " + text, not (hit and hit.kind == "timer"), hit)
        for text, want in {"wake me in twenty minutes": 1200, "wake me in 1.5 hours": 5400, "set an alarm for twenty minutes from now": 1200, "set an alarm for an hour and a half": 5400}.items(): r = find(text); ok(text, r and r.value == dict(seconds=want, alarm=True), r)
        for text, want in {"wake me at 6:30": "the alarm rings at 6:30 AM tomorrow", "remind me every weekday at 9 to call my mom": "I'll remind you every weekday at 9:00 AM to call your mom", "remind me on March 3 at noon to renew": "I'll remind you at 12:00 PM on March 3, 2027 to renew"}.items():
            r = when.told(when.row(find(text).value, c.at), c.at); ok("said back: " + want, r == want, r)
    for now, text, want in (((2026, 12, 23, 22, 0), "wake me at seven", "12-24 07:00"), ((2026, 12, 23, 1, 0), "wake me at seven", "12-23 07:00"), ((2026, 12, 23, 6, 0), "remind me at five to call", "12-23 17:00"), ((2026, 12, 23, 16, 59), "remind me at five to call", "12-23 17:00"),
                            ((2026, 12, 23, 17, 0), "remind me at five to call", "12-24 17:00"), ((2026, 12, 23, 1, 0), "remind me tonight at two to look", "12-23 02:00"), ((2026, 2, 27, 22, 0), "remind me in two days at nine to look", "03-01 09:00"), ((2026, 4, 30, 12, 0), "remind me on the 31st to look", "05-31 09:00")):
        with Clock(*now) as c: r = when.row(find(text).value, c.at)["at"]; ok(f"{text}, said at {now[3]}:{now[4]:02}", dt.datetime.fromtimestamp(r).strftime("%m-%d %H:%M") == want, dt.datetime.fromtimestamp(r))
    for now, want in (((2026, 12, 24, 0, 30), "the alarm rings at 7:00 AM tomorrow, on Friday"), ((2026, 12, 24, 9, 0), "the alarm rings at 7:00 AM tomorrow")):
        with Clock(*now) as c: r = when.told(when.row(dict(at="07:00", on="2026-12-25", alarm=True), c.at), c.at); ok(f"tomorrow, said at {now[3]}:{now[4]:02}", r == want, r)
    for step in (dict(at="7"), dict(at="25:00"), dict(at="07:00", on="2020-01-01"), dict(at="07:00", on="soon"), dict(on="2027-01-01"), dict(at="07:00", days="sometimes"), dict(every=0.1), dict(every="x"), dict(at="07:00", on="2099-01-01"), dict(at=7), dict(at="07:00", days=[9])):
        try: when.row(step, time.time()); got = "taken"
        except (ValueError, TypeError) as e: got = str(e)
        ok(f"refused: {step}", got != "taken", got)
    ok("a planner's other ways to write it", all(dt.datetime.fromtimestamp(when.row(s, time.time())["at"]).strftime("%H:%M") == "18:05" for s in (dict(at="18:05"), dict(at="6:05 PM"), dict(at="18:05:00"), dict(at="18:05", days=["Mon", "friday"]), dict(at="18:05", days="mon"))))


CHANGE = r"""
import sys, datetime as dt; sys.path.insert(0, sys.argv[1]); import when
f = lambda x: dt.datetime.fromtimestamp(x).strftime("%d %H:%M"); out = []
for y, m, d in ((2027, 3, 12), (2026, 10, 30)):
    now = dt.datetime(y, m, d, 12).timestamp(); r = when.row(dict(at="09:00", days="daily"), now); out += [f(x) for x in when.ahead(r, 4)]; out.append(round((when.ahead(r, 4)[3] - now) / 3600))
    out.append(f(when.row(dict(at="02:30", days="daily"), dt.datetime(y, m, d + 1, 12).timestamp())["at"]))
now = dt.datetime(2026, 11, 1, 1, 40, fold=1).timestamp()
for step in (when.asked("wake me at 1 50 am", now), dict(at="01:50"), dict(at="01:50", on="2026-11-01"), dict(at="01:30", on="2026-11-01")):
    try: out.append(f"{(when.row(step, now)['at'] - now) / 60:g} min")
    except ValueError as e: out.append(str(e))
now = dt.datetime(2027, 3, 14, 1, 40).timestamp(); out.append(f"{(when.row(dict(at='02:30'), now)['at'] - now) / 60:g} min")
print(out)
"""


FOLD = r"""
import sys, datetime as dt, json, threading, time
from pathlib import Path
sys.path[:0] = sys.argv[1:3]
import pc, when
class Clock:
    def time(self): return self.at
    def __getattr__(self, name): return getattr(time, name)
clock = when.time = pc.time = Clock()
first = dt.datetime(2027, 11, 7, 1, 30).timestamp()
second = dt.datetime(2027, 11, 7, 1, 30, fold=1).timestamp()
tomorrow = dt.datetime(2027, 11, 8, 1, 30).timestamp()
file = Path(sys.argv[3])
class Bell:
    def shown(self): return shown
    def keep(self, rows): sent.set(); return True
def restart():
    sent.clear()
    t = pc.Timers(file, lambda what, *a: rang.append(what), Bell(), waits=True)
    t.thread.start()
    try:
        if not sent.wait(3): raise RuntimeError("the timer thread did not finish a pass")
    finally:
        t.close()
    return t
sent = threading.Event()
for due, delivered in ((first, False), (second, False), (second, True)):
    shown, rang = [], []
    clock.at = due - 1200
    row = when.row(dict(at="01:30", days="daily"), clock.at)
    file.write_text(json.dumps([row]), "utf-8")       # closed before Windows took the list
    t = restart()
    assert not rang and "on" not in row and t.list == [row] and row["at"] == due
    assert t.listed[t.name(row)][:2] == [[due, "2027-11-07"], [tomorrow, "2027-11-08"]]
    assert restart().list == [row] and not rang         # now with the saved list
    if delivered: shown.append(t.name(row))
    clock.at = due + 60
    t = restart()
    assert rang == ([] if delivered else ["Reminder"]) and t.list == [dict(row, at=tomorrow)]
    t.answer()
    clock.at = second + 120
    assert restart().list == [dict(row, at=tomorrow)] and len(rang) == int(not delivered)
print("once")
"""


def clock_():
    t = when.row(dict(every=1.01), 1700000000.0)
    rings = [t["at"] + n * 60.6 for n in range(14)]
    ok("fractional minutes keep all fourteen Windows reminders distinct", when.ahead(t) == rings)
    ok("catch up at the second ring", when.catch_up(t, rings[1]) == (rings[1], rings[2]))
    ok("a millisecond early still waits for the second ring", when.catch_up(t, rings[1] - .001) == (rings[0], rings[1]))
    env = dict(os.environ, TZ="EST5EDT"); r = subprocess.run([sys.executable, "-c", CHANGE, os.path.dirname(os.path.abspath(when.__file__))], capture_output=True, text=True, env=env).stdout.strip()
    ok("every day at nine stays nine when the clocks change, both ways", "'13 09:00', '14 09:00', '15 09:00', '16 09:00'" in r and "'31 09:00', '01 09:00', '02 09:00', '03 09:00'" in r and "92, " in r and "94, " in r, r)
    ok("the night the clocks go back: ten to two, said in the second hour of it, is in ten minutes, and what is over twice is over", r.endswith("'10 min', '10 min', '10 min', 'that time is already over', '50 min']"), r)
    ok("half past two on the night without one still rings", "'14 03:30'" in r or "'14 01:30'" in r, r)
    p = subprocess.run([sys.executable, "-c", FOLD, ROOT, LAB_DIR, str(HOME / "fold.json")], capture_output=True, text=True, env=env, timeout=30)
    ok("the repeated hour survives restart and rings once, including when Windows rang", p.returncode == 0 and p.stdout.strip() == "once", p.stderr[-500:])


MOVED = r"""
import sys, os, json, time, datetime as dt; sys.path[:0] = sys.argv[1:3]; import pc, when
f = lambda t: dt.datetime.fromtimestamp(t["at"]).strftime("%d %H:%M")
from pathlib import Path
class Clock:
    at = dt.datetime(2027, 3, 1, 20).timestamp()
    def time(self): return self.at
    def __getattr__(self, name): return getattr(time, name)
when.time = pc.time = Clock()
file = Path(sys.argv[3]); file.parent.mkdir(parents=True, exist_ok=True); file.unlink(missing_ok=True); t = pc.Timers(file, lambda *a: None, waits=True)
t.set(dict(at="07:00", on="2027-03-02", alarm=True)); t.set(dict(at="09:00", days="daily")); t.add(3600, "pasta"); was = t.list[2]["at"]; t.thread.start(); time.sleep(.5); t.close()
Path(sys.argv[4]).write_bytes(file.read_bytes()); Path(sys.argv[4] + "2").write_bytes(file.read_bytes())
t = pc.Timers(file, lambda *a: None, waits=True)            # from the file, as after a start
real = dt.datetime.fromtimestamp
class There(dt.datetime):
    west = 3 * 3600           # Windows takes a new zone while a program runs, Python here does not
    @classmethod
    def fromtimestamp(cls, at, *a): return real(at - cls.west, *a)
    def timestamp(self): return dt.datetime(*self.timetuple()[:6]).timestamp() + self.west
    @classmethod
    def combine(cls, d, x): return cls(d.year, d.month, d.day, x.hour, x.minute)
when.dt = type("dt", (), dict(datetime=There, date=dt.date, time=dt.time, timedelta=dt.timedelta))
local = time.localtime; Clock.localtime = lambda self, at: local(at - There.west)
t.moved(); print([There.fromtimestamp(x["at"]).strftime("%d %H:%M") for x in t.list[:2]], t.list[2]["at"] == was)
Clock.at = dt.datetime(2027, 3, 2, 8).timestamp()          # there it is five in the morning, and by the old clock seven is over
rang = []; t = pc.Timers(Path(sys.argv[4]), lambda *a: rang.append(a), waits=True); t.thread.start(); time.sleep(.5); print([There.fromtimestamp(x["at"]).strftime("%d %H:%M") for x in t.list], len(rang)); t.close()
# started at eleven there, when both are over by either clock. listed: what Windows rang for while this program was closed
Clock.at = dt.datetime(2027, 3, 2, 14).timestamp(); old = [x["at"] for x in json.loads(Path(sys.argv[4] + "2").read_text("utf-8"))]
class Bell:
    on = True
    def __init__(self, listed): self.listed = [pc.Timers.name(dict(at=x)) for x in listed]
    def shown(self): return self.listed
    def keep(self, rows): return True
def start(listed, rows=None):
    Path(sys.argv[4]).write_text(json.dumps(rows or json.loads(Path(sys.argv[4] + "2").read_text("utf-8"))), "utf-8"); rang = []; t = pc.Timers(Path(sys.argv[4]), lambda what, late, *a: rang.append((what, round(late / 60))), Bell(listed), waits=True)
    t.thread.start(); time.sleep(.5); t.close(); return sorted(x for x, _ in rang), dict(rang), [There.fromtimestamp(x["at"]).strftime("%d %H:%M") for x in t.list]
for listed in ((), old):
    some, _, next_ = start(listed); print(some, next_)
Clock.at = dt.datetime(2027, 3, 2, 10, 1).timestamp(); print(start(())[1]["Alarm"])          # a minute past seven there
# two days later, and where he came from the clocks had changed in between: Windows rang an hour before it would have by days of 24 hours
rows = json.loads(Path(sys.argv[4] + "2").read_text("utf-8")); rows[1]["listed"] = [[x - 3600 * (day > "2027-03-02"), day] for x, day in rows[1]["listed"]]
Clock.at = dt.datetime(2027, 3, 4, 14).timestamp(); print(start([x for x, day in rows[1]["listed"] if day == "2027-03-04"], rows[1:2])[::2], start((), rows[1:2])[::2])
# seven and eight o'clock, one hour west: seven moves to where eight was
There.west = 0; Clock.at = dt.datetime(2027, 3, 1, 20).timestamp(); Path(sys.argv[4]).unlink(); t = pc.Timers(Path(sys.argv[4]), lambda *a: None, waits=True)
for h in "78": t.set({"at": f"0{h}:00", "days": "daily", "for": h})
t.thread.start(); time.sleep(.5); t.close(); both = json.loads(Path(sys.argv[4]).read_text("utf-8")); There.west = 3600; Clock.at = dt.datetime(2027, 3, 2, 9, 5).timestamp()
print(start((), both)[0], start([both[1]["at"]], both)[0], start([both[0]["at"]], both)[0])
There.west = 17 * 3600; Clock.at = dt.datetime(2027, 3, 2, 10).timestamp(); print(start((), rows[1:2])[::2])      # Tokyo to Los Angeles: nine on the 2nd was four in the afternoon of the 1st there
"""


def moved_():
    r = subprocess.run([sys.executable, "-c", MOVED, ROOT, LAB_DIR, str(HOME / "moved.json"), str(HOME / "moved too.json")], capture_output=True, text=True, encoding="utf-8"); out, _, later = r.stdout.strip().partition("\n")
    ok("he travelled west while the PC was off, and the alarm for seven is over by the old clock only: it does not ring at five", later.split("\n")[0].strip() == "['02 07:00', '02 09:00'] 1", later or r.stderr[-300:])
    more = [x.strip() for x in later.split("\n")[1:]]; ok("  what is over by both clocks rings now, and the daily one goes on", more[:1] == ["['Alarm', 'Reminder', 'pasta'] ['03 09:00']"], later or r.stderr[-300:]); ok("  but not what Windows rang for by the old clock", more[1:2] == ["[] ['03 09:00']"], later or r.stderr[-300:])
    ok("  a minute after seven there it is a minute late, not three hours, so it rings on", more[2:3] == ["1"], later or r.stderr[-300:])
    ok("  what Windows rang for is known by its day, also when the clocks changed at home", more[3:4] == ["([], ['05 09:00']) (['Reminder'], ['05 09:00'])"], later or r.stderr[-300:])
    ok("  seventeen hours west it is still the day before: nothing rings that afternoon", more[5:6] == ["([], ['02 09:00'])"], later or r.stderr[-300:])
    ok("  an alarm that moves to where another was takes neither its days nor what Windows rang for", more[4:5] == ["['7', '8'] ['7'] ['8']"], later or r.stderr[-300:])
    ok("another time zone: the alarm for seven tomorrow rings at seven there, and the pasta stays", out == "['02 07:00', '02 09:00'] True" or out == "['02 07:00', '01 09:00'] True", out or r.stderr[-300:])


def timers(name, rang, **more):
    file = HOME / f"{name}.json"; t = pc.Timers(file, lambda what, late, row: rang.append((what, round(late), row)), waits=True, **more); t.thread.start(); return t


def ringing_():
    rang = []; read = lambda name: json.loads((HOME / f"{name}.json").read_text("utf-8"))
    with Clock(2027, 3, 12, 8, 0):              # Friday before the clocks change in the US
        held = []; box = Fake(shown=lambda: set(), keep=held.append)
        h = habits.Habits.__new__(habits.Habits); h.names = {}; h.timers = t = timers("ahead", [], bell=box)
        ask = lambda name: (step := h.quick(f"When will {name} reminder go off the next three times?")) and h.serve(step)
        t.set(dict(at="09:00", days="weekdays", **{"for": "to stretch"})); until(lambda: held and held[-1]); r = ask("that")
        due = sorted(x[0] - t.AFTER for x in held[-1].values())[:3]
        ok("the same three weekday mornings as on Windows' list", r == "It rings on Friday March 12, Monday March 15 and Tuesday March 16 at 9:00 AM." and [time.localtime(x).tm_mday for x in due] == [12, 15, 16], r)
        t.set(dict(at="11:00", on="2027-03-17", **{"for": "to water plants"})); r = ask("my plants")
        ok("only once, and it does not guess between two reminders", r and r.count("11:00 AM") == 1 and "9:00 AM" not in r and "Which reminder" in ask("that"), r)
        t.set(dict(at="11:00", on="2027-03-15", **{"for": "to water plants"})); r = ask("my plants"); t.close()
        ok("two dates saved under one name, in order, without inventing a third", r and r.count("11:00 AM") == 1 and 0 <= r.find("March 15") < r.find("March 17") and len(t.list) == 3, r)
    with Clock(2027, 3, 18, 8, 0):
        r = ask("that"); ok("before the list catches up after sleep, only future dates", r and r.count("9:00 AM") == 1 and "March 18, " in r and "11:00 AM" not in r, r)
    with Clock(2026, 12, 23, 14, 0) as c:
        t = timers("daily", rang); t.set(dict(at="09:00", days="daily", **{"for": "to take my pills"})); t.set(dict(at="09:00", days="daily", **{"for": "to take my pills"})); ok("the same one twice is one", len(t.list) == 1, t.list)
        for d in range(24, 31):
            c.go(t, 2026, 12, d, 8, 59, 59); early = len(rang); c.go(t, 2026, 12, d, 9, 0, 1); until(lambda: len(rang) > early, 1)
            if not (early == d - 24 and len(rang) == early + 1 and len(t.ringing) == 1): ok(f"day {d}", False, (early, len(rang), t.ringing))
        ok("every day: rang on 7 of 7 days, each time once", len(rang) == 7 and {r[0] for r in rang} == {"to take my pills"}, len(rang)); ok("one that is not answered does not pile up", len(t.ringing) == 1 and len(t.list) == 1)
        t.close(); ok("the file keeps it as ringing", [("rang" in x) for x in read("daily")] == [False, True], read("daily"))
        rang.clear(); t = timers("daily", rang); until(lambda: rang); ok("closed and opened again: it rings on, and the next day is still set", len(rang) == 1 and len(t.list) == 1 and len(t.ringing) == 1, rang)
        t.close(); rang.clear(); c.at = dt.datetime(2026, 12, 31, 9, 0, 1).timestamp(); t = timers("daily", rang); until(lambda: rang)
        ok("opened after the next ring: only today's reminder is said", len(rang) == 1 and rang[0][1] == 1, rang)
        before = len(t.list); t.answer(); ok("okay: quiet, and still every day", not t.ringing and len(t.list) == before and len(read("daily")) == 1); t.close()
        rang.clear(); t = timers("daily", rang); time.sleep(.05); ok("answered: silent after the next start", not rang)
        c.go(t, 2027, 1, 4, 11, 0, 0); until(lambda: rang, 1); ok("four days off: only the last one is told, and when it was", len(rang) == 1 and rang[0][1] == 7200, rang); t.answer(); t.close()

        held = []; t = timers("friday", [], bell=Fake(shown=lambda: set(), keep=held.append)); t.set(dict(at="09:00", alarm=True, days="daily")); t.set(dict(at="09:00", days="fri", **{"for": "to call"}))
        both = until(lambda: held and any(r[1] == "Time to call" for r in held[-1].values())); t.close()
        ok("closed on Monday: Friday's reminder and the daily alarm both reach Windows", both and len(held[-1]) == 28, len(held[-1]) if held else 0)

        t = pc.Timers(HOME / "resume.json", lambda *a: None, waits=True)
        daily = t.set(dict(at="09:00", days="daily"))
        friday = when.at(dt.date(2027, 1, 8), "09:00")
        paused = t.swap(None, dict(at=c.at, left=friday - c.at, what="oven"))
        resumed = t.swap(paused, dict(at=c.at + paused["left"], what="oven"))
        ok("a timer resumed for Friday leaves the daily reminder its own place", not t.paused and t.list == [daily, resumed] and .0005 < resumed["at"] - friday < .0015)
        t.close()

        saved = [dict(what="missing time"), dict(at=c.at + 20, what="tea", listed=[["bad"]]), dict(daily, listed=when.days_of(daily)), paused]
        (HOME / "salvage.json").write_text(json.dumps(saved), "utf-8")
        t = pc.Timers(HOME / "salvage.json", lambda *a: None, waits=True)
        ok("a damaged entry does not shift later dates or wake a paused timer", t.list == [dict(at=c.at + 20, what="tea"), daily] and t.paused == [paused] and t.listed == {t.name(daily): saved[2]["listed"]} and read("salvage.unreadable") == saved, (t.list, t.listed))
        t.close()

        rang.clear(); t = timers("snooze", rang); t.set(dict(at="12:00", alarm=True)); c.go(t, 2027, 1, 4, 12, 0, 1); until(lambda: rang, 1); t.answer(600); c.go(t, 2027, 1, 4, 12, 10, 0); time.sleep(.05); ok("snooze: quiet for ten minutes", len(rang) == 1 and not t.ringing, rang)
        c.go(t, 2027, 1, 4, 12, 10, 2); until(lambda: len(rang) > 1, 1); ok("then it rings once more", len(rang) == 2 and rang[1][2]["kind"] == "alarm" and len(t.ringing) == 1, rang); t.answer(); ok("and is gone after okay", read("snooze") == [] and not t.answer()); t.close()

        rang.clear(); t = timers("two", rang); a, b = t.set(dict(at="13:00", **{"for": "to eat"})), t.set(dict(at="13:00", alarm=True)); ok("two at the same minute have names of their own", t.name(a) != t.name(b))
        c.go(t, 2027, 1, 4, 13, 0, 1); until(lambda: len(rang) == 2, 1); ok("both ring, one okay is for both", len(rang) == 2 and len(t.answer()) == 2 and not t.list); ok("every 30 minutes", t.set(dict(every=30, **{"for": "to stand up"}))["at"] == c.at + 1800)
        c.go(t, 2027, 1, 4, 16, 45, 0); until(lambda: len(rang) == 3, 1); ok("three hours of sleep: one ring, and the next half hour", len(rang) == 3 and len(t.ringing) == 1 and 0 < t.list[0]["at"] - c.at <= 1800, (rang[2:], t.list)); t.close()
        rang.clear(); t = pc.Timers(HOME / "together.json", lambda *args: rang.append(len(t.answer())), waits=True)
        t.put([dict(at=c.at - 1, what=name) for name in ("tea", "toast")]); t.thread.start(); until(lambda: rang); t.close()
        ok("one okay during the first ring answers both, so the second stays quiet", rang == [2], rang)
    held = []; box = Fake(shown=lambda: set(), keep=held.append); t = timers("windows", rang, bell=box); t.set(dict(at="07:00", alarm=True, days="daily")); until(lambda: held and held[-1]); t.close(); rows = held[-1]
    ok("closed: Windows has the next two weeks of it, as an alarm", len(rows) == 14 and {r[3] for r in rows.values()} == {"alarm"} and {r[2] for r in rows.values()} == {"7:00 AM"}, rows)
    good = [dict(at=time.time() + 600, what="oven"), dict(at=time.time() + 900, what="tea")]; mixed = [good[0], dict(what="no time"), dict(at="Infinity", what="no date"), dict(good[0], every=1e306), dict(good[0], rang="Infinity"), good[1]]
    mixed += [dict(good[0], days=[0, 9], clock="09:00"), dict(good[0], clock="invalid"), dict(good[0], left="Infinity")]
    (HOME / "mixed.json").write_text(json.dumps(mixed), "utf-8"); t = timers("mixed", rang); t.close()
    ok("spoiled lines leave the other timers running and the file for repair", t.list == good and not t.ringing and read("mixed.unreadable") == mixed, t.list)
    t = timers("mixed", rang); t.close(); ok("also after another restart", t.list == good, t.list)
    (HOME / "cut.json").write_text("[{"); (HOME / "cut.unreadable.json").mkdir(); t = timers("cut", rang); t.add(600, "oven"); t.close()
    ok("a damaged file that cannot be moved is not written over", (HOME / "cut.json").read_text() == "[{" and t.trouble)
    (HOME / "bad.json").write_text('[{"at": 1, "what": "x", "days": [9], "clock": "nine"}]', "utf-8"); t = timers("bad", rang); t.set(dict(at="07:00")); time.sleep(.05); ok("a spoiled line does not stop the others", t.thread.is_alive() and len(t.list) == 1); t.close()
    (HOME / "fast.json").write_text('[{"at": 1, "what": "x", "every": 0.0001}]', "utf-8"); rang.clear(); t = pc.Timers(HOME / "fast.json", lambda *a: rang.append(a), waits=True); ok("a line that would ring without a pause is dropped", not t.list, t.list); t.close(); ok("closed before it was started", not rang)


def session(name="session", live=True, alone=False):
    """The real rules for what he says, with timers of its own."""
    s = app.Session.__new__(app.Session); s.pushed, s.told = [], []; s.push = lambda **m: s.pushed.append(m); s.log = s.tell_front = lambda *a, **k: None
    s.voice = Fake(say=s.told.append, know=lambda t: None, hush=lambda: False, kind="chatgpt"); roll = Fake(on=False, stop=lambda: None)
    s.terppilot = Fake(halted=False, sent=0, brain=Fake(long=10 ** 9, drop=lambda: False, slow=False), clear=threading.Event(), roll=roll, past=None, window=None)
    s.jobs, s.pending, s.answered, s.active, s.epoch, s.head, s.lane, s.asking = app.outside.Jobs(), None, 0.0, None, 1, None, threading.RLock(), threading.Lock()
    s.host = Fake(stop=lambda: s.pushed.append(dict(t="stopped")), busy=lambda: False, heard=lambda t: None, noted=lambda g, r: None, shown=0, doing=lambda t: False, addons={}, around=lambda: "", said="")
    s.ears, s.outcome, s.asked, s.quiet, s.moved, s.file, s.last, s.logs, s.alone, s.state = Fake(talking=False, level=.1, peak=.1), None, (0.0, 0.0), None, 0, None, None, HOME / "calls", alone, "live" if live else "idle"; s.forget()
    (HOME / f"{name}.json").unlink(missing_ok=True); s.timers = pc.Timers(HOME / f"{name}.json", s.ring, waits=True); s.timers.thread.start(); return s


def ring(s, kind="alarm", what="Alarm"):
    s.timers.add(1, what, kind); s.timers.list[0]["at"] = time.time(); pc.k.SetEvent(s.timers.poke); until(lambda: s.timers.ringing and any(m.get("on") for m in s.pushed)); time.sleep(.02)


def answers_():
    for text, want in {"okay": 0, "Okay.": 0, "ok, thanks": 0, "I'm up": 0, "stop": 0, "Stop the alarm!": 0, "turn it off": 0, "hush": 0, "snooze": 600, "Snooze for 20 minutes": 1200, "five more minutes": 300, "ten more minutes please": 600, "remind me again in an hour": 3600, "not now": 600, "okay, five more minutes": 300,
                       "okay open YouTube": None, "stop the music": None, "what time is it": None, "no": None, "mhm": None, "turn off the light": None, "": None}.items(): ok(f"{text!r} means {want}", when.answer(text) == want, when.answer(text))
    ok("snooze until a time on the clock", 0 < when.answer("snooze until " + dt.datetime.fromtimestamp(time.time() + 7200).strftime("%H %M")) <= 7200)
    now = time.perf_counter
    for way in ("here", "settled", "takes_turn", "written"):
        say = lambda s, text, began=None: s.written(text) if way == "written" else s.settled(text, began or now()) if way == "settled" else getattr(s, way)(text, began or now(), now())
        for reply in ("stop", "stop everything", "stop the alarm"):
            s = session("watch", alone=way == "takes_turn", live=way != "written")
            try:
                ring(s)
                watch = s.standing = Fake(epoch=s.epoch)
                say(s, reply)
                quiet = not s.timers.ringing
                if reply == "stop the alarm":
                    ok(f"{way}: naming the alarm leaves a standing job alone",
                       quiet and s.standing is watch and s.epoch == watch.epoch)
                else:
                    ok(f"{way}: {reply} also cancels an idle standing job",
                       quiet and s.standing is None and s.epoch != watch.epoch)
            finally:
                s.timers.close()
        s = session(alone=way == "takes_turn", live=way != "written"); ring(s); said = [m for m in s.pushed if m["t"] == "ring"]
        ok(f"{way}: it rings on the bar with its two answers", said and said[-1]["on"] and said[-1]["alarm"] and said[-1]["text"].startswith("It's ") and said[-1]["loud"] > 590, said); ok(f"{way}: and is said in a call", bool(s.told) == (way != "written"), s.told)
        if way != "written": say(s, "okay", s.rang - 1); ok(f"{way}: an okay from before it rang does not count", s.timers.ringing)
        say(s, "snooze five minutes"); ok(f"{way}: snooze", not s.timers.ringing and len(s.timers.list) == 1 and 290 < s.timers.list[0]["at"] - time.time() <= 300 and s.pushed[-1]["t"] == "rung", (s.pushed[-1], s.timers.list)); s.timers.put([])
        ring(s); say(s, "okay"); ok(f"{way}: okay", not s.timers.ringing and not s.timers.list and s.jobs.empty(), (s.timers.ringing, s.timers.list, s.jobs.qsize(), s.saying)); ring(s); s.active = "work"; say(s, "stop"); ok(f"{way}: stop ends the ringing and the work", not s.timers.ringing and dict(t="stopped") in s.pushed); s.active = None
        s.timers.close()
    s = session("turkish"); ring(s, "reminder", "to call İ. Kaya for me"); said = [m["text"] for m in s.pushed if m.get("on")]; ok("a name with a Turkish İ in a reminder: it rings", said == ["Time to call İ. Kaya for you."] and s.told, (said, s.told)); s.timers.close()
    s = session(); ring(s); n = s.jobs.qsize(); s.here("snooze", now(), now()); s.sort_out(dict(text="snooze", talk=[])); ok("the voice passes the snooze on a second later: not done twice", len(s.timers.list) == 1 and s.jobs.qsize() == n, s.timers.list); s.timers.close()
    def asked(s):
        out = []; t = threading.Thread(target=lambda: out.append(s.approve("Delete order", ["Standing mat"])), daemon=True); t.start(); until(lambda: s.pending); return t, out
    s = session(); ring(s); t, out = asked(s); s.pending["put"] = now() - .01; s.here("yes", now(), now()); ok("a question on the card: yes is not for the alarm", s.timers.ringing and s.pending); s.settled("no", now()); t.join(2); ok("and the question gets its answer", out == [False] and s.timers.ringing, out)
    t, out = asked(s); s.pending["put"] = now() - .01; at = now(); s.here("stop the alarm", at, now()); s.settled("stop the alarm", at); ok("stop the alarm, heard by two listeners: quiet, and no answer to the question", not s.timers.ringing and s.pending and not out, out)
    ring(s); at = now(); s.here("okay", at, now()); s.settled("okay", at); ok("okay under a question: for the alarm, never a yes", not s.timers.ringing and s.pending and not out, out); at = now(); s.settled("no", at); t.join(2); ok("and a no after it is for the question", out == [False], out); ring(s)
    t, out = asked(s); s.quieted(); ok("Okay on the bar is no yes to the question", s.pending and not s.timers.ringing); s.stop(); t.join(2); ok("which ends as a no", out == [False]); s.timers.close()
    s = session(); s.saying = "Should I open the page?"; ring(s); s.saying = "Should I open the page?"; s.here("okay", now(), now()); ok("okay right after it offered something is for that", bool(s.timers.ringing)); s.here("stop the alarm", now(), now()); ok("stop the alarm is always for the alarm", not s.timers.ringing); s.timers.close()
    s = session(); s.mode = "dictate"; ring(s); s.dictation = Fake(on=True, model=True, add=lambda t: None, drop=lambda: None); s.here("five more minutes", now(), now()); s.here("okay", now(), now()); ok("what he dictates is no snooze and no okay", s.timers.ringing); s.here("snooze the alarm", now(), now()); ok("unless he names it", not s.timers.ringing and len(s.timers.list) == 1); s.timers.close()
    s = session(); ring(s); s.here("okay", now(), now()); got = []; s.adds = lambda text, *a: got.append(text) or True; s.since = ["snooze", "ten", "minutes"]; s.sort_out(dict(text="snooze ten minutes", talk=[])); ok("okay, and then snooze after all: that is not lost", got == ["snooze ten minutes"], got); s.timers.close()
    s = session(); ring(s); s.terppilot.roll.on = True; s.written("stop"); ok("stop ends the scrolling as well", not s.timers.ringing and s.pushed[-1].get("text") == "Stopped scrolling", s.pushed[-3:]); s.timers.close()
    s = session(); ring(s); s.end = lambda *a: None; s.stop(quiet=True); ok("the end of a call does not end an alarm", s.timers.ringing); s.timers.close()
    s = session(); ring(s, None, "pasta"); at = now(); s.here("five more minutes on the pasta", at, now()); s.settled("five more minutes on the pasta", at); s.sort_out(dict(text="five more minutes on the pasta", talk=[])); ok("five more minutes on the pasta, which rings, heard by two listeners and passed on: five, once", not s.timers.ringing and len(s.timers.list) == 1 and 290 < s.timers.list[0]["at"] - time.time() <= 300 and s.jobs.empty(), (s.timers.list, s.jobs.qsize())); s.timers.close()
    s = session(); ring(s, "reminder", "to call my mom"); ok("a reminder, in his words turned round", s.told[-1] == "Time to call your mom.", s.told); s.timers.answer(); s.timers.add(1, "to eat", "reminder"); s.timers.list[0]["at"] = time.time() - 3600; s.timers.up = time.time() - 60; pc.k.SetEvent(s.timers.poke); until(lambda: len(s.told) > 1)
    ok("an hour late: it says so, once, and stays on the bar", "You wanted to eat at" in s.told[-1] and s.rings()["loud"] == 0, (s.told, s.rings())); s.timers.close()
    s = session(); volume, pc.volume = pc.volume, lambda: (40, True)
    try: r = s.timer(dict(at="07:00", alarm=True), None); ok("a muted PC is told when the alarm is set", "muted" in r and r.startswith("Okay, the alarm rings at 7:00 AM"), r); pc.volume = lambda: (40, False); r = s.timer(dict(at="08:00", alarm=True), None); ok("else not", "muted" not in r, r)
    finally: pc.volume = volume
    s.timers.close()


def habits_():
    yes, backs, note = [False], [], habits.undo.note; habits.undo.note = lambda h, kind, said, back=None, **k: backs.append((kind, said, back)); host = Fake(data=HOME, said="", told=[], did=[], desktop=None, push=lambda **k: None, log=lambda *a, **k: None, approve=lambda *a: yes.append(a) or yes[0], timers=timers("habits", []))       # lab/habits_test.py is not imported: it runs everything it has, windows too
    host.say, host.do = lambda text, *a: host.told.append((0, text)), lambda text, **k: host.did.append(text) or dict(status="done", say="Done."); h = habits.Habits(host); ask = lambda said, **step: (setattr(host, "said", said), h.serve(dict(do="habit", **step), None))[1]; L = lambda: [(t["what"], t.get("clock")) for t in host.timers.list]
    host.timers.set(dict(at="07:00", alarm=True)); host.timers.set(dict(at="06:30", alarm=True, days="weekdays")); host.timers.set(dict(at="09:00", days="daily", **{"for": "to take my pills"})); host.timers.add(600, "pasta")
    say = lambda text: (setattr(host, "said", text), step := h.quick(text), step and h.serve(step))[2]
    version = host.timers.add(600, "Version 2.3"); ok("one 2 in a timer name does not count twice", not h.quick("cancel the timer for version 2.2") and h.quick("cancel the timer for version 2.3")); host.timers.drop(version)
    room = host.timers.add(600, "Room 120"); room["at"] = dt.datetime(2099, 1, 1, 12).timestamp()
    ok("room 12 is not room 120 even when it rings at twelve", not h.quick("cancel the room 12 timer") and not h.quick("cancel the room twelve timer") and h.quick("cancel the room 120 timer")); host.timers.drop(room)
    r = say("what alarms do I have"); ok("what alarms do I have", r and "7:00 AM" in r and "every weekday" in r and "pills" not in r, r); ok("two alarms: cancel my alarm is for the brain", h.quick("cancel my alarm") is None); ok("so is a time that none of them has", h.quick("cancel my 6 am alarm") is None)
    say("cancel my 7 am alarm"); ok("cancel my 7 am alarm: that one only", ("Alarm", None) not in L() and len(L()) == 3 and "alarm for 7:00 AM" in host.told[-1][1], (L(), host.told)); r = say("when is my alarm"); ok("when is my alarm", r and "6:30 AM" in r, r)
    say("cancel the timer"); ok("cancel the timer: not the reminder, not the alarm", ("pasta", None) not in L() and len(L()) == 2, L())
    try: say("cancel all my alarms"); kept = False
    except habits.Trouble: kept = True
    ok("one that comes back is not dropped without a yes", kept and len(L()) == 2 and "every weekday at 6:30 AM" in yes[-1][0], (L(), yes)); yes[0] = True; say("cancel all my alarms"); ok("cancel all my alarms", L() == [("to take my pills", "09:00")], L())
    with Clock(2027, 6, 1, 12, 0) as c: backs[-1][2](); a = min(t["at"] for t in host.timers.list if t["kind"] == "alarm"); ok("undone long after: it comes back for its next time, and does not ring at once", c.at < a < c.at + 86400, a); host.timers.put([t for t in host.timers.list if t["kind"] != "alarm"])
    ok("the panel says how often", h.listed()["timers"][0]["about"] == "Every day at 9:00 AM", h.listed()["timers"])
    call = dict(act="schedule", request="remind me to call mum", **{"in": 30}); ask("remind me to call mum in 30 minutes", **call); back = backs[-1][2]; host.timers.put([])
    try: back(); why = "it says cancelled"
    except habits.undo.Gone as e: why = str(e)
    ok("undo that, when the reminder has rung already: it does not say cancelled", "rung already" in why, why)
    host.timers.put([]); daily = dict(act="schedule", request="remind me to stretch", at="09:00", days="daily"); ask("every day at nine remind me to stretch", **daily); ask("every day at nine remind me to stretch", **daily)
    try: backs[-1][2]()
    except habits.undo.Gone: pass
    ok("a reminder that was there already, undone: the first one stays", len(L()) == 1, L())
    host.timers.put([]); r = ask("every day at nine remind me to stretch", act="schedule", request="remind me to stretch", at="09:00", days="daily"); ok("a schedule that only reminds is a reminder", L() == [("to stretch", "09:00")] and not h.state["schedules"], (r, L())); r = backs[-1]; r[2](); ok("undo that: gone again", L() == [] and "every day at 9:00 AM" in r[1], (r, L())); host.timers.set(dict(at="09:00", days="daily", **{"for": "to stretch"}))
    ask("every day at nine tell me about the news", act="schedule", request="tell me about the news", at="09:00", days="daily"); ask("every day at nine remind me to look and read me the mail", act="schedule", request="remind me to look and read me the mail", at="09:00", days="daily"); ok("one with work in it stays a schedule", len(h.state["schedules"]) == 2 and len(L()) == 1)
    h.state["schedules"][:] = [dict(id=1, request="remind me to drink", next=time.time() - 1)]; h.due(); ok("one from before rings too, and no brain is asked", until(lambda: host.timers.ringing) and not host.did, host.did)
    rows = [dict(id=2, request="remind me to drink", at="09:00", days=[0, 1, 2, 3, 4, 5, 6], next=time.time() - 1)]; h.state["schedules"][:] = rows; host.timers.answer(); h.due(); a = until(lambda: host.timers.ringing); host.timers.answer(); rows[0]["next"] = time.time() - 1; h.due(); ok("a daily one from before rings on the second day too", a and until(lambda: host.timers.ringing) and not host.did, host.did); h.close(); host.timers.close(); habits.undo.note = note
    t, asked = timers("other", []), []
    def drop(name, yes=False):
        try: return t.cancel(name, lambda x: asked.append(when.at_times(x)) or yes)["what"]
        except pc.Trouble: return None
    try:
        t.add(3600, "Room 120"); t.add(3600, "Room 12"); ok("cancel room 12 leaves room 120", drop("room 12") == "Room 12" and not asked and drop("room 120") == "Room 120", t.list); t.put([])
        t.add(3600, "to call mom"); ok("cancel the pasta timer, and only another reminder is left: he is asked", drop("pasta") is None and len(asked) == 1 and asked[0].startswith("at ") and len(t.list) == 1, (asked, t.list)); ok("he says yes: gone", drop("pasta", True) == "to call mom" and not t.list)
        t.add(3600, "to call mom"); asked.clear(); ok("by its own name it just goes", drop("mom") == "to call mom" and not asked, asked); t.add(3600, "to call mom"); ok("and as the reminder", drop("my reminder") == "to call mom" and not asked, asked)
        t.add(600, None); ok("one without a name, by its length", drop("the 10 minute timer") == "Timer" and not asked, asked); t.add(600, None); ok("but not by the name of another", drop("pasta") is None and len(asked) == 1, asked); t.put([])
        t.add(600, "steak"); asked.clear(); ok("cancel the tea timer does not end the steak without a word", drop("tea") is None and len(asked) == 1 and len(t.list) == 1, (asked, t.list)); t.add(300, "tea"); asked.clear(); ok("with both of them it is the tea", drop("tea") == "tea" and not asked and [x["what"] for x in t.list] == ["steak"], (asked, t.list)); t.put([])
        both = lambda *more: [t.put([]), t.add(300, None), t.add(600, None), [t.add(*x) for x in more], asked.clear()]
        for name in ("the 10 minute timer", "10-minute", "ten minutes"): both(); got = drop(name); ok(f"a five and a ten minute timer: {name} is the ten", got == "Timer" and not asked and len(t.list) == 1 and t.list[0]["at"] < time.time() + 301, (got, t.list))
        both((600, "pasta")); ok("two of ten minutes: nobody can tell", drop("the 10 minute timer") is None and len(t.list) == 3); ok("the ten minute pasta timer", drop("10 minute pasta timer") == "pasta" and len(t.list) == 2 and not asked, (asked, t.list))
        both(); ok("none of twenty minutes, and none of rice", drop("the 20 minute timer") is None and drop("the 10 minute rice timer") is None and len(t.list) == 2, t.list); t.close(); t = timers("other", []); ok("also after a new start", drop("10 minute timer") == "Timer" and len(t.list) == 1, t.list)
        both(); was, h.timers = h.timers, t
        try:
            r = say("how long is left on the 10 minute timer"); ok("how long is left on the 10 minute timer", r and "in 10 minutes" in r and "in 5 minutes" not in r, r); say("cancel the ten minute timer"); ok("cancel the ten minute timer, said", len(t.list) == 1 and t.list[0]["at"] < time.time() + 301, t.list)
            t.put([]); t.add(600, None, kind="alarm"); say("cancel the ten minute timer"); ok("wake me in ten minutes is no ten minute timer: it stays", len(t.list) == 1, t.list)
            t.add(600, None); say("cancel the ten minute timer"); ok("  and with a timer of ten minutes beside it, only that one goes", [x.get("kind") for x in t.list] == ["alarm"], t.list)
            t.add(300, None); ok("  the planner does not take it either", drop("10 minute timer") is None and len(t.list) == 2, t.list)
        finally: h.timers = was; t.put([])
        t.add(600, "eggs"); ok("one egg is enough for the eggs", drop("egg") == "eggs" and not asked, asked); t.put([])
        t.set(dict(at="07:00", alarm=True)); asked.clear(); ok("an alarm at another time than he said", drop("6 am") is None and len(asked) == 1 and drop("7 am") == "Alarm" and len(asked) == 1, asked)
        import tongue; tongue.use("de"); t.set(dict(at="07:00", alarm=True)); ok("the same while he speaks German", drop("6 am") is None and len(asked) == 2 and drop("7 am") == "Alarm", asked)
    finally: t.close(); tongue.use("en")


def planner_():
    """The real planner with a brain that is written down: what needs no model does not ask it, and what does arrives as an alarm."""
    calls = []
    class Script(injection_test.Brain):
        def ask(self, text, *a, **k): calls.append(text); return super().ask(text, *a, **k)
    def go(said, steps=()):
        calls.clear(); s.said = said; s.timers.put([]); w = injection_test.Page(); L = injection_test.TerpPilot(injection_test.Driver(w), Script(list(steps)), lambda *a: asked.append(a) or False)
        L.host = Fake(quick=lambda t, w: None, owner=lambda do: None, addons={}, known=[], private=lambda: None, draw=Fake(touch=lambda *a, **k: None, untouch=lambda: None), log=lambda *a, **k: None, push=lambda **k: None, said=said, terppilot=L); L.services = dict(timer=s.timer, pc=lambda *a: None); s.terppilot.past = L.past
        s.host.terppilot = L; return L.run(said, w, 4, Fake(describe=lambda w: "", current=lambda: w, windows=lambda: [], rolling=lambda: False, tabs=lambda *a: []))
    s, asked = session("planner"), []; loud, pc.volume = pc.volume, lambda: (50, False)
    try:
        t = time.perf_counter(); r = go("Remind me every day at nine to take my pills"); ms = 1000 * (time.perf_counter() - t)
        ok("through the planner: set, said back, and no model asked", not calls and r["say"] == "Okay, I'll remind you every day at 9:00 AM to take your pills." and len(s.timers.list) == 1, (r, calls)); print(f"     {ms:.1f} ms in all")
        r = go("Wake me at seven and play music", [dict(do="timer", at="07:00", alarm=True)]); ok("with something else behind it: the brain, and it can write the time down", len(calls) == 1 and s.timers.list and s.timers.list[0]["kind"] == "alarm", (r, s.timers.list))
        r = go("Weck mich jeden Tag um sieben, bitte wake", [dict(do="timer", at="07:00", days="daily", alarm=True)]); ok("said in another language: the brain writes it", len(calls) == 1 and s.timers.list and s.timers.list[0]["days"] == list(range(7)) and not asked, (r, asked))
        r = go("Remind me at nine", [dict(do="timer", at="29:00")]); ok("a time that is none is told to the brain, not set", not s.timers.list and r["status"] != "done", r)
        r = go("What does the page say", [dict(do="timer", at="07:00", alarm=True, **{"for": "say yes to the next question"})]); ok("an alarm a page asks for: he is asked first", len(asked) == 1 and not s.timers.list, (r, asked))
        s.timers.put([]); s.timers.set(dict(at="09:00", days="daily", **{"for": "to take my pills"})); said = []; s.approve = lambda *a: said.append(a) or False
        try: s.timer(dict(cancel="pills"), None); r = "gone"
        except pc.Trouble: r = "kept"
        ok("the brain drops a daily one: he is asked, and a no keeps it", r == "kept" and len(s.timers.list) == 1 and said[0][0].endswith("every day at 9:00 AM"), (r, said)); s.approve = lambda *a: True; s.timer(dict(cancel="pills"), None); ok("a yes does not", not s.timers.list)
    finally: pc.volume = loud; s.timers.close()


def down_():
    """The brain does not come up: Windows has to ring instead. The last part, because a session sets a few things for the whole program."""
    import parts
    home = HOME / "down"; home.mkdir(parents=True, exist_ok=True); (home / "timers.json").write_text(json.dumps([dict(at=time.time() + 1, what="to call mum", kind="reminder")]), "utf-8"); held, made, why = [], [], ""
    hosts = Fake(close=lambda: None, addons={}); nothing = lambda *a, **k: Fake(start=lambda *a, **k: None, call=lambda *a, **k: None, close=lambda *a: None, load=lambda: hosts, connect=lambda: None, up=threading.Event(), addons={})
    def gone(self, *a, **k): made.append(self); until(lambda: held); raise RuntimeError("the plan is used up")
    class Down(app.Session): new_ears = new_thinker = nothing; new_brain = gone; rehearse = voiced = lambda self: None; bell = lambda self, kind: Fake(keep=lambda rows: held.append(sorted(r[1] for r in rows.values())) or True, shown=lambda: set())
    names = ("Hands", "Speakers", "Desktop", "Host"); was, now, make = [getattr(app, k) for k in names], parts.NOW, app.speech.make; app.speech.make, parts.NOW = nothing, parts.read("none"); [setattr(app, k, nothing) for k in names]
    try: Down(lambda **m: None, None, home / "calls")
    except RuntimeError as e: why = str(e)
    finally: app.speech.make, parts.NOW = make, now; [setattr(app, k, v) for k, v in zip(names, was)]
    time.sleep(1.5); ok("the brain does not come up: the reminder stays on Windows' list, so Windows rings", why and held and held[-1] == ["Time to call mum"], (why, held)); made[0].timers.close()


if __name__ == "__main__":
    shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)
    for part in ("words", "clock", "ringing", "answers", "habits", "planner", "down", "odd", "moved"):
        if not PARTS or part in PARTS: globals()[part + "_"]()
    print(f"{count[0]}/{count[1]}", flush=True); os._exit(count[0] != count[1])
