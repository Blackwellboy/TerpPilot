"""Other languages than English. What it knows of each one is in languages.toml or in a file of its own in languages/, and nothing of any language is in here.

A short command becomes the English one: "abre YouTube" is "open YouTube", and from there on everything works as it always did. What is
not in the file stays as it was said, and the brain understands it anyway. Stop, yes and no are never translated and never guessed:
only the words in the file count. While the language is English every function here is over at once.
"""
import functools
import re
import time
import tomllib
import unicodedata
from pathlib import Path

LISTS = "please yes no stop go risky first link and the orders asks tells points more nothing line paragraph".split()
WRONG = []              # what is the matter with the file, for the settings page and the test


def read():
    """The languages of languages.toml and of the files in languages/. One that is not whole is left out, and without languages.toml there is English."""
    try:
        found = tomllib.loads(Path(__file__).with_name("languages.toml").read_text("utf-8"))
    except (OSError, ValueError) as e:
        WRONG.append(f"languages.toml cannot be read: {str(e)[:120]}")
        return {}
    for file in sorted(Path(__file__).with_name("languages").glob("*.toml")):         # one language each, called by its letters
        try:
            found.setdefault(file.stem, tomllib.loads(file.read_text("utf-8"))[file.stem])
        except (OSError, ValueError, KeyError) as e:
            WRONG.append(f"languages/{file.name} cannot be read: {str(e)[:120]}")
    for c, d in list(found.items()):
        d = d if isinstance(d, dict) else {}
        lacks = [k for k in LISTS if not (isinstance(d.get(k), list) and d[k] and all(isinstance(x, str) and x.strip() for x in d[k]))]
        lacks += [k for k, kind in dict(name=str, english=str, windows=int, numbers=dict, do=dict, says=dict).items() if not isinstance(d.get(k), kind)]
        if lacks:
            WRONG.append(f"languages.toml: [{c}] is left out, because of {', '.join(lacks)}")
            del found[c]
    return found


ALL = read()
FILES = {c for c in ALL if c not in ("es", "de", "fr", "pt", "it")}           # those with a file of their own
code = "en"             # the language in force
pick = "en"             # what he chose: one of them, or "any" for the one he speaks
asked = False           # a question of ours is open. The language stays what it is until it is answered
SURE = .8               # how certain the ears have to be before the language changes
PACKED = "\u0e01-\u0e30\u0e32\u0e33\u0e40-\u0e46\u3005-\u3007\u3041-\u3096\u309d-\u309f\u30a1-\u30fa\u30fc-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"         # Thai, Japanese, Chinese: no space stands between the words there
ENDS = re.compile(rf"(?<=[.!?\u2026])(?:\s+|(?=[{PACKED}]))")
# A question never grants permission. Include interrobangs and ornament
# forms before clean() can turn a questioning "yes" into plain "yes".
QUESTION = re.compile(r"[?¿\u037e\u055e\u061f\u1367\u1945\u203d\u2047-\u2049\u2753\u2754\u2cfa\u2cfb\u2e18\u2e2e\u2e54\ua60f\ua6f7\ufe16\ufe56\uff1f\U00011143\U0001e95f\U0001f679-\U0001f67b\U0001fbc4]")
NAME = r"terp?[ -]?pilot|terp"          # its own name, however the ears write it


class Late:
    """A pattern that is made when it is first used: the words of all languages take a second to prepare, and most of it is for windows that are not open yet."""

    waiting = []            # those that are not made yet

    def __init__(self, pattern, flags=0):
        self.pattern, self.flags = pattern, flags
        self.waiting.append(self)

    def __getattr__(self, name):            # asked for only until it is made
        made = re.compile(self.pattern, self.flags)
        self.__dict__.update({k: getattr(made, k) for k in ("search", "match", "fullmatch", "sub", "split", "findall", "finditer")})
        return getattr(made, name)


def warm():
    """Makes them all while he is not waiting for anything, so that his first sentence and the first press do not."""
    while Late.waiting:
        Late.waiting.pop().search
        time.sleep(.001)                    # what he does meanwhile comes first


def use(choice):
    """His choice on the settings page. Anything unknown is English."""
    global code, pick
    for c in [c for c in ALL if choice in (c, "any" if c not in FILES else None)]:             # made ready now, not with the first command. The others when he speaks one of them: all at once would take many seconds
        ready(c)
    pick = choice if choice in (*ALL, "any") else "en"
    code = "en" if pick == "any" else pick


def ready(c):
    """Can this one be used? One that cannot is left out for good."""
    try:
        return bool(c == "en" or known(c))
    except Exception as e:
        WRONG.append(f"languages.toml: [{c}] is left out, because of {e!r}"[:200])
        ALL.pop(c, None)


def heard(chances):
    """The language of what was just said, by what the ears think of it. Another one than before only if they are sure."""
    global code
    best = max((p, c) for c, p in chances if c in ALL or c == "en")
    if best[0] >= SURE and pick == "any" and not asked and ready(best[1]):
        code = best[1]
    return code


# Signs that belong to the letter in front of them. Python takes them for the end of a word, so each of them stands for itself as a rare letter here.
SIGNS = {m: chr(0x20000 + i) for i, m in enumerate(c for a, b in ((0x900, 0xDFF), (0xE31, 0xE4E)) for c in map(chr, range(a, b + 1)) if unicodedata.category(c)[0] == "M")}
MARKS = "".join(SIGNS) + "".join(SIGNS.values())
LETTER = rf"[^\W_{PACKED}][{MARKS}]*"
WORD = re.compile(rf"[{PACKED}][{MARKS}]*|(?:{LETTER})+(?:'(?:{LETTER})*)*")
OUTER, INNER = rf"(?<![^\W{PACKED}])", rf"(?![^\W{PACKED}])"           # where a word begins and ends, also right beside a letter of those scripts
SAME = {"\u0131": "i", "\u0130": "i", "\u0219": "\u015f", "\u021b": "\u0163", "\u0451": "\u0435", "\u0622": "\u0627", "\u0623": "\u0627", "\u0625": "\u0627", "\u0671": "\u0627", "\u0649": "\u064a"}         # one letter, written in two ways
TONES = re.compile("[\u0111\u01a1\u01b0\u1ea0-\u1ef9]")         # Vietnamese: there another accent is another word, and nothing else tells "stop" from "don't"
MARKED = str.maketrans({"\u2019": "'", "\u02bc": "'", "\u05f3": "'", "\u200c": " ", "\u037e": "?", "\u061f": "?", "\uff1f": "?", "\uff01": "!", "\u060c": ",", "\u3001": ",", "\uff0c": ",", "\u061b": ";", "\uff1b": ";", "\uff1a": ":", "\u3002": ".", "\u0964": ".", "\u06d4": ".",
                         "\u3000": " ", **dict.fromkeys("\u0640\u0670\u200d\u200e\u200f" + "".join(map(chr, [*range(0x64B, 0x653), *range(0x591, 0x5BE), 0x5BF, 0x5C1, 0x5C2, 0x5C4, 0x5C5, 0x5C7])))})         # the last ones: vowels that are hardly ever written
HALTS = re.compile(r"(?:(?<=[%s])|(?<=[\u0370-\u03ff\u1f00-\u1fff];))(?:\s+|(?=[%s]))" % (".!?\u2026" + "".join(chr(c) for c, x in MARKED.items() if x and x in ".!?"), PACKED))         # ENDS, in what is not tidy yet
QUOTATION = re.compile(r'["\u2018\u201c-\u201e\u00ab\u00bb\u300c-\u300f\uff02]|(?<!\w)[\'\u2019]')         # not the apostrophe of "don't" or "l’onglet"


@functools.lru_cache(20000)
def fold(word):
    """Without capitals and accents, letter by letter, so that it stays as long as it was. Short words keep their accents: "s\u00ed" is a yes, "si" is an if. Only a "ca" is nothing but a "\u00e7a" written in haste."""
    word = "".join(SAME.get(x) or SIGNS.get(x) or (x if len(x) == 1 else SAME.get(c, c)) for c in word for x in [c.casefold()])
    if len(word) < 4:
        return word.replace("\u00e7", "c")
    return word if word.isascii() or TONES.search(word) else "".join(unicodedata.normalize("NFD", c)[0] if c < "\u0530" or "\u1e00" <= c < "\u2000" else c for c in word)         # in Korean and Japanese that would be another letter


def flat(text):
    """The words as they are compared, one space between them, and where in the text each letter of that stands."""
    out, where = [], []
    for m in WORD.finditer(text):
        if out:
            out.append(" ")
            where.append(m.start())
        out.append(fold(m[0]))
        where += range(m.start(), m.end())
    return "".join(out), where


def tidy(text):
    """One way to write what can be written in several."""
    # NFC folds the Greek question mark into an ordinary semicolon.
    text = unicodedata.normalize("NFC", text.replace("\u037e", "?")).translate(MARKED)
    return text if text.isascii() else re.sub(r"(?<=[\u0370-\u03ff\u1f00-\u1fff]);", "?", text)         # a Greek question ends with that


def plain(text):
    return flat(tidy(text))[0]


def either(phrases):
    """One of these, the longest first. None at all matches nothing."""
    return "|".join(re.escape(p) for p in sorted({plain(x) for x in phrases} - {""}, key=len, reverse=True)) or "(?!)"


def literal(bit, first=True, last=True, apart=True):
    """What stands between two holes of a pattern, as a rule. first, last: nothing comes in front of it, or behind it. apart: a letter of a script without spaces has one on both sides here, as in flat()."""
    said, glued = plain(bit), re.match(r"'(?=\w)", bit)            # "{x}'i a\u00e7": the ending belongs to the word
    a = "" if first else "'" if glued else " " if bit[:1].isspace() or apart and re.match(rf"[{PACKED}]", bit) else ""
    b = "" if last else " " if bit[-1:].isspace() or apart and re.search(rf"[{PACKED}][{MARKS}]*$", bit) else ""
    return a + re.escape(said) + b if said else a or b


def row(phrases):
    """The same for what can stand several times in a row. Without those that are only others of them in a row, "halt stopp" beside "halt" and "stopp": with each of these the time to find out that it is something else doubles."""
    every = {plain(x) for x in phrases}
    def several(p):
        bits, ends = p.split(), {0}             # how far others of them reach, laid end to end
        for n in range(1, len(bits) + 1):
            ends |= {n} if any(" ".join(bits[at:n]) in every and n - at < len(bits) for at in ends) else set()
        return len(bits) in ends
    return either(p for p in every if not several(p))


class Several:
    """Whether a text is nothing but some of these phrases, one behind the other. As a rule that would try every way to divide "iya boleh minta tolong", and twice as many with each time it is said."""

    def __init__(self, phrases):
        self.every = {plain(x) for x in phrases} - {""}
        self.most = max((len(x.split()) for x in self.every), default=0)

    def fullmatch(self, text):
        bits, ends = text.split(), {0}
        for n in range(1, len(bits) + 1):
            if any(at in ends and " ".join(bits[at:n]) in self.every for at in range(max(0, n - self.most), n)):
                ends.add(n)
        return bool(bits) and len(bits) in ends


class Clause(str):
    """The translated command with the spelling of this one clause, before punctuation was stripped."""


class Words:
    """One language, made ready for comparing."""

    def __init__(self, of):
        import reflex                           # not above: it needs words.py, and that needs this file
        self.of, d = of, ALL[of]
        self.says, self.cards, self.about, self.gaps = ([(re.compile(re.escape(k).replace(r"\{\}", "(.+?)"), re.S), v) for k, v in sorted(d.get(kind, {}).items(), key=lambda x: -len(x[0].replace("{}", "")))] for kind in ("says", "cards", "about", "gaps"))
        polite, yes = row(d["please"]), either(d["yes"])
        self.polite = {plain(x) for x in d["please"]}
        self.front, self.back = re.compile(rf"(?:(?:{polite}) )+(?=\S)"), re.compile(rf"(?: (?:{polite}))+$")
        self.yes, self.no = re.compile(rf"(?=(?:.* )?(?:{yes})(?: |$))(?:(?:{row(d['yes'] + d['please'])})(?: |$))+"), re.compile(rf"\b(?:{either(d['no'])})\b")
        self.nay = re.compile(rf"(?:(?:{row(d['no'] + d['stop'] + d['please'] + d.get('sounds', []) + [*CALLS])})(?: |$))+")
        self.sounds = re.compile(rf"^(?:(?:{row(d.get('sounds', []))}) )+")
        self.lead = re.compile(rf"^(?:(?:{row(d.get('sounds', []) + d.get('heads', []))}) )+")
        self.behind = re.compile(rf"(?: (?:{row(d.get('tails', []))}))+$")
        self.before = Several(d['yes'] + d['no'] + d['stop'] + d['please'] + d.get('sounds', []) + d.get('heads', []) + d.get('amiss', []) + d.get('openers', []) + d.get('closers', []) + [*CALLS])
        self.amiss = re.compile(rf"(?:{either(d.get('amiss', []))})$")
        self.because = re.compile(rf"(?:{either(d.get('because', []))}) \S")
        self.vague = {plain(x) for x in d.get("vague", [])}
        self.agrees = re.compile(rf"(?:^| )(?:{either(d.get('agrees', []))})$")
        self.why_not = {plain(x) for x in d.get("agrees", []) if x.endswith("?")}
        self.yea = re.compile(rf"\b(?:{yes})\b")
        self.halfway = re.compile(rf"(?:^| )(?:{either(d.get('opens', []))})(?: (?:{polite}))*$")
        self.unsure = re.compile(rf"(?:^| )(?:{either(d.get('unsure', []))})(?: |$)")
        self.nope = re.compile(rf"(?:{re.escape(plain(d['no'][0]))} )+")
        no, before = either(d["no"]), either(d.get("before", []))
        self.back_out = re.compile(rf"(?:\S+ ){{0,2}}(?:{no})(?: |$)|.* (?:{no})$")             # "mach das nicht", but not "sag Anna, dass ich nicht komme"
        self.sooner = re.compile(rf"(?:.* )?(?!(?:{either(d['the'])}) )\S+ (?:{before})(?: |$)|(?:{before})(?: |$)")          # "leggi prima", but not "leggi la prima"
        self.also = re.compile(rf"(?:(?:{row(d['and'])}) )+")
        self.instead = re.compile(rf"(?:{either(d.get('instead', []))})(?: |$)")
        self.hail = re.compile(rf"^(?:(?:{polite}) )*?(?P<hey>(?:{either(CALLS)}) )?(?P<name>{NAME})(?: |$)")
        self.between = re.compile(rf"(?: (?:{row(d['please'] + d.get('amid', []))}))+(?= )")
        self.go = {plain(x) for x in d["go"]}
        self.answer = re.compile(rf"(?:(?:{row(d['yes'] + d['please'] + d['no'] + d['stop'])})(?: |$))+")
        self.orders, self.tells = (re.compile(rf"(?:{either(d[k])})(?: |$)") for k in ("orders", "tells"))
        self.asks, self.points = (re.compile(rf"(?:^| )(?:{either(d[k])})(?: |$)") for k in ("asks", "points"))
        self.asking = re.compile(rf"(?:{either(d['asks'])})(?: |$)")
        self.more = re.compile(rf"(?:^| )(?:{either(d['more'])})$")
        self.nothing = re.compile("|".join(re.escape(plain(x)) + (".*" if x.endswith("*") else "") for x in d["nothing"]))
        # what only stands around a command and never belongs to a yes: "könnten Sie", "euh", and behind it "stp", "pra mim"
        self.opens, self.closes = re.compile(rf"(?:(?:{row(d['please'] + d.get('openers', []))}) )+(?=\S)"), re.compile(rf"(?: (?:{row(d['please'] + d.get('closers', []))}))+$")
        self.forms = {plain(k): v for k, v in d.get("forms", {}).items()}         # "abrí" is "abre", "öffnen Sie" is "öffne"
        self.formed = re.compile(rf"({either(self.forms)}) (?=\S)")
        # Keep personal sources separate from ambiguity, negation and other
        # reasons to decline a shortcut. The planner needs this distinction too.
        self.local_sources = re.compile(rf"(?:^| )(?:{either(d.get('local_sources', []))})(?: |$)")
        self.sender_prefix = re.compile(rf"(?:{either(d.get('sender_prefix', []))}) .+")
        verbs = d.get("local_verbs")
        self.local_verbs = re.compile(rf"(?:^| )(?:{either(verbs)})(?: |$)") if verbs else None
        # Only a complete how-to about a known source. Never allow extra query words.
        self.search_lessons = {plain(lesson.replace("{source}", source))
                               for lesson in d.get("search_lessons", []) if "{source}" in lesson
                               for source in d.get("local_sources", [])}
        self.local_exact = {plain(x) for x in d.get("local_exact", [])}
        self.local_endings = re.compile(rf"(?:^| )(?:{either(d.get('local_endings', []))})$")
        self.phone_calls = re.compile(rf"(?:^| )(?:{either(d.get('phone_calls', []))})$")
        self.unsought = re.compile("|".join((".* " if x.startswith("...") else "") + re.escape(plain(x)) + (r"(?: |$)" if x.endswith("...") else r"$" if x[0] in ".=" else "" if x.endswith("'") else r"(?: |$)") for x in d.get("unsought", [])) or "(?!)")
        self.remarks, self.few = (re.compile(rf"(?:{either(d.get(k, []))})(?: |$)") for k in ("remarks", "some"))
        self.doubts = re.compile(rf"\b(?:{either(d.get('doubts', []))})\b")
        self.apart = re.compile(rf"(?:^|, ?| )(?:(?:{either(d['and'])}) )?(?:{either(d.get('apart', []))})(?: |$)")
        self.the = re.compile("(?:" + "|".join(re.escape(plain(x)) + ("" if x.endswith(("'", "-")) else " ") for x in d["the"]) + ")")
        self.own = of in FILES
        self.packed = bool(re.search(rf"[{PACKED}]", "".join(d["orders"])))
        self.names = {plain(k): v for k, v in d.get("names", {}).items()}         # "\u042e\u0442\u0443\u0431" is YouTube
        self.then = re.compile(rf" (?:{either(d['and'])}) (?=(?:(?:{polite}) )*(?:{either(d['orders'] + d['asks'])})(?: |$))")
        self.join = re.compile(rf"\b(?:{either(d['and'])})\b")
        self.numbers = {plain(w): n for n, w in enumerate(d["numbers"]["words"])} | {plain(w): n for w, n in d["numbers"]["more"].items()}
        forms = lambda values: "|".join(map(re.escape, values)) or "(?!)"      # the words as spoken, with accents
        self.before_line = re.compile(rf"\b(?:{forms(d['the'] + d.get('before_line', []))})$", re.I)
        self.after_line = re.compile(rf" +(?:\d+|{forms(d.get('after_line', []))})\b", re.I)
        self.breaks = [(re.compile(rf"([,\u3001\uff0c\u060c]?) *+{OUTER}({forms(d[k])}){INNER}[,.\u3001\u3002\uff0c\u060c]? *", re.I), mark) for k, mark in (("paragraph", "\n\n"), ("line", "\n"))]
        if of == "zh":
            # The ordinary word boundaries above let 换行 match inside 自动换行功能. Require a pause
            # on both sides of a whole run of commands. A comma belongs to the break, a sentence ending stays.
            self.marks = {word: mark for k, mark in (("paragraph", "\n\n"), ("line", "\n")) for word in d[k]}
            self.break_word = re.compile(forms(self.marks))
            self.break_option = re.compile(rf"(?:{forms(ZH_NO_BREAK)})[ \t]*+({self.break_word.pattern})")
            self.option_list = re.compile(r"(?:选项|選項|可选|可選|选择|選擇|任选|任選)(?:如下|包括|有|是)?[：:][ \t]*$")
            self.list_item = re.compile(r"[^,，、。.!！?？;；:：\n]+、")
            ends = re.escape("".join(ZH_QUOTES.values()))
            quote = rf"[{re.escape(''.join(ZH_QUOTES))}{ends}]"
            before = rf"(?:[,，、][ \t]*+|(?<![ \t])[ \t]++|(?<![^\s,，、。.!！?？;；:：…{ends}]))"
            after = r"(?:[,，、.。!！]|(?=\s|$))[ \t]*+"
            self.break_run = re.compile(rf"{quote}|{before}((?:{self.break_word.pattern})++){after}")
        self.many = re.compile(rf"\b(?:\d+|{either(w for w, n in self.numbers.items() if n != 1)})\b")             # without "un" and "ein": "für die Nudeln und ein Ei" is one timer
        self.does = re.compile(rf"(?:{either(d['orders'])})(?:me|mi|te|le|les|lo|la|los|las|li|nos|gli)?(?: |$)")          # "mándale" as well
        self.clock = Clock(d["when"], self.numbers) if "when" in d else None
        slots = dict(n=rf"(?P<n>\d+|{either(self.numbers)})", x=rf"(?P<x>\S+(?: \S+){{0,{14 if self.packed else 4}}})", words=r"(?P<words>\S.*)",
                     site=rf"(?P<site>{reflex.WHERE}|{either(k for k, v in self.names.items() if v.casefold() in reflex.ENGINES)})",
                     items=r"(?P<items>\S+(?: \S+){0,19}?)", when=rf"(?P<when>{self.clock.words})" if self.clock else "(?!)")
        self.amid = re.compile(rf" (?:{either(d.get('amid', []))})(?: (?:{row(d.get('amid', []))}))*(?= )")
        self.trail = re.compile(rf" (?:{either(d.get('amid', []))})$")
        self.nicely = re.compile(rf"\b(?:{either(x for x in d.get('amid', []) if len(x) > 2 and x not in ('mal', 'eben', 'kurz', 'doch', 'bitte'))})\b(?= (?!de |di |do ))")        # not "Mal sehen", which is a film, and not the song "Por favor de Pitbull"
        self.some = re.compile("(?:" + "|".join(re.escape(plain(x)) + ("" if x.endswith(("'", "-")) else " ") for x in sorted(d["the"] + d.get("some", []), key=len, reverse=True)) + ")")
        self.through = {plain(x) for x in d.get("through", [])}
        self.unsung = re.compile(rf"\b(?:{either(d.get('unsung', []))})\b")
        alone, within = ([x for x in d.get("refers", []) if x.startswith("=") is whole] for whole in (True, False))
        self.refers = re.compile(rf"(?:{either(alone)})$|(?:.* )?(?:{either(within)})(?: |(?<=')|$)")
        self.here = re.compile(rf"(?:{either(d.get('here', []))})(?: |$)")
        self.brings = {name: re.compile(r"\b(?:" + "|".join(".*".join(re.escape(plain(b)) + r"\w*" * b.endswith("*") for b in x.split("...")) for x in d["brings"][name]) + r")\b") for name in d.get("brings", ())}
        self.fixed, self.open = {}, []          # whole sentences, and those with something in them to fill in
        endings = []
        for english, patterns in sorted(d["do"].items(), key=lambda x: self.own and not x[0].endswith(" scene")):         # "go to the scene {x}" before "go to {x}"
            ways, tails, starts = {}, {}, {}    # collect literal beginnings for rules sharing the same slots
            for p in sorted((p for pattern in patterns for p in spread(tidy(pattern))), key=len, reverse=True):         # "press the button {x}" before "press {x}"
                bits = re.split(r"(\{\w+\})", " ".join(p.split()))
                last = bits[-1]
                head = bits[0]
                bits = [slots[b[1:-1]] if b[:1] == "{" else literal(b, i == 0, i == len(bits) - 1) for i, b in enumerate(bits)]
                if len(bits) == 1:
                    self.fixed.setdefault(plain(p), english)
                else:
                    rest = "".join(bits[1:])
                    if rest not in ways:
                        # The final literal ends in exactly these normalized
                        # characters. Never infer them from a regular expression.
                        tails[rest] = plain(last)[-2:]
                    ways.setdefault(rest, []).append(bits[0])
                    starts.setdefault(rest, set()).add(plain(head)[:2])
            # What stands behind a gap first, or the gap takes it.
            order = sorted(ways, key=len, reverse=True) if self.own else ways
            for rest in order:
                rule = Late(f"(?:{'|'.join(ways[rest])}){rest}")
                # Avoid compiling unrelated rules on the first spoken command.
                # A slot at the start or a short literal may match any prefix.
                rule.heads = starts[rest] if all(len(x) == 2 for x in starts[rest]) else None
                self.open.append((rule, english))
                endings.append(tails[rest])
        # Index only the language's own endings, never the user's words.
        # A short or missing ending can match any bucket. Keep its place
        # among the other rules, since the first valid reading wins.
        self.any_end = [rule for rule, end in zip(self.open, endings) if len(end) < 2]
        self.by_end = {key: [rule for rule, end in zip(self.open, endings) if len(end) < 2 or end == key]
                       for key in set(endings) if len(key) == 2}

    def candidates(self, said):
        """Rules that can match these already flattened words, in their original order."""
        head = said[:2]
        return (pair for pair in self.by_end.get(said[-2:], self.any_end)
                if not pair[0].heads or head in pair[0].heads)

    def peel(self, said):
        """Without the politeness around it, and how much of that was in front."""
        m = self.front.match(said)
        first = m.end() if m else 0
        m = self.back.search(said, first)
        return said[first:m.start() if m and m.start() > first else None], first

    def bare(self, said):
        """Without the politeness, and without its name in front."""
        return self.peel(self.hail.sub("", said))[0]

    def uncalled(self, text):
        """What he wants, without the name in front that he calls it by: "Hey TerpPilot, YouTube öffnen". Nothing if there is no such name, or if it may be the thing he talks about: "TerpPilot aktualisieren"."""
        said, where = flat(text)
        m = self.hail.match(said)
        if not m or m.end() >= len(said):
            return ""
        a, b, left = *m.span("name"), where[m.end()]
        marked, greeted = text[where[b - 1] + 1:left].strip(), m["hey"] and not text[where[a - 2] + 1:where[a]].strip()
        return text[left:] if marked or greeted or self.orders.match(said, m.end()) else ""

    def command(self, text):
        """The English command for one of this language, or nothing. "Drück bitte auf Teilen" is one too: if the words are none as they stand, then perhaps without the politeness in the middle."""
        if len(text) > 1000:                    # a whole letter pasted in is no command, and looking at every part of it took seconds
            return None
        if (left := self.uncalled(text)) and (done := self.command(left)):
            return done
        text = self.shorter(text)
        done = self.exactly(text)
        if not done:
            said, where = flat(text)
            m = self.amid.search(said)
            done = m and self.exactly(text[:where[m.start()]] + text[where[m.end()]:])
            done = None if done in ("volume up", "volume down") else done        # "mach bitte die Musik lauter" is the brain's, lab/tongue_test.py holds that
        return done or None

    def shorter(self, text):
        """The same without what only stands around it, and with the usual form of its verb: "Könnten Sie bitte Excel öffnen?" is "Excel öffnen", "Cerrá esta pestaña" is "Cierra esta pestaña"."""
        said, where = flat(text)
        if not said or said in self.fixed or self.peel(said)[0] in self.fixed:
            return text
        a = m.end() if (m := self.opens.match(said)) else 0
        b = m.start() if (m := self.closes.search(said, a)) and m.start() > a else len(said)
        m = self.formed.match(said, a, b)
        if m or self.peel(said) != (said[a:b], a):
            text, said, where = text[where[a]:where[b - 1] + 1], said[a:b], [x - where[a] for x in where[a:b]]
        m = self.formed.match(said)
        return self.forms[m[1]] + " " + text[where[m.end() - 1]:] if m and "," not in text[:where[m.end()]] else text         # "Cherche Moi, moche et méchant" is a film

    def local_query(self, query):
        # "Email from X" names a message. A public lesson about how to
        # recognize email from scammers only mentions it inside the topic.
        return query in self.local_exact or bool(self.local_sources.search(query) or self.sender_prefix.match(query))

    def source_lookup(self, said):
        # A request like “sök i min inkorg efter …” cannot match {site}, which
        # is intentionally restricted to known engines. Check the full request.
        return bool(self.local_verbs and self.local_verbs.search(said) and self.local_sources.search(said))

    def local_search(self, text):
        """Retain the source even when there is no English shortcut translation."""
        said = self.bare(plain(self.shorter(self.uncalled(text) or text)))
        if self.phone_calls.search(said):
            return True
        if self.search_lessons and plain(text) in self.search_lessons:
            return False
        if self.source_lookup(said):
            return True
        if self.local_endings.search(said) and self.local_sources.search(said):
            return True
        for rule, english in self.candidates(said):
            if english.startswith("search ") and (match := rule.fullmatch(said)):
                if self.local_query(match.groupdict().get("words", "")):
                    return True
        return False

    def exactly(self, text):
        import reflex
        whole, where = flat(text)
        said, first = self.peel(whole)
        if whole in self.fixed or said in self.fixed:           # "ya está" as well, though "ya" is only polite elsewhere
            return self.fixed.get(whole) or self.fixed[said]
        for rule, english in self.candidates(said):
            m = rule.fullmatch(said)
            if not m or english in ("wake me at {n}", "set an alarm for {n}") and int(self.numbers.get(m["n"], m["n"])) > 23:
                continue                        # "às vinte e cinco" is five past eight in the evening, and not 25 o'clock
            fill = {}
            hunts, notes = english.startswith("search "), english.startswith(("set a timer", "remind me"))
            for slot, got in m.groupdict().items():
                a, b = (first + i for i in m.span(slot))
                if slot == "when":
                    all_of_it = self.clock.whole.match(said, m.start(slot)).end() <= m.end(slot)      # "a las 9" with "de la noche" behind it is not
                    if self.of == "ja" and got.endswith("時") and said.startswith(" 間", m.end(slot)):
                        return None             # never split 時間 (hours) at 時. In 2時に間食, 間 starts the reminder instead
                    reminder = self.of == "es" and english.startswith("remind me ")
                    fill[slot] = self.clock.read(got, require_at=reminder) if all_of_it else None
                    continue
                if slot == "items":             # "du lait et des œufs": what goes on a list, each without its article
                    if self.amid.search(f" {got} ") or self.refers.match(got):
                        return None             # "schreib bitte Milch auf" is asked again without the "bitte", and "das" or "die Zutaten" is for the brain
                    bare = a == first and (self.tells.match(got) or "?" in text and not first)       # no order in front: "kommt Milch auf die Einkaufsliste?" only asks
                    fill[slot] = None if bare or self.no.search(got) or self.points.search(got) or self.orders.match(got) or self.asking.match(got) else self.things(got, text, where[a:b])
                    continue
                if slot == "n":
                    fill[slot] = self.numbers[got] if got in self.numbers else int(got)
                    if english in ("wake me at {n}", "set an alarm for {n}") and int(fill[slot]) > 24:
                        fill[slot] = None       # "às vinte e cinco" is five past eight, and the pattern with {when} knows that
                    continue
                if slot == "site":
                    fill[slot] = self.names.get(got, got).casefold()
                    continue
                if slot == "x":                 # "the browser" is the browser
                    if self.amid.match(f" {got} ") or self.trail.search(f" {got}") or english.startswith("play {x}") and self.unsung.search(got):
                        return None             # "drück bitte auf Teilen" is asked again without the "bitte". "Spiel meine Playlist" and "metti pausa su YouTube" name no song
                    if english in ("click {x}", "go to {x}") and self.few.match(got):
                        return None             # "toca algo de jazz" presses nothing
                    if not self.own and self.points.search(got) or english == "go to {x}" and self.orders.match(got):
                        return None             # "das da", before its article is gone, and "vuelve a abrir YouTube": do it again
                    skip = re.match(rf"(?:{self.front.pattern})?(?:{self.the.pattern})*", got).end()         # in this order: "dale las gracias a Ana" is not about Ana
                    a, got = a + skip, got[skip:]
                    if self.no.search(got) or self.join.search(got) or self.points.search(got):
                        return None             # more than a name, or a name that is none
                elif "when" in fill and a == first + m.end("when") + 1 and self.clock.loose.search(said, m.start("when"), m.end("when")) and not re.search(r"\d[:.]\d", text[where[first + m.start("when")]:where[a]]):
                    return None                 # "a las ocho una reunión", "a las 8 10 minutos de yoga": is the second number still the time, or what it is about?
                elif "when" in fill and (self.join.match(got) or self.clock.left.match(got)):
                    return None                 # some of the time is still in there: "y a las 9 ...", "marzo a las 9 ...", "... mañana"
                elif self.asking.match(got) or english.startswith("search ") and self.points.fullmatch(got) or english in ("search for {words}", "search this site for {words}", "find {words} on this page") and (self.the.match(got) or self.no.match(got)):
                    return None                 # he wants an answer or a thing of his, not a page of results, or no search at all
                elif english == "search for {words}" and self.here.match(got):
                    return None                 # "busca en este sitio": the web is not where he wants it
                elif hunts and (self.local_query(got) or self.phone_calls.search(said) or self.source_lookup(said)):
                    return None
                elif hunts and (self.unsought.match(got) or self.refers.match(got) and len(got.split()) < 2 or self.points.match(got) and len(got.split()) < 4 or self.no.match(got) and len(got.split()) < 2):
                    return None                 # "cerca di aprire Discord" is "try to", and "cherche ça sur Google" is for who knows what "ça" is
                elif hunts and (kind := self.nicely.search(said)) and kind[0] != got and (kind.start() <= m.start(slot) or kind.end() == m.end(slot)):
                    return None                 # "busca en YouTube por favor gatos" is asked again without the "por favor"
                elif hunts and f"{fill.get('site', 'google')} {got.split()[0]}" in reflex.HOMES:
                    return None                 # Google Maps is a place of its own, and no search for "maps una farmacia"
                elif english.startswith("search google") and self.remarks.match(got):
                    return None                 # "Google ist heute langsam", and "Google öffnen" is no search either
                elif notes and (self.join.match(got) or self.second(got) or any(self.many.match(x) or self.does.match(x) for x in map(plain, text[where[a]:].split(",")[1:])) or self.apart.search(", ".join(plain(x) for x in text[where[a]:].split(",")))):
                    return None                 # "en una hora y media llamar a Paco", "... für die Nudeln und 5 Minuten für die Soße", "... pour les pâtes, non, douze", "... se piove": a second one, another time or a condition
                if not got or self.more.search(got):
                    return None                 # he is not done
                fill[slot] = text[where[a]:where[b] if b < len(where) else None].rstrip(" .,!?;:\u2026\"\u00bb\u201c\u201d")      # as he wrote it: "C++" stays that
                if slot == "x":
                    fill[slot] = re.sub(r"^[\u00ab\u201c\u201e\u300c\u300e]+|[\u00bb\u201c\u201d\u300d\u300f-]+$", "", fill[slot])         # "Opslaan-knop" and what stands in the quotes of his script
                    if self.own and re.search(r"[,;:](?!\d)", fill[slot]):
                        return None             # "open YouTube, scroll down" in one breath is two things
                    fill[slot] = self.names.get(plain(fill[slot]), fill[slot])
            if None in fill.values():
                continue                        # no time of day, or nothing for a list: another way of saying it may fit
            return english.format(**fill)
        return None

    def second(self, said):
        """Is there another timer in what the first one is for, or another time? "Die Nudeln und 5 Minuten für die Soße", "les pâtes non attends douze"."""
        no = self.no.search(said)
        rests = [said[m.end():].strip() for m in self.join.finditer(said)]
        return bool(no and self.many.search(said, no.end()) or any(not x or self.does.match(x) for x in rests) or rests and self.many.search(rests[0]))

    def things(self, said, text, where):
        """"Milch und die Eier" as "Milch, Eier", written the way he wrote it."""
        out, at = [], 0
        for a, b in [*((m.start(), m.end()) for m in self.join.finditer(said)), (len(said), len(said))]:
            for piece in re.split(r"[,;]", text[where[at]:where[a] if a < len(said) else where[-1] + 1]) if at < a else ():
                bare, own = flat(piece)
                skip = self.some.match(bare)
                piece = piece[own[skip.end()]:] if skip and skip.end() < len(own) else piece
                out += [piece.strip(" .!?")] if bare else []
            at = b + 1
        return ", ".join(out) or None

    def recalls(self, text):
        """Does what he says next take back what stands in front of it, or belong before it? "Nein, doch nicht", "Moment!", "speicher vorher". So does anything that is no order and no question."""
        if plain(text) in self.polite or self.nothing.fullmatch(plain(text)):          # "Mach lauter. Danke."
            return False
        said = plain(text) + " "
        for front in (self.front, self.sounds, self.also) * 2:
            said = said[m.end():] if (m := front.match(said)) else said
        said = said.strip()
        return not (self.orders.match(said) or self.asking.match(said)) or bool(self.back_out.match(said) or self.sooner.match(said))

    def pieces(self, text):
        """One request after the other, each in English if it is a command here, and whether it is."""
        import reflex
        out, spoken, start, parts = [], unicodedata.normalize("NFC", text).strip(), 0, []
        if reflex.ambiguous(spoken):
            return [(text, False)]
        within = [m.span() for m in reflex.LITERAL.finditer(spoken)]

        def command(p):
            # Match with ordinary quotes, but keep the original spelling and punctuation of a message.
            if within:
                p = tidy(reflex.LITERAL.sub(lambda m: '"' + m[0][1:-1] + '"', p))
            return self.command(p)

        for m in HALTS.finditer(spoken):
            if not any(a < m.start() < b for a, b in within):
                parts.append(spoken[start:m.start()])
                start = m.end()
        for part in [*parts, spoken[start:]]:
            quoted = [m.span() for m in reflex.LITERAL.finditer(part)]          # before tidy turns a closing quote into an apostrophe
            clean = tidy(part)
            said, where = flat(clean)
            if not quoted:
                part = clean
            elif len(clean) != len(part):          # tidy drops Arabic and Hebrew vowels. Keep every boundary in the original text.
                source = [i for i, c in enumerate(part) if MARKED.get(ord(c), c) is not None]
                where = [source[i] for i in where]
            if not said or self.hail.fullmatch(said) or not self.front.sub("", said + " ").strip() or self.closes.fullmatch(" " + said) and said not in self.fixed:
                continue
            at = 0
            outside = lambda m: not any(a < where[m.start()] < b for a, b in quoted)

            def clause(i, j=None):
                # flat() starts at the first letter. Keep its opening quote too.
                first = next((a for a, b in quoted if a < where[i] < b), where[i])
                return part[first:where[j] if j is not None else None]

            for m in () if said in self.fixed or self.peel(said)[0] in self.fixed else filter(outside, self.then.finditer(said)):         # "मुझे और क्या भरना है" has an "and" in it, and is one question
                out.append(clause(at, m.start()))
                at = m.end()
            left = clause(at)
            # "YouTube öffnen und nach unten scrollen": where the verb comes last, both halves have to be commands.
            halves = next(((x, y) for m in self.join.finditer(said, at) if at < m.start() and m.end() < len(said) and outside(m)
                           for x, y in [(clause(at, m.start()), clause(m.end()))] if command(x) and command(y)), None) if len(left) <= 1000 and not command(left) else None
            out += halves or [left]
        done = [command(p) for p in out]
        if within:
            # The command itself must still stand without the quoted words, in either word order.
            # "„Spotify“ öffnen" names an app, "„Öffne Spotify“" and "Spotify „öffnen“" quote the order.
            for p, d in zip(out, done):
                if reflex.LITERAL.search(p) and (d or reflex.LITERAL.match(p)) and not self.command(tidy(reflex.LITERAL.sub(reflex.HELD, p))):
                    return [(text, False)]
        if self.of == "zh":
            # 点击«十四号» and 点击十四号 translate alike. The numbers on the screen need the distinction.
            for i, d in enumerate(done):
                if d and d.startswith(("click ", "right click ")):
                    done[i] = Clause(d)
                    done[i].original = out[i]
        return [(d or p.strip(" ,;"), bool(d)) for d, p in zip(done, out)]


def spread(pattern):
    """All the sentences a pattern stands for."""
    m = re.search(r"\[([^][()]*)\]|\(([^][()]*)\)", pattern)
    if not m:
        return [pattern]
    return [p for x in (m[1] if m[1] is not None else m[2]).split("|") + [""] * (m[1] is not None) for p in spread(pattern[:m.start()] + x + pattern[m.end():])]


class Clock:
    """The day and the time of day in one language: "morgen um halb acht" is "tomorrow at 7:30"."""

    def __init__(self, d, numbers):
        some = lambda phrases: [plain(p) for p in phrases]
        self.days = {p: english for english, phrases in d["days"].items() for p in some(phrases)}
        for day, names in zip("monday tuesday wednesday thursday friday saturday sunday".split(), d["week"]):
            for k, how in (("every", d["every"]), ("on", d["on"])):
                self.days.update({plain(p.replace("{d}", n)): f"{k} {day}" for p in how for n in names.split("|")})
        self.part = {p: k for k in ("am", "pm", "evening") for p in some(d[k])}
        self.numbers, word = numbers, dict(h=either(w for w, n in numbers.items() if n < 24), m=either(w for w, n in numbers.items() if n < 60))
        self.first = re.compile(rf"({either([*self.days, *self.part])})(?: |$)")
        self.loose = re.compile(rf"(?:^| )(?:\d\d?|{word['h']}) (?:\d\d?|{word['m']})$")
        self.at = re.compile(rf"(?:{'|'.join(re.escape(x) for x in sorted(some(d['at']), key=len, reverse=True))})(?: |(?<=')|$)")
        self.clocks = [(re.compile(self.rule(p, word) + r"(?: |$)"), plus)
                       for plus, p in sorted(((k, p) for k, ps in d["clock"].items() for p in ps), key=lambda x: -len(x[1]))]

        one = "|".join([either([*self.days, *self.part]), *(re.sub(r"\(\?P<\w>", "(?:", rule.pattern.removesuffix("(?: |$)")) for rule, _ in self.clocks), *(re.escape(x) for x in sorted(some(d["at"]), key=len, reverse=True))])
        several = rf"(?:{one})(?:(?: |(?<='))(?:{one}))"                  # as many of these as stand there: "mañana a las siete y media llamar a Ana"
        self.words = several + "{0,9}"              # "zero uno" is one time or two, so a long number said in digits doubled the work with every pair. Of more than ten, whole says that it is none
        self.whole = re.compile(rf"(?:{several}*)(?= |$)")
        # what still belongs to the time, though it stands among the words behind it: "de amanhã ...", "... 15 de marzo ...", "... demain", "... le 15"
        self.left = re.compile(rf"(?:{either([*self.days, *d.get('left', [])])})(?: |$)|(?:.*\d (?:\w+ )?)?(?:{either(d.get('months', []))})\b|.* (?:{either([*self.days, *self.part])}|\d\d?)$")

    @staticmethod
    def rule(p, word):
        """One way to say the time, compared like everything else: without accents, and letter by letter where no spaces stand."""
        bits = re.split(r"\{([hm])\}", " ".join(tidy(p).replace("-", " ").split()))
        return "".join(rf"(?P<{b}>\d\d?|{word[b]})" if i % 2 else literal(b, i == 0, i == len(bits) - 1) for i, b in enumerate(bits))

    def read(self, said, *, require_at=False):
        """In English, or nothing if there is anything else in it, or no time of day."""
        day = part = clock = None
        while said:
            if m := self.first.match(said):
                if m[1] in self.days and not day:
                    day = self.days[m[1]]
                elif m[1] in self.part and not part:
                    part = self.part[m[1]]
                else:
                    return None
            elif not clock and (m := next((x for rule, _ in self.clocks if (x := rule.match(said))), None)):
                clock = m, next(plus for rule, plus in self.clocks if rule is m.re)
            elif not (m := self.at.match(said)) or not m.end():
                return None
            elif not clock:
                require_at = False
            said = said[m.end():]
        if not clock:
            return None
        m, plus = clock
        if require_at and not part and m[0].strip() == m["h"]:
            return None                         # "recuérdame tres cosas" counts things. "a las tres" supplies the time
        num = lambda k: int(self.numbers.get(m[k], m[k])) if m.groupdict().get(k) else 0
        h, more = num("h"), num("m")
        at = 60 * h + (more if plus in ("0", "m") else -more if plus == "-m" else int(plus))
        if at < 0 or h > 23 or more > 59 or part and (not 0 < h < 13 or h == 12 or part == "evening" and h < 5):
            return None                         # "las doce de la noche" is midnight and "la una de la noche" is early: whoever thinks takes those
                                                # and "fünf vor null" is late on the day before. "-1:55" was read as 1:55
        at += 720 * (at < 60 and h == 1)        # "halb eins" is half past twelve
        clock = f"{at // 60}:{at % 60:02}" if at % 60 or at >= 780 or at < 60 else str(at // 60)
        if not part and plus == "0" and m.groupdict().get("m") and m["h"].startswith("0"):
            clock = f"{h:02}:{more:02}"        # 07:00 is the morning even when seven in the evening is near
        return f"{day + ' ' if day else ''}at {clock}{' am' if part == 'am' else ' pm' if part else ''}"


known = functools.lru_cache(None)(Words)


# ---- short commands --------------------------------------------------------
@functools.lru_cache(200)
def turned(of, text):
    return known(of).pieces(text)


def en(text):
    """The English command for these words, or the words as they are."""
    if code == "en":
        return text
    got = turned(code, text)
    if len(got) == 1 and isinstance(got[0][0], Clause):
        return got[0][0]                        # keep the spelling of a single translated clause
    return " and ".join(p for p, _ in got) if got and all(ok for _, ok in got) else text


def finished(text):
    """Is this all of a command, though its last word is one that others go on behind? "Mach den Tab zu", "halt das Video an". With a name or a time at its end more of it may come."""
    if code == "en" or not (got := turned(code, text)) or not all(ok for _, ok in got):
        return False
    w, last = known(code), next((x for x in reversed(ENDS.split(tidy(text).strip())) if flat(x)[0]), "")       # not the smiley behind it
    if not last:
        return False
    said, where = flat(last)
    said = flat(w.shorter(last[where[max((m.end() for m in w.then.finditer(said)), default=0)]:]))[0]
    ways = {x for y in (said, w.amid.sub("", said, 1)) for x in (y, w.peel(y)[0])}
    return not ways.isdisjoint(w.fixed) or any((m := rule.fullmatch(x)) and m.end(m.lastindex) < m.end() for x in ways for rule, _ in w.candidates(x))


def parts(text):
    """What was asked for, one thing after the other. In another language only if the first one is a command; what comes behind a search has to be one too."""
    import reflex
    if code != "en":
        got = turned(code, text)
        if got and got[0][1] and any(p == "hold on a second" or not ok and known(code).recalls(p) for p, ok in got[1:]):
            return [text]                       # "Schließ Word. Nein, doch nicht." and "Cierra Word y guarda antes": the brain hears all of it before anything is done
        if len(got) > 1 and any(not ok and known(code).no.match(plain(p)) for p, ok in got[1:]):
            return [text]                       # "Fecha essa aba. Não, espera.": nothing of it is done before all of it is understood
        if got and got[0][1] and (all(ok for _, ok in got) or not reflex.HUNT.match(got[0][0])):
            return [p for p, _ in got]
    return reflex.parts(reflex.gist(text)) or [text]


WENT_WRONG = re.compile(rf"\b(?:{either(p for d in ALL.values() for x in d.get('wrong', ()) for p in spread(x))})\b")


# ---- stop, yes and no ------------------------------------------------------
def outside_quotes(text):
    """Only an answer outside the quotes can be a refusal. An unfinished quote may run to the end."""
    import reflex
    rest = reflex.LITERAL.sub(" ", text)
    mark = QUOTATION.search(rest)
    return rest[:mark.start()] if mark else rest


STOPS = {plain(x) for d in ALL.values() for x in d["stop"]}
CALLS = {plain(x) for d in ALL.values() for x in d.get("calls", [])}


@functools.lru_cache(None)
def halts(of):
    """The stops of all languages that are one in this one: "seis" is six in Spanish, and stop in Finnish. Its own always count."""
    d = ALL.get(of)
    if not d:
        return STOPS
    known(of)
    usual = [*d["numbers"].get("words", ()), *d["numbers"].get("more", ()), *d.get("ordinary", ())]           # ordinary: words of it that are a stop somewhere else
    return STOPS - ({plain(p) for x in usual for p in spread(x)} - {plain(x) for x in d["stop"]})


def stops(text):
    """The stop of every language works in every language, with its name in front or behind as well."""
    if QUOTATION.search(text):
        return False
    cut = re.sub(rf"(?i){OUTER}(?:{NAME}){INNER}", " , ", text)           # as good as a mark: "Hey TerpPilot stopp", "Não TerpPilot, para"
    said = plain(cut)
    if said in halts(code) or code == "en" and cut == text:
        return said in halts(code)
    *front, last = [plain(p) for p in re.split(r"[,.;:!\u2026\u2014]+", tidy(cut)) if plain(p)] or [""]        # "Nein, stopp!". Without a mark "não para" is "don't stop"
    if code == "en":
        return last in STOPS and CALLS.issuperset(front)
    w, some = known(code), halts(code)
    if w.fixed.get(said) == "hold on a second":         # "warte halt kurz" is no "halt"
        return False
    once = lambda x: re.sub(r"^(\S.*?)(?: \1)+$", r"\1", x)             # "para para para"
    ends = lambda x: not some.isdisjoint(map(once, (w.peel(x)[0], w.peel(w.between.sub("", x))[0])))         # "hör bitte auf"
    if len(said) > 90:                          # long, so only the plain rule: "oh mein gott" eight times and then "stopp"
        said, last = w.sounds.sub("", said), w.sounds.sub("", last)
        return ends(said) or ends(last) and all(map(w.nay.fullmatch, front))
    said, last = w.lead.sub("", said), w.lead.sub("", last)         # "äh stopp", and "nein stopp", "mais arrête" where that cannot be "don't stop"
    kept = lambda x: ends(x) or bool(w.behind.search(x)) and ends(w.behind.sub("", x))        # "para tío"
    return kept(said) or kept(last) and all(w.before.fullmatch(x) or w.yes.fullmatch(x) for x in front)         # "ja, stopp" as well: English has "yeah, stop"


def reason(rest, front=""):
    """Do these words behind a stop say why, "stopp du löschst alles"? Not if the stop is an ordinary word as well: "para eso no hace falta", "halt ich für falsch"."""
    return code != "en" and bool(known(code).because.match(plain(rest))) and known(code).vague.isdisjoint(plain(front).split()[-1:])


def amiss(text, mark):
    """Is this what he says in front of a stop, "das ist falsch", "¿qué haces?"?"""
    if code == "en":
        return False
    w = known(code)
    return bool(w.amiss.match(w.lead.sub("", plain(text)))) or "?" in mark and bool(w.asking.match(re.sub(r"^¿", "", plain(text)))) and len(plain(text).split()) < 7


def spare(name):
    """A label without the words of [xx.presses] spares: "Unblock", "Sent items", "Payment methods" have a word in them that is held, and do nothing of the kind."""
    if name.isspace():
        return name
    return "" if WHOLE and plain(name) in WHOLE else SPARES.sub(lambda m: " " * len(m[0]), name) if SPARES else name


def spares():
    some = {" ".join(p.split()) for c in ALL for x in ALL[c].get("presses", {}).get("spares", ()) for p in spread(x) if p[:1] != "="} - {""}
    inside = {x for x in some if re.search(rf"[{PACKED}\u0600-\u06ff\u0590-\u05ff\uac00-\ud7a3]", x)}          # those may have something put in front of them, or stand without spaces
    any_of = lambda them: "|".join(re.escape(x) for x in sorted(them, key=len, reverse=True)) or "(?!)"
    return re.compile(rf"(?<![\w{MARKS}])(?:{any_of(some - inside)})(?![\w{MARKS}])|(?<!\u0623)(?:{any_of(inside)})", re.I) if some else None


SPARES, WHOLE = spares(), {plain(p[1:]) for c in ALL for x in ALL[c].get("presses", {}).get("spares", ()) for p in spread(x) if p[:1] == "="} - {""}         # "=find and replace" only as all that stands there: "find and replace all" does it


def fine(text):
    """Does this end a scrolling, and is content otherwise? "Tá bom", "c'est bon" and "voilà" are said all the time while something is done for him. "Das reicht" is not."""
    return code != "en" and en(text) == "that's enough" and not amiss(text, "")


def verdict(text):
    """True and False for a yes and a no of the language in force, None for everything else."""
    if QUOTATION.search(text):
        return False if verdict(outside_quotes(text)) is False else None
    whole = plain(text) if code != "en" else ""
    if not whole or len(whole.split()) > (40 if known(code).packed else 20):
        return None
    w = known(code)
    if len(whole.split()) > (16 if w.packed else 8):                  # "Nein, bitte lösch die nicht, ich brauche die Dateien": only a no with a mark behind it, and only without any word of a yes
        first = plain(re.split(r"[,.;:!\u2026\u2014]", tidy(text), maxsplit=1)[0]) + " "
        return False if w.nope.fullmatch(first) and not w.yea.search(whole) else None
    text = spared(text)
    said = plain(text)
    if w.no.search(said) or w.no.search(plain(re.sub(r"([^\W\d_])\1{2,}", r"\1", tidy(text).casefold()))):          # "Neeein", "nãããão"
        return False
    if re.search(r"(?:\.\.|\u2026)\W*$", text):
        return None                             # "Da ...": he is still talking
    if w.halfway.search(said) or w.unsure.search(whole):          # "ja, kannst du kurz" goes on, and "mach's gut" is a goodbye
        return None
    return True if w.yes.fullmatch(said) and not w.join.fullmatch(said.split()[-1]) and not QUESTION.search(tidy(text)) else None      # "¿Sí?" is a question, and "sí, y" is not over


def harmless():
    """Words that are a no in English and something else in the language in force: "sim, manda no grupo"."""
    return set(ALL[code].get("harmless", ())) if code != "en" else set()


def asks(text):
    """Does it end with our own question before something risky?"""
    return code != "en" and any(p.rstrip().endswith("?") and plain(p) in known(code).go for p in ENDS.split(tidy(text)))


# The button that only leads back, as it is called in these languages. A yes to "¿Pulso Cancelar?" is none to "Comprar"
BACK = set("cancel cancelar cancela cancelo cancele anular volver atras abbrechen abbreche abbruch zuruck behalten behalte annuler annule retour garder garde conserver annulla annullare annullo indietro mantieni mantenere conserva voltar volto manter mantenho".split())
DROPS = re.compile(r"\b(?:delete|remove|erase|discard|cancel|borr|elimin|cancel|anul|losch|abbrech|storn|entfern|supprim|annul|effac|apag|exclu|remov)")
PUSHES = re.compile(r"\b(?:puls|presion|apret|toc|drück|druck|klick|appuy|cliqu|prem|clicc|clic|apert)")


@functools.lru_cache(None)
def leading(of):
    """The same two for a language with a file of its own: `backs` and `pushes` in [xx.presses]."""
    return [re.compile(rf"{OUTER}(?:{either(p for x in ALL[of].get('presses', {}).get(k, ()) for p in spread(tidy(x)))}){INNER}") for k in ("backs", "pushes")]


def backs_out(said, what):
    """Is this about the button that leads back, while another one waits? "Cancel the order" is also how a voice says "delete the order", so for that it has to be about pressing."""
    if code in FILES:
        back, push = leading(code)
        there = set(back.findall(plain(what)))
        return any(set(back.findall(p)) - there and (push.search(p) or len(p.split()) < 4 and not DROPS.search(plain(what))) for p in map(plain, ENDS.split(said)))
    its = set(plain(what).split())
    return any(BACK & set(p.split()) - its and (PUSHES.search(p) or len(p.split()) < 4 and not DROPS.search(plain(what))) for p in map(plain, ENDS.split(said)))


def puts(said, label, need, own="", question=""):
    """Was this our own question, word for word, about the button with this label, or with most of the words that it has to be about?
    question: all of it as it is asked in his language. own: the words of this program in it, if they are translated: nearly all of those have to be there, with every
    name (of five or more all but one), because another routine is another question, and at least half of the rest."""
    if not asks(said):
        return False
    label, need, named = set(plain(" ".join(label)).split()), set(plain(" ".join(need)).split()), set(plain(said).split())
    if not own and (label and label <= named or 2 * len(need & named) >= len(need) > 0):
        return True
    every = {w for p in ENDS.split(question) if plain(p) not in known(code).go for w in plain(p).split()}
    own = set(plain(own).split()) or every
    names = need & own
    return bool(own) and 4 * len(own & named) >= 3 * len(own) and 2 * len(every & named) >= len(every) and len(names - named) <= max(0, len(names) - 1) // 4


def through(text):
    """Has he done his part, while a request waits for him? "Weiter" and "c'est bon" are that only then."""
    said = plain(text) if code != "en" else ""
    return bool(said) and not {said, known(code).bare(said)}.isdisjoint(known(code).through)


def put(said, question, about):
    """The same for a question about a whole list: was it said as it was meant to be, and with the buttons and items in it that it is about?"""
    want, named = set(plain(question).split()), set(plain(said).split())
    return asks(said) and all(5 * len(x & named) >= 4 * len(x) for x in (want, want & set(plain(about).split())))


def only_answer(text):
    return code != "en" and (bool(known(code).answer.fullmatch(plain(text))) or verdict(text) is True)


def spared(text):
    """Without what has a no in it and is none, at the end: "ja, warum nicht", "sí, ¿por qué no?". What is left says whether that is a yes."""
    if code == "en":
        return text
    whole = tidy(text)
    said, where = flat(whole)
    m = known(code).agrees.search(said)
    at = where[m.start() + said[m.start()].isspace()] if m else 0
    if not m or re.search(r"[.?!]", whole[at:].rstrip(" .?!")):
        return text
    if m[0].strip() in known(code).why_not:
        return whole[:at].rstrip().removesuffix("¿")          # "Sí, ¿por qué no?" agrees, "¿Sí, por qué no?" asks
    return whole[:at] + ("?" if QUESTION.search(whole[at:]) else "")          # "Sim, não tem problema?" is asking, "Sim, por que não?" agrees


def instead(part, begins=False):
    """What he says behind a no, up to the next mark: does it name something else, or ask for it? "das andere", "ich meinte die andere", "an Anna", "öffne nur den Ordner". begins: its first word has a capital anyway."""
    if code == "en":
        return False
    w, said = known(code), plain(part)
    for front in (w.front, w.nope, w.sounds) * 2:
        said = said[m.end():].strip() if (m := front.match(said)) else said
    if not said or w.sounds.fullmatch(said + " ") or only_answer(part):
        return False
    m = w.instead.match(said)                   # "lieber die blaue", but not "lieber nicht"
    if w.no.search(said[m.end():] if m else said):
        return False
    here = tidy(part).split()[-len(said.split()):]
    name = len(here) < 4 and any(x[:1].isupper() for x in (here[1:] if begins else here[:2]))         # "ad Anna", "Freitag"
    return bool(m or not w.tells.match(said) and (w.orders.match(said) or w.the.match(said) or name))


# ---- how a sentence is meant -----------------------------------------------
def has(kind, text):
    """asks, points, more, orders, tells, no, nothing: what these words of the file say about a sentence."""
    if code == "en":
        return False
    w, said = known(code), plain(text)
    rule = getattr(w, kind)
    return bool(rule.fullmatch(said) if kind == "nothing" else rule.match(w.bare(said)) if kind in ("orders", "tells") else rule.search(said))


def has_order(text):
    return code != "en" and (en(text) != text or any(has("orders", p) for p in ENDS.split(tidy(text))))


def edits(text):
    """Do these words begin like an order about marked text? A language without such a list has none."""
    if code == "en" or not ALL[code].get("edits"):
        return False
    w = known(code)
    said = w.bare(plain(text))
    return bool(re.match(rf"(?:{either(x for p in ALL[code]['edits'] for x in spread(tidy(p)))})(?: |$)", said[m.end():] if (m := w.opens.match(said)) else said))


def wrong(text):
    """Does a page say in one of the languages that something went wrong?"""
    return bool(WENT_WRONG.search(plain(text)))


ZH_QUOTES = dict(('""', "''", "“”", "‘’", "「」", "『』", "＂＂", "《》", "«»"))
ZH_SINGLE = re.compile(r"['‘’]")
ZH_NO_BREAK = ("不", "不要", "不想", "不用", "不能", "不许", "不許", "不必", "勿", "禁止", "无需", "無需", "自动", "自動")


def mandarin_breaks(text, w):
    closing = []
    title_end = key_start = key_end = None
    endings = "。.!！?？…"
    # Ctrl+. is a shortcut. In Ctrl+S. the period ends a sentence.
    modifier = r"(?:ctrl|control|alt|altgr|shift|win|windows|cmd|command|opt|option|fn|meta)[ \t]*[+＋-]"
    symbol = r"[⌘⌃⌥⇧](?:[ \t]*[+＋-])?"
    prefix = rf"(?:{modifier}|{symbol})[ \t]*"
    punctuation_key = re.compile(rf"(?:{prefix})*[{endings}]\Z", re.I)
    # A period on its own ends a sentence. Only a chord can name that
    # key without quotes. Named keys also occur by themselves ("按 Enter").
    named = r"enter|return|回车|回車|tab|space|空格|esc|escape|backspace|delete|f[1-9]\d?|[a-z0-9]"
    chord = rf"(?:{prefix})+(?:[{endings}]|{named})"
    key_suffix = r"(?:[ \t]*[键鍵])?\Z"
    shortcut = re.compile(chord + key_suffix, re.I)
    unquoted = re.compile(rf"(?:{chord}|{named}){key_suffix}", re.I)

    def key_label(start, end, *, following=None):
        # The instruction or field names a key. The label itself can just as
        # well be a book title (书名：《Enter》), or a user-defined shortcut.
        paused = following is not None and following.start(1) > following.start()
        before = text[max(0, start - 32):start].rstrip(" \t")
        lead = before.rstrip(" \t:：,，、;；—-")
        if lead.endswith(("按", "按下", "按住", "按一下", "敲", "敲击", "敲擊")):
            return True
        field = lead.replace("鍵", "键").removesuffix("如下")
        describes = field.endswith(("说明", "說明", "提示", "操作"))
        for suffix in ("说明", "說明", "提示", "操作", "设置", "設定"):
            if field.endswith(suffix):
                field = field[:-len(suffix)].rstrip()
                break
        for name in ("按键", "快捷键", "热键", "熱键", "键盘", "键盤", "键位", "组合键", "組合键", "功能键"):
            if field.endswith(name):
                # A colon introduces a field even mid-row. Without one the
                # heading must start a clause: 组合键 versus 用组合键.
                prior = field[:-len(name)].rstrip(" \t")
                heading = before.endswith((":", "：")) or not prior or prior[-1] in "\n。.!！?？…:：,，、;；"
                return not paused or describes or not heading
        # In running Mandarin prose a complete chord can itself take the
        # verb (用 Shift+Enter 换行). A letter, number or book title cannot.
        if before and "\u3400" <= before[-1] <= "\u9fff" and end - start <= 64 and text[start] != "《":
            label = text[start:end]
            if text[start] in ZH_QUOTES:
                label = label[1:-1].strip()
                if label and label[-1] in endings:
                    return False    # a quoted sentence still ends here without an explicit key label
            # A chord alone is weaker evidence than a press instruction.
            # After a pause, a run of commands belongs to the next phrase.
            return bool(shortcut.fullmatch(label)) and not (paused and repeated(following))
        return False

    def letter(i):
        return 0 <= i < len(text) and text[i].isascii() and text[i].isalpha()

    def possessive(m):
        # For Kids' Day inside a quotation there must still be a closer after Day.
        # In 'Windows' or Linux the next quote (if any) can start a separate label.
        i = m.end()
        if text[m.start() - 1] not in "sS":
            return False
        while i < len(text) and text[i] in " \t":
            i += 1
        later = letter(i) and ZH_SINGLE.search(text, i)
        return later and later[0] == m[0] and text[later.start() - 1] not in " \t\n,，、:："

    def refused(i):
        # 别 by itself or after a request is "don't". In 性别 and 区别 it is part of the word.
        while i and text[i - 1] in " \t":
            i -= 1
        if text.endswith(("别", "別"), 0, i):
            # Prefer the literal reading of a possible refusal after an adverb
            # ("最好别", "暂时别"). Field names often end in the same character.
            return i == 1 or text[i - 2] not in "性区區级級类類差国國组組派识識辨判分个個告鉴鑑"
        return text.endswith(ZH_NO_BREAK, 0, i)

    annotations = None

    def option_ends(i):
        """An annotated choice ends after the brackets. A sentence can continue there."""
        nonlocal annotations
        brackets = {"(": ")", "（": "）", "[": "]", "【": "】", "［": "］", "〔": "〕"}
        while True:
            while i < len(text) and text[i] in " \t":
                i += 1
            if i == len(text) or text[i] not in brackets:
                return i == len(text) or not (text[i].isalnum() or text[i] == "_")
            if annotations is None:
                # Index nested annotations once, even with many unmatched openers.
                annotations, stack = {}, []
                for j, ch in enumerate(text):
                    if ch in brackets:
                        stack.append((j, brackets[ch]))
                    elif stack and ch == stack[-1][1]:
                        start, _ = stack.pop()
                        annotations[start] = j + 1
                    elif ch == "\n":
                        stack.clear()
            if i not in annotations:
                return True       # incomplete annotation: keep the literal choice
            i = annotations[i]

    def repeated(m, *, title=False):
        # Require a complete second command, not the start of 换行符.
        if not w.break_word.fullmatch(m[1]):
            return True
        if not title and text[m.end(1):m.end()].strip(" \t,，、"):
            return False   # Only a standalone 《title》 permits a run across a sentence ending.
        more = w.break_run.match(text, m.end())
        return bool(more and more[1] and not literal(more))

    def attached_verb(m):
        # A separating comma ends the label's reach, even for a keyboard instruction.
        i = m.start()
        if m[0][0] in ",，、" or not i:
            return False
        if text[i - 1] not in ZH_QUOTES.values():
            # In 按“Enter”键 the word for "key" is outside the quotation.
            if key_end is not None and 0 < i - key_end <= 8 and text[key_end:i].strip(" \t") in ("键", "鍵"):
                return key_label(key_start - 1, key_end, following=m)
            key = unquoted.search(text, max(0, i - 64), i)
            return bool(key and key_label(key.start(), i, following=m))
        if i == key_end and m.start(1) > i and not key_label(key_start - 1, key_end, following=m):
            return False
        while i and text[i - 1] in ZH_QUOTES.values():
            i -= 1
            while i and text[i - 1] in " \t":
                i -= 1
        if i and text[i - 1] in endings:
            return m.start() == key_end and bool(punctuation_key.fullmatch(text[key_start:key_end - 1].strip()))
        if m.start() == key_end:
            return True
        return not repeated(m, title=m.start() == title_end)

    def literal(m):
        i = m.start()
        if refused(i) or (m[0][0] not in ",，、" and (w.before_line.search(text, 0, i) or w.after_line.match(text, m.end(1)))):
            return True
        if not w.break_word.fullmatch(m[1]):
            return False
        # Both a contrast (换行，不换行) and an enumeration (：换行、缩进、…) name the command.
        if m.end(1) < m.end() and text[m.end(1)] in ",，、":
            other = w.break_option.match(text, m.end())
            if other and other[1] == m[1]:
                # In an explicit list the two options may share a predicate
                # (选项：换行，不换行都可以). Otherwise a sentence can follow.
                return bool(w.option_list.search(text, max(0, i - 32), i) or option_ends(other.end()))
            if i and text[i - 1] in ":：" and text[m.end(1)] == "、" and w.list_item.match(text, m.end()):
                return not w.break_word.match(text, m.end())       # repeated break commands still count
        return False

    def replace(m):
        nonlocal title_end, key_start, key_end
        if not m[1]:
            closes = closing and m[0] == closing[-1][0]
            if m[0] in "'’" and letter(m.start() - 1):
                if not closes or letter(m.end()) or possessive(m):
                    return m[0]
            if closes:
                _, start = closing.pop()
                if not closing and key_label(start, m.end()):
                    key_start, key_end = start + 1, m.end()
                elif not closing and m[0] == "》" and text[start + 1:m.start()].strip():
                    while start and text[start - 1] in " \t":
                        start -= 1
                    if not start or text[start - 1] in "\n。.!！?？…:：,，、;；":
                        title_end = m.end()
            elif m[0] in ZH_QUOTES:
                closing.append((ZH_QUOTES[m[0]], m.start()))
            return m[0]
        if closing or literal(m):
            return m[0]
        if attached_verb(m):
            # The first verb describes the key. Only further commands break the line.
            first, *rest = w.break_word.findall(m[1])
            if not rest:
                return m[0]
            return text[m.start():m.start(1)] + first + "".join(w.marks[word] for word in rest)
        return "".join(w.marks[word] for word in w.break_word.findall(m[1]))

    return w.break_run.sub(replace, text)


def breaks(text):
    """"Neue Zeile" while he dictates. "Eine neue Zeile" belongs in the text, as does the
    full stop of the sentence before a break."""
    if code == "en":
        return text
    w = known(code)
    if code == "zh":
        return mandarin_breaks(text, w)
    def replace(m):
        if not m[1] and (w.before_line.search(m.string, 0, m.start()) or w.after_line.match(m.string, m.end(2))):
            return m[0]
        return mark
    for rule, mark in w.breaks:
        text = rule.sub(replace, text)
    return text


def brings(name, text):
    """How many letters of these words call for the full instructions of this ability, by the list of the language."""
    rule = known(code).brings.get(name) if code != "en" else None
    m = rule and rule.search(plain(text))
    return len(m[0]) if m else 0

THAT = re.compile(r"(?is)(?:^|\s)(?:(?:dass|daß|que|che)\s+|qu['’])(.+)$")
BESIDE = re.compile(r"(?i)(?:dir|mir|mal|bitte|doch|das|es|te|esto|eso|lo|bien|por favor|moi|ça|cela|le|s'il te plaît|ti|questo|isto|isso|aí|per favore|en (?:tête|mémoire|mente|cuenta|conta)|a mente|im (?:kopf|hinterkopf))\b(?=[\s,:.!]|$)[\s,:.!]*")
LEAD = re.compile(r"(?i)(?:^|[,.;:!?–-]|\b(?:und|dann|also|auch|bitte|doch|mal|jetzt|dir|du|das|kannst|könntest|et|puis|alors|aussi|s'il (?:te|vous) plaît|(?:peux|pourrais|veux)(?:[- ]tu)?|(?:pouvez|pourriez|voulez)(?:[- ]vous)?|y|luego|también|por favor|puedes?|podrías?|quieres|e|ed|poi|anche|per favore|puoi|può|potresti|potrebbe|vuoi|depois|também|podes?|podias|poderias?|queres|terp ?pilot))\s*$")
MINE = re.compile(r"(?i)\b(?:(?:muss|soll|sollte|will|möchte|kann|darf) (?:ich|man)|(?:ich|man) (?:muss|soll|sollte|will|möchte|kann|darf)|(?:wir|sie) (?:müssen|sollen|wollen|können)|(?:je|on|il|elle|nous|ils|elles) (?:ne )?(?:doi[st]|doivent|devons|veux|veut|peux|peut|vais|va|faut)|(?:tengo|tiene|tenemos|tienen|hay|tenho|tem|temos|têm) (?:que|de)|deb[oe]|debemos|quiero|quiere|puedo|voy a|dev[oe]|devemos|dobbiamo|bisogna|voglio|vuole|posso|preciso|precisa|quero|vou)\b")
NEVER = re.compile(r"(?i)\bverg[ei]ss\w*(?: [\w'’]+){0,4} nicht\b(?! mehr)|\boubli\w+(?: [\w'’]+){0,2} (?:pas|jamais)\b|\b(?:pas|jamais) oubli\w+|\bno (?:te |se |me )?olvid\w+|\b(?:não|nunca) (?:te |se )?esque\w+|\bnon (?:ti )?(?:scord|dimentic)\w+")
JOINS = re.compile(r"(?i)[\s,]++(?:und|also|y|et|e|ed)$")


@functools.lru_cache(None)
def linked(of, kind):
    """THAT, BESIDE, LEAD and MINE with the words of this language, from [xx.wants]."""
    base, more = dict(that=THAT, beside=BESIDE, lead=LEAD, mine=MINE)[kind], ALL.get(of, {}).get("wants", {}).get(kind)
    if not more:
        return base
    own = "|".join(re.escape(x) for x in sorted(more, key=len, reverse=True))
    if kind in ("lead", "mine"):
        return re.compile(rf"(?i)(?:^|[,.;:!?\u2013-]|{OUTER}(?:{own}))\s*$" if kind == "lead" else rf"(?i){OUTER}(?:{own}){INNER}")
    return re.compile(rf"(?is)(?:^|\s)(?:{own})\s+(.+)$" if kind == "that" else rf"(?i)(?:{own}){INNER}[\s,:.!]*")


@functools.lru_cache(None)
def wanting(of, kind):
    """One list of [xx.wants] as a rule."""
    bits = {"...": ".*", "*": r"\w*", "{n}": rf"(?:\d+|{either(w for w, n in known(of).numbers.items() if n != 1)})"}         # without "un" and "eine": those are articles as well
    ways = (p for x in ALL[of].get("wants", {}).get(kind, ()) for p in spread(tidy(x)))
    ways = [[b for b in re.split(r"(\.\.\.|\*|\{n\})", p) if b] for p in ways]
    ways = ["".join(bits.get(b) or literal(b, i == 0, i == len(p) - 1, "{n}" in p) for i, b in enumerate(p)) for p in ways]
    return re.compile(rf"\b(?:{'|'.join(ways) or '(?!)'})\b")


def wants(kind, text):
    """Did he ask for a routine, a watcher or a schedule in the language in force? ASKED in habits.py is the English of it."""
    return code != "en" and bool(wanting(code, kind).search(wanting(code, "not").sub(" ", plain(text))))


def rid(text):
    """Does he want a note gone, in the language in force? "Vergiss nicht" is the opposite."""
    return code != "en" and wants("drop", wanting(code, "never").sub(" ", plain(NEVER.sub(" ", text)))) and not kept(text)


# Before the word for it or right behind it, or at the end: "Slet ikke noten", "Verwijder de notitie niet". Further away it belongs to what the note says
NOTS = dict(de="nicht nie niemals", es="no nunca", fr="pas jamais", pt="não nunca", it="non mai", nl="niet nooit", da="ikke aldrig", sv="inte aldrig", no="ikke ikkje aldri", fi="älä älkää et ei", pl="nie", cs="nesmíš nesmíte není ne", sk="nesmieš nesmiete nie", hr="ne nemoj nemojte", bg="не недей недейте",
            ru="не нельзя", uk="не можна", ro="nu", hu="ne nem tilos", el="μη μην δεν", ca="no mai", id="jangan nggak tidak gak dilarang", vi="đừng chớ không cấm", he="אל לא אין אסור", ar="لا ما ممنوع", hi="मत न ना नहीं", th="อย่า ห้าม ไม่", zh="勿 不要 不必 别 別 禁止 无需 無需", ko="금지 마 말고", ja="禁止")
def kept(text):
    """Is every word for "delete" in it one that he says no to?"""
    nots = rf"(?:{'|'.join(re.escape(plain(w)) for w in NOTS.get(code, '').split()) or '(?!)'})"
    said = [(x, m) for x in map(plain, re.split(r"[.,;:!?\u3001\u3002\uff0c\uff01\uff1f\u060c\u0964]+", text)) for m in wanting(code, "drop").finditer(x)]
    return bool(said) and all(re.search(rf"\b{nots}(?: \S+){{0,2}} $", x[:m.start()]) or re.match(rf" {nots}(?= |$)", x[m.end():]) or re.search(rf" {nots}$", x[m.end():]) for x, m in said)


def told(text):
    """What he wants kept, out of one sentence of his in the language in force, without the words that ask for it: "Bevor ich es vergesse, merk dir, dass ..." and "Mein Code ist 4711, merk dir das".
    "Je dois garder les reçus" and "Sam garde les reçus" tell something with the same verb. Where that is not certain nothing comes back, and he is asked."""
    if code == "en" or not wanting(code, "keep").search(plain(text)):
        return ""                               # looked for once in all of it, before every beginning of it is tried
    said, at, THAT, BESIDE, LEAD, MINE = text.split(), 0, *(linked(code, x) for x in ("that", "beside", "lead", "mine"))
    while end := next((n for n in range(at + 1, len(said) + 1) if wants("keep", " ".join(said[at:n]))), 0):
        start = next(n for n in reversed(range(at, end)) if wants("keep", " ".join(said[n:end])))
        before, rest = " ".join(said[:start]), " ".join(said[end:])
        that, ended = THAT.match(rest.lstrip(" ,:")), said[end - 1][-1] in ",.:;!"
        beside = not ended and BESIDE.match(rest)
        if that or (ended or not rest or beside or LEAD.search(before)) and (LEAD.search(before) or beside) and not MINE.search(re.split(r"[,.;:!?]", before)[-1]):
            break
        at = end
    else:
        return ""
    if m := THAT.search(rest := rest.strip(" ,.:!")):
        return m[1].strip(" ,.:!")
    while m := BESIDE.match(rest):
        rest = rest[m.end():]
    return rest or JOINS.sub("", before.strip(" ,.:!"))


def that(text):
    """Is there a "that" in it, in the language in force?"""
    return bool(linked(code, "that").search(text))


def only_told(text):
    """"Sag mir die Uhrzeit": the only word for a watcher in it is one that every question can have. "Sag mir, wenn ..." says what is to happen."""
    if code == "en":
        return False
    left = wanting(code, "told").sub(" ", plain(text))
    return left != plain(text) and not wants("watch", left) and not wanting(code, "event").search(left)


@functools.lru_cache(None)
def listed(of, table):
    return {plain(p): name for name, ways in ALL[of].get(table, {}).items() for x in ways for p in spread(tidy(x))}


def named(table, text):
    """Which list of this table has these words, all of them: "noch ein Tipp" is "hint" in [de.quiz]."""
    if code == "en":
        return None
    said = plain(text)
    return listed(code, table).get(said) or listed(code, table).get(known(code).bare(said))


# ---- what it says ----------------------------------------------------------
def say(text):
    """One of the program's own lines, in his language. Anything else is the brain's, and that answers in his language by itself."""
    if code != "en" and text.startswith("Okay, "):       # "Okay, 1 hour 30 minutes." has no line of its own, "Okay, 90 minutes." has one
        text = re.sub(r"^(Okay, (?:in )?)(\d+) hours? (\d+) minutes?\b", lambda m: f"{m[1]}{60 * int(m[2]) + int(m[3])} minutes", text)
        text = re.sub(r"^(Okay, (?:in )?)(\d+) (hour|minute)s? (\d+) seconds?\b", lambda m: f"{m[1]}{(3600 if m[3] == 'hour' else 60) * int(m[2]) + int(m[4])} seconds", text)
    for rule, line in known(code).says if code != "en" else ():
        m = rule.fullmatch(text)
        if m:
            return line.format(*m.groups())
    return text


def card(text, kind="cards"):
    """What it asks a yes for, in his language, if these are words of this program. A name in it stays as it is, and so does what stands on a page."""
    for rule, line in getattr(known(code), kind) if code != "en" else ():
        if m := rule.fullmatch(text):
            return line.format(*(next((x.format(*n.groups()) for gap, x in known(code).gaps if (n := gap.fullmatch(got))), got) for got in m.groups()))
    return text


def about(text):
    """What stands below that question, sentence by sentence. Only what this program wrote itself: a note, a file or a request of his is saved as he said it, so it is shown that way too."""
    said = card(text, "about")
    return said if said != text or code == "en" else ". ".join(card(x, "about") for x in text.split(". "))


@functools.lru_cache(None)
def lines(of):
    """What the bar says in the first minutes: whole lines first, then those with something to fill in, the longest first."""
    both = sorted(ALL.get(of, {}).get("bar", {}).items(), key=lambda x: ("{}" in x[0], -len(x[0].replace("{}", ""))))
    return [(re.compile(re.escape(k).replace(r"\{\}", "(.+?)"), re.S), v) for k, v in both]


def bar(text, of=None):
    """One of those lines in his language, or in another one. The bar does the same with what it writes itself (capsule.html). Apart from say(), because "Sign in to {}" would fit a question that waits for a yes."""
    for rule, line in lines(of or code):
        if m := rule.fullmatch(text):
            return line.format(*(bar(x, of) for x in m.groups()))
    return text


def note():
    """What the brain is told with a request. Nothing for English, so nothing gets longer there."""
    return "" if code == "en" else f"\n(The user speaks {ALL[code]['english']}. Write everything meant for them in {ALL[code]['english']}. Names on the screen stay as they are.)"


def voice():
    """What the live voice is told."""
    return f"The user speaks {'English' if code == 'en' else ALL[code]['english']} with you, so speak that too, whatever language you are given something in." + (
        "" if code == "en" else f" A question before something risky you ask word for word, up to its last words \"{next(iter(ALL[code]['go']))}\".")


# ---- what waits for a yes --------------------------------------------------
class Risky:
    """A rule about the words on a button, with those of the other languages. They always hold: it only ever asks more."""

    def __init__(self, english, *kinds):
        self.english = english
        lists = {k: [x for d in ALL.values() for x in d.get(k, [])] for k in kinds}
        rules = [rf"\b(?:{either(lists['risky'])})\b"] if "risky" in kinds else []
        rules += [rf"\b(?:{either(lists['link'])})\b"] if "link" in kinds else []
        rules += [rf"\b(?:{either(p for x in lists['wrong'] for p in spread(x))})\b"] if "wrong" in kinds else []
        rules += [rf"(?:{either(x for x in lists['first'] if x[0] != '=')})\b|(?:{either(x for x in lists['first'] if x[0] == '=')})$"] if "first" in kinds else []
        self.start = Late("|".join(rules))
        self.anywhere = Late(("^(?:%s)" if kinds == ("first",) else "%s") % "|".join(rules))

    def search(self, name):
        name = spare(name)
        return self.english.search(name) or self.anywhere.search(plain(name))

    def match(self, name):
        name = spare(name)
        return self.english.match(name) or self.start.match(plain(name))


# ---- Windows ---------------------------------------------------------------
def spoken(token):
    """The language of an installed voice, by the number Windows gives it: "C0A;40A" is Spanish."""
    return {int(x, 16) & 0x3FF for x in re.findall(r"[0-9A-Fa-f]+", token or "")}


def voiced():
    """Which of the languages have a voice on this PC."""
    import winreg
    have = set()
    for place in ("Speech_OneCore", "Speech"):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\{place}\Voices\Tokens") as all_:
                for i in range(winreg.QueryInfoKey(all_)[0]):
                    with winreg.OpenKey(all_, winreg.EnumKey(all_, i) + r"\Attributes") as one:
                        have |= spoken(winreg.QueryValueEx(one, "Language")[0])
        except OSError:
            pass
    return {c for c, d in ALL.items() if d["windows"] in have} | {"en"}


def choices():
    """For the settings page: the letters of a language, its name, and whether Windows has a voice for it."""
    have = voiced()
    return [["en", "English", True], *([c, d["name"], c in have] for c, d in ALL.items())]
