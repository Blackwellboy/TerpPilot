"""A routine run differently, just this once: "stream mode without Discord", "start stream mode from step three", "only the first two steps of stream mode".

    quick(said, routines, raw)      dict(name, steps, says) or None. steps: the ones to do, counted from 0. says: what he is told, so that he hears what is left out

Nothing is changed in the routine: that is amend.py, and going on with a run that stopped is course.py. Every word has to be understood, and each step he names has to be exactly one, or the model decides.
"For step three" can be a time and "until step three" can be with it or without it, so those are left to the model as well.
"""
import re

import amend
import course
import words

LONG = 60                       # words in a sentence
GO = r"(?:start(?: up)?|run|do|launch|activate|begin|turn on|go into|switch to|enter|fire up|kick off)"
AGAIN = r"(?: (?:again|now|this time|(?:just )?(?:for |this )once))?"
ONCE = r"(?:(?:but |and )?(?:only |just )?(?:(?:for )?this (?:time|once|one time)|for once|once|right now|for now|now))"
BEFORE, BEHIND = re.compile(rf"^{ONCE} "), re.compile(rf" {ONCE}$")
R = rf"(?:just )?(?:{GO} )?@{AGAIN}"
OF = r"(?:of|in|from) @"
BUT = r"(?:but|except(?: for)?|apart from|other than|without)"
ALL = r"(?:everything|all(?: (?:of )?(?:the |its )?steps| of it)?|every step)"
ONLY = rf"(?:(?:just|only)(?: {GO})?|{GO}(?: (?:just|only))?)"
# x: which steps. The second word says whether he has to call it a step: "start stream mode and skip the song" is about the music
RULES = [(act, sure, re.compile(x)) for act, sure, x in (
    ("leave", 0, rf"{R} (?:but |just )?(?:without|with no|minus|except(?: for)?|excluding|apart from|other than|leaving out|skipping|omitting) (?P<x>.+)"),
    ("leave", 0, rf"{R} but (?:(?:please |just )?(?:skip(?: over)?|leave out|omit)|not|(?:don't|do not)(?: (?:do|run))?) (?P<x>.+)"),
    ("leave", 0, rf"{R} but (?:please |just )?leave (?P<x>.+) out"),
    ("leave", 1, rf"{R} (?:and )?(?:(?:please |just )?(?:skip(?: over)?|leave out|omit)|(?:don't|do not) (?:do|run)) (?P<x>.+)"),
    ("leave", 1, rf"{R} (?:and )?leave (?P<x>.+) out"),
    ("leave", 0, rf"{R} (?:but )?(?:with |do |just )?{ALL} {BUT} (?P<x>.+)"),
    ("leave", 0, rf"(?:{GO} )?{ALL} {OF} {BUT} (?P<x>.+)"),
    ("leave", 0, rf"(?:{GO} )?(?:all|the rest) of @ {BUT} (?P<x>.+)"),
    ("leave", 0, rf"(?:{GO} )?{ALL} {BUT} (?P<x>.+) {OF}"),
    ("leave", 0, rf"without (?P<x>.+?) {GO} @"),
    ("only", 1, rf"{ONLY} (?P<x>.+) {OF}"),
    ("only", 1, rf"{R} (?:but |and )?(?:with )?(?:(?:do|run) )?(?:only|just)(?: (?:do|run|with))? (?P<x>.+)"),
    ("only", 1, r"(?:in|from) @ (?:(?:just|only) (?:do|run)|(?:do|run) (?:just|only)) (?P<x>.+)"),
    ("only", 1, rf"{R} (?:but )?(?:only |just )?(?P<x>from .+)"),
    ("from", 1, rf"{R} (?:but |and )?(?:start(?:ing)? |begin(?:ning)? )?(?:from|at) (?P<x>.+)"),
    ("from", 1, rf"{R} (?:but |and )?(?:start(?:ing)?|begin(?:ning)?) with (?P<x>.+)"),
    ("from", 1, rf"(?:just )?{GO} @{AGAIN} with (?P<x>.+)"),
    ("from", 0, rf"{R} (?:but |and )?(?:start(?:ing)? |begin(?:ning)? )?from (?P<x>.+) (?:on|onwards?)"),
    ("from", 1, rf"(?:start|begin|run|go) (?:from|at|with) (?P<x>.+?)(?: (?:on|onwards?))? {OF}"),
    ("from", 1, rf"(?:{GO} )?everything from (?P<x>.+?)(?: (?:on|onwards?))? {OF}"),
    ("from", 1, rf"{R} (?:but |and )?(?:go|skip|jump)(?: straight| ahead| right)? to (?P<x>.+)"),
    ("from", 1, rf"{R} (?:but |and )?skip everything before (?P<x>.+)"),
    ("to", 0, rf"{R} (?:but )?(?:only |just )?(?:up to(?: and including)?|as far as) (?P<x>.+)"),
    ("to", 1, rf"{R} (?:but )?(?:only |just )?through (?P<x>.+)"),
    ("to", 0, rf"{R} but (?:stop|end) (?:right )?after (?P<x>.+)"),
    ("to", 1, rf"{R} (?:and )?(?:stop|end) (?:right )?after (?P<x>.+)"),
    ("to", 1, rf"{R} (?:but |and )?skip everything after (?P<x>.+)"),
    ("to", 1, rf"{ONLY} (?:everything )?up to(?: and including)? (?P<x>.+) {OF}"),
    ("before", 0, rf"{R} (?:but )?(?:only |just )?up to but (?:not including|not|without) (?P<x>.+)"),
    ("before", 0, rf"{R} but (?:stop|end) (?:right )?before (?P<x>.+)"),
    ("before", 1, rf"{R} (?:and )?(?:stop|end) (?:right )?before (?P<x>.+)"),
    ("before", 1, rf"{R} (?:but )?(?:only |just )?everything before (?P<x>.+)"),
    ("before", 1, rf"{ONLY} everything before (?P<x>.+) {OF}"),
    ("after", 1, rf"{ONLY} everything after (?P<x>.+) {OF}"),
)]
CARD = rf"(?:{amend.CARD})"
FEW = re.compile(rf"(?:the )?(?:very )?(first|last) ({CARD}|couple(?: of)?) steps")
SPAN = re.compile(r"(?:from )?(?:the )?(?P<a>.+?) (?:up to|to|through|thru) (?:and including )?(?P<b>.+)")
ROW = re.compile(rf"(?:the )?steps(?: numbers?)?((?: (?:and )?{CARD})+)")
PART = re.compile(r"(.+) (?:part|bit)")
LOOSE = set("to up of on in at and for with from it that this you i is my our or but not no ahead over".split())
STARTERS = {"start", "begin", "end", "finish"}
PLACES = course.MEDIA | amend.PLACES


def strong(name, sure):
    """Is it the routine whatever else he says? "Work" and "call Sam" are other things first, so there he has to say "step" or "routine"."""
    name = amend.name_key(name).split()
    return bool(sure) or not set(name) <= PLACES and (name[0] not in amend.VERBS or name[0] in STARTERS and not set(name[1:]) <= PLACES)


def one(text, steps, sure):
    """The one step he means, or None. sure: only if he calls it a step."""
    x = re.sub(r"^(?:the|my) ", "", text)
    if (m := PART.fullmatch(x)) and not re.fullmatch(rf"(?:{amend.ORD}|last|final|next|other)", m[1]):       # "the first part" may be more than one step
        x = m[1] + " step"
    w = x.split()
    if not w or w[0] in LOOSE or w[-1] in LOOSE and w[-2:-1] != ["step"]:
        return None
    if (m := amend.NTH.fullmatch(x)) and (m["i"] or m["i2"] or "step") not in ("step", "one"):
        return None
    if not (got := amend.ref(x, steps, not sure)) or len(got[0]) != 1 or not 0 <= got[0][0] < len(steps):
        return None
    n, called = got[0][0], got[1]
    if not called:                              # "without Discord" does not leave out "open OBS and Discord", and "up to volume 30" is no step
        step = " ".join(words.clean(steps[n]))
        if x != step and (any(re.fullmatch(CARD, y) for y in w) or re.search(r"[,;]| (?:and|then|or|if|otherwise) |^(?:if|when|repeat|run) ", steps[n].casefold())):
            return None
    return n


def some(text, steps, sure):
    """All the steps he means, or nothing: one, "the last two steps", "steps two to four", "Discord and the Twitch step"."""
    if m := FEW.fullmatch(text):
        n = 2 if m[2].startswith("couple") else amend.count(m[2])
        return set(range(n) if m[1] == "first" else range(len(steps) - n, len(steps))) if 0 < n <= len(steps) else set()
    if re.fullmatch(rf"(?:the )?(?:{amend.ORD}) (?:to|from) (?:the )?last (?:step|one)", text):       # "the second to last step" is one, and with another "the" it can be both
        return {n} if " the last" not in text and (n := one(text, steps, sure)) is not None else set()
    if m := SPAN.fullmatch(text):
        a, b = re.sub(r"^steps ", "step ", m["a"]), "step " + m["b"] if re.fullmatch(CARD, m["b"]) else re.sub(r" steps$", " step", m["b"])
        a += " step" if re.fullmatch(rf"(?:{amend.ORD})", a) and b.endswith(" step") else ""
        a, b = one(a, steps, True), one(b, steps, True)
        return set(range(a, b + 1)) if None not in (a, b) and a < b else set()
    if text.startswith("from "):
        return set()
    if m := ROW.fullmatch(text):
        got = [amend.count(x) - 1 for x in re.findall(rf"(?<!\S){CARD}(?!\S)", m[1])]
        return set(got) if len(got) == len(set(got)) > 1 and all(0 <= n < len(steps) for n in got) else set()
    if not re.search(r"\bsteps\b", text) and (n := one(text, steps, sure)) is not None:
        return {n}
    parts = re.split(r" (?:and|or|nor)(?: also)?(?: without)? ", text)
    if not 1 < len(parts) < 7:
        return set()
    numbered, ends, got = bool(re.match(r"(?:the )?steps? ", parts[0])), re.search(r" steps?$", parts[-1]), []
    many = bool(re.search(r" steps$", parts[-1]))
    for i, x in enumerate(parts):
        x = re.sub(r" steps$", " step", re.sub(r"^((?:the )?)steps ", r"\1step ", x))
        if numbered and re.fullmatch(CARD, x):
            x = "step " + x
        elif ends and not re.search(r"\bstep\b", x) and (many or re.fullmatch(rf"(?:the )?(?:very )?(?:{amend.ORD}|last|final)", x)):
            x += " step"
        if i and x.split()[0] in amend.VERBS and not x.endswith(" step"):       # "without Discord and open Twitch": is that the next thing to do?
            return set()
        got.append(FEW.fullmatch(x) and None if (n := one(x, steps, sure)) is None else n)
    return set(got) if None not in got and len(set(got)) == len(got) else set()


def keeps(act, sure, x, steps):
    """The steps to do, or nothing."""
    n = len(steps)
    if act in ("leave", "only"):
        if act == "only" and re.search(r"\b(?:or|nor|without)\b", x):       # "only step one or two" does not ask for both
            return []
        got = some(x, steps, sure)
        return sorted(got if act == "only" else set(range(n)) - got) if got else []
    at = one(x, steps, sure)
    if at is None:
        return []
    return list({"from": range(at, n), "after": range(at + 1, n), "to": range(at + 1), "before": range(at)}[act])


def bare(said):
    """Without what stands around an order. "Just" stays: "just step two of stream mode"."""
    m = amend.LEAD.match(said)
    said = ("just " if m and m[0].split()[-1] == "just" else "") + said[m.end():] if m else said
    for _ in range(3):
        said = amend.TAIL.sub("", BEHIND.sub("", BEFORE.sub("", said)))
    return said


def told(name, steps, keep):
    title, out = amend.brief(name, True), [i for i in range(len(steps)) if i not in keep]
    step = lambda i: f"step {i + 1}, {amend.brief(steps[i])}"
    if not out:
        return f"{title}, all {len(steps)} steps." if len(steps) > 1 else f"{title}."
    if len(keep) == 1:
        return f"{title}, only {step(keep[0])}."
    if len(out) == 1:
        return f"{title} without {step(out[0])}."
    row = [str(i + 1) for i in keep]
    return f"{title}, only steps " + (f"{row[0]} to {row[-1]}" if len(keep) > 2 and keep[-1] - keep[0] == len(keep) - 1 else ", ".join(row[:-1]) + f" and {row[-1]}") + f" of {len(steps)}."


def marked(line, i, j, own):
    """Replace the routine name with @, including the possessive in 'stream mode's first step'."""
    return " ".join(line[:i] + line[j:] + ["of", "@"] if own else line[:i] + ["@"] + line[j:])


def limited(said, name, blanks):
    """Even when the requested subset is unclear, it is not permission to run every step."""
    line = bare(said).split()
    for i, j, _, _, own in amend.mentions(line, (name,), ""):
        text = marked(line, i, j, own)
        if re.fullmatch(rf"(?:{GO} )?{ALL} {OF}|{R} {ALL}", text):
            continue
        # "Find recipe for baking steps" fills a blank. "Run X with step two" can be a starting step.
        steps = re.search(r"\bsteps?\b", text)
        if steps and (not blanks or re.search(r"\b(?:only|without|skip|except|not|from|through|until)\b", text)):
            return True
        if blanks and not steps and re.fullmatch(rf"{GO} @ with .+", text):
            continue
        if any(rule.fullmatch(text) for _, _, rule in RULES):
            return True
    return False


def quick(said, routines, raw=""):
    """said: habits.key() of his words, raw: his words. routines: {name: [step, ...]}."""
    if not isinstance(said, str) or not routines or not 3 <= len(said.split()) <= LONG:
        return None
    if not any(f" {amend.name_key(x)}" in f" {said}" for x in routines):        # most of what he says ends here, so this is quick
        return None
    if new := amend.smooth(amend.Line(said, raw or said)):         # "um", and a word said twice
        said = " ".join(words.clean(new))
    line, found = bare(said).split(), []
    asked = raw.rstrip().endswith("?") and not re.search(r"\b(?:can|could|would|will) you\b", said)        # "Stream mode without Discord?" may be a question about it
    for i, j, name, sure, own in amend.mentions(line, routines, ""):
        steps = [str(x) for x in routines[name]]
        text = marked(line, i, j, own)
        by_step, alone = bool(re.search(r"\bsteps?\b", said)), " " in amend.name_key(name) or sure
        if not strong(name, sure) and not by_step or asked and not re.match(GO + " ", text):
            continue
        if not alone and not by_step and not re.match(GO + " ", text):          # "focus without Discord" may be anything, "start focus without Discord" is not
            continue
        for act, called, rule in RULES:
            if (m := rule.fullmatch(text)) and (keep := keeps(act, called or not strong(name, sure), m["x"], steps)) and (name, keep) not in found:
                found.append((name, keep))
    if len(found) != 1:                         # nothing, or it can be read in two ways
        return None
    name, keep = found[0]
    return dict(name=name, steps=keep, says=told(name, routines[name], keep))
