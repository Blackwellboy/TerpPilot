"""Timers, alarms and reminders the way people say them when they are tired, change their mind or say it twice. The phrases come from simulated users. No window, no model, no sound.

    python lab/users_timers_test.py

A time that is wrong at once is worse than a second of thinking: BRAIN are the ones no rule may take.
"""
import datetime as dt, sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import habits, reflex, when


class Page:
    at, url, tabs, body, rows = dict(window_id=1), None, [], [], []
    def tap(self): pass


class Clock:
    def __init__(self, *at): self.at = dt.datetime(*at).timestamp()
    def time(self): return self.at
    def __getattr__(self, name): return getattr(time, name)
    def __enter__(self): when.time = self; return self
    def __exit__(self, *_): when.time = time


# It is Friday, December 25, 2026, two in the afternoon
AT = {
    "remind me to sign in every weekday at nine": ("12-28 09:00", "to sign in", [0, 1, 2, 3, 4]),
    "remind me to sign in every day at nine": ("12-26 09:00", "to sign in", list(range(7))),
    "remind me to call Sam in two days at nine": ("12-27 09:00", "to call Sam"),
    "remind me every half hour to stretch": ("12-25 14:30", "to stretch"),
    "Remind me to call the dentist on Tuesday the 29th at 3.": ("12-29 15:00", "to call the dentist"), "Remind me about the dentist on Friday the 8th at 3.": ("01-08 15:00", "the dentist"),
    "Remind me to call the dentist Tuesday the 29th at 3 pm.": ("12-29 15:00", "to call the dentist"), "Set an alarm for Tuesday the 29th at 7.": ("12-29 07:00", "Alarm"), "Set an alarm for the 29th at 7.": ("12-29 07:00", "Alarm"),
    "Remind me to call the dentist on Tuesday, January 5th at 3.": ("01-05 15:00", "to call the dentist"), "Remind me about the dentist on Tuesday at 3.": ("12-29 15:00", "the dentist"), "Remind me about the dentist on the 29th at 3.": ("12-29 15:00", "the dentist"),
    "Wake me up on December 29th at 7.": ("12-29 07:00", "Alarm"), "remind me at ten to noon to call mom": ("12-26 11:50", "to call mom"), "remind me at ten to midnight to check the oven": ("12-25 23:50", "to check the oven"),
    "remind me at half past midnight to do the round": ("12-26 00:30", "to do the round"), "remind me at ten to four to join the call": ("12-25 15:50", "to join the call"), "set an alarm for seven Monday to Friday": ("12-28 07:00", "Alarm", [0, 1, 2, 3, 4]),
    "remind me to take my pills Monday to Friday at nine": ("12-28 09:00", "to take my pills", [0, 1, 2, 3, 4]), "remind me to stretch Monday through Friday at eleven": ("12-28 11:00", "to stretch", [0, 1, 2, 3, 4]),
    "Set an alarm for seven thirty.": ("12-25 19:30", "Alarm"), "Set an alarm for eight oh five.": ("12-25 20:05", "Alarm"), "Set an alarm for four fifteen.": ("12-25 16:15", "Alarm"), 
    "wake me up tomorrow morning at three": ("12-26 03:00", "Alarm"), "wake me up tomorrow at 3 pm": ("12-26 15:00", "Alarm"), "wake me tomorrow at 8": ("12-26 08:00", "Alarm"), "set an alarm for every day at 3 am": ("12-26 03:00", "Alarm", [0, 1, 2, 3, 4, 5, 6]),
    "laundry alarm for 5 pm": ("12-25 17:00", "laundry"), "3 am alarm": ("12-26 03:00", "Alarm"), "set my alarm to 7": ("12-25 19:00", "Alarm"), "set an alarm for seven for work": ("12-25 19:00", "work"), "no wake me at 6": ("12-26 06:00", "Alarm"),
    "set a reminder for tomorrow at 4 to call the dentist": ("12-26 16:00", "to call the dentist"), "remind me at three to tell Sam the meeting is at five": ("12-25 15:00", "to tell Sam the meeting is at five"),
    "remind me to tell Sam the meeting is at five at three": ("12-25 15:00", "to tell Sam the meeting is at five"), "remind me to pick up what is left at five": ("12-25 17:00", "to pick up what is left"), "remind me at 4 that the call is at 5": ("12-25 16:00", "the call is at 5"),
    "remind me to buy a ticket for Friday at five": ("12-25 17:00", "to buy a ticket for Friday"), "Remind me to call school after lunch at 1.": ("12-26 13:00", "to call school after lunch"), "Remind me at five to say no to the raffle.": ("12-25 17:00", "to say no to the raffle"),
    "remind me at five to tell Sam I mean it": ("12-25 17:00", "to tell Sam I mean it"), "remind me to make it to the gym at 6": ("12-25 18:00", "to make it to the gym"), "remind me at 6 to wait for the bus": ("12-25 18:00", "to wait for the bus"),
    "remind me to read from page 5 at 10 pm": ("12-25 22:00", "to read from page 5"), "Remind me every day at five to walk for thirty minutes": ("12-25 17:00", "to walk for thirty minutes", [0, 1, 2, 3, 4, 5, 6]),
    "Remind me at eight to take the drops for five days": ("12-25 20:00", "to take the drops for five days"), "Remind me every day at seven to take my morning pill": ("12-26 07:00", "to take my morning pill", [0, 1, 2, 3, 4, 5, 6]),
    "remind me every night at eleven to lock the door for the night": ("12-25 23:00", "to lock the door for the night", [0, 1, 2, 3, 4, 5, 6]), "remind me every evening at 9 to lay out clothes for tomorrow": ("12-25 21:00", "to lay out clothes for tomorrow", [0, 1, 2, 3, 4, 5, 6]),
    "remind me every day at 7 to only drink water": ("12-26 07:00", "to only drink water", [0, 1, 2, 3, 4, 5, 6]), "remind me every day at 10 to post today's photo": ("12-26 10:00", "to post today's photo", [0, 1, 2, 3, 4, 5, 6]), "remind me at 7 to say never mind": ("12-25 19:00", "to say never mind"),
    "remind me at 6 to cancel it": ("12-25 18:00", "to cancel it"), "remind me at 7 to wait for Tom": ("12-25 19:00", "to wait for Tom"), "remind me to watch the 8 o'clock news at 5 to 8": ("12-25 19:55", "to watch the 8 o'clock news"), "remind me about the 8 o'clock news at 7:55": ("12-25 19:55", "the 8 o'clock news"),
    "set an alarm for 5:45 am for the 7 am train": ("12-26 05:45", "the 7 am train", None), "remind me about my 6 o'clock at 5:30": ("12-25 17:30", "my 6 o'clock"), "remind me about Monday night football at 8": ("12-25 20:00", "Monday night football"), "remind me about the good food on Friday at 10": ("12-25 22:00", "the good food"),
    "Remind me at eight to take my pills please dear": ("12-25 20:00", "to take my pills"), "Remind me at six to call my dear friend": ("12-25 18:00", "to call my dear friend"), "remind me every hour to drink water": ("12-25 15:00", "to drink water"),
    # noon and midnight with their number in front, and an evening written with a zero
    "Remind me to water the plants on December 29 at 12 noon.": ("12-29 12:00", "to water the plants"), "Remind me on December 29 at 12 noon to water the plants.": ("12-29 12:00", "to water the plants"), "remind me to water the plants tomorrow at twelve noon": ("12-26 12:00", "to water the plants"),
    "Remind me to water the plants at 12:00 noon.": ("12-26 12:00", "to water the plants"), "remind me every day at 12 noon to stretch": ("12-26 12:00", "to stretch", [0, 1, 2, 3, 4, 5, 6]), "Wake me at 12 midnight.": ("12-26 00:00", "Alarm"), "remind me at half past noon to eat": ("12-26 12:30", "to eat"),
    "Remind me to water the plants on December 29 at 06:30 PM.": ("12-29 18:30", "to water the plants"), "Remind me at 06:30 PM to water the plants.": ("12-25 18:30", "to water the plants"), "Set an alarm for 06:30 pm.": ("12-25 18:30", "Alarm"), "remind me at 09:30 at night to lock up": ("12-25 21:30", "to lock up"),
    "remind me at 06:30 AM to water the plants": ("12-26 06:30", "to water the plants"), "remind me at 06:30 to water the plants": ("12-26 06:30", "to water the plants"), "remind me at 02:30 at night to look": ("12-26 02:30", "to look"),
    # two numbers and short words that are no date, and a date that belongs to what it is about
    "remind me to read chapter 3/4 at 5 pm": ("12-25 17:00", "to read chapter 3/4"), "remind me to pay 2/3 of the rent at 5 pm": ("12-25 17:00", "to pay 2/3 of the rent"), "remind me to install version 2.2 at 5 pm": ("12-25 17:00", "to install version 2.2"), "remind me to call 555-02-29 at 5 pm": ("12-25 17:00", "to call 555-02-29"),
    "remind me to enjoy the sun at 5 pm": ("12-25 17:00", "to enjoy the sun"), "remind me to call Jan at 5 pm": ("12-25 17:00", "to call Jan"), "remind me at 5 pm to buy tickets for Feb 29": ("12-25 17:00", "to buy tickets for Feb 29"), "remind me at 5 pm to pay by Feb 29": ("12-25 17:00", "to pay by Feb 29"),
    "remind me to lock up in the evening at 06:30 PM": ("12-25 18:30", "to lock up in the evening"), "remind me to enjoy the sun in the evening at 06:30 PM": ("12-25 18:30", "to enjoy the sun in the evening"), "remind me to pay by evening at 5 pm": ("12-25 17:00", "to pay by evening"),
    "remind me at 5 pm to buy tickets for Fri evening": ("12-25 17:00", "to buy tickets for Fri evening"), "remind me to water the plants on Tuesday evening at 06:30 PM": ("12-29 18:30", "to water the plants"),
    "at six remind me to buy a present for Christmas": ("12-25 18:00", "to buy a present for Christmas"), "at six remind me to buy a ticket for Friday": ("12-25 18:00", "to buy a ticket for Friday"), "at six remind me to ask Ken if he can work on Saturday": ("12-25 18:00", "to ask Ken if he can work on Saturday"), "at noon remind me to be home at 6": ("12-26 12:00", "to be home at 6"),
}
FOR = {
    "Set a timer for ten minutes. Ten minutes.": (600, None), "Set a timer for an hour. An hour.": (3600, None), "Remind me in ten minutes, ten minutes to call mom.": (600, "to call mom"), "Set a timer for one hour thirty minutes.": (5400, None),
    "Set a timer for two hours thirty minutes ten seconds.": (9010, None), "Set a timer for an hour and a half": (5400, None), "set a timer for a quarter of an hour": (900, None), "set a timer for three quarters of an hour": (2700, None),
    "set a push up timer for one minute": (60, "push up"), "set a check in timer for ten minutes": (600, "check in"), "start a make up timer for 15 minutes": (900, "make up"), "remind me in 3 hours to actually eat something": (10800, "to actually eat something"), "remind me in 10 minutes to cancel it": (600, "to cancel it"),
    "set a timer for a half hour": (1800, None), "set a half hour timer for the bread": (1800, "bread"), "set a timer for 1.5 hours": (5400, None), "remind me in a half hour to flip it": (1800, "to flip it"),
    "Set a timer, ten minutes.": (600, None), "timer 12 minutes": (720, None), "set up a timer for ten minutes": (600, None), "set another timer for ten minutes": (600, None), "start a pasta timer for ten minutes": (600, "pasta"), "set the timer to 12 minutes": (720, None),
    "set a timer for ten minutes for the no knead bread": (600, "no knead bread"), "set a timer for ten minutes for Sam's no bake cookies": (600, "Sam's no bake cookies"), "Set a timer for ten minutes for Mr. Smith.": (600, "Mr. Smith"),
    "set a timer for ten minutes for the pasta not the sauce": (600, "pasta not the sauce"), "remind me in ten minutes to say no to Pam": (600, "to say no to Pam"), "Set a timer for ten minutes for the tea please dear": (600, "tea"),
}
BRAIN = """
set a soup timer for 10 minutes for pasta | cancel the timer for 10 minutes for pasta | stop the timer for ten minutes for tea |
Remind me about the concert on New Year's Eve at 3. | Remind me about the concert the day after Christmas at 3. | Remind me about the party on Emma's birthday at 3. | Remind me about the dentist a week from Tuesday at 3. | Remind me to pay the piano teacher at the end of the month at 9.
Remind me to renew the passport in March at 9. | remind me to send the invoice by Friday at noon | remind me to move the meeting to Friday at 3 | remind me to send the invoice no later than 5 pm | remind me on Tuesday the 28th at 3 to call
Remind me every morning at eight to take the antibiotics for ten days | Remind me every day at eight to take my pills until Friday | Remind me every day at 7 to give Emma her medicine except Sunday. | Remind me every day at eight to take my pills starting tomorrow
Remind me every day at eight for a week to take my pills | Wake me every day at seven for a week | remind me every hour to check the pump until 6 | remind me every half hour to stretch for three hours | remind me every hour to stretch on weekdays
remind me every day at 5 to call mom only on workdays | remind me every day at 9 to log in unless it's a holiday | alarm at six thirty Monday to Thursday | Remind me every day at eight to take my evening pill | Remind me every day at six to take my morning pill
remind me at 5 to call mom no at 6 | remind me at 5 to call mom never mind | remind me at 5 to call mom forget it | remind me at 5 to call mom no don't | Remind me at five to push the release, I mean six. | remind me at six to call mom, actually make it seven
remind me to send the invoice tomorrow at 9 no at 10 | set an alarm for 7 no for 8 | remind me in an hour to call mom, never mind | remind me in half an hour to call Sam, wait, Pam | Remind me at five to call the school. No, at six. | Set an alarm for seven to walk the dog, no, six thirty.
Set a timer for ten minutes for the pasta. No wait, make that twelve. | set a timer for ten minutes for the eggs no fifteen | Set a timer for ten minutes for the soup. No, twelve. | Set a timer for ten minutes for the eggs, scratch that
Set a timer for ten minutes for the soup, twelve for the rice. | Remind me in ten minutes to stir the soup, in twenty to turn it off. | Remind me at 4 to pick up Emma, at 5 to pick up Liam. | Set a timer for ten minutes for the pasta. Liam, stop that.
set a timer for five minutes ten minutes | Set a timer for fifteen minutes. Fifty minutes. | Set a timer for half an hour. Thirty minutes. | Set an alarm for seven. Seven o'clock. | Wake me up at seven. Seven. | Set an alarm four seven. | set an alarm for seven for seven thirty
wake me up tomorrow at 3 | set an alarm for every weekday at 3 | wake me on Friday at half past three | set an alarm for 12 | remind me at 6 to 8 pm to charge the car
cancel alarm for 6 30 | delete alarm at eight | skip alarm tomorrow at 7 | snooze alarm for ten minutes | no alarm tomorrow at 7 | no alarm at 7 | no reminder at 5 to call mom | no timer for ten minutes | my 7 am alarm | the 7 o'clock alarm please
he said timer 12 minutes | my mom said timer for ten minutes | cancel the timer for ten minutes | stop timer for five minutes | change the timer to 15 minutes | extend the timer for five minutes | restart the timer for ten minutes | make the timer 12 minutes
remind me to tell Sam the meeting is at five | remind me that my flight is at 6 p.m. | remind me that the deadline is on January 15th | remind me to tell Priya the call starts at ten | remind me to email Karen that I'm out on Friday | remind me to ask Ken if he can work on Saturday
remind me that my flight leaves on Friday at 5 am | remind me to check if the shop is open on Sunday | remind me to return the book that is due on Friday | remind me to ask Ken if he is home in an hour | remind me to ask Lena what she is doing on Saturday
set a check timer for ten minutes | show my timer for ten minutes | turn on timer for ten minutes | set a timer for a half hour thirty minutes | set a timer for two half hours | set a timer for 1, 5 minutes | remind me in 10 minutes to call mom, cancel it | set a timer for ten minutes for actually twelve
remind me to pay rent on the last Friday of January at 9 | remind me to phone home on the first Monday of March at 8 | remind me at 9 to pay rent on the 2nd Friday of January
remind me to chase the figures in two business days at nine | remind me to review the minutes in three working days at noon | remind me to call Sam in a month at 10 | remind me to call Sam in two weekdays at 9
remind me at nine to call Sam in two business days | remind me at ten to call Sam in a month | remind me at nine to call Sam in 30 minutes | remind me to call Sam in two business days at nine on Friday
remind me to check in half a day at nine | remind me to call in half day at nine | remind me to take my pills every half minute
remind me about Black Friday at 9 | remind me about Easter Sunday at 10 | set an alarm for 5:45 for the 7 am train | remind me to walk on Monday mornings at 5 | remind me about my 6 o'clock | remind me every 5 minutes for an hour to go | remind me to read in the evenings at 8 | remind me to read on weeknights at 8 | remind me every hour for the rest of the day to stand | remind me every hour to check the baby for the night | remind me every day at 7 to call mom from tomorrow
Remind me to water plants on Feb 29 at 6:30 PM. | Remind me to water plants on Feb 29th at 6:30 PM. | Remind me to water plants on 29 Feb at 6:30 PM. | Remind me to water plants on the 29th of Feb at noon | Remind me to water plants Feb 29 2028 at 6:30 PM. | Set an alarm for Feb 29 at 7 am.
Remind me to water plants on 2028-02-29 at 6:30 PM. | Remind me to water plants on 29/02/2028 at 6:30 PM. | Remind me to water plants on 2/29/28 at 6:30 PM. | Remind me to water plants on 2/29 at 6:30 PM. | Remind me to water plants on 29.2. at 18:30. | Set an alarm for 2028-02-29 at 7 am.
Remind me at 6:30 PM to water plants on Feb 29. | Remind me at 6:30 PM to water plants on 2028-02-29. | Remind me at 6:30 PM to water plants on 2/29. | At 6:30 PM remind me to water plants on Feb 29. | At 6:30 PM remind me to water plants on February 29. | At six remind me to call Sam on Friday. | At six remind me to call Sam tomorrow.
Remind me to water plants on Tue at 6:30 PM. | Remind me to water plants on Tue, Dec 29 at 6:30 PM. | Remind me to send the invoice by Fri at noon | Remind me to send the invoice by 2/29 at 5 pm | Remind me at 6 pm to water plants on Sat.
Remind me to water plants on Tue evening at 06:30 PM. | At 06:30 PM remind me to water plants on Tue evening. | Remind me to water plants Sat night at 06:30 PM | Remind me to water plants on Tue 29th at 06:30 PM. | At 6:30 PM remind me to water plants on Tue the 29th. | Set an alarm for Tue evening at 06:30 PM.
Remind me to water plants on Feb 29 in the evening at 06:30 PM. | At 06:30 PM remind me to water plants on February 29 in the evening. | Remind me to water plants on 2/29 in the evening at 6:30 PM. | At 6:30 PM remind me to water plants on the evening of Feb 29. | Remind me to water plants on Tue morning at 10 am.
At 06:30 PM remind me to call Sam on Christmas. | At six remind me to call Sam on New Year's Eve. | At six remind me to call Sam on his birthday.
Remind me to water plants on February 29 at 12 midnight. | remind me tomorrow at 12 midnight to post | remind me to call at 11 noon | remind me to call at half past 12 noon | remind me to call at 12:30 noon | remind me at 00:30 PM to look
""".replace("\n", " | ").strip(" |").split(" | ")
ANSWERS = {**dict.fromkeys(["okay I'm up", "ok ok i'm up", "I'm up", "i'm getting up", "switch off the alarm", "switch it off", "turn off the alarm", "alarm off", "I've taken my pill, thank you", "I took them", "I already took it", "already taken", "I've done it", "I'll do it now", "okay okay", "done"], 0),
           **dict.fromkeys(["hit snooze", "snooze ten", "snooze for ten", "ten more", "snooze ten minutes"], 600), "five more minutes": 300, "another half hour": 1800, "I had my pill, thanks": 0,
           **dict.fromkeys(["no", "I'm not up", "i'm not awake", "I haven't taken them yet", "I can't take them now", "okay open YouTube", "switch off the light", "ten", "I took the bus", "I took the wrong pills", "I took the wrong pill", "okay, I took the other pill", "I've taken my pill, open YouTube"])}
good = total = 0


def ok(name, fine, note=""):
    global good, total
    good += bool(fine); total += 1
    if not fine: print("FAIL", name, note)


def find(text): return reflex.find(text, Page())


with Clock(2026, 12, 25, 14, 0) as c:
    for text, want in AT.items():
        hit = find(text); r = when.row(hit.value, c.at) if hit and hit.kind == "timer" and "seconds" not in hit.value else None
        ok(text, r and (dt.datetime.fromtimestamp(r["at"]).strftime("%m-%d %H:%M"), r["what"], r.get("days")) == (*want, None)[:3], r or hit)
    for text, (seconds, what) in FOR.items():
        hit = find(text); ok(text, hit and hit.kind == "timer" and (hit.value.get("seconds"), hit.value.get("for")) == (seconds, what), hit)
    for text in BRAIN:
        hit = find(text); ok("for the brain: " + text, not (hit and hit.kind == "timer"), hit)
for now, text, want in (((2026, 11, 12, 0, 40), "wake me up tomorrow at 8", None), ((2026, 11, 12, 0, 40), "remind me tomorrow at 10 to hand in the essay", None), ((2026, 11, 12, 0, 40), "wake me at 8", "11-12 08:00"), ((2026, 11, 12, 0, 40), "wake me this morning at 8", "11-12 08:00"),
                        ((2026, 11, 11, 23, 30), "wake me up tomorrow at 8", "11-12 08:00"), ((2026, 11, 11, 20, 0), "set my alarm to 7", "11-12 07:00"), ((2026, 11, 11, 20, 0), "wake me up at 3", "11-12 03:00")):
    with Clock(*now) as c:
        hit = find(text); got = dt.datetime.fromtimestamp(when.row(hit.value, c.at)["at"]).strftime("%m-%d %H:%M") if hit and hit.kind == "timer" else None; ok(f"{text}, said at {now[3]}:{now[4]:02}", got == want, got)
for text, want in ANSWERS.items(): ok(f"{text!r} means {want}", when.answer(text) == want, when.answer(text))


# "Cancel the timer", and only the alarm is set: that one stays
def quick(text, *rows):
    timers = Fake(list=list(rows), all=list(rows), name=lambda t: t["what"] + str(t["at"])); h = habits.Habits.__new__(habits.Habits); h.timers, h.state, h.names = timers, dict(watchers=[], routines={}, schedules=[]), []
    return h.quick(text)


at = dt.datetime(2026, 12, 26, 7).timestamp(); alarm, call, pasta = dict(at=at, what="Alarm", kind="alarm"), dict(at=at, what="to call mom", kind="reminder"), dict(at=at, what="pasta")
for text in ("cancel the timer", "stop the timer", "delete my reminder", "turn the timer off"): ok(text + ": not the alarm", quick(text, alarm) is None, quick(text, alarm))
ok("cancel the timer: not the reminder", quick("cancel the timer", call) is None)
for text in ("cancel the timer", "turn the timer off", "turn the pasta timer off", "switch off the timer", "turn off the timer"): ok(text, (quick(text, pasta, alarm) or {}).get("cancel"), quick(text, pasta, alarm))
for text in ("cancel my alarm", "turn my alarm off", "switch off the alarm"): ok(text, (quick(text, pasta, alarm) or {}).get("ids") == ["Alarm" + str(at)], quick(text, pasta, alarm))
ok("delete all reminders: not the timer for the pasta", quick("delete all reminders", call, pasta) is None, quick("delete all reminders", call, pasta))
ok("delete all reminders", len((quick("delete all reminders", call, dict(at=at, what="to stretch"), alarm) or {}).get("ids", [])) == 2)
ok("cancel my reminder", (quick("cancel my reminder", call, alarm) or {}).get("cancel"))
print(f"{good}/{total}")
sys.exit(good != total)
