"""What people say about things that come round again, understood without a model. Only whole sentences, and only about things that are kept here.

A sentence and a name are compared by their words without endings, and nothing may be left over: "I watered the plants" and "the plants were watered" are "water the
plants", and "I watered the plants with Sam" goes to the planner.
"""
import re

ODD = dict(did="do", done="do", does="do", had="have", has="have", having="have", got="get", gotten="get", took="take", taken="take", fed="feed", swept="sweep", cut="cut", was="be", were="be", been="be", gave="give", given="give", put="put",
           made="make", ground="grind", wound="wind", bled="bleed", blew="blow", blown="blow", drove="drive", brought="bring", dealt="deal")
SAME = {"replac": "chang", "swap": "chang", "vacuum": "hoover"}          # by their stems. "I replaced the filter" is "change the filter"
FILLER = {"a", "an", "the", "my", "our", "some", "of", "all", "out"}
CARRY = {"do", "hav", "have", "get", "be"}      # "I had the car serviced", "I did the car service": what was done is the other word
NUMBERS = {w: n for n, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)} | {"a": 1, "an": 1}
DAYS = "monday|tuesday|wednesday|thursday|friday|saturday|sunday"
AGO = re.compile(rf"(?P<n>\d{{1,3}}|{'|'.join(NUMBERS)}) (?P<unit>day|week|month)s? ago")
WHEN = rf"(?:(?:on |last )?(?:{DAYS})|today|yesterday|this (?:morning|afternoon|evening)|{AGO.pattern.replace('?P<n>', '?:').replace('?P<unit>', '?:')})"
JUST = r"(?: just| already| also| finally)*"
DID = re.compile(rf"(?:i|we|i've|we've|i have|we have){JUST} (?P<what>[a-z][a-z' ]*?)(?: (?P<when>{WHEN}))?")
WAS = re.compile(rf"(?:the|my|our) (?P<what>[a-z][a-z' ]*? (?:was|were|has been|have been|got) [a-z]+)(?: (?P<when>{WHEN}))?")
LAST = re.compile(r"(?:when did (?:i|we) last|when was the last time (?:i|we)|how long (?:ago did (?:i|we)(?: last)?|(?:is it|has it been) since (?:i|we)(?: last)?)|when (?:do|should) (?:i|we)(?: have to| need to)?(?= .* (?:again|next)$)) (?P<what>[a-z][a-z' ]*?)(?: again| next)?|"
                  r"when (?:was|were) (?P<b>[a-z][a-z' ]*?) last (?P<c>[a-z]+)|when (?:is|are) (?P<d>[a-z][a-z' ]*?) due(?: again| next)?|(?:did|have) (?:i|we) (?P<e>[a-z][a-z' ]*?)(?: yet| already)")
DUE = re.compile(r"(?:what is|what's|whats|is anything|is there anything|anything|what's all) (?:due|overdue)(?: around the house| at home| in the house)?")
NOT_PAST = {"need", "feed", "bleed", "speed", "weed", "seed", "shed", "bed"}
PAST = {x for x in ODD if x not in ("does", "having", "been", "was", "were")}


def stem(word):
    """The word without its ending. It need not be a word any more, only the same for "change", "changed" and "changing"."""
    word = ODD.get(word, word)
    if re.search(r"[^aeiou]ie[sd]$", word) and len(word) > 4:
        word = word[:-3] + "y"
    elif re.search(r"[aeiouy].*ing$", word) and len(word) > 5:
        word = word[:-3]
    elif re.search(r"[aeiouy].*[^e]ed$", word) and len(word) > 4:
        word = word[:-2]
    elif re.search(r"(?:sh|ch|x|ss)es$", word):
        word = word[:-2]
    elif re.search(r"[^sui]s$", word) and len(word) > 3:
        word = word[:-1]
    word = re.sub(r"([^aeiou])\1$", r"\1", word)
    word = word[:-1] if word.endswith("e") and len(word) > 3 else word
    return SAME.get(word, word)


def content(text):
    """Its words that say something, without endings. The possessive goes: "the car's service"."""
    return frozenset(stem(x) for x in re.sub(r"'s\b", "", text).split() if x not in FILLER)


def which(text, known):
    """The one thing the words are about, or None. known: {name: its content}. All of its words have to be there, and no other."""
    said = content(text)
    hits = [name for name, words in known.items() if words and words <= said and said - words <= CARRY]
    return hits[0] if len(hits) == 1 else None


def step(text, known):
    """The step for a sentence, or None. more: it may still go on, so the ears wait: "I watered the plants" ... "yesterday"."""
    if not known or len(text) > 120:
        return None
    if DUE.fullmatch(text):
        return dict(act="due", more=True)       # "what is due" ... "in my calendar"
    if m := DID.fullmatch(text) or WAS.fullmatch(text):
        first, name = m["what"].split()[0], None if m["what"].split()[-1] in FILLER else which(m["what"], known)       # "I watered the" goes on
        if name and (m.re is WAS or first in PAST or first.endswith("ed") and first not in NOT_PAST):
            when = m["when"] or "today"
            return dict(act="done", name=name, day="today" if when.startswith("this ") else when.removeprefix("on "), **({} if m["when"] else {"more": True}))
        return None
    if m := LAST.fullmatch(text):
        name = which(m["what"] or m["b"] and f"{m['b']} {m['c']}" or m["d"] or m["e"], known)
        return dict(act="show", name=name) if name else None
    return None
