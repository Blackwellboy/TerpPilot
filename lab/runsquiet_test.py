"""Ordinary requests stay ordinary: what habits.py must leave alone since it knows runs, lessons, changes and long requests, whatever is going on.
The sentences are the telling ones of 46,000 from the tests, guides and practice files that were compared with the version before.

    python lab/runsquiet_test.py
"""
from here import ROOT, SCRATCH
import shutil, sys, time
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
from types import SimpleNamespace as Thing
import course
from habits import Habits

HOME, count = Path(SCRATCH + "/runsquiet"), [0, 0]
shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)
STEPS = ["open OBS", "start the recording", "open Twitch", "mute Discord"]
NAMES = ["stream mode", "morning check", "music", "start recording", "notes"]


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name:70}", note)


class Host:
    def __init__(self, name): self.data, self.said, self.desktop, self.addons = HOME / name, "", None, {}; self.data.mkdir()
    def push(self, **d): pass
    def say(self, text, exact=False): pass
    def log(self, kind, **d): pass
    def approve(self, what, item=""): return True


def begin(name, how=""):
    """Five routines, and stream mode stopped a minute ago at step three, or is there now."""
    h = Habits(Host(name)); h.state["routines"] = {n: dict(steps=list(STEPS)) for n in NAMES}; h.names = {n: n for n in NAMES}
    if how:
        run = h.state["course"] = course.new("stream mode", STEPS)
        course.mark(run, 0, "done"); course.mark(run, 1, "done")
        if how == "going": h.running.add("stream mode")
        else: course.stop(run, 2, how, "Twitch did not load."); run["when"] -= 60
    return h


def lesson(name, asks=False):
    h = begin(name); h.lesson.begin("" if asks else "Show"); h.lesson.note("open OBS")
    if asks: h.lesson.do(dict(act="done"))
    return h


def got(h, text):
    step = h.quick(text)
    return step and (step.get("how") or step.get("edit", {}).get("act") or step["act"])


def quiet(name, h, sentences):
    bad = {x: got(h, x) for x in sentences.split("|") if got(h, x)}
    ok(name, not bad, bad or "")


def means(name, h, **sentences):
    bad = {x: got(h, x) for want, some in sentences.items() for x in some.split("|") if got(h, x) != want}
    ok(name, not bad, bad or "")


def other(h, text="pause the music"):
    """He asked for something else in the meantime."""
    h.noted(text, dict(status="done", steps=[dict(do="pc")]))


# ---- whatever is going on
ANY = ("what's in my notes|read my notes|show my notes|open notes|add buy milk to my notes|copy music to my phone|change the music to jazz|describe the music|play the next song|skip|next|pause|pause the music|resume the music|continue the music|resume recording|stop the recording|"
       "resume the stream|restart the stream|go to step two|open the first one|play the second one|open Chrome and play some music|write: first we open the door, then we go in, and finally we sit down|"
       "when I get a mail from Sam, open it, then read it to me and then close it|how do I open a jar, then clean it, and finally close it|what is the last step of this recipe|the routine check at the doctor is on Monday")
for how in ("nothing", "failed", "paused", "stopped", "going"):
    quiet(f"ordinary requests, {how}", begin("any " + how, how if how != "nothing" else ""), ANY)
quiet("ordinary requests in a lesson", lesson("any lesson"), ANY + "|never mind|cancel|forget it|go on|skip it|try again|save it as budget|it's called wonderwall|call it Fido|one more|undo that")
quiet("nothing stopped, nothing taught: these are for others", begin("bare"), "go on|continue|resume|keep going|skip it|skip that|try again|retry|start over|do the rest|where were we|what's left|what went wrong|why did it stop|done|I'm done|that's it|ignore that|that was wrong|scratch that|"
      "remove step two|delete the last step|what are the steps|how many steps are there|don't save it|the second one|three")
means("just after it stopped they are for the run", begin("fresh", "failed"), resume="go on|continue|resume|try again|do the rest", skip="skip it", over="start over", where="where were we|what went wrong")
means("in a lesson they are for the lesson", lesson("mine"), done="done|that's it|I'm done", undo="ignore that|that was wrong", told="what are the steps")

# ---- he has turned to something else
h = begin("since", "failed"); other(h)
quiet("something else since the run: again and skip are about that", h, "try again|retry|skip it|start over|do the rest|where were we|what went wrong|go back to step one|don't continue")
quiet("he paused the music since: resume and continue are the music", h, "resume|resume it|continue|continue it|keep going")
means("and with words for the run it still goes on", h, resume="go on|go on with stream mode|continue where you stopped")
h = begin("which"); h.which = dict(act="which", name="stream mode", choices=[0, 2], edits=[dict(act="remove", name="stream mode", step=n) for n in (0, 2)], say="Which one do you mean: step 1, open OBS, or step 3, open Twitch?"), time.time()
means("which one? is answered", h, remove="the second one|step three"); other(h, "search YouTube for cats")
quiet("and not any more after a search: the second one is a result", h, "the second one|the last one|open Twitch|three")
h = begin("lately"); h.lately = "stream mode", time.time(); other(h, "open the pancake recipe")
quiet("a routine ran, and now he is in a document: its steps are no routine", h, "remove step two|delete the last step|swap the first and second step")

# ---- a guide or a video that waits for him is asked after habits.py
for part in ("guide", "follow"):
    h = begin("beside " + part, "failed"); other(h, "show me how to export this"); h.host.addons[part] = Thing(going=lambda: True)
    quiet(f"{part} waits for him: these go to it", h, "go on|continue|keep going|skip it|do the rest|start over")
    means("his routine by its name still goes on", h, resume="go on with stream mode")
    h = lesson("taught beside " + part); h.host.addons[part] = Thing(going=lambda: True)
    quiet(f"done is for the {part}, and the lesson stays open", h, "done|I'm done|that's done")
    means("and ends with a word for it", h, done="save the routine")

# ---- a lesson
h = lesson("asks", True)
means("what should I call it?", h, done="podcast setup|movie night|call it Fido", drop="never mind|cancel", more="one more")
quiet("a request is no name", h, "read my notes|take notes|Call Priya|Write to Anna|Turn Bluetooth on|sum this up|read the article|save order|please empty the recycle bin|please free up some space|make the text shorter|the other window|help me|change music to lofi|note: buy milk")
h = lesson("said")
quiet("a name is about somebody else", h, "its name is Theo|the name is Theo")
quiet("a step stool is no step", h, "add a step stool to my shopping list|note down a step counter idea")
quiet("a second lesson does not throw away the first", h, "new routine|start a new routine|make a macro")
quiet("a macro in Excel is Excel's", begin("excel"), "make a macro|create a new macro|make a new macro called Totals|add a macro")
print(f"{count[0]}/{count[1]}"); sys.exit(count[0] != count[1])
