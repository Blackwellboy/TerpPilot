"""Somebody who speaks slowly, stutters, or stops in the middle of a sentence. He gets the time he asked for, wherever it is decided that he is done, and a stop does not wait for it.

    python lab/unhurried_test.py        no sound, no model, no window. About a minute
"""
import json, os, re, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
HERE = Path(__file__).resolve().parent; os.environ["TERPPILOT_LAB"] = "1"
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import access, app, choices, dictate, host, pauses_test, pc, reflex, unhurried, voice, wake, words

good = []
def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen, flush=True)
def pace(name): access.use(dict(access.wants, patience=name))
def lines(text): return [x.strip() for x in text.split("|")]


def stutter():
    same = lambda a, b: " ".join(words.clean(words.steadied(a))) == b
    pairs = {"s-s-scroll down": "scroll down", "S. S. Scroll down.": "scroll down", "S scroll down": "scroll down", "s-sc-scroll down": "scroll down", "open open open YouTube": "open youtube", "Open, open, open YouTube.": "open youtube",
             "go go to to the next tab": "go to the next tab", "op... open YouTube": "open youtube", "can you o-open the the file": "can you open the file", "cl- close the window": "close the window", "can can you scroll down": "can you scroll down",
             "p-p-play play the next song": "play the next song", "g\u2014go back": "go back", "t-t-type hello hello world": "type hello hello world", "v-volume up": "volume up"}
    bad = [(a, words.steadied(a)) for a, b in pairs.items() if not same(a, b)]; check("a stuttered beginning is put aside", not bad, bad)
    kept = lines("no no|No, no, no.|bye bye|go go|go go go|play Duran Duran|play The The|play Go Go Go|open Go Go Curry|open Yo Yo Ma|search for For Honor|New York New York|go to the next next tab|scroll down down down|volume up up|undo undo|next next|stop stop|knock knock|"
                 "open the D drive|D drive|re-release it|re-read this|no-nonsense|a T-shirt|open the to-do list|go to to-do|e-mail Anna|vitamin C cream|A and B|press a a b|click 4 4|page down page down|call Mimi|very very good|I'm in... into it|go... google it|"
                 "type the the cat|write no no no|say b-b-bye|send b-b-bob a text|tell her that that is fine|add to to my list|take a note open open the door|click \"go go to to\"")
    bad = [(x, words.steadied(x)) for x in kept if words.steadied(x) != x]; check("a double that is meant, a name and his own text stay as they are", not bad, bad)
    check("short commands know it", [reflex.shaped(x) for x in ("s-s-scroll down", "go go to to the next tab", "open open open YouTube")] == [True] * 3 and reflex.plain("m-m-mute") == "mute")
    check("a stop, a no and a goodbye as well", all(map(words.is_stop, ("s-s-stop", "St-stop.", "S. Stop.", "c-c-cancel"))) and words.verdict("n-n-no") is False and words.is_goodbye("b-bye bye") and words.mode("h-hold on a second") == "hold")
    check("a yes gets no easier, a no does", (words.verdict("yes"), words.verdict("y-y-yes"), words.verdict("y-yes?"), words.verdict("y-yes n-no"), words.verdict("n-no"), words.verdict("y-yesterday")) == (True, None, None, False, False, None))
    for mark in ("…", "...", "‽", "⁇", "⁈", "⁉", "❓", "❔", "⸮", "﹖", "？", "؟"):
        check("uncertain assent cannot authorize " + mark, words.verdict("yes" + mark) is None and words.verdict("no" + mark) is False)
    start = time.perf_counter(); [words.steadied(x) for x in ("a " * 3000, "s-" * 3000, "go " * 199, "s, " * 199, "play " * 119)]; check("no text keeps it busy", time.perf_counter() - start < .5, time.perf_counter() - start)


def setting():
    for bad in ("forever", 3, True, None, ""): check(f"{bad!r} is no choice", not access.fits("patience", bad))
    access.use(dict(access.wants, patience="nonsense")); check("a broken file changes nothing", words.extra() == 0)
    check("as ever, nobody waits longer", (words.pace, access.slow()) == ("usual", False)); got = []
    for name in access.CHOICES["patience"]: pace(name); got.append((words.extra(), access.slow()))
    check("each is longer than the one before, and a question stays open", got[0] == (0, False) and 0 < got[1][0] < got[2][0] and got[1][1] and got[2][1], got); pace("usual")
    page = (HERE.parent / "src/ui/panel.html").read_text("utf-8"); check("the settings page has the same three", [x for x in re.findall(r"\['(\w+)','", page[page.index("choice('patience'"):][:120])] == list(access.CHOICES["patience"]) and "...patient()" in page)
    kept, pc.keep = pc.keep, lambda path, text: saved.append(json.loads(text)); saved, told, knows = [], [], []; s = app.Server.__new__(app.Server); s.holds, s.held, s.data, s.push = None, False, Path("x"), lambda **m: told.append(m)
    s.settings = dict(access.wants, hold="F8", language="en", record=True, agents=False, hand=True, phone=False, **app.gaming.wants); s.session = Fake(voice=Fake(hush=lambda: None), unhurried=lambda: knows.append(words.pace))
    try:
        s.set(patience="longer"); check("kept, in force at once, and the voice is told", saved[-1]["patience"] == words.pace == knows[-1] == "longer", (saved[-1:], knows))
        s.set(patience="for ever"); check("and nothing else is taken", saved[-1]["patience"] == words.pace == "longer")
    finally: pc.keep = kept; pace("usual")


def said():
    a = unhurried.Unhurried(Fake(push=lambda t, to: t == "unhurried" and pace(to))); q = lambda x: a.quick(reflex.plain(x), None)
    for x in lines("Give me more time to speak.|I need more time to talk, please|wait longer before you answer|wait a little longer before you reply|give me a bit more time to finish my sentence|answer me slower|don't answer before I'm finished|be more patient with me|don't cut me off|g-give me more time to speak"):
        pace("usual"); check(x, q(x) == dict(do="patience", to="longer", most=False), q(x))
    out = [a.serve(q("wait longer before you answer")), words.pace]; out += [a.serve(q("give me even more time to speak")), words.pace]; check("said twice it is the longest, and it says so", out[1::2] == ["longer", "longest"], out)
    pace("longest"); check("there is no more than that", "as long as I can" in a.serve(q("give me more time to speak")) and words.pace == "longest"); check("how long", "three seconds" in a.serve(q("how long do you wait before you answer")))
    a.serve(q("you can answer a bit faster")); check("one step back", words.pace == "longer", words.pace)
    for x in lines("you can answer faster again|I don't need more time to speak any more|you don't have to wait so long before you answer|answer at the normal speed"): pace("longest"); check(x, a.serve(q(x)).startswith("Okay") and words.pace == "usual", q(x))
    a.host.push = lambda **m: None
    try: a.serve(dict(do="patience", to="longer")); check("what was not kept is not called done", False)
    except pc.Trouble as e: check("what was not kept is not called done", "could not" in str(e))
    no = lines("give me more time|I need more time|give me more time to finish my essay|I need more time to answer Anna|wait longer|wait longer before you send it|wait a second before you answer the phone|answer later|answer the call|reply faster to Bob|let me finish|don't interrupt me|"
               "how long do I have to wait|I speak slowly|I stutter|she needs more time to speak|wait before you answer|give me more time to speak to Anna|type give me more time to speak|tell Sam to give me more time to speak|scroll faster|go faster|a bit faster|longer|usual|speak slower|set a timer for more time|you can answer")
    bad = [(x, q(x)) for x in no if q(x)]; check("ordinary talk is none of it", not bad, bad); pace("usual")
    check("it is known where it has to be", host.ADDONS["unhurried"] == "Unhurried" and "unhurried" in voice.CAN and choices.part("unhurried")[1])


def call(kind, setting, ears=True):
    """A call in which he says things. at: when each request reached the hands or the brain, since zero."""
    pace(setting); c = pauses_test.Call(("zzz", "zzz"), kind, think=.05, ears=ears); s = c.s; c.went = []
    put, goes = s.jobs.put, s.goes; s.jobs.put = lambda job: (c.went.append((c.now(), job[1])) if isinstance(job[3], int) else None, put(job))[1]      # a short command
    s.goes = lambda text, *a: (c.went.append((c.now(), text)), goes(text, *a))[1]; plan = c.terppilot.run; c.terppilot.run = lambda goal, *a, **k: dict(status="done", say="Done.", calls=0, quick=True, steps=[]) if reflex.shaped(goal) else plan(goal, *a, **k); s.host.quick = lambda *a: None; s.host.stop = lambda spare=(): None
    s.terppilot.roll = Fake(on=False, stop=lambda: None); s.dictation = Fake(on=False, drop=lambda why="": None); s.wake = None; s.voice.go_on = lambda: None
    def says(text, at, long=.6):
        """His last word ends then."""
        time.sleep(max(0, c.zero + at - long - time.perf_counter())); s.ears.since, s.ears.talking, s.ear, s.heard_from = time.perf_counter(), True, None, time.perf_counter()
        time.sleep(max(0, c.zero + at + .26 - time.perf_counter())); s.ear = time.perf_counter(); s.turn_here(text, c.zero + at - long, c.zero + at) if kind == "local" else s.here(text, c.zero + at - long, c.zero + at); s.ears.talking = False
    def service(text, at, final=False):
        def go(): s.on_voice("heard", dict(text=text, final=final)); s.on_voice("handoff", dict(id="x", text=text, talk=[], at=0))
        t = threading.Timer(max(0, c.zero + at - time.perf_counter()), go); t.daemon = True; t.start()
    def done(at): time.sleep(max(0, c.zero + at - time.perf_counter())); s.state = "over"; pace("usual"); return [x["text"] for _, k, x in c.log if k == "heard"] if kind == "local" else c.went
    c.says, c.service, c.done, c.zero = says, service, done, time.perf_counter(); return c


def timed(name, once):
    """A busy PC runs everything late, so what is measured gets three tries."""
    for _ in range(3):
        ok, seen = once()
        if ok: break
    check(name, ok, seen)


def local():
    def one(setting, gap, first="Copy the first three rows.", second="into a new sheet."):
        c = call("local", setting); c.says(first, .7); c.says(second, .7 + gap + .5, .5); return c.done(.7 + gap + .5 + words.LONGER[setting] + 2.0)
    timed("local voice, as ever: after a second and a half it was all of it", lambda: ((r := one("usual", 1.5)) and len(r) == 2, r))
    timed("longer: it is one request", lambda: ((r := one("longer", 1.3)) == ["Copy the first three rows. into a new sheet."], r))
    timed("longest: also after more than two and a half seconds", lambda: ((r := one("longest", 2.7)) == ["Copy the first three rows. into a new sheet."], r))
    timed("a short command waits for its end as well", lambda: ((r := one("longer", .9, "Scroll down", "to the bottom")) == ["Scroll down to the bottom"], r))
    def stop(setting):
        c = call("local", setting); began = []; c.says("Copy the first three rows.", .7); hush = c.s.stop; c.s.stop = lambda *a, **k: (began.append(c.now()), hush(*a, **k)); c.says("Stop.", 1.6, .3); return began, c.done(1.6 + words.LONGER[setting] + 1.2)
    timed("a stop while it waits: at once, and nothing of it is done", lambda: ((r := stop("longest"))[0][:1] and r[0][0] - 1.6 < .5 and not r[1], r))
    def answer():
        c = call("local", "longest"); got = []
        c.s.pending = dict(put=1.0, at=1.0, done=threading.Event(), yes=False, question="Should I?", what="Delete it", item="", lent=None, job=True)
        def heard(text, began, *, capture):
            got.append((c.now(), text, c.s.same_capture(capture)))
        c.s.settled = heard
        c.says("No.", .7, .3); c.done(.7)
        return len(got) == 1 and got[0][0] < 1.3 and words.verdict(got[0][1]) is False and got[0][2], got
    timed("an answer to a question is heard at once", answer)


def live():
    def command(setting):
        c = call("chatgpt", setting); c.says("Scroll down", .7); return c.done(.7 + words.LONGER[setting] + 1.0)
    timed("live voice, as ever: a short command is done at once", lambda: ((r := command("usual")) and r[0][0] < 1.3, r))
    timed("longer: once his time is over", lambda: ((r := command("longer")) and 1.9 < r[0][0] < 2.6 and r[0][1] == "Scroll down", r))
    def both():
        c = call("chatgpt", "longer"); c.service("Scroll down", 1.4, True); c.says("Scroll down", .7); c.says("to the bottom", 2.2, .5); c.service("Scroll down to the bottom", 3.3, True); return c.done(5.4)
    timed("the voice service passes the first half on: it lies there until he is done", lambda: ((r := both()) and r[0][1].casefold().startswith("scroll down to the bottom") and len(r) == 1, r))
    def alone():
        c = call("chatgpt", "longer"); c.s.ear, c.s.heard_from = time.perf_counter() + .6, time.perf_counter(); c.service("Copy the first three rows", .9, True); return c.done(3.2)
    timed("without this PC's ears it waits too, and then goes", lambda: ((r := alone()) and len(r) == 1 and r[0][0] > 1.7, r))
    def two():
        c = call("chatgpt", "longest"); c.s.ear = time.perf_counter() + .5; c.service("Send the invoice", .8, True); c.service("to Karen", 2.0, True); return c.done(4.6)
    timed("what is passed on in two halves is one request", lambda: ((r := two()) and [x for _, x in r] == ["Send the invoice to Karen"], r))
    def stop():
        c = call("chatgpt", "longest"); began, real = [], c.s.stop; c.s.stop = lambda *a, **k: (began.append(c.now()), real(*a, **k)); c.says("Scroll down", .7); c.service("Scroll down", 1.2); c.says("Stop", 1.8, .3); c.service("Scroll down stop", 2.6, True); r = c.done(5.4); return began and began[0] - 1.8 < .5 and not r, (began, r)
    timed("a stop meanwhile: at once, and what lay there is gone", stop)


def dictating():
    def rest(setting):
        """How many quiet frames until his sentences are settled in a box that cannot be read."""
        pace(setting); x = dictate.Dictation(Fake(log=lambda *a, **k: None, push=lambda **k: None, moved=0)); x.model, x.on, x.show, x.command, out = object(), True, lambda *a, **k: None, lambda t: False, []; hear, dictate.hear = dictate.hear, lambda model, sound: "Dear Anna"
        x.again = lambda: None; x.settle = lambda: (out.append(x.taken), setattr(x, "on", False)); loud, still = np.full(512, 9000, np.int16).tobytes(), bytes(1024)
        for f in [still] * 20 + [loud] * 20 + [still] * 200: x.feed(f)
        try: x.follow()
        finally: dictate.hear = hear; pace("usual")
        return out and out[0] - 40
    a, b, c = map(rest, ("usual", "longer", "longest")); check("a sentence he dictates stays open longer too", a and a < b < c and abs((b - a) * .032 - words.LONGER["longer"]) < .1, (a, b, c))
    x = dictate.Dictation(Fake(log=lambda *a, **k: None, push=lambda **k: None)); done = []; x.finish = lambda: done.append(1); x.on = True; pace("longest"); x.command("s-stop"); x.command("d-done"); pace("usual"); check("stop and done end it at once, stuttered as well", done == [1, 1], done)


def phrase():
    def frames(setting, text):
        """How many quiet frames after the start phrase until his words are handed on."""
        pace(setting); w = wake.Wake.__new__(wake.Wake); w.s = Fake(state="idle", voice=Fake(kind="chatgpt"), ears=Fake(model=None), names=[]); w.fresh(); w.called, w.first, w.since, w.kept, handed = "Hey Terp", True, time.monotonic(), [], []; w.talking = lambda f: (bool(f[0]), 0)
        w.read = lambda: text; w.hand = lambda t: handed.append(t) or True; behind, wake.behind = wake.behind, lambda t, p: t; read, wake.ears.read = wake.ears.read, lambda *a: text; n = 0
        try:
            for _ in range(10): w.goes_on(wake.np.ones(1, bool))
            while not handed and n < 300: n += 1; w.goes_on(wake.np.zeros(1, bool))
        finally: wake.behind, wake.ears.read = behind, read; pace("usual")
        return n
    got = [frames(x, "Open Paint") for x in words.LONGER]; check("after the start phrase he gets it as well", got[0] == wake.DONE and got[0] < got[1] < got[2], got)
    got = [frames(x, "Stop") for x in words.LONGER]; check("but a stop goes on at once", got == [wake.DONE] * 3, got)


def asked():
    """Nobody counts for him while a question is open."""
    for setting, least in (("usual", 0), ("longer", 600), ("longest", 600)): pace(setting); check(f"a question, {setting}", access.PATIENCE * access.slow() == least)
    knows = []; s = app.Session.__new__(app.Session); s.host, s.voice, s.log = Fake(addons={}), Fake(know=knows.append), lambda *a, **k: None
    s.unhurried(); check("the live voice is told", voice.SLOWLY in s.voice.about and "wait" in knows[-1], knows); pace("usual"); s.unhurried(); check("and told when it is over", voice.SLOWLY not in s.voice.about and "no longer" in knows[-1], knows)


if __name__ == "__main__":
    for part in (stutter, setting, said, asked, dictating, phrase, local, live): part()
    print("all good" if all(good) else f"{good.count(False)} failed"); sys.stdout.flush(); os._exit(not all(good))
