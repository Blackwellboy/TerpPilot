"""Small things that have one usual way of being written, whatever the listener made of them: "a 54 year old man", "blood pressure is 140 over 90", "at 3.30 p.m.".

dictate.written() asks put() at each reading, behind the numbers. English only, no model. Each rule wants a sign around it that nothing else can be meant: a price is 3.30 as well, "he is 54 years old" has no hyphen,
and "140 over 90 days" is no blood pressure.
"""
import re

from words import DIGITS

_ONE, _MORE = ("|".join(w for w, n in DIGITS.items() if (0 < int(n) < 10) == small) for small in (True, False))
_SAID = rf"(?:(?:{_MORE})(?:[- ](?:{_ONE}))?|{_ONE})"
_SIZE = rf"(?:\d{{1,3}}|{_SAID})"
AGED = re.compile(rf"\b(?P<lead>(?:an?|the|this|that|my|your|his|her|our|their|every|each|another|\d+|{_ONE}) (?:[a-z]+ )?)??(?P<n>(?<![\d.,]){_SIZE})[- ](?P<unit>year|month|week|day)[- ]old(?P<many>s?)\b(?!-)", re.I)
UPPER = rf"(?:\d{{2,3}}|one (?:oh[- ](?:{_ONE})|{_SAID}))"
PRESSURE = re.compile(rf"\b(?P<cue>(?:blood pressure|BP)\b[^.!?\n]{{0,70}}?[ ,:])(?P<a>{UPPER}) over (?P<b>\d{{2,3}}|{_SAID})(?=[.,;!?)\n]|$| (?:and|but|or|to|today|yesterday|now|this|at|in the|on|with|when|before|after|lying|sitting|standing)\b)", re.I)
_CLOCK = r"(?P<h>[1-9]|1[0-2])\.(?P<m>[0-5]\d)"
HALFDAY = re.compile(rf"(?<![\w.,:$\u20ac\u00a3]){_CLOCK}(?= ?[ap]\.?m\b(?! i\b))", re.I)
MONEY = r"\b(?:stock|share|price|rate|euro|dollar|pound|index|market|trad\w+|cost\w*|paid|stood|sold)s?\b"
AT = re.compile(rf"(?P<cue>\b(?P<go>(?:leav|arriv)(?:e|es|ing)|left|arrived|departs?|departed|get up|wake up|meet|meeting|be there|pick (?:\w+ ){{1,3}}up) at |\b(?:at|by|until|till|around|before|after) ){_CLOCK}(?!\d|\.\d| ?(?:%|percent|per|euros?|dollars?|pounds?|cents|degrees|points|miles|met(?:er|re)s)\b| ?%)(?(go)|(?= (?:in the (?:morning|afternoon|evening)|tomorrow|tonight|sharp|o'clock)\b))", re.I)


def aged(m):
    """"A 54-year-old man" and "two 5-year-olds". Without a word like "a" in front it may be anything, and stays."""
    if not m["lead"] and not m["many"]:
        return m[0]
    return (m["lead"] or "") + "-".join((m["n"].replace(" ", "-"), m["unit"], "old" + m["many"]))


def tally(said):
    """"One forty" is 140 here, and "one oh five" is 105."""
    said = said.casefold()
    if said.isdigit():
        return int(said)
    first, _, rest = said.partition(" ")
    lone = lambda x: sum(int(DIGITS.get(w, 0)) for w in re.findall("[a-z]+", x))
    return 100 + lone(rest) if first == "one" and rest else lone(said)


def pressure(m):
    a, b = tally(m["a"]), tally(m["b"])
    return f"{m['cue']}{a}/{b}" if 60 <= a <= 260 and 30 <= b <= 160 and b < a else m[0]


def at_time(m):
    before = re.split(r"[.!?]\s|\n", m.string[:m.start()])[-1]
    return m[0] if re.search(MONEY, before, re.I) else f"{m['cue']}{m['h']}:{m['m']}"


def put(text):
    if " over " in text:
        for _ in range(3):                          # "from 150 over 95 to 140 over 90"
            text = PRESSURE.sub(pressure, text)
    if re.search(r"old", text, re.I):
        text = AGED.sub(aged, text)
    return AT.sub(at_time, HALFDAY.sub(r"\g<h>:\g<m>", text)) if re.search(r"\d\.\d\d", text) else text
