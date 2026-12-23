"""Finds the name he meant when the ears wrote down something that only sounds like it: "tuwoomba" for "Toowoomba", "quaker" for "Quokka".

Asked only after nothing carries the name he said, so words that were heard right are never touched. It answers with one name, or with
nothing when two would fit about as well. That one name is still only a guess: "London" sounds like Lantern. So he is asked before it is opened.
"""
import difflib
import functools
import re

SURE, SHORT, AHEAD, NEAR = .74, .85, .08, .6    # how alike the two have to sound, also when there is little to go by ("Zoom"), how much more than the next best name, and what is worth a question
# How letters sound, roughly. What people and speech models mix up gets the same letter: d and t, z and s, c and k.
SOUNDS = [(re.compile(a), b) for a, b in (
    (r"[^a-z]", ""), (r"^(?:kn|gn|pn)", "n"), (r"^wr", "r"), (r"^x", "s"), (r"tch|ch|sh|sch|(?:t|s|c)i(?=on|al|an)", "S"), (r"ph", "f"), (r"igh|eigh|ough|augh", "a"), (r"wh", "w"), (r"th", "t"),
    (r"dge?(?=[ei])|j|g(?=[ei])", "J"), (r"ck|q", "k"), (r"c(?=[eiy])|z", "s"), (r"c", "k"), (r"x", "ks"), (r"d", "t"), (r"v", "f"), (r"b", "p"), (r"g", "k"), (r"(.)\1+", r"\1"),
    (r"(?<=[aeiouy])r(?![aeiouy])", ""), (r"(?<=[aeiouy])[wh](?![aeiouy])", ""), (r"(?<=.)[aeiouyh]+|^[aeiouy]+", "a"), (r"(?<=a)l$", ""), (r"(?<=.)a$", ""))]
NUMBER = dict(zip("0 1 2 3 4 5 6 7 8 9 10".split(), "zero one two three four five six seven eight nine ten".split()))


@functools.lru_cache(20_000)
def sound(name):
    """The bones of how a name sounds: "Saffron" and "saphron" are both safran."""
    out = "".join(NUMBER.get(x, x) for x in re.findall(r"[a-z]+|\d+", name.casefold()))
    for a, b in SOUNDS:
        out = a.sub(b, out)
    return out


def apart(a, b):
    """How many sounds have to change to get from one to the other. A vowel is half a sound."""
    cost = lambda x: .5 if x == "a" else 1.
    row = [0.]
    for y in b:
        row.append(row[-1] + cost(y))
    for x in a:
        last, row = row, [row[0] + cost(x)]
        for j, y in enumerate(b, 1):
            row.append(min(last[j] + cost(x), row[-1] + cost(y), last[j - 1] + (0 if x == y else 1)))
    return row[-1]


def alike(said, name):
    """From 0 to 1. Mostly the sound, a little the spelling."""
    a, b = sound(said), sound(name)
    if min(len(a), len(b)) < 3:                 # "Bin" sounds like far too much
        return 0.
    size = lambda x: sum(.5 if y == "a" else 1 for y in x)
    flat = lambda x: re.sub(r"[^a-z0-9]", "", x.casefold())
    return .75 * max(0., 1 - apart(a, b) / max(size(a), size(b))) + .25 * difflib.SequenceMatcher(None, flat(said), flat(name)).ratio()


def ranked(said, names):
    return sorted(((alike(said, n), n) for n in dict.fromkeys(names)), reverse=True)


def perhaps(said, names):
    """Up to three names to ask him about, when no single one is sure enough."""
    return [n for much, n in ranked(said, names)[:3] if much >= NEAR]


def same(said, name):
    """The same name, only written apart, or one and many: "lan tern" is Lantern. Anything else is a guess: one word in forty sounds like some folder that he did not mean."""
    a, b = (re.sub(r"[\W_]", "", x.casefold()) for x in (said, name))
    return a.removesuffix("s") == b.removesuffix("s") != ""


def nearest(said, names):
    """The one name that sounds like what was heard, or nothing."""
    rows = ranked(said, names)
    if not rows or rows[0][0] < (SURE if len(sound(rows[0][1]).replace("a", "")) > 2 else SHORT) or len(rows) > 1 and rows[0][0] - rows[1][0] < AHEAD and rows[1][1].casefold() != rows[0][1].casefold():
        return None
    return rows[0][1]
