"""Which name in the code is meant by what somebody said aloud.

"Parse h t t p config two" is parseHTTPConfig2, "right cash" is write_cache and "d b con" is dbConn. Both sides are cut into words, words that sound
alike or are short for each other become the same word, and what is left is compared by letters and by sound. The spelling itself decides between equals.
"""
import collections
import difflib
import functools
import re

# In each line, words that are the same thing here: they sound alike, one is short for the other, or the listener often takes one for the other. The first one stands for all.
ALIKE = """
1 one won|2 two to too|3 three|4 four for fore|5 five|6 six|7 seven|8 eight ate|9 nine|0 zero|10 ten|11 eleven|12 twelve|13 thirteen|14 fourteen|15 fifteen|16 sixteen|17 seventeen|18 eighteen|19 nineteen
20 twenty|30 thirty|40 forty|50 fifty|60 sixty|70 seventy|80 eighty|90 ninety
write right rite wright|read reed red|sell cell|site sight cite|queue cue q kew|cache cash cached|byte bite|sync sink synch synchronize synchronise|route root rout|parse pars purse parts|char character car|bool boolean bull boole
enum enumeration|regex regexp|json jason jayson|yaml yml yamel yammel|sql sequel|args arguments argument arg arcs arks|kwargs quarks|wait weight|there their|son sun|mail male|new knew|no know|by buy bye|whole hole|piece peace|plane plain
principal principle|check cheque|base bass|pair pear|hour our|week weak|allowed aloud|past passed|tail tale|role roll|board bored|scene seen|tuple tupple toople|null nul knoll|hash hashed|node nod knowed|heap heep|thread thred|flour flower
sort sought|cursor curser|session cession|stationary stationery|steal steel|break brake|wear ware where|wrap rap|ring wring|made maid|main mane|poll pole pull|post posed|step steppe|time thyme|tick tic|type typed|use yews|would wood|die dye
config configuration cfg conf configure|auth authentication authorization authorisation authenticate authorize oath|database db|init initialize initialise initialization initialisation initial|util utility utils utilities
button btn|index idx indices indexes indx|repository repo|environment env|message msg|error err|exception exc|request req|response res resp|parameter param|property prop|attribute attr|number num|count cnt|length len
string str|integer int|document doc|directory dir|temp tmp temporary|value val|variable var|object obj|function func fn|callback cb|context ctx|connection conn con|server srv|service svc|manager mgr|image img|picture pic
source src|destination dest dst|previous prev|current cur curr|position pos|description desc|information info|admin administrator|application app|average avg|minimum min|maximum max|calculate calc|command cmd|control ctrl
delete del|difference diff|element elem el|event evt|execute exec|expression expr|extension ext|format fmt|generate gen|hardware hw|implementation impl|language lang|library lib|package pkg|password pwd passwd|permission perm
pointer ptr|process proc|reference ref|register reg|sequence seq|specification spec|statistics stats stat|table tbl|transaction tx txn trans|address addr|administrative adm|allocate alloc|array arr
background bg|foreground fg|binary bin|buffer buf|channel chan|column col|coordinate coord|date dt|declaration decl|default def|dependency dep|development dev|device devc|distribution dist|estimate est|frequency freq
identifier ident|id eyed|keyboard kbd|label lbl|location loc|management mgmt|memory mem|metadata meta|modification mod|navigation nav|notification notif|operation op|operator oper|organization org organisation|original orig
production prod|quantity qty|query qry|random rand|receive recv|record rec|result rslt|revision rev|screenshot shot|second sec|select sel|separator sep|signature sig|statement stmt|structure struct|subscription sub|timestamp ts
token tok|translate i18n|user usr|version ver v|vector vec|window win|account acct|authorized authed|autocomplete typeahead|colour color|centre center|grey gray|behaviour behavior|asynchronous async asynch|kubernetes k8s
javascript js|typescript|python pie py|postgres postgresql pg|url earl|api appy|gui gooey|http|css|html|ui|os|io|ok okay|mutex mutax|cookie cooky|daemon demon|locale local|serialize cerealize|serial cereal|ascii asky aski|gif jif|wifi|xml
""".strip().replace("\n", "|").split("|")
SAME = {}
for line in ALIKE:
    first, *rest = line.split()
    for word in (first, *rest):
        SAME.setdefault(word, first)
# What a listener makes of words that only programmers say. Mended in the request, before it is cut.
HEARD = [(re.compile(rf"\b(?:{p})\b"), says) for p, says in (
    ("a sink|a sync|ay sync|a synch|a sing", "async"), ("e num|in um|e numb|a num", "enum"), ("reg x|reg ex|red jacks|wretch x|rejects", "regex"), ("j ?son|jay son|jace on|j s on|jason", "json"), ("yam all|yeah mole|why aml", "yaml"),
    ("my sequel", "mysql"), ("post gress?|post grass|post grace", "postgres"), ("o auth|oh auth|oh off|o off|oh oath|o oath", "oauth"), ("k wargs|quarks|k w args|quark", "kwargs"), ("off|oth|awth", "auth"), ("in it|a knit|an it", "init"),
    ("you tills?|u tills?", "util"), ("get hub|git hub", "github"), ("web hooks?|web hoax", "webhook"), ("dunder|double underscore", ""), ("see sharp", "csharp"), ("c plus plus|see plus plus", "cpp"),
    ("two pull|two pole", "tuple"), ("pie test", "pytest"), ("mu text|mew text", "mutex"), ("deal it", "delete"), ("de code", "decode"), ("in code", "encode"), ("de bounce|the bounce", "debounce"),
    ("sir realize|cereal eyes|serial eyes", "serialize"), ("no js|node j s", "node js"), ("double you", "w"), ("double u", "w"), ("and point|end point", "endpoint"), ("a rap", "wrap"), ("cash", "cache"))]
LETTERS = dict(see="c", sea="c", be="b", bee="b", are="r", you="u", why="y", tea="t", tee="t", pea="p", pee="p", oh="o", eye="i", jay="j", kay="k", ex="x", vee="v", en="n", em="m", el="l", ess="s", gee="g", dee="d", queue="q", cue="q", eff="f", zed="z", zee="z", ay="a", hey="a", age="h", aitch="h")
MARKS = {"underscore", "dash", "hyphen", "dot", "period", "point", "slash", "colon", "camel", "case", "snake", "capital", "caps", "uppercase", "lowercase"}       # how it is written, when somebody spells it out
SMALL = {"a", "an", "the", "of", "my", "our", "that", "this", "is", "s", "and"}
CUT = re.compile(r"[A-Z]{2,}s(?![a-z])|[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+|[^\W\d_]+")


def cut(name):
    """parseHTTPConfig2 is parse, http, config and 2."""
    return [x.casefold() for x in CUT.findall(name[:120])]


@functools.lru_cache(20_000)
def same(word):
    """The one word that stands for all that are the same as this one."""
    if word in SAME:
        return SAME[word]
    word = re.sub(r"is(?=(?:e[drs]?|ing|ation)$)", "iz", word) if len(word) > 5 else word           # initialise, initialize
    one = word[:-3] + "y" if len(word) > 4 and word.endswith("ies") else word[:-1] if len(word) > 2 and word[-1] == "s" and word[-2] not in "sui" else word
    return SAME.get(one, one)


SOUNDS = [(re.compile(p), s) for p, s in ((r"tion|sion|cian", "Sn"), (r"ough|augh", "o"), (r"igh", "i"), (r"ph", "f"), (r"[tc]?ch|sh", "S"), (r"kn|gn(?=[aeiou])", "n"), (r"wr", "r"), (r"wh", "w"), (r"c(?=[eiy])", "s"), (r"ck|c|q", "k"), (r"x", "ks"),
                                                       (r"z", "s"), (r"dge?|g(?=[eiy])", "j"), (r"th", "t"), (r"v", "f"), (r"(?<=[aeiou])[hwy]", ""), (r"mb(?=$|[^aeiou])", "m"), (r"[aeiouy]+", "a"), (r"(.)\1+", r"\1"))]


def sound(text):
    """What is left when only the sound counts: "cypher" and "sifer" are the same. All vowels are one, because they are what is misheard most."""
    for p, s in SOUNDS:
        text = p.sub(s, text)
    return text


@functools.lru_cache(50_000)
def ratio(a, b):
    if a == b:
        return 1.0
    if not a or not b or 2 * min(len(a), len(b)) < .5 * (len(a) + len(b)):
        return 0.0
    m = difflib.SequenceMatcher(None, a, b, False)
    return m.ratio() if m.quick_ratio() > .4 else 0.0


@functools.lru_cache(50_000)
def near(a, b):
    """How much two single words are the same one, 0 to 1."""
    if a == b:
        return 1.0
    if a.isdigit() or b.isdigit():
        return 0.0
    small, big = sorted((a, b), key=len)
    if len(small) > 2 and big.startswith(small):
        return .7 + .25 * len(small) / len(big)
    if len(small) > 2 and sound(a) == sound(b):
        return .85
    r = ratio(a, b)
    return .9 * r if r >= .7 and len(small) > 2 else 0.0


class Name:
    """A name, or what somebody said for one, in all the forms it is compared in."""
    __slots__ = "raw words flat full tone size".split()

    def __init__(self, parts):
        self.raw = "".join(parts)
        self.words = tuple(map(same, parts))
        self.flat = "".join(self.words)
        self.full = "".join(w + "s" * (x not in SAME and len(x) > 2 and x[-1] == "s" and x[-2] not in "sui") for w, x in zip(self.words, parts))       # one or many of it is something people do say
        self.tone = sound(self.flat)
        self.size = 0                           # how many pieces it has, once somebody counted them

    def grams(self):
        """The pieces two names have to share before they are compared at all."""
        got = {self.flat[i:i + 3] for i in range(max(1, len(self.flat) - 2))} | {"~" + self.tone[i:i + 2] for i in range(max(1, len(self.tone) - 1))} | {"=" + w for w in self.words} | {"^" + self.tone[:2]}
        self.size = len(got)
        return got


def close(q, n):
    """How well a name fits what was said, 0 to 1. From .95 on it is the same words; what is left is the spelling."""
    if q.raw == n.raw:
        return 1.0
    spelled = ratio(q.raw, n.raw)
    if q.flat == n.flat:
        return (.97 if q.full == n.full else .95) + .02 * spelled
    flat, tone = ratio(q.flat, n.flat), ratio(q.tone, n.tone)
    if tone == 1 and len(q.tone) > 2:
        return .87 + .07 * max(flat, spelled)
    hits, back = (sum(max((near(a, b) for b in y), default=0) * (1 + len(a)) for a in x) / (sum(1 + len(a) for a in x) or 1) for x, y in ((q.words, n.words), (n.words, q.words)))
    words = .62 * hits + .38 * back if len(q.words) > 1 or hits < 1 else .5 * hits + .5 * back          # all that was said is in it counts more than that all of it was said
    letters = max(flat, spelled)
    return min(.93, max(.42 * letters + .16 * tone + .42 * words, .92 * letters if letters > .8 else 0))


def spoken(text):
    """The ways to understand what was said, as [(Name, how sure)]. The first one takes every word of it."""
    text = re.sub(r"'s\b|'", "", re.sub(r"[_\W]+", lambda m: "'" if m[0] == "'" else " ", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(text)[:200])).casefold())
    was = " ".join(text.split())
    out, seen = [], set()

    def add(line, sure):
        parts = letters(hundreds(line.split()))
        parts = [y for x in parts for y in (re.findall(r"\d+|[^\W\d]+", x) or [x])]
        if parts and tuple(parts) not in seen and len(out) < 8:
            seen.add(tuple(parts))
            out.append((Name(parts), sure))
    add(was, 1)
    mended = was
    for p, says in HEARD:
        mended = p.sub(says, mended)
    for line, sure in ((was, .995), (mended, .99)):
        add(line, sure)
        bare = [x for x in line.split() if x not in MARKS]
        add(" ".join(bare), sure - .01)
        add(" ".join(x for x in bare if x not in SMALL), sure - .03)
    return out


def hundreds(parts):
    """"Four hundred four" is 404 and "sixty four" is 64."""
    out = []
    for x in parts:
        n = same(x)
        if x == "hundred" and out and same(out[-1]).isdigit():
            out[-1] = same(out[-1]) + "00"
        elif n.isdigit() and out and x not in ("to", "too", "for") and re.fullmatch(r"\d*[1-9]0|\d00", out[-1]) and len(n) < len(out[-1]) and int(n) and int(out[-1]) % 10 ** len(n) == 0:
            out[-1] = str(int(out[-1]) + int(n))
        else:
            out.append(n if n.isdigit() and len(n) == 2 and not x.isdigit() else x)
    return out


def letters(parts):
    """"U r l" and "you are l" are url. Only where at least one letter is said as a letter and two stand side by side."""
    out, run = [], []

    def end():
        if len(run) > 1 and sum(len(x) == 1 for x in run) * 2 >= len(run) - 1 and any(len(x) == 1 for x in run):
            out.append("".join(LETTERS.get(x, x) for x in run))
        else:
            out.extend(run)
        run.clear()
    for x in parts:
        if len(x) == 1 and x.isalpha() or x in LETTERS:
            run.append(x)
        else:
            end()
            out.append(x)
    end()
    return out


class Names:
    """Many names, ready to be asked. most: so many are looked at closely, the ones that share the rarest pieces with what was said."""

    def __init__(self, names, most=140, rest=lambda: None, old=None):
        self.names, self.most, self.has = list(names), most, collections.defaultdict(list)
        have = dict(zip(old.names, old.forms)) if old else {}
        self.forms, self.flat, self.raw = [], collections.defaultdict(list), collections.defaultdict(list)
        for i, name in enumerate(self.names):
            n = have.get(name) or Name(cut(name))
            self.forms.append(n)
            self.flat[n.flat].append(i)
            self.raw[n.raw].append(i)
            for g in n.grams():
                self.has[g].append(i)
            if i % 500 == 499:
                rest()                          # somebody may be talking: the ears need the processor as well

    def ask(self, text, only=None):
        """The names that fit, best first: [(how well, name)]. only: a test that a name has to pass."""
        best, total = {}, len(self.names) or 1
        for q, sure in spoken(text):
            if not q.flat:
                continue
            points = collections.defaultdict(float)
            for g in q.grams():
                there = self.has.get(g, ())
                worth = min(4.0, total / (1 + len(there))) ** .5 if len(there) > total / 4 else 2 + len(str(total // (1 + len(there))))
                for i in there:
                    points[i] += worth
            size = q.size
            order = sorted(points, key=lambda i: -points[i] / (size + self.forms[i].size))
            some = order if only is None else (i for i in order if only(self.names[i]))
            some = [i for i, _ in zip(some, range(self.most))]
            for i in {*some, *(i for i in (*self.flat.get(q.flat, ())[:200], *self.raw.get(q.raw, ())[:200]) if only is None or only(self.names[i]))}:
                fits = sure * close(q, self.forms[i])
                if fits > best.get(i, .45):
                    best[i] = fits
        return sorted(((fits, self.names[i]) for i, fits in best.items()), key=lambda x: (-x[0], len(x[1]), x[1]))
