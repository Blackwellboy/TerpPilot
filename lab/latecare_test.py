"""Being late: what was due while the PC slept, the program was closed or a question stood open, and what waits in line. With a made-up clock. No model, no window, no sound.
    python lab/latecare_test.py [part ...]        parts: words night watches zone session line nudge sound"""
import ctypes, datetime as dt, json, os, queue, sys, threading, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import app, habits, late, soak_test as soak, when, words
from soak_test import OUT, check, how, push, seen, until
PARTS = sys.argv[1:]
late.quiet = lambda: 0                          # he sits at the PC, whoever runs this
CRT = ctypes.CDLL("ucrtbase")


class Clock:
    """The time as the program sees it, running on from any moment."""
    def __init__(self, *at): self.to(*at); habits.time = late.time = when.time = soak.pc.time = self
    def to(self, *at): self.plus = dt.datetime(*at).timestamp() - time.time()
    def time(self): return time.time() + self.plus
    def __getattr__(self, name): return getattr(time, name)
clock = Clock(2026, 12, 23, 9, 0)
def at(*t): return dt.datetime(*t).timestamp()


class Host:
    """What the habits need of the real one, with an answer to every question."""
    up = live = True; timers = desktop = None
    def __init__(self, name, yes=True):
        self.data, self.yes, self.did, self.told, self.asked, self.pushed, self.said, self.addons = OUT / name, yes, [], [], [], [], "", {}; self.data.mkdir(exist_ok=True)
    def push(self, **m): json.dumps(m); self.pushed.append(m)
    def log(self, *_, **k): pass
    def say(self, text, exact=False): self.told.append(text)
    def quote(self, text): self.told.append(text)
    def approve(self, *_): return True
    def do(self, text, wait=0, window=None, still=lambda: True):
        if not still(): return dict(status="stopped", say="Stopped before it began.")
        self.did.append(text); return dict(status="done", say="Done.")
    def wanted(self, what, item, who="", ask="", gone=None):
        self.asked.append((what, item, ask)); return self.yes(gone) if callable(self.yes) else self.yes


def plan(name, *rows, watchers=(), **k):
    """Habits as they are after a start, with this in their file."""
    host = Host(name, **k); (host.data / "habits.json").write_text(json.dumps(dict(routines={"Morning": dict(steps=["open my calendar", "read me the news"])}, watchers=list(watchers), schedules=[dict(id=n, request=ask, next=t, **more) for n, (ask, t, more) in enumerate(rows, 1)], missed=[], next=9)))
    return host, habits.Habits(host)
def sleeps(h, *to): clock.to(*to); habits.k.SetEvent(h.wake)
def rests(host, n=.4): time.sleep(n); return host


def words_():
    show = ["open my calendar", "open my calendar and the notes", "tell me the weather", "play lofi", "read me the news", "check my email", "tell me if the build is done", "show me my notes, then read them"]
    does = ["send the report to Sam", "open Twitch, then write hi", "search for flights and book one", "show me my mails and delete the spam", "turn off the lights", "find the invoice and email it", "\u00f6ffne den Kalender", "", "open the garage", "open a new account", "press Next", "tell Sam I am late", "commit the changes", "open obs start recording", "open discord mute everyone", "open the calendar add a meeting with Sam", "show everyone my screen", "show Sam the report", "read the report to Sam", "pause my subscription", "how about you email Sam the report", "what if you clear the folder", "open setup.exe", "open 5 SOL long", "open source the repo"]
    check("what only shows something", all(map(late.harmless, show)), [x for x in show if not late.harmless(x)]); check("what does something, or nobody knows", not any(map(late.harmless, does)), [x for x in does if late.harmless(x)])
    row = lambda ask, t, why="behind": dict(ask=ask, at=t, why=why, when="", id=None); now = at(2026, 12, 23, 9, 40)
    said = late.told([], [row("send the report", at(2026, 12, 23, 9))], now)[2]; check("one that is late", said == "This was for 9:00 AM, it is 9:40 AM now: send the report. Should I still do it?", said)
    five = late.told([], [row(f"thing {n}", at(2026, 12, 23, n), "asleep") for n in range(1, 6)], now); check("five after a night: one question, all of them on the card", five[2].count("?") == 1 and "2 more" in five[2] and five[1].count("\n") == 4, five)
    for some in ([], ["While I was closed: The export is done.\nIt is Should I send it? Yes.mp4."]):
        for rows in ([row("what is new on the site?", now - 9999, "closed")], [row("send the report", now - 9999), row("where is my package", now - 9000)], [row("press Next", now, "after")]):
            head, card, ask = late.told(some, rows, now); check(f"the voice's own question is known again ({len(rows)}, {rows[0]['why']})", words.puts(ask, ask) and "mp4" not in ask and (not some or "mp4" in card), ask)


def skip_at_dispatch():
    """A skip that wins just as a batch leaves the list must still count."""
    for automatic in (False, True):
        for before in (True, False):
            host = Host("skip-at-dispatch")
            pending = late.Late(host)
            pending.gone = threading.Event()
            names = ["open my calendar", "open the news"] if automatic else ["send the report", "post the picture"]
            pending.rows = [dict(ask=x, at=clock.time() - 600, why="asleep", harmless=automatic) for x in names]
            last, done = pending.rows[-1], pending.done
            skipped, dispatched, ready = [], [], threading.Event()

            def race(rows):
                if not before:
                    result = done(rows)
                worker = threading.Thread(target=lambda: skipped.append(pending.drop(last)), daemon=True)
                worker.start()
                worker.join(2)
                return done(rows) if before else result

            def capture(rows):
                dispatched.extend(r["ask"] for r in rows)
                ready.set()

            pending.done, pending.go, pending.say = race, capture, host.say
            pending.put(pending.rows[:], [], host.wanted)
            check(f"skip {'before' if before else 'after'} dispatch ({'automatic' if automatic else 'yes'})",
                  ready.wait(2) and skipped == [before] and dispatched == (names[:1] if before else names)
                  and not pending.rows and len(host.asked) == int(not automatic), (skipped, dispatched))


def night():
    skip_at_dispatch()
    clock.to(2026, 12, 23, 22, 0); every = dict(at="09:00", days=list(range(7)))
    host, h = plan("night", ("send the report to Sam", at(2026, 12, 24, 3), {}), ("back up my photos", at(2026, 12, 24, 4), {}), ("post the good morning", at(2026, 12, 24, 9), every), ("check the build", at(2026, 12, 24, 1), dict(every=60)), ("open my calendar", at(2026, 12, 24, 5), {}))
    rests(host, .2); sleeps(h, 2026, 12, 24, 11, 30); until(lambda: len(host.did) == 5); rests(host)
    check("asleep over five things: one question", len(host.asked) == 1 and host.asked[0][2].startswith("The PC was asleep, so 4 things were not done"), host.asked); check("nothing else is said", not host.told, host.told)
    check("after a yes each is done once, in its order", [x for x in host.did if x != "check the build"] == ["send the report to Sam", "back up my photos", "open my calendar", "post the good morning"], host.did)
    check("an hourly one is not made up for, it just goes on", host.did.count("check the build") <= 1 and not any("build" in a[1] for a in host.asked)); check("nothing is left as missed", not h.state["missed"] and not h.state["late"], h.state)
    check("the daily one comes again tomorrow at nine", h.state["schedules"][0]["next"] == at(2026, 12, 25, 9) or h.state["schedules"][1]["next"] == at(2026, 12, 25, 9)); h.close()
    host, h = plan("closed", ("send the report to Sam", at(2026, 12, 24, 3), {}), ("post the good morning", at(2026, 12, 21, 9), every), yes=False); until(lambda: host.asked and not h.state["late"] and not h.state["missed"]); rests(host)
    check("closed for days: a no, and nothing is done", len(host.asked) == 1 and not host.did and "I was closed" in host.asked[0][2] and not h.state["late"] and not h.state["missed"], (host.asked, host.did))
    check("of a daily one only the last is meant", "9:00 AM" in host.asked[0][2] and "Monday" not in host.asked[0][2], host.asked); h.close()
    host, h = plan("short", ("open my calendar", at(2026, 12, 24, 11, 15), {})); until(lambda: host.did and host.told); rests(host); check("a quarter of an hour late and harmless: done, with a word", host.did == ["open my calendar"] and not host.asked and "This was for 11:15 AM" in " ".join(host.told), (host.did, host.told, host.asked)); h.close()
    host, h = plan("routine", ("morning", at(2026, 12, 24, 11, 15), {})); rests(host); check("a routine that only shows things as well", host.did == ["morning"] and not host.asked, (host.did, host.asked)); h.close()
    host, h = plan("just", ("send the report to Sam", clock.time() - 40, {})); rests(host); check("half a minute is not late", host.did == ["send the report to Sam"] and not host.asked and not host.told, (host.asked, host.told)); h.close()
    host, h = plan("minutes", ("send the report to Sam", clock.time() - 100, {}), yes=False); rests(host); check("a minute and a half after a start is asked, as nothing was done then before", not host.did and len(host.asked) == 1, (host.did, host.asked)); h.close()
    host, h = plan("away", ("send the report to Sam", at(2026, 12, 24, 3), {})); host.live = False; h.close(); (host.data / "habits.json").write_text(json.dumps(dict(schedules=[dict(id=1, request="send the report to Sam", next=at(2026, 12, 24, 3))])))
    host.asked.clear(); host.did.clear(); soak.LOCKED[0] = True; h = habits.Habits(host); rests(host, .8); check("behind the lock screen nobody is asked", not host.asked and len(h.state["late"]) == 1, host.asked)
    h.close(); h.late.closed = True; h = habits.Habits(host); rests(host, .3); check("  and a restart does not lose it", not host.asked and len(h.late.rows) == 1); soak.LOCKED[0] = False; until(lambda: host.did); rests(host, .2); check("  he is back: asked once, done once", len(host.asked) == 1 and host.did == ["send the report to Sam"], (host.asked, host.did)); h.close()
    check("  what he answered after the restart is no longer missed", not h.state["missed"], h.state["missed"])
    h = habits.Habits(host); rests(host); check("  and not again after the next start", len(host.asked) == 1 and len(host.did) == 1); h.close()
    host, h = plan("nobody", ("send the report to Sam", at(2026, 12, 24, 3), {}), yes=None); rests(host); check("no answer is no yes, and it stays among the missed", not host.did and "send the report" in h.around() and not h.state["late"], h.state); h.close()
    host, h = plan("same", ("open the news", clock.time() + 1, {}), ("send the report", clock.time() + 1, {})); time.sleep(1.1); habits.k.SetEvent(h.wake); until(lambda: len(host.did) == 2, 4); rests(host); check("two for the same moment: each once, in their order", host.did == ["open the news", "send the report"] and not host.asked, host.did); h.close()
    gone = []
    def takes(ev):
        if not gone: gone.append(1); h.late.drop(h.late.rows[0]); return None if ev.wait(1) else True
        return True
    host, h = plan("one out", ("send the report", at(2026, 12, 24, 3), {}), ("back up my photos", at(2026, 12, 24, 4), {}), yes=takes); until(lambda: host.did); rests(host)
    check("one taken out of an open question: it is put again without it, and a yes is only for the rest", len(host.asked) == 2 and "report" not in host.asked[1][1] and host.did == ["back up my photos"], (host.asked, host.did)); h.close()


def watches():
    clock.to(2026, 12, 23, 9, 0); f = OUT / "x.mp4"; f.write_text("x"); old = [dict(id=n, what=what, kind="file", file=str(file), where=file.name, since=1, then=then, there=True) for n, what, file, then in ((1, "the export is done", f, "upload it to the drive"), (2, "the copy is finished", OUT / "gone.zip", "open the folder"))]
    host, h = plan("watches", ("send the report to Sam", at(2026, 12, 23, 3), {}), watchers=old); push_, ready = host.push, []
    def report(**m):
        if m.get("do") == "fired" and m.get("id") == 1: ready.append(h.late.settled())
        push_(**m)
    host.push = report; until(lambda: len(host.did) == 2, 12); rests(host)
    check("the last watch is off the list but its follow-up is still to come", ready == [False], ready)
    text = " ".join(a[1] for a in host.asked); check("what a watch found after a start and what was missed: one question", len(host.asked) == 1 and "While I was closed: The export is done." in text and "stopped watching for the copy is finished" in text and "Upload it" in host.asked[-1][1], host.asked)
    check("the follow-up of a file that is there is done after the yes, the other never", sorted(host.did) == ["send the report to Sam", "upload it to the drive"], host.did); h.close()
    f2 = OUT / "y.mp4"; f2.write_text("x"); host, h = plan("quietly", watchers=[dict(old[0], file=str(f2), where="y.mp4", then="open the folder")]); until(lambda: host.asked or host.did, 12); rests(host); check("a harmless follow-up of a watch that ended who knows when is asked as well", len(host.asked) == 1 and "open the folder" in host.asked[0][2], (host.asked, host.told)); h.close()
    host, h = plan("over"); x = dict(id=5, what="the export is done", kind="file", file=str(f), then="upload it to the drive"); so = lambda: h.still_so(x); slow = host.do
    def behind(minutes, change=lambda: None):
        def do(*a, **k): clock.plus += 60 * minutes; change(); return slow(*a, **k)
        host.do = do; host.did.clear(); host.asked.clear(); host.told.clear(); h.hand_in(x["then"], None, None, clock.time(), so); host.do = slow; until(lambda: host.did or host.told); return host
    behind(1); check("its turn comes a minute later and it is still so: done without a word", host.did == [x["then"]] and not host.told and not host.asked, (host.told, host.asked))
    behind(40); check("forty minutes behind a question: asked first", len(host.asked) == 1 and "it is" in host.asked[0][2] and host.did == [x["then"]], (host.asked, host.did))
    behind(40, f.unlink); check("the file is gone by then: not done, not asked, and said", not host.did and not host.asked and "not so any more" in " ".join(host.told), (host.did, host.told, host.asked))
    me = [os.getpid(), habits.born(os.getpid())]; name = next(n for pid, _, n in habits.programs() if pid == me[0])
    check("a program that ended is running again: not so any more", h.still_so(dict(kind="ends", process=[1, me[1] - 99], where=name)) is False and h.still_so(dict(kind="ends", process=me, where="nosuchthing.exe")) is True); h.close()


def zone_():
    def zone(tz): CRT._putenv(f"TZ={tz}".encode()); late.zone = lambda: (tz, 0, False)
    def told(): follow(); summer()[0] = -3600          # on a PC without summer time Windows' library leaves this at nothing when only TZ is set. A new zone in Windows itself it follows as it should
    summer = getattr(CRT, "__dstbias"); summer.restype = ctypes.POINTER(ctypes.c_long)
    follow, late.follow_zone = late.follow_zone, told
    was = late.zone; zone("EST5EDT"); late.follow_zone(); every = dict(at="09:00", days=list(range(7)))
    try:
        clock.to(2026, 12, 23, 6, 0); host, h = plan("zone", ("post the good morning", at(2026, 12, 23, 9), every), ("send the report", at(2026, 12, 23, 9), dict(at="09:00")), ("press Next", clock.time() + 1200, {})); rests(host, .2); absolute = clock.time(); timers = habits.time and soak.pc.Timers(OUT / "zone-timers.json", lambda *a: None)
        timers.put([dict(at=at(2026, 12, 24, 7), what="Alarm", kind="alarm", days=list(range(7)), clock="07:00"), dict(at=clock.time() + 600, what="pasta")]); h.timers = timers; twenty = h.state["schedules"][2]["next"]
        zone("PST8PDT"); habits.k.SetEvent(h.wake); until(lambda: h.zone[0] == "PST8PDT", 2); rests(host, .1); s = h.state["schedules"]
        check("three hours further west: nine is nine o'clock there", [dt.datetime.fromtimestamp(x["next"]).strftime("%d %H:%M") for x in s[:2]] == ["23 09:00"] * 2 and s[0]["next"] - absolute > 5.9 * 3600, s); check("  'in twenty minutes' stays twenty minutes", s[2]["next"] == twenty)
        check("  the alarm for every day moves, the pasta does not", dt.datetime.fromtimestamp(timers.list[0]["at"]).hour == 7 and abs(timers.list[1]["at"] - absolute - 600) < 2, timers.list); check("  and nothing was done or asked", not host.did and not host.asked)
        zone("GMT0"); habits.k.SetEvent(h.wake); until(lambda: host.did, 2); rests(host); check("far east, nine is over there: asked, once", len(host.asked) == 1 and "9:00 AM" in host.asked[0][2] and sorted(set(host.did)) == sorted(host.did), (host.asked, host.did)); h.close(); timers.closed = True; soak.pc.k.SetEvent(timers.poke)
        zone("EST5EDT"); late.follow_zone(); clock.to(2026, 12, 23, 6, 0); host, h = plan("flight", ("send the report", at(2026, 12, 23, 9), dict(at="09:00"))); h.put("schedules", dict(request="x", next=at(2026, 12, 23, 10), at="10:00")); h.close(); zone("PST8PDT"); h = habits.Habits(host); until(lambda: h.zone, 2); rests(host, .2)
        check("the zone changed while it was closed", dt.datetime.fromtimestamp(h.state["schedules"][0]["next"]).hour == 9 and not host.asked, h.state); h.close()
        zone("EST5EDT"); late.follow_zone(); day = dict(days=list(range(7)))
        for name, before, clock_, due, back in (("summer time begins", (2026, 3, 7, 20, 0), "09:00", (2026, 3, 8, 9), (2026, 3, 8, 9, 0, 1)), ("  an hour that is not there", (2026, 3, 7, 20, 0), "02:30", (2026, 3, 8, 3, 30), (2026, 3, 8, 3, 30, 1)), ("summer time ends", (2026, 10, 31, 20, 0), "09:00", (2026, 11, 1, 9), (2026, 11, 1, 9, 0, 1))):
            clock.to(*before); x = dict(at=clock_, **day); x["next"] = habits.Habits.following(x, clock.time()); host, h = plan("dst" + clock_[:2] + before[0].__str__() + str(before[1]), ("send the report", x.pop("next"), x)); rests(host, .2); sleeps(h, *back); until(lambda: host.did or host.asked, 2); rests(host, .2)
            next_ = dt.datetime.fromtimestamp(h.state["schedules"][0]["next"]); check(f"{name}: once, on time, and the next day at the same hour", host.did == ["send the report"] and not host.asked and next_.strftime("%H:%M") == clock_ and next_.date() == dt.date(*before[:2], before[2]) + dt.timedelta(2), (host.did, host.asked, next_)); h.close()
        clock.to(2026, 10, 31, 20, 0); host, h = plan("twice", ("send the report", at(2026, 11, 1, 1, 30), dict(at="01:30", **day))); rests(host, .2); sleeps(h, 2026, 11, 1, 1, 30, 1); until(lambda: host.did, 2); clock.plus += 3600; habits.k.SetEvent(h.wake); rests(host); check("the hour that comes twice: once", host.did == ["send the report"] and not host.asked, (host.did, host.asked)); h.close()
    finally: CRT._putenv(b"TZ="); late.zone, late.follow_zone = was, follow; late.follow_zone(); clock.to(2026, 12, 23, 9, 0)


def real(name):
    """The real session, with a stand-in for the brain. Its work can be held up."""
    how(); soak.parts.NOW = now = soak.parts.read("none"); now["voice"]["use"], now["ears"]["use"], now["addons"]["use"] = "none", "off", ["habits"]; seen.clear()
    s = app.Session(push, set(), OUT / name / "calls"); s.gate, s.ran, run = threading.Event(), [], s.terppilot.run
    s.run = lambda goal, *a, **k: (s.ran.append(goal), goal.startswith("long") and s.gate.wait(20), run(goal, *a, **k))[2]; s.terppilot.run = s.run; return s, s.host.habits
def busy(s): s.gate.clear(); n = len(s.ran); threading.Thread(target=s.errand, args=("long work", 60), daemon=True).start(); until(lambda: len(s.ran) > n)
def yes(s): time.sleep(s.pending["reads"] + .1); s.clicked(True)        # not before he can have read it
def done(s, ask): until(lambda: ask in s.ran and not s.active, 8)
def planned(h, ask, due=None, x=None): threading.Thread(target=h.hand_in, args=(ask, None, x, due or clock.time()), daemon=True).start(); until(lambda: any(ask in t for t, _ in h.host.s.line.rows())); time.sleep(.05)
def texts(kind): return " ".join(str(m.get("text") or "") for m in seen if m["t"] == kind)


def session_():
    clock.to(2026, 12, 23, 9, 0); s, h = real("late"); how(steps=[dict(do="answer", say="Sent it.")]); busy(s); planned(h, "send the report to Sam"); clock.plus += 40 * 60; s.gate.set()
    p = until(lambda: s.pending, 5); check("forty minutes behind other work: he is asked, and it does not run", p and p["question"].startswith("This was for 9:00 AM, it is 9:4") and "send the report to Sam" not in s.ran, (p and p["question"], s.ran))
    yes(s); done(s, "send the report to Sam"); check("  after his yes the planner does it, once", s.ran.count("send the report to Sam") == 1 and "Sent it." in texts("result"), (s.ran, texts("result")))
    s.host.approve = s.approve; busy(s); planned(h, "send the report to Sam"); clock.plus += 40 * 60; s.gate.set(); until(lambda: s.pending, 5); s.clicked(False); time.sleep(.3); check("  after a no it is not done, and nothing is left of it", s.ran.count("send the report to Sam") == 1 and not h.late.rows and not h.state["missed"], (s.ran, h.state))
    how(steps=[dict(do="answer", say="Here it is.")]); busy(s); seen.clear(); planned(h, "open my calendar"); clock.plus += 10 * 60; s.gate.set(); done(s, "open my calendar"); check("ten minutes late and harmless: done with a word", "open my calendar" in s.ran and "I do it now" in texts("saying") and not s.pending, (s.ran, texts("saying")))
    busy(s); planned(h, "send the report to Sam", clock.time()); planned(h, "post the picture", clock.time()); s.slept(9 * 3600); clock.plus += 9 * 3600; s.gate.set(); p = until(lambda: s.pending, 6)
    check("the PC slept over what was in line: one question about both", p and "2 things are late" in p["question"] and "Sam" in p["item"] and "picture" in p["item"], p and p["question"]); n = len(s.ran); s.stop(); time.sleep(.4); check("  Stop is a no to all of it", len(s.ran) == n and not s.pending, s.ran[n:])


def line_():
    jobs = queue.Queue(); line = late.Line(soak.Fake(jobs=jobs, host=soak.Fake(), epoch=0))
    put = lambda text: jobs.put((0, text, [], None))
    put("open the news"); line.asked("what's waiting?"); jobs.get(); put("send the report"); line.asked("skip that one")
    check("the one he heard is gone: skip that one leaves its replacement alone", jobs.qsize() == 1)
    put("open the calendar"); line.asked("what's waiting?"); put("post the picture"); line.asked("skip both")
    check("skip both leaves the one that came after he asked", [t for t, _ in line.rows()] == ["post the picture"])
    put("open the mail"); put("post the news"); line.asked("skip both of them")
    check("three are waiting: both is not all", jobs.qsize() == 3)
    drafts = ("open first draft", "open recipe", "open second draft", "open third draft")
    def left(*said):
        while not jobs.empty(): jobs.get()
        line.told = (-99.0, []); [put(x) for x in drafts]; answers = [line.asked(x)[0] for x in said]; return answers[-1], [t for t, _ in line.rows()]
    for all_ in ("Skip them all.", "skip all of them", "skip all"):
        got = left("skip the draft one", all_); check(f"asked which of three drafts, and he says {all_!r}: only those", got == ("Okay, I skip all 3.", ["open recipe"]), got)
    check("everything is still everything", left("skip the draft one", "skip everything") == ("Okay, I skip all 4.", []) == left("skip them all") == left("what's waiting?", "skip them all"), left("what's waiting?", "skip them all"))
    check("and asked which one without a choice of his own, all are meant", left("what's waiting?", "skip that one", "skip them all") == ("Okay, I skip all 4.", []), left("what's waiting?", "skip that one", "skip them all"))
    check("one of the three is named after all", left("skip the draft one", "skip the third one")[1] == list(drafts[:3]), left("skip the draft one", "skip the third one"))
    got = left("skip the draft one", "skip that one", "skip them all")
    check("asking which one again keeps the choice between drafts", got == ("Okay, I skip all 3.", ["open recipe"]), got)
    while not jobs.empty(): jobs.get()
    [put(x) for x in drafts]
    line.asked("what's waiting?"); line.asked("skip that one"); put("open a new recipe"); line.asked("skip them all")
    check("an arrival after the question was not offered", [t for t, _ in line.rows()] == ["open a new recipe"])
    while not jobs.empty(): jobs.get()
    put("open recipe")
    for n in range(1, 7): put(f"open draft {n}")
    question = line.asked("skip the draft one")[0]
    put("open draft 1")
    reply = line.asked("skip them all")[0]
    check("only the five named drafts, not the sixth or a new arrival", "draft 5" in question and "draft 6" not in question and reply == "Okay, I skip all 5." and [t for t, _ in line.rows()] == ["open recipe", "open draft 6", "open draft 1"], (question, reply))
    while not jobs.empty(): jobs.get()
    s, h = real("line"); q = lambda: [t for t, _ in s.line.rows()]; said = lambda text: (seen.clear(), s.in_line(text, time.perf_counter()), texts("saying"))[1:]
    check("nothing waits", said("What's waiting?") == (True, "Nothing is waiting.") and not s.in_line("skip that one") and not s.in_line("do the last one first")); how(steps=[dict(do="answer", say="Fine.")])
    busy(s); seen.clear(); [planned(h, x) for x in ("send the report to Sam", "open Twitch", "post the picture")]; until(lambda: any(m["t"] == "line" and len(m["rows"]) == 3 for m in seen), 2)
    check("the bar shows the three that wait, and not as if they were being done", [r["text"] for r in [m for m in seen if m["t"] == "line"][-1]["rows"]] == q() and "Twitch" not in texts("job"), seen)
    r = said("do the last one first"); check("he heard that nothing waits, and then three came: the last one is the last of these", r[0] and q() == ["post the picture", "send the report to Sam", "open Twitch"], (r, q())); s.line.told = (-99.0, []); s.lined = -99.0
    [s.line.first(x) for text in ("open Twitch", "send the report to Sam") for t, x in s.line.rows() if t == text]
    r = said("Hey Terp, what's waiting?"); check("what's waiting?", r[0] and r[1] == "3 things are waiting. 1, send the report to Sam. 2, open Twitch. 3, post the picture.", r)
    r = said("Skip the second one, please."); check("skip the second one", r[0] and "open Twitch" in r[1] and q() == ["send the report to Sam", "post the picture"], (r, q())); s.sort_out(dict(text="Skip the second one, please", talk=[])); check("  the voice service passes it on as well: not a second one", len(q()) == 2, q())
    r = said("do the last one first"); check("do the last one first", r[0] and q() == ["post the picture", "send the report to Sam"], (r, q())); s.lined = -99.0
    r = said("skip that one"); check("skip that one, and there are two: he is asked which", r[1].startswith("Which one?") and len(q()) == 2, r); r = said("the fifth one"); check("other words go their usual way", not r[0]); r = said("skip the fifth one"); check("one that is not there", r[1] == "Only 2 are waiting." and len(q()) == 2, r)
    s.line.told = (-99.0, []); check("words about the window are not taken for the line", not any(s.in_line(x) for x in ("cancel the last one", "delete the first one", "skip the intro", "skip", "drop it", "open the first one", "forget it", "make the first one bigger", "what's waiting for me in my inbox", "skip it", "don't do that", "who is waiting?")) and len(q()) == 2, q())
    r = said("skip the report one"); check("by its name", "Sam" in r[1] and q() == ["post the picture"], (r, q())); row = [m for m in seen if m["t"] == "line"]; until(lambda: s.line.shown and len(s.line.shown) == 1, 2); s.line.clicked(dict(id=s.line.shown[0][0], text="something else")); check("a click for another one does nothing", len(q()) == 1)
    planned(h, "open Twitch"); s.gate.set(); until(lambda: "open Twitch" in s.ran, 8); check("the line goes on in the new order, and what he skipped never ran", s.ran == ["long work", "post the picture", "open Twitch"], s.ran); until(lambda: not s.line.shown, 2); check("the bar is empty again", not s.line.shown)
    # behind a question
    until(lambda: not s.active and s.jobs.empty(), 8); hold = threading.Event(); s.terppilot.run = lambda goal, *a, **k: (s.ran.append(goal), hold.wait(20), dict(status="done", say="", steps=[]))[2]; threading.Thread(target=s.errand, args=("first", 60), daemon=True).start(); until(lambda: "first" in s.ran)
    box = []; threading.Thread(target=lambda: box.append(s.approve("Delete the file", "a.txt")), daemon=True).start(); p = until(lambda: s.pending); planned(h, "send the report to Sam"); planned(h, "open Twitch")
    p.update(put=time.perf_counter()); check("a question is open: 'skip it' stays his no to that", not s.in_line("skip it") and not s.in_line("skip that one") and len(q()) == 2, (q(), s.pending is p, s.pending, s.mode, s.line.told, s.active)); s.settled("what's waiting?", time.perf_counter()); check("  what waits is told, and a yes counts only when the question was put again", "2 things are waiting" in texts("saying") and s.pending is p and (p["put"] is None or s.mode), p["put"])
    p.update(aside=True, put=None); seen.clear(); told = []; s.speak = told.append; s.settled("what's waiting?", time.perf_counter()); del s.speak; check("  a question that only a click may answer is not read out by that", len(told) == 1 and "waiting" in told[0] and "Delete" not in told[0], told); p.update(aside=False)
    s.settled("skip the first one", time.perf_counter()); check("  'skip the first one' is no answer to it", s.pending is p and not box and q() == ["open Twitch"], (box, q())); s.answer(False, "click"); hold.set(); until(lambda: box); check("  and nothing here said yes", box == [False], box)
    # three late ones in one question
    s.terppilot.run = s.run; s.ran.clear(); until(lambda: not s.active and s.jobs.empty(), 8); s.ran.clear(); clock.to(2026, 12, 23, 12, 0); h.late.add([h.row(x, at(2026, 12, 23, n), "asleep") for n, x in ((3, "send the report to Sam"), (4, "back up the photos"), (5, "post the picture"))]); until(lambda: s.pending and "3 things" in s.pending["question"], 5)
    s.in_line("skip the last one"); p = until(lambda: s.pending if s.pending and "2 things" in s.pending["question"] else None, 5); check("three late ones, 'skip the last one': asked again about two", p and "picture" not in p["item"], s.pending and s.pending["question"])
    yes(s); until(lambda: len(s.ran) == 2, 8); time.sleep(.3); check("  and a yes does those two", s.ran == ["send the report to Sam", "back up the photos"], s.ran)
    t = [0] * 200
    for n in range(200): a = time.perf_counter(); s.line.asked("open youtube and play the last video", False); s.line.show(); t[n] = time.perf_counter() - a
    print(f"      what a request costs more: {1e6 * sorted(t)[100]:.0f} us, the median of 200")


def nudge_():
    """"Hello?" while something is being done: he hears how far it is, and it is no request of its own."""
    s, h = real("nudge"); said = lambda text: (seen.clear(), s.in_line(text, time.perf_counter()), texts("saying"))[1:]; ways = "Hello? Are you still there?|Hello?|How's it going?|What's taking so long?|Are you done yet?|What are you doing right now?|I asked you to do something|I asked you to do the long work"
    how(steps=[dict(do="answer", say="Fine.")]); check("nothing is being done: such words go their usual way", not any(s.in_line(x) for x in ways.split("|")))
    busy(s); until(lambda: s.active); wrong = [(x, r) for x in ways.split("|") if (r := said(x)) != (True, "I'm still on it: long work. Still working out how.")]; check("while a job runs: how far it is, at once", not wrong, wrong)
    s.on_step("step", step=dict(do="click"), name="Next", ok=True, ms=1); r = said("How far are you?"); check("  with the last step", r[1] == "I'm still on it: long work. Last step: Clicked Next.", r)
    s.on_step("step", step=dict(do="type", text="a private line"), name="", ok=True, ms=1); r = said("How far are you?"); check("  what it typed is not said aloud", "private" not in r[1] and "Typed it in" in r[1], r)
    no = [x for x in ("What are you doing tonight, ask Sam", "Is it done raining in Oslo?", "Say hello to Sam", "I asked you to open the letter", "Is there any news about the election?", "How's it going to look in blue?", "Are you ready to rumble, play that song", "stop", "never mind") if s.in_line(x)]; check("  a request stays a request", not no, no)
    check("  and none of it was put in line", s.ran == ["long work"] and s.jobs.empty(), (s.ran, s.jobs.qsize())); s.gate.set(); until(lambda: not s.active, 8); check("  afterwards it is about nothing again", not s.in_line("Are you done yet?")); s.stop()


def sound_():
    """"Pause the music" while something else is being done: at once, and that work goes on."""
    s, h = real("sound"); did = []; pc = soak.pc; keep = pc.media, pc.sound, pc.volume, s.desktop.current
    pc.media, pc.sound, pc.volume = lambda act: did.append(act), lambda act, to=None: did.append((act, to)), lambda: (40, False); s.desktop.current = lambda: None
    try:
        now = lambda text: (did.clear(), s.beside(text), time.sleep(.15), list(did))[1::2]
        check("nothing is being done: such words go their usual way", now("pause the music") == (False, []))
        busy(s); until(lambda: s.active); want = {"Pause the music.": "pause", "Um, next song": "next", "Can you turn it down a bit?": ("quieter", None), "a little louder": None, "louder": ("louder", None), "set the volume to 30": ("volume", 30), "mute the PC": ("mute", None), "resume the music": "play"}
        wrong = [(t, r) for t, w in want.items() if w and (r := now(t)) != (True, [w])]; check("while a job runs: at once", not wrong, wrong)
        no = [(t, r) for t in ("pause", "stop", "skip this", "play some lofi", "turn up the heat in the game", "write a song about rain", "is the music too loud for you?", "open YouTube", "yes") if (r := now(t)) != (False, [])]; check("  anything else stays a request, and 'pause' alone may mean the work", not no, no)
        s.desktop.current = lambda: soak.Fake(player=lambda: None, at=dict(window_id=1)); r = now("louder"), now("mute the PC"), now("next song"); check("  the page in front has a sound of its own: louder waits, what is about the PC does not", r == ((False, []), (True, [("mute", None)]), (True, ["next"])), r); s.desktop.current = lambda: None
        s.jobs.put((s.epoch, "play the new song by Sam", [], None)); r = now("louder"); s.jobs.queue.clear(); check("  a song waits in line: then the order counts", r == (False, []), r)
        def broken(act): raise pc.Trouble("nothing is playing right now")
        pc.media = broken; seen.clear(); s.beside("pause the music"); time.sleep(.2); check("  what did not work is said", any("nothing is playing" in str(m).casefold() for m in seen), seen)
        check("  and the work was never touched", s.ran == ["long work"] and s.active == "long work" and s.jobs.empty(), (s.ran, s.active)); s.gate.set(); until(lambda: not s.active, 8); s.stop()
    finally: pc.media, pc.sound, pc.volume, s.desktop.current = keep


for part in (words_, night, watches, zone_, session_, line_, nudge_, sound_):
    if not PARTS or part.__name__.strip("_") in PARTS: print(f"-- {part.__name__.strip('_')}"); part()
for p in soak.psutil.Process().children(recursive=True):
    try: p.kill()
    except soak.psutil.NoSuchProcess: pass
print(f"{len(soak.failed)} failed: {soak.failed}" if soak.failed or soak.died else "all fine", soak.died or ""); sys.stdout.flush(); os._exit(bool(soak.failed or soak.died))
