"""A run of a routine that stopped midway: what is still to do, what he says about it, and what the file may do to it.

    python lab/course_test.py [part ...]      parts: writing plans taking random damaged says leaves going telling cost
"""
from here import LAB, ROOT
import copy, json, random, sys, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import course, words

PARTS, count = set(sys.argv[1:]), [0, 0]
STEPS = ["open OBS", "start the recording", "open Twitch in Chrome", "mute Discord", "set the volume to 30"]
D, F, S, N = "done", "failed", "skipped", ""


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name:70}", "" if good else note)


def at(how="failed", state=(D, D, F, N, N), n=2, ago=60, name="stream mode", why="Twitch did not load", what="", steps=STEPS):
    run = course.new(name, steps[:len(state)], what)
    run.update(state=list(state), at=n, how=how, why=why, when=time.time() - ago)
    return json.loads(json.dumps(run))


ENDED = dict(how="finished", state=(D, F, D, F, D), n=4)
ALL = dict(how="finished", state=(D,) * 5, n=4, why="")


def refused(do, *a):
    try: return do(*a) and ""
    except ValueError as e: return str(e)


def says(run, text, going=False):
    return course.quick(" ".join(words.clean(text)), run, going)


def want(run, table, going=False, kind=""):
    for line in table.strip().splitlines():
        act, _, texts = line.strip().partition(": ")
        act, _, step = act.partition(" ")
        good = dict(act=act, step=int(step) - 1) if step else dict(act=act)
        for text in texts.split(" | "):
            got = says(run, text, going)
            ok(f"{kind}{text!r} is {act} {step}", got == good, got)


def test_writing():
    run = course.new("stream mode", STEPS, "Sam")
    ok("a new one is open, all of it is left", course.open(run) and course.left(run) == [0, 1, 2, 3, 4] and run["at"] == 0 and run["how"] == "")
    course.mark(run, 0, N); course.mark(run, 0, D)
    ok("after a step it stands at the next one", run["at"] == 1 and course.left(run) == [1, 2, 3, 4])
    course.mark(run, 1, F, "OBS was busy"); course.mark(run, 2, N); course.mark(run, 2, D)
    ok("the reason stays while the rest runs on", run["why"] == "OBS was busy" and run["at"] == 3 and course.left(run) == [3, 4])
    course.mark(run, 3, D); course.mark(run, 4, D); course.stop(run, 4, "finished")
    ok("through, with one that failed: open", course.open(run) and run["how"] == "finished" and not course.left(run) and run["why"] == "OBS was busy")
    course.take(run, "again"); course.mark(run, 1, D); course.stop(run, 1, "finished")
    ok("and closed when that one worked", not course.open(run) and run["how"] == "finished" and run["why"] == "")
    run = course.new("", STEPS)
    course.stop(run, 0, "failed", "no"); ok("stop notes the step as failed by itself", run["state"][0] == F)
    run = course.new("", STEPS)
    course.mark(run, 0, D); course.stop(run, 0, "stopped")
    ok("stopped between two steps: it stands at the next", course.plan(run, "skip") == [2, 3, 4] and course.plan(run, "resume") == [1, 2, 3, 4])
    run = course.new("", STEPS[:1]); course.mark(run, 0, D); course.stop(run, 1, "stopped")
    ok("stopped after the last one is finished", run["how"] == "finished" and not course.open(run))
    for hours, good in ((0, True), (11.9, True), (12.1, False), (-1, False)):
        ok(f"open {hours} hours later: {good}", course.open(at(ago=0), time.time() + hours * 3600) is good)
    ok("skipped ones are not left", not course.open(at("finished", (D, S, D, S, D), 4)))
    ok("buttons", [course.can(at()), course.can(at(**ENDED)), course.can(at(**ALL)), course.can(at("paused", (D, N, N), 1)), course.can(at(), True), course.can(None)]
       == [["resume", "skip", "again", "over", "forget"], ["again", "over", "forget"], ["over"], ["resume", "skip", "over", "forget"], ["pause"], []])


def test_plans():
    mixed = dict(state=(D, F, D, N, N), n=3)            # the second failed, the rest ran on, and then he stopped it
    for name, run, act, step, good in (
            ("resume does the one it stopped at again", at(), "resume", None, [2, 3, 4]), ("skip starts at the one after", at(), "skip", None, [3, 4]), ("again does only the one that failed", at(), "again", None, [2]),
            ("over does all", at(), "over", None, [0, 1, 2, 3, 4]), ("from a later step", at(), "from", 3, [3, 4]), ("from an earlier step", at(), "from", 0, [0, 1, 2, 3, 4]), ("from the last one", at(), "from", 4, [4]),
            ("skip one that comes later", at(), "skip", 3, [2, 4]), ("again with a step is that step", at(), "again", 0, [0]),
            ("stopped by him: resume", at("stopped", (D, N, N), 1), "resume", None, [1, 2]), ("stopped by him: again is the one it was at", at("stopped", (D, N, N), 1), "again", None, [1]),
            ("late: resume", at("late"), "resume", None, [2, 3, 4]), ("closed: resume", at("closed", (D, N, N), 1), "resume", None, [1, 2]), ("paused: resume", at("paused", (D, N, N), 1), "resume", None, [1, 2]),
            ("cut off by a crash: resume", at("", (D, N, N), 1), "resume", None, [1, 2]),
            ("one failed and the rest ran on, stopped later: resume leaves it", at("stopped", **mixed), "resume", None, [3, 4]), ("the same: again is the failed one", at("stopped", **mixed), "again", None, [1]),
            ("the same: skip", at("stopped", **mixed), "skip", None, [4]), ("two failed, the second broke it off: again", at(state=(F, D, F, N, N)), "again", None, [0, 2]),
            ("ran to its end with two failed: again", at(**ENDED), "again", None, [1, 3]), ("the same: resume is those two", at(**ENDED), "resume", None, [1, 3]), ("the same: over", at(**ENDED), "over", None, [0, 1, 2, 3, 4]),
            ("the same: from step 2", at(**ENDED), "from", 1, [1, 2, 3, 4]), ("done steps after it are not done twice", at("stopped", (D, F, D, D, N), 1), "resume", None, [1, 4]),
            ("the last one failed: skip leaves nothing", at(state=(D, D, D, D, F), n=4), "skip", None, []), ("the last one failed: resume", at(state=(D, D, D, D, F), n=4), "resume", None, [4]),
            ("a single step", at(state=(F,), n=0), "resume", None, [0]), ("over when all is done", at(**ALL), "over", None, [0, 1, 2, 3, 4]), ("he left some out before it: over does them", at(state=(S, D, F), n=2), "over", None, [0, 1, 2])):
        before = copy.deepcopy(run)
        got = course.plan(run, act, step)
        ok(name, got == good and run == before, got)
    for name, run, act, step, good in (("nothing left", at(**ALL), "resume", None, "nothing left"), ("nothing failed", at(**ALL), "again", None, "Nothing went wrong"), ("nothing to skip", at(**ENDED), "skip", None, "nothing to skip"),
                                       ("no such step", at(), "from", 9, "only 5 steps"), ("no such step to try", at(), "again", 5, "only 5 steps"), ("a step below the first", at(), "from", -1, "only 5 steps"), ("a step that is no number", at(), "from", "2", "only 5 steps"),
                                       ("from where", at(), "from", None, "Which step"), ("skip one that is done", at(), "skip", 0, "done already"), ("skip one twice", at(state=(D, D, F, S, N)), "skip", 3, "left out already"),
                                       ("no run", None, "resume", None, "no routine"), ("an act nobody knows", at(), "dance", None, "do not know")):
        got = refused(course.plan, run, act, step)
        ok(name + ": a sentence", got and good in got and got.endswith((".", "?")), got)


def test_taking():
    run = at(); todo = course.take(run, "skip")
    ok("skip is noted", todo == [3, 4] and run["state"] == [D, D, S, N, N] and run["at"] == 3 and run["how"] == "", run)
    run = at(); todo = course.take(run, "resume")
    ok("resume: what failed is open again", todo == [2, 3, 4] and run["state"] == [D, D, N, N, N] and run["why"] == "")
    run = at(); todo = course.take(run, "from", 4)
    ok("from: what is passed over is skipped", todo == [4] and run["state"] == [D, D, S, S, N] and run["at"] == 4)
    run = at(**ENDED); course.take(run, "over")
    ok("over: nothing is done yet", run["state"] == [N] * 5 and run["at"] == 0)
    run = at(state=(D, D, D, D, F), n=4); todo = course.take(run, "skip")
    ok("skipping the last one ends it", todo == [] and run["how"] == "finished" and not course.open(run) and run["state"][4] == S)
    run = at("stopped", (D, F, D, N, N), 3)
    for n in course.take(run, "again"): course.mark(run, n, D)
    course.stop(run, 1, "finished")
    ok("only one step was done again: the rest waits", run["how"] == "paused" and run["at"] == 3 and says(run, "go on") == dict(act="resume") and course.plan(run, "resume") == [3, 4], run)
    run = at(ago=3000); course.take(run, "resume"); ok("and its time starts again", time.time() - run["when"] < 5)
    was = at(); run = copy.deepcopy(was); refused(course.take, run, "from", 77); ok("what cannot be done changes nothing", run == was)


def test_random():
    """Every order of what he and the program may do, against a plain account of what was done. A step that is done is only done again if he asks for that one, or for all from there."""
    dice, wrong, runs = random.Random(7), {}, 0
    for turn in range(4000):
        size = dice.randint(1, 6)
        run, truth, log = course.new("x", ["step"] * size), [N] * size, []
        todo, act, step = list(range(size)), "over", None
        def note(what):
            wrong.setdefault(what, (truth[:], run["state"], run["at"], run["how"], log[-6:]))
        for _ in range(8):
            runs += 1
            ended = "finished"
            for i in todo:
                if dice.random() < .1:
                    course.stop(run, i, ended := dice.choice(["paused", "stopped", "closed"])); break
                if truth[i] == D:
                    note(f"{act} did a done step again")
                course.mark(run, i, N)
                if dice.random() < .1:                  # he stopped it in the middle, or the PC went off
                    ended = "cut"
                    if dice.random() < .5: course.stop(run, i, "stopped")
                    break
                if dice.random() < .7:
                    course.mark(run, i, D); truth[i] = D
                    if dice.random() < .05: ended = "cut"; break
                    if dice.random() < .05: course.stop(run, i, "stopped"); ended = "cut"; break
                else:
                    course.mark(run, i, F, "no"); truth[i] = F
                    if dice.random() < .5: course.stop(run, i, ended := dice.choice(["failed", "late"]), "no"); break
            if ended == "finished" and todo: course.stop(run, size - 1, "finished")
            run = json.loads(json.dumps(run))
            log.append((act, step, todo, ended))
            s = course.look(run)
            if s["state"] != truth and [(a, b) for a, b in zip(s["state"], truth) if a != b and (a, b) != (N, F)]: note("the run and what was done differ")
            if N in truth and s["how"] == "finished": note("finished, and a step had no turn")
            if set(truth) <= {D, S} and course.open(run): note("open, and nothing is left")
            act, step = dice.choice(["resume", "resume", "skip", "skip", "again", "again", "from", "over"]), None
            if act == "from" or act in ("skip", "again") and dice.random() < .4: step = dice.randrange(size)
            was = copy.deepcopy(run)
            try: todo = course.take(run, act, step)
            except ValueError:
                if run != was: note("refused, and changed")
                if act == "resume" and set(truth) & {N, F}: note("resume refused, and something is left")
                if act == "skip" and N in truth and step is None: note("skip refused, and something is left")
                todo = []; continue
            if len(set(todo)) != len(todo): note("one step twice")
            if act in ("resume", "skip"):
                if any(truth[i] in (D, S) for i in todo): note(f"{act} plans a done one")
                gone = [step if step is not None else s["at"]] if act == "skip" else []
                if any(x == N and i not in todo + gone for i, x in enumerate(truth)): note(f"{act} loses one that had no turn")
                if s["at"] not in todo + gone and s["how"] != "finished" and truth[s["at"]] in (N, F): note(f"{act} loses the one it stopped at")
                for i in gone: truth[i] = S
            if act == "again" and step is None and any(truth[i] in (D, S) for i in todo): note("again plans a done one")
            if act == "from":
                for i in range(step):
                    if truth[i] in (N, F): truth[i] = S
            for i in todo: truth[i] = N
    ok(f"{runs} runs in any order", not wrong, wrong)
    run = at(); course.take(run, "again", 0); course.mark(run, 0, D); course.stop(run, 0, "finished")
    ok("a step done again: the one it broke off at still waits", course.plan(run, "resume") == [2, 3, 4], run)
    run = at("stopped", (D, N, N, N, N), 1); course.take(run, "again", 4); course.stop(run, 4, "stopped")
    ok("a later one done first and stopped: go on and skip keep the others", course.plan(run, "resume") == [4, 1, 2, 3] and course.plan(run, "skip") == [1, 2, 3], run)
    ok("the next step, with a done one behind it: that one stays done", says(run := at(state=(D, F, D, D, N), n=1), "go on with the next step") == dict(act="skip") and course.plan(run, "skip") == [4])
    run = at(state=(None, D, F, N, N)); course.take(run, "skip"); [course.mark(run, i, D) for i in (3, 4)]; course.stop(run, 4, "finished")
    ok("a lost state before it: never done again", run["how"] == "finished" and refused(course.plan, run, "resume"), run)


def test_damaged():
    good = at()
    junk = [None, [], "x", 5, True, {}, dict(steps=[]), dict(steps="open OBS", state=["done"], at=0), dict(steps=[1, 2], state=["", ""]), dict(steps=[None], at=0), dict(steps=["a", " "], at=1), dict(steps=["a", "b"]), dict(steps={"0": "a"}, at=0),
            dict(steps=["a", "b"], state="done", at="1"), dict(steps=["a", "b"], state=["done"], at=None)]
    ok("what says too little is no run", all(course.look(x) is None and not course.open(x) and course.left(x) == [] and says(x, "go on") is None and course.can(x) == [] and course.tell(x) for x in junk))
    ok("and every plan of it is refused in words", all(refused(course.plan, x, a) for x in junk for a in ("resume", "skip", "again", "over", "from")))
    odd = [None, "", "x", -1, 0, 3, 99, 2.5, 1e400, float("nan"), 10 ** 400, True, [], {}, ["done"], ["done"] * 99, [None, 1, {}, [], "later"], "finished", {"a": [1]}]
    bad = 0
    for field in good:
        for value in odd:
            for going in (False, True):
                run = dict(copy.deepcopy(good), **{field: value})
                try:
                    for do in (lambda: course.open(run), lambda: course.left(run), lambda: course.tell(run, going), lambda: course.can(run, going)): do()
                    for text in ("go on", "carry on with stream mode", "where did you stop", "try step three again", "skip the twitch step", "go on with the routine from step two"): says(run, text, going)
                    for act in ("resume", "skip", "again", "over", "from"):
                        refused(course.plan, run, act, 1); refused(course.take, copy.deepcopy(run), act)
                    course.mark(run, 1, D); course.mark(run, 77, D); course.stop(run, 88, "failed", None); json.dumps(run)
                except Exception as e:
                    bad += 1; print("    ", field, repr(value)[:30], repr(e)[:150])
    ok("nothing in any field breaks anything", not bad, bad)
    for field in good:
        run = dict(good); del run[field]
        ok(f"without {field}: no crash", isinstance(course.tell(run), str) and says(run, "go on") in (None, dict(act="resume")))
    ok("where it stopped is lost: found from what is done", course.plan(dict(good, at=None), "resume") == [2, 3, 4])
    ok("what is done is lost: nothing before it is done again", course.plan(dict(good, state=None), "resume") == [2, 3, 4])
    ok("too few states: the others are open", course.plan(dict(good, state=[D, D, F]), "resume") == [2, 3, 4])
    ok("a time that is none, or from tomorrow: closed", not any(course.open(dict(good, when=x)) for x in (None, "now", 0, True, float("nan"), 10 ** 400, time.time() + 9999)))
    run = dict(good, colour="red"); course.mark(run, 2, D); ok("what a newer version wrote stays", run["colour"] == "red")


def test_says():
    want(at(), """
        resume: go on | Go on, please. | carry on | continue | keep going | resume | Okay, go on | yes, go on | can you continue | go on with it | carry on with the rest | continue where you left off | pick up where you stopped | go on from there | do the rest | pick it up again
        resume: try again | Try it again, please | try that again | retry | give it another try | try once more | okay try that one again now | have another go
        skip: skip it | skip that | just skip it | skip this one | skip it and go on | go on without it | leave it out and carry on
        skip: go on no wait skip it | go on, no wait, skip it | continue, I mean skip it
        over: start over | start again | start from the beginning | from the top | start it all over | start everything from scratch | do it all again
        where: where did you stop | what is left | what's left to do | where were we | how far did you get | why did you stop | what went wrong
        forget: forget that run | forget the rest | don't go on
        again: try the ones that failed again | redo what failed
        from 5: skip to the last step | jump to step five
        from 2: go back to step two
        skip: go on with the next step | never mind that one, do the next step | skip that and move on to the next one
        over: start the whole thing again from the beginning | start the whole thing over | do everything again from the top
        from 3: go from step two, no wait, step three | go from step two, sorry, three
        where: what still needs doing
        forget: don't bother with the rest
        resume: have another try | give that one more shot please | hmm, try it once more | wait, go on | go on right now | continue where it broke off
        resume: okay it should work now, try again | Twitch is up now, go ahead and carry on | that works now so try it again | it is fixed now, go on | the twitch step should be ready now, try again
        skip: leave it, go to the next step | skip that and go to the next step | skip it and do the rest | leave it out and do the rest
        skip 3: forget about Twitch, just move on to the next step | skip Twitch and do the rest | skip the Twitch step and do the rest
        skip 4: skip Discord and go on with the rest | leave out step four and go on
        over: do it all over again from step one | from step one | from the top please, the whole routine
        from 4: jump to step four and go on from there | skip ahead to the Discord step and carry on from there | jump to step four of the routine and do the rest
        forget: I'll do the rest myself | never mind, I'll do the rest by hand | leave the routine, I'll do the rest myself
        where: which steps are still open | which steps are missing
    """)
    want(at(ago=3600), "resume: let's finish off stream mode | continue stream mode where it broke off | finish up the routine | give stream mode one more try\nwhere: did stream mode get all the way through | did the routine make it through\nover: from the top, the whole routine", kind="hours later: ")
    old = """
        resume: carry on with stream mode | go on with the routine | resume the routine | continue stream mode | Finish stream mode, please | finish the routine | do the rest of stream mode | pick stream mode up again | carry on with the stream mode routine | go ahead with stream mode | continue where you left off with stream mode
        resume: try stream mode again | retry the routine | try step three again | redo the twitch step | try that step again
        from 3: go on from step three | go on from step 3 | continue with the third step | carry on from the Twitch step | go on with step number three | start again from step three | go on with step 3 of stream mode | run stream mode from step three | carry on with the routine from step three
        from 2: go on with the recording step | continue from the recording step | go on from step two | go on from step to | start with the 2nd step
        from 4: go on from step for | carry on from the step with Discord | carry on with the mute step | start stream mode from the step where you mute discord
        from 5: go on with the last step | go on from step five | go on from step three, I mean step five of the routine
        resume: can you finish the routine from before
        where: what still needs doing in stream mode
        forget: never mind the routine, forget it | don't bother finishing stream mode | never mind stream mode
        skip 3: skip step three | skip the twitch step | leave out step three | leave the Twitch step out | go on without step three | skip that step and go on
        skip 4: skip step four of the routine | go on with stream mode without step four
        again 1: do step one again | try the obs step once more | redo only step one
        again 3: redo only step three | only retry step three | try only step three again | redo just the Twitch step | only redo that step | just try only step three of stream mode again
        over: start stream mode over | start the routine from the beginning | restart the routine | run stream mode again | do the whole routine again | start over with stream mode
        where: where did stream mode stop | which step failed | at which step did you stop | how many steps are left | what's left of stream mode | how far did you get with the routine | did the routine finish | which steps are left | why did the routine stop
        forget: forget that run | forget the rest of stream mode | don't finish the routine | drop the last run of stream mode
    """
    want(at(), old); want(at(ago=11 * 3600), old, kind="hours later: ")
    want(at(**ENDED), "again: try again | try the failed ones again | try stream mode again\nresume: carry on with stream mode\nagain 2: try step two again\nover: start over\nwhere: what failed", kind="ran to its end: ")
    want(at(**ALL, ago=3600), "over: run stream mode again | start the routine over\nwhere: did stream mode finish\nagain 2: do step two of the routine again\nfrom 2: start stream mode from step two", kind="all done: ")
    want(at(name="focus", ago=3600), "resume: carry on with focus | resume the focus routine | continue my focus routine", kind="one word: ")
    want(at(name="Music", ago=3600), "resume: carry on with the music routine\nover: start the music routine over", kind="music: ")
    want(at(name="", ago=3600), "resume: go on with the routine\nfrom 3: go on from step three", kind="no name: ")
    want(at(name="send update", what="Sam", ago=3600), "resume: carry on with send update to Sam | carry on with send update", kind="with a blank: ")
    want(at(name="Écran matinal", ago=3600), "resume: carry on with écran matinal", kind="accents: ")
    want(at(name="recording", ago=3600), "from 2: go on with the recording step", kind="a step named like it: ")
    want(at(), "from 9: go on from step nine", kind="no such step, so he is told: ")


SHORT = "go on | continue | skip it | try again | start over | resume | keep going | where did you stop | what's left | what went wrong | from the top | go back to step two | jump to step four | carry on | retry | start again | do the rest | which step is next | forget the rest"
NEVER = """the printer works now, try again | the video is back now, continue | Discord is up now, try again | it should work now | it works now, start over | it works now, open Spotify | it should work now, try again tomorrow | skip OBS and do the rest | skip the song and do the rest | skip the ad and move on to the next step | skip Twitch
leave it, go to the next song | leave it and go to the next one | forget about Twitch | forget about Twitch, open YouTube | go to the next step | move on to the next step | one more shot | have another drink | give Priya another try | jump to step four on the page and go on | wait | wait for step three | I'll do the dishes myself | leave the routine | drop the routine, I don't need it any more
from the top of the page | from step one to step three | which files are still open | did the download get all the way through | continue the video where it broke off | finish off the letter | finish up
play | pause | next | skip | stop | restart | restart it | restart the computer | restart Discord | go back | go ahead | yes | again | skip this song | skip the ad | skip the intro | skip to the next song | next one | next step | what's the next step | go on to the next page | continue reading | keep reading
go on YouTube | go on Twitch | go on with the music | resume the video | resume the download | continue the video | carry on with the letter | carry on with work mode | resume work mode | start over with a new document | start the timer again | start a new recording | start stream mode | run the routine | start stream mode in ten minutes
try again tomorrow | try again with Firefox | try it in Chrome | skip it if it is long | go on and open Spotify | continue and then close Chrome | carry on writing the report | what is left in the fridge | what's left on my calendar today | how long is left | where did you stop the car | where is stream mode
forget it | forget stream mode | forget the routine | delete the routine | forget what I said | never mind | leave it | drop it | cancel it | cancel stream mode | rename the routine | add mute Discord to stream mode | change step three to open Firefox | remove step three | read step three | what is step three | go to step three | click step 3 | repeat step three
swap step two and three | when I say go on open Twitch | write go on | type continue | click continue | press skip | press try again | click on try again | say go on | the step after that | go on from step three on the page | go on with the green step | go on with the open step | don't skip it | don't try again | tell Sam to go on | do step three | step three | skip step three of the guide
go on from step | go on from step zero | skip the routine check in my calendar | what did I do wrong | what does continue mean | how do I go on | should I continue | did you continue | resume Discord | finish my homework | the routine | stream mode | pause stream mode | pause the routine | pause | mute it
go from step two to the next page | go from here | go on from step two, no wait | skip step two, not step three of the guide | go on from step two no more | never mind that | never mind the music | don't bother | don't bother with the music | do the next step | never mind that one, do the next song | hold on | start the whole thing | pause the video there"""


def test_leaves():
    for text in NEVER.replace("\n", " | ").split(" | "):
        got = says(at(), text); ok(f"{text!r} is left alone", got is None, got)
    for text in SHORT.split(" | "):
        for name, run in (("nothing stopped", None), ("eleven minutes later", at(ago=660)), ("all done", at(**ALL))):
            if name == "all done" and "to step" in text: continue           # he names a step, and it was a minute ago
            got = says(run, text); ok(f"{name}: {text!r} is left alone", got is None, got)
    for text in ("go on", "skip it", "continue", "keep going", "skip step two", "do the rest"):
        ok(f"ran to its end, one failed: {text!r} is left alone", says(at(**ENDED), text) is None)
    for text in ("carry on with stream mode", "go on from step three", "start the routine over", "forget that run", "which step failed"):
        ok(f"thirteen hours later: {text!r} is left alone", says(at(ago=13 * 3600), text) is None); ok(f"no run at all: {text!r} is left alone", says(None, text) is None)
    for text in ("go on from step nine", "do step two again"):
        ok(f"hours later, and no such step or all done: {text!r}", says(at(ago=3600) if "nine" in text else at(**ALL, ago=3600), text) is None)
    for name, text in (("music", "go on with the music"), ("music", "resume music"), ("discord", "restart discord"), ("discord", "resume discord"), ("recording", "carry on with the recording"), ("the video", "continue the video"), ("work call", "go on with the work call")):
        got = says(at(name=name), text); ok(f"a routine called {name}: {text!r} is left alone", got is None, got)
    ok("the last step: of all, or the one just now?", says(at(), "try the last step again") is None and says(at(state=(D, D, D, D, F), n=4), "try the last step again") == dict(act="resume"))
    ok("the next step after one that was stopped: which?", says(at("stopped", (D, N, N), 1), "go on with the next step") is None and says(at("paused", (D, N, N), 1), "go on with the next step") == dict(act="resume"))


def test_going():
    run = at("", (D, D, N, N, N), 2, why="")
    want(run, """
        pause: pause the routine | pause stream mode | stop the routine | hold the routine for a moment | stop after this step | pause after this step | pause stream mode after this step | forget the rest | cancel the rest of the routine
        pause: end the routine | cancel the routine | quit the routine | abort the routine | please end stream mode now | stop stream mode | cancel stream mode | quit | end it
        pause: hold on, pause stream mode for a sec | can you pause the routine there please | pause the routine for a bit | wait, hold the routine there | wait after this step | I'll do the rest myself
        where: where is this | x""".replace("where: where is this | x", "where: which step are you on | what step is this | what's left | how far are you | how far is stream mode | how many steps are left | is the routine done | which step is running right now | which step is it on") + """
        skip 3: skip this step
        skip 4: skip step four | skip the discord step | leave out the next step
    """, True, "going: ")
    for text in ("pause", "stop the music", "go on", "continue", "skip it", "skip", "try again", "start over", "resume", "carry on with stream mode", "start stream mode over", "forget that thing", "hold on", "wait", "pause the video", "start the routine", "try step two again", "go on from step two"):
        got = says(run, text, True); ok(f"going: {text!r} is left alone", got is None, got)


def test_telling():
    for run, going, good in (
            (at(), False, "Stream mode stopped at step 3 of 5, open Twitch in Chrome: Twitch did not load. Say try again, skip it, or start over."),
            (at(ago=3600), False, "Stream mode stopped at step 3 of 5, open Twitch in Chrome: Twitch did not load. Say go on with stream mode, skip step 3, or start stream mode over."),
            (at("stopped", (D, N, N), 1, why=""), False, "Stream mode stopped at step 2 of 3, start the recording. Say go on, skip it, or start over."),
            (at("late", why=""), False, "Stream mode stopped at step 3 of 5, open Twitch in Chrome: it took too long. Say try again, skip it, or start over."),
            (at("paused", (D, N, N), 1, why=""), False, "Stream mode is paused before step 2 of 3, start the recording. Say go on, skip it, or start over."),
            (at("closed", (D, N, N), 1, why=""), False, "Stream mode was at step 2 of 3, start the recording, when I was closed. Have a look whether that is done. Say go on, skip it, or start over."),
            (at("stopped", (D, F, D, N, N), 3, why=""), False, "Stream mode stopped at step 4 of 5, mute Discord. Step 2, start the recording did not work. Say go on, skip it, or start over."),
            (at("finished", (D, F, D), 2, why="OBS was busy"), False, "Stream mode is through, but step 2, start the recording, did not work: OBS was busy. Say try again, or start over."),
            (at(**ENDED, ago=3600), False, "Stream mode is through, but 2 of 5 steps did not work: step 2, start the recording; step 4, mute Discord. Say try stream mode again."),
            (at(**ALL), False, "Stream mode is done, all 5 steps."), (at("finished", (D, S, D), 2), False, "Stream mode is done, 2 of 3 steps. 1 left out."),
            (at("", (D, D, N, N, N), 2), True, "Stream mode is at step 3 of 5, open Twitch in Chrome. 2 more after it."), (at("", (D, N), 1), True, "Stream mode is at step 2 of 2, start the recording. That is the last one."),
            (at(ago=99999), False, "Stream mode stopped at step 3 of 5, open Twitch in Chrome: Twitch did not load.")):
        got = course.tell(run, going); ok(good[:68], got == good, got)
    wrong = []
    for name in ("stream mode", "", "focus", "music", "the gym", "my work call", "Morning routine", "routine", "Step two", "go on", "C++", "clean up", "x " * 40, "écran matinal"):
        for ago in (60, 3600):
            for run in (at(name=name, ago=ago), at("paused", (D, N, N), 1, ago, name), at("closed", (N, N), 0, ago, name), at(**ENDED, name=name, ago=ago)):
                offers = course.tell(run).rsplit(" Say ", 1)[1].rstrip(".").replace(", or ", ", ").split(", ")
                wrong += [(name, ago, x) for x in offers if not (got := says(run, x)) or refused(course.plan, run, got["act"], got.get("step"))]
    ok("whatever it offers is understood and can be done", not wrong, wrong[:6])
    ok("long words are cut", len(course.tell(at(name="n" * 999, why="w " * 999, steps=["s" * 999] * 5))) < 600)


def test_cost():
    run, worst = at(), (0, "")
    for text in ("go on " * 200, "skip " * 60, "please " * 60, "step " * 80, "go on with " + "the step " * 40, "stream mode " * 33, "do " + "a " * 190, "routine " * 50, "skip the " + "x" * 380 + " step", "word " * 1000):
        t = time.perf_counter(); says(run, text); says(at(name="a a a a a a", what="a a a a"), text); worst = max(worst, (time.perf_counter() - t, text[:20]))
    ok("long sentences cost nothing", worst[0] < .05, worst)


for name in "writing plans taking random damaged says leaves going telling cost".split():
    if not PARTS or name in PARTS:
        print(f"-- {name}")
        try: globals()["test_" + name]()
        except Exception: import traceback; traceback.print_exc(); ok(name + " ran to its end", False)
print(f"{count[0]}/{count[1]}")
sys.exit(count[0] != count[1])
