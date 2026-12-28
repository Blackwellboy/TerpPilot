"""Short sentences about turns, understood without a model. Names have to be written as names, so "give the eggs and the rice ten minutes each" is nobody's turn."""
import re

ONES = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
NUMBERS = {w: n for n, w in enumerate(ONES, 1)} | dict(a=1, an=1, thirty=30, forty=40, fifty=50, sixty=60) | {"twenty five": 25, "forty five": 45, "ninety": 90}
HEAD = re.compile(r"^(?:(?:hey|ok|okay|alright|all right|now|and|then|so|please|just|terp ?pilot|terp|can you|could you|would you|will you|let's|lets|let us)\b[\s,.!]*)+", re.I)
TAIL = re.compile(r"(?:[\s,]+(?:please|right now|now|thanks|thank you|terp ?pilot|terp))*[\s,.!?]*$", re.I)
N = rf"(?:\d{{1,3}}|{'|'.join(sorted(NUMBERS, key=len, reverse=True))}|half a|one and a half|two and a half)"
LONG = rf"(?P<n>{N})[ -](?P<unit>seconds?|secs?|minutes?|mins?)"
WHO = rf"(?P<who>(?:(?-i:[^\W\d_a-z])|me(?:,| and) ).+?|(?P<count>{N}) (?:people|persons|speakers|of us))"
START = [(share, re.compile(x, re.I)) for share, x in (
    (False, rf"give {WHO},? {LONG} each"),
    (False, rf"{LONG} each for {WHO}"),
    (False, rf"(?:start|run|do|begin) (?:a|the|our) (?:stand-?up|round of turns|debate|panel)(?: (?:with|for))? {WHO},? {LONG} each"),
    (True, rf"(?:split|divide|share) {LONG} (?:equally |evenly |fairly )?(?:between|among|amongst|by) {WHO}(?: equally| evenly| fairly)?"))]
THESE = r"(?:the |our |this )?(?:stand-?up|turns|debate|panel)"
# Only while turns run. A bare "next", "pause" and "one more minute" stay with the music and the timers
SAYS = [(act, re.compile(x, re.I)) for act, x in (
    ("next", r"next (?:person|speaker)|(?:go|move|on) (?:on )?to the next (?:person|speaker)"),
    ("pause", rf"(?:pause|hold) {THESE}"),
    ("go", rf"(?:resume|continue|unpause|go on with|carry on with) {THESE}"),
    ("left", r"who(?:(?: is|'s) (?:speaking|talking)| speaks| talks| comes) next|who(?: is|'s) left to (?:speak|talk)|who (?:has not|hasn't) (?:spoken|talked) yet"),
    ("end", rf"(?:stop|end|cancel|finish) {THESE}"))]
NAME = r"(?-i:[^\W\d_a-z])[\w'-]*(?: (?-i:[^\W\d_a-z])[\w'-]*)?"
MORE = re.compile(rf"give (?:(?P<name>{NAME})|him|her|them) (?P<n>{N}) more (?P<unit>seconds?|secs?|minutes?|mins?)|give (?:(?P<name2>{NAME})|him|her|them) another (?P<unit2>minute)", re.I)
AWAY = re.compile(rf"(?:skip (?P<name>{NAME})|(?P<name2>{NAME}) (?:is not|isn't) (?:here|there|coming)(?: today)?)", re.I)


def seconds(n, unit):
    n = {"half a": .5, "one and a half": 1.5, "two and a half": 2.5}.get(n.lower()) or (int(n) if n.isdigit() else NUMBERS[n.lower()])
    return n * (60 if unit[0] in "mM" else 1)


def people(text):
    """The names in "Anna, Ben and me", or None when one of them is not written as a name."""
    out = [x.strip() for x in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", text.strip(" ,"))]
    if len(out) < 2 or not all(re.fullmatch(rf"{NAME}|me|myself", x) for x in out):
        return None
    return ["You" if x in ("me", "myself") else x for x in out]


def quick(text, names):
    """names: who has a turn in what is running, or nothing."""
    if len(text) > 400:
        return None
    text = TAIL.sub("", HEAD.sub("", " ".join(text.replace("\u2019", "'").split())))
    for share, rule in START:
        if m := rule.fullmatch(text):
            who = NUMBERS.get(m["count"].lower()) or (int(m["count"]) if m["count"].isdigit() else None) if m["count"] else people(m["who"])
            if not who:
                return None
            # "between Anna and Ben" may still go on with "and Cleo"
            return dict(act="start", who=who, **{"total" if share else "each": seconds(m["n"], m["unit"])}, **(dict(more=True) if text.endswith(m["who"]) else {}))
    if not names:
        return None
    if act := next((act for act, rule in SAYS if rule.fullmatch(text)), None):
        return dict(act=act)
    known = {n.casefold(): n for n in names}
    if m := MORE.fullmatch(text):
        name = m["name"] or m["name2"]
        if name and name.casefold() not in known:
            return None
        return dict(act="more", seconds=seconds(m["n"] or "a", m["unit"] or m["unit2"]), **(dict(name=known[name.casefold()]) if name else {}))
    if (m := AWAY.fullmatch(text)) and (m["name"] or m["name2"]).casefold() in known:
        return dict(act="away", name=known[(m["name"] or m["name2"]).casefold()])
    return None
