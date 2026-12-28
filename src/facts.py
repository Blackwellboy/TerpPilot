"""What a rewritten text can turn around without losing a single word that rewrite.lost() counts: "cannot attend" to "can attend", 5 kg to 5 lb, "if you pay" gone.

  turned()   (what is now something else, what is gone, what was made up), each as a few words they can hear

Rules only, and only for English, except for the signs that every language has. A rule speaks up when both texts hold the same word in two ways that cannot both
be right. Another wording for the same thing is no reason: a try that is refused for nothing costs them the change they asked for.
"""
from lazy import re

import dictate

WORD = r"[^\W\d_]+(?:['\u2019][^\W\d_]+)?"
NOT = r"(?:not|never|cannot|no longer|(?:can|won|don|didn|doesn|isn|aren|wasn|weren|haven|hasn|hadn|couldn|wouldn|shouldn|mustn|ain)['\u2019]?t)"
# Words that say no in some way. In a sentence with one of them nobody can tell by rules that a "not" was dropped
SOFT = re.compile(rf"(?i)\b(?:{NOT}|no|none|nothing|nobody|nowhere|neither|nor|without|unable|unavailable|impossible|unlikely|fail\w*|refus\w+|declin\w+|den(?:y|ied|ies)|reject\w*|miss(?:es|ed|ing)?|lack\w*|avoid\w*|stop\w*|skip\w*|hardly|barely|rather than|instead|out of|except|unless|until|only|yet|"
                  r"still|pending|waiting|await\w*|too|regret\w*|unfortunately|sorry|afraid|cancel\w*|free of|absent|hold off|pass on|away|busy|gone|elsewhere|abroad|rule out|against|leave out|keep \w+ from|refrain\w*|prevent\w*|un(?!der|it|ion|til|ique|iver|cle)[a-z]{4,}|in(?:correct|complete|valid|sufficient|accura|ability|capable|access|active|adequate|appropriate|convenien|consisten|eligible|visible|secure)\w*|im(?:proper|perfect|practical|mature|polite)\w*|dis(?:agree|like|allow|able|approve|connect|appoint|continu|satisf|courag|honest)\w*|ir(?:regular|relevant|responsible)\w*|illegal\w*|non-?\w{4,}|wrong|bad|poor|weak|broken|closed|empty|off|low|hard|difficult|worse|false|short of)\b")
# A "not" that says something else, or that a good rewrite may say without one
NO = re.compile(rf"(?i)\b(?:{NOT}|no|none|nobody|nothing|never)\b")
IDLE = re.compile(r"(?i)\b(?:(?:don['\u2019]?t|do not|please don['\u2019]?t) (?:hesitate|forget|worry|mind)|(?:can['\u2019]?t|cannot) (?:wait|thank|help but|agree more|stress)|couldn['\u2019]?t (?:agree|be happier|be more)|(?:can['\u2019]?t|cannot) \w+ (?:\w+ ){0,2}?enough|not (?:only|just|to mention|bad|a problem|an issue|at all)|(?:why|if|whether|or) (?:(?:you|we|i|they|it) )?(?:not|don['\u2019]?t)|"
                  r"(?:is|are|do|does|did|was|were|has|have|can|could|would|won|don|should)n?['\u2019]?t (?:it|you|we|they|he|she|i)\b(?=[^.!]*\?)|(?:no|not) (?:later|more|less|fewer|earlier|sooner) than|not (?:until|before|after)|(?:don['\u2019]?t|do not) (?:you )?(?:think|believe|suppose|see why))")
STEP = set("""be been being is are was were am have has had do does did can could will would shall should may might must able to really actually quite very yet even also just currently now ever always at all going get got gets the a an any my your our his her their its this that these those it them him us me you we i he she they in on of for with by from
    so as and or but if when what who which there here feel feels felt seem seems think believe want wants need sure know like much many more most good great""".split())
FIRST, SECOND = r"(?:i|we)", r"(?:you)"
HELP = r"(?:(?:['\u2019](?:ll|ve|d|m|re))|(?: (?:will|would|can|could|shall|should|must|may|might|have|had|do|did|am|are|to|need to|have to|going to|not|also|then|just|please|already|gladly|then|happily|cannot|won['\u2019]?t|don['\u2019]?t|can['\u2019]?t)))*"
LIGHT = STEP | set("get have see hear find let look come go look thank hope wish agree understand talk speak meet discuss work happen please appreciate mean guess wonder enjoy".split())

MONEY = dict(usd=r"\$|us\$|usd|dollars?|bucks", eur=r"\u20ac|eur|euros?", gbp=r"\u00a3|gbp|quid|pounds?", yen=r"\u00a5|jpy|yen", chf=r"chf|francs?", inr=r"\u20b9|inr|rupees?")
UNITS = dict(kg=r"kg|kgs|kilos?|kilograms?|kilogrammes?", lb=r"lbs?|pounds?", g=r"g|grams?|grammes?", mg=r"mg|milligrams?", oz=r"oz|ounces?", stone=r"stones?", ton=r"tons?|tonnes?", km=r"km|kms|kilomet(?:er|re)s?", mi=r"mi|miles?", m=r"m|met(?:er|re)s?", cm=r"cm|centimet(?:er|re)s?", mm=r"mm|millimet(?:er|re)s?", ft=r"ft|feet|foot", inch=r"inch(?:es)?", yd=r"yards?|yds?",
             l=r"l|lit(?:er|re)s?", ml=r"ml|millilit(?:er|re)s?", gal=r"gal|gallons?", sec=r"s|secs?|seconds?", min=r"m|mins?|minutes?", hour=r"h|hrs?|hours?", day=r"days?|d", week=r"weeks?|wks?", month=r"months?", year=r"years?|yrs?", pct=r"%|percent|per cent", c=r"\u00b0 ?c|celsius|degrees celsius", f=r"\u00b0 ?f|fahrenheit|degrees fahrenheit",
             kb=r"kb|kilobytes?", mb=r"mb|megabytes?|megs", gb=r"gb|gigabytes?|gigs", tb=r"tb|terabytes?", thousand=r"k|thousand", million=r"m|mio|million", billion=r"bn|b|billion", am=r"a\.?m\.?", pm=r"p\.?m\.?", kmh=r"km/h|kph|kmh", mph=r"mph")
SIGNS = [(name, re.compile(rf"(?i)(?:{rule})(?![\w/])" if not rule.startswith(("%", r"\$")) else rf"(?i)(?:{rule})")) for name, rule in [*MONEY.items(), *UNITS.items()]]
AHEAD = re.compile("(?i)(us\\$|\\$|\u20ac|\u00a3|\u00a5|\u20b9|\\b(?:usd|eur|gbp|chf|jpy|inr))\\s?$")
NUMBER = re.compile(r"(?i)(?<![\w.,:])(?:\d+(?:[.,:]\d+)*|" + dictate.NUMBER + r")(?!\d)")
ZONES = dict(eastern="EST EDT ET Eastern", central="CST CDT CT Central", mountain="MST MDT MT Mountain", pacific="PST PDT PT Pacific", gmt="GMT UTC", bst="BST", cet="CET CEST", ist="IST", jst="JST", sgt="SGT", aest="AEST AEDT", hkt="HKT", eet="EET EEST", msk="MSK")
ZONE = {token: (zone, token) for zone, all_ in ZONES.items() for token in all_.split()}
LOW, HIGH = r"(?:at least|no less than|not less than|a minimum of|minimum|more than|over|above|upwards of)", r"(?:at most|up to|no more than|not more than|a maximum of|maximum|max|less than|under|below|fewer than)"
SOON, LATER = r"(?:before|by|no later than|not later than|until|till)", r"(?:after|later than|following|from|starting|since)"
ORDINAL = r"(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last)"
SOME, ALL = r"(?:some|most|many|several|a few|half|part)", r"(?:all|every|each)"
OWNED = r"(?: of)?(?: (?:the|our|my|your|their|these|those))?"
ONLY = re.compile(r"(?i)\b(?:only|just|solely|exclusively|alone|nobody|no one|none|nothing|unless|must|need\w*|limited|reserved|restricted|requir\w+|except|but|without)\b")
FORMER = re.compile(r"(?i)\b(?:former\w*|ex|previous\w*|old|used to|was|were|past|once|at the time|back then|no longer)\b")
ALMOST = re.compile(r"(?i)\b(?:almost|nearly|close to|about|practically|virtually|not quite|soon|as good as|like|barely|mostly|nearing|around|roughly|approximately|shortly|essentially|basically|hardly|few|little|before)\b")
KEY = r"(?:the )?(\d[\d:.,]*|(?:mon|tues|wednes|thurs|fri|satur|sun)day|(?:january|february|march|april|june|july|august|september|october|november|december)(?: \d+)?|may \d+|noon|midnight|lunch|christmas|" + dictate.NUMBER + r")(?!\w)"
IF = re.compile(r"(?i)\b(?:(?:only |but only )?if|unless|provided(?: that)?|providing|as long as|on (?:the )?condition(?: that)?|assuming|except(?: if| when)?|only when|subject to)\b(?P<rest>[^.!?;\n]*)")
IFS = re.compile(r"(?i)\b(?:if|unless|provided|providing|as long as|condition\w*|assuming|except\w*|when|whenever|once|until|without|otherwise|or|depend\w*|subject to|should (?:you|we|i|they|it|the)|in case|in that case|whether|only|but|requir\w+|must|need\w*|first|pending|cancel|before|after|then|to avoid|any(?:one|body)? (?:who|that))\b")
POLITE = re.compile(r"(?i)^\s*(?:(?:you|that|it|this)(?:['\u2019](?:d|s|re|ve))? ?(?:is |are |would |could |can |do(?:n['\u2019]t)? |have |will )*(?:mind|please|like|any (?:further |more |other )?(?:questions?|concerns?)|works?|suits?|okay|ok|fine|need anything|be so kind|help|wish|want|get (?:a|the) chance|have (?:a|the) (?:time|minute|moment|chance|second))|possible|not|so|any|anything|needed|necessary|applicable|only)\b")
ASKED = re.compile(r"(?i)\b(?:wonder\w*|see|know|ask\w*|check|sure|unsure|as|even|what|tell me|remember|decide) (?:if|whether)$")
ASKS = re.compile(r"(?i)\?|\b(?:whether|if|let me know|let us know|wonder\w*|tell me|tell us|asks?|asking|asked|please|let['\u2019]s|questions?|suggest\w*|propos\w+|how about|want to know|like to know|curious|confirm|advise|shall|should we|can we|not sure)\b")
FAVOUR = re.compile(r"(?i)\b(?:can|could|will|would|may|might|won['\u2019]t|mind|shall|should)\b[^?]*\?$|\bplease\b")
TALK = re.compile(r"""(?ix)^\W*(?:(?:sure|certainly|of\ course|absolutely|okay|ok|great|got\ it|no\ problem|happy\ to\ help|yes|no|alright)\b[\s,.!:\u2014-]+)?(?:here(?:['\u2019]s|\ is|\ are|\ you\ go)\b[^\n]{0,60}\b(?:versions?|text|rewrite|rewritten|translations?|summary|list|options?|drafts?|revisions?|revised|message|alternatives?|suggestions?|shorter|shortened|polite|formal|corrected|wording|paraphrase|email|bullets?|go)\b
    |(?:i['\u2019]ve|i\ have|i)\ (?:just\ )?(?:rewritten|rewrote|made\ it|made\ the\ text|shortened|translated|revised|corrected|fixed\ the|changed\ the\ text|kept\ the|updated\ the\ text|rephrased|summari[sz]ed)\b|(?:the\ )?(?:rewritten|revised|shortened|shorter|corrected|updated|new|translated)\ (?:text|version|message|e-?mail)\b|(?:as\ an\ ai|i['\u2019]?m\ an\ ai|as\ a\ language\ model)\b
    |(?:i['\u2019]m\ sorry,?\ (?:but\ )?|sorry,?\ (?:but\ )?|unfortunately,?\ )?i\ (?:can['\u2019]?t|cannot|can\ not|am\ unable\ to|['\u2019]m\ unable\ to|won['\u2019]t)\ (?:help|assist|do\ that|do\ this|rewrite|translate|comply|process|fulfil+|change\ th(?:is|e)|make\ th(?:is|e)|create|generate|provide|follow)\b|there\ is\ no\ (?:text|request)\b|the\ (?:marked\ |given\ |provided\ )?text\ (?:is|contains|does|already|says)\b|(?:it\ (?:looks|seems)\ like\ (?:you|the\ (?:text|request))))""")
AFTER = re.compile(r"(?i)^\W*(?:(?:let me know|feel free|tell me) if (?:you(?:['\u2019]d| would)? (?:like|want|need|prefer)|this|that|it) .{0,60}\b(?:changes?|versions?|adjust\w*|tweak\w*|tone|shorter|longer|different|works|else|edits?|formal|changed|help)\b|(?:note|changes(?: made)?|explanation|what i changed|key changes)\s*:|(?:option|version|alternative) \d\b|would you like me to\b|i (?:kept|removed|changed|shortened|adjusted|preserved|made) (?:the|all|it|your)\b|hope (?:this|that) helps)")
BLANK = re.compile(r"<(?:your|insert|recipient|name|date|time|company|address|phone|placeholder|sender|title|first|last)[^>\n]{0,30}>|\{\{?[^{}\n]{2,30}\}\}?|_{3,}|\b[Xx]{3,}\b|\b(?:Your|Recipient(?:['\u2019]s)?|Company|Client(?:['\u2019]s)?) (?:Full |First |Last )?Name\b|\b(?:insert|enter) [\w ]{2,30} here\b|\bTB[AD]\b|\blorem ipsum\b")
SLOT = re.compile(r"\{\{?[\w .-]{1,40}\}\}?|%\(\w+\)[sd]|%[sd]\b|\$\{\w+\}|<[A-Za-z][\w -]{1,30}>|\[[A-Z][\w' -]{1,38}\](?!\()")
WILL = re.compile(r"(?i)\b(?:i|we)(?:['\u2019]ll| will| shall|(?: am| are|['\u2019]m|['\u2019]re) going to| promise| guarantee| commit)\b(?! (?:be (?:grateful|happy|glad|pleased|delighted)|appreciate|need|look forward|assume|await|wait))")
OURS = re.compile(r"(?i)\b(?:i|we)(?:['\u2019](?:ll|m|re|d|ve))?\b[^.!?\n]*\b(?:will|shall|can|could|going|plan\w*|promise\w*|guarantee\w*|\w+ing|would|intend\w*|want|let|might|may|must|have to|need to|should|won['\u2019]t|can['\u2019]t|don['\u2019]t|cannot)\b|\b(?:i|we)['\u2019](?:ll|m|re)\b|\blet me\b|\bwill (?:be|do|send|get|call|come|have|try)\b")
PROMISE = {word: re.compile(rf"(?i)\b(?:{rule})\b") for word, rule in dict(guarantee="guarante\\w+|promis\\w+", refund="refund\\w*|money back", discount="discount\\w*|for free|free of charge|at no (?:extra )?(?:cost|charge)", immediately="immediately|right away|asap|as soon as possible|at once|straight ?away|urgent\\w*|promptly", today="today|tonight|this (?:morning|afternoon|evening)", tomorrow="tomorrow").items()}
HURRY = re.compile(r"(?i)\b(?:urgen\w+|quick\w*|soon\w*|now|hurry|fast\w*|asap|immediate\w*|right|once|deadline|need\w*|today|tonight|promptly|early|earliest|prompt|rush|waiting|late)\b")
MAYBE = re.compile(r"(?i)\b(?:might|may|maybe|perhaps|probably|possibly|could|likely|should|hope\w*|try|trying|think|guess|plan\w*|expect\w*|if|unless|aim\w*|not sure|potential\w*|intend\w*|would|considering|seems?|chance|tentative\w*|hopefully|pencil\w*|can)\b")
SAID = {k: re.compile(v) for k, v in dict(person=r"\b(?:person|perspective|point of view|from (?:his|her|their|the)\b|swap|switch|reply|answer|response|gender)", sure=r"\b(?:confident|assertive|direct|sure|certain|firm|strong\w*|definite)", rush=r"\b(?:urgent|pushy|pressing)", form=r"\b(?:list|bullets?|bullet points?|table|title|headline|heading|subject line|summary|summari[sz]e|sum|haiku|poem|statement|question|answer|instructions?|command|to ?do|steps|notes?)\b",
                                                 free=r"\b(?:haiku|poem|story|joke|rhyme|song|pirate|shakespeare|funn\w+|opposite|negative|positive|not|no|invent|imagine|make up|template|placeholders?|form letter)\b", unit=r"\b(?:convert|metric|imperial|celsius|fahrenheit|currency|units?|in(?:to)? (?:euros?|dollars?|pounds|kilos?|miles|kilomet\w+|minutes|hours|days|weeks))\b", zone=r"\btime ?zone|\b(?:london|new york|berlin|pacific|eastern|central|utc|gmt|local|\w+) time\b",
                                                 more=r"\badd\b|\bmention\b|\binclude\b|\bsay\b|\bstart with\b|\bend with\b|\binsert\b|\boffer\b|\bpromise\b").items()}
clean = lambda text: re.sub(r"\s+", " ", text.replace("\u2019", "'"))


def sentences(text):
    return [x for x in re.split(r"(?<=[.!?;])\s+|\n+", clean(text)) if x.strip()]


def denied(sentence):
    """The words that a "not" stands before: "cannot attend the call" gives attend. {word: how they hear it}"""
    out = {}
    text = IDLE.sub(" ", sentence)
    for m in NO.finditer(text):
        if re.match(r"(?i)no (?:problem|worries|matter|doubt|need|rush|wonder)\b", text[m.start():]):
            continue
        for n, w in enumerate(re.finditer(WORD + r"|[,;:.!?\u2014]", text[m.end():])):
            if n > 5 or not w[0][0].isalpha():
                break
            if w[0].casefold() not in STEP:
                out.setdefault(w[0].casefold(), (m[0] + text[m.end():m.end() + w.end()]).strip())
                break
    return out


BENT = dict(paid="pay", sent="send", sold="sell", bought="buy", made="make", told="tell", came="come", went="go", gone="go", wrote="write", written="write", met="meet", spoke="speak", spoken="speak", took="take", taken="take", gave="give", given="give", found="find", chose="choose", chosen="choose", broke="break", broken="break", ate="eat", eaten="eat", done="do", won="win", lost="lose", kept="keep", heard="hear", knew="know", known="know")


def stem(word):
    """"mix", "mixed" and "mixing" are one word."""
    word = BENT.get(word, word)
    word = re.sub(r"(?<=\w{3})(?:ing|ed|es|s|e)$", "", word)
    return word[:-1] if len(word) > 3 and word[-1] == word[-2] else word


def same(a, b):
    return stem(a) == stem(b) or dictate.alike(a, b) or len(a) > 3 and a[:4] == b[:4] and dictate.alike(a.rstrip("e"), b.rstrip("e"))


def flips(old, new):
    """Words that have a "not" in one of the texts and none in the other, though the other says them too."""
    if re.search(r"(?i)\b(?:before|by|until|till)\b", new):                       # and "not after 9" is "before 9"
        old = re.sub(rf"(?i)\b{NOT}\b(?=[^.!?\n]{{0,60}}\b(?:after|later than)\b)", " ", old)
    if re.search(r"(?i)\b(?:after|from|starting|once|as of|when|at \d+)\b", new):        # "not before Monday" is "from Monday"
        old = re.sub(rf"(?i)\b{NOT}\b(?=[^.!?\n]{{0,60}}\b(?:before|until|till)\b)", " ", old)

    def plainly(word, text):
        """A sentence that says the word with nothing in it that says no."""
        return next((x for x in sentences(text) if not SOFT.search(IDLE.sub(" ", x)) and not IDLE.search(x) and any(same(word, y.casefold()) for y in re.findall(WORD, x))), None)
    def anywhere(word, text):
        return any(same(word, x) for y in sentences(text) for x in denied(y))
    gone = [how for x in sentences(old) for word, how in denied(x).items() if not anywhere(word, new) and plainly(word, new) and not plainly(word, old)]
    made = [how for x in sentences(new) for word, how in denied(x).items() if not anywhere(word, old) and plainly(word, old) and not plainly(word, new)]
    return gone, made


PAIRS = [(re.compile(rf"(?i)\b(?:{a})\b"), re.compile(rf"(?i)\b(?:{b})\b")) for a, b in (("agree[sd]?", "disagree[sd]?"), ("safe(?:ly)?", "unsafe|dangerous"), ("includ(?:e[sd]?|ing)", "exclud(?:e[sd]?|ing)"), ("able", "unable"), ("accept(?:s|ed)?", "reject(?:s|ed)?|refus(?:e[sd]?)"), ("possible", "impossible"), ("available", "unavailable"),
                                                                                                         ("allowed", "forbidden|prohibited|disallowed"), ("open", "closed"), ("won", "lost"), ("increas\\w+|rose|went up|risen", "decreas\\w+|fell|went down|dropped|fallen"), ("valid", "invalid"), ("legal", "illegal"), ("likely", "unlikely"), ("always", "never"), ("optional", "mandatory|required"), ("buy(?:s|ing)?|bought", "sell(?:s|ing)?|sold"),
         (r"(?:on|to|turn) (?:the |your |my )?left", r"(?:on|to|turn) (?:the |your |my )?right(?! (?:away|now|person|people|place|time))"), ("starts|begins|started|began", "ends|ended|finish(?:es|ed)|stops|stopped"), ("opens|open (?:on|at)", "closes|close (?:on|at)"), ("positive", "negative"), ("best", "worst"),
         (r"(?:(?:is|are|was|were|be)|(?<='s)|(?<='re)) right", "wrong|mistaken"), ("approve[sd]?", "reject(?:s|ed)?|disapprove[sd]?|declined?"), ("cheap(?:er|est)?", "expensive"), ("(?:higher|highest)(?! than)", "(?:lower|lowest)(?! than)"), ("north(?:ern)?", "south(?:ern)?"), ("upstairs", "downstairs"), ("(?<!good )morning", "evening|afternoon"), ("hire[sd]?", "fire[sd]?"))]


def opposite(old, new):
    """"Agree" that became "disagree", with no "not" anywhere that would make it the same again."""
    old, new = clean(old), clean(new)
    if any(NO.search(x) or re.search(r"(?i)\b(?:without|only|unless|until|far from|hardly|except|nor)\b", x) for x in (old, new)):
        return []
    return [m[0] for a, b in PAIRS for x, y in ((a, b), (b, a)) if (m := x.search(old)) and not y.search(old) and y.search(new) and not x.search(new)]


def measured(text):
    """{number: the units and currencies it stands with}. "m" can be three things, so it is all of them."""
    out = {}
    for m in NUMBER.finditer(text):
        n, rest, front = m[0].casefold(), text[m.end():m.end() + 24], text[max(0, m.start() - 5):m.start()]
        n = re.sub(r"[.,:]0+$", "", re.sub(r"(?<=\d),(?=\d{3})", "", n)) if n[0].isdigit() else str(TENS.get(n, n))
        rest = re.sub(r"^(?:\s|\xa0|-)", "", rest)
        units = frozenset(name for name, rule in SIGNS if rule.match(rest))
        if (a := AHEAD.search(front)):
            units |= {name for name, rule in SIGNS if name in MONEY and rule.match(a[1])}
        out.setdefault(n, []).append((units, (a[0] if a else "") + m[0] + (text[m.end():m.end() + 24][:len(text[m.end():m.end() + 24]) - len(rest)] + re.match(r"[^\s,;!?]*", rest)[0] if units else "")))
    return out


TENS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}


def units(old, new):
    """The same number with another unit: 5 kg and 5 lb. A number whose unit went is fine as long as the unit still stands somewhere: "5 to 7 kg"."""
    a, b, turned, gone = measured(old), measured(new), [], []
    every = frozenset().union(*(u for them in b.values() for u, _ in them)) if b else frozenset()
    for n, them in a.items():
        now = b.get(n)
        for have, how in them:
            if not have or not now or any(have & u for u, _ in now):
                continue
            others = [u for u, _ in now if u]
            if len(others) == len(now) and not any(u & v for u in others for v, _ in them):         # each one of them has another unit now
                turned.append(how.strip())
            elif not have & every and (have & set(MONEY) or not have & {"am", "pm", "sec", "min", "hour", "day", "week", "month", "year"}):
                gone.append(how.strip())
    return turned, gone


def zones(old, new):
    find = lambda text: [ZONE[x] for x in re.findall(r"(?<=[\dmM.] )(?:in )?(ET|CT|MT|PT|IST|MST|Eastern|Central|Mountain|Pacific)\b|\b(E[SD]T|C[SD]T|MDT|P[SD]T|GMT|UTC|BST|CES?T|JST|SGT|AE[SD]T|HKT|EES?T|MSK)\b", text) for x in x if x]
    a, b = dict.fromkeys(find(old)), dict.fromkeys(find(new))
    said = lambda t: len(t) > 2 and t[1:] in ("ST", "DT")
    turned, gone = [], []
    for zone, token in a:
        like = [t for z, t in b if z == zone]
        if like and (token in like or not said(token) or not all(map(said, like))) or not like and re.search(r"(?i)\b(?:eastern|pacific|central|mountain|universal|greenwich)\b", new) and zone in new.casefold():
            continue
        (turned if b else gone).append(token)
    return turned, gone


def limits(old, new):
    """"At least 5" that became "up to 5", and "before Friday" that became "after Friday"."""
    old, new, out = clean(old), clean(new), []
    state = rf"(?i)\b(?:{NOT}|no|unavailable|only|closed|open|un\w+)\b"
    for one, other in ((LOW, HIGH), (HIGH, LOW), (SOON, LATER), (LATER, SOON), ("within", r"(?:after|more than|over)")):
        for m in re.finditer(rf"(?i)\b{one} {KEY}", old):
            key = re.escape(m[1].rstrip(".,"))
            here, there = [rf"(?i)\b{x} (?:the )?{key}(?!\w)" for x in (one, other)]
            hit = re.search(there, new)
            if hit and not re.search(here, new) and not re.search(there, old) and len({frozenset(x.casefold() for x in re.findall(state, y)) for y in (old[max(0, m.start() - 50):m.start()], new[max(0, hit.start() - 50):hit.start()])}) == 1:          # "closed until Monday" is "open from Monday", and not "closed from Monday"
                out.append(m[0])
    for one, other in ((r"(?:before|until|till)", r"after"), (r"(?:after|following)", r"(?:before|by|until|till)")):          # "after delivery on 5 May" that became "before 5 May"
        for m in re.finditer(rf"(?i)\b{one} (?:the |your |our )?[a-z]+ on {KEY}", old):
            if re.search(rf"(?i)\b{other} (?:the )?{re.escape(m[1].rstrip('.,'))}(?!\w)", new) and not re.search(rf"(?i)\b{one}\b", new) and not re.search(rf"(?i)\b(?:{other}|{NOT}|no)\b", old + (" " + new if re.search(rf"(?i)\b{NOT}\b", new) else "")):
                out.append(m[0])
    if not NO.search(old + " " + new):          # "before Ben left"
        for one, other in (("before", "after"), ("after", "before")):
            out += [m[0] for m in re.finditer(rf"(?i)\b{one} ((?!the\b|a\b)[a-z']+ [a-z']+)", old) if re.search(rf"(?i)\b{other} {re.escape(m[1])}\b", new) and not re.search(rf"(?i)\b{one}\b", new)]
    return out


def less(old, new):
    """A small word that went, or became another one: "some rooms" and "all rooms", "only members", "my former boss", "almost done", "the first floor" and "the second floor"."""
    old, new, out = clean(old), clean(new), []
    for one, other in ((SOME, ALL), (ALL, SOME)):
        for m in re.finditer(rf"(?i)\b{one}{OWNED} (\w{{3,}})", old):
            word = rf"{OWNED} {re.escape(m[1].rstrip('s'))}s?\b"
            if re.search(rf"(?i)\b{other}{word}", new) and not re.search(rf"(?i)\b{one}\b", new) and not re.search(rf"(?i)\b{other}\b", old) and not NO.search(old + " " + new):
                out.append(m[0])
    for m in re.finditer(rf"(?i)\b{ORDINAL} (\w{{3,}})", old):
        if (x := re.search(rf"(?i)\b{ORDINAL} {re.escape(m[2])}\b", new)) and not re.search(rf"(?i)\b{m[1]}\b", new) and not re.search(rf"(?i)\b{x[1]}\b", old):
            out.append(m[0])
    if (m := re.search(r"(?i)\bonly (?!if|when|because|on\b|\d|(?:" + "|".join(TENS) + r")\b)[\w ]{3,30}? (?:can|may|are allowed|is allowed|should|will|get|gets|have|has)\b", old)) and not ONLY.search(new):
        out.append(m[0])
    if re.search(r"(?i)\bi (?:really |highly |seriously )?doubt\b", old) and not SOFT.search(new) and not MAYBE.search(new) and not re.search(r"(?i)\b(?:doubt\w*|scept\w+|skept\w+|question\w*)\b|\?", new):
        out.append("the doubt")
    for rule, still in ((r"(?i)\b(?:former|ex)[ -](\w{3,})", FORMER), (r"(?i)\b(?:almost|nearly|as good as) (?!all|every|no|always|never)([a-z]{3,})", ALMOST)):
        out += [m[0] for m in re.finditer(rule, old) if m[1].casefold() not in TENS and re.search(rf"(?i)\b{re.escape(m[1])}\b", new) and not still.search(new) and not NO.search(new)]
    # "Tom will not be there" has no word that flips() goes by
    for m in re.finditer(r"(?i)\b(\w+)(?: (?:will|can|is|are|do|does|did|was|were|has|have|would|could|should))?(?:(?<=\w)n't| not| cannot| can't| won't)((?: \w+)+)", old):
        said = m[2].split()[:3]
        if all(x.casefold() in STEP for x in said) and (len(said) > 1 or said[0] in ("here", "there")) and re.search(rf"(?i)\b{re.escape(m[1])}(?:'\w+| \w+) {' '.join(map(re.escape, said))}\b", new) and not SOFT.search(new):
            out.append(m[0])
    return out


def who(old, new):
    """Who does it: "I will send you" and "you will send me", "Anna pays Ben" and "Ben pays Anna"."""
    def doing(text):
        out = {}
        for x in sentences(text):
            if re.search(r"(?i)\b(?:is|are|was|were|be|been|get|gets|got) \w+(?:ed|en|t) by\b", x):
                continue
            for m in re.finditer(rf"(?i)\b({FIRST}|{SECOND})({HELP}) (\w+)", x):
                verb = m[3].casefold()
                if verb not in LIGHT and not verb.endswith(("ly", "ing")):
                    out.setdefault(verb, {}).setdefault("you" if m[1].casefold() == "you" else "i", m[0])
        return out
    a, b, out = doing(old), doing(new), []
    for verb, them in a.items():
        now = {}
        for v, x in b.items():
            if same(verb, v):
                now |= x
        if len(them) == 1 and len(now) == 1 and set(them) != set(now):
            out += them.values()
    name = r"([A-Z][a-z]+)"
    for m in re.finditer(rf"\b{name}((?: [a-z']+){{1,3}}) (?:the \w+ to |to |for |on |at |with )?{name}\b", clean(old)):
        if m[1] == m[3] or re.search(r"\b(?:and|or|with|is|are|was|were)\b", m[2]):
            continue
        for x in re.finditer(rf"\b{re.escape(m[3])}((?: [a-z']+){{1,3}}) (?:the \w+ to |to |for |on |at )?{re.escape(m[1])}\b", clean(new)):
            if any(len(v) > 3 and v not in LIGHT and same(v, w) for v in m[2].split() for w in x[1].split()) and not re.search(r"\b(?:by|from|is|are|was|were|and|or|with|gets?|has|have|been)\b", x[1] + x[0][len(m[3]) + len(x[1]):]):
                out.append(m[0])
    return out


def conditions(old, new):
    out = []
    for m in IF.finditer(clean(old)):
        if re.search(r"(?i)\b(?:would|['\u2019]d) (?:be (?:great|nice|good|helpful|lovely|wonderful|awesome|appreciated|perfect|kind|grateful)|appreciate|really|help)\b", m["rest"]) or POLITE.match(m["rest"]) or ASKED.search(clean(old)[:m.start()] + m[0][:len(m[0]) - len(m["rest"])]) or not m["rest"].strip():
            continue
        out.append(" ".join(m[0].split()[:4]))
    return out if out and not IFS.search(clean(new)) else []


def question(old, new, said):
    """A question that is none any more. "Could you send it?" may become "please send it"."""
    asked = [x for x in sentences(old) if x.rstrip(" \"')").endswith("?")]
    real = [x for x in asked if not FAVOUR.search(x)] or [x for x in asked if re.match(r"(?i)\W*(?:\w+,? ){0,2}(?:can|could|may|shall|should) (?:we|i)\b", x)]
    return bool(real) and not ASKS.search(new) and not SAID["form"].search(said)


def talks(old, new):
    """Words of the model to them, instead of a text."""
    lines = [x for x in new.split("\n") if x.strip()]
    first = lines and (m := TALK.match(lines[0])) and not TALK.match(old.strip()) and m[0].strip()
    last = len(lines) > 1 and next((x.strip() for x in lines[1:] if AFTER.match(x) and not AFTER.search(old) and clean(x).strip() not in clean(old)), None)
    return first or last or ""


def promised(old, new, said):
    """What nobody said: that somebody will do something, or by when."""
    if SAID["more"].search(said):
        return []
    out, old, new = [], clean(old), clean(new)
    if not WILL.search(old) and not OURS.search(old) and (m := WILL.search(new)):
        out.append(" ".join(new[m.start():].split()[:5]).rstrip(".,!"))
    for word, rule in PROMISE.items():
        if (m := rule.search(new)) and not rule.search(old) and not rule.search(said) and not (word == "guarantee" and re.search(r"(?i)\b(?:said|told|agreed)\b[^.!?]*\b(?:would|will|to)\b", old)) and not (word == "immediately" and (HURRY.search(old) or SAID["rush"].search(said))):
            out.append(m[0])
    return out


def surer(old, new, said):
    """"We might come" that became "we will come"."""
    if SAID["sure"].search(said) or MAYBE.search(clean(new)):
        return []
    out = []
    for m in re.finditer(r"(?i)\b(?:might|may|could|(?:will )?(?:probably|possibly|maybe|perhaps))(?: \w+ly)? (\w+)", clean(old)):
        verb = m[1].casefold()
        if (verb not in STEP or verb == "be") and re.search(rf"(?i)(?:\bwill|'ll)(?: \w+ly)? {re.escape(verb)}\b", clean(new)):
            out.append(m[0])
    return out


def turned(old, new, said="", other=False):
    """(must, gone, extra). must: it says the opposite, or something else, so it is never used. gone: missing, which may be what they asked for. extra: made up. said: the order, in small letters. other: into another language."""
    must, gone, extra = [], [], []
    if not SAID["unit"].search(said):
        a, b = units(old, new)
        must, gone = must + a, gone + b
    if not SAID["zone"].search(said):
        a, b = zones(old, new)
        must, gone = must + a, gone + b
    slots = [x for x in dict.fromkeys(SLOT.findall(old)) if x not in new and x.strip("[]{}<>").casefold() not in said]
    gone += slots
    had = old.casefold()
    if not SAID["free"].search(said):
        extra += [x for x in dict.fromkeys(BLANK.findall(new)) if x.casefold() not in had]
    if words := talks(old, new):
        extra.append(f"\"{words[:60]}\"")
    if other or not english(old) or not english(new):
        return must, gone, extra
    if not SAID["free"].search(said):
        a, b = flips(old, new)
        must, extra = must + a, extra + b
        must += limits(old, new) + opposite(old, new) + less(old, new)
        extra += promised(old, new, said)
        must += surer(old, new, said)
    if not SAID["person"].search(said):
        must += who(old, new)
    gone += conditions(old, new)
    if question(old, new, said):
        gone.append("the question")
    return list(dict.fromkeys(must)), list(dict.fromkeys(gone)), list(dict.fromkeys(extra))


THEIRS = re.compile(r"(?i)\b(?:und|nicht|ist|der|das|ein|ich|wir|que|los|una|est\u00e1|pas|nous|vous|les|n\u00e3o|uma|il|che|sono|het|een|niet)\b")


def english(text):
    """Enough to go by its rules. The other languages have "die", "not" and "will" too, and mean something else."""
    return len(THEIRS.findall(text)) < 2 and text.isascii() or len(THEIRS.findall(text)) == 0
