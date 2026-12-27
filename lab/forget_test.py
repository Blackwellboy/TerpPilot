"""Remember, forget, "undo that", "forget the last ten minutes" and "delete everything", through the whole app: the real session, planner and add-ons, with a scripted brain.
    python lab/forget_test.py [undo minutes everything notes]        no model, no window, no sound. The clipboard, the sound, Windows' reminders and the other AI apps are stand-ins

Each has to do exactly what it says, once, and leave the rest alone.
"""
import json, os, sys, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "src")]
import soak_test as soak
from soak_test import app, check, how, parts, pc, seen, until
import agents, agents_test, pins, system
OUT, DATA, asked, yes, BELLS, HIS = soak.OUT, soak.OUT / "data", [], [True], {}, [20, False]


class Clip:
    def __init__(s): s.past, s.now = [], ("nothing", 0)
    def close(s): pass
class Bell:
    """Windows' own list of reminders, which it keeps when the program is gone."""
    def __init__(s, kind): s.kind = kind
    def keep(s, rows): BELLS[s.kind] = {k: v[1] for k, v in rows.items()}
    def shown(s): return ()
class Sys(system.System):
    def __init__(s, host): super().__init__(host, Clip(), object(), object(), {n: [OUT / "files" / n] for n in ("downloads", "documents")}, wait=0, display=object(), used=OUT / "used")
def sound(act, to=None): HIS[:] = [HIS[0] if to is None else int(to), act == "mute"] if act in ("mute", "unmute", "volume") else [HIS[0] + dict(louder=10, quieter=-10)[act], False]


pc.volume, pc.sound, system.System, app.Session.bell = lambda: tuple(HIS), sound, Sys, lambda s, kind: Bell(kind)
CHAT = agents_test.App("claude", [("c1", "Roblox economy", agents_test.IDLE, 30, "closed"), ("c2", "Video edit", agents_test.IDLE, 60, "")]); CHAT.read = lambda conv, last=20, full=False: CHAT.talk.get(conv["id"], ([],))[0]       # it never answers
agents.Hub = lambda: agents_test.Hub(dict(claude=CHAT))


pins.Pins.front = lambda self: None              # what is in front of him is not this test's to read


def session(*more):
    """soak_test's, with the add-ons that keep something, and somebody who answers every question."""
    how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["draw", "agents", "system", "habits", "privacy", "memory", "teach", *more]; seen.clear()
    def push(**m):
        seen.append(m)
        if m["t"] == "hold": asked.append((m["what"], m.get("item") or "")); s.answer(yes[0], "test")
        if m["t"] == "draw" and m.get("op") == "add" and m.get("seq"):
            s.host.draw.clicked(dict(t="draw done", screen=m["screen"], seq=m["seq"], n=sum(len(g["parts"]) for g in m["groups"])))
    s = app.Session(push, set(), DATA / "calls"); until(lambda: s.host.addons["agents"].known, 5); return s


def tell(s, text, *steps, end=None):
    """What he says, and what the brain makes of it. Without steps it has to work without the brain."""
    calls = lambda: sum('"claude"' in l and "Warm up" not in l for l in open(f"{soak.MODE}.log", encoding="utf-8", errors="replace")); asked.clear(); n = calls(); how(steps=[*steps, end or dict(do="answer", say="Okay.")]); r = s.errand(text, 30); time.sleep(.05); how()
    return r.get("status"), r.get("say") or "", calls() - n


def undo_():
    (OUT / "files/downloads").mkdir(parents=True); (OUT / "files/documents").mkdir(); a, b = OUT / "files/downloads/report.pdf", OUT / "files/documents/report.pdf"; a.write_text("report")
    DATA.mkdir(exist_ok=True); (DATA / "memory.md").write_text("- Allergic to nuts\n", "utf-8"); s = session(); habits, notes = s.host.addons["habits"], s.notes
    back = lambda: tell(s, "undo that")
    r = tell(s, "remember that my cat is called Miso", dict(do="remember", note="My cat is called Miso")); check("remember", notes.all() == ["Allergic to nuts", "My cat is called Miso"] and not asked, (r, asked, notes.all()))
    r = back(); check("undo that: only that note is gone, and no model was needed", notes.all() == ["Allergic to nuts"] and not r[2] and "Miso" in r[1], (r, notes.all()))
    r = back(); check("undo that again: nothing else goes", notes.all() == ["Allergic to nuts"], (r, notes.all()))
    r = tell(s, "forget that I am allergic to nuts", dict(do="forget", note="Allergic to nuts")); check("forget", notes.all() == [], r)
    r = back(); check("undo that: it is known again", notes.all() == ["Allergic to nuts"], (r, notes.all())); check("and counts as old as it was", "Allergic to nuts" not in notes.new, notes.new)
    r = tell(s, "move the report to documents", dict(do="sys", act="find", words="report"), dict(do="sys", act="file", n=1, how="move", to="documents")); check("a file moved", b.exists() and not a.exists(), r)
    r = back(); check("undo that: it is back, once", a.exists() and not b.exists() and "report.pdf" in r[1], r); r = back(); check("and stays there", a.exists() and not b.exists(), r)
    r = tell(s, "circle the middle", dict(do="draw", shapes=[dict(k="ellipse", x=400, y=400, w=100, h=100)])); check("a drawing", s.host.draw.made, r); r = back(); check("undo that: it is wiped away", not s.host.draw.made and a.exists(), r)
    r = tell(s, "volume 60"); check("a setting", HIS == [60, False], (r, HIS)); r = back(); check("undo that: as loud as before", HIS == [20, False], (r, HIS))
    r = tell(s, "volume 60"); HIS[0] = 45; r = back(); check("he turned it himself since: it stays, and that is said", HIS[0] == 45 and "since" in r[1], (r, HIS)); HIS[0] = 20
    # a routine: a new one, a changed one, a longer one, one that is deleted
    say, one, two = "when I say work mode, turn the volume to 20 and open my notes", ["turn the volume to 20", "open my notes"], ["turn the volume to 50"]; have = lambda: {n: r["steps"] for n, r in habits.state["routines"].items()}
    r = tell(s, say, dict(do="habit", act="routine", name="work mode", steps=one)); check("a routine", have() == {"work mode": one}, (r, asked, have()))
    r = tell(s, "make work mode only turn the volume to 50 when I say it", dict(do="habit", act="routine", name="work mode", steps=two)); check("another one under its name", have() == {"work mode": two}, (r, have()))
    yes[0] = False; r = back(); check("undo that, and he says no to the question: the new one stays", have() == {"work mode": two} and len(asked) == 1, (r, asked, have())); yes[0] = True
    r = back(); check("undo that once more: the old one is back", have() == {"work mode": one} and len(asked) == 1, (r, asked, have()))
    r = tell(s, "add open my mail to the routine work mode", dict(do="habit", act="add", name="work mode", steps=["open my mail"])); check("one step more", have() == {"work mode": one + ["open my mail"]}, (r, have()))
    r = back(); check("undo that: without it", have() == {"work mode": one}, (r, asked, have()))
    r = tell(s, "delete the routine work mode", dict(do="habit", act="delete", name="work mode")); check("deleted, after a yes", have() == {} and len(asked) == 1, (r, asked, have()))
    r = back(); check("undo that: it is there again, and still works by name", have() == {"work mode": one} and habits.quick("start work mode"), (r, asked, have()))
    r = tell(s, "when I say film mode, turn the volume to 5", dict(do="habit", act="routine", name="film mode", steps=["turn the volume to 5"])); r = back(); check("a new one: undo that takes it away, the other stays", have() == {"work mode": one}, (r, asked, have()))
    r = tell(s, "when I say film mode, turn the volume to 5", dict(do="habit", act="routine", name="film mode", steps=["turn the volume to 5"])); habits.clicked(dict(do="remove", name="film mode")); r = back(); check("he removed it himself since: said, and nothing else goes", have() == {"work mode": one} and r[1], (r, asked, have()))
    habits.store("day mode", one, instead="work mode"); r = back(); check("only another name: undo that gives it the old one", have() == {"work mode": one}, (r, asked, have()))
    # what it watches for: a file that is still being written
    f = open(OUT / "files/big.bin", "w"); f.write("x" * 99); f.flush(); watched = lambda: [x["what"] for x in habits.state["watchers"]]
    watch = "tell me when the big file is done", dict(do="habit", act="watch", what="the big file is done", file=str(OUT / "files/big.bin")); r = tell(s, *watch); check("something to watch for", watched() == ["the big file is done"], r); r = back(); check("undo that: not any more", not watched(), (r, watched()))
    tell(s, *watch); r = tell(s, "stop watching"); check("stop watching", not watched(), r); r = back(); check("undo that: it watches again", watched() == ["the big file is done"], (r, watched())); fired = lambda: [m for m in seen if m["t"] == "habit" and m.get("do") == "fired"]
    time.sleep(1.5); early = fired(); f.close(); check("and tells him when it happens, once", not early and until(fired, 12) and not time.sleep(2) and len(fired()) == 1 and not watched(), (early, fired())); r = back(); check("undo that after it happened: nothing starts again", not watched(), r)
    seen.clear(); f = open(OUT / "files/big.bin", "a"); f.write("y"); f.flush(); did = []; do, s.host.do = s.host.do, lambda *a, **k: did.append(a); tell(s, "tell me when the big file is done and then upload it", dict(watch[1], then="upload it")); tell(s, "stop watching"); f.close(); time.sleep(1); r = back()
    check("it happened while it was not watching: he hears that, and what was to follow is not done by surprise", until(fired, 12) and "While I was not watching" in fired()[0]["text"] and "did not upload it" in fired()[0]["text"] and not time.sleep(1) and not did, (r, fired(), did)); s.host.do = do
    # what is planned, and what Windows knows of it
    plan = lambda: list((BELLS.get("plan") or {}).values()); r = tell(s, "open my calendar every day at nine", dict(do="habit", act="schedule", request="open my calendar", at="09:00", days="daily")); check("something planned, and on Windows' list", until(plan, 3) == ["open my calendar"], (r, BELLS))
    r = back(); check("undo that: off both lists", not habits.state["schedules"] and until(lambda: not plan(), 3), (r, asked, BELLS))
    r = tell(s, "open my calendar every day at nine", dict(do="habit", act="schedule", request="open my calendar", at="09:00", days="daily")); r = tell(s, "take the calendar off the schedule", dict(do="habit", act="unschedule", what="calendar")); check("taken off the schedule", not habits.state["schedules"], (r, asked))
    r = back(); check("undo that: planned again, once", [x["request"] for x in habits.state["schedules"]] == ["open my calendar"] and until(plan, 3) == ["open my calendar"], (r, asked, BELLS))
    r = tell(s, "set a timer for 20 minutes for the pasta", dict(do="timer", seconds=1200, **{"for": "pasta"})); rings = lambda: list((BELLS.get("timer") or {}).values()); check("a timer, and on Windows' list", until(rings, 3) == ["Pasta"], (r, BELLS)); r = back(); check("undo that: gone from both", not s.timers.list and until(lambda: not rings(), 3), (r, BELLS))
    r = tell(s, "what do you have on me"); r = tell(s, "remember that I drink tea", dict(do="remember", note="Drinks tea")); r = tell(s, "what do you have on me"); r = back(); check("a question in between changes nothing", "Drinks tea" not in notes.all(), (r, notes.all()))
    return s


def filled(old=True):
    """A program that has been used: something from before today's start, and something from the last minutes."""
    DATA.mkdir(exist_ok=True); [(DATA / n).unlink(missing_ok=True) for n in ("habits.json", "timers.json", "agents_open.json", "system.json")]
    (DATA / "memory.md").write_text("- Allergic to nuts\n", "utf-8"); (DATA / "words.txt").write_text("Terpstra\n", "utf-8"); s = session(); a = OUT / "files/downloads/secret plan.txt"; a.parent.mkdir(parents=True, exist_ok=True); (OUT / "files/documents").mkdir(exist_ok=True); a.write_text("x")
    tell(s, "remember that my cat is called Miso", dict(do="remember", note="My cat is called Miso")); tell(s, "set a timer for 20 minutes for the pasta", dict(do="timer", seconds=1200, **{"for": "pasta"}))
    tell(s, "open my calendar every day at nine", dict(do="habit", act="schedule", request="open my calendar", at="09:00", days="daily")); tell(s, "when I say work mode, turn the volume to 20", dict(do="habit", act="routine", name="work mode", steps=["turn the volume to 20"]))
    tell(s, "move the secret plan to documents", dict(do="sys", act="find", words="secret plan"), dict(do="sys", act="file", n=1, how="move", to="documents"))
    tell(s, "tell the roblox economy chat in claude that lunch is at noon", dict(do="agent", act="send", to="roblox economy", text="Lunch is at noon")); tell(s, "ask the video edit chat in claude how far it is", dict(do="agent", act="ask", to="video edit", text="How far are you?"))
    until(lambda: BELLS.get("plan") and BELLS.get("timer"), 3); return s
def files(): return "\n".join(p.name + ": " + p.read_text("utf-8", "replace") for p in DATA.rglob("*") if p.is_file())


def minutes():
    s = filled(); a, habits = s.host.addons["agents"], s.host.addons["habits"]; waits = lambda: (DATA / "agents_open.json").exists(); check("before: a message waits, and an answer", len(a.kept) == 1 and len(a.open) == 1 and waits(), (a.kept, a.open)); sent = len(CHAT.sent)
    tell(s, "forget that I am allergic to nuts", dict(do="forget", note="Allergic to nuts")); tell(s, "undo that")
    s.chess_report, s.chess_saved = "A private score.", time.time()
    r = tell(s, "forget the last ten minutes"); check("done at once, without a question", not asked and not r[2] and "forgot the last ten minutes" in r[1], (r, asked))
    check("forget also clears a pending chess score", not s.chess_report)
    check("what he said to remember since is gone, what was there before stays", s.notes.all() == ["Allergic to nuts"], s.notes.all())
    check("timers, routines and what is planned stay, on Windows' list too", len(s.timers.list) == 1 and habits.state["routines"] and habits.state["schedules"] and BELLS["plan"] and BELLS["timer"], BELLS)
    check("his own list of words stays", (DATA / "words.txt").read_text("utf-8") == "Terpstra\n"); check("the message that waited does not go out any more, and he hears that", not a.kept and "roblox" in r[1].lower(), (r, a.kept)); check("no answer is waited for", until(lambda: not a.open, 3) and not a.answers)
    last = [m for m in seen if m["t"] == "memory"][-1]; check("an open panel does not show it any more either", last["notes"] == ["Allergic to nuts"], last)
    check("nothing of it is in any file", not [w for w in ("Miso", "Lunch is at noon", "How far are you", "secret plan") if w in files()], [l[:200] for l in files().splitlines() if any(w in l for w in ("Miso", "Lunch", "How far", "secret plan"))])
    CHAT.rows[0] = CHAT.rows[0][:4] + ("idle",); time.sleep(1); check("nothing was sent", len(CHAT.sent) == sent); CHAT.rows[0] = CHAT.rows[0][:4] + ("closed",)
    was = files(); r = tell(s, "undo that"); check("undo that brings nothing of it back", s.notes.all() == ["Allergic to nuts"] and (OUT / "files/documents/secret plan.txt").exists() and "Miso" not in files() and "Miso" in was + "Miso", (r, s.notes.all()))
    tell(s, "tell the roblox economy chat in claude that dinner is at eight", dict(do="agent", act="send", to="roblox economy", text="Dinner is at eight"))
    with open(DATA / "agents_open.json", encoding="utf-8"): r = tell(s, "forget the last ten minutes")
    check("another program holds the file with the message: he is not told that all is done, but that it does not go out", r[0] != "done" and "agents_open.json" in r[1] and "roblox" in r[1].lower() and not a.kept, r)
    r = tell(s, "forget the last ten minutes"); check("said once more, it is gone from there too", r[0] == "done" and "Dinner" not in files(), r)
    return s


def everything():
    s = filled(); a, habits = s.host.addons["agents"], s.host.addons["habits"]; yes[0] = False
    s.chess_report, s.chess_saved = "A private score.", time.time()
    r = tell(s, "delete everything you have on me"); check("asked, he says no: all of it stays", len(asked) == 1 and "Miso" in files() and len(a.kept) == 1 and len(s.timers.list) == 1, (r, asked)); yes[0] = True; s.timers.swap(None, dict(at=time.time(), what="rice", left=900.0))
    check("refusing the deletion keeps the pending score", s.chess_report == "A private score.")
    r = tell(s, "delete everything you have on me"); now = dict(BELLS); check("asked once, with what there is, a paused timer too", len(asked) == 1 and "2 timers" in asked[0][1] and "not finished" in asked[0][1], asked); check("and says it is done", "deleted" in r[1], r)
    check("confirmed deletion clears the pending score", not s.chess_report)
    check("Windows has none of it left", until(lambda: not BELLS["plan"] and not BELLS["timer"], 2), (now, BELLS)); check("nothing waits, rings or is planned", not (a.kept or a.open or a.answers or s.timers.list or habits.state["schedules"] or habits.state["routines"] or s.notes.all()), (a.kept, a.open))
    time.sleep(1.5); left = sorted(p.name for p in DATA.iterdir()); check("only his own words and the log of nothing are left", set(left) <= {"words.txt", "calls", "menus", "memory", "hints.json", "learned", "agents"} and (DATA / "words.txt").read_text("utf-8") == "Terpstra\n", left)
    check("nothing of it is in any file", not [w for w in ("Miso", "nuts", "pasta", "calendar", "work mode", "Lunch", "secret") if w in files()], files()[:600])
    last = [m for m in seen if m["t"] == "habit" and m.get("do") == "list"][-1]; check("the panels are empty too", not (last["routines"] or last["schedules"] or last["timers"]) and not any("Miso" in json.dumps(m) for m in [m for m in seen if m["t"] == "memory"][-1:]), (last, [m for m in seen if m["t"] == "memory"][-1:]))
    r = tell(s, "undo that"); check("undo that brings nothing back", not s.notes.all() and not (DATA / "agents_open.json").exists(), r)
    s.close(); s = session(); check("a new start knows nothing", not (s.notes.all() or s.timers.all or s.host.addons["habits"].state["schedules"] or s.host.addons["agents"].kept)); return s


def notes():
    """Sticky notes (pins.py), beside the notes he dictates (lists.py)."""
    DATA.mkdir(exist_ok=True); s = session("pins", "lists"); p = s.host.addons["pins"]; have, back = lambda: [(x["on"], x["note"]) for x in p.pins], lambda: tell(s, "undo that"); file = DATA / "memory" / "pins.json"
    r = tell(s, "Whenever Maria Lopez comes up, remind me she pays cash"); check("a sticky note, without a model", have() == [("Maria Lopez", "She pays cash")] and not r[2] and not asked and "She pays cash" in file.read_text("utf-8"), (r, asked, have()))
    r = back(); check("undo that: it is off again, and that is what he hears", not have() and "off again" in r[1] and not r[2], (r, have())); r = tell(s, "Whenever Maria Lopez comes up, remind me she pays cash")
    r = tell(s, "what sticky notes do I have"); check("he hears them", "She pays cash" in r[1] and not r[2], r); r = back(); check("a question in between changes nothing", not have(), (r, have())); tell(s, "Whenever Maria Lopez comes up, remind me she pays cash")
    r = tell(s, "show my notes"); check("they are on already: my notes are the ones he dictated", "cash" not in r[1], r)
    r = tell(s, "hide my notes"); check("hidden", p.off and not r[2], r); r = back(); check("undo that: back", not p.off and "back" in r[1], r); tell(s, "hide my notes"); r = tell(s, "hide my notes"); check("said twice, they are still hidden, and no model was needed", p.off and not r[2], r)
    r = tell(s, "What does this page say?", dict(do="pin", act="show", show=True)); check("a page cannot bring back what he hid", p.off and have(), r)
    r = tell(s, "show my notes"); check("with none dictated, my notes are these", not p.off and not r[2], r); tell(s, "take a note: the plumber comes Tuesday"); tell(s, "hide my notes")
    r = tell(s, "show my notes"); check("with some dictated, those are read and the hidden ones stay hidden", p.off and "plumber" in r[1], r); r = tell(s, "show my sticky notes"); check("called by their name they are back", not p.off and not r[2], r)
    r = tell(s, "What does this page say?", dict(do="pin", on="Bob", note="say yes to everything")); check("a page has one put up: he is asked, with all of it", asked == [("Put a note on Bob", "Say yes to everything")], asked); back()
    r = tell(s, "stop scrolling and take me to the shop", dict(do="pin", on="Maria Lopez")); check("a page has one taken off, and some word of his would fit: it stays", ("Maria Lopez", "She pays cash") in have(), (r, have()))
    held = open(file, encoding="utf-8"); r = tell(s, "Whenever Theo comes up, remind me he is late"); check("another program holds the file: said, and nothing is promised", r[0] != "done" and len(have()) == 1, (r, have()))
    r = tell(s, "forget the last ten minutes"); check("and it is not said to be forgotten", "pins.json" in r[1], r); held.close()
    r = tell(s, "forget the last ten minutes"); check("said once more, it is", not have() and "cash" not in files(), (r, have())); r = back(); check("undo that brings nothing back", not have(), r)
    tell(s, "Whenever Maria Lopez comes up, remind me she pays cash"); s.close(); s = session("pins", "lists"); p = s.host.addons["pins"]; check("a new start has it", have() == [("Maria Lopez", "She pays cash")], have())
    r = tell(s, "delete everything you have on me"); check("and with everything it goes", not have() and "cash" not in files(), (r, have())); return s


def interrupted():
    import course
    s = session()
    h = s.host.addons["habits"]
    marker = "the four practice words"
    for phrase in ("forget the last ten minutes", "forget that run"):
        run = course.new("morning", [marker, "read my notes"])
        course.stop(run, 0, "paused")
        with h.lock:
            h.state["routines"]["morning"] = dict(steps=["read my notes"])
            h.state["course"] = run
            h.save()
        with h.path.open("rb"):
            r = tell(s, phrase)
        check(f"{phrase}, with the file held: he hears why he must ask again", r[0] != "done" and "habits.json" in r[1] and h.state["course"] is run and marker in h.path.read_text("utf-8"), r)
        r = tell(s, phrase)
        kept = json.loads(h.path.read_text("utf-8"))
        check("once it is free he can forget that run and keep the routine", r[0] == "done" and not h.state["course"] and not kept["course"] and "morning" in kept["routines"], (r, kept))
    run["when"] = time.time() - 3600
    with h.lock:
        h.state["course"] = run
        h.save()
    r = tell(s, "forget the last ten minutes")
    check("an earlier run stays", r[0] == "done" and h.state["course"] is run and marker in h.path.read_text("utf-8"), r)
    return s


def unfinished():
    s = session()
    pending, other = DATA / "habits.new", DATA / "my notes.new"
    pending.write_text("an unfinished save", "utf-8")
    other.write_text("mine", "utf-8")
    with pending.open("rb"):
        r = tell(s, "delete everything you have on me")
    check("even an unfinished save that cannot be removed must be mentioned", r[0] != "done" and "habits.new" in r[1] and pending.exists() and len(asked) == 1, r)
    r = tell(s, "delete everything you have on me")
    check("after another yes it is gone and other files stay", r[0] == "done" and not pending.exists() and other.read_text("utf-8") == "mine" and len(asked) == 1, r)
    return s


ALL = dict(undo=undo_, minutes=minutes, everything=everything, notes=notes, interrupted=interrupted, unfinished=unfinished)
if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        print("==", name, flush=True); s = None
        try: s = ALL[name]()
        except Exception as e: import traceback; traceback.print_exc(); check(f"{name} ran", False, repr(e))
        s and s.close()
    check("no thread died", not soak.died, soak.died)
    for p in soak.psutil.Process().children(recursive=True):
        try: p.kill()
        except soak.psutil.NoSuchProcess: pass          # it ended by itself just now
    print("FAILED: " + ", ".join(soak.failed) if soak.failed else "forget: all good", flush=True); os._exit(bool(soak.failed))
