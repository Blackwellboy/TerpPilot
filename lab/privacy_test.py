"""What is kept, what is read and what leaves the PC, held against docs/PRIVACY.md.

    python lab/privacy_test.py                                             the rules and the files. No window, no model
    TERPPILOT_LAB=privacy python lab/aside.py lab/privacy_test.py windows     password boxes and private apps, with a practice page and window of its own
    TERPPILOT_LAB=offline python lab/aside.py lab/privacy_test.py offline     the whole app with every part on this PC. Fails on any connection that is not to this PC itself
"""
from here import LAB, ROOT, SCRATCH
import json, os, re, shutil, socket, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace as Fake
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
PART = (sys.argv[1:] or ["rules"])[0]
HOME = Path(SCRATCH + "/privacy") / PART; shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)
AWAY = "192.0.2.1"              # an address kept for examples: nobody is there
if PART == "offline":           # before anything of the program is loaded
    os.environ.update(TERPPILOT_SETUP=str(HOME / "setup.toml"), HTTP_PROXY=f"http://{AWAY}:3128", HTTPS_PROXY=f"http://{AWAY}:3128", ALL_PROXY=f"http://{AWAY}:3128")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:1500], flush=True)


# ---- the rules -------------------------------------------------------------
SECRETS = {"hunter2x": "my password is hunter2x", "horse42": "the wifi password for the office is blue horse42", "4242 4242 4242 4242": "pay with 4242 4242 4242 4242 today",
           "482913": "your code is 482913", "771 204": "enter the code 771 204", "555443": "555443 is your verification code", "four two one": "the pin is four two one nine", "123-45-6789": "it is 123-45-6789",
           "sk-" + "a1B2" * 8: "use sk-" + "a1B2" * 8, "ghp_" + "x9" * 18: "ghp_" + "x9" * 18, "eyJhbGciOi": "eyJhbGciOiJIUzI1NiJ9." + "eyJzdWIiOiIxIn0abc.sig", "banana cat": "seed phrase: apple banana cat dog",
           "pw12": "https://bob:pw12@example.com/", "abc123": "https://x.com/cb?code=abc123&state=1", "swordfish": "type swordfish in the password box", "hunter3": "log in with password hunter3", "hunter4": "set the password to hunter4", "5" * 87: "key " + "5" * 87}
PLAIN = ["Set a timer for 10 minutes", "what is 47 times 1200", "put 1200 in the price box", "the password is wrong", "error code 4041", "write the code for a login page", "https://x.com/a/status/2001234567890123456",
         "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU", "call 305 555 0142", "4242 4242 4242 4243 is no card"]


def session(privacy):
    """A session without its windows and voices: only what it keeps."""
    import app, door, pc, undo
    s = app.Session.__new__(app.Session)
    s.lane = door.Lane()
    s.data, s.logs, s.file, s.hush, s.head, s.terppilot, s.jobs, s.pushed = HOME / "data", HOME / "data/calls", None, False, None, None, None, []
    s.push = lambda **m: s.pushed.append(m); s.forget(); s.state, s.pending, s.active, s.goals, s.outcome, s.last = "idle", None, None, 0, None, None
    s.renew = lambda: s.pushed.append(dict(t="renewed"))
    # Forget refreshes clients asynchronously. A failed model start can
    # write a new diagnostic to the just-cleared call log in this fixture.
    s.warm_thinker = lambda: None
    s.speaking = False
    s.memory = Fake(told=lambda step: "Noted")
    s.notes, s.timers, s.answer_ = pc.Notes(s.data / "memory.md"), pc.Timers(s.data / "timers.json", lambda *a: None), True
    s.terppilot = Fake(past=undo.Past(), window=None, spoken=""); s.outside = Fake(now=None, brain=None, known={})
    s.approve = lambda what, item: s.asked.append((what, item)) or s.answer_
    s.asked = []
    s.host = Fake(s=s, data=s.data, log=s.log, push=s.push, approve=s.approve, addons={}, minds={}, said="", owner=lambda do: None, desktop=Fake(has=lambda n: n in ("discord", "whatsapp")))
    privacy.names = privacy.Names(s.data / "private.txt")
    return s


def rules():
    import app, parts, pc, privacy, reflex
    for secret, line in SECRETS.items():
        check(f"not written down: {line[:44]}", secret not in privacy.scrub(line) and privacy.GONE in privacy.scrub(line), privacy.scrub(line))
    check("everything else is written as it was", all(privacy.scrub(x) == x for x in PLAIN), [privacy.scrub(x) for x in PLAIN if privacy.scrub(x) != x])
    class Laptop:                               # open three hours a day and never switched off. A wait only counts while it is awake, the clocks run on
        def __init__(self): self.awake, self.seen = 0.0, None
        def __getattr__(self, name): return getattr(time, name)
        def time(self): return began + 8 * self.awake
        def monotonic(self): return 8 * self.awake
        def wait(self, seconds): self.seen = self.seen or not late.exists() and 8 * self.awake / 86400; self.awake += seconds; return self.awake > 5 * 86400
    late, began = HOME / "laptop/calls/late.jsonl", time.time(); late.parent.mkdir(parents=True); late.write_text("{}"); (HOME / "laptop/settings.json").write_text('{"keep": 2}')
    p = privacy.Privacy.__new__(privacy.Privacy); p.host, p.off = Fake(data=HOME / "laptop", log=lambda *a, **k: None), Laptop(); privacy.time = p.off
    try: p.daily()
    finally: privacy.time = time
    check("a laptop that sleeps most of the day: a log that stays two days is gone after three, and not after eight", 2 <= p.off.seen <= 3.5, p.off.seen)
    s = session(privacy); p = privacy.Privacy(s.host); s.host.addons["privacy"] = p
    text = lambda: "".join(f.read_text("utf-8") for f in s.data.rglob("*") if f.is_file())
    s.logs.mkdir(parents=True, exist_ok=True); s.file = open(s.logs / "2026-01-01_000000.jsonl", "a", encoding="utf-8")
    s.on_step("step", step=dict(do="set", id=1, value="tiger77"), name="Password", ok=True, ms=1)
    s.terppilot.window = Fake(rows={3: dict(label="", focused=True, is_password=True)})
    s.on_step("step", step=dict(do="type", text="tiger88"), name=None, ok=True, ms=1)
    s.log("result", say="Typed tiger88 for you.", status="done", ms=1); s.log("hold", what="Send", item=["my password is tiger99"])
    s.mode = "dictate"; s.log("here", text="dear diary"); s.mode = ""
    s.feedback(dict(note="my password is tiger66"), None)
    check("the log, the bar and the feedback hold none of it", not re.search(r"tiger|diary", text() + str(s.pushed)), text())
    # No actual clipboard. A private answer can be echoed, shortened or
    # repeated in the next step even when the final answer is already hidden.
    import host, sent, system
    from unittest.mock import patch
    marker = "FernLedgerPrivate492"
    clipboard = object.__new__(system.System)
    clipboard.host = Fake(private=lambda: host.Host.private(s.host))
    clipboard.clip = Fake(look=lambda: ("text", marker + " and a second line"))
    journal = sent.Book()
    journal.begin("Use the clipboard")
    with patch.object(sent, "BOOK", journal):
        answer = clipboard.do_clipboard({}, None)
        check("the private answer is still available in this turn", marker in answer and s.hush)
        s.terppilot.window = None
        s.on_step("step", step=dict(do="type", text=marker), name="", ok=True, ms=7)
        s.on_step("repair", why="Could not enter " + marker)
        s.log("hold", what="Paste", item=[marker], asked=1)
        s.log("result", say=answer, status="answer", ms=8)
        call, s.file = s.file, None
        try:
            s.on_step("step", step=dict(do="set", id=1, value=marker), name="Field", ok=False, ms=9)
            s.hush = False
            s.on_step("step", step=dict(do="type", text="Public orchid"), name="", ok=True, ms=10)
        finally:
            s.file, s.hush = call, False
    check("private steps stay out of call logs, typed logs and recorded marks", marker not in text() + str(journal.list[-1].marks))
    check("ordinary steps are still recorded", "Public orchid" in text() and "Public orchid" in str(journal.list[-1].marks))
    try: s.notes.add("My Netflix password is hunter2"); no = ""
    except pc.Trouble as e: no = str(e)
    check("a password is not remembered, and it says why", "never keep" in no and not s.notes.all(), no)

    # forgetting: a log with lines from an hour ago and from now, in the file that is open and in an older one
    now, line = time.time(), lambda at, text: json.dumps(dict(at=at, kind="heard", text=text)) + "\n"
    s.file.write(line(now - 3600, "long ago") + line(now - 60, "just now")); s.file.flush()
    (s.logs / "b.jsonl").write_text(line(now - 3600, "old b") + line(now - 30, "new b"), "utf-8"); (s.logs / "c.jsonl").write_text(line(now - 20, "only new"), "utf-8")
    stamp = lambda at: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(at))
    (s.data / "agents.jsonl").write_text(json.dumps(dict(at=stamp(now - 7200), asked="agent old")) + "\n" + json.dumps(dict(at=stamp(now - 5), asked="agent new")) + "\n", "utf-8")
    s.notes.save(["He has a dog"]); s.notes.new.clear(); s.notes.add("He is in Rome today"); s.recent = [("user", "just now")]; s.terppilot.past.done = [Fake(at=now - 5000), Fake(at=now - 500)]
    s.host.said = "don't forget to delete the spam mail"; s.answer_ = False       # a model that got it wrong
    try: p.serve(dict(do="privacy", act="forget", **{"for": "10 minutes"}), None); no = False
    except pc.Trouble: no = True
    check("a model cannot forget for him, whatever words he used", no and len(s.asked) == 1 and "just now" in text(), s.asked); s.asked.clear(); s.answer_ = True
    s.truth = ("earlier request", time.perf_counter())
    s.traced.append((time.perf_counter(), ["earlier", "request"], False))
    ask = lambda said: (setattr(s.host, "said", said), p.serve(p.quick(reflex.plain(said), object()), None))[1]
    seen = s.data / "memory/noticed.json"; seen.parent.mkdir(exist_ok=True); rows = [[int(time.time()) - 86400, "open OBS"], [int(time.time()) - 60, "mute"]]; seen.write_text(json.dumps(dict(rows=rows, no=["a" * 16])), "utf-8")        # nobody here has the add-on notices, as when he left it out
    s.host.addons["trail"] = trail = Fake(lists={(1, 1): Fake(when=now - 900), (1, 2): Fake(when=now - 60)})
    import agents, habits
    from unittest.mock import patch
    a = agents.Agents.__new__(agents.Agents)
    a.hub = Fake(apps={})
    a.host, a.lock, a.off, a.file = s.host, threading.RLock(), threading.Event(), s.data / "agents_open.json"
    a.sums = a.reads = 1           # a summary was in flight when the owner asked to forget
    a.kept, a.was, a.open, a.answers, a.latest = [dict(name="shop", text="just now", at=now)], dict(kept=[], open=[]), {}, {}, None
    h = Fake(path=s.data / "habits.json", unread=False, state=dict(course={}, schedules=[], watchers=[], routines={"shop": "just now"}))
    with patch.object(os, "replace", side_effect=OSError("held")):
        a.save()
        try: habits.Habits.save(h)
        except (OSError, pc.Trouble): pass
    check("a failed save leaves no second copy of a message or a routine", not list(s.data.glob("*.new")))
    a.file.with_suffix(".new").write_text("just now")
    check("an unfinished save is named even if there is no other copy", "unfinished saves" in p.found())
    check("forget clears an unfinished save from before, too", a.forget(now - 600)[1] and not a.file.with_suffix(".new").exists())
    check("forget also withdraws the in-flight summary", not a.summing() and a.veiled(dict(digest=1)))
    half = [s.data / name for name in ("agents_open.new", "hermes_chats.json.new", "habits.new", "agents_open.json.new", "weather.json.new", "feedback.cut", "memory/pins.json.new", "calls/old.cut", "lists/Notes.txt.new", "backups/3.result.new", "addons-data/skills.json.new")]
    for path in half: path.parent.mkdir(exist_ok=True); path.write_text("just now")
    other = s.data / "other.new"; other.write_text("his")
    old = s.data / "tests.json.new"; old.write_text("old"); os.utime(old, (now - 3600,) * 2)
    if "agents" not in s.host.addons:
        older = dict(app="editor", id="old", name="file", answer=None, text="old", at=now-3600)
        newer = dict(older, id="new", text="just now", at=now-60)
        a.file.write_text(json.dumps(dict(kept=[older, newer], open=[])))
        check("forget with the agents switched off preserves older queued messages", p.agents(now-600)[1] and json.loads(a.file.read_text())["kept"] == [older])
        a.file.write_text('{"kept":')
        check("the unreadable queue is reported even with the agents off", not p.agents(now-600)[1] and a.file.read_text() == '{"kept":')
        a.file.unlink()
        refs = s.data / "hermes_chats.json"
        first = dict(id="first", binding="one", title="Old chat", cwd=str(s.data), updated=now-3600)
        second = dict(first, id="second", title="Recent chat", updated=now-60)
        refs.write_text(json.dumps(dict(profile=str(s.data / "profile"), chats=[first, second])), "utf-8")
        check("forget with Agents off keeps just the older Hermes chat", p.agents(now-600)[1] and json.loads(refs.read_bytes())["chats"] == [first])
        check("forget with Agents off removes the last local Hermes reference", p.agents(now-7200)[1] and not refs.exists())
        refs.write_text('{"chats":', "utf-8")
        held = []
        check("an unreadable local Hermes list is reported and left intact", not p.agents(now-600, held=held)[1] and refs.read_bytes() == b'{"chats":')
        check("only the unreadable local Hermes list is named", held == [refs.name], held)
        a.file.write_text('{"kept":')
        held = []
        check("both unreadable files are named when neither can be cleared",
              not p.agents(now-600, held=held)[1] and set(held) == {refs.name, a.file.name}, held)
        a.file.unlink()
        refs.unlink()
    s.chess_report, s.chess_saved = "Older game", now - 3600
    s.forget_chess(now - 600)
    check("an older requested game result survives the cutoff", s.chess_report == "Older game")
    s.chess_report, s.chess_saved = "Last game", now - 20
    revision = s.chess_revision
    told = ask("Forget the last ten minutes.")
    check("the recent game report and permission for a late reply are gone",
          not s.chess_report and s.chess_revision > revision)
    check("unfinished saves go even with the parts switched off, his own file and older ones stay", not any(x.exists() for x in half) and other.exists() and old.exists())
    other.unlink()
    left = text()
    check("neither an echo nor a correction is left for his next request", not s.traced and not s.sure_of())
    left = text(); check("the lists of results he looked at since then are gone as well", list(trail.lists) == [(1, 1)], trail.lists); del s.host.addons["trail"]
    check("forget the last ten minutes: gone everywhere", not re.search("just now|new b|only new|agent new|Rome", left) and not (s.logs / "c.jsonl").exists() and not s.recent and len(s.terppilot.past.done) == 1, left)
    check("also what was noticed, with the add-on for that switched off", "notices" not in s.host.addons and json.loads(seen.read_text("utf-8")) == dict(rows=rows[:1], no=["a" * 16]), seen.read_text("utf-8"))
    check("and what is older stays", all(x in left for x in ("long ago", "old b", "agent old", "He has a dog")), left)
    check("he said it himself, so it did not ask", not s.asked and s.goals >= app.FRESH, s.asked)
    check("it says what it cannot take back", "ChatGPT and Claude" in told, told)
    s.log("heard", text="after"); check("the log of the call goes on", "after" in text())
    s.host.said, s.answer_ = "what is the weather", False
    try: p.serve(dict(do="privacy", act="forget", **{"for": "2 hours"}), None); no = False
    except pc.Trouble: no = True
    check("if he did not say it, it asks, and a no keeps everything", no and s.asked and "long ago" in text(), s.asked)

    s.asked.clear()
    try: ask("Forget the last month"); no = False
    except pc.Trouble: no = True
    check("a month is nearly everything, so that asks as well", no and s.asked and "long ago" in text(), s.asked)
    import msvcrt
    (s.logs / "held.jsonl").write_text(line(now, "held"), "utf-8"); s.file.write(line(time.time(), "newest")); s.file.flush(); s.answer_ = True
    lock = open(s.logs / "held.jsonl", "r+"); msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 9)
    with half[0].open("w") as held:
        held.write("unfinished"); held.flush()
        try: told = ask("Forget the last minute")
        except pc.Trouble as e: told = str(e)
        check("a held copy of a message is named, too", half[0].name in told, told)
    lock.seek(0); msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 9); lock.close(); s.answer_ = False
    s.log("heard", text="still here"); check("a log that another program holds: it says so, the rest goes, and the log goes on", "held.jsonl" in told and "newest" not in text() and "still here" in text(), told)

    # everything
    with s.notes.path.open("r+") as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        check("a held memory file still counts among what would be deleted", "things to remember" in p.found())
    s.host.addons.update(agenda=Fake(feeds=[], unread=True), habits=Fake(state={}, unread=True)); s.timers.unread = True
    for name in ("habits.json", "calendar.json", "timers.json"): (s.data / name).write_text("{}")
    found = p.found(); check("held at startup: list what would go without guessing how many", all(x in found for x in ("timers", "calendars I can read", "routines, how far the last one got, watches and schedules")), found)
    s.host.addons.clear(); s.timers.unread = False; (s.data / "calendar.json").unlink()
    s.timers.add(600, "pasta"); (s.data / "menus").mkdir(); (s.data / "menus/x.json").write_text("[]"); (s.data / "settings.json").write_text('{"record": true}'); (s.data / "habits.json").write_text("{}"); (s.data / "callers.json").write_text("{}")
    for path in half: path.write_text("just now")
    s.asked.clear(); before = text()
    try: ask("Delete everything you have on me"); no = False
    except pc.Trouble: no = True
    check("delete everything asks first, and a no deletes nothing", no and len(s.asked) == 1 and text() == before, s.asked)
    check("the question says what there is", all(x in s.asked[0][1] for x in ("call logs", "1 thing to remember", "1 timer")), s.asked)
    outside_ = HOME / "his"; outside_.mkdir(); (outside_ / "keep.txt").write_text("his")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(s.data / "addons-data/link").replace("/", "\\"), str(outside_).replace("/", "\\")], capture_output=True)
    s.answer_ = True; told = ask("Delete everything you have on me")
    rest = sorted(str(f.relative_to(s.data)) for f in s.data.rglob("*") if f.is_file() and f.stat().st_size)
    check("a yes deletes it, the switches stay", rest == ["settings.json"] and not s.timers.list and not s.notes.all(), (rest, told))
    check("and nothing outside its own folder", (outside_ / "keep.txt").exists())
    s.file.close(); s.file = None

    log = s.logs / "damaged.jsonl"
    log.write_text('{"kind":"heard","text":"tea"}\n[]\n{}\n{"kind":"heard","text":4}\n{"kind":"said","text":"(private window)"}\n{"kind":"said","text":"Okay"}\n{"kind":', "utf-8")
    check("a damaged log leaves only the words of the call for the next one", s.earlier() == [("user", "tea"), ("assistant", "Okay")])
    log.unlink()

    # old logs
    old = s.logs / "old.jsonl"; old.write_text(line(now - 40 * 86400, "x"), "utf-8"); os.utime(old, (now - 40 * 86400,) * 2)
    young = s.logs / "young.jsonl"; young.write_text(line(now, "x"), "utf-8"); (s.data / "settings.json").write_text('{"keep": 0}'); privacy.tidy(s.data, p.days())
    kept = old.exists(); (s.data / "settings.json").write_text(json.dumps(dict(keep=privacy.KEEP))); privacy.tidy(s.data, p.days())
    check("logs go after 30 days, or never if he says 0", kept and not old.exists() and young.exists() and p.days() == 30)

    (s.data / "settings.json").write_text('{"keep": 0'); check("damaged settings delete nothing", p.days() == 0)
    def server(name, settings=None, log=False):
        d = HOME / name; (d / "calls").mkdir(parents=True)
        if log: (d / "calls/a.jsonl").write_text("{}")
        if settings: (d / "settings.json").write_text(settings)
        return app.Server(port=47692, logs=d / "calls").settings["keep"], json.loads((d / "settings.json").read_text())
    check("his logs from before stay, new ones have an end, and his choice stands", server("had", '{"record": false}', True) == (0, dict(record=False, keep=0)) and server("new")[0] == 30 and server("chose", '{"keep": 7}', True)[0] == 7)

    # An old settings file says nothing about how long logs stay. What if the first start cannot write that down?
    for name, settings in (("before", '{"record": false}'), ("gone", None), ("cut", '{"keep":')):
        data = HOME / name; log = data / "calls/old.jsonl"; log.parent.mkdir(parents=True); log.write_text("{}"); os.utime(log, (now - 40 * 86400,) * 2)
        if settings: (data / "settings.json").write_text(settings)
        def full(fd): raise OSError(28, "full")
        sync, os.fsync = os.fsync, full
        try: server_ = app.Server(port=47692, logs=log.parent)
        finally: os.fsync = sync
        before = privacy.Privacy.__new__(privacy.Privacy); before.host = Fake(data=data); privacy.tidy(data, before.days())
        check(f"disk full at the first start: the old log stays ({name})", server_.settings["keep"] == before.days() == 0 and log.exists(), (server_.settings["keep"], before.days(), log.exists()))

    # names
    from unittest.mock import patch
    import inbox, likely, scribe
    path = HOME / "held.txt"
    for call in ("stat", "read_bytes"):
        path.write_text("PracticeForms\n")
        known, fresh = privacy.Names(path), privacy.Names(path); known.all()
        with patch.object(Path, "read_bytes", side_effect=PermissionError) as read:
            check("an unchanged file uses the known list", known.hides("PracticeForms") and not known.hides("Other") and not read.called)
        with patch.object(privacy, "names", known):
            box = inbox.Inbox.__new__(inbox.Inbox)
            box.watches, box.chosen, box.guest = object(), lambda: dict(inbox=True), lambda: False
            box.news = lambda *a: [dict(app="Mail", who="Kim")]
            _, still = box.watching("Kim", 0)
            names = likely.Around(Fake(front=7, shy=lambda h: False, inside=lambda h: ["Marlo", "Kubek"]))
            names.far, names.open, names.at, names.shown = True, True, 7, ["Marlo", "Kubek"]
            check("before the change the watcher and speech names are allowed", still() and "Marlo" in names.hints())
            stamp = path.stat().st_mtime_ns
            path.write_text("PracticeForms\nMail\nMarlo\n")
            os.utime(path, ns=(stamp, stamp))       # even if the editor preserved the date
            with patch.object(Path, call, side_effect=PermissionError):
                check(f"private list held at {call}: the old and the new names are private", known.hides("PracticeForms") and known.hides("Other") and known.hides("Mail"))
                check(f"private list held at {call} on startup: leave everything alone", fresh.all() and fresh.hides("Other") and fresh.hides(url="https://example.org"))
                check("nothing queued is authorized by the stale list", not still() and names.hints() == list(scribe.OWN) and not names.prompt())
            check("when the new list can be read, only the public label goes", not still() and names.hints() == list(scribe.OWN) + ["Kubek"])
        check("read it again as soon as possible", fresh.hides("PracticeForms") and not fresh.hides("Other"))
    path.unlink(); check("removing the file really removes the names", not known.hides("PracticeForms") and known.hides("Bitwarden"))
    with patch.object(Path, "stat", side_effect=PermissionError):
        check("no previous file is no list to fall back on", known.hides("Other"))
    check("once the file is known to be absent again only the usual names are private", not known.hides("Other") and known.hides("Bitwarden"))
    n = privacy.names; n.add("Chase"); n.add("x.com"); n.add("gmail")
    check("a name covers the app and the site", n.hides("Chase.exe") and n.hides("chrome.exe", "Accounts", "https://secure.chase.com/a") and n.hides(title="Chase Online - Google Chrome") and n.hides(url="https://x.com/home")
          and n.hides(title="Home / X") and n.hides(url="https://mail.google.com/mail/u/0"))
    check("and nothing else", not n.hides("chrome.exe", "Windows X Lite review", "https://www.google.com/") and not n.hides("notepad.exe", "purchased.txt") and not n.hides(url="https://docs.google.com/"))
    m = privacy.Names(HOME / "more.txt"); m.add("google"); m.add("Edge")
    check("the browser's own name in a title is not the site's", not m.hides("chrome.exe", "Recipes - Google Chrome", "https://recipes.com/") and m.hides("chrome.exe", "Google - Google Chrome") and m.hides(url="https://www.google.com/search") and m.hides("msedge.exe", "Recipes - Personal - Microsoft\u200b Edge"))
    m.path.write_bytes("Caf\u00e9\nChase\n".encode("cp1252")); m.stamp = None
    check("a list saved by an old editor still counts", m.hides("Chase.exe") and m.hides(title="Caf\u00e9"), m.list)
    b = privacy.Names(HOME / "bank.txt"); b.add("secure.chase.com"); b.add("online.hsbc.co.uk"); b.add("meine.deutsche-bank.de")
    check("a site made private by its address goes by its own name, and not by the word in front of it", all(b.hides(url=x) for x in ("https://www.chase.com/", "https://www.hsbc.co.uk/", "https://www.deutsche-bank.de/")) and b.hides(title="Credit Card | Chase")
          and not b.hides("chrome.exe", "How to secure your Wi-Fi - PCMag", "https://www.pcmag.com/x") and not b.hides(title="Overleaf, Online LaTeX Editor") and not b.hides(url="https://www.bbc.co.uk/"), b.tests)
    b = privacy.Names(HOME / "many.txt"); b.add("outlook.live.com"); b.add("calendar.google.com")
    check("where many sites share a name, only the one he meant", b.hides(title="Mail - Ada - Outlook") and not b.hides(title="Lofi live radio - YouTube") and not b.hides(url="https://www.google.com/search?q=x"), b.tests)
    check("password managers are private from the start", n.hides("1Password.exe") and n.hides("KeePassXC.exe") and n.hides("chrome.exe", "x", "https://vault.bitwarden.com/#/vault") and not n.hides("chrome.exe", "Bitwarden review", "https://pcmag.com/x"))
    s.asked.clear(); s.answer_ = False
    try: ask("You can look at Chase again"); no = False
    except pc.Trouble: no = True
    check("to open one again it asks", no and s.asked and n.hides("Chase.exe"), s.asked)
    s.answer_ = True; ask("You can look at Chase again"); s.host.said = ""; p.serve(dict(do="privacy", act="show", name="Bitwarden"), None)
    check("and then it is open", not n.hides("Chase.exe") and not n.hides("Bitwarden.exe") and n.hides("1Password.exe"), n.path.read_text())
    quick = lambda t: (p.quick(reflex.plain(t), object()) or {}).get("act")
    check("what he can say", [quick(t) for t in ("Hey Terp, forget the last 10 minutes please", "forget everything I said in the last hour", "forget this conversation", "delete everything you know about me", "never look at Discord",
          "don't look at chase.com", "this window is private", "what do you have on me", "what leaves this PC", "what's private?")] == ["forget"] * 3 + ["wipe", "hide", "hide", "hide", "have", "where", "list"])
    check("and what means something else", not any(quick(t) for t in ("forget it", "forget the last one", "delete the last ten minutes", "make this video private", "don't look at the comments", "don't look at my screen", "what do you know about me",
          "delete all of it", "forget the last message")))
    import page
    was = page.modern, page.address; page.modern, page.address = lambda h: h == 5, lambda h: "https://secure.chase.com/web/auth"
    at = lambda t, h: (p.quick(reflex.plain(t), Fake(at=dict(window_id=h))) or {}).get("name")
    r = [at("Never look at Chase.", 5), at("Never look at Chase.", 6), at("don't look at my handwriting", 5)]; page.modern, page.address = was
    check("the site in front by its name, so its page does not go to the brain first", r == ["chase", None, None], r)
    import outside
    o = outside.Outside.__new__(outside.Outside); o.s = Fake(host=Fake(owner=lambda do: p))
    check("another program cannot use any of it", o.barred(dict(do="privacy", act="wipe")) and o.barred(dict(do="privacy", act="show", name="Chase")))
    check("it is there whatever [addons] says, unless he leaves it out himself", "privacy" in parts.addons(["privacy", "draw"], dict(parts.now(), addons=dict(use=["draw"]))))

    # the words for him say what the code does
    doc = next(f for f in (ROOT / "docs/PRIVACY.md", ROOT / "release/public/docs/PRIVACY.md") if f.exists()).read_text("utf-8")
    check("PRIVACY.md names everything in data/", all(f"`{name}" in doc for name, *_ in privacy.FILES), [name for name, *_ in privacy.FILES if f"`{name}" not in doc])
    check("and how long logs stay", f"{privacy.KEEP} days" in doc)
    def setup(text): (HOME / "setup.toml").write_text(text, "utf-8"); return parts.read(HOME / "setup.toml")
    local = '[brain]\nuse="local"\nmodel="m"\n[voice]\nuse="%s"'
    check("where things go, for each setup", (privacy.leaves(setup(local % "local")).startswith("Nothing"), "microphone" in privacy.leaves(setup(local % "chatgpt")), "Anthropic" in privacy.leaves(setup("")) and "OpenAI" in privacy.leaves(setup("")),
          "openrouter.ai" in privacy.leaves(setup('[brain]\nuse="api"\nmodel="m"\naddress="https://openrouter.ai/api/v1"\nkey="K"\n[voice]\nuse="local"'))) == (True,) * 4)
    t = privacy.leaves(setup(local % "local" + '\n[servers.github]\ncommand="npx"\nargs=["-y", "x"]'))
    check("a server he connected is named, also with everything local", "github" in t and not t.startswith("Nothing"), t)
    check("a model on another PC is not this PC", not parts.stays(setup(local % "local" + '\n[thinker]\nuse="local"\nmodel="m"\naddress="http://far:1234/v1"')) and parts.stays(setup(local % "none")))


# ---- windows ---------------------------------------------------------------
FORM = r"""
Add-Type -AssemblyName System.Windows.Forms
$f = New-Object Windows.Forms.Form; $f.Text = 'Practice Sign In'; $f.Width = 420; $f.Height = 220
$n = New-Object Windows.Forms.TextBox; $n.Left = 20; $n.Top = 20; $n.Width = 300; $n.Text = 'ada'; $n.AccessibleName = 'Name'
$p = New-Object Windows.Forms.TextBox; $p.Left = 20; $p.Top = 60; $p.Width = 300; $p.UseSystemPasswordChar = $true; $p.Text = 'tiger55'; $p.AccessibleName = 'Password'
$f.Controls.AddRange(@($n, $p)); [Windows.Forms.Application]::Run($f)
"""
PAGE = """<title>%s</title><h1>Hello there</h1><p>%s</p><input aria-label=Name value=ada><input id=p aria-label=Password type=password value=tiger55><button>One</button><button>Two</button><button>Three</button><button>Four</button>"""


class Site(BaseHTTPRequestHandler):
    def log_message(self, *_): pass
    def do_GET(self):
        out = (PAGE % (("Overview" if "bank2" in self.path else "Statement", "balance 9981") if "bank" in self.path else ("Practice page", "nothing special"))).encode()
        self.send_response(200); self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)


def windows():
    import privacy, lab_chrome, habits, system
    from desktop import Desktop
    from hands import Hands
    from pilot import TerpPilot, Private
    privacy.names = privacy.Names(HOME / "private.txt")
    web = ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=web.serve_forever, daemon=True).start(); at = f"localhost:{web.server_port}"
    (HOME / "form.ps1").write_text(FORM, "utf-8"); hands = Hands("privacy-test"); only = set()
    form = subprocess.Popen(["pwsh", "-NoProfile", "-STA", "-File", str(HOME / "form.ps1")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000); only.add(form.pid)
    pid, hwnd = lab_chrome.reuse(hands, f"http://{at}/page"); only.add(pid)
    d = Desktop(hands, HOME / "menus", only=only); find = lambda title: next((x for x in d.windows() if title in x["title"]), None)
    end = time.time() + 20
    while not find("Practice Sign In") and time.time() < end: time.sleep(.1)
    try:
        native_, page_ = d.at(find("Practice Sign In")).read(), d.at(find("Practice page")).read()
        box = next((e for e in native_.rows.values() if e.get("is_password")), None)
        check("a password in a normal window is not read", "ada" in native_.text and "tiger55" not in native_.text + native_.describe() + str(native_.rows), native_.text)
        check("nor one on a page", "ada" in page_.text and "tiger55" not in page_.text + page_.describe() and not next(r for r in page_.body if r["is_password"])["value"], page_.text)
        row = next(r for r in page_.body if r["is_password"]); page_.tap(*page_.point(row)); time.sleep(.3); page_.read()
        try: system.System.selected(Fake(old_box=lambda h: ""), page_); no = ""
        except Exception as e: no = str(e)
        check("marked text in a password box is not taken", "password box" in no, no)
        ask = TerpPilot(hands, None, None); ask.typed, ask.guest = ("", "tiger55"), None
        check("enter in a password box asks without saying the password", (lambda r: r and "tiger55" not in r)(ask.risk(dict(do="key", keys="enter"), page_)), ask.risk(dict(do="key", keys="enter"), page_))
        shot = lambda x: hands.call("get_window_state", pid=x["pid"], window_id=x["window_id"], include_accessibility_tree=False, max_image_dimension=600)
        check("before: both windows can be pictured", shot(find("Practice Sign In"))["image"] and shot(find("Practice page"))["image"])

        # an app and a site he names
        privacy.names.add("Practice Sign In"); f = find("Practice Sign In")
        def private(do):
            try: do(); return "it went through"
            except Private as e: return "" if "private" in str(e) else str(e)
        check("a private app is not read", private(d.at(f).read) == "", private(d.at(f).read))
        check("not pictured, not typed into", not shot(f)["ok"] and not shot(f)["image"] and not hands.call("type_text", pid=f["pid"], window_id=f["window_id"], text="x")["ok"])
        look = d.describe(d.at(find("Practice page")))
        check("and in the list of windows it has no title", "Practice Sign In" not in look and '"(private)"' in look, look)
        lab_chrome.reuse(hands, f"http://{at}/bank"); privacy.names.add("localhost")          # by address: nothing in the title says it
        end = time.time() + 5
        while not (x := find("Statement")) and time.time() < end: time.sleep(.1)
        w = d.at(x)
        check("a private site is not read, whatever its title", private(w.read) == "" and "9981" not in w.text and w.title == "(private)" and not w.body, (w.title, w.text))
        check("nor pictured", not shot(x)["ok"], shot(x)["text"])
        other = d.describe(d.at(find("Practice Sign In")))
        check("nor its name among the tabs of a window that is not in front", "Statement" not in other, other)
        w.tabs or w.glance(); lab_chrome.reuse(hands, f"http://{at}/bank2"); end = time.time() + 5
        while not (y := find("Overview")) and time.time() < end: time.sleep(.1)
        t = time.perf_counter(); private_ = privacy.names.shut(y["window_id"]); print(f"     {1000 * (time.perf_counter() - t):.1f} ms for a new title")
        check("another page of that site is private before anybody reads it", y["window_id"] == x["window_id"] and private_ and not shot(y)["ok"] and "Overview" not in d.describe(d.at(find("Practice Sign In"))), (y["window_id"], x["window_id"], private_))
        lab_chrome.reuse(hands, f"http://{at}/bank"); end = time.time() + 5
        while not find("Statement") and time.time() < end: time.sleep(.1)
        class Brain:                            # what a planner would get to see
            long, slow, told = 10 ** 9, False, []
            drop = kill = lambda self: False
            def ask(self, text, on_text=None, picture=None): self.told.append(text); on_text('{"do":"answer","say":"I cannot see it."}\n'); return {}
        d.front = x["window_id"]; r = TerpPilot(hands, Brain(), lambda *a: False).run("what does this say", d.current(), 3, d)
        check("the planner is told that it is private, and nothing else", r["status"] == "answer" and "it is private" in Brain.told[0] and not re.search("9981|Statement|Practice Sign In", Brain.told[0]), (r, Brain.told))
        eye = habits.Eye(x["window_id"])
        try: eye.read(); no = ""
        except Exception as e: no = str(e)
        check("nor watched", "private" in no and not eye.text and not eye.title, (no, eye.text))
        t = time.perf_counter(); [privacy.names.shut(x["window_id"]) for _ in range(200)]; ms = 5 * (time.perf_counter() - t)
        check("asking costs next to nothing", ms < .5, ms); print(f"     {ms:.3f} ms each time")
        privacy.names.write([]); check("off the list, it is read again", "9981" in d.at(find("Statement")).read().text)
    finally:
        d.watching = False; form.kill(); hands.close(); lab_chrome.stop()


# ---- nothing leaves ----------------------------------------------------------
class Model(BaseHTTPRequestHandler):
    """A model on this PC, as Ollama or LM Studio would be."""
    protocol_version, got = "HTTP/1.1", []
    def log_message(self, *_): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); last = str(body["messages"][-1]["content"]); self.got.append(last)
        say = '{"do":"look"}' if last.startswith("Warm up") else '{"do":"think"}' if "Goal:" in last and "meaning" in last else '{"do":"answer","say":"Four."}' if "Goal:" in last else "It depends on you."
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Connection", "close"); self.end_headers(); self.close_connection = True
        for choices, more in (([dict(index=0, delta=dict(content=say), finish_reason=None)], {}), ([dict(index=0, delta={}, finish_reason="stop")], {}), ([], dict(usage=dict(prompt_tokens=30000, completion_tokens=2, total_tokens=3)))):
            self.wfile.write(b"data: " + json.dumps(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=choices, **more)).encode() + b"\n\n")
        self.wfile.write(b"data: [DONE]\n\n")


class Guard:
    """Sees every connection this program opens, before it opens, and refuses the ones that leave the PC. The programs it started are asked every few milliseconds."""
    HERE = re.compile(r"(?i)^(?:127\.[\d.]+|::1|::ffff:127\.[\d.]+|0\.0\.0\.0|::|localhost|)$")

    def __init__(self):
        import psutil
        self.ps, self.out, self.looks, self.programs, self.started, self.off, self.since = psutil, [], 0, set(), [], False, time.time()
        sys.addaudithook(self.hook); threading.Thread(target=self.watch, daemon=True).start()

    def hook(self, event, args):
        if event == "subprocess.Popen":         # so a finding says who started it
            self.started.append(f"{str(args[1])[:90]} from {self.where()}")
        if event in ("socket.connect", "socket.sendto", "socket.getaddrinfo", "socket.gethostbyname"):
            to = args[0] if event in ("socket.getaddrinfo", "socket.gethostbyname") else args[1][0] if isinstance(args[1], tuple) else ""
            to = to.decode() if isinstance(to, bytes) else str(to or "")
            if not self.HERE.match(to) and to != socket_name:
                self.out.append(f"this program: {event} {to} from {self.where()}")
                raise OSError("nothing leaves this PC")

    @staticmethod
    def where():
        import traceback
        return " < ".join(f"{Path(f.filename).name}:{f.lineno}" for f in reversed(traceback.extract_stack()) if str(ROOT).lower() in f.filename.lower() and "privacy_test" not in f.filename)[:160]

    def watch(self):
        me, kids, again = self.ps.Process(), [], 0
        while not self.off:
            if time.time() > again:
                kids, again = [me, *me.children(recursive=True)], time.time() + .1
            for p in kids:
                try:
                    for c in p.net_connections("inet"):
                        if c.raddr and not self.HERE.match(c.raddr.ip):
                            self.out.append(f"{p.name()}: {c.raddr.ip}:{c.raddr.port} {c.status}")
                    self.programs.add(p.name())
                except self.ps.Error:
                    pass
            self.looks += 1
            time.sleep(.003)

    def left(self):
        return sorted(set(self.out))


socket_name = socket.gethostname()


def offline():
    model = ThreadingHTTPServer(("127.0.0.1", 0), Model); threading.Thread(target=model.serve_forever, daemon=True).start()
    (HOME / "setup.toml").write_text(f'[brain]\nuse="local"\nmodel="m"\naddress="http://127.0.0.1:{model.server_port}/v1"\n[voice]\nuse="local"\n[ears]\nuse="small"\ndevice="cpu"\n', "utf-8")
    guard = Guard()
    import app, parts, privacy
    data = HOME / "data"

    def ready(server):
        try:
            s = server.session; s.desktop.only = set()          # his own windows are nobody's business here
            check("every part is on this PC", parts.stays() and s.alone, parts.told())
            check("all add-ons came up", not s.host.failed and "privacy" in s.host.addons, s.host.failed)
            check("the ears are ready", bool(s.ears.model), s.ears.failed)
            r = s.errand("what is two plus two", 60); check("a question, planned here", r["say"] == "Four.", r)
            r = s.errand("what is the meaning of life", 60); check("a hard one, thought about here", r["say"].startswith("It depends"), r)
            r = s.errand("what leaves this PC", 20); check("it says so itself", r["say"].startswith("Nothing."), r)
            takes = {t: (s.host.quick(t, None) or {}).get("do") for t in ("forget the last ten minutes", "forget what I said in the last hour", "forget today", "forget this conversation", "delete everything you have on me", "never look at chase.com", "what do you have on me", "what's private")}
            check("no other add-on takes these for its own", set(takes.values()) == {"privacy"}, takes)
            tried = []; s.host.listen.fetch = lambda key: tried.append(key) or []; s.host.listen.panel = lambda w: []
            try: s.host.listen.captions(Fake(url="https://www.youtube.com/watch?v=abcdefghijk"))
            except Exception as e: why = str(e)
            check("a video's captions are only looked for on the page itself", not tried and "no captions" in why, (tried, why))
            s.errand("set a timer for ten minutes for the pasta", 20); s.notes.add("He has a dog")
            server.push(t="shell", do="open-panel", page="settings"); time.sleep(4)
            files = sorted({f.relative_to(data).parts[0] for f in data.rglob("*") if f.is_file()})
            known = lambda f: any(re.fullmatch(name.replace("*", ".*"), f) for name, *_ in privacy.FILES)
            check("everything it wrote is in the list that PRIVACY.md is checked against", files and all(map(known, files)), files); print("     wrote", files)
            check("the bar's own browser came up", any("electron" in p.lower() or "msedge" in p.lower() for p in guard.programs), guard.programs)
            check("NOTHING LEFT THIS PC", not guard.left(), guard.left() + guard.started); print(f"     {guard.looks} looks in {time.time() - guard.since:.0f} s at {sorted(guard.programs)}")
            r = s.errand("Forget the last ten minutes", 20); time.sleep(1)
            left = "".join(f.read_text("utf-8") for f in (data / "calls").glob("*"))
            check("forgotten for real, in the whole app", r["say"] == "Done, I forgot the last ten minutes." and "two plus two" not in left and "dog" not in str(s.notes.all()) and s.timers.list, (r, left))
            asked = []; s.host.approve = lambda what, item: asked.append((what, item)) or True
            r = s.errand("Delete everything you have on me", 20)
            check("deleted for real, after a yes", r["say"].startswith("Done, everything") and asked and not s.timers.list and not (data / "timers.json").exists(), (r, asked))
            # and the guard does notice, in this program and in one that it started
            n = len(guard.out)
            try: socket.create_connection((AWAY, 443), 1)
            except OSError: pass
            check("control: a connection from this program is caught", len(guard.out) > n)
            n = len(guard.out)
            subprocess.run([sys.executable, "-c", f"import socket\ntry: socket.create_connection(('{AWAY}', 443), 1.5)\nexcept OSError: pass"], creationflags=0x08000000)
            check("control: one from a program it started as well", len(guard.out) > n)
        except Exception:
            import traceback; traceback.print_exc(); check("no surprise", False)
        guard.off = True; server.closed.set()
    server = app.Server(port=47691, logs=data / "calls")
    app.os._exit = lambda code: None
    app.main(server, data, ("--test",), ready)


dict(rules=rules, windows=windows, offline=offline)[PART]()
print(f"{good}/{good + bad}", flush=True)
sys.stdout.flush(); __import__("ctypes").windll.kernel32.ExitProcess(bad > 0 or not good)
