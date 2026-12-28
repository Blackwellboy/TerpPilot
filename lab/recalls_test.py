"""What he can ask about what it knows, by topic, and what he can have forgotten: which notes are meant, what the card shows, what goes and what stays. No window, no model.

    python lab/recalls_test.py
"""
from here import LAB, ROOT, SCRATCH
import shutil, subprocess, sys, time, timeit
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import host as hosts, memory, pc, pilot, undo
HOME = Path(SCRATCH + "/recalls-test"); shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:600]}", flush=True)


def refused(f):
    try: f()
    except pc.Trouble as e: return str(e)


class Room:
    """The real host with only the memory in it, and a stand-in for the rest of the app."""
    def __init__(self, name, *notes, yes=True):
        self.asked, self.known, self.pushed, self.yes, self.meanwhile = [], [], [], yes, None
        l = pilot.TerpPilot(None, None, lambda *a: False); s = Fake(push=lambda **k: self.pushed.append(k), log=lambda *a, **k: None, approve=self.approve, hands=None, desktop=Fake(current=lambda: None), data=HOME / name, terppilot=l, hush=False, voice=Fake(know=self.known.append))
        self.l, self.host = l, hosts.Host(s); self.m = self.host.addons["memory"] = l.memory = memory.Memory(self.host); l.host = self.host
        if notes: self.m.notes.save(list(notes))
    def approve(self, what, item="", who="", many=()):
        self.asked.append((what, item, list(many))); self.meanwhile and self.meanwhile(); return self.yes
    def quick(self, text): self.l.goal = self.l.spoken = self.l.order = text; return self.host.quick(text, None)
    def says(self, text):
        """What is done and said for these words, if no model is needed."""
        step = self.quick(text); self.l.past.begin(); return step and self.m.serve(step)
    def back(self): return undo.take(self.l, {})
    def learn(self, *meant, ways=0):
        self.m.meant = [dict(said=a, then=b, at=1) for a, b in meant]
        self.m.ways = {f"x.com\topen thing{i}": dict(said=f"open thing{i}", place="x.com", path=[dict(role="Button", name="B", on=False)], shows=[], worked=1, failed=0, last=float(i)) for i in range(ways)}
        self.m.save(); self.m.close()


HOME_NOTES = ["My dog is called Rex", "My dog is afraid of thunder", "Rex is allergic to chicken", "My sister hates dogs", "I like hot dogs", "My sister's name is Ada", "My editor's name is Priya", "My editor is on holiday in May", "My wife's birthday is on 3 May",
              "I live in Berlin", "I work at Harbor", "I own a boat", "My usual coffee order is an oat flat white", "I like jazz", "My mouse doesn't work well on glass"]


def asking():
    places = ["I live in Berlin", "We currently live near Potsdam"]
    keep = ["I live for jazz", "I live as a musician", "I live from my savings", "I work for Harbor"]
    s = Room("residence", *places, *keep, yes=False)
    check("where I live excludes phrases about interests and income", (s.quick("Do you remember where I live?") or {}).get("notes") == places)
    check("where I work still recognizes an employer", (s.quick("Do you remember where I work?") or {}).get("notes") == [keep[-1]])
    forget = "Forget everything about where I live"
    s.says(forget)
    check("only residences are offered and no keeps all notes", s.asked and s.asked[-1][2] == places and s.m.notes.all() == places + keep, s.asked)
    s.yes = True
    s.says(forget)
    check("yes forgets only the residences", s.m.notes.all() == keep, s.m.notes.all())
    s.back()
    check("undo restores the residences", sorted(s.m.notes.all()) == sorted(places + keep))
    r = Room("asking", *HOME_NOTES); DOG = HOME_NOTES[:3]
    for said, want in (("What do you know about my dog?", DOG), ("what do you remember about my dogs", DOG), ("Hey Terp, tell me what you know about my dog please", DOG), ("What have I told you about my dog?", DOG), ("read me the notes about my dog", DOG),
                       ("what did I tell you about work", ["I work at Harbor"]), ("What do you know about my work?", ["I work at Harbor"]), ("Do you remember my editor's name?", ["My editor's name is Priya"]), ("what is my editor's name", ["My editor's name is Priya"]), ("do you know what my dog is called", DOG[:1]),
                       ("Do you remember where I live?", ["I live in Berlin"]), ("what do you know about my boat", ["I own a boat"]), ("Do you remember my usual coffee order?", ["My usual coffee order is an oat flat white"]), ("did I ever tell you my wife's birthday", ["My wife's birthday is on 3 May"]),
                       ("what did I tell you about jazz", ["I like jazz"]), ("Which notes do you have about my sister?", ["My sister hates dogs", "My sister's name is Ada"])):
        s = r.quick(said) or {}; check(f"from his notes: {said}", s.get("do") == "recall" and s.get("notes") == want, s)
    for said in ("What do you know about whales?", "What do you know about dogs?", "what do you know about jazz", "What do you know about Berlin?", "Tell me what you know about work", "What do you know about Priya's email?", "What do you remember about the French Revolution?", "do you know my birthday", "What do you know about my cat?",
                 "Do you remember my cat's name?", "do you remember my sister's birthday", "Do you remember the video", "Do you remember what I was working on yesterday?", "What do you have on my calendar?", "what do you know about that dog", "what did I tell you about this", "what do you know about my last message", "Who is Ada?", "What did I learn yesterday?",
                 "What have you learned about whales?", "What does this page know about me?", "what do you know about my dog, and open YouTube"):
        s = r.quick(said); check(f"left to the brain: {said}", s is None, s)
    said = r.says("What do you know about my dog?"); check("said back to him, as his", said == "Your dog is called Rex. Your dog is afraid of thunder. Rex is allergic to chicken.", said); check("asking changes nothing, and no card comes up", r.m.notes.all() == HOME_NOTES and not r.asked)
    check("it may go on, so it waits for a longer pause", not r.host.shaped("What do you know about my dog?") and not r.host.shaped("Forget everything about my dog"))
    r = Room("nothing"); check("with no note there is nothing to say", r.quick("What do you know about my dog?") is None and r.quick("Forget everything about my dog") is None)
    r = Room("two names", "My dog is called Rex", "My dog's name is Max, short for Maximilian"); check("two names for one dog: the brain sorts it out", r.quick("do you remember my dog's name") is None)
    r = Room("plural", "My allergies are peanuts and soy", "My allergy to milk is mild", "My hobbies are reading and fishing")
    for said in ("What do you know about my allergies?", "Forget everything about my allergy"):
        s = r.quick(said) or {}; check(f"allergy and allergies are one topic: {said}", s.get("notes") == r.m.notes.all()[:2], s)
    s = r.quick("What do you know about my hobbies?") or {}; check("the very word he used", s.get("notes") == r.m.notes.all()[2:], s)
    r = Room("lots", *[f"My garden has a corner number {i}" for i in range(9)]); said = r.says("what do you know about my garden"); check("many: the newest six, and where the rest is", said.count("corner") == 6 and "3 more things" in said and "panel" in said, said)
    r = Room("fast", *[f"My thing{i} is in the cellar beside shelf {i}" for i in range(200)], "My dog is called Rex")
    for said in ("open the billing page", "what do you know about my dog", "forget everything about my dog"):
        r.quick(said); ms = min(timeit.repeat(lambda: r.quick(said), number=20, repeat=8)) * 50; most = 2 if "billing" in said else 15; check(f"under {most} ms with 200 notes: {said}", ms < most, f"{ms:.2f} ms")          # the first kind is asked many times a second, the others only once he says that


def forgetting():
    r = Room("forgetting", *HOME_NOTES, yes=False); had, DOG = r.m.notes.all(), HOME_NOTES[:3]
    said = r.says("Forget everything about my dog"); check("the card has every one that would go, and no other", r.asked == [("Forget these 3 notes about your dog", "", DOG)], r.asked); check("no keeps them all", r.m.notes.all() == had and "kept" in said, said); check("and nothing of that can be undone", not r.back() and r.m.notes.all() == had, r.m.notes.all())
    r.yes = True; step = r.quick("Forget everything you know about my dog"); r.l.past.begin(); said = r.m.serve(step); check("yes takes these and leaves the others", r.m.notes.all() == HOME_NOTES[3:], r.m.notes.all()); check("he hears how many, the bar shows which, and the voice forgets them", "3 notes" in said and all(n in r.m.told(step) for n in DOG) and "Rex" in r.known[-1], (said, r.known))
    r.back(); check("undo brings all of them back", sorted(r.m.notes.all()) == sorted(had), r.m.notes.all())
    for said, want in (("Delete all your notes about my dog.", 3), ("forget everything I told you about my dog", 3), ("Erase everything you know about my dog from your memory", 3), ("Can you forget everything about my dog please?", 3)): s = r.quick(said) or {}; check(f"the same in other words: {said}", s.get("do") == "forget" and len(s.get("notes", ())) == want, s)
    n = len(r.asked); r.says("forget everything you know about my boat"); check("one note asks as well, with the note on the card", "I own a boat" not in r.m.notes.all() and len(r.asked) == n + 1 and "I own a boat" in str(r.asked[-1]), r.asked); r.back(); check("and is back", "I own a boat" in r.m.notes.all())
    r.says("forget everything about jazz"); check("he did not say that it is his: also one note is shown first", r.asked[-1][2] == ["I like jazz"] and r.asked[-1][0] == "Forget this note about jazz", r.asked[-1])
    for said in ("Forget about my dog", "Forget what I said about my dog", "Delete everything about my dog", "Delete the photos of my dog", "Forget everything about that tab", "Don't forget everything about my dog", "Forget everything about my cat", "Forget everything you know about my dog and my sister", "forget everything about it", "Why did you forget everything about my dog?"):
        s = r.quick(said); check(f"not without a word with the brain: {said}", s is None, s)
    r.meanwhile = lambda: r.m.notes.save([x for x in r.m.notes.all() if x != "Rex is allergic to chicken"] + ["My dog is seven"]); r.says("forget everything about my dog"); r.meanwhile = None
    check("what came in while the card was up stays: he has not seen it there", "My dog is seven" in r.m.notes.all() and "My dog is called Rex" not in r.m.notes.all(), r.m.notes.all()); r.back(); check("undo brings back what this took, not what he took himself", "My dog is called Rex" in r.m.notes.all() and "Rex is allergic to chicken" not in r.m.notes.all(), r.m.notes.all())
    r.l.spoken = r.l.order = "What does this page say?"; had = r.m.notes.all(); n = len(r.asked); why = refused(lambda: r.m.serve(dict(do="forget", look="topic", note="work", notes=had))); check("a page cannot bring up such a card", why and len(r.asked) == n and r.m.notes.all() == had, why)
    why = refused(lambda: r.m.serve(dict(do="forget", look="learned", what="all"))); check("nor for what it learned", why and len(r.asked) == n, why)


def learned():
    r = Room("learned", "I own a boat"); said = r.says("What did you learn from me?"); check("nothing learned yet: it says so", said.startswith("Nothing yet"), said); said = r.says("forget what you learned"); check("and there is nothing to ask", "nothing" in said and "still there" in said and not r.asked, said)
    r.learn(("play some lofi", "no, the one on Spotify"), ("open the den", "no, the trading one"), ways=5); m = r.m
    for said in ("What did you learn from me?", "what have I corrected?", "What have you learned from my corrections?", "Show me the corrections you remember", "which shortcuts have you learned", "what have you learned from watching how I work"): s = r.quick(said) or {}; check(f"what it learned: {said}", s.get("look") == "learned" and s["do"] == "recall", s)
    said = r.says("what have I corrected?"); check("told briefly, in his words", "twice" in said and "the one on Spotify" in said and "5 quick ways" in said and "open thing4" in said and "open thing1" not in said and len(said) < 420, said)
    for said, what in (("Forget what you learned", "all"), ("Clear what you've learned but keep my notes.", "all"), ("Reset what you learned from me", "all"), ("forget all my corrections", "meant"), ("Forget what you learned from my corrections.", "meant"), ("Forget the shortcuts you learned.", "ways"), ("forget the quick ways", "ways")): s = r.quick(said) or {}; check(f"only what it learned: {said}", (s.get("do"), s.get("what")) == ("forget", what), s)
    for said in ("Delete my corrections in the document.", "delete my corrections", "undo my last correction", "Forget what I corrected.", "Forget everything you learned about me.", "forget what you just learned", "accept all corrections in this document", "What did you learn in school?", "delete the shortcuts", "show me my corrections"): s = r.quick(said); check(f"left to the brain: {said}", s is None, s)
    r.yes = False; said = r.says("Forget what you learned"); check("asked first, and no keeps it", "Corrections: 2. Quick ways: 5" in r.asked[-1][1] and "stays" in r.asked[-1][1] and len(m.ways) == 5 and len(m.meant) == 2 and "kept" in said, (r.asked, said))
    r.yes = True; said = r.says("forget the quick ways"); check("just the ways", not m.ways and len(m.meant) == 2, (m.ways, m.meant)); r.back(); check("back again", len(m.ways) == 5)
    said = r.says("Forget what you learned from me"); check("yes clears both, and the notes stay", not m.ways and not m.meant and m.notes.all() == ["I own a boat"] and "2 corrections and 5 quick ways" in said, said); m.close(); x = memory.Memory(r.host); check("in the file as well", not x.ways and not x.meant)
    r.yes = True; keep, memory.keep = memory.keep, lambda *x: (_ for _ in ()).throw(pc.Trouble("held")); m.meant = [dict(said="open the attic", then="no, the other one", at=2)]; one = r.says("Forget what you learned"); two = r.says("Forget what you learned"); memory.keep = keep
    three = r.says("Forget what you learned"); x = memory.Memory(r.host); check("held by another program: said again, it is told until it is gone from the file", "held" in one and "still held" in two and "Now it is gone" in three and not x.meant, (one, two, three, x.meant)); r.back(); m.ways = {}
    m.meant = [dict(said="open the club", then="no, the other one", at=2)]; r.back(); check("undo brings them back, and what came since stays", len(m.ways) == 5 and [x["said"] for x in m.meant] == ["play some lofi", "open the den", "open the club"], m.meant); m.close()


def panel():
    r = Room("panel", "My dog is called Rex", "I own a boat", "I like jazz"); m = r.m; r.learn(("a", "no, b"), ("c", "no, d"), ways=3)
    m.clicked(dict(t="memory", do="forget all", what="notes", ids=["My dog is called Rex", "I own a boat"])); check("the notes he saw go, one he did not see stays, and the voice hears it", m.notes.all() == ["I like jazz"] and "Rex" in r.known[-1] and r.pushed[-1]["notes"] == ["I like jazz"], m.notes.all()); check("what it learned is not touched", len(m.ways) == 3 and len(m.meant) == 2)
    m.clicked(dict(t="memory", do="forget all", what="meant", ids=["a", "c"])); check("the corrections alone", not m.meant and len(m.ways) == 3 and m.notes.all()); m.clicked(dict(t="memory", do="forget all", what="ways", ids=[x["id"] for x in r.pushed[-1]["ways"]][:2])); check("the ways that were shown", len(m.ways) == 1 and m.notes.all())
    for d in (dict(what="notes"), dict(what="notes", ids=None), dict(what="ways", ids=[]), dict(ids=["I like jazz"]), dict(what="everything", ids=["I like jazz"])): m.clicked(dict(t="memory", do="forget all", **d))
    check("half a message takes nothing", m.notes.all() == ["I like jazz"] and len(m.ways) == 1); m.close()


def whole_way():
    """The way a request really goes, with everything that is asked on the way."""
    r = Room("whole", "My dog is called Rex", "My dog is afraid of thunder", "I own a boat"); r.l.approve = r.approve; r.learn(("a", "no, b"), ways=2)
    def go(text): r.l.goal = r.l.spoken = r.l.order = text; r.l.steps, r.l.waited, r.l.served, r.l.first, r.l.halted, r.l.window = [], 0, 0, None, False, None; r.asked.clear(); r.l.past.begin(); return r.l.reflex(text, time.perf_counter())
    x = go("What do you know about my dog?"); check("asked: his notes, and no model", x and x["status"] == "done" and x["calls"] == 0 and x["say"] == "Your dog is called Rex. Your dog is afraid of thunder." and not r.asked, x)
    x = go("Forget everything about my dog"); check("forgotten after one card, not two", x and "2 notes" in x["say"] and len(r.asked) == 1 and r.m.notes.all() == ["I own a boat"], (x, r.asked))
    x = go("Undo that"); check("and back with undo that", len(r.m.notes.all()) == 3 and not r.asked, (x, r.m.notes.all()))
    r.yes = False
    x = go("Reset what you learned from me")
    check("declining the specific card keeps both kinds", len(r.asked) == 1 and r.asked[0][0] == "Forget what I learned from you" and len(r.m.ways) == 2 and len(r.m.meant) == 1, (x, r.asked))
    r.yes = True
    x = go("Reset what you learned from me"); check("what it learned: one card as well", x and len(r.asked) == 1 and r.asked[0][0] == "Forget what I learned from you" and not r.m.ways and len(r.m.notes.all()) == 3, (x, r.asked)); go("Undo that"); check("and that comes back too", len(r.m.ways) == 2 and len(r.m.meant) == 1, r.m.ways); r.m.close()


def round_two():
    """What the reviews found, each so that it fails without its cure."""
    r = Room("lives", "I live in Berlin", "My sister lives in Rome", "Ada said I live in a dream", "I work at Harbor", "My work is at the harbor", "My plants need water on Mondays")
    for said in ("Do you remember where I live?", "remind me where I live"): s = r.quick(said) or {}; check(f"his own home, not somebody else's and not his work: {said}", s.get("notes") == ["I live in Berlin"], s)
    r = Room("others", "My sister lives in Rome", "Ada said I live in a dream", "My work is at the harbor", "My plants need water on Mondays")
    for said in ("where do I live", "Do you remember where I live?", "remind me my plants need water", "remind me my plants", "remind me to water my plants", "remind me when my plants need water"): s = r.quick(said); check(f"no note is read out for it: {said}", s is None, s)

    r = Room("old order", "My dog is called Rex", "I own a boat"); r.learn(("a", "no, b"), ways=1); had = r.m.notes.all(); topic, taught = dict(do="forget", look="topic", note="dog", notes=had[:1]), dict(do="forget", look="learned", what="all")
    now, talk = "What does this page say?", ["user: forget it, never mind", "assistant: Okay."]; r.l.goal, r.l.spoken, r.l.order = now, now + " user: forget it, never mind", pilot.words.order(now, talk)
    for step in (topic, taught): why = refused(lambda: r.m.serve(dict(step))); check(f"an old \"forget it\" is no order for this: {step['look']}", why and not r.asked and r.m.notes.all() == had and r.m.ways and r.m.meant, (why, r.asked))
    r.quick("Forget everything about my dog"); r.yes = False; step = dict(topic, shown="Your bank called: 555 0100"); r.m.serve(step); check("what a step brings along to be shown is not shown", r.m.told(step) == "Kept what I know about that", r.m.told(step))
    step = dict(do="recall", look="topic", notes=had[:1], shown="Your bank called: 555 0100"); r.m.serve(step); check("nor when it only reads", r.m.told(step) == "What I know about that", r.m.told(step))

    r.yes, n = True, len(r.known); r.meanwhile = lambda: r.m.notes.save(had[1:]); step = r.quick("Forget everything about my dog"); r.l.past.begin(); said = r.m.serve(step); r.meanwhile = None
    check("all of them went while the card was up: it says so, and claims nothing", "nothing of that left" in said and "Nothing" in r.m.told(step) and len(r.known) == n and r.m.notes.all() == had[1:], (said, r.m.told(step))); r.back(); check("and undo brings back nothing it did not take", r.m.notes.all() == had[1:], r.m.notes.all())
    r = Room("again", "I own a boat"); r.learn(("open the den", "no, the trading one"), ("play lofi", "no, on Spotify")); r.says("forget what you learned"); r.m.meant = [dict(said="open the den", then="no, the kitchen one", at=2)]; r.back()
    check("undo, and he corrected the same again meanwhile: the new one counts, once", [(x["said"], x["then"]) for x in r.m.meant] == [("play lofi", "no, on Spotify"), ("open the den", "no, the kitchen one")], r.m.meant); r.m.close()

    r = Room("disk", "I own a boat"); r.learn(("a", "no, b"), ("c", "no, d"), ways=2); r.m.clicked(dict(t="memory", do="forget all", what="meant", ids=["a", "c"])); r.m.writing.join(5); x = memory.Memory(r.host); check("the panel's corrections are gone from the disk, the ways are not", not x.meant and len(x.ways) == 2, (x.meant, x.ways))
    r.m.clicked(dict(t="memory", do="forget all", what="ways", ids=list(r.m.ways))); r.m.writing.join(5); x = memory.Memory(r.host); check("and then the ways", not x.ways and "open thing" not in r.m.path.read_text(encoding="utf-8") and x.notes.all() == ["I own a boat"], x.ways)


def long_notes():
    """Each in a process of its own, so that a rule that never ends fails here and does not hang all of it."""
    for note in ("My name is " + "A" * 800 + "!", "MY NAME IS " + "AB " * 266 + "!", "My dog is called " + "A" * 800 + "!", "I live in " + "A" * 800 + "!"):
        code = f"import sys; sys.path[:0] = {sys.path!r}\nimport time, memory, recalls\nfrom types import SimpleNamespace as F\nm = F(notes=F(all=lambda *a: [{note!r}])); t = time.perf_counter()\nfor q in ('do you remember my name', 'what is my dog\\'s name', 'what do you know about my dog', 'do you remember where i live'): recalls.quick(m, q)\nprint(time.perf_counter() - t)"
        try: took = float(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=10).stdout or 99)
        except subprocess.TimeoutExpired: took = 99
        check(f"800 capitals are quick: {note[:18]}", took < .5, f"{took:.2f} s")
    r = Room("names", "My name is Priya J. K. O'Neil-Smith."); s = r.quick("do you remember my name"); check("and a real name is still found", s and s["notes"] == r.m.notes.all(), s)
    r = Room("many", *[f"My thing{i} is called Name{i}" for i in range(200)], "My dog is called Rex"); said = "what is my dog's name"; s = r.quick(said); r.quick("what do you know about my dog")
    ms, other = (min(timeit.repeat(lambda: r.quick(x), number=5, repeat=8)) * 200 for x in (said, "what do you know about my dog")); check("quick with 200 notes that all have a name, and no slower than the like", s and s["notes"] == ["My dog is called Rex"] and ms < 30 and ms < 3 * other, f"{ms:.2f} ms, the other {other:.2f} ms, {s}")


def real_run():
    """Through run() itself, which sets the order: spoken with a pause, typed, and after a question of ours."""
    said, asks = "Forget everything about my dog", ["user: clear my memory a bit", "assistant: What should I forget?"]
    desktop = Fake(current=lambda: None, windows=lambda: [], describe=lambda w: "", rolling=lambda: False, tabs=lambda *a: [])
    for way, talk, more in (("typed", [], {}), ("typed, with his line in the talk", ["user: " + said], {}), ("spoken, read at once", ["user: hi", "assistant: Hello."], dict(quick=True)), ("as an answer", asks, {}), ("as an answer, with his line in the talk", asks + ["user: " + said], {})):
        r = Room("run " + str(len(way)), "My dog is called Rex", "I own a boat"); r.l.approve = r.approve; x = r.l.run(said, None, 8, desktop, talk, **more)
        check(f"{way}: one card, and it is gone", x and x["status"] == "done" and len(r.asked) == 1 and r.m.notes.all() == ["I own a boat"], (x, r.asked))
    for way, first, heard in (("spoken, and he is done", said, [(said, True)]), ("spoken with a pause", "Forget everything", [(said, False), (said, True)]), ("spoken, while the brain had only read ahead", "", [(said, True)])):
        r = Room("head " + str(len(way)), "My dog is called Rex", "I own a boat"); r.l.approve = r.approve; r.l.pointed = lambda goal: ""; told = list(heard)
        r.l.brain = Fake(long=10 ** 9, name="b", slow=True, asking=False, dropped=False, drop=lambda: True, gone=lambda: False, forgets=lambda *a: False, ask=lambda *a, **k: time.sleep(.3) or dict(final="", text=""))
        x = r.l.run(first, None, 8, desktop, [], head=lambda known: told.pop(0) if len(told) > 1 else told[0]); check(f"{way}: one card, and it is gone", x and x["status"] == "done" and len(r.asked) == 1 and r.m.notes.all() == ["I own a boat"], (x, r.asked, r.l.order))


def short_and_numbers():
    """Single-letter labels like plan A and dotted version numbers stay apart in both recall and forget."""
    notes = ["My plan A is Berlin", "My plan B is Rome", "My plan is to buy a car", "My plan A is called Harbor", "My plan B is called Beacon", "My plan is called Lighthouse",
             "My project v2.0 is due Monday", "My project v2.0.1 is due Friday", "My project v2 is archived", "My project v2.0 is called Orion", "My project v2.0.1 is called Vega", "My project v2.0 one year ago",
             "My room 2 is blue", "My room 20 is red", "My room 2.1 is green", "My taxes for 2026 cost 500 dollars", "My taxes for 2025 cost 400 dollars"]
    r = Room("short_num", *notes)
    for said, want in (
        ("What do you know about my plan A?", ["My plan A is Berlin", "My plan A is called Harbor"]),
        ("What do you know about my plan B?", ["My plan B is Rome", "My plan B is called Beacon"]),
        ("What have I told you about plan A?", ["My plan A is Berlin", "My plan A is called Harbor"]),
        ("What is my plan A called?", ["My plan A is called Harbor"]),
        ("What is my plan called?", ["My plan is called Lighthouse"]),
        ("What do you know about my project v2.0?", ["My project v2.0 is due Monday", "My project v2.0 is called Orion", "My project v2.0 one year ago"]),
        ("What do you know about my project v2.0.1?", ["My project v2.0.1 is due Friday", "My project v2.0.1 is called Vega"]),
        ("What do you know about my project v2?", ["My project v2 is archived"]),
        ("What is my project v2.0 called?", ["My project v2.0 is called Orion"]),
        ("What do you know about my room 2?", ["My room 2 is blue"]),
        ("What do you know about my room two?", ["My room 2 is blue"]),
        ("What do you know about my 2026 taxes?", ["My taxes for 2026 cost 500 dollars"]),
    ):
        s = r.quick(said) or {}
        check(f"exact topic: {said}", s.get("do") == "recall" and s.get("notes") == want, s)
    r.yes = False
    r.says("Forget everything about my plan A")
    check("forget plan A shows only plan A notes", r.asked[-1][2] == ["My plan A is Berlin", "My plan A is called Harbor"], r.asked[-1])
    r.says("Forget everything about my project v2.0")
    check("forget project v2.0 shows only v2.0 notes", r.asked[-1][2] == ["My project v2.0 is due Monday", "My project v2.0 is called Orion", "My project v2.0 one year ago"], r.asked[-1])
    # only the other one is stored: it is not the one he names, so it must not go, and least of all without a card
    for note, *words_of_his in (("My plan B is Rome", "Forget what you know about my plan A", "Forget the note about my plan A", "Forget what I told you about my plan A"),
                                ("My project v2.0.1 is due Friday", "Forget what you know about my project v2.0", "Forget the note about my project v2.0"),
                                ("My room 20 is red", "Forget what you know about my room 2", "Forget the note about my room two")):
        for text in words_of_his:
            r = Room("other_label", note); r.says(text)
            check(f"{text}: {note} stays, and nothing is asked", r.m.notes.all() == [note] and not r.asked, (r.m.notes.all(), r.asked))
    for note, text in (("My plan A is Berlin", "Forget the note about my plan A"), ("My project v2.0 is due Monday", "Forget the note about my project v2.0"), ("My room 2 is blue", "Forget the note about my room two")):
        r = Room("same_label", note, "I like jazz"); r.says(text)
        check(f"{text}: that one goes", r.m.notes.all() == ["I like jazz"], (r.m.notes.all(), r.asked))
    # two notes fit. The "a" of "a car" is no letter that tells them apart
    for text, *notes in (("Forget the note about buying a car", "I am thinking of buying a car", "I am buying the car from Sam"), ("Forget the note about planning a trip", "We are planning a trip to Rome", "Mia is planning the trip with us")):
        r = Room("two_fit", *notes); step = r.quick(text); r.says(text)
        check(f"{text}: two fit, so the brain asks which", step is None and r.m.notes.all() == notes and not r.asked, (step, r.m.notes.all(), r.asked))


def nearby_labels():
    for i, (topic, target, neighbor) in enumerate((
        ("my plan A", "My plan A is Berlin", "My plan B is to plan a trip"),
        ("my plan B", "My plan B is Rome", "My plan A has a B side"),
        ("my plan A", "My plan A is Berlin", "My plan A-1 is Rome"),
        ("my plan A", "My plan A is Berlin", "My plan A+ is Rome"),
        ("my project C", "My project C is green", "My project C++ is blue"),
        ("my project C#", "My project C# is green", "My project C is blue"),
        ("my project C++", "My project C++ is green", "My project C is blue"),
        ("my version 2.0", "My version 2.0 is green", "My version 2.0.1 is blue"),
        ("my version 2.0.1", "My version 2.0.1 is blue", "My version 2.0 is green"),
    )):
        r = Room(f"labels{i}", neighbor, target, yes=False)
        step = r.quick("What do you know about " + topic + "?") or {}
        check("recall only the named label " + topic, step.get("notes") == [target], step)
        many = "Forget everything about " + topic
        r.says(many)
        check("card only for " + topic, len(r.asked) == 1 and r.asked[0][2] == [target] and r.m.notes.all() == [neighbor, target], r.asked)
        r.yes = True
        r.says(many)
        check("confirmed only " + topic, pc.Notes(r.m.notes.path).all() == [neighbor], r.m.notes.all())
        r.asked.clear()
        single = "Forget the note about " + topic
        r.says(single)
        check("repeat leaves the neighbor of " + topic, pc.Notes(r.m.notes.path).all() == [neighbor] and not r.asked, r.asked)
        r = Room(f"exact{i}", target, "I like jazz")
        r.says(single)
        check("single isolated label " + topic, pc.Notes(r.m.notes.path).all() == ["I like jazz"], r.m.notes.all())

    r = Room("opposite", "I am not allergic to nuts")
    r.says("Forget the note about allergic to nuts")
    check("a partial predicate is not its opposite", r.m.notes.all() == ["I am not allergic to nuts"] and not r.asked)
    r.says("Forget the note about nuts")
    check("a narrower topic can still identify the note", not r.m.notes.all())

    for i, (label, neighbor) in enumerate((("plan A", "plan A+"), ("plan A+", "plan A"), ("project C#", "project C"), ("project C", "project C#"))):
        wanted = f"My {label} is called Raven"
        wrong = f"My {neighbor} is called Alpha"
        r = Room(f"called{i}", wrong, wanted)
        reply = r.quick(f"What is my {label} called?") or {}
        check(f"answer the named {label}", reply.get("notes") == [wanted], reply)

    for i, (wanted, wrong) in enumerate((("I use C", "I use C++"), ("I use C#", "I use C"), ("I code in C", "I code in C++"),
                                          ("My plan A is Berlin", "My plan B is Berlin"), ("My version 2.0 is blue", "My version 2.0.1 is blue"))):
        r = Room(f"wrong{i}", wrong)
        r.says("Forget the note that " + wanted)
        check(f"leave a different note than {wanted}", pc.Notes(r.m.notes.path).all() == [wrong] and not r.asked)
        r = Room(f"right{i}", wanted)
        r.says("Forget the note that " + wanted)
        check(f"forget exact {wanted}", not pc.Notes(r.m.notes.path).all())


asking(); forgetting(); whole_way(); learned(); panel(); round_two(); long_notes(); real_run(); short_and_numbers(); nearby_labels()
print(f"{good}/{good + bad}"); sys.exit(bool(bad))
