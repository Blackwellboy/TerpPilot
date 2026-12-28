"""Short sentences about checklists, understood without a model. When a sentence could mean anything else, it gives nothing and the planner decides.

The built-in lists keep what they always had: "my shopping list", "add milk to my list". New here are only a "checklist" with a name, and the lists that were made here.
"""
import re

HEAD = re.compile(r"^(?:(?:hey|ok|okay|alright|all right|now|and|then|so|please|just|terp ?pilot|terp|can you|could you|would you|will you|let's|lets|let us|i want to|i'd like to)\b[\s,.!]*)+", re.I)
TAIL = re.compile(r"(?:[\s,]+(?:please|right now|now|for me|with me|thanks|thank you|terp ?pilot|terp))*[\s,.!?]*$", re.I)
WORD = r"(?!(?:with|and|that|which|from|on|in)\b)[\w'-]+"
NAME = rf"(?P<name>{WORD}(?: {WORD}){{0,3}})"
MAKE = [re.compile(x, re.I) for x in (
    rf"(?:make|create|start|set up|write)(?: me)? a(?: new)? checklist (?:called|named|for) {NAME}(?: with|:|,| -) ?(?P<items>.+)",
    rf"(?:make|create|start|set up|write)(?: me)? an?(?: new)? {NAME} checklist(?: with|:|,| -) ?(?P<items>.+)")]
WHOSE = r"(?:my |the |our )"
START = re.compile(rf"(?:start|begin|run|do|go through|run through|go on with|continue|resume)(?: with)? {WHOSE}(?P<name>.+?) (?:check)?list|(?:start|begin|run|go through|go on with|continue|resume) the checklist (?:for |called )(?P<name2>.+)", re.I)
LISTS = re.compile(r"(?:what|which) checklists (?:do i have|are there|have i got)|what are my checklists|(?:show|read|tell)(?: me)? (?:all )?my checklists", re.I)
LEFT = re.compile(rf"what(?:'s| is) (?:still )?(?:left|missing|open)(?: on {WHOSE}(?:(?P<name>.+?) )?(?:check)?list)?", re.I)
OF_IT = r"(?: (?:the|this|my) checklist)"
# Only while one is being gone through. "Next", "skip", "skip this", "got it" and "I'm done" are not here: they are for the music, for nobody, or they mean the whole of it
SAYS = [(act, re.compile(x, re.I)) for act, x in (
    ("done", r"done|(?:that|this|it)(?:'s| is| one is| one's) (?:done|packed|ticked|checked)|(?:check|checked|packed)|(?:tick|check) (?:it|that|this|that one|this one)(?: off)?|(?:tick|check) off (?:that|this)(?: one)?"),
    ("skip", r"(?:skip|leave) (?:the|this|that) item(?: for (?:now|later))?|leave (?:it|that|this)(?: one)? for now|(?:skip|leave) (?:it|that|this)(?: one)? for later|(?:that one |this one )?later"),
    ("back", r"(?:untick|uncheck) (?:it|that|that one|the last one)|(?:that|the last) one (?:is not|isn't|was not|wasn't) done"),
    ("over", rf"(?:start|begin){OF_IT} (?:over|again|from the (?:start|beginning))|(?:reset|untick){OF_IT}"),
    ("end", rf"(?:stop|end|leave|pause|put away|close){OF_IT}"))]
ITEM = [re.compile(x, re.I) for x in (r"(?:the |my )?(?P<item>.+?)(?: is| are|'s)? (?:done|packed|ticked|checked)", r"(?:tick|check|cross) off (?:the |my )?(?P<item>.+)", r"(?:tick|check|cross) (?:the |my )?(?P<item>.+) off", r"done with (?:the |my )?(?P<item>.+)")]
LOOSE = re.compile(r"\b(?:this|that|these|those|here|there|it|them|they|everything|anything|something|whatever|what|which|items?|things?|steps?|points?|stuff|usual|same|wait|actually|sorry|page|screen|email|website|if|then|when|because|so|from|like|need|should|go through)\b|\?", re.I)


def flat(text):
    """How two names are compared: small letters, no signs."""
    return " ".join(re.sub(r"[^\w' ]+", " ", text.casefold().replace("\u2019", "'")).split())


def title(name):
    """"My Packing list" is "packing"."""
    return re.sub(r"^(?:(?:my|the|our|a) (?=\S))?(?:(?:check ?)?list$)?|(?<=\S) (?:check ?)?list$", "", flat(name)).strip()


def pieces(text):
    """The things in "passport, charger and socks", or None when it is not certain where one ends."""
    parts = re.split(r"\s*[,;]\s*", text.strip(" .,!;"))
    last = re.split(r"\s+and\s+", re.sub(r"^and\s+", "", parts.pop(), flags=re.I), flags=re.I)
    parts = [p.strip() for p in parts + last]
    if len(parts) < 2 or any(not p or len(p.split()) > 5 or LOOSE.search(p) or re.search(r"\band\b", p, re.I) for p in parts):
        return None                             # one long piece is a list that was written down without commas
    return parts


def quick(text, names, items):
    """names: the lists there are. items: what is not ticked on the one that is being gone through, or None when none is."""
    if len(text) > 600:
        return None
    text = TAIL.sub("", HEAD.sub("", " ".join(text.replace("\u2019", "'").split())))
    for rule in MAKE:
        if m := rule.fullmatch(text):
            got = pieces(m["items"])
            name = title(m["name"])
            return dict(act="make", name=name, items=got, more=True) if got and name and not LOOSE.search(name) else None
    if LISTS.fullmatch(text):
        return dict(act="lists")
    if m := START.fullmatch(text):
        name = title(m["name"] or m["name2"])
        return dict(act="start", name=name) if name in names else None
    if m := LEFT.fullmatch(text):
        if m["name"]:
            return dict(act="left", name=title(m["name"])) if title(m["name"]) in names else None
        return dict(act="left") if items is not None and (" on " not in text or "checklist" in text.casefold()) else None
    if items is None:
        return None
    if act := next((act for act, rule in SAYS if rule.fullmatch(text)), None):
        return dict(act=act)
    for rule in ITEM:
        if (m := rule.fullmatch(text)) and flat(m["item"]) in {re.sub(r"^(?:the|my) ", "", flat(x)) for x in items}:
            return dict(act="done", item=m["item"])
    return None
