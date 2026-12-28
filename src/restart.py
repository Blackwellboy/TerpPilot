"""Slips of the tongue while dictating: what somebody starts again, says twice, takes back or spells. Rules only, English only; dictate.written() asks here.

  smooth()   false starts, stutters, cut-off words, and fillers where the grammar shows that they carry nothing
  mind()     a change of mind that says some of its words again: "to the marketing team, no, to the sales team"; and names that are spelled out

The text is read again and again while it grows. So a rule waits for what proves it, a word or a mark behind it: no word may vanish and then come back.
When a sentence can be meant the way it was said, it stays.
"""
import difflib
from lazy import re

NEVER = re.compile(r"\b(?:not|never|nobody|nothing|cannot)\b|n['’]t\b", re.I)
ENDS = re.compile(r"(?<=[.!?])\s+|\n")
DETS = "the|a|an|my|your|our|their"
DET = set(DETS.split("|"))
PREP = {"to", "in", "on", "at", "for", "from", "with", "by", "of", "into", "under", "over", "behind", "near", "until", "before", "after", "between"}
WHO = {"i", "we", "you", "he", "she", "they", "it", "i'm", "i'll", "i've", "i'd", "we're", "we'll", "we've", "you're", "you'll", "he's", "he'll", "she's", "she'll", "they're", "they'll", "it's", "it'll", "that's", "there's", "let's"}
BE = {"is", "are", "was", "were", "be", "been"}
AUX = BE | {"am", "do", "does", "did", "has", "have", "had", "can", "could", "will", "would", "shall", "should", "may", "might", "must"}
ASKS = {"what", "who", "how", "where", "when", "why", "which", "whatever", "whoever", "wherever", "whenever", "however", "if", "as", "than", "here", "that", "all", "everything", "because", "unless", "until", "since", "while", "though", "although"}


def flat(word):
    return re.sub(r"^[^\w$]+|[^\w%]+$", "", word.casefold().replace("’", "'"))


def last(text):
    """The sentence it ends with."""
    return ENDS.split(text)[-1]


def quoted(text, at):
    """Somebody else's words stay as they are."""
    head = text[:at]
    return head.count('"') % 2 == 1 or head.rfind("“") > head.rfind("”") or bool(re.search(r"\bquote,(?!.*\b(?:un-?quote|end (?:of )?quote|close quotes?)\b)", head, re.I | re.S))


def again(rule, change, text):
    """The rule, until it finds nothing more. change() gives None for what has to stay."""
    for _ in range(6):
        was, text = text, rule.sub(lambda m: m[0] if quoted(m.string, m.start()) or (new := change(m)) is None else new, text)
        if text == was:
            break
    return text


def like(first, text):
    """With a capital, if the words that it stands for had one."""
    return text[:1].upper() + text[1:] if first[:1].isupper() else text


# ---- said twice. One small word alone, "the the", is in meant.py -------------------
BREAK = r"(?:,|\.\.\.|…| ?[\u2014\u2013]| -)"
WORDS = r"(?<![\w'’-])((?:[\w'’]+ ){1,5}?"
OPEN = re.compile(rf"{WORDS}(?:{DETS}))(?:{BREAK}|\.)? \1(?= \w)", re.I)                       # "of the, of the": nothing can end with "the"
TO = re.compile(rf"{WORDS}to){BREAK}? \1(?= \w)", re.I)
SUBJECT = re.compile(rf"(?<![\w'’-])((?:(?:i|we) think|if|when|because|while|since|so|but|and|that) (?:i|we|they|he|she)|(?:(?:i|we) think|if|when|because|while|since) (?:you|it)){BREAK}? \1(?=(?:['’]\w+)? \w)", re.I)
SHOULD = re.compile(r"(?<![\w'’-])((?:i|we|you|they|he|she|it) (?:should|would|could|must|might|need|want|have|had|was|were|don['’]t|didn['’]t|can['’]t|couldn['’]t))(?: \1(?= \w)|, \1(?= \w+ing\b))", re.I)
JUST = re.compile(rf"(?<![\w'’-])((?:i|we|you|they|he|she) just){BREAK}? \1(?= \w)", re.I)
THINK = re.compile(rf"(?<![\w'’-])((i|we) (?:think|guess|suppose|hope)) that{BREAK} \1(?= \w)", re.I)
SOFT = re.compile(r"(?:(?:so|and|but|well|then|now|maybe|okay|yeah|actually|really|honestly|i think|i guess|i hope),? )*$", re.I)


def fresh(m):
    """Only at the start of its sentence part: "If you want to, you want to win" has a sentence of its own in each half."""
    clause = re.split(r"[.!?;:,\n]\s*", m.string[:m.start()])[-1].lstrip()
    return m[1] if SOFT.fullmatch(clause) and flat(m[1].split()[0]) not in ASKS - {"that"} else None


def opened(m):
    return None if m[1].endswith(" A") or re.search(r"\boh my$", m[1], re.I) else m[1]


# ---- stutters and words that were cut off ------------------------------------------
STUTTER = re.compile(r"(?<![\w-])(([^\W\d_]{1,2})-(?:\2-)+)(\2[a-z]+)(?![\w-])", re.I)
MYSELF = re.compile(r"(?<![\w-])I-(?:I-)+I(?![\w-])")          # "I-I-I think so"
AN_A = re.compile(r"(?<![\w-])[Aa]-(?:a-)+a(?= [a-z])")          # "I saw a-a-a dog", but "A-A-A batteries"
SMALL = re.compile(r"(?<![\w-])([a-z]|[cstw]h)-(mean|me|make|maybe|coming|come|going|go|get|got|have|had|how|here|home|hello|help|please|people|really|right|said|say|see|she|should|some|something|sorry|stop|still|take|tell|thank|thanks|think|thing|today|tomorrow|too|two|want|way|well|why|who|yes|yeah|yesterday|no|never|need|now|like|let|look|last|just|very|did|does|for|from|find|feel|friend|but|because|and|the|this|that|they|there|then|we|what|when|where|was|were|with|will|would|you|your|is|it|i|so|can|could|my|he|she|do|don['’]t|not|to)(?![\w-])", re.I)
ONCE = re.compile(r"(?<![\w-])(?!(?:t-tests?|t-tops?|c-clamps?|c-clefs?|d-days?|h-hour|b-ball|b-boys?)\b)([b-df-hj-np-tv-z]|[cstw]h)-(?=\1[a-z]{2})", re.I)          # only where they stutter elsewhere as well
CUT = re.compile(r"(?<![\w'’-])((?:[\w'’]+ ){1,3})([^\W\d_]+)-,? \1([\w'’]+)(?![\w'’-])", re.I)
CUT_ONE = re.compile(r"(?<![\w'’-])([^\W\d_]{2,})-,? (\1[\w'’]+)(?![\w'’-])", re.I)


# ---- fillers ------------------------------------------------------------------------
ER = re.compile(r"(^|[,.!?]\s+|\n)([Ee])r(?=[,.] )")
TWO = re.compile(r"(?:, (?:you know|like|i mean))+(, (?:you know|like|i mean),)", re.I)
FILL = re.compile(r"(?<![\w'’-])([\w'’-]+), (you know|like|i mean), ([\w'’$-]+)", re.I)
SO_YEAH = re.compile(r"(?:,|(?<=\w)\.) so,? yeah\.(?=\s|$)", re.I)
IT_IS = {"it's", "that's", "there's", "this", "it", "that", "there", "these", "those"}
SHORT = {"it's", "that's", "there's", "he's", "she's", "i'm", "we're", "they're", "you're"}
MUCH = re.compile(r"\$?\d.*|one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|forty|fifty|a|an|the|very|really|so|super|totally")
CRIES = {"no", "nope", "yes", "yeah", "oh", "okay", "ok", "wow", "hey", "wait", "ugh", "please", "really", "seriously", "dude", "hello", "stop", "come", "go", "get"} | WHO | ASKS


def filler(m):
    """Taken out only where the word before proves that the sentence goes on: "It's, you know, hard". Elsewhere it can be meant: "the bar we went to, you know, the old one"."""
    first, what, then = flat(m[1]), m[2].casefold(), flat(m[3])
    clause = [flat(w) for w in re.split(r"[.!?;:,\n]\s*", m.string[:m.end(1)])[-1].split()]
    if first == "for":
        return None
    if first == then:
        return m[1] if first in DET and m[1] != "A" else None
    joined = m[1] + " " + m[3]
    if first in DET and m[1] != "A" or first in ("and", "but", "because", "if") or first == "so" and len(clause) == 1:
        return joined
    if what == "i mean":                        # "He is, I mean, was": that is a change of mind
        return None
    if what == "like":                          # "She was, like, no way" are her words
        said = then in CRIES or not (MUCH.fullmatch(then) or first in IT_IS or first in BE and len(clause) > 1 and clause[-2] in IT_IS)
        return None if said and not MUCH.fullmatch(then) or then in ("no", "oh") else joined if first in SHORT or first in BE and not ASKS - {"that"} & set(clause) else None
    if first in SHORT:
        return joined
    if first in (BE | {"very", "really", "just", "quite"}) and not ASKS & set(clause) and then not in WHO | DET | PREP | ASKS | {"and", "but", "or", "so", "there", "this", "these", "those", "no", "yes"}:
        return joined
    return f"{m[1]}, {m[3]}" if then in WHO | {"and", "but", "because"} and first != "you" else None


# ---- "let me rephrase" --------------------------------------------------------------
REPHRASE = re.compile(r"(?:(?<=[.,!?;])|\s?[\u2014\u2013-])\s+(?:(?:sorry|okay|ok|no|wait|well|actually|so|oh|hold on|hang on)[,.]? )*let me (?:rephrase|start (?:over|again))(?: (?:that|this|it))?[.,:;!]\s+(?=([^.!?\n]+))", re.I)


def rephrased(text):
    """What was said before goes only when much of it is then said again. On its own, "let me rephrase that" can be a turn of speech."""
    at = 0
    while m := REPHRASE.search(text, at):
        at, head = m.end(), text[:m.start()].rstrip()
        old = last(head)
        a, b = [flat(w) for w in old.split()], [flat(w) for w in m[1].split()]
        if len(a) > 1 and not quoted(text, m.start()) and (a[:2] == b[:2] or len(set(a) & set(b)) >= max(2, len(set(a)) / 2)):
            keep = head[:len(head) - len(old)]
            rest = text[m.end():]
            text, at = keep + rest[:1].upper() + rest[1:], len(keep)
    return text


DAY = r"(?:(?:mon|tues|wednes|thurs|fri|satur|sun)day|today|tomorrow|tonight)"
MONTH = r"(?:january|february|march|april|may|june|july|august|september|october|november|december)(?: \d{1,2}(?:st|nd|rd|th)?)?"
COUNT = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|[$€£]?\d[\d,]*(?:[.:]\d+)?(?: ?[ap]\.?m\b\.?)?)"
MAKE_IT = [re.compile(rf"(\b{k}) (?=actually,? (?:make|change) (?:it|that) (?:to )?{k}\b)", re.I) for k in (DAY, COUNT)]


def um(text):
    """"Er," between two marks is "uh", and goes with the others. "ER" is a room in a hospital."""
    return ER.sub(lambda m: m[1] + ("Uh" if m[2] == "E" else "uh"), text)


def smooth(text):
    was = text
    text = again(STUTTER, lambda m: like(m[1], m[3]) if m[3][1:].islower() else None, text)
    text = again(SMALL, lambda m: like(m[1], m[2]) if m[2].casefold().startswith(m[1].casefold()) and len(m[1] + m[2]) > 1 else None, text)
    if text != was:
        text = ONCE.sub(lambda m: m[0] if quoted(m.string, m.start()) else "", text)
    text = again(MYSELF, lambda m: "I", text)
    text = again(AN_A, lambda m: m[0][0], text)
    text = again(CUT, lambda m: m[1] + m[3], text)
    text = again(CUT_ONE, lambda m: like(m[1], m[2]), text)
    text = again(FILL, filler, again(TWO, lambda m: m[1], text))
    for rule, change in ((OPEN, opened), (TO, fresh), (SUBJECT, lambda m: m[1]), (SHOULD, fresh), (JUST, fresh), (THINK, lambda m: m[1])):
        text = again(rule, change, text)
    text = again(SO_YEAH, lambda m: ".", text)
    for rule in MAKE_IT:
        text = again(rule, lambda m: m[1] + ", ", text)
    return rephrased(text)


# ---- a change of mind -----------------------------------------------------------------
SURE = r"no,? wait|wait,? no|no,? sorry|sorry,? no|correction|(?:no,? |sorry,? |wait,? )?i meant"
SWAP = re.compile(rf"(,| ?[\u2014\u2013]| -|\.)\s+((?:oh,? |uh,? |well,? )?(?:(?:{SURE}|(?:no,? |sorry,? |wait,? )?i mean),?|(?:actually,? )?no,|(?:oh )?sorry,))\s+([^,.!?;:\n]+)(?=([,.!?;\n]))", re.I)
SERIES = [set(x.split()) for x in ("north south east west northeast northwest southeast southwest", "northern southern eastern western", "red blue green yellow black white orange purple pink brown grey gray",
                                   "first second third fourth fifth sixth seventh eighth ninth tenth", "morning afternoon evening", "left right", "upstairs downstairs")]
NUMBERS = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"}
SET = re.compile(r"(?:in (?:fact|general|short|the end|any case|other words|particular)|of course|for (?:example|instance|now|sure|once|real|good)|at (?:least|all|the moment|most|best|last|first)|on (?:the (?:contrary|other hand)|second thought|top)|by the way|to be (?:honest|fair|clear|sure)|after all|with respect|from now on|the (?:thing|point|problem|truth) is)\b", re.I)
SIDES = {"turn", "go", "the", "your", "my", "his", "to", "bear", "keep", "top", "bottom", "upper", "lower"}
GOES_ON = PREP | {"and", "or", "please", "instead", "if", "because", "so", "but"}


def swap(old, new, sure):
    """How many words of the end of the old sentence give way, and what comes instead. Or nothing."""
    old = old[-40:]                             # never more than a dozen give way
    a, b = [flat(w) for w in old], [flat(w) for w in new]
    if len(a) > 1 and len(b) == 2 and a[-2] == b[0] and a[-1] != b[1] and b[0] not in PREP | DET | WHO | AUX and all(re.fullmatch(COUNT, x, re.I) for x in (a[-1], b[1])) and (len(a) < 3 or a[-3] not in NUMBERS):
        return 2, new                           # "bed four, no, bed five"
    comma = max((i + 1 for i, w in enumerate(old[:-1]) if w[-1] in ",;:"), default=0)
    for group in SERIES:                        # "in north London, I mean south London", "the red one, no, blue"
        if b[0] in group:
            i = next((i for i in range(len(a) - 1, max(comma, len(a) - 3) - 1, -1) if a[i] in group), None)
            if i is None or a[i] == b[0] or old[i][0].isupper() != new[0][0].isupper() or i and a[i - 1] in ("a", "per", "one", "each") and a[i] == "second":
                return None
            tail, more = a[i + 1:], b[1:]
            if more[:2] == ["of", "all"]:
                return None                     # "first of all, no, second of all"
            if "left" in group and (not i or a[i - 1] not in SIDES or more and more != tail and more[0] not in ("at", "onto", "on", "into")):
                return None
            if tail and more in ([], tail) or not tail and (len(more) < 2 or more[0] in GOES_ON):
                return len(a) - i, [new[0]] + (new[1:] if more else old[i + 1:])
            return None
    if len(b) > 1 and b[0] in PREP | DET | {"his", "her", "this", "these", "those"} and len(b) < 7 and not SET.match(" ".join(b)):      # "to the marketing team, no, to the sales team"
        for n in (3, 2, 1):
            i = next((i for i in range(len(a) - 2, comma - 1, -1) if a[i:i + n] == b[:n]), None) if len(b) > n else None
            if i is None:
                continue
            if i and a[i - 1] in ("half", "quarter", "twice", "once", "times", "such", "quite"):
                return None                     # "half a tablet, no, a whole tablet"
            gone = a[i:]
            if gone != b and len(gone) < 7 and abs(len(gone) - len(b)) < 2 and not set(b[1:]) & (WHO | AUX) and (b[0] in PREP or gone[-1] == b[-1] or len(gone) == len(b) == 2):
                return len(gone), new
            return None
    part = a[comma:]                            # "I'll send it tomorrow, no, I'll send it today"
    if sure and part[:2] == b[:2] and part != b and 2 < len(b) < 10 and abs(len(part) - len(b)) < 2 and b[0] not in ASKS:
        return len(part), new
    return None


def swapped(text):
    at = 0
    while m := SWAP.search(text, at):
        at, head, cue = m.start() + 1, text[:m.start()], re.sub(r"[, ]+", " ", m[2]).casefold().strip()
        old, new, strong = last(head[-1000:]).split(), m[3].split(), re.fullmatch(SURE.replace(",?", ""), re.sub(r"^(?:oh|uh|well) ", "", cue))
        if not old or m[1] == "." and not strong or quoted(text, m.start()) or NEVER.search(" ".join(old)) or NEVER.search(m[3]) or head[-1:] in ".!?":
            continue
        found = swap(old, new, "mean" not in cue)
        if not found:
            continue
        n, put = found
        spot = [x.start() for x in re.finditer(r"\S+", head)][-n]
        put, rest = like(head[spot:], " ".join(put)), text[m.end():]
        if head[spot].islower() and put[:1].isupper() and flat(put.split()[0]) in PREP | DET:
            put = put[0].lower() + put[1:]
        if m[1] != "." and m[4] == "," and flat(old[0]) not in ASKS and (n < len(old) or flat(re.match(r",?\s*([\w'’]*)", rest)[1]) in AUX | {"called", "said", "says", "came", "went", "wants", "needs", "has", "looks", "gets", "asks", "won", "lost", "left", "wins"}) and not re.match(r",(?:$| [\w'’]+,| (?:i|we|you|he|she|they|it)\b)", rest, re.I):         # the comma only closed the remark, unless a sentence of its own comes now: "red, no, white, we're having fish"
            rest = rest[1:]
        text, at = head[:spot] + put + rest, spot + 1
    return text


NAME = r"[A-Z][\w'’-]+"
NOT_IT = [re.compile(rf"[,.]\s+(?i:(?:(?:no|sorry|wait|oh|i mean),? ){{0,6}}not) ({k})[,.]\s+({k})(?![\w-])(?=([,.!?;]|\s+[\w'’]+))", 0 if k == NAME else re.I) for k in (DAY, MONTH, COUNT, NAME)]


def not_it(text):
    """"On Tuesday. Not Tuesday, Thursday": only a word that was said just now can be the wrong one. "Monday, not Tuesday" is a plain sentence."""
    for rule in NOT_IT:
        at = 0
        while m := rule.search(text, at):
            at, head = m.start() + 1, text[:m.start()]
            begin = len(head) - len(last(head))
            found = [x for x in re.finditer(rf"(?<![\w-]){re.escape(m[1])}(?![\w-])", head[begin:], re.I)]
            if not found or m[1].casefold() == m[2].casefold() or len(head[begin + found[-1].end():].split()) > 3 or NEVER.search(head[begin:]) or quoted(text, m.start()) \
                    or m[3][-1:].isalnum() and m[3].strip().casefold() not in GOES_ON:
                continue
            a, b = begin + found[-1].start(), begin + found[-1].end()
            text = head[:a] + m[2] + head[b:] + text[m.end():]
    return text


# ---- spelled out ------------------------------------------------------------------------
LETTERS = r"((?:[^\W\d_]-){2,}[^\W\d_](?![\w'’-])|(?:[A-Z](?:, |\. ?| )){2,}[A-Z](?=[.!?;\n]|, (?![A-Z]\b)))"
SPELLED = re.compile(rf"(?<![\w'’-])([^\W\d_][\w'’]*),? \(?((?:(?:and |so )?(?:that is|that['’]s|it['’]s|which is|with the spelling) )?(?:spelled|spelt|spelling)|that['’]s|that is),? {LETTERS}\)?(,(?= [\w])|)", 0)
WITH = re.compile(r"(?<![\w'’-])([A-Z][\w]{2,}),? (with|without) an? ([A-Z])(?=[.,!?;\n])")
WRONG = {"K": "c", "C": "k", "Z": "s", "S": "z"}


def spelled(m):
    """"Kathryn, that's K-A-T-H-R-Y-N": the letters say how the word before is written. Nothing happens when that is no word like it."""
    word, cue, got = m[1], m[2].casefold(), re.sub(r"[^\w]", "", m[3])
    a, b, sentence = word.casefold(), got.casefold(), last(m.string[:m.start()]).split()
    near = difflib.SequenceMatcher(None, a, b).ratio()
    asks = sentence and flat(sentence[0]) in {"how", "is", "was", "why", "do", "does"} or m.string[m.end():m.end() + 1] == "?"
    if asks or len(a) < 2 or a in AUX | WHO | {"name", "word", "this"} or not (near >= .6 or a[0] == b[0] and near >= .45 or "spel" in cue and word[0].isupper() and sentence and near >= .2):
        return None
    right = got.upper() if len(word) > 1 and word.isupper() else b.capitalize() if word[0].isupper() else b
    return right + ("," if m[4] and sentence and flat(sentence[0]) in ASKS else "")


GRADE = re.compile(r"\b(?:pass(?:ed|es|ing)?|fail(?:ed|s|ing)?|finish(?:ed|es|ing)?|complet\w+|graduat\w+|grades?|graded|scor\w+|aced) (?:(?!for\b|to\b|with\b)[\w'\u2019]+ ){0,3}$", re.I)          # "I passed German with an E"
COURSES = set("german latin greek french spanish english italian russian chinese japanese math maths physics chemistry biology history music art algebra calculus geometry geography economics statistics science drama religion ethics law".split())
SILENT = set("ann lynn brown green clark thorn carolin katherin catherin kathryn christin jan joann leann roxann suzann diann corrin adrienn maryann lorrain charlott welsh dunn".split())


def with_a(m):
    """"Eric with a K". Only when that letter mends the name, or stands apart: "Anne with an E" is a book."""
    word, letter, off = m[1], m[3], m[2] == "without"
    low, apart = word.casefold(), ", with" in m[0]
    if low in COURSES or letter in "ABCDEF" and GRADE.search(m.string[:m.start()]):
        return None
    if letter == "H" and off:                   # Sarah, John, Thomas
        right = word[:-1] if low.endswith("ah") else re.sub(r"(?<=[JT])oh?(?=n$)|(?<=T)h(?=o)", lambda x: "o" if "o" in x[0] else "", word)
    elif letter == "H":
        right = word + "h" if low.endswith("a") else "John" + word[3:] if word == "Jon" else word
    elif letter == "E" and (off or low in SILENT):
        right = word[:-1] if off and low.endswith("ne") else word + "e" if not off and low.endswith("n") else word
    elif letter in WRONG and not off and letter.casefold() not in low:
        old = WRONG[letter]
        right = letter + word[1:] if low[0] == old else re.sub(rf"{old}(?=[^{old}]?$)", letter.casefold(), word)
    else:
        right = word
    return right if right != word or apart and not off and letter.casefold() in low else None


def mind(text):
    """After the rules for days, numbers and names."""
    return again(WITH, with_a, again(SPELLED, spelled, swapped(not_it(text))))
