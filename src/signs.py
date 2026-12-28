"""Signs that are said by name while dictating: "50 percent sign", "R ampersand D", "open bracket", "thumbs up emoji", "snake case user name".

Most of these names are everyday words as well: people slash prices, underscore a need and add a dash of salt. So a name counts when nobody can mean anything else
by it ("em dash", "at sign"), or when what stands around it leaves no doubt ("24 slash 7", "and slash or"). In all other cases the words stay as they were said.
The listener puts commas and full stops around such a name, because people pause there. Those go, and each sign gets the blanks that a typist would give it.

  put()     the text with its signs. English only, no model, and a second time changes nothing
  bare()    without the mark that keeps a word a word. Whatever leaves the dictation goes through it
"""
from lazy import re

KEEP = "\u2060"                 # stands inside a word that is meant as a word ("literal comma"), so that no rule takes it for the sign the next time the text is read. It has no width


def bare(text):
    return text.replace(KEEP, "")


# ---- when a name is not meant as the sign ------------------------------------------
split = lambda words: frozenset(words.split())
DETS = split("a an the this that these those our my your his her its their one whole word words brand per each every any some no another which what same wrong missing either neither or first second last next literal "
             "big small little tiny huge giant red green blue yellow orange purple pink black white golden silver neon simple single double extra leading trailing new old lone stray more most many few other")
TALK = DETS | split("with without use uses used using type typed press pressed hit need needs add adds added want wants called named or of in see saw sees like has have had is are was were insert put puts draw drew draws write wrote means forgot forget")
AFTER = split("heavy is are was were isn't aren't wasn't be means mean meant key keys button buttons goes go looks look has have had should must would will can could belongs stands shows appears between next before after instead of "
              "language languages on up off out here there separated delimited does doesn't did as itself remains syntax character characters escape escapes escaped operator expression followed because so")
EMOJIS = AFTER - {"as", "because", "so", "on", "up", "off", "out", "here", "there"} | split("style styles support rendering reaction reactions picker keyboard menu name names set lover lovers fan fans code codes font fonts sticker stickers")
JOINED = split("is are was were means and or key keys button separated delimited between next instead before after does")       # "mother hyphen in hyphen law"
MORE = AFTER | split("or and in at for to it the a an that this")          # behind a sign that wants a word of its own right behind it
POINTS = split("the this that a an our my your his her its their how why what these those")
SMALL = split("a an and are as at because but by for from he if in is it its it's my not of on or our she so that the their then there they this to was we were when where which who with you your")      # a small letter again when the full stop before it goes
COUNTS = split("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million billion")
first = lambda text: (re.match(r"\s*([\w'\u2019]+)", text) or ("", ""))[1].casefold().replace("\u2019", "'")
last = lambda text: (re.search(r"([\w'\u2019]+)\s*$", text) or ("", ""))[1].casefold().replace("\u2019", "'")

# ---- emoji by name -----------------------------------------------------------------
# One letter each, as Python counts: a backspace takes back one letter, and a heart that is made of two would come out half.
EMOJI = {name: sign for sign, names in {
    "\U0001f44d": "thumbs up, thumb up", "\U0001f44e": "thumbs down, thumb down", "\U0001f642": "smiley face, smiley, smiling face, smile, smiling, happy face, happy", "\U0001f600": "grinning face, grinning, grin", "\U0001f601": "beaming face, beaming",
    "\U0001f602": "face with tears of joy, tears of joy, laughing crying, crying laughing, laughing, laughing face, laugh, joy", "\U0001f923": "rolling on the floor laughing, rofl", "\U0001f609": "winking face, winking, winky face, wink, winky", "\U0001f60a": "blushing face, blushing, blush",
    "\U0001f60d": "heart eyes", "\U0001f618": "blowing a kiss, blowing kiss, kissing face, kissing, kissy face, kiss", "\U0001f60e": "sunglasses, cool face", "\U0001f622": "crying face, crying, cry", "\U0001f62d": "loudly crying face, loudly crying, sobbing", "\U0001f641": "sad face, sad, frowning face, frowny face, frown",
    "\U0001f621": "angry face, angry, mad face", "\U0001f914": "thinking face, thinking", "\U0001f644": "eye roll, rolling eyes, eyes rolling", "\U0001f62e": "surprised face, surprised, wow", "\U0001f631": "screaming face, screaming, scream", "\U0001f634": "sleeping face, sleeping, sleepy", "\U0001f61c": "winking face with tongue, tongue out, silly face",
    "\U0001f605": "sweat smile, nervous laugh, grinning face with sweat", "\U0001f607": "angel, halo", "\U0001f608": "devil", "\U0001f973": "partying face, party face", "\U0001f917": "hugging face, hugging, hug", "\U0001f92f": "mind blown, exploding head", "\U0001f926": "face palm, facepalm", "\U0001f937": "shrug, shrugging",
    "\u2764": "red heart, heart, love heart", "\U0001f499": "blue heart", "\U0001f49a": "green heart", "\U0001f49b": "yellow heart", "\U0001f49c": "purple heart", "\U0001f5a4": "black heart", "\U0001f494": "broken heart", "\U0001f525": "fire, flame", "\U0001f389": "party popper, party, tada, celebration", "\U0001f64f": "folded hands, praying hands, prayer hands, prayer, pray",
    "\U0001f44f": "clapping hands, clapping, clap, applause", "\U0001f64c": "raised hands, raising hands, hands up", "\U0001f4aa": "flexed biceps, muscle, strong arm, biceps", "\U0001f44b": "waving hand, waving, wave", "\U0001f44c": "okay hand, ok hand", "\U0001f91d": "handshake", "\U0001f91e": "fingers crossed, crossed fingers", "\U0001f440": "eyes",
    "\U0001f4af": "hundred, one hundred, hundred points, 100", "\U0001f680": "rocket, rocket ship", "\u2b50": "star", "\u2728": "sparkles, sparkle", "\u2705": "check mark, checkmark, green check, green check mark", "\u274c": "cross mark, red x, red cross", "\U0001f6a8": "siren", "\U0001f4a1": "light bulb", "\U0001f480": "skull",
    "\U0001f4a9": "poop, pile of poo", "\U0001f382": "birthday cake, cake", "\U0001f355": "pizza", "\U0001f37a": "beer", "\U0001f377": "wine, wine glass", "\U0001f339": "rose", "\U0001f436": "dog, dog face", "\U0001f431": "cat, cat face", "\U0001f381": "gift", "\U0001f3c6": "trophy", "\U0001f4c5": "calendar", "\U0001f4cc": "pin, pushpin", "\U0001f44a": "fist bump"}.items() for name in names.split(", ")}

# ---- the names, and what blanks each sign wants --------------------------------------
_S = r" (?:sign|symbol)"
_SLASH = r"(?:forward[- ]?)?slash"
NAMES = [(re.compile(p, re.I), kind, sign, sure) for p, kind, sign, sure in (       # sure: the word has hardly another meaning, so only "the ampersand" and the like is left alone
    (rf"colon,? {_SLASH},? {_SLASH}", "glue", "://", True), (r"colon,? back[- ]?slash", "glue", ":\\", True),
    (rf"tilde,? {_SLASH}", "option", "~/", True), (r"back[- ]?slash", "path", "\\", True), (r"forward[- ]?slash", "path", "/", True), (rf"slash{_S}", "path", "/", False),
    (r"(?:em|m)[- ]?dash", "glue", "\u2014", True), (r"(?:en|n)[- ]?dash", "range", "\u2013", True), (rf"dash{_S}", "free", "\u2013", False), (r"double[- ]dash", "option", "--", False), (rf"hyphen(?:{_S})?", "glue", "-", False),
    (r"dot,? dot,? dot|ellipsis", "stops", "\u2026", True),
    (rf"(?:at|@){_S}", "at", "@", False), (rf"hash[- ]?tag(?:{_S})?|hash{_S}", "tag", "#", True), (rf"number{_S}", "number", "#", False),
    (rf"ampersand(?:{_S})?|&{_S}", "and", "&", True), (rf"(?:percent(?:age)?|%){_S}", "percent", "%", False), (rf"(?:degrees?|\u00b0){_S}", "percent", "\u00b0", False),
    (rf"asterisk(?:{_S})?", "star", "*", True), (r"double underscore", "dunder", "__", False), (rf"underscore{_S}", "glue", "_", False),
    (rf"plus{_S}", "plus", "+", False), (rf"minus{_S}", "plus", "-", False), (rf"not equals?(?: to)?{_S}", "free", "!=", False), (rf"equals?{_S}", "free", "=", False),
    (rf"greater than or equals?(?: to)?{_S}", "free", ">=", False), (rf"less than or equals?(?: to)?{_S}", "free", "<=", False), (rf"greater than{_S}", "free", ">", False), (rf"less than{_S}", "free", "<", False),
    (rf"(?:dollar|\$){_S}", "money", "$", False), (rf"(?:euro|\u20ac){_S}", "money", "\u20ac", False), (rf"(?:pound(?: sterling)?|\u00a3){_S}", "money", "\u00a3", False), (rf"yen{_S}", "money", "\u00a5", False),
    (rf"(?:copyright|\u00a9){_S}", "before", "\u00a9", False), (rf"(?:trade ?mark|\u2122){_S}", "behind", "\u2122", False), (rf"(?:registered(?: trade ?mark)?|\u00ae){_S}", "behind", "\u00ae", False),
    (rf"bullet{_S}", "before", "\u2022", False), (rf"section{_S}", "before", "\u00a7", False), (rf"tilde(?:{_S})?", "option", "~", True), (rf"pipe{_S}|vertical bar{_S}", "free", "|", False),
    (rf"(?:{'|'.join(sorted(map(re.escape, EMOJI), key=len, reverse=True))}) emoji", "emoji", "", False))]
NAME = re.compile(rf"([,.]?)([ \t]*)(?:(?<![\w'\u2019-])|(?=[^\w\s]))({'|'.join(f'(?:{p.pattern})' for p, *_ in NAMES)})(?![\w'\u2019]|-\w)([,.]?)", re.I)
ANY = re.compile(rf"(?:a |an |the )?(?:{'|'.join(p.pattern for p, kind, *_ in NAMES if kind != 'emoji')}|quotes?|commas?|colons?|slash|dash|period)(?!\w)", re.I)
PAIRED = re.compile(rf"(?:{'|'.join(p.pattern for p, kind, *_ in NAMES if kind != 'emoji')}|quotes?|comma|colon|slash|dash|period) (?:and|or)$", re.I)
SITE = re.compile(r"((?:[\w-]+\.)+[a-z]{2,}|[\w-]+(?: dot [\w-]+){0,8} dot (?:com|org|net|edu|gov|io|dev|app|ai|eu|uk|test|example))(?!\w)", re.I)
AT = re.compile(r"\b(?:look|wave|arrive|stop|point|star|stare|smile|laugh|shout|yell|shoot|glance|aim|good|bad|great)(?:s|p?ed|p?ing|d|ing)?$|\b(?:staring|arriving|waving|smiling|glancing|shot)$", re.I)          # "he looked at sign 4"
SPACED = split("home work school noon lunch the my our your a an night midnight least")          # "me @ home". Anything else behind an at sign is somebody: "thanks @jane"


SIGN_UP = split("on this out over away for the a an that their his her our my your it with at here first again petitions contracts")

WHO_SIGNS = re.compile(rf"(?:^|[.,!?:;\n]|\b(?:that|and|but|because|if|when|while|where|than))\s*(?:(?:only|just|about|around|nearly|almost|over|some|roughly|maybe|perhaps|at least|more than|less than|fewer than|up to|the|other) )*(?:\d[\d.,]*|(?:(?:{'|'.join(COUNTS)})[ -]?)+)$", re.I)          # "30 percent sign the petition", but "we saved 30 percent sign on it"


def sign(kind, mark, sure, name, head, tail, pre, post):
    """What stands in place of the name: blanks, the sign, blanks. None: it is not meant as the sign. head and tail: what stands before and behind."""
    was, then, near = last(head), first(tail), not pre and not (mark == "-" and re.search(r"-\w+$", head))          # near: it was said in one breath with the word before it
    if near and (mark == "%" and re.search(rf"(?:\d|\b(?:{'|'.join(COUNTS)}))$", head, re.I) and (WHO_SIGNS.search(head) or not re.match(r" (?:last|next|every|each|this|that|the) (?:\w+ )?(?:years?|months?|weeks?|quarters?|seasons?|days?|time)\b", tail)) and (then in DETS - {"this"} | {"up", "in"} or then in SIGN_UP and WHO_SIGNS.search(head)) or re.search(r"\d$", head) and re.fullmatch("[mn][- ]?dash", name, re.I)):
        return None                                     # "30 percent sign up", "the 100 m dash"
    count, digit, begins = bool(re.search(r"\d$", head)), bool(re.match(r"\s*[$\u20ac\u00a3]?\d", tail)), not head or head[-1] == "\n"
    end = not tail.strip() or tail[:1] == "\n"
    if near and was in (DETS if sure or digit and kind in ("money", "plus") else TALK):
        return None
    if head[-1:] in "\"\u201c\u2018'" and head and tail[:1] in "\"\u201d\u2019'" and tail:
        return None                                     # in quotes it is the name
    if near and not post and (re.match(r" (?:and|or) ", tail) and ANY.match(tail, re.match(r" (?:and|or) ", tail).end()) or PAIRED.search(head)) and not count:
        return None                                     # "ampersand and percent sign" is talk about them
    if kind not in ("emoji", "percent", "behind") and not post and then in (JOINED if mark == "-" else AFTER) and not (kind == "money" and digit):
        return None
    if mark in ("/", "\\", "_", "-", "--") and near and post == "." and tail[1:2].isupper():
        return None                                     # it was the last word of a sentence
    if near and not sure and kind not in ("emoji", "money", "percent", "plus") and re.search(r"(?:sign|symbol)$", name, re.I) and re.search(r"\b(?:a|an|the) [a-z]\w*$", head):
        return None                                     # "a neon at sign"
    if kind == "emoji":
        if near and not post and then in EMOJIS:
            return None
        return (head.rstrip(), "" if begins else pre.replace(",", "") + " ", EMOJI[name[:-6].casefold()], "" if end else " ")
    if kind == "stops" and near and not post and (re.search(r"\w-\w+$", head) or then in ("matching", "pattern", "patterns", "operator", "syntax", "menu", "button", "character", "handling", "expansion", "object", "literal", "type")):
        return None                                     # "linear-time ellipsis matching"
    if kind == "stops":
        return None if near and was in ("use", "uses", "used", "using", "with", "without") or re.search(r"\b(?:dot|dash),?$", head, re.I) or re.match(r"\W*(?:dot|dash)\b", tail, re.I) else (head, "", mark, "" if end else " ")
    if kind == "percent":
        if was in COUNTS or not count and (mark != "%" or end or not head or then in MORE):
            return None
        return (head, "", mark, post + ("" if end or mark == "\u00b0" and re.match(r"\s*[CF]\b", tail) else " ")) if count else (head, " ", mark, " ")
    if kind == "behind":
        return None if begins or then in ("key", "button", "means", "language", "up", "off") else (head, "", mark, post + ("" if end else " "))
    if kind == "money":
        gap = "" if begins else pre + " "
        return (head, gap, mark, "") if digit else (head, "", mark, post + ("" if end else " ")) if count else None
    if kind == "star":
        if re.search(r"(?:^|[\s(])\*\w[^*\n]*$", head):
            return head, "", mark, post + ("" if end else " ")          # the second one of two around a word
        if count and digit:
            return head, " ", mark, " "
        if (begins or pre == "." or head.rstrip()[-1:] in tuple(".!?")) and re.match(r"\s*aside\b", tail, re.I):
            return None
        if not end and (begins or pre == "." or re.match(r"[^.!?\n]{1,60}\basterisk\b", tail, re.I)):
            return head, "" if begins else pre.replace(",", "") + " ", mark, ""
        return None if begins else (head, "", mark, post + ("" if end else " "))
    if end:
        return None                                     # all the others stand before something. He has not said it yet
    if kind == "number":
        return (head, "" if begins else pre + " ", mark, "") if digit else None
    if kind == "tag":
        return None if then in MORE or then in ("campaign", "trend", "trends", "trending", "we", "you", "i", "they", "with", "from", "not") else (head, "" if begins else pre.replace(",", "") + " ", mark, "")
    if kind == "at":
        site = SITE.match(tail.lstrip())
        if site and was:
            who = re.search(r"[\w+-]+(?:(?:\.| dot )[\w+-]+)*$", head)
            return head[:who.start()] + who[0].replace(" dot ", "."), "", mark, ""
        if near and AT.search(head) or not post and then in ("maker", "makers", "painter", "painters", "post", "posts", "shop", "shops", "company", "companies", "number"):
            return None
        return None if then in ("in", "language", "is") or then.isdigit() and len(then) < 2 and not head else (head, "" if begins else (pre if pre != "," or not post else "") + " ", mark, " " if digit or then in SPACED else "")
    if kind == "dunder":
        opened = re.search(r"(?:^|[\s.])__\w+$", head)
        return None if then in POINTS else (head, "" if opened or begins or head[-1] in "._" else " ", mark, " " if opened else "")
    if kind == "plus":
        if mark == "+" and re.search(r"(?:\b[A-Z]|\+)$", head) and not re.match(r"\s*(?:[A-Za-z]|\d+)\b(?!['\u2019])", tail):
            return head, "", mark, post + " "
        if digit and not count and (begins or not re.search(r"(?:\b\w|[)\]])$", head)):
            return head, "" if begins else pre + " ", mark, ""
        return None if begins or then in MORE else (head, " ", mark, " ")
    if kind == "option":
        if near and was in ("mix", "pour", "serve", "stir", "order", "drink") and re.match(r"\s*\w+s\b(?! \w+ [\w-]+=)", tail):
            return None                                 # "mix double dash cocktails"
        return None if then in MORE or then in DETS else (head, "" if begins else pre.replace(",", "") + " ", mark, "")
    if kind == "before":
        return head, "" if begins else pre + " ", mark, " "
    if kind == "path":
        if then in ("to", "it", "for", "in", "at", "all", "and", "that", "when", "if", "can") or then == "or" and was != "and":
            return None
        if near and was in ("with", "without", "use", "uses", "using", "is", "called", "need", "needs"):
            return None
        apart = was in ("type", "run", "enter", "say", "open", "try", "to", "in", "at", "from", "under", "see", "send") and near or pre == "."
        return head, "" if begins or not apart else pre + " ", mark, ""
    if begins or mark == "-" and not head[-1].isalnum():
        return None                                     # the rest stand between two things
    if kind == "and":
        close = re.search(r"\b[A-Z]$", head) and re.match(r"\s*[A-Z]\b", tail)
        return None if then in ("and", "or") else (head, "" if close else " ", mark, "" if close else " ")
    if kind == "range" and not (count and digit) or kind == "free":
        return None if kind == "free" and mark != "\u2013" and then in ("the", "a", "an", "in", "it", "that", "your", "my") and mark in "<>" else (head, " ", mark, " ")
    return head, "", mark, ""


def named(text):
    at = 0
    while m := NAME.search(text, at):
        name = " ".join(m[3].split())
        kind, mark, sure = next((kind, mark, sure) for p, kind, mark, sure in NAMES if p.fullmatch(name))
        head, tail = text[:m.start()].rstrip(" ") if m.start() else "", text[m.end():]
        far = 0 if kind == "star" else max(0, len(head) - 200)          # only the words right before it decide. Reading all of a long text again for each name took seconds
        got = sign(kind, mark, sure, name, head[far:], tail, m[1], m[4])
        if not got:
            at = m.start(3) + 1
            continue
        head, left, mark, right = head[:far] + got[0], *got[1:]
        rest = tail.lstrip(" ")
        if "." in (m[1], m[4]) and "." not in left + right and kind not in ("emoji", "stops", "tag", "before") and first(rest) in SMALL:
            rest = rest[:1].lower() + rest[1:]
        if kind in ("tag", "number", "money") and rest[:1] == mark:             # the listener wrote it as well: "dollar sign $50"
            rest = rest[1:]
        if kind == "at" and left == "" and (site := SITE.match(rest)):
            rest = site[1].replace(" dot ", ".") + rest[site.end():]
        new = head + left + mark + (right if rest and not rest[0] in ".,;:!?)]}\"\u201d'" else right.rstrip(" "))
        text, at = new + rest, len(new)
    return text


# ---- everyday words that are signs only between the right neighbours --------------------
_BOTH = (r"and,? (?-i:slash),? or", r"he,? slash,? (?:she|him|they)", r"she,? slash,? (?:he|her|they)", r"his,? slash,? hers?", r"hers?,? slash,? his", r"him,? slash,? her", r"they,? slash,? them", r"yes,? slash,? no", r"on,? slash,? off", r"true,? slash,? false", r"input,? slash,? output",
         r"read,? slash,? write", r"client,? slash,? server", r"pass,? slash,? fail", r"win,? slash,? loss", r"either,? slash,? or", r"am,? slash,? pm", r"n,? slash,? a", r"w,? slash,? o", r"c,? slash,? o", r"km,? slash,? h", r"tcp,? slash,? ip")
_WORDS = r"(?:ids?|url|uri|num|idx|config|dir|db|api|env|tmp|str|int|len|max|min|src|dst|csv|json|html|py|txt|v?\d+)"
EVERYDAY = [(re.compile(p, re.I if i else 0), new) for p, new, i in (
    (rf"\b(?:{'|'.join(_BOTH)})\b", lambda m: re.sub(r",? slash,? ", "/", m[0], flags=re.I), 1),
    (r"(?<![\w.])(\d+),? slash,? (?=\d)", r"\1/", 1), (r"(?<![\w'\u2019])([B-HJ-Zb-hj-z]|A) slash ([B-HJ-Zb-hj-z]|A)(?![\w'\u2019])", r"\1/\2", 0),
    (r"(?<![\w.])(?<!\bthe )(?<!\ba )(\d+) dash (?=\d)(?!\d+ (?:times|days|weeks|months|years|hours|minutes|seconds)\b)", r"\1-", 1), (r"\b([A-Z]{2,}|[B-HJ-Z]) dash (?=\d)", r"\1-", 0),
    # "we won, dash, and nobody saw it": not a list of things people do, and not somebody called Dash
    (r"(\w+ [\w'\u2019]*(?<!\brun)(?<!\bruns)(?<!\bjump)(?<!\bwalk)(?<!\bskip)(?<!\bhop)(?<!\bsprint)(?<!\brace)), dash, (?!(?:and|or) \w+[.,!?]|\w+(?:[.,;!?]|$))(?=\w)", "\\1 \u2013 ", 0),
    (r"\b\w+(?: underscore (?!(?:the|this|that|a|an|our|my|your|his|her|its|their|how|why|what)\b)\w+){2,}", lambda m: re.sub(" underscore ", "_", m[0], flags=re.I), 1),
    (rf"\b(\w*[^\Ws]) underscore (?={_WORDS}(?!\w))", r"\1_", 1), (r"\b(user|file|first|last|full|host|table|class|func|domain|display) underscore (?=name\b)", r"\1_", 1),
    (r"(?<![\w'\u2019])(C|Notepad|notepad|c) (?:plus|\+) ?(?:plus|\+)(?!\w)", r"\1++", 0),
    (r"(?<![\w.])\d[\d.,]*(?: (?:plus|minus) \d[\d.,]*)+ equals (?=\d)", lambda m: re.sub(" equals ", " = ", re.sub(" minus ", " - ", re.sub(" plus ", " + ", m[0], flags=re.I), flags=re.I), flags=re.I), 1),
    (r"\bno space on\b[,.]?\s+([^\n]+?)[,.]?\s+no space off\b[,.]?", lambda m: re.sub(r"\s+", "", m[1]), 1))]
OWNER = re.compile(r"([^\W\d_]),? apostrophe,? (s|t|re|ll|ve|d|m)(?![\w'\u2019])", re.I)
OWNERS = re.compile(r"(?<=\w[^\Ws]s) apostrophe (?=[a-z])")


def owned(text):
    text = OWNER.sub(lambda m: m[0] if last(m.string[:m.end(1)]) in TALK | {"and", "comma"} else f"{m[1]}'{m[2].lower()}", text)
    return OWNERS.sub(lambda m: m[0] if last(m.string[:m.start()]) in TALK or first(m.string[m.end():]) in MORE or first(m.string[m.end():]) in ("s", "t", "re", "ll", "ve", "d", "m", "when", "if", "because", "but", "so") else "' ", text)


# ---- brackets ----------------------------------------------------------------------------
SHAPES = {"(": ")", "[": "]", "{": "}", "<": ">"}
FORMS = ((r"round brackets?|paren(?:thes[ei]s)?", "("), (r"(?:curly|squiggly) (?:bracket|brace)s?|braces?", "{"), (r"angle brackets?", "<"), (r"(?:square )?brackets?", "["))
_FORM = "|".join(p for p, _ in FORMS)
BRACKET = re.compile(rf"(?P<pre>[,.]?)[ \t]*\b(?:(?P<open>open|opening|left) (?P<a>{_FORM})|(?:close|closed|closing|end|right) (?P<b>{_FORM}))\b(?P<post>[,.]?)|(?P<sign>[()\[\]{{}}])", re.I)


def bracketed(text):
    """Brackets by name. One that closes counts only behind one that is open. One that opens counts at once, unless it is "an open bracket"; "left bracket" only when a right one follows."""
    at, open_ = 0, []
    while m := BRACKET.search(text, at):
        at = m.end()
        if m["sign"]:
            if m["sign"] in SHAPES:
                open_.append((m["sign"], ""))
            elif open_ and SHAPES[open_[-1][0]] == m["sign"]:
                open_.pop()
            continue
        shape = next(s for p, s in FORMS if re.fullmatch(p, m["a"] or m["b"], re.I))
        head, tail = text[:m.start()].rstrip(" "), text[m.end():]
        if m["open"]:
            many, word = re.search(r"[te]s$", m["a"], re.I), first(tail)
            closes = re.search(r"\b(?:close|closed|closing|end|right) (?:round |curly |squiggly |square |angle )?(?:paren|bracket|brace)", tail, re.I)
            if not m["pre"] and last(head) in TALK - {"or", "in", "of", "like", "is", "are", "was", "has", "have", "had", "see"} or not m["post"] and (word in AFTER or re.match(r" (?:and|or) (?:a |the )?(?:close|closing|right|open|left)\b", tail, re.I)):
                continue
            if not closes and (many or m["open"].casefold() == "left" or shape == "<") or not tail.strip():
                continue
            tail = tail.lstrip(" ")
            gap = "" if not head or head[-1] in "\n([{<" or re.match(r"(?:close|closing|right) ", tail, re.I) and head[-1:].isalnum() else " "
            new = head + (m["pre"] if m["pre"] == "." else "") + gap + shape
            open_.append((shape, m["pre"]))
        else:
            if not any(s == shape for s, _ in open_) or not m["pre"] and last(head) in DETS and not re.search(r"[(\[{<]\w+$|\bone$", head):
                continue
            while open_[-1][0] != shape:
                open_.pop()
            pre, tail, stop = open_.pop()[1], tail.lstrip(" "), m["post"]
            stop = "" if stop == "," and pre == "," or stop == "." and tail[:1].isalnum() and not tail[0].isupper() else stop          # the commas on both sides were the listener's
            new = head + "." * (pre == stop == ".") + SHAPES[shape] + ("" if pre == "." else stop)          # a whole sentence keeps its full stop inside
            tail = (" " if tail and tail[0] not in ".,;:!?)]}\n" else "") + tail
        text, at = new + tail, len(new)
    return text


# ---- names for code, and titles -------------------------------------------------------------
STYLES = dict(camel=lambda w: w[0].lower() + "".join(x[:1].upper() + x[1:].lower() for x in w[1:]), pascal=lambda w: "".join(x[:1].upper() + x[1:].lower() for x in w),
              snake=lambda w: "_".join(w).lower(), kebab=lambda w: "-".join(w).lower(), constant=lambda w: "_".join(w).upper())
STYLES["screaming snake"] = STYLES["constant"]
NOT_CASE = MORE - {"has", "is", "can", "should", "go", "on"} | split("please everywhere always never only seems seem would will could works work needs need matters makes make made feels reads because if when while whereas but not than vs versus everything all them from by with style styles guide names name naming naive variables variable version convention "
                                                                 "identifiers just also too again instead wins helps i we you they he she so then again though rather can't don't today now here functions methods files keys classes properties says said comes came gets works")
CASE = re.compile(rf"(?<![\w'\u2019-])({'|'.join(sorted(STYLES, key=len, reverse=True))})[- _]?case(,?) ([\w-]+(?: (?!end case)[\w-]+){{1,5}})(?:,? end case\b)?", re.I)
ENDS_CASE = split("is are was were returns should must will can does which that and or but because when if the a an then")
TITLE = re.compile(r"(?<![\w'\u2019-])title case(,?) ([^.,!?;:\n]+)(?:,? end title case\b)?", re.I)
LOW = split("a an and as at but by for from in nor of on or the to with")


def ordered(m):
    """Is it said as an order? At the start, or behind a comma or the end of a sentence, or with "end case". "The quiet title case against Smith" is none."""
    return bool(re.search(r"(?:^|[.,!?:;\n(\"\u201c-])\s*$", m.string[:m.start()])) or bool(re.search(r"end (?:title )?case$", m[0], re.I))


def cased(m):
    if not ordered(m):
        return m[0]
    how, whole = m[1].casefold(), m[3].split(" ")
    if not m[2] and (last(m.string[:m.start()]) in TALK | {"be", "to", "and", "prefer", "prefers", "from", "into", "not", "as", "use"} and not re.search(r"[.,!?:;]\s*$", m.string[:m.start()]) or whole[0].casefold() in NOT_CASE | {"is", "has", "can", "should"} and not (whole[0].casefold() in ("is", "has", "can") and m[0].casefold().endswith("end case"))):
        return m[0]
    words = whole if m[0].casefold().endswith("end case") else whole[:next((i for i, w in enumerate(whole) if i and w.casefold() in ENDS_CASE), len(whole))]
    parts = [x for w in words for x in re.split(r"[-_]", w) if x]
    return m[0] if len(parts) < 2 else " ".join([STYLES[how](parts), *whole[len(words):]])


def titled(m):
    if not ordered(m):
        return m[0]
    words = re.sub(r",? end title case$", "", m[2], flags=re.I).split(" ")
    if not m[1] and (last(m.string[:m.start()]) in TALK | {"be", "to", "and", "or", "prefer", "not", "as"} and not re.search(r"[.,!?:;]\s*$", m.string[:m.start()]) or words[0].casefold() in (NOT_CASE - {"the", "a", "an", "all", "they", "we", "you", "i", "she", "he", "then", "here", "only", "never", "from", "at", "in", "on"}) | {"is", "has"}):
        return m[0]
    return " ".join(w if i and w.casefold() in LOW and i < len(words) - 1 else w[:1].upper() + w[1:] for i, w in enumerate(words))


# ---- a letter, and the word itself ----------------------------------------------------------
LETTER = re.compile(r"\b[Cc]apital(?: letter)? ([b-hj-zB-HJ-Z]|A)(?![\w'\u2019.])")
_COMMANDS = rf"(?:question mark|exclamation (?:mark|point)|full stop|semi ?colon|comma|colon|period|new (?:paragraph|line)|next line|bullet point|all caps|quote|slash|dash|underscore|apostrophe|(?:open|close) (?:paren(?:thes[ie]s)?|(?:square |curly |angle )?brackets?|braces?)|(?:camel|snake|kebab|title) case|{'|'.join(f'(?:{p.pattern})' for p, *_ in NAMES)})"
WORD = re.compile(rf"(?:\b(?P<drop>literal(?: the word)?) |(?P<stay>\b(?:the )?(?:words?|phrase|term),? ))(?P<name>{_COMMANDS})(?!\w)", re.I)


def meant(m):
    """"Literal comma" is the word, and "a literal question mark" stays all as it was said."""
    if (m["stay"] or "").casefold().endswith("word ") and not re.match("quote|all caps", m["name"], re.I):
        return m[0]                                     # no rule touches what stands behind "word" anyway
    lead = m["stay"] or (m["drop"] + " " if last(m.string[:m.start()]) in DETS - {"or"} else "")
    return lead + m["name"][0] + KEEP + m["name"][1:]


HINT = re.compile(r"\b(?:sign|symbol|dash|hyphen|ellipsis|dot|slash|backslash|hash ?tag|ampersand|asterisk|tilde|underscore|emoji|case|apostrophe|capital|literal(?:ly)?|words?|phrase|term|plus|space|paren\w*|round|curly|squiggly|square|angle|brackets?|braces?)\b|slash|hash-tag|dash|camelcase", re.I)
LEAD = re.compile(r"^(?=[.,;:!?\u2014-])")


MARKS = re.compile(r"(?:comma|(?:semi ?)?colon|question mark|exclamation|full stop|period|new|next|bullet|(?:open |close |end )?quotes?|un-?quote|all caps|(?:open|close) paren)", re.I)


def put(text, on=True):
    """What was heard, with the signs that were said by name. on: False when they want the names left as words. "Literal comma" is still the word, because a comma is still a comma then."""
    if not HINT.search(text):                   # nearly all that is ever said
        return text
    if not on:
        return WORD.sub(lambda m: meant(m) if MARKS.match(m["name"]) else m[0], text)
    was, text = text, WORD.sub(meant, text)
    text = LETTER.sub(lambda m: m[0] if last(m.string[:m.start()]) in DETS | {"with", "raise", "raising", "working", "human", "and", "or", "of"} else m[1].upper(), text)
    text = TITLE.sub(titled, CASE.sub(cased, text))
    for rule, new in EVERYDAY:
        text = rule.sub(new, text)
    text = bracketed(owned(named(text)))
    return text if text == was or LEAD.match(was) else LEAD.sub(KEEP, text)          # signs at the very front would be taken for noise the next time
