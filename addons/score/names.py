"""Which player is meant. Names come from speech, so "Alex" is also written Alix, and Dan and Don are one sound apart.

    clean()   a name as it is kept: letters and digits only, because the planner reads it later
    who()     the player who is certainly meant, or those it could be. The add-on asks then; nothing here ever guesses
"""
import functools
import re
import unicodedata

SURE, NEAR, APART = .07, .35, .25       # how far a name may sound from what was heard to be taken, to be asked about, and how far away everybody else has to be. "Alix" is .06 from Alex, "Don" .1 from Dan
MINE = dict(me="You", i="You", myself="You", we="Us", us="Us", they="Them", them="Them", my="You", our="Us", their="Them")        # "keep score for me and Sam", "a point for us". Told back to the user, "me" is "you"
NOBODY = set("it that this these those him her he she you your my his their our everyone everybody both all nobody somebody someone the a an and or no not yes yeah okay stop next first second third last point points player players team".split())
THINGS = set("""alarm timer clock volume sound music radio tv bass playback brightness light lights lamp heat heating temperature thermostat fan speed zoom size font screen
    time dinner lunch tea school work meeting movie film show game match train bus done fun fine""".split())          # said with the words of a game, and near a name: "set alarm to 7" is not for Alan. Somebody who is called so is still found
SPELL = [(re.compile(p), s) for p, s in ((r"^(?:ps|sc(?=[ei]))", "s"), (r"^kn|^gn", "n"), (r"^wr", "r"), (r"tch|[sc]h(?=[aeiouy]|$)", "C"), (r"ph", "f"), (r"gh(?![aeiou])", ""), (r"ck|q|c(?![eiyC])", "k"), (r"c", "s"),
                                                 (r"x", "ks"), (r"z", "s"), (r"y", "i"), (r"h", ""), (r"(?<=[^aeiou])e$", ""), (r"(.)\1+", r"\1"))]
KIN = {k: n for n, group in enumerate(("pbfv", "tdj", "kg", "sC", "mn", "lr")) for k in group}


def flat(text):
    """Small letters, "Mary-Ann" as two words, and no "'s" behind it."""
    text = unicodedata.normalize("NFC", str(text)).casefold().replace("\u2019", "'").replace("-", " ")
    return re.sub(r"'s?$", "", " ".join(text.split()))


def clean(name):
    """The name as it is told, or nothing when that is no name."""
    name = " ".join(re.sub(r"[^\w' -]|_", " ", unicodedata.normalize("NFC", name if isinstance(name, str) else "").replace("\u2019", "'")).split())
    if flat(name) in MINE.keys() | {"you"}:             # the planner reads "You" in our own line and writes it back
        return MINE.get(flat(name), "You")
    if not 1 <= len(name) <= 20 or len(name.split()) > 3 or not re.search(r"[^\W\d]", name) or flat(name) in NOBODY:
        return ""
    return " ".join(w[:1].upper() + w[1:] for w in name.split())


@functools.lru_cache(500)
def sound(name):
    """Roughly how it is said: Jon and John, Sara and Sarah, Kris and Chris come out the same."""
    name = re.sub(r"[^\w]", "", "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c)))
    name = re.sub(r"^ch(?=r)", "k", name)
    for rule, said in SPELL:
        name = rule.sub(said, name)
    return name


@functools.lru_cache(2000)
def far(a, b):
    """0 when both sound the same, 1 when nothing is alike. Vowels are cheap: they are what goes wrong most."""
    a, b, soft = sound(a), sound(b), "aeiou"
    if a == b:
        return 0.0
    if abs(len(a) - len(b)) > 3 or not a or not b:
        return 1.0
    skip = lambda x: .5 if x in soft else 1
    row = [0.0]
    for y in b:
        row.append(row[-1] + skip(y))
    for x in a:
        new = [row[0] + skip(x)]
        for n, y in enumerate(b, 1):
            swap = 0 if x == y else .3 if x in soft and y in soft else .4 if x in KIN and KIN[x] == KIN.get(y) else 1
            new.append(min(row[n - 1] + swap, row[n] + skip(x), new[-1] + skip(y)))
        row = new
    return row[-1] / max(len(a), len(b))


def who(said, players):
    """(the player, []) when that is certain, ("", those it could be) when it is not. ("", []) is nobody who plays."""
    said = flat(said)
    said = MINE.get(said, said).casefold()
    if exact := [p for p in players if flat(p) == said]:
        return exact[0], []
    if not said or said in NOBODY | THINGS or re.match(r"(?:a|an|the|this|that|my|your|our) ", said) or len(said) > 24:
        return "", []
    part = [p for p in players if said in flat(p).split()]              # "Mary" is Mary Ann, when there is one Mary
    away = {p: min(far(said, x) for x in {flat(p), *(w for w in flat(p).split() if len(w) > 2)}) for p in players if p not in MINE.values()}
    near = sorted((p for p in away if away[p] <= NEAR), key=away.get)
    if part:
        return (part[0], []) if len(part) == 1 and near in ([], part) else ("", list(dict.fromkeys(part + near)))
    if near and away[near[0]] <= SURE and all(away[p] >= APART for p in away if p != near[0]):
        return near[0], []
    return "", near
