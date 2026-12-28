"""One run of a routine, and picking it up again: "go on", "skip it", "try step three again", "where did you stop".

A run is a plain dict that is kept in a file, so it is still there after a restart:

    name, what      which routine, and what its blanks were filled with. No name: one long request, done step by step
    steps, state    the words of each step, and what became of it: "done", "failed", "skipped", or "" for not yet
    at              the step it stopped at, or is at now
    how, why        failed, stopped, late, paused, closed or finished, and the reason in words. how is "" while it runs, and still "" if the program ended in the middle
    when            when something last happened to it

    new, mark, stop         write it down as it goes
    left, open, can         what is still to do, and what he may do with it
    plan, take              which steps to do now. take also notes on the run what plan only says
    quick(said, run, going) what he wants with it, or None
    tell(run, going)        where it stands, to be said aloud

The file may be old or damaged, so nothing here trusts it. A run that says too little about what was done is no run: a message must not be sent twice.
"""
import math
import re
import time

import tongue
import when
import words

LONG, SOON = 12 * 3600, 600     # seconds a run may be picked up, and how long "go on" alone can only mean the run
HOWS = ("failed", "stopped", "late", "paused", "closed", "finished")
OPEN = ("", "failed")


# ---- writing it down -------------------------------------------------------
def new(name, steps, what=""):
    steps = [str(x) for x in steps]
    return dict(name=str(name or ""), what=what, steps=steps, state=[""] * len(steps), at=0, why="", how="", when=time.time())


def look(run):
    """A sound copy of it, or None if that cannot be made of it."""
    if not isinstance(run, dict):
        return None
    steps, state, at, since = (run.get(x) for x in ("steps", "state", "at", "when"))
    if not isinstance(steps, list) or not steps or not all(isinstance(x, str) and x.strip() for x in steps):
        return None
    n, whole = len(steps), isinstance(state, list)
    here = type(at) is int and 0 <= at < n
    if not here and not (whole and len(state) == n):
        return None                             # nobody knows any more how far it got
    state = [x if isinstance(x, str) and x in ("", "done", "failed", "skipped") else None for x in (state if whole else [])][:n]
    state += [None] * (n - len(state))
    if not here and None in state:
        return None
    state = ["done" if x is None and i < at else x or "" for i, x in enumerate(state)]        # one before it that is lost had its turn: better left out than done twice
    text = lambda x: run[x] if isinstance(run.get(x), str) else ""
    at, how = at if here else 0, text("how") if text("how") in HOWS else ""
    if not here or how != "finished" and state[at] not in OPEN:         # it was between two steps
        at = onward(state, at) if here else next((i for i in range(n) if state[i] in OPEN), n - 1)
    return dict(run, name=text("name"), what=run.get("what") or "", steps=list(steps), state=state, at=at, why=text("why"), how=how,
                when=since if type(since) in (int, float) and 0 <= since < 1e11 else 0)


def onward(state, n):
    """Step n has had its turn: which one is next. One that waits before it counts too, he may have had a later one done first."""
    waits = [i for i, x in enumerate(state) if not x]
    return next((i for i in waits if i > n), waits[0] if waits else next((i for i in range(n, len(state)) if state[i] == "failed"), n))


def mark(run, n, state, why=""):
    """Step n is over, or with "" it begins now."""
    s = look(run)
    if not s or not 0 <= n < len(s["steps"]):
        return
    s["state"][n] = state
    s.update(at=onward(s["state"], n) if state in ("done", "skipped") else n, when=time.time())
    if why or "failed" not in s["state"]:
        s["why"] = str(why or "")
    run.update(s)


def stop(run, n, how, why=""):
    """It does not go on for now, or it is through. n: the step it was at, or for paused the next one."""
    s = look(run)
    if not s:
        return
    n = min(max(n, 0), len(s["steps"]) - 1)
    if how in ("failed", "late") and s["state"][n] in OPEN:
        s["state"][n] = "failed"
    if how == "finished" and "" in s["state"]:                  # he had only one step done again, and there are others
        n, how = s["state"].index(""), "paused"
    elif how != "finished" and not set(s["state"]) & set(OPEN):
        how = "finished"
    s.update(at=n, how=how, why=str(why or (s["why"] if how in ("failed", "late", "finished") else "")), when=time.time())
    run.update(s)


# ---- what is still to do ---------------------------------------------------
def left(run):
    """The steps that had no turn yet. One that failed is not among them."""
    s = look(run)
    return [i for i, x in enumerate(s["state"]) if not x] if s else []


def failed(s):
    return [i for i, x in enumerate(s["state"]) if x == "failed"]


def age(s, now=None):
    old = (time.time() if now is None else now) - s["when"]
    return max(old, 0) if old > -60 else math.inf               # from tomorrow: the clock was wrong then or is now


def fresh(run, now=None):
    s = look(run)
    return bool(s and age(s, now) < LONG)


def open(run, now=None):
    s = look(run)
    return bool(s and set(s["state"]) & set(OPEN) and age(s, now) < LONG)


def rest(s):
    """What "go on" does: from where it stands, then those before it that had no turn. Nothing if it ran to its end."""
    at, state = s["at"], s["state"]
    return [i for i in range(at, len(state)) if state[i] in OPEN] + [i for i in range(at) if not state[i]] if s["how"] != "finished" else []


def plan(run, act, step=None):
    """The steps to do for this. [] after skipping the last one: then it is through."""
    s = look(run)
    if not s:
        raise ValueError("There is no routine to go on with.")
    n, at, who, some = len(s["steps"]), s["at"], title(s), rest(s)
    if step is not None and (type(step) is not int or not 0 <= step < n):
        raise ValueError(f"{who} has only {n} step{'s' * (n > 1)}.")
    if act == "over":
        return list(range(n))
    if act == "from":
        if step is None:
            raise ValueError("Which step should I start from?")
        return list(range(step, n))
    if act == "again":
        if some := failed(s) or some[:1] if step is None else [step]:
            return some
        raise ValueError(f"Nothing went wrong in {label(s)}, so there is nothing to try again.")
    if act == "resume":
        if some := some or [i for i, x in enumerate(s["state"]) if x in OPEN]:
            return some
        raise ValueError(f"{who} is done, there is nothing left to do.")
    if act == "skip":
        if not some:
            raise ValueError(f"{who} ran to its end, so there is nothing to skip.")
        if step is not None and s["state"][step] in ("done", "skipped"):
            raise ValueError(f"Step {step + 1} is {'done already' if s['state'][step] == 'done' else 'left out already'}.")
        return [i for i in some if i != (at if step is None else step)]
    raise ValueError("I do not know how to do that with a routine.")


def take(run, act, step=None):
    """The steps to do, and the run made ready for them: what he passes over counts as skipped, and what is done again as not done."""
    todo, s = plan(run, act, step), look(run)
    over = [s["at"] if step is None else step] if act == "skip" else range(step) if act == "from" else ()
    for i in over:
        if s["state"][i] in OPEN:
            s["state"][i] = "skipped"
    if act == "again" and s["at"] in rest(s) and s["at"] not in todo:
        s["state"][s["at"]] = ""                # the one it broke off at still waits, and "go on" comes back to it
    for i in todo:
        s["state"][i] = ""
    s.update(at=todo[0] if todo else len(s["steps"]) - 1, how="" if todo else "finished", why="", when=time.time())
    run.update(s)
    return todo


def can(run, going=False):
    """What may be offered to him, for the buttons."""
    s = look(run)
    if not s:
        return []
    if going:
        return ["pause"]
    some = rest(s)
    return (["resume", "skip"] if some else []) + ["again"] * bool(failed(s)) + ["over"] + ["forget"] * open(run)


# ---- saying it -------------------------------------------------------------
def short(text, n):
    text = " ".join(text.split()).rstrip(" .!,;:")
    return text if len(text) <= n else text[:n - 3].rstrip(" .!,;:") + "..."


def title(s):
    name = short(s["name"], 60)
    return name[:1].upper() + name[1:] if name else "That routine"


def called(s):
    """Its name as he says it, without what belongs to every routine."""
    name = " ".join(words.clean(s["name"])).removesuffix(" routine").removeprefix("the ").removeprefix("my ")
    return "" if name == "routine" else name


def label(s):
    """How he can call it and be understood whatever it is named. A single word is often a program or the music as well."""
    name = called(s)
    return "the routine" if not name or len(name) > 60 else name if " " in name and not set(name.split()) <= MEDIA else f"the {name} routine"


def either(xs):
    return ", ".join(xs[:-1]) + (", or " if len(xs) > 2 else " or ") + xs[-1] if len(xs) > 1 else xs[0]


def tell(run, going=False):
    s = look(run)
    if not s:
        return "There is no routine to go on with."
    n, at, who, bad, old = len(s["steps"]), s["at"], title(s), failed(s), age(s)
    step = lambda i: f"step {i + 1}, {short(s['steps'][i], 60)}"
    here, why, name, fresh = f"step {at + 1} of {n}, {short(s['steps'][at], 60)}", short(s["why"], 120), label(s), old < SOON
    if going:
        more = len([i for i in range(at + 1, n) if s["state"][i] in OPEN])
        return f"{who} is at {here}. " + (f"{more} more after it." if more else "That is the last one.")
    if not rest(s):
        if not bad and not left(s):
            gone = s["state"].count("skipped")
            return f"{who} is done, " + (f"{n - gone} of {n} steps. {gone} left out." if gone else f"all {n} steps." if n > 1 else "its one step.")
        bad = bad or left(s)
        text = f"{who} is through, but " + (f"{step(bad[0])}, did not work{': ' * bool(why)}{why}." if len(bad) == 1 else f"{len(bad)} of {n} steps did not work: " + "; ".join(map(step, bad[:3])) + (f"; and {len(bad) - 3} more." if len(bad) > 3 else "."))
        return text + ("" if old >= LONG else " Say try again, or start over." if fresh else f" Say try {name} again.")
    if s["how"] == "paused":
        text = f"{who} is paused before {here}."
    elif s["how"] in ("closed", ""):
        text = f"{who} was at {here}, when I was closed. Have a look whether that is done."
    else:
        why = why or "it took too long" * (s["how"] == "late")
        text = f"{who} stopped at {here}{': ' * bool(why)}{why}."
    if others := [i for i in bad if i != at]:
        text += f" {step(others[0]).capitalize() if len(others) == 1 else 'Before that, ' + str(len(others)) + ' steps'} did not work."
    if old >= LONG:
        return text
    return text + " Say " + either([("try again" if at in bad else "go on") if fresh else f"go on with {name}", "skip it" if fresh else f"skip step {at + 1}", "start over" if fresh else f"start {name} over"]) + "."


# ---- understanding him -----------------------------------------------------
# These are the music, a video or a page before they are a routine
MEDIA = set("the my a music song songs video videos movie film show series episode podcast playlist album track radio stream game timer alarm recording record call meeting download upload page tab reading book audiobook story slides slideshow presentation dictation window mail work".split())
HEAD = re.compile(r"(?:(?:uh|um|hm+|hey|oh|well|wait(?! after )|ok|okay|alright|all right|right|so|and|now|then|just|please|yes|yeah|yep|no wait|no|actually|hold on|hang on|terp ?pilot|terp|can you|could you|would you|will you|you can|you could|let's|lets|let us|i want you to|i'd like you to|go ahead and) )+")
TAIL = re.compile(r"(?: (?:please|right now|now|then|thanks|thank you|for me|terp ?pilot|terp))+$")
NUMBERS = {w: i for i, w in enumerate("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(), 1)} | {f"twenty {w}": 20 + i for i, w in enumerate("one two three four five".split(), 1)}
HEARD = {"to": 2, "too": 2, "for": 4}           # "step for", as speech recognition writes it

GO = r"(?:go on|carry on|continue|keep going|proceed|resume)"
WHERE = r"(?:from )?where (?:you|we|it) (?:stopped|left off|were|left it|got stuck|broke off|failed)"
TOP = r"from (?:(?:the )?(?:very )?(?:beginning|start|top|scratch)|step one|step 1|the first step)"
MORE = r"(?:again|once more|one more time)"
S = r"((?:the )?step [a-z0-9' ]{1,60}|(?:the |my |this |that )?[^\W_][\w' ]{0,60} step)"
OF = r"(?: (?:of|in) @)?"
BAD = r"(?:the (?:(?:ones?|steps?) that (?:failed|did not work|didn't work)|failed (?:ones?|steps?))|what (?:failed|did not work|didn't work))"
IT = r"(?:it|that|this|that one|this one)"
ALL = r"(?:it|that|this|that one|this one|everything|the whole thing|the entire thing|all of it)"
NEXT = r"the next (?:one|step)"
REST = rf"(?:{GO}(?: with the rest| from there)?|do the rest)"
MYSELF = r"(?:i'll|i will|i can) (?:do|finish) the rest (?:myself|by hand)"
BREAK = r"for (?:now|(?:a|one) (?:moment|minute|min|second|sec|bit|while))"
# @ stands for his name for it, or for "the routine". With that in it, a sentence counts for twelve hours. "step" does the same as long as something is left to do.
# Everything else is only for the first minutes after it stopped, and so are the ones marked near.
RULES = [(act, near, re.compile(x)) for act, near, x in (
    ("forget", 0, r"(?:forget|drop|discard)(?: about)? (?:that|this|the)(?: last)? run"),
    ("forget", 1, r"(?:forget|drop|cancel|skip|leave) the rest|never ?mind the rest|(?:don't|do not) (?:go on|carry on|continue)|i (?:don't|do not) need the rest|(?:don't|do not) bother (?:with|doing|finishing) the rest"),
    ("forget", 0, r"(?:forget|forget about|drop|discard|cancel|skip|leave) the (?:rest|last run) of @|(?:don't|do not) (?:go on with|carry on with|continue(?: with)?|finish|resume) @|give up on @|"
                  r"(?:don't|do not) bother (?:finishing|resuming|continuing(?: with)?|going on with|carrying on with|with) (?:the rest of )?@|never ?mind @(?: (?:just )?(?:forget (?:about )?it|drop it|leave it))?"),
    ("forget", 1, rf"(?:(?:never ?mind|forget it|leave it|stop) )?{MYSELF}"),
    ("forget", 0, rf"(?:never ?mind|forget|leave|drop|cancel|stop) @ {MYSELF}"),
    ("pause", 0, rf"(?:pause|hold|stop|halt|interrupt) @(?: (?:after this (?:step|one)|{BREAK}|here|there)(?: {BREAK})?)?|(?:pause|stop|wait|hold) after (?:this|that) (?:step|one)|(?:end|quit|exit|cancel|abort|terminate) @"),
    ("pause", 1, r"quit|(?:end|quit|terminate) it"),
    ("resume", 1, rf"{GO}(?: from there| {WHERE})?|(?:go on|carry on|continue) with (?:it|that|the rest)|(?:continue|resume) it|do the rest|pick (?:it )?(?:back )?up(?: again)? {WHERE}|pick it (?:back )?up again|start again {WHERE}"),
    ("resume", 0, rf"(?:(?:{GO}|go ahead)(?: with)?|finish(?: off| up)?) (?:the rest of )?@(?: {WHERE}| from (?:there|before|earlier))?|do the rest of @|pick @ (?:back )?up(?: again)?(?: {WHERE})?|pick up @(?: again)?(?: {WHERE})?|{GO} {WHERE} (?:with|in) @"),
    ("skip", 1, rf"skip {IT}(?: and {REST})?|{GO} without {IT}|leave {IT} out and {REST}|(?:never ?mind|forget(?: about)?|skip|leave) {IT} (?:and )?(?:just )?go to the next step|(?:never ?mind|forget|skip|leave) {IT} (?:and )?(?:just )?(?:do|try|start|{GO} with|(?:go|move) on to) {NEXT}"),
    ("from", 1, rf"(?:jump|skip|go back|go straight|jump ahead|skip ahead|jump back) to {S}(?: and {REST})?"),
    ("from", 0, rf"(?:jump|skip|go back|go straight|jump ahead|skip ahead|jump back) to {S} (?:of|in) @(?: and {REST})?"),
    ("from", 0, rf"(?:{GO}|go(?= from )|start|start again|start over|begin|begin again|pick (?:it )?up|do it again) (?:with|from|at) {S}{OF}|{GO} {S}{OF}|(?:(?:{GO}|go ahead)(?: with)?|start|run|do|redo|restart|begin|pick up) @ (?:again |over )?(?:with|from|at) {S}"),
    ("again", 1, rf"(?:try|do|run) {BAD} {MORE}|(?:redo|retry) {BAD}"),
    ("again", 0, rf"(?:try|do|run) {BAD} (?:of|in) @ {MORE}|(?:redo|retry) {BAD} (?:of|in) @"),
    ("only", 0, rf"(?:(?:only|just) )?(?:try|do|run) (?:only |just )?{S}{OF} {MORE}|(?:only )?(?:redo|retry) (?:only |just )?{S}{OF}"),
    ("leave", 0, rf"(?:skip|skip over|leave out) {S}{OF}(?: and {REST})?|leave {S}{OF} out(?: and {REST})?|{GO}(?: with @)? without {S}"),
    ("without", 1, r"(?:skip|leave out|never ?mind|forget(?: about)?) ([^\W_][\w' ]{0,40}?) (?:and )?(?:just )?(?:do the rest|(?:go on|carry on|continue) with the (?:rest|next step)|(?:go|move) on to the next step)"),
    ("try", 1, rf"try(?: {IT})? (?:{MORE}|another time)|retry(?: {IT})?|give {IT} (?:another|one more) (?:try|go|shot|chance)|have (?:another|one more) (?:go|try)(?: at {IT})?"),
    ("try", 0, rf"try @ {MORE}|retry @|give @ (?:another|one more) (?:try|go|shot|chance)"),
    ("over", 1, rf"start (?:{ALL} )?(?:all )?over(?: again)?|start again|start (?:everything|the whole thing|the entire thing|all of it) again|begin again|(?:(?:start|do|run) (?:{ALL} )?(?:again |over )?)?{TOP}(?: again)?|do (?:it all|all of it|everything|the whole thing) (?:again|over)(?: again)?(?: {TOP})?"),
    ("over", 0, rf"(?:re ?start|redo|re ?run) @(?: {TOP})?|(?:start|run|do|begin) (?:all of )?@ (?:(?:all )?over(?: again)?|{MORE}|(?:again )?{TOP}|over {TOP})(?: again)?|start (?:over|again) with @|{TOP}(?: again)?(?: please)? (?:with )?@"),
    ("where", 1, r"where did (?:you|we|it) (?:stop|leave off|get to|get stuck)|where were we|how far (?:did (?:you|we|it) get|(?:along )?are you|(?:along )?were you)|what(?:'s| is) (?:still )?left(?: to do)?|what(?:'s| is) still to do|what (?:still )?needs (?:doing|to be done)|why did (?:you|it) stop|what (?:failed|went wrong|did not work|didn't work)|"
                 r"(?:what|which) step (?:are (?:you|we) (?:at|on)|is (?:this|next|running|it (?:at|on)))"),
    ("where", 0, r"(?:at )?(?:what|which) step (?:did (?:you|we|it) (?:stop|fail|get stuck|get to)(?: at| on)?|failed|went wrong|did not work|didn't work)|(?:what|which) steps (?:are (?:still )?(?:left|open|missing)|failed|did not work|didn't work|are still to do)|how many steps (?:are (?:there )?left|are still to do|to go|failed)"),
    ("where", 0, r"where did (?:you|we) (?:stop|leave off|get to|get stuck) (?:with|in|on) @|where did @ (?:stop|get stuck|end)|how far (?:did (?:you|we) get|(?:along )?(?:are|were) you) (?:with|in|on) @|how far (?:did @ get|(?:along )?is @)|what(?:'s| is) (?:still )?(?:left|to do|left to do) (?:of|in|on|from|for|with) @|what (?:still )?needs (?:doing|to be done) (?:in|for|with|on) @|"
                 r"why did @ (?:stop|fail)|what (?:failed|went wrong|did not work|didn't work|happened) (?:in|with|to) @|did @ (?:finish|work|get done|(?:get|make it) (?:all the way )?through)|is @ (?:done|finished|through)|(?:what(?:'s| is) )?the status of @|(?:what|which) steps? of @ (?:failed|did not work|didn't work|are left)|(?:what|which) step is @ (?:at|on)"),
)]


AFTER = re.compile(rf" and {REST}$")
# "It should work now, try again", "Twitch is up now, go on": what he has put right before it goes on
RIGHT = re.compile(r"(?P<it>[^\W_][\w' ]{0,40}?)(?: should (?:work|be (?:fine|okay|ok|up|open|ready|there))|(?: is|'s) (?:up|open|ready|fixed|working|running|back|there|fine|okay|ok)| works) (?:now|again) (?:so )?(?=\S)")


def number(x):
    x = x.removeprefix("number ")
    return when.UNITS.get(x) or NUMBERS.get(x) or (int(x) if re.fullmatch(r"[0-9]{1,3}", x) else int(x[:-2]) if re.fullmatch(r"[0-9]{1,2}(?:st|nd|rd|th)", x) else None)


def base(x):
    x = x.removesuffix("'s")
    return next((x[:-len(end)] for end in ("ing", "ed", "er", "es", "e", "s") if x.endswith(end) and len(x) - len(end) > 2), x)


def place(text, s, act, going):
    """Which step he means, counted from 0. None: that cannot be told."""
    x, at, end = text.removeprefix("the "), s["at"], len(s["steps"]) - 1
    m = re.fullmatch(r"step (.+)", x)
    x = m[1] if m else x.removesuffix(" step")
    if n := number(x) or m and HEARD.get(x):
        return n - 1
    if m and not re.match(r"(?:with|about|for|where) ", x):
        return None                             # "step three on the page"
    if not m and x in ("this", "that", "same", "the same", "current", "failed"):
        return at
    if not m and x in ("last", "final", "very last"):
        return end if act in ("from", "leave") or at == end or x != "last" else None       # "try the last step again": the last one of all, or the one just now?
    if not m and x == "next":
        return min(at + 1, end + 1) if going or act == "from" and s["state"][at] == "failed" else at if act == "from" and s["how"] == "paused" else None
    x = re.sub(r"^(?:(?:with|about|for|where) )?(?:(?:you|we|i|it) )?", "", x) if m else x
    want = {base(w) for w in x.split() if w not in ("the", "my", "a", "an", "this", "that")}
    hits = [i for i, step in enumerate(s["steps"]) if want and want <= {base(w) for w in words.clean(step)}]
    return hits[0] if len(hits) == 1 else None


ALONE = re.compile(r"(?:(?:try|do|run|redo|retry) )?(?:only|just) ")
FIX = re.compile(r"\bstep ((?:number )?[a-z0-9]+|twenty [a-z]+)((?: (?:oh|no|nope|wait|sorry|actually|i mean|i meant|make that|make it|or rather|scratch that))+) (?:(?:from|to|with|at) )?(?:the )?(?:step )?(?=((?:number )?[a-z0-9]+))")


def meant(said):
    """ "go from step two, no wait, step three" is step three."""
    if re.fullmatch(rf"{GO} (?:no wait|wait no|i mean) skip it", said):
        return "skip it"
    m = FIX.search(said)
    return said[:m.start()] + "step " + said[m.end():] if m and (number(m[1]) or m[1] in HEARD) and number(m[3]) else said


def swapped(rule, said):
    """@ in the last place that fits: "go on with go on"."""
    hits = list(re.finditer(rf"(?<!\S){rule}(?!\S)", said))
    return said[:hits[-1].start()] + "@" + said[hits[-1].end():] if hits else said


def forms(said, s, going=False):
    """What he said, and the same with @ for the routine."""
    name = called(s)
    yield said
    if " routine" in said:
        his = re.escape(name)
        yield swapped(r"(?:(?:the|my|that|this) )?(?:(?:last|whole|entire) )?" + (rf"(?:{his} )?routine(?:(?: called)? {his})?" if name else "routine"), said)
    if name and not set(name.split()) <= MEDIA:
        what = " ".join(words.clean(s["what"])) if isinstance(s["what"], str) else ""
        tail = rf"(?: (?:(?:for|on|about|with|to) )?{re.escape(what)})?" if what else ""
        it = swapped(rf"(?:(?:the|my|that) )?(?:whole )?{re.escape(name)}{tail}", said)
        if " " in name or re.search(r"\b(?:with|of) @", it) or going and re.fullmatch("(?:stop|end|quit|exit|cancel|abort) @", it):          # "restart Discord" is the program, also with a routine of that name
            yield it


def tentative(text):
    """Check before flattening. A quoted or tentative instruction is no order to resume."""
    if tongue.QUOTATION.search(text) or re.search(r"…|\.{2,}", text):
        return True
    return bool(tongue.QUESTION.search(tongue.tidy(text)) and not re.match(r"(?i)^\s*(?:can|could|would|will) you\b", text))


def quick(said, run, going=False):
    """dict(act, step) or None. A call for a run that goes on now gets only pause, where and skip."""
    s = look(run)
    if not s or not isinstance(said, str) or len(said) > 400:
        return None
    said, old, some = TAIL.sub("", HEAD.sub("", said, count=1) if HEAD.match(said) else said), age(s), rest(s)
    said, righted = meant(said), False
    if (m := RIGHT.match(said)) and (re.fullmatch(IT, m["it"]) or place(m["it"], s, "right", going) == s["at"]):       # "the printer works now, try again" is about the printer
        said, righted = HEAD.sub("", said[m.end():], count=1) if HEAD.match(said[m.end():]) else said[m.end():], True
    if not going and old >= LONG:
        return None
    left_, fresh = bool(set(s["state"]) & set(OPEN)), going or old < SOON
    for text in forms(said, s, going):
        for act, near, rule in RULES:
            if not (m := rule.fullmatch(text)):
                continue
            named, step = "@" in text, None
            if not named and not (left_ and (fresh or not near) or fresh and not near and act in ("from", "only")):
                continue
            if act == "resume" and not named and not some:
                continue                        # it ran to its end, so "go on" is about something else
            if which := next(filter(None, m.groups()), None):
                if act == "from" and not going and s["how"] in ("paused", "failed", "late") and some and re.fullmatch("(?:the )?next step", which):
                    return dict(act="resume" if s["how"] == "paused" else "skip")          # not "from": what is done behind it stays done
                step = place(AFTER.sub("", which) if act in ("from", "leave") else which, s, act, going)
                if step is None or step < 0 or step >= len(s["steps"]) and not (fresh or named):
                    continue
                if act == "without" and (going or s["state"][step] not in OPEN):
                    continue
            got = settle("alone" if act == "only" and ALONE.match(text) else act, step, s, some, going, left_)
            if got and not (righted and got not in ("resume", "again")):
                return dict(act=got) if step is None or got in ("resume", "over", "where") else dict(act=got, step=step)
    return None


def settle(act, step, s, some, going, left_):
    """What is done for it, as the run stands."""
    if going:
        return {"pause": "pause", "forget": "pause", "where": "where", "leave": "skip"}.get(act)
    if act in ("over", "from", "where"):
        return act
    if act == "alone":                          # "redo only step three": he said that he wants nothing after it
        return "again"
    if act == "only":                           # the one it broke off at: he wants the rest after it as well
        return "resume" if some and step == s["at"] == some[0] else "again"
    if act == "try":
        return "resume" if some else "again" if failed(s) else None
    if act == "again":
        return act if failed(s) else None
    if act in ("skip", "leave", "without"):
        return "skip" if some else None
    return act if left_ and act != "pause" and (some or act == "forget" or act == "resume" and failed(s)) else None
