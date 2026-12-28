"""What people say about their habits, understood without a model. Only whole sentences, and only about habits that exist: "I ran into Sam" is none of them.

A sentence and a name are compared by their words without endings: "I went for a run", "I ran" and "my run" are all about "running".
"""
import re

ODD = dict(ran="run", went="go", gone="go", going="go", does="do", did="do", done="do", doing="do", had="have", having="have", took="take", taken="take", drank="drink", drunk="drink", ate="eat", eaten="eat", swam="swim", swum="swim",
           wrote="write", written="write", rode="ride", ridden="ride", slept="sleep", drew="draw", drawn="draw", sang="sing", sung="sing", made="make", fed="feed", meditation="meditate", read="read", practise="practice", practised="practice")
PAST = {x for x in ODD if x not in ("going", "does", "doing", "having", "meditation", "practise")}
NOT_PAST = {"need", "feed", "bleed", "speed", "breed", "seed", "weed"}
FILLER = {"a", "an", "the", "my", "some", "of"}
NUMBERS = {w: n for n, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)} | dict(a=1, an=1, another=1)
NUMBER = rf"(?:\d{{1,3}}|{'|'.join(NUMBERS)})"
UNIT = re.compile(rf"\b(?:({NUMBER}) )?(?:glass|cup|bottle|mug|pint)(?:e?s)? of ")
TWO_WORDS = re.compile(r"\b(?:(push|pull|sit) (ups?)|(?:work|works|worked|working) (out))\b")
WHEN = r"(?P<{}>today|yesterday)(?: (?:morning|afternoon|evening))?|this (?:morning|afternoon|evening)|tonight"
DID = re.compile(rf"(?:(?:{WHEN.format('a')}) )?(?:i|i've|i have)(?: just| already| also| finally)* (?P<what>.+?)(?: (?:once|(?P<twice>twice)|(?P<n>{NUMBER}) times))?(?: (?P<when>{WHEN.format('b')}))?")
DID_NOT = re.compile(r"i (?:didn't|did not) (?P<what>.+?) (?P<day>today|yesterday)(?: after all)?")
SPANS = {"today": "today", "yesterday": "yesterday", "this week": "week", "last week": "last week", "this month": "month", "last month": "last month", "this year": "year", "so far": "all", "in total": "all"}
SPAN = rf"(?: (?P<span>{'|'.join(SPANS)}))"
STREAK = re.compile(r"(?:(?:how(?:'s| is| are| long is| long are)|what(?:'s| is| are)|show me|tell me|tell me about|check) )?(?:my |the )(?:(?P<what>.+?) )?streaks?(?: going| doing| looking| at| now| so far)*|how many days in a row (?:did|have) i (?P<b>.+)")
OFTEN = re.compile(rf"(?:how (?:many times|often) (?:did|have) i (?P<a>.+?){SPAN}?)")
MUCH = re.compile(rf"how (?:much|many) (?P<a>.+?) (?:did|have) i (?P<b>\w+){SPAN.replace('<span>', '<much>')}")
YET = re.compile(r"(?:did|have) i (?P<what>.+?) (?P<day>today|yesterday)(?: yet| already)?")
STOP = re.compile(r"(?:stop|quit) (?:tracking|counting) (?P<what>.+?)(?: as a habit)?")
BACK = re.compile(r"(?:take back|undo|uncount) (?:(?:the|my|that|last) )*(?P<what>.+)")
START = re.compile(r"(?:start tracking|start to track|track|keep track of|begin tracking) (?P<what>.+?)(?: for me)?(?P<sure> as a (?:new |daily )?habit)?|(?:add|start|make|create) (?:a |the )?(?:new )?habit (?:called |named |of )?(?P<b>.+)")
# "Track running" is certain for these. "Track my package" and "track this stream" are somebody else's, so any other word needs "as a habit" or the planner.
PLAIN = "running,jogging,walking,hiking,swimming,cycling,climbing,stretching,yoga,pushups,situps,pullups,exercise,workouts,reading,writing,journaling,meditation,studying,flossing,vitamins,water,drinking water"


def stem(word):
    """The word without its ending. It need not be a word any more, only the same for "run", "runs" and "running"."""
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
    return word[:-1] if word.endswith("e") and len(word) > 3 else word


CARRY = {stem(x) for x in "go do have take drink eat play practice".split()}        # "I took my vitamins", "I played guitar": the habit is the other word


def content(text):
    """Its words that say something, without endings, and how many glasses or cups there were: 0 when it does not say, None when there were none."""
    text = TWO_WORDS.sub(lambda m: m[1] + m[2] if m[1] else "workout", text)
    text = re.sub(r"\b(went|gone|go)(?: out)? (?:to|for) ", r"\1 ", text)         # only there: "I had to run" is no run
    m = UNIT.search(text)
    many = m and (number(m[1]) if m[1] else 0)
    words = UNIT.sub("", text).split()
    return frozenset(stem(str(NUMBERS.get(x, x))) for x in words if x not in FILLER), many


def number(text):
    return int(text) if text.isdecimal() else NUMBERS[text]


def which(text, known):
    """The habit a text is about, or None. known: {name: its content}. There may be nothing in the text that belongs to neither the habit nor how one says it."""
    said, _ = content(text)
    hits = sorted((-len(stems), name) for name, stems in known.items() if stems and stems <= said and said - stems <= CARRY)
    return hits[0][1] if hits and (len(hits) == 1 or hits[0][0] < hits[1][0]) else None


SURE = {content(x)[0] for x in PLAIN.split(",")}


def step(text, known):
    """The step for a sentence, or None. more: it may still go on, so the ears wait: "I went running" ... "yesterday"."""
    if len(text) > 120:
        return None
    if m := START.fullmatch(text):
        what = re.sub(r"^(?:my|the) ", "", m["what"] or m["b"])
        fits = len(what.split()) < 5 and not re.search(r"\b(?:and|then|when|if|every|it|this|that|these|those)\b", what)
        return dict(act="start", name=what, more=True) if fits and (m["b"] or m["sure"] or content(what)[0] in SURE) else None
    if not known:
        return None
    if m := DID.fullmatch(text):
        first, name = m["what"].split()[0], None if m["what"].split()[-1] in FILLER else which(m["what"], known)       # "I read the" goes on
        if name and (first in PAST or first.endswith("ed") and first not in NOT_PAST):
            glasses, times = content(m["what"])[1], 2 if m["twice"] else m["n"] and number(m["n"])
            if glasses == 0 or glasses and times or m["a"] and m["when"]:
                return None             # "some glasses of water", "two glasses of water three times": let the planner think about it
            return dict(act="done", name=name, n=times or glasses or 1, day=m["a"] or m["b"] or "today", **({} if m["when"] else {"more": True}))
    if m := YET.fullmatch(text):
        name = which(m["what"], known)
        return dict(act="show", name=name, span=m["day"]) if name else None
    if m := OFTEN.fullmatch(text):
        name = which(m["a"], known)
        return dict(act="show", name=name, span=SPANS.get(m["span"], "all"), **({} if m["span"] else {"more": True})) if name else None
    if m := MUCH.fullmatch(text):
        name = which(f"{m['b']} {m['a']}", known)
        return dict(act="show", name=name, span=SPANS[m["much"]]) if name else None
    if m := STREAK.fullmatch(text):
        what = m["what"] or m["b"]
        name = what and which(what, known)
        return dict(act="show", name=name) if name else None if what else dict(act="show")
    for rule, act in ((DID_NOT, "less"), (STOP, "drop"), (BACK, "undo")):
        if (m := rule.fullmatch(text)) and (name := which(m["what"], known)):
            return dict(act=act, name=name, **({"day": m["day"]} if act == "less" else {}))
    return None
