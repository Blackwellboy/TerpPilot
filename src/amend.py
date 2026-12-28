"""Changing a saved routine in his own words, without a model: "add mute Discord to stream mode after the OBS step", "swap step two and three", "rename stream mode to go live".

    quick(said, routines, raw, recent)   what he wants changed, as an edit. Nothing unless every word of it is understood
    apply(steps, edit, names)            the steps as they are afterwards
    pick(edit, said)                     his answer when two steps fitted: the edit he means
    told(name, steps)                    a routine read out

An edit is a dict with "act" and "name". Steps count from 0:
    insert at, steps | move step, to (its place afterwards) | swap step, to | replace step, steps | remove step | rename new | copy new | tell
    which choices, edits, say            more than one step fits: say asks him, edits has the finished edit for each choice

He may correct himself: "remove step two, no wait, step three, from stream mode" is step three. What he took back is never done: if it is not clear what the new words replace, the model decides.

recent is the routine that was talked about last. With it "remove step two" is enough, but the word "step" or "routine" has to be there.
Nothing is saved here, and what he adds goes through the same door as every request when the routine runs.
"""
import functools
import re

import reflex
import when
import words

MOST = 25                       # steps in a routine, as in habits.py
LONG = 120                      # words in a sentence. A longer one is no order to change a step
LEAD = re.compile(r"(?:(?:hey|hi|ok|okay|alright|please|terp ?pilot|terp|now|and|also|then|so|actually|just|can you|could you|would you|will you|i want you to|i need you to|i'd like you to|i want to|i'd like to|i would like to|go ahead and|let's|lets) )+")
TAIL = re.compile(r"(?: (?:please|thanks|thank you|for me|real quick|if you can|if you could|terp ?pilot|terp))+$")
# Things have names like these as well: "add call Sam to my notes" is about his notes, also when a routine has that name. "The notes routine" is one
PLACES = set("list lists note notes calendar agenda schedule tasks task todo todos reminder reminders cart basket playlist queue favorites favourites bookmarks inbox shopping groceries document doc page sheet spreadsheet table file files folder folders "
             "downloads desktop documents pictures startup start menu taskbar tray chat channel server group team meeting call project board report slides presentation email mail message contacts clipboard home library wishlist "
             "discord spotify obs twitch youtube chrome edge firefox notepad word excel powerpoint outlook slack teams notion gmail steam zoom music photos obsidian trello github".split())
VERBS = set("open close start stop launch mute unmute turn set play pause resume switch show hide go search read write type send tell say ask wait click press maximize minimise minimize maximise move put bring take dim lower raise lock empty "
            "refresh reload run check join leave record save copy delete clear enable disable connect disconnect make create draw scroll find look google call text message email remind wake skip select quit kill begin end change resize snap shut "
            "restart sort clean download upload print log sign visit repeat post reply if activate deactivate archive mark fill paste rename share".split())
NOUNY = re.compile(r"(?:show|play|check|text|call|run|print|copy|start|end|set|save|record|log|sign|draw|search|stop|email|message|mark|post|open) (?:notes|dough|dates?|marks?|messages|logs?|house|times?|lists?|buttons?|lines?|issues|points?|sheets?|books?|rooms?|club|addresses|offs?|outs?|cards?)")       # "show notes" and "check marks" are things
TEXTY = set("write type say tell ask send message text email reply post remind".split())       # an "and" behind these may be part of what is written
SOUGHT = set("search google find look play".split())      # and here a part of what is looked for: "salt and pepper". "And then" is not
LOOSE = re.compile(r"\b(?:it|its|that|them|there|this|those|these)\b")
DOING = {"opening": "open", "muting": "mute", "unmuting": "unmute", "launching": "launch", "turning": "turn", "switching": "switch", "pausing": "pause", "closing": "close", "starting": "start", "stopping": "stop", "playing": "play", "setting": "set", "checking": "check"}
DOES = {v[:-1] + "ies" if v.endswith("ry") else v + ("es" if v.endswith(("s", "sh", "ch", "x", "o")) else "s"): v for v in VERBS}
SMALL = set("the a an my your our that this it one up is to of in on at for and with step thing part bit you i".split())

ORD = when.any_of(when.UNITS) + r"|\d\d?(?:st|nd|rd|th)"
CARD = rf"\d\d?|(?:{when.any_of(reflex.TENS)})(?: (?:{when.any_of(list(reflex.NUMBERS)[1:10])}))?|{when.any_of(list(reflex.NUMBERS)[1:])}"
ITEM = r"(?:steps?|one|thing|item|action)"
NTH = re.compile(rf"(?:steps?(?: number| no)? (?P<n>{CARD}|to|too|for|won)|number (?P<n2>{CARD})|(?:very )?(?P<o>{ORD}|last|final) (?P<i>{ITEM})|(?:(?P<b>{ORD}) (?:to |from (?:the )?)?last|next to last) (?P<i2>{ITEM}))")
BY_WORDS = re.compile(r"(?P<a>.+) step|step (?:that says|that|which|where (?:you|it|i|we)|with|about|called|named|for|to) (?P<b>.+)")
EDGE = re.compile(r"(?P<how>at|to) the (?:very )?(?:(?P<start>beginning|start|top|front)|end|bottom|back)")
NEXT_TO = re.compile(r"(?:right |just |directly |immediately |straight )?(?P<side>before|after|behind|ahead of) (?P<ref>.+)")
SPOT = re.compile(rf"as (?:the |its |a )?(?:very )?(?:(?P<o>{ORD}|last|final)(?: {ITEM})?|(?:step )?(?:number )?(?P<n>{CARD}))")
PLACE = re.compile(rf"to (?:(?:step|position|place|spot|slot|number)(?: number)? (?P<n>{CARD})|(?:the |be the )?(?P<o>{ORD}|last|final) (?:step|position|place|spot|slot|one))")
A_STEP = re.compile(r"(?:a|an|another|one more|the|this)(?: (?:new|extra|other|additional))? steps?")
BEHIND = re.compile(r"(?:that says|which says|that|which|to say|to|called|named|saying|where you|where it) ")
ADD = re.compile(r"(?:add|insert|put|include|append|stick|slip|squeeze)(?: in)? ")
REMOVE = re.compile(r"(?P<v>remove|delete|drop|take|get rid of|cut|erase|kick|leave|scrap) (?P<first>out )?(?P<a>.+?)(?P<out> out| away| off)?")
REPLACE = re.compile(r"(?P<v>replace|change|swap|switch|exchange|make|turn|edit|update) ")
BETWEEN = dict(replace=("with", "by"), change=("to", "into"), swap=("for", "with"), switch=("to", "for"), exchange=("for", "with"), turn=("into",), edit=("to",), update=("to",))
SWAP = re.compile(r"(?:swap|switch|exchange|flip|trade)(?: around)? (?:the (?:order|places?|positions?) of )?(?P<x>.+?)(?: (?:around|places|over))?")
MOVE = re.compile(r"(?P<v>move|put|shift|bring|push|make|do) ")
NUDGE = re.compile(r"(?:(?:one|a) (?:step |place |spot )?)?(?P<d>up|down)(?: (?:by )?(?:one|a)(?: step| place| spot)?)?")
ANOTHER = re.compile(r"\b(?:steps?|before|after)\b")
AND_THEN = re.compile(rf"(?:^|(?<= ))(?:and then|and|then) (?:also )?(?=(?:{when.any_of(VERBS)}) \S)")

# He corrects himself. "No" and "sorry" can also be something that is written or played, so not every one of them counts: see slip()
SLIP = re.compile(r"(?:^|(?<= ))(?:(?:oh|ah|and|but|well) (?!wait ))?(?:(?:no(?! longer\b)|nope|nah|sorry|wait|actually|oops|whoops|correction|my bad|my mistake|hold on|hang on|or rather|i mean|i meant|i mean to say|i meant to say|scratch that|strike that|make that|not that|excuse me|pardon)(?: |$))+")
GONE = re.compile(r"\b(?:never ?mind|forget (?:it|that|about it)|cancel (?:it|that)|(?:don't|do not|dont) do (?:it|that)|(?<!do )(?<!is )(?<!are )(?<!does )(?<!if )not)\b|\b(?:don't|do not|dont)$")
UMS = set("um umm uhm uh uhh erm hmm hm mhm".split())
TWICE = set("the a in from of add remove delete move step swap replace rename insert".split())        # said twice by accident. "To to" is "two to", and "bye bye" is a song
EDITS = set("add insert put include append remove delete drop take move shift swap switch exchange replace change rename copy duplicate edit update get".split())
EDGES = r"the (?:very )?(?:beginning|start|top|front|end|bottom|back)"
KINDS = dict(step=rf"(?:the |my )?(?:{NTH.pattern.replace('?P<', '?P<_')}|(?!step )(?:(?!(?:to|and|before|after|in|from|step) )[^ ]+ ){{1,4}}step)|the (?:{ORD}|last)", edge=EDGES, place=rf"(?:at|to) {EDGES}|(?:before|after|behind|between) .+|as .+|to (?:step|position|place|spot|slot|number) .+",
             number=rf"(?:{CARD})(?: percent| seconds| minutes)?", order=ORD, thing=r"(?:the|my) (?:(?!(?:to|and|before|after|in|from|step|at) )[^ ]+ ?){1,4}")
PLACED = re.compile(rf" (?:(?:at|to) {EDGES}|before|after|behind|between|as)\b")

END = r"(?: (?:from now on|instead|now))?"
RENAME = [re.compile(x) for x in (rf"(?:re ?name|retitle) @ (?:to|as|into) (?P<new>.+?){END}", rf"change the name of @ (?:to|into) (?P<new>.+?){END}", rf"change @'s name (?:to|into) (?P<new>.+?){END}", rf"(?:re ?name) @'s name to (?P<new>.+?){END}",
                                  r"call @ (?P<new>.+?) (?:from now on|instead)", rf"@ should (?:now )?be (?:called|named|renamed to) (?P<new>.+?){END}", r"give @ (?:the name|a (?:new|different|better) name(?: called)?) (?P<new>(?!(?:for|and|or|to|like|which|so|if|when|because|soon|tomorrow|later|today)\b).+)",
                                  r"from now on (?:call @|@ (?:is|will be|should be) (?:called|named)) (?P<new>.+)", r"@ is (?:now|from now on) (?:called|named) (?P<new>.+)")]
NAMED = r"(?:called|named|and (?:call|name) (?:it|that|the copy)|under the name(?: of)?)"
COPY = [re.compile(x) for x in (rf"(?:copy|duplicate|clone) @ (?:as|{NAMED}|(?:to|into|as) (?:a|another) (?:new )?(?:routine|one) {NAMED}) (?P<new>.+)", rf"(?:make|create|save|give me) (?:a|another) (?:copy|duplicate) of @ (?:as|{NAMED}) (?P<new>.+)",
                                rf"(?:make|create) (?:a|another) (?:new )?routine {NAMED} (?P<new>.+) (?:from|as a copy of|based on) @",
                                rf"(?:make|create|give me) (?:a|another) (?:new |second )?(?:routine|one) (?:just |exactly )?(?:like|the same as|identical to) @ (?:but )?{NAMED} (?P<new>.+)", r"(?:copy|duplicate|clone) @ (?:to|into|as) (?P<alike>.+)")]
TIMED = re.compile(rf" (?:at (?:(?:{CARD})\b.*|noon|midnight)|every .+|tomorrow|tonight|daily)$")
OFF = r"(?P<more> any ?more| any longer| now)?(?P<out> (?:so |and |please )?(?:take|remove|delete|drop|leave|cut|get rid of) (?:it|that)(?: out| away)?)?"
NO_MORE = re.compile(rf"i (?:don't|dont|do not|no longer) (?:want|need) (?:you to |it to )?(?P<a>.+?) (?:in|from|as part of) @{OFF}")
# "It doesn't open Discord anymore" is a complaint: something is broken. Only "need" and "should" are about the list
NOT_IN = re.compile(rf"@ (?:(?P<not>doesn't|doesnt|does not|no longer) needs? (?:to )?|(?:shouldn't|shouldnt|should not) (?:have (?:to )?|include )?)(?P<a>.+?){OFF}")
STEPS = r"(?:(?:all|all of|the|every|each) ){0,3}steps?"
OUT = r"(?: (?:out loud|out|aloud|back|to me|again))*"
TELL = [re.compile(x) for x in (r"(?:what's|what is|whats|what are) (?:all )?(?:in|inside|part of) @", r"what @ (?:does|has|contains)(?: again)?", rf"(?:what's|what is|whats|what are) {STEPS} (?:in|of|for|from) @", r"(?:what's|what is|whats) (?P<ref>.+) (?:in|of) @", r"(?:what's|what is|whats) (?P<ref2>.+)",
                                r"what (?:does|will|would) @ do(?: again| exactly)?", r"(?:what|which|how many) steps (?:does|do|has) @ (?:have|got|contain|include|do)(?: in it)?(?: again)?", r"(?:what|which|how many) steps (?:are|are there|do i have) in @(?: again)?", r"what (?:does|do) @ (?:contain|include|consist of)",
                                rf"(?:read|tell|give|show|list)(?: me)?(?: out)? {STEPS} (?:in|of|for|from) @{OUT}", rf"(?:read|tell|give|show|list)(?: me)?(?: out)? @'s steps{OUT}", rf"(?:read|recite)(?: me)?(?: out)? @{OUT}", r"(?:what are|list|read|show me|read me) @'s steps", r"(?:walk|take) me through @", r"describe @",
                                rf"(?:go|walk me|take me|talk me) through {STEPS} (?:in|of|for|from) @", r"how many steps (?:are|are there|does|do i have) (?:in )?@(?: have)? and what are they")]

# Whole sentences with @ for the routine, where the words around it say what is meant
START = r"(?P<start>start|begin|open)|end|finish|close"
FRAME = [re.compile(x) for x in (rf"@ should (?:always |now )?(?:{START}) with (?P<x>.+)", rf"(?:i want|i'd like|i would like|get) @ to (?:always )?(?:{START}) with (?P<x>.+)", rf"(?:have|let|make) @ (?:{START}) with (?P<x>.+)")]
TACK = re.compile(r"(?:tack|tag|stick|throw|pop|put|add) (?P<x>.+) on(?:to)? (?:the )?(?:very )?(?:(?P<start>beginning|start|top|front)|end|bottom|back) of @")
NEW_NTH = re.compile(rf"(?:add|insert|put|include|give) (?:a |another )(?:new |extra )?(?P<o>{ORD}|last|final) step (?:to|in|into) @ (?P<x>.+)")
FIRST = re.compile(r"(?:(?:in|for) @ do (?P<a>.+?)|do (?P<b>.+?)) (?P<to>first|last)(?: in @)?")
TRADE = re.compile(r"(?:make|have|let) (?P<x>.+) (?:of|in) @ (?:trade|switch|swap|change) (?:places|positions|spots)")
WRONG = re.compile(r"@ has (?P<x>.+?) (?:in )?(?:the )?(?:wrong way (?:round|around)|wrong order|backwards|mixed up|reversed) (?:so |and )?(?:please )?(?:swap|switch|flip) (?:them|those|those two|the two|these)(?: around| over| round)?")
SHOULD_BE = re.compile(r"(?P<a>.+) (?:of|in) @ should (?:now )?be (?P<x>(?!open (?:longer|by|at|when|until|till|before|after|for|all|already|first|last)\b).+?)(?P<i> instead)?")
USE = re.compile(r"(?:for|as) (?P<a>.+) (?:of|in) @ (?:use|do|have|put) (?P<x>.+) instead")
FROM_NOW = re.compile(r"(?:^from now on(?= )|(?<= )(?:from now on|for good|permanently)$)")


# ---- his own spelling --------------------------------------------------------
def spots(raw):
    """Every word of the raw text as words.clean() has it, and where it stands."""
    out = []
    for m in re.finditer(r"(?<=\w)\+\+(?!\w)|(?:[^\W_]|['\u2019\u0300-\u036f])+", raw):
        got = ["plus", "plus"] if m[0] == "++" else words.clean(m[0])
        out += [(x.strip("'"), m.start(), m.end()) for x in got if x.strip("'")]
    return out


class Line:
    """The sentence in words, and what stands behind them in his spelling."""

    def __init__(self, said, raw):
        self.words, self.raw, all_ = said.split(), raw, spots(raw)
        n, k = len(self.words), [x for x, _, _ in all_]
        at = next((i for i in range(len(k) - n + 1) if k[i] == self.words[0] and k[i:i + n] == self.words), None) if n else None
        self.at = None if at is None else [(a, b) for _, a, b in all_[at:at + n]]

    def text(self, a, b):
        """Words a to b as he wrote them: "open C:/work", "set it to 30%", without the quotes around all of it."""
        if self.at is None:
            return " ".join(self.words[a:b])
        i, j = self.at[a][0], self.at[b - 1][1]
        while i and not self.raw[i - 1].isspace() and (a == 0 or i > self.at[a - 1][1]):
            i -= 1
        while j < len(self.raw) and not self.raw[j].isspace() and (b == len(self.at) or j < self.at[b][0]):
            j += 1
        out = " ".join(self.raw[i:j].split()).lstrip(",;:!?-\u2013\u2014 ").rstrip(".,;:!?-\u2013\u2014 ")
        for x, y in ('""', "''", "\u201c\u201d", "\u2018\u2019", "()"):
            if out[:1] == x and out[-1:] == y and len(out) > 2 and x not in out[1:-1] and y not in out[1:-1]:
                out = out[1:-1]
            elif out[:1] == x and y not in out[1:]:
                out = out[1:]
            elif x != "'" and out[-1:] == y and x not in out[:-1]:
                out = out[:-1]
        return out.rstrip(".,;:!? ")


class Part:
    """What is left of the sentence without the name of the routine."""

    def __init__(self, line, at):
        self.line, self.at = line, at           # the numbers of the words; None is a "the" that was put in
        self.words = ["the" if i is None else line.words[i] for i in at]
        self.said = " ".join(self.words)

    def cut(self, a, b=None):
        return Part(self.line, self.at[a:b])

    def text(self):
        """In his spelling, or nothing if the name stood in the middle of it."""
        ok = self.at and None not in self.at and self.at[-1] - self.at[0] == len(self.at) - 1
        return self.line.text(self.at[0], self.at[-1] + 1) if ok else ""

    def comma(self, k):
        at, line = self.at, self.line
        return bool(line.at) and bool(re.search(r"[,;]", line.raw[line.at[at[k - 1]][1]:line.at[at[k]][0]]))

    def behind(self, m):
        """What comes after this match at its beginning."""
        return self.cut(len(self.said[:m.end()].split()))

    def inside(self, m, group):
        a = len(self.said[:m.start(group)].split())
        return self.cut(a, a + len(m[group].split()))


# ---- which step --------------------------------------------------------------
def count(text):
    """5 for "five" and "5"; and "step to" is how "step two" is often heard."""
    return reflex.number({"to": "two", "too": "two", "for": "four", "won": "one"}.get(text, text)) or 0


def order(text):
    return when.UNITS.get(text) or int(re.sub(r"\D", "", text) or 0)


def stem(w):
    w = w.removesuffix("'s")
    short = re.sub(r"(?:ing|ed|e)$" if not w.endswith("s") else r"(?:es|s)$", "", w) if len(w) > 4 else w[:-1] if len(w) == 4 and w[-1] == "e" else w
    return short[:-1] if len(short) > 3 and short[-1] == short[-2:-1] else short


def fits(want, steps):
    """The steps he may mean by these words: the whole step, or a piece of it, or all of the words in it."""
    keys, said = [words.clean(x) for x in steps], [x for x in want.split() if x not in SMALL]
    if not said:
        return []
    want = " ".join(re.sub(r"^(?:the|my|a|an) ", "", want).split())
    return [n for n, x in enumerate(keys) if " ".join(x) == want] or [n for n, x in enumerate(keys) if f" {want} " in f" {' '.join(x)} "] or [n for n, x in enumerate(keys) if {stem(y) for y in said} <= {stem(y) for y in x}]


def ref(said, steps, bare=True):
    """(numbers of the steps that fit, whether he called it a step). bare: its words alone are enough, "OBS". A number that is too high stays: apply() tells him."""
    said = re.sub(r"^(?:the|my|its|that|your) ", "", said)
    if m := NTH.fullmatch(said):
        if not bare and (m["n2"] or (m["i"] or m["i2"] or "step")[:4] != "step"):
            return None
        last = m["o"] in ("last", "final")
        n = count(m["n"] or m["n2"]) if m["n"] or m["n2"] else len(steps) if last else order(m["o"]) if m["o"] else len(steps) + 1 - (order(m["b"]) if m["b"] else 2)
        return ([n - 1], True) if n > 0 else None
    if (m := re.fullmatch(rf"(?P<o>{ORD}|last|final) (?P<w>.+) step", said)) and len(hits := fits(m["w"], steps)) > 1:       # "the second Discord step"
        n = len(hits) if m["o"] in ("last", "final") else order(m["o"])
        return ([hits[n - 1]], True) if 0 < n <= len(hits) else None
    if (m := BY_WORDS.fullmatch(said)) and (hits := fits(m["a"] or m["b"], steps)):
        return hits, True
    if bare and not set(said.split()) <= VERBS | SMALL and (hits := fits(said, steps)):
        return hits, False
    return None


def where(said, steps, bare=True, of=False):
    """(places between the steps, the steps they stand next to, whether he called it a step). of: "to the end" is a place, because "of stream mode" comes next."""
    if m := EDGE.fullmatch(said):
        return None if m["how"] == "to" and not of else ([0 if m["start"] else len(steps)], [], False)
    if said == "first":
        return [0], [], False
    if m := SPOT.fullmatch(said):
        n = len(steps) + 1 if m["o"] in ("last", "final") else order(m["o"]) if m["o"] else count(m["n"])
        return ([n - 1], [], "step" in said) if n else None
    if (m := NEXT_TO.fullmatch(said)) and (r := ref(m["ref"], steps, bare)):
        return [n + (m["side"] in ("after", "behind")) for n in r[0]], r[0], r[1]
    if said.startswith("between ") and (two := pair(said[8:], steps, bare)) and len(two[0][0]) == len(two[1][0]) == 1 and abs(two[0][0][0] - two[1][0][0]) == 1:
        return [max(two[0][0][0], two[1][0][0])], [], two[0][1] and two[1][1]
    return None


def pair(said, steps, bare=True):
    """Two steps: "step two and three", "the first and the last step", "OBS and Discord"."""
    if m := re.fullmatch(r"(?:the )?(first|last) two steps", said):
        return [([n], True) for n in ((0, 1) if m[1] == "first" else (len(steps) - 2, len(steps) - 1))] if len(steps) > 1 else None
    for m in re.finditer(r" (?:and|with) ", said):
        a, b = re.sub(r"^steps ", "step ", said[:m.start()]), re.sub(r" steps$", " step", said[m.end():])
        if re.match(r"step ", a) and re.fullmatch(CARD, b):
            b = "step " + b
        if b.endswith(" step") and re.fullmatch(rf"(?:the )?(?:{ORD}|last)", a):
            a += " step"
        x, y = ref(a, steps, bare), ref(b, steps, bare)
        if x and y and x[0] != y[0]:
            return x, y
    return None


def asks(name, steps, hits, make):
    """The edit, or a question if more than one step fits."""
    edits = [make(n) for n in hits]
    if None in edits or len(hits) > 6:
        return None
    if len(edits) == 1:
        return edits[0]
    some = [f"step {n + 1}, {brief(steps[n])}" for n in hits]
    return dict(act="which", name=name, choices=list(hits), edits=edits, say=f"Which one do you mean: {', '.join(some[:-1])}, or {some[-1]}?")


def pick(edit, said):
    """His answer to that question: "step four", "the second one", "the mute one"."""
    said = TAIL.sub("", LEAD.sub("", said + " ", 1).strip())
    said = re.sub(r"^(?:i mean|i meant|it's|that's) ", "", said)
    choices, edits = edit["choices"], edit["edits"]
    if m := re.fullmatch(rf"(?:the )?(?P<o>{ORD}|last)(?: one)?", said):
        n = len(edits) if m["o"] == "last" else order(m["o"])
        return edits[n - 1] if 0 < n <= len(edits) else None
    if m := re.fullmatch(rf"(?:the )?(?:(?:step |number )*(?P<n>{CARD})|(?P<o>{ORD}) step)", said):
        n = (count(m["n"]) if m["n"] else order(m["o"])) - 1
        return edits[choices.index(n)] if n in choices else None
    some = re.findall(r"step \d+, (.*?)(?=, (?:or )?step \d+, |\?$)", edit["say"])
    hits = fits(re.sub(r" (?:one|step)$", "", said), some)
    return edits[hits[0]] if len(hits) == 1 and len(some) == len(edits) else None


# ---- what to do in it --------------------------------------------------------
def requests(part, names, step=False, does=False):
    """The steps he says, in his spelling, or nothing if this is no request. step: he called it a step. does: "that opens Spotify"."""
    part = part.cut(0, len(re.sub(r"(?: (?:instead|too|as well|also))+$", "", part.said).split()))
    said = part.said
    if not said or not part.text() or ANOTHER.search(said) or part.words[0] not in TEXTY and re.search(r" (?:instead of|rather than) ", said):
        return []
    forms = {**(DOING if step else {}), **(DOES if does else {})}
    first = forms.get(part.words[0], part.words[0])
    if first not in VERBS and said not in names and not (step and not does) or not step and NOUNY.fullmatch(said) or len(part.words) == 1 and first in VERBS and not step:
        return []
    cuts, out = [0], []
    if any(re.search(rf" (?:to|in|into) (?:the |my )?{re.escape(x)}(?: routine)?$", said) for x in names - PLACES):
        return []                               # "add open Spotify to stream mode in focus mode": which of the two?
    if first not in TEXTY and first != "if":
        plain = " ".join(forms.get(x, x) for x in part.words)
        joins = [(len(plain[:m.start()].split()), len(plain[:m.end()].split())) for m in AND_THEN.finditer(plain)]
        joins += [(k, k) for k in range(1, len(part.words) - 1) if part.comma(k) and plain.split()[k] in VERBS]
        for a, b in sorted(joins):
            if a and (first not in SOUGHT or part.words[a:b][-1:] == ["then"]) and not LOOSE.search(" ".join(part.words[b:])):
                cuts += [a, b]
                if plain.split()[b] in TEXTY:
                    break
    for a, b in zip(cuts[::2], cuts[1::2] + [None]):
        piece = part.cut(a, b)
        text, verb = piece.text(), forms.get(piece.words[0])
        out.append(re.sub(r"^\S+", verb, text) if verb else text)
    return out if all(out) else []


def insert(name, steps, part, names, how, sure, virtual):
    """"add X to it", "add X after the OBS step", "add a step at the end that opens X", "after step two, add X"."""
    bare, of = not virtual, how == "of"
    make = lambda spot, new: asks(name, steps, spot[1] or [0], lambda n: dict(act="insert", name=name, at=spot[0][spot[1].index(n) if spot[1] else 0], steps=new))
    if m := ADD.match(part.said):
        if how and how not in ("to", "in", "into", "inside", "within", "of"):
            return None
        body = part.behind(m)
        if s := re.match(A_STEP.pattern + r"(?= )", body.said):
            rest = body.behind(s)
            for j in range(1, len(rest.words)):         # "a step after step two that opens Spotify"
                if spot := where(" ".join(rest.words[:j]), steps, bare, of):
                    more = rest.cut(j)
                    b = BEHIND.match(more.said)
                    new = requests(more.behind(b) if b else more, names, bool(b) or more.words[0] in VERBS, bool(b) and b[0] in ("that ", "which "))
                    if new:
                        return make(spot, new)
            b = BEHIND.match(rest.said)
            body, step, does = rest.behind(b) if b else rest, True, bool(b) and b[0] in ("that ", "which ")
        else:
            step = does = False
            if virtual and not re.search(r"\bstep\b", body.said):
                return None
        for j in range(1, len(body.words)):
            spot = where(" ".join(body.words[j:]), steps, bare, of)
            if spot and (not virtual or spot[2] or step) and (new := requests(body.cut(0, j), names, step or sure == "routine" and body.words[0] in DOING, does)):
                return make(spot, new)
        if body.words[-1] == "last" and part.words[0] == "put":
            body = body.cut(0, -1)
        elif of or part.said.startswith("put") and how not in ("to", "in", "into", "inside"):
            return None
        if virtual and (body.words[0] not in VERBS and (not does or body.words[0] not in DOES)):
            return None
        new = requests(body, names, step or sure == "routine" and body.words[0] in DOING, does)
        return dict(act="insert", name=name, at=len(steps), steps=new) if new else None
    for j in range(2, len(part.words) - 1):
        rest = part.cut(j)
        if (m := ADD.match(rest.said)) and (spot := where(" ".join(part.words[:j]), steps, bare, of)) and (not virtual or spot[2]):
            rest = rest.behind(m)
            s = re.match(A_STEP.pattern + r"(?= )", rest.said)
            rest = rest.behind(s) if s else rest
            b = s and BEHIND.match(rest.said)
            new = requests(rest.behind(b) if b else rest, names, bool(s), bool(b) and b[0] in ("that ", "which "))
            return make(spot, new) if new else None
    return None


def move(name, steps, part, how, virtual):
    if (x := re.search(r" (?:should|has to|needs to|must) (?:come|go|be|happen|run) (?=(?:right |just |directly )?(?:before|after|at the|the (?:very )?(?:first|last)|first|last)\b)", part.said)) and how in ("", "in", "of"):
        body, a = part.said[:x.start()], part.said[x.end():]           # "mute Discord should come before the recording"
        to = re.sub(r"^the (?:very )?(first|last)(?: (?:step|one|thing))?$", r"\1", a)
        r, spot = ref(body, steps, not virtual), ([0 if to == "first" else len(steps)], [], True) if to in ("first", "last") else where(to, steps, not virtual)
        if not r or not spot or len(r[0]) > 1 or len(spot[0]) > 1 or spot[1] and spot[1][0] == r[0][0]:
            return None
        return dict(act="move", name=name, step=r[0][0], to=spot[0][0] - (r[0][0] < spot[0][0]))
    m = MOVE.match(part.said)
    if not m or how and how not in ("in", "of", "inside", "within"):
        return None
    body = part.behind(m)
    for j in range(1, len(body.words)):
        said, to = " ".join(body.words[:j]), re.sub(r"^(?:up|down|back|forward) (?=to |before |after |behind )", "", " ".join(body.words[j:]))
        r = ref(said, steps, not virtual)
        if not r or m["v"] == "do" and (virtual or not r[1]):
            continue
        if n := NUDGE.fullmatch(to):
            if r[1] and m["v"] not in ("do", "make"):
                return asks(name, steps, r[0], lambda s: dict(act="move", name=name, step=s, to=s + (1 if n["d"] == "down" else -1)))
            continue
        if not r[1] and re.search(r"\b(?:top|bottom|front|back)$", to) and how != "of":
            continue                            # "move Discord to the front" is a window
        spot = None
        if m["v"] == "make" and (x := re.fullmatch(rf"(?:the )?(?P<o>{ORD}|last|final)(?: (?:step|one))?", to)) or (x := PLACE.fullmatch(to)):
            n = len(steps) if x["o"] in ("last", "final") else order(x["o"]) if x["o"] else count(x["n"])
            return asks(name, steps, r[0], lambda s: dict(act="move", name=name, step=s, to=n - 1)) if n else None
        if to in ("first", "last"):
            spot = [0 if to == "first" else len(steps)], [], True
        elif m["v"] != "make":
            spot = where(to, steps, not virtual, True)
        if not spot or len(r[0]) > 1 and len(spot[0]) > 1:
            continue
        fixed, (gaps, near, _) = to.startswith("as "), spot
        if len(gaps) > 1:
            s = r[0][0]
            return asks(name, steps, near, lambda n: dict(act="move", name=name, step=s, to=(g := gaps[near.index(n)]) - (s < g)) if n != s else None)
        if near and near[0] in r[0]:
            return None
        return asks(name, steps, r[0], lambda s: dict(act="move", name=name, step=s, to=min(gaps[0], len(steps) - 1) if fixed and gaps[0] == len(steps) else gaps[0] - (not fixed and s < gaps[0])))
    return None


def swap(name, steps, part, how, virtual):
    m = SWAP.fullmatch(part.said)
    if not m or part.words[1] == "out" or how and how not in ("in", "of", "inside", "within") or not (two := pair(m["x"], steps, not virtual)):
        return None                             # "swap out" is to replace
    if part.words[0] != "swap" and not (two[0][1] and two[1][1]):
        return None                             # "switch the lights and the music" is about the room
    return traded(name, steps, two)


def traded(name, steps, two):
    (a, _), (b, _) = two
    if len(a) > 1 and len(b) > 1:
        return None
    if len(a) > 1:
        a, b = b, a
    return asks(name, steps, b, lambda n: dict(act="swap", name=name, step=a[0], to=n) if n != a[0] else None)


def replace(name, steps, part, names, how, virtual):
    m = REPLACE.match(part.said)
    if not m or how and how not in ("in", "of", "inside", "within"):
        return None
    body, verb = part.behind(m), m["v"]
    if out := verb in ("swap", "switch", "change") and body.words[:1] == ["out"]:
        body, verb = body.cut(1), "swap"
    for j in range(1, len(body.words)):
        if verb != "make" and body.words[j] not in BETWEEN[verb]:
            continue
        old, new = " ".join(body.words[:j]), body.cut(j if verb == "make" else j + 1)
        r = ref(old, steps, not virtual)
        if not r or verb in ("make", "switch", "turn") and not r[1]:
            continue
        if NTH.fullmatch(re.sub(r"^the ", "", old)) and new.said.startswith("be "):
            new = new.cut(1)
        if virtual and new.words[:1] in (["say"], ["read"]):
            continue                            # "change step two to say mix the flour" is about a text on the screen
        if out and any(words.clean(x) == new.words for x in steps):
            return None                         # both are in it: the one for the other, or places?
        if got := requests(new, names):
            return asks(name, steps, r[0], lambda n: dict(act="replace", name=name, step=n, steps=got))
        text = new.text()
        if r[1] or verb not in ("replace", "swap", "exchange") or not text or len(new.words) > 4 or ANOTHER.search(new.said) or old.isdigit() != new.said.isdigit() or new.words[0] in SMALL or "and" in new.words:
            continue
        # "replace Twitch with Kick": the same step, with the other name in it
        rule = re.compile(r"(?i)(?<!\w)" + r"\W+".join(map(re.escape, re.sub(r"^(?:the|my) ", "", old).split())) + r"(?!\w)")
        return asks(name, steps, r[0], lambda n: dict(act="replace", name=name, step=n, steps=[rule.sub(lambda _: text, steps[n], count=1)]) if rule.search(steps[n]) else None)
    return None


def remove(name, steps, part, how, virtual):
    m = REMOVE.fullmatch(part.said)
    away = how in ("from", "out of")
    if not m or how and how not in ("from", "out of", "in", "of", "inside") or m["v"] in ("take", "kick", "leave") and not (away or m["out"] or m["first"]):
        return None
    r = ref(m["a"], steps, away)
    if not r:
        return None
    if not r[1] and any(re.search(r",|\b(?:and|then)\b", steps[n]) and " ".join(words.clean(steps[n])) != m["a"] for n in r[0]):
        return None                             # "open OBS and Twitch" without OBS is "open Twitch", and that is for somebody who thinks
    return asks(name, steps, r[0], lambda n: dict(act="remove", name=name, step=n))


def named(name, whole, routines):
    """Another name, a copy, or what is in it. whole: the sentence with @ for the routine."""
    for act, rules in (("rename", RENAME), ("copy", COPY)):
        for rule in rules:
            if m := rule.fullmatch(whole.said):
                alike = "alike" in rule.groupindex
                if alike and (" " not in m["alike"] or m["alike"].split()[-1] != name_key(name).split()[-1] or re.match(r"(?:the|my|a|an|our) ", m["alike"])):
                    continue                    # "copy morning check to weekend check", not "to my notes"
                part = whole.inside(m, "alike" if alike else "new")
                part = part.cut(0, len(re.sub(r"(?: (?:from now on|instead|now))+$", "", part.said).split()))
                new, first = part.text(), part.words[0]
                if not new or len(part.words) > 6 or re.search(r"\.\w{2,4}$|[/\\]", new) or re.match(r"(?:something|anything|it|that|this|these|those|a different|another|whatever|what|the (?:desktop|clipboard|folder))\b", part.said) or first == "a" or AND_THEN.search(part.said) or part.said in (name_key(name), "routine"):
                    return None
                return dict(act=act, name=name, new=new)
    asking = re.sub(r"^(?:tell|remind) me (?=(?:what|which|how many)\b)", "", whole.said)
    for rule in TELL:
        if m := rule.fullmatch(asking):
            asked = m.groupdict()
            r = asked.get("ref") and ref(asked["ref"], routines[name], False)
            if "ref" in asked and not r or "ref2" in asked and not ((x := re.fullmatch(r"@'s (.+)", asked["ref2"])) and ref(x[1], routines[name], False)):
                continue
            return dict(act="tell", name=name)
    return None


def framed(name, steps, whole, names):
    """"Stream mode should end with dim the lights", "stream mode has OBS and the recording the wrong way round, swap them"."""
    said = whole.said
    for rule in (*FRAME, TACK, NEW_NTH):
        if m := rule.fullmatch(said):
            body, does = whole.inside(m, "x"), False
            if TIMED.search(body.said):
                return None
            if rule is NEW_NTH and (b := BEHIND.match(body.said)):
                body, does = body.behind(b), b[0] in ("that ", "which ")
            at = (len(steps) if m["o"] in ("last", "final") else order(m["o"]) - 1) if rule is NEW_NTH else 0 if m["start"] else len(steps)
            same = [n for n, x in enumerate(steps) if words.clean(x) == body.said.split()]
            if same and rule in FRAME:          # it is there already, only not at that end
                return dict(act="move", name=name, step=same[0], to=0 if m["start"] else len(steps) - 1) if len(same) == 1 and same[0] != (0 if m["start"] else len(steps) - 1) else None
            new = requests(body, names, does, does)
            return dict(act="insert", name=name, at=at, steps=new) if new else None
    if (m := FIRST.fullmatch(said)) and "@" in said and (r := ref(m["a"] or m["b"], steps)):
        to = 0 if m["to"] == "first" else len(steps) - 1
        return asks(name, steps, r[0], lambda n: dict(act="move", name=name, step=n, to=to) if n != to else None)
    if (m := TRADE.fullmatch(said) or WRONG.fullmatch(said)) and (two := pair(m["x"], steps)):
        return traded(name, steps, two)
    if (m := SHOULD_BE.fullmatch(said) or USE.fullmatch(said)) and (r := ref(m["a"], steps)) and r[1] and (new := requests(whole.inside(m, "x"), names)):
        return None if TIMED.search(m["x"]) else asks(name, steps, r[0], lambda n: dict(act="replace", name=name, step=n, steps=new))
    return None


@functools.lru_cache(200)
def name_key(name):
    return " ".join(words.clean(str(name)))


def otherwise(name, steps, part, names):
    """"Mute Slack instead of Discord", "instead of the news, tell me the weather"."""
    found = []
    if part.said.startswith("instead of "):
        body = part.cut(2)
        found = [(body.cut(0, j), body.cut(j), body.comma(j)) for j in range(1, len(body.words)) if body.words[j] in VERBS]
        found = [x for x in found if x[2]] or found
    elif part.said.count(" instead of ") == 1:
        j = len(part.said.split(" instead of ")[0].split())
        found = [(part.cut(j + 2), part.cut(0, j), True)]
    out = []
    for old, new, _ in found:
        if (r := ref(old.said, steps)) and (got := requests(new, names)):
            # "open Slack instead of Discord" says nothing about "mute Discord"
            hits = [n for n in r[0] if r[1] or " ".join(words.clean(steps[n])) == old.said or words.clean(steps[n])[:1] == new.words[:1]]
            if hits:
                out.append(asks(name, steps, hits, lambda n, got=got: dict(act="replace", name=name, step=n, steps=got)))
    return out[0] if len(out) == 1 else None


def unwanted(name, steps, whole):
    """"I don't want the news in it anymore", "it doesn't need the chat step any more, take it out"."""
    m = NO_MORE.fullmatch(whole.said) or NOT_IN.fullmatch(whole.said)
    if not m:
        return None
    a = m["a"]
    if "not" in m.re.groupindex and not (m["more"] or m["out"] or m["not"] == "no longer" or re.search(r"\bstep\b", a)):
        return None                             # "stream mode doesn't need Discord" only says so
    r = ref(a, steps)
    if not r or not r[1] and any(re.search(r",|\b(?:and|then)\b", steps[n]) and " ".join(words.clean(steps[n])) != a for n in r[0]):
        return None
    return asks(name, steps, r[0], lambda n: dict(act="remove", name=name, step=n))


# ---- he corrects himself -----------------------------------------------------
def slip(line, a, b):
    """Where he takes something back, from a to b: (first word of "no, sorry", the word behind it). Nothing if he does not."""
    here = line.words[a:b]
    for m in SLIP.finditer(" ".join(here)):
        i = len(" ".join(here)[:m.start()].split())
        j = i + len(m[0].split())
        comma = line.at and re.search(r"[,;.\u2013\u2014-]", line.raw[line.at[a + i - 1][1]:line.at[a + i][0]]) if i else None
        if j - i == 1 and not comma:
            if here[i] == "wait" and (here[i - 1:i] and here[i - 1] in EDITS | {"and", "then", "to", "with", "also", "should"} or here[j:] and here[j] not in VERBS):
                continue                        # "add wait ten seconds"
            if here[i] in ("no", "sorry", "actually") and i and here[i - 1] in TEXTY | {"play", "answer", "press", "click"}:
                continue                        # "add say sorry", "add play Sorry"
        if here[i] == "wait" and j - i == 1 and (re.match(rf"(?:{CARD}|a|for|until|till|another|some)\b", " ".join(here[j:])) or i and here[i - 1] in ("and", "then")):
            continue                            # "add open OBS, wait 5 seconds and open Twitch"
        return a + i, a + j
    return None


def kind(said, whole=True):
    return {k for k, x in KINDS.items() if (re.fullmatch(x, said) if whole else re.match(rf"(?:{x})(?= |$)", said))}


def mended(line, a, i, j, b, routines, recent):
    """The sentence as he wants it, or nothing if it is not clear which words the new ones replace. a to i: before "no, sorry". j to b: behind it."""
    w, text = line.words, lambda *spans: " ".join(line.text(x, y) for x, y in spans if x < y)
    if w[j:j + 1] == ["and"]:
        return ""
    j += len(m[0].split()) if (m := LEAD.match(" ".join(w[j:b]) + " ")) else 0
    if i <= a or j >= b:
        return ""
    old, new = mentions(w[a:i], routines, recent), mentions(w[j:b], routines, recent)
    if len(old) > 1 or len(new) > 1:
        return ""
    if new and new[0][1] == b - j and new[0][0] <= 1 and (not new[0][0] or w[j] in ("to", "in", "from", "of")) and old:
        return text((a, a + old[0][0]), (j + new[0][0], b), (a + old[0][1], i))         # "to stream mode, I mean morning check"
    if new and not new[0][0] and old and old[0][1] == i - a:
        return text((a, a + old[0][0]), (j, b))                 # "rename stream mode, I mean gaming, to game night"
    if (told := set(w[a + 1:i]) & TEXTY) and w[j] not in told | EDITS:
        return ""                               # "tell Sam sorry, running late" is what Sam gets
    end = i                                     # "remove step two from stream mode, no, step three": the routine stays
    if old and old[0][1] == i - a:
        end = a + old[0][0]
        while end > a and w[end - 1] in ("to", "in", "into", "from", "of", "out", "inside", "within"):
            end -= 1
        if end == a:
            return ""
    rest, first, behind = (i, i) if new else (end, i), w[j], " ".join(w[j:b])
    cut = None
    asked = [n for n in range(a + 1, end) if w[n] in VERBS and w[n - 1] in ("add", "insert", "put", "include", "append", "to", "with", "by", "into", "and", "then", "also", "mode")]
    verb = next((n for n in range(a, end) if w[n] in EDITS), None)
    if first in EDITS and not any(w[n] == first and n != verb for n in asked):
        if verb is None or old and not new and old[0][0] + a < verb and verb != a + old[0][1]:
            return ""
        if PLACED.search(" " + " ".join(w[verb:end])) and not PLACED.search(" " + behind) and first in ("add", "insert", "put", "include", "append"):
            return ""                           # is it still "after step two"?
        return text((verb if new else a, verb), (j, b), rest)
    if new and old and end == i:
        return ""
    if w[a] == "rename" and "to" in w[a:end]:
        n = a + w[a:end].index("to") + 1
        if new or n >= end or end - n > 1 and first != w[n]:
            return ""
        return text((a, n), (j, b), rest)
    if first in VERBS and asked:
        cut = asked[-1]
        tail = " ".join(w[cut:end])
        if PLACED.search(tail) or ANOTHER.search(tail) or AND_THEN.search(tail) or " and " in tail or first in w[a:cut] and first != w[cut]:
            return ""
        return text((a, cut), (j, b), rest)
    if first == "to" and w[j + 1:j + 2] and w[j + 1] in VERBS and asked and w[asked[-1] - 1] == "to" and not PLACED.search(" " + " ".join(w[asked[-1]:end])):
        return text((a, asked[-1] - 1), (j, b), rest)
    said = kind(behind, False)
    for n in range(end - 1, a, -1):
        tail = " ".join(w[n:end])
        same = kind(tail) & said
        if same and (w[n] == first or not same <= {"thing"}):
            if n - 1 > a and w[n - 1] in ("the", "very") and first != "the" and "step" in same:
                continue                        # all of "the second step"
            cut = n
            if same & {"number", "order", "edge", "thing"} or w[n] == first or "place" in same:
                break
            if w[n - 1] in ("the", "my"):
                continue
            break
    if cut is None and end - a > 1 and w[end - 2] in VERBS | EDITS and w[end - 1] not in SMALL | VERBS and first not in SMALL | VERBS and not said and not PLACED.search(" " + behind):
        cut = end - 1                           # "open Teams, no, Slack"
    return text((a, cut), (j, b), rest) if cut else ""


def smooth(line):
    """His words without "um" and without a word that he said twice, or nothing if there is none of that."""
    w, keep = line.words, []
    for n, x in enumerate(w):
        if not (x in UMS and not (w[n + 1:n + 2] == ["oh"] or set(w[:n]) & TEXTY) or x in TWICE and keep and w[keep[-1]] == x and not set(w[:n]) & TEXTY):
            keep.append(n)
    if len(keep) == len(w):
        return ""
    if line.at is None:
        return " ".join(w[n] for n in keep)
    out, start = [], 0
    for n in range(1, len(keep) + 1):           # what stays together keeps its commas
        if n == len(keep) or keep[n] != keep[n - 1] + 1:
            if keep:
                out.append(line.text(keep[start], keep[n - 1] + 1))
            start = n
    return " ".join(out)


# ---- the sentence ------------------------------------------------------------
def mentions(said, routines, recent):
    """Where a routine is named: (from, to, name, "routine" if he calls it that, whether it is "stream mode's")."""
    hits, out, has = [], [], set(said)
    for name in routines:
        k = name_key(name).split()
        if not has.issuperset(k[:-1]):
            continue
        for i in range(len(said) - len(k) + 1) if k else ():
            got = said[i:i + len(k)]
            own = got != k and got[:-1] == k[:-1] and got[-1] == k[-1] + "'s"
            if got == k or own:
                hits.append((i, i + len(k), name, own))
    for i, j, name, own in hits:
        if any(a <= i and j <= b and b - a > j - i for a, b, _, _ in hits):
            continue                            # "stream" in "stream mode"
        sure = "routine" * ("routine" in said[i:j])
        if j < len(said) and said[j] in ("routine", "routine's") and not own:
            own, sure, j = said[j] == "routine's", "routine", j + 1
        if i and said[i - 1] in ("called", "named") and i > 1 and said[i - 2] == "routine":
            sure, i = "routine", i - 2
        elif i and said[i - 1] == "routine":
            sure, i = "routine", i - 1
        i -= bool(i and said[i - 1] in ("the", "my", "our", "this", "that"))
        out.append((i, j, name, sure, own))
    if not out and recent in routines:
        out = [(i, i + 2, recent, "routine", said[i + 1] == "routine's") for i in range(len(said) - 1) if said[i] in ("the", "this", "that", "my") and said[i + 1] in ("routine", "routine's")]
    return out


def read(line, at, routines, names, virtual, i=0, j=0, name="", sure="", own=False):
    """The edit that this sentence is, if its routine is the one at i to j. virtual: he did not name it."""
    steps, how = list(routines[name]), ""
    last = name_key(name).split()[-1]
    weak = not sure and last in PLACES
    if virtual:
        part = Part(line, at)
        if not re.search(r"\bsteps?\b", part.said):
            return None
    else:
        head, tail = at[:i], at[j:]
        whole = Part(line, head + [None] * (1 + own) + tail)
        whole.words[i:i + 1 + own] = ["@'s"] if own else ["@"]
        if own:
            whole.at = head + [None] + tail
        whole.said = " ".join(whole.words)
        by_step = "step" in line.words or "steps" in line.words
        if (sure or by_step or not weak and " " in name_key(name)) and (got := named(name, whole, routines)):
            return got
        if weak and not by_step:
            return None
        if got := unwanted(name, steps, whole) or framed(name, steps, whole, names):
            return got
        if (m := re.fullmatch(r"@ should (?P<x>.+ instead of .+)", whole.said)) or (m := re.fullmatch(r"(?:in|for) @ (?P<x>(?:.+ )?instead of .+)", whole.said)) or (m := re.fullmatch(r"(?P<x>(?:.+ )?instead of .+) (?:in|for) @", whole.said)):
            return otherwise(name, steps, whole.inside(m, "x"), names)
        if m := re.fullmatch(r"(?:@ should also|make @ also|have @ also) (?P<x>(?P<v>\w+) (?!(?:at|on|when|every|in|if|by|for|after|before|up|faster|automatically)\b).+)", whole.said):
            body = whole.inside(m, "x")
            if TIMED.search(body.said):
                return None                     # that is a schedule
            for k in range(1, len(body.words)):
                if (spot := where(" ".join(body.words[k:]), steps)) and (new := requests(body.cut(0, k), names)):
                    return asks(name, steps, spot[1] or [0], lambda n: dict(act="insert", name=name, at=spot[0][spot[1].index(n) if spot[1] else 0], steps=new))
            new = requests(body, names)
            return dict(act="insert", name=name, at=len(steps), steps=new) if new else None
        if own:
            how, part = "of", Part(line, head + [None] + tail)
        else:
            before = Part(line, head).said
            m = re.search(r"(?:^| )(out of|to|in|into|inside|within|from|of)$", before)
            if not m:
                return None
            how = m[1]
            part = Part(line, head[:len(head) - len(how.split())] + tail)
        if m := FROM_NOW.search(part.said):
            n = len(m[0].split())
            part = part.cut(n) if not m.start() else part.cut(0, -n)
    if not part.words:
        return None
    return (swap(name, steps, part, how, virtual) or move(name, steps, part, how, virtual) or replace(name, steps, part, names, how, virtual)
            or remove(name, steps, part, how, virtual) or insert(name, steps, part, names, how, sure, virtual))


def maybe(said, routines, recent):
    """Can one of them be meant at all? This is asked many times a second while he talks, and nearly always the answer is no."""
    has = {x.removesuffix("'s") for x in said} | set(said)
    return recent in routines and any("step" in x or "routine" in x for x in has) or any(has.issuperset(name_key(x).split()) for x in routines)


def quick(said, routines, raw="", recent="", again=3):
    """said: habits.key() of his words, raw: his words. routines: {name: [step, ...]}."""
    all_ = [y for x in said.split() if (y := x.strip("'"))]                    # "add 'open OBS' to ..."
    if not routines or not 2 <= len(all_) <= LONG or not maybe(all_, routines, recent):
        return None
    said = " ".join(all_)
    line = Line(said, raw or said)
    a = len(said[:m.end()].split()) if (m := LEAD.match(said)) else 0
    b = len(TAIL.sub("", said).split())
    if again and (new := smooth(line)):
        return quick(" ".join(words.clean(new)), routines, new, recent, again - 1)
    if GONE.search(" ".join(line.words[a:b])):
        return None
    if cut := slip(line, a, b):                 # never as it stands: a part of it is taken back
        new = again and mended(line, a, *cut, b, routines, recent)
        return quick(" ".join(words.clean(new)), routines, new, recent, again - 1) if new else None
    at, names = list(range(a, b)), {name_key(x) for x in routines}
    here = line.words[a:b]
    found = mentions(here, routines, recent)
    got = [read(line, at, routines, names, False, *x) for x in found] if found else [read(line, at, routines, names, True, name=recent)] if recent in routines else []
    got = [x for n, x in enumerate(got) if x and x not in got[:n]]
    return got[0] if len(got) == 1 else None


# ---- doing it ----------------------------------------------------------------
def apply(steps, edit, names=()):
    """The new list; the old one stays as it is. names: the routines there are, so a new name is not one of them."""
    out, act, n = list(steps), edit["act"], len(steps)
    title = brief(edit.get("name") or "it", True)
    many = f"{title} has only {n} step{'s' * (n != 1)}"
    for i in (edit[x] for x in ("step", "to") if x in edit):
        if i < 0 and act == "move":
            raise ValueError("That is already the first step.")
        if act == "move" and i == n and edit["step"] == n - 1:
            raise ValueError("That is already the last step.")
        if not 0 <= i < n:
            raise ValueError(f"{many}, so there is no step {i + 1}.")
    if act == "which":
        raise ValueError(edit["say"])
    if act in ("rename", "copy"):
        if name_key(edit["new"]) in {name_key(x) for x in names if x != edit["name"] or act == "copy"}:
            raise ValueError(f"There is already a routine called {edit['new']}.")
    elif act == "insert":
        if not 0 <= edit["at"] <= n:
            raise ValueError(f"{many}, so I cannot put it there.")
        out[edit["at"]:edit["at"]] = edit["steps"]
    elif act == "replace":
        out[edit["step"]:edit["step"] + 1] = edit["steps"]
    elif act == "remove":
        if n == 1:
            raise ValueError("That is its only step. Delete the routine instead.")
        del out[edit["step"]]
    elif act == "move":
        out.insert(edit["to"], out.pop(edit["step"]))
    elif act == "swap":
        out[edit["step"]], out[edit["to"]] = out[edit["to"]], out[edit["step"]]
    if len(out) > max(MOST, n):
        raise ValueError(f"That would be {len(out)} steps, and a routine can have {MOST}.")
    if any(len(x) > 300 for x in edit.get("steps", ())):
        raise ValueError("That is too long for one step.")
    return out


def brief(text, start=False):
    """A step or a name, to be said: without its full stop, and with a word for a blank."""
    text = re.sub(r"\{(\w+)\}", lambda m: "something" if m[1] == "it" else m[1], " ".join(str(text).split())).rstrip(".!;, ")
    text = text if len(text) <= 100 else text[:100].rsplit(" ", 1)[0] + "..."
    return text[:1].upper() + text[1:] if start else text


def told(name, steps):
    if len(steps) == 1:
        return f"{brief(name, True)} has one step: {brief(steps[0])}."
    count = {n: w for w, n in reflex.NUMBERS.items()} | {n + k: w + (f" {list(reflex.NUMBERS)[k]}" if k else "") for w, n in reflex.TENS.items() for k in range(10)}
    return f"{brief(name, True)} has {len(steps) or 'no'} steps." + "".join(f" {count.get(n, str(n)).capitalize()}, {brief(x)}." for n, x in enumerate(steps, 1))
