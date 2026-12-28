"""Forgetting, looked at from the disk (privacy.py): a made-up data folder with every kind of file that the program writes, and what is in it before and after.

    python lab/forgetdeep_test.py        no window, no model, no network. Files only in a folder of its own, and the clock stands still

It proves that after "forget the last hour", "today" and "this conversation" a word that was said in that time is in no log, note, list or memory any more, neither in a text nor in the
name of a file, and that every older line, and every file that has nothing to do with it, is there as it was; that "delete everything" leaves none of it and takes nothing that
PRIVACY.md says stays; that a no, or a time that nobody can read, changes not one byte; that old logs go on their day; and that a private name is known in every way of writing it.
"""
import json, os, random, re, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
from here import ROOT
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8")
OUT = Path(tempfile.mkdtemp(prefix="forgetdeep-")); os.environ["TERPPILOT_SETUP"] = str(OUT / "own" / "setup.toml")
import privacy, agentlog, lists, memory, meter, parts, pc, pins, reflex, sent, undo, weather, workers
random = random.Random(41)
parts.NOW = parts.read("none"); parts.NOW["voice"]["use"] = "none"
NOON = time.mktime((2025, 6, 18, 15, 0, 0, 0, 0, -1)); clock = [NOON]; real = time.localtime, time.strftime
time.time, time.localtime, time.strftime = lambda: clock[0], lambda at=None: real[0](clock[0] if at is None else at), lambda form, at=None: real[1](form, at or real[0](clock[0]))         # a Wednesday, three in the afternoon, for everything in here
privacy.Privacy.daily = lambda self: None          # tidying up has its own part below
pins.Pins.begin = lambda self: None                # no window is looked at
MINUTE, HOUR, DAY, OLD, NEW = 60, 3600, 86400, "okapi", "zebra"
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


def fails(do):
    """The words with which it says no, or "" when it did it. Anything else that is raised is a finding."""
    try:
        do()
        return ""
    except pc.Trouble as e:
        return str(e) or "no words"


def line(at, text, **more):
    return json.dumps(dict(at=round(at, 2), kind="heard", text=text, **more), ensure_ascii=False) + "\n"


def stamp(at, form="%Y-%m-%d %H:%M:%S"):
    return time.strftime(form, time.localtime(at))


def put(path, text, at=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    at and os.utime(path, (at, at))
    return path


def all_of(folder):
    """{name from here: what is in it}. One look at each file, because a look can be slow."""
    out = {}
    for at, _, names in os.walk(folder):
        for n in names:
            with open(os.path.join(at, n), "rb") as f:
                out[os.path.relpath(os.path.join(at, n), folder)] = f.read()
    return out


def other(a, b):
    """The names under which these two are not the same."""
    return sorted(n for n in a.keys() | b.keys() if a.get(n) != b.get(n))


def traces(folder, word=NEW):
    """Where the word still is: in a name, or in a file, however it was written."""
    ways = [w.encode(c) for w in {word, word.upper(), word.capitalize()} for c in ("utf-8", "utf-16-le")]
    return [n for n, raw in (folder if isinstance(folder, dict) else all_of(folder)).items() if word in n.casefold() or any(w in raw for w in ways)]


# ---- one file: what is cut out of it ------------------------------------------
ODD = ['he said "at": 99', "}{][", "tab\tand\nnew line", "\\ \\n \\u0041", "日本語 と 🦓", "עברית", "- 2025-06-18 14:59 not a date here", "x" * 5000, "", "\x00\x1f", '{"at": 1750000000}', "a\r\nb\rc"]
wrong = []
for n in range(40):
    since = NOON - random.choice((1, 59, 600, HOUR, DAY))
    rows = [(at, line(at, random.choice(ODD) + str(i))) for i, at in enumerate(random.choice((since - .01, since, since + .01, since - random.random() * DAY, since + random.random() * DAY, since - HOUR)) for _ in range(random.randrange(1, 25)))]
    f, want = put(OUT / "one.jsonl", "".join(x for _, x in rows)), [x for at, x in rows if round(at, 2) < since]
    gone = privacy.cut(f, lambda x: privacy.when(x) < since); left = f.read_text("utf-8").splitlines(True) if f.exists() else []
    if left != want or gone != len(rows) - len(want) or f.exists() != bool(want) or list(OUT.glob("*.cut")):
        wrong.append((since, rows, left))
check("40 made-up logs: exactly the lines from then on go, in the order they had, and no half file is left", not wrong, wrong[:1])
check("no file is nothing to cut", privacy.cut(OUT / "none.jsonl", lambda x: False) == 0)
f = put(OUT / "same.jsonl", line(NOON - DAY, "a"), 1000); privacy.cut(f, lambda x: True); check("a file without a line to cut is not written again", f.stat().st_mtime == 1000)
f = put(OUT / "tail.jsonl", line(NOON - DAY, OLD) + line(NOON, NEW).rstrip("\n")); privacy.cut(f, lambda x: privacy.when(x) < NOON - 9); check("a last line without its end goes too", f.read_text("utf-8") == line(NOON - DAY, OLD), f.read_text("utf-8"))
at = NOON - 100.25
check("the time of a line, in each of the three ways it is written", (privacy.when(line(at, "x")), privacy.when(json.dumps(dict(at=stamp(at), asked="x"))), privacy.when(f"- {stamp(NOON, '%Y-%m-%d %H:%M')} x")) == (at, int(at), NOON + 59))
check("a line that does not say when is an old one", [x for x in ("", "\n", "# a heading", "- a note", "5", "[1]", '"at"', "null", "{}", '{"at": null}', '{"at": "soon"}', '{"at": [1]}', '{"at": "2025-02-30 10:00:00"}', "- 2025-06-18") if privacy.when(x) != 0] == [])


# ---- a program that was used ---------------------------------------------------
def way(at, said):
    return dict(said=said, place="notepad", worked=1, failed=0, last=at, path=[dict(role="Button", name=said, on=True)], shows=[])


def hermes_refs(data, entries):
    chats = [dict(id=str(i), title=title, cwd=str(data), binding=f"local-{i}", updated=at)
             for i, (at, title) in enumerate(entries)]
    return put(data / "hermes_chats.json", json.dumps(dict(profile=str(data / "profile"), chats=chats), indent=2))


def used(name, began=NOON - 3 * HOUR, spoke=NOON - 20 * MINUTE, more=False):
    """Everything that is in data/: things from before, with OLD in them, and from the last half hour, with NEW. more: also what does not go by time. That says neither."""
    data = OUT / name / "data"; clock[0], old, new, yesterday = NOON, NOON - 2 * HOUR, NOON - 10 * MINUTE, NOON - 20 * HOUR
    for file, _, goes in privacy.FILES if more else ():         # first something in every place that is on the list, so that a new one is looked at too
        if file in ("calls", "memory", "lists", "agents.jsonl", "agents.old.jsonl", "feedback.md", "memory.md", "weather.json", "system.json", "timers.json", "usage.json"):
            continue
        file = file.replace("*", "4f")
        if file == "agents_open.json":          # a disabled agent can still have a queue on disk
            put(data / file, json.dumps(dict(kept=[dict(at=old, app="editor", name="note", id="earlier", answer=None, text="his message")], open=[]), indent=2))
        elif file == "hermes_chats.json":       # no recent chat here, even the formatting must survive
            hermes_refs(data, [(old, "Earlier")])
        elif file == "habits.new":              # an unfinished save from before the cutoff must also survive byte for byte
            put(data / file, f"his {file}", old)
        elif "." in file or file in ("learned", "port"): put(data / file, f"his {file}")
        else: [put(data / file / x, f"his {file}") for x in ("a.txt", "deep/er/Grüße 日本.json")]; (data / file / "empty").mkdir()
    put(data / "calls/2025-06-17_190000.jsonl", line(yesterday, OLD + " y1") + "\n" + "no line of ours\n" + line(yesterday + 9, OLD + " y2"), yesterday + 9)
    put(data / "calls/2025-06-18_typed.jsonl", line(old, OLD + " t1") + line(new, NEW), new); put(data / "calls/2025-06-18_144500.jsonl", line(new, NEW) + line(new + 1, NEW.upper(), who=dict(deep=[NEW])), new)
    put(data / "agents.jsonl", "".join(json.dumps(dict(at=stamp(x), who="Codex", asked=y), ensure_ascii=False) + "\n" for x, y in ((yesterday, OLD + " a0"), (old, OLD + " a1"), (new, NEW), (NOON - 2, NEW)))); put(data / "agents.old.jsonl", json.dumps(dict(at=stamp(yesterday), asked=OLD + " a2")) + "\n")
    put(data / "feedback.md", f"- {stamp(yesterday, '%Y-%m-%d %H:%M')} {OLD} f0\n- {stamp(old, '%Y-%m-%d %H:%M')} {OLD} f1\n- {stamp(new, '%Y-%m-%d %H:%M')} He said: \"{NEW}\"\n")
    put(data / "memory.md", f"# Mine\n\n* {OLD} m0\n"); put(data / "lists/Shopping list.txt", f"{OLD} l0\r\n{OLD} l1\r\n")
    put(data / "memory/learned.json", json.dumps(dict(ways={"1": way(old, OLD + " w1"), "2": way(new, NEW), "3": way(yesterday, OLD + " w0")}, meant=[dict(said=OLD + " c1", then="x", at=old), dict(said=NEW, then=NEW, at=new)])))
    put(data / "memory/pins.json", json.dumps(dict(off=True, pins=[dict(kind="words", on=o, note=o, at=x) for o, x in ((OLD + " p1", old), (NEW, new), (OLD + " p0", yesterday))]))); put(data / "weather.json", json.dumps(dict(town=dict(name=NEW, full=NEW, lat=1, lon=2), knows=True, at=new)))
    put(data / "system.json", json.dumps(dict(layouts={"work": []}, done=[dict(at=old, what=OLD + " s1"), dict(at=new, what=NEW)]))); put(data / "timers.json", json.dumps([dict(at=NOON + HOUR, what="Pasta")])); put(data / "usage.json", json.dumps({stamp(NOON, "%Y-%m-%d"): dict(call=5, by=dict(someone=[1, 2, 3, 4]))}))
    # beside the folder: the notes of his agents, and files of his that nobody may touch
    workers.WORK = OUT / name / "TerpPilot"; jobs = workers.WORK / ".jobs"; note = lambda n, at, text, home=data, ended=None: put(jobs / f"{n}.json", json.dumps(dict(home=str(home), ended=ended, ask=text, result=text)), at)
    note("new", new, NEW, ended=new); note("busy", new, NEW); note("again", new, OLD + " j1", ended=old); note("old", yesterday, OLD + " j0", ended=yesterday); note("other", new, "not this one's", home=OUT / "else", ended=new); put(jobs / "odd.json", "{half", new); put(workers.WORK / "report.txt", "made for him")
    # the session around it
    s = Fake(data=data, asked=[], yes=True, seen=[], file=None, thinker=Fake(close=lambda: s.seen.append("old thinker")), state="idle", active=None, speaking=False, pending=None, from_phone=lambda: False, terppilot=Fake(past=undo.Past(), goal="", window=None), outside=Fake(now=None, brain=Fake(close=lambda: s.seen.append("closed")), known={1: NEW}), warm_thinker=lambda: s.seen.append("renewed"), log=lambda kind, **f: s.seen.append((kind, f)),
             recent=[("user", NEW)], handed=[NEW], outcome=(1, NEW), last=NEW, raw=NEW, kept=NEW, piece=(NEW, 1.0), lastly=NEW, rest=NEW)
    mind = Fake(lock=threading.Lock(), real=Fake(close=lambda: s.seen.append("mind"))); approve = lambda what, item: s.asked.append((what, item)) or s.yes
    s.host = host = Fake(s=s, data=data, addons={}, minds=dict(fast=mind), push=lambda **m: None, log=s.log, approve=approve, terppilot=s.terppilot, desktop=Fake(has=lambda n: False), said="", asked="")
    privacy.names = privacy.Names(data / "private.txt"); s.notes, s.timers = pc.Notes(data / "memory.md"), pc.Timers(data / "timers.json", lambda *a: None, waits=True)
    lister = lists.Lists(host); add = lambda text: lister.save("shopping", lambda had, end: [*had, text + end])
    for x, text in ((old, OLD + " l2"), (new, NEW)):
        clock[0] = x; add(text); s.notes.add(text.replace("l2", "m1")); s.terppilot.past.add("note", text)
    lister.save("shopping", lambda had, end: [x.replace(OLD + " l1", NEW + " cake") for x in had]); lister.save("ideas", lambda had, end: [NEW + end]); clock[0] = NOON
    habits = Fake(recent=[(old, OLD), (new, NEW)], late=Fake(drop=lambda: None), lock=threading.RLock(), state=dict(course={}), names={}, live={}, wake=None, show=lambda: None,
                  running=set(), stop=lambda: s.seen.append("stop"), lesson=Fake(end=lambda: s.seen.append("lesson")), jot=lambda: s.seen.append("saved"), followed=lambda: s.seen.append("panel"))
    host.addons.update(lists=lister, pins=pins.Pins(host), memory=memory.Memory(host), weather=weather.Weather(host), habits=habits, inbox=Fake(forget=lambda: s.seen.append("inbox")))
    system = host.addons["system"] = Fake(kept=json.loads((data / "system.json").read_text("utf-8")), found=[NEW], every=[NEW], clip=Fake(past=[NEW]), pulse=Fake(forget=lambda since: s.seen.append(since))); system.save = lambda: pc.keep(data / "system.json", json.dumps(system.kept))
    meter.book.open(data)
    agentlog.BOOK.all, sent.BOOK.list, sent.BOOK.agents = {}, [], []
    for x, text in ((old, OLD), (new, NEW)):
        t = agentlog.BOOK.add("work/" + text, "", text, agentlog.Turn(text, at=x, windows=({}, {}))); t.over, t.answer = x + 1, text
        r = sent.Request(text); r.wall, r.over = x, x + 1; sent.BOOK.list.append(r)
    log = data / "calls/2025-06-18_open.jsonl"; put(log, line(old, OLD + " o1") + line(new, NEW) if spoke is None else line(spoke, NEW + " begins") + line(new, NEW)); s.file = open(log, "a", encoding="utf-8")
    s.cleared = []
    s.forget_chess = s.cleared.append
    s.p = privacy.Privacy(host); s.p.began, s.p.fresh = began, lambda s: s.seen.append("fresh"); s.jobs = jobs
    return s


def say(s, text):
    step = s.p.quick(reflex.plain(text), object())
    return s.p.serve(step, None) if step else None


def words_of(data):
    """Everything with OLD in it, each by its own number."""
    return sorted(set(re.findall(OLD + r" (\w\d)", " ".join(x.decode("utf-8") for x in (data if isinstance(data, dict) else all_of(data)).values()))))


MOVES = {"calls", "memory", "lists", "agents.jsonl", "agents.old.jsonl", "feedback.md", "memory.md", "weather.json", "system.json", "rows.log"}             # what goes by time. Everything else has to stay byte for byte
def still(data):
    return {n: x for n, x in (data if isinstance(data, dict) else all_of(data)).items() if n.replace("\\", "/").split("/")[0] not in MOVES}


EVER = ["a0", "a1", "a2", "c1", "f0", "f1", "j0", "j1", "l0", "l1", "l2", "m0", "m1", "o1", "p0", "p1", "s1", "t1", "w0", "w1", "y1", "y2"]
s = used("hour", spoke=None, more=True); before, had = still(s.data), traces(s.data); told = say(s, "Forget the last hour."); now = all_of(s.data.parent); here = {n[5:]: x for n, x in now.items() if n.startswith("data")}
check("before, the word was in twelve places or more", len(had) >= 12, had)
check("forgetting an hour clears pending game reports from that same hour", s.cleared == [NOON - HOUR], s.cleared)
check("forget the last hour: the word is in no file and in no name", traces(now) == [], traces(now))
check("everything older is there", words_of(now) == EVER, words_of(now))
check("what has nothing to do with it is as it was, byte for byte", before == still(here) and len(before) > 45, other(before, still(here)))
check("a log with nothing from that hour is not touched, not even its lines that are none", "no line of ours" in (s.data / "calls/2025-06-17_190000.jsonl").read_text("utf-8") and (s.data / "calls/2025-06-17_190000.jsonl").stat().st_mtime < NOON - 19 * HOUR)
check("a log with nothing else is gone", not (s.data / "calls/2025-06-18_144500.jsonl").exists() and (s.data / "calls/2025-06-18_typed.jsonl").exists())
check("his own heading and way of writing stay in the notes", (s.data / "memory.md").read_text("utf-8") == f"# Mine\n\n* {OLD} m0\n- {OLD} m1\n", (s.data / "memory.md").read_text("utf-8"))
check("what he changed on a list just now is what it was, and a list that is new is empty", (s.data / "lists/Shopping list.txt").read_bytes() == f"{OLD} l0\r\n{OLD} l1\r\n{OLD} l2\r\n".encode() and (s.data / "lists/Ideas list.txt").read_bytes() == b"", all_of(s.data / "lists"))
check("the notes of agents: his from that hour go, also of one still at work; an older answer, another TerpPilot's and what was made for him stay", {p.name for p in s.jobs.iterdir()} == {"again.json", "old.json", "other.json", "odd.json"} and (workers.WORK / "report.txt").exists(), list(s.jobs.iterdir()))
check("nor is it in memory: the call", not any(NEW in str(x) for x in (s.recent, s.handed, s.outcome, s.last, s.raw, s.kept, s.piece, s.lastly, s.rest, s.outside.known, s.terppilot.past.done)) and s.outside.brain is None and "closed" in s.seen, vars(s))
check("nor on the pages about agents and requests, where the older ones stay", list(agentlog.BOOK.all) == ["work/" + OLD] and [r.goal for r in sent.BOOK.list] == [OLD], (agentlog.BOOK.all, sent.BOOK.list))
system = s.host.addons["system"]; check("nor in what the add-ons know", not (system.found or system.every or system.clip.past) and s.host.addons["habits"].recent == [(NOON - 2 * HOUR, OLD)] and "inbox" in s.seen and NOON - HOUR in s.seen and len(s.terppilot.past.done) >= 1)
check("it did not ask, and says what it did", not s.asked and told.startswith("Done, I forgot the last hour."), (told, s.asked))
s.file.write(line(NOON, "after")); s.file.flush(); check("the log that is open goes on behind what is left", [json.loads(x)["text"] for x in (s.data / "calls/2025-06-18_open.jsonl").read_text("utf-8").splitlines()] == [OLD + " o1", "after"])
was = all_of(s.data.parent); s.file.close(); s.file = None; clock[0] += HOUR + 1; say(s, "forget the last ten minutes"); now = all_of(s.data.parent); check("said when nothing has happened since: nothing changes", was == now, other(was, now))
check("the next question cannot use a forgotten model conversation", s.thinker is None and s.searcher is None and s.history_revision is not None)
s.p.fresh = None; privacy.Privacy.fresh(s.p, s); check("the models that heard it are closed", s.host.minds["fast"].real is None and "mind" in s.seen and "renewed" in s.seen, s.seen)

s = used("today")
midnight = NOON - 15 * HOUR
refs = hermes_refs(s.data, [(midnight - 1, OLD), (midnight, NEW), (midnight + 1, NEW)])
earlier = json.loads(refs.read_bytes())["chats"][0]
told = say(s, "forget today"); now = all_of(s.data)
check("with Agents off only the Hermes reference from before midnight remains",
      json.loads(refs.read_bytes()) == dict(profile=str(s.data / "profile"), chats=[earlier]))
check("forget today: both the word and what was before noon are gone, and yesterday is whole", traces(now) == [] and words_of(now) == ["a0", "a2", "f0", "l0", "l1", "m0", "p0", "w0", "y1", "y2"], (traces(now), words_of(now)))
check("what it remembered before its last start has no date: that stays, and he is told", "no date" in told and OLD + " m0" in (s.data / "memory.md").read_text("utf-8"), told); s.file.close()
put(s.data / "calls/m.jsonl", "".join(line(NOON - 15 * HOUR + x, y) for x, y in ((-1, "before"), (0, "midnight"), (1, "after")))); s.file = None; say(s, "forget today")
now = all_of(s.data / "calls"); check("today begins at midnight, to the second", now.get("m.jsonl", b"").decode("utf-8").replace("\r\n", "\n") == line(NOON - 15 * HOUR - 1, "before"), now)

s = used("call"); told = say(s, "Forget this conversation"); now = all_of(s.data.parent)
check("forget this conversation: since its first line, in every file, and nothing before it", traces(now) == [] and words_of(now) == [x for x in EVER if x != "o1"] and s.file.name.endswith("open.jsonl"), (traces(now), words_of(now)))
check("and that is what he hears", "forgot this call" in told and "no date" not in told, told); s.file.close(); s.file = None; was = all_of(s.data.parent)
check("without a call it says so and leaves everything", "no call" in fails(lambda: say(s, "forget this conversation")) and was == all_of(s.data.parent))

# ---- a no, and what nobody can read ------------------------------------------------
s.yes = False; model = lambda span: dict(do="privacy", act="forget", **{"for": span})
from_pc = s.from_phone; s.from_phone = lambda: "practice phone"
check("from a phone, even ten minutes need his yes on the PC", fails(lambda: say(s, "forget the last ten minutes")) and len(s.asked) == 1 and was == all_of(s.data.parent), s.asked)
s.from_phone = from_pc; s.asked.clear()
check("a model that wants to forget has to ask, and a no changes nothing", all(fails(lambda: s.p.serve(model(x), None)) for x in ("10 minutes", "today", "the last 2 hours", "past 3 days")) and len(s.asked) == 4 and was == all_of(s.data.parent), s.asked)
s.asked.clear(); check("his own words ask when it is more than a day", fails(lambda: say(s, "forget the last 2 days")) and fails(lambda: say(s, "forget the last week")) and len(s.asked) == 2 and was == all_of(s.data.parent), s.asked)
s.asked.clear(); s.yes = True; odd = ["", "0 minutes", "0 days", "-5 minutes", "everything", "a while", "minutes ago", "ten", "nine thousand days", "\n", "99999999999 days", "1e9 hours", "None", "today or so", "call me"]
check("a time that nobody can read is no time: it says so, without a question", [x for x in odd if "how far back" not in fails(lambda: s.p.serve(model(x), None))] == [] and not s.asked and was == all_of(s.data.parent), s.asked)
check("nor does a step without one", "how far back" in fails(lambda: s.p.serve(dict(do="privacy", act="forget"), None)) and "not something" in fails(lambda: s.p.serve(dict(do="privacy", act="burn"), None)) and was == all_of(s.data.parent))
s.yes = False; check("delete everything, and a no: not one byte", "nothing was deleted" in fails(lambda: say(s, "delete everything you have on me")) and was == all_of(s.data.parent) and len(s.asked) == 1, s.asked)

# ---- everything ------------------------------------------------------------------------
s = used("all", spoke=None, more=True); ring = dict(at=NOON - 5, what="Rings", rang=NOON); s.timers.ringing = [ring]; s.timers.save(); privacy.names.add("Chase"); before = all_of(s.data); OWN, goes, stays = {"weather.json"}, *[{n.replace("*", "4f") for n, _, g in privacy.FILES if g is want} for want in (True, False)]; top = lambda n: n.replace("\\", "/").split("/")[0]
check("before, there is something of everything on the list", {top(n) for n in before} == goes | stays | OWN, (goes | stays) ^ {top(n) for n in before})
doc = Path(ROOT).parent / "docs/PRIVACY.md"; rows = {n: r.rstrip("| ").rsplit("|", 1)[1].split()[0].strip(",:") for r in doc.read_text("utf-8").splitlines() if r.startswith("| `") for n in re.findall(r"`([^`]+?)/?`", r.split("|")[1])}
check("what PRIVACY.md says of each file is what the list does", [n for n, _, g in privacy.FILES if rows.get(n) != ("deletes" if g else "stays")] == [], {n: rows.get(n) for n, *_ in privacy.FILES})
source = {n for f in Path(ROOT).glob("*.py") for n in re.findall(r"""(?<!\w)(?:host\.data|self\.data|s\.data|\bdata)\)? / "([^"]+)\"""", f.read_text("utf-8"))}
check("every file of data/ that the source names is on the list", len(source) > 35 and source - OWN <= {n for n, *_ in privacy.FILES}, source - {n for n, *_ in privacy.FILES})
hold = open(s.data / "addons-data/deep/er/Grüße 日本.json", "rb"); told = fails(lambda: say(s, "Delete everything you have on me")); hold.close(); now = all_of(s.data); after = {top(n) for n in now}
check("deleting everything stops what was running and ends an open lesson", "stop" in s.seen and "lesson" in s.seen and not s.host.addons["habits"].state["course"])
check("another program holds one file, deep in a folder: he hears which, and the rest is gone", "addons-data" in told and after - {"calls"} == stays | {"addons-data"} and [n for n in now if top(n) == "addons-data"] == [str(Path("addons-data/deep/er/Grüße 日本.json"))], (told, after))
told = say(s, "Delete everything you have on me"); after = all_of(s.data)
check("said once more: nothing is left but what stays, and the empty log of this call", {n: x for n, x in after.items() if top(n) != "calls"} == {n: x for n, x in before.items() if top(n) in stays} and [x for n, x in after.items() if top(n) == "calls"] == [b""], after.keys())
check("no word of his, old or new, in a file or a name", not traces(after) and not traces(after, OLD), traces(after, OLD))
check("neither in the notes of his agents, and another TerpPilot's stay", {p.name for p in s.jobs.iterdir()} == {"other.json", "odd.json"} and (workers.WORK / "report.txt").exists(), list(s.jobs.iterdir()))
check("nothing is on in memory either", not (s.timers.list or s.timers.ringing or s.notes.all() or s.host.addons["memory"].ways or s.host.addons["memory"].meant or s.host.addons["pins"].pins or agentlog.BOOK.all or sent.BOOK.list or meter.book.days or s.terppilot.past.done), vars(s.host.addons["memory"]))
s.file.close(); s.file = None; s.host.addons["memory"].save(); s.host.addons["memory"].writing.join(5); s.timers.save(); s.host.addons["system"].save(); meter.book.turn("x"); meter.book.save(); s.notes.add("fresh")
now = all_of(s.data)
check("what is written after that brings nothing back", not traces(now) and not traces(now, OLD) and not traces(now, "someone") and not traces(now, "pasta") and traces(now, "fresh") == ["memory.md"], now.keys())
s.asked.clear(); say(s, "delete everything you have on me"); check("on an empty folder it is no trouble", {top(n) for n in all_of(s.data)} == stays and len(s.asked) == 1)
check("and what was private is private still", privacy.names.hides("Chase.exe") == privacy.Names(s.data / "private.txt").hides("Chase.exe") == "Chase")

# ---- old logs go by themselves -----------------------------------------------------------
data = OUT / "tidy"; age = lambda days, more=0: NOON - days * DAY + more
def logs():
    for n, at in (("a", age(31)), ("b", age(30, -1)), ("c", age(30, 1)), ("d", age(0))): put(data / f"calls/{n}.jsonl", line(at, n), at); put(data / f"menus/{n}.json", "[]", at)
    put(data / "agents.jsonl", "".join(json.dumps(dict(at=stamp(x), asked="x")) + "\n" for x in (age(31), age(30, -1), age(30, 1), age(0)))); put(data / "feedback.md", "- 2020-01-01 10:00 old\n", age(900)); put(data / "calls/his.txt", "his", age(900))
logs(); n = privacy.tidy(data, 30); left = sorted(all_of(data))
check("after 30 days, to the second: logs, menus and lines of programs. Complaints and what is no log stay", n == 6 and left == sorted(map(str, map(Path, ("calls/c.jsonl", "calls/d.jsonl", "menus/c.json", "menus/d.json", "agents.jsonl", "feedback.md", "calls/his.txt")))) and len((data / "agents.jsonl").read_text("utf-8").splitlines()) == 2, (n, left))
logs(); was = all_of(data); check("0 keeps them all", privacy.tidy(data, 0) == 0 and was == all_of(data)); check("and with none there it is nothing", privacy.tidy(OUT / "nobody", 30) == 0)
days = lambda text: (put(OUT / "keep/settings.json", text), privacy.Privacy.days(Fake(host=Fake(data=OUT / "keep"))))[1]
check("how long: his number, 30 if he said none, and forever if that cannot be read", [days(x) for x in ('{"keep": 7}', '{"keep": 0.5}', "{}", '{"keep": 0}', '{"keep": -3}', '{"keep": "7"}', '{"keep": true}', '{"keep": null}', '{"keep": NaN}', "[]", "7", "", '{"keep": 7', b"\xff\xfe\x00")] == [7, .5, 30] + [0] * 11)

# ---- how far back --------------------------------------------------------------------------
far, wrong = privacy.Privacy.seconds, []
for n in [*range(1, 61), 75, 90]:
    word = next((w for w in ([k for k, v in reflex.NUMBERS.items() if v == n] or [None])), None)
    for unit, long in (("second", 1), ("minute", MINUTE), ("hour", HOUR), ("day", DAY), ("week", 7 * DAY), ("month", 30 * DAY)):
        want = n * long if long >= DAY or n * long <= DAY else None
        wrong += [(n, unit, far(x)) for x in (f"{n} {unit}s", f" {n} {unit.upper()}S ", *([f"{word} {unit}s"] if word else [])) if far(x) != want]
check("every number with every unit is that long, in digits, in words and in capitals", not wrong and len(reflex.NUMBERS) > 15, wrong[:5])
check("and as one says it", {x: far(x) for x in SAID} == SAID if (SAID := {"hour": HOUR, "an hour": HOUR, "minute": 60, "half hour": 1800, "half an hour": 1800, "an hour and a half": 5400, "1.5 hours": 5400, "two and a half hours": 9000, "day": DAY, "week": 7 * DAY, "few minutes": 180}) else 0, {x: far(x) for x in SAID})
quick = lambda text: s.p.quick(reflex.plain(text), object())
spans = {f"{a} {b}{c}": (c or b).split()[-1] for a in ("Forget", "forget everything from", "forget what I said in", "hey Terp, forget all that you heard during") for b in ("the last ", "the past ") for c in ("five minutes", "2 hours", "half hour")}
check("each way to say it is his own word for it, with the time he said", all(isinstance(x := quick(t), privacy.Sure) and x["act"] == "forget" and t.endswith(x["for"]) for t in spans), [t for t in spans if not quick(t)])
check("and none of these forgets anything", [t for t in ("forget the last 0 minutes", "forget the last time", "forget the last supper", "forget today's meeting", "forget the last ten emails", "do not forget the last ten minutes of the film", "I forgot the last ten minutes", "forget this", "forget the past", "forget this conversation with Sam", "delete everything", "erase all files", "delete everything you wrote") if (x := quick(t)) and x["act"] in ("forget", "wipe")] == [])

# ---- names, written as people write them -------------------------------------------------------
count = [0]
def listed(text):
    count[0] += 1
    return privacy.Names(put(OUT / f"names/{count[0]}.txt", text))
WAYS = ["Chase", "  chase\t", "CHASE", "chase.exe", "Chase.EXE", "chase.com", "WWW.Chase.Com", "http://chase.com", "HTTPS://www.chase.com/", "\u200bChase", "\u201cChase\u201d", "- Chase"]
HIT = [dict(app="Chase.exe"), dict(app="CHASE"), dict(title="Chase Online - Google Chrome"), dict(title="Sign in | CHASE"), dict(title="C\u200bhase".replace("\u200b", "")), dict(url="https://secure.chase.com/a"), dict(url="HTTPS://CHASE.COM:8443/x"), dict(url="https://ada" + "@chase.com/")]
MISS = [dict(app="notepad.exe", title="purchased.txt"), dict(url="https://example.com/chase"), dict(url="https://example.com/?u=chase.com"), dict(url="https://notchase.com/"), dict(), dict(app=None, title=None, url=None), dict(title="Steeplechaser - Google Chrome", url="https://example.org/")]
wrong = [(w, x) for w in WAYS for n in [listed(w + "\n")] for x in HIT + MISS if bool(n.hides(**x)) != (x in HIT)]
check("a name in twelve ways of writing is the same one: its app, its site and its title, and nothing that only looks like it", not wrong, wrong[:4])
check("other alphabets, accents and signs", [(a, b) for a, b in (("微信", "微信.exe"), ("Сбербанк", "СБЕРБАНК.exe"), ("Müller Bank", "MÜLLER-BANK.exe"), ("STRASSE", "straße.exe"), ("घर", "घर.exe"), ("Notepad++", "notepad++.exe"), ("Lowe's", "Lowe’s.exe"), ("🔥 Diary", "diary.exe"), ("whats app", "WhatsApp.exe"), ("WhatsApp", "Whats App.exe"), ("بنك", "بنك.exe")) if listed(a).hides(b) != a] == [])
check("a name whose site is called something else covers that site, and not its neighbours", all(listed(a).hides(url=b) == a and not listed(a).hides(url="https://www.google.com/search?q=" + a) for a, b in (("gmail", "https://mail.google.com/mail/u/0"), ("Google Docs", "https://docs.google.com/document/d/1"), ("Hacker News", "https://news.ycombinator.com/item?id=1"), ("twitter", "https://x.com/home"))))
check("a sign alone, a point or nothing hides nothing by accident", not any(listed(x).hides("notepad.exe", "Notes - Notepad", "https://example.com/") for x in ("🔥", "...", ".exe", "", "\n\n", "   ", "# notepad", "#", "not ", "not notepad")))
text = "\r\n# Mine\r\n\r\n  Café \r\nnot Bitwarden\r\nChase\r\n"; codes = {c: listed(b + text.encode(c)) for c, b in (("utf-8", b""), ("utf-8-sig", b""), ("utf-16-le", b"\xff\xfe"), ("utf-16-be", b"\xfe\xff"), ("cp1252", b""))}
check("saved by any editor it is the same list", {c: (n.all(), n.free) for c, n in codes.items()} == {c: (["Café", "Chase"], {"bitwarden"}) for c in codes} and all(n.hides("Café.exe") and not n.hides("Bitwarden.exe") and n.hides("1Password.exe") for n in codes.values()), {c: n.list for c, n in codes.items()})
check("'not' opens only the one it names, however it is written", all((lambda n: not n.hides("Bitwarden.exe") and not n.hides(url="https://vault.bitwarden.com/") and n.hides("KeePassXC.exe") and n.hides(url="https://my.1password.com/"))(listed(x)) for x in ("not Bitwarden", "NOT  bitwarden", "Not BITWARDEN.exe", "  not bitwarden  ")))
n = privacy.Names(OUT / "names/new.txt"); [n.add(x) for x in ("Chase", "CHASE.EXE", "https://chase.com", "  Signal \n Desktop ")]
check("put on the list twice it stands there once, and a line break in a name makes no second line", n.path.read_text("utf-8").splitlines() == ["Chase", "Signal Desktop"], n.path.read_text("utf-8"))
check("and words that are no name are refused", all("which app" in fails(lambda: n.add(x)) for x in ("it", "This", " everything ", "", "🔥", "...", None)) and len(n.lines()) == 2, n.lines())
n.drop(" CHASE"); check("off the list in another way of writing: only that one", n.lines() == ["Signal Desktop"] and not n.hides("Chase.exe") and "not on the private list" in fails(lambda: n.drop("Chase")), n.lines())
check("no thread is left that still writes", not [t for t in threading.enumerate() if t is not threading.main_thread() and not t.daemon])

print(f"{good} good, {bad} bad", flush=True)
os.chdir(tempfile.gettempdir()); import shutil; shutil.rmtree(OUT, ignore_errors=True)
sys.exit(bool(bad))
