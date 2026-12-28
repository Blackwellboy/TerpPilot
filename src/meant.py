"""Dictation: the words of the commands in their everyday meaning. "The last comma is wrong" is about a comma and does not ask for one.

dictate.written() asks here before a rule changes anything. When in doubt it stays as it was said: a missed command costs a word, a wrong one spoils somebody's text.
"""
from lazy import re

ONE = r"(?:a|an|one|another|every|each|any|some|the|this|that|our|my|your|his|her|their|its)"
SORT = r"(?:big|huge|giant|large|small|little|tiny|long|red|green|black|white|blue|bold|double|single|complete|total|utter|proper|real|classic|silly|odd|lone|abrupt|sudden|massive|and)"
SPARE = r"(?:missing|extra|stray|trailing|leading|unnecessary|misplaced|more|added|serial|oxford|single|classic)"
NTH = r"(?:first|second|third|last|final|next|other|only)"
NONE = r"\b(?:comma or|there(?: is|'s|\u2019s| was)|with|needs|has|had) no $"
TALK = re.compile(r"-\w| (?:separated|delimited|splices?|keys?|characters?|symbols?|signs?|placement|rules)\b", re.I)          # "comma-separated", "a comma splice"
ASKS = re.compile(r"(?:(?:and|so|but|or|well|okay|ok),? )?(?:is|are|was|were|do|does|did|can|could|should|would|will|shall|may|have|has|what(?! a\b)|who|where|when|which|whose|why|how)\b", re.I)
BODY = re.compile(r"\b(?:liver|lungs?|breast|prostate|rectum|rectal|bowels?|stomach|kidneys?|polyps?|cancer|tumou?rs?|biops\w+|intestin\w+|spleen|pancreas|lower|upper|sigmoid|transverse|ascending|descending)\b", re.I)
SPOT = re.compile(rf"\b{ONE} (?:{SORT} |{SPARE} |{NTH} )*(?:{SORT}|{SPARE}) $", re.I)
GAP = re.compile(rf"\b{ONE} {SPARE} $|\b(?:oxford|serial) $", re.I)
COUNTED = re.compile(rf"\b{ONE} (?:{NTH}) $", re.I)
SMALL_TO = r"(?:want|wants|wanted|need|needs|needed|have|has|had|going|try|trying|tried|like|able|got|ready|time|ways?|how)"
# What stands before "to", "for", "of" or "with" when that word belongs to it: "who do I talk to to cancel it"
OWN = dict(to=r"(?:talk|speak|spoke|listen|refer|reply|write|wrote|belong|forward|used|go|next|look|turn|relate|respond|object|return|move|moved|send|sent|give|gave|show)(?:s|ed|ing|en)?",
           of=r"\w+", **{"for": r"(?:wait|ask|die|look|pay|paid|care|vote|fight|stand|hope|known|here|there|are|is|live|search|apply|applied|run|sit)(?:s|ed|ing)?", "with": r"(?:come|came|go|went|gone|live|work|talk|deal|agree|play|spoke|met|meet|start|end|left|stay|fine|okay)(?:s|ed|ing)?"})


def twice(m):
    """The the plan. But "so do I, I think", "who do I talk to to cancel it", "he got an A, a B" and "my, my" are no slips."""
    word, comma, before, after = m[1].casefold(), "," in m[0], m.string[max(0, m.start() - 40):m.start()].casefold(), m.string[m.end():m.end() + 12].casefold()
    before = re.sub(r"\b(?:item|bullet|point)[,.] (?=\w+ $)", ". ", before)          # "next item, and we, we went": the item begins there
    said = re.search(r"([\w'\u2019]+) $", before)
    said, start = said[1] if said else "", not before.strip() or before.rstrip()[-1] in ".!?;:"
    noun = comma and word in OWN and re.search(r"(?:^|[.!?\n]\s*)(?:the|a|an|my|our|your|his|her|their) \w+ $", "x" * (m.start() > 40) + before) and not re.match(r" (?:me|us|you|be|say|example|instance|once|now|free|one|that|some|heaven|god)\b", after) and "," not in re.split(r"[.!?\n]", m.string[m.end():m.end() + 300])[0]          # "the plan for, for tomorrow": nothing else can go on that way, but an aside, which has a comma behind it: "the road to, to put it mildly, is bad"
    if re.match(r"-\w", after):                                     # "go to to-do lists"
        stay = True
    elif m[0] == "The The" and not start:                           # the band
        stay = True
    elif word == "of" and start:                                    # "Of, of course I can"
        stay = False
    elif word in ("i", "we", "he", "she", "they"):
        stay = comma and bool(re.fullmatch(r"said|says|or|nor|than|as|not|do|does|did|am|are|is|was|were|can|could|will|would|shall|should|have|has|had|may|might|must|that's|it's|\w+n['\u2019]t", said)) \
            or bool(re.search(r"\b(?:so|neither|nor) (?:do|does|did|am|are|is|was|were|can|could|will|would|should|have|has|had) $|\bthan $|\byou and $" + r"|[\w,] and $" * comma, before)) \
            or word == "he" and (not after.strip() or m[0].count(" ") > 1)          # "he he he" laughs
    elif word == "a":
        stay = not start and (m[1] == "A" or bool(re.fullmatch(r"an|vitamin|plan|group|option|type|grade|hepatitis|part|team|building|gate|column|case|unit|section|class", said)))
    elif word == "my":
        stay = start and bool(re.match(r",? (?:what|how|look|you|aren|isn|that|this|it)", after))
    elif word == "if":
        stay = said in ("big", "an", "the", "what", "no")
    elif word == "for" and re.match(r" (?:example|instance)\b", after) or word == "to" and re.search(r"\b(?:give|gave|given|sen[dt]|show|showed|told|took|hand|handed|lent|sold) (?:it|them|this|that) $|\blook(?:s|ed|ing)? (?:up|forward) $", before):
        stay = True                                                 # "the thing it's for for example", "the man I gave it to to keep safe"
    elif word in OWN:
        if word == "for" and said in ("is", "are") and not re.search(r"\b(?:what|who|which|that|all|everything)\b", before):
            return m[1]                                             # "it is for for Sam", but "what it is for for me"
        stay = (not re.fullmatch(SMALL_TO, said) and not re.match(r" (?:the|a|an|my|your|our|their)\b", after) if comma else bool(re.fullmatch(OWN[word], said))) and (word != "of" or comma or after.startswith(" course")) and not noun
    else:
        stay = False
    if stay and word == "a" and m[1] == "A" and len(m[0].split()) > 2:
        return m[1] + ("," if m[0][1] == "," else "") + " a"          # "vitamin A, a a good one": the letter stays, and one of the two behind it
    return m[0] if stay else m[1]


def noun(m):
    """Is it the name of a sign here, and no order to write one?"""
    name = m[0].strip(" ,.?!:").casefold()
    before, after = m.string[max(0, m.start() - 200):m.start()], m.string[m.end():m.end() + 30]
    before += re.match(r"[,.]?\s*", m[0])[0]
    if TALK.match(after) and not re.search(r"[.?!,:]$", m[0]) or re.search(NONE, before, re.I) or re.search(r"\bwords $", before, re.I):
        return True
    ends = not after.strip()
    if name == "comma":
        return bool(GAP.search(before) or COUNTED.search(before) and (ends or m[0].rstrip()[-1] in ".!?" or after[:1] in tuple(".!?")) or re.search(r"(?:^|[.!?\n]\s*|\b(?:no|add|added|insert|inserted|remove|removed|delete|deleted|use|using|put|puts|place|placed|goes) )$", before, re.I) and re.match(r" (?:after|before|between|to|from|as)\b", after, re.I) and not re.match(r" after all\b", after, re.I)
                    or re.search(r"(?:^|[.!?\n])\s*$", before) and re.match(r" or no comma\b", after, re.I))
    if name == "colon":                                             # that rule only asks for a mark behind it, and lists of organs have them as well
        return bool(re.search(r"\b(?:and|or) $", before, re.I) or COUNTED.search(before) or BODY.search(re.split(r"[.!?\n]", before)[-1]))
    if name.startswith("full"):
        return bool(SPOT.search(before))
    asked = name.startswith("question") and ASKS.match(re.split(r"[.!?\n]\s*", before)[-1])          # "Is it the red one or the blue question mark"
    return not asked and bool(SPOT.search(before) or COUNTED.search(before) and not ends)
