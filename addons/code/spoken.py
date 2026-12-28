"""Spoken code as written code: "if user dot is active colon" is "if user.is_active:". No model, no window, the same answer every time.

Code is read from left to right. Every bit knows whether a space may stand beside it, so the spaces come out by themselves. What a word means depends on
where it stands: "minus" is a sign before a number and an operator behind one, "is" right after a dot belongs to a name, and "dash" in a string is a word.
"""
import re
import unicodedata

EXT = {**dict.fromkeys("py pyw pyi".split(), "python"), **dict.fromkeys("js jsx mjs cjs vue svelte".split(), "js"), **dict.fromkeys("ts tsx mts cts".split(), "ts"), "cs": "cs", "java": "java", "go": "go", "rs": "rust",
       "sql": "sql", **dict.fromkeys("sh bash zsh ps1 psm1 bat cmd".split(), "shell"), **dict.fromkeys("c h cpp cc cxx hpp".split(), "c"), **dict.fromkeys("css scss less".split(), "css")}
SAID = {**{x: x for x in EXT.values()}, "py": "python", "javascript": "js", "java script": "js", "jsx": "js", "node": "js", "typescript": "ts", "type script": "ts", "tsx": "ts", "c#": "cs", "c sharp": "cs", "csharp": "cs",
        "golang": "go", "rs": "rust", "postgres": "sql", "mysql": "sql", "sqlite": "sql", "bash": "shell", "sh": "shell", "zsh": "shell", "powershell": "shell", "terminal": "shell", "cmd": "shell", "c++": "c", "cpp": "c"}
FILE = re.compile(r"[\w)-]\.(" + "|".join(EXT) + r")\b(?![\\/.\w])", re.I)
CURLY = {"js", "ts", "cs", "java", "go", "rust", "c"}
MARK = {**dict.fromkeys(CURLY, "//"), "python": "#", "shell": "#", "sql": "--"}         # what begins a comment
LETTERS = dict(zip("alpha bravo charlie delta echo foxtrot golf hotel india juliet kilo lima mike november oscar papa quebec romeo sierra tango uniform victor whiskey xray yankee zulu".split(), "abcdefghijklmnopqrstuvwxyz"))
LETTERS |= dict(alfa="a", juliett="j", whisky="w", bee="b", be="b", see="c", sea="c", dee="d", eff="f", gee="g", aitch="h", eye="i", jay="j", kay="k", el="l", em="m", en="n", oh="o", pea="p", pee="p", queue="q", cue="q", are="r", ess="s", tea="t", tee="t",
                you="u", vee="v", ex="x", why="y", zee="z", zed="z")
ONES = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
WORDY = {str(n): w for w, n in ONES.items()}            # no name begins with a digit: "2 factor" is twoFactor
SOUNDS = {"for": "4", "to": "2", "too": "2", "won": "1", "ate": "8"}

# ---- names --------------------------------------------------------------------
CUES = {"camel": "camel", "lower camel": "camel", "pascal": "pascal", "upper camel": "pascal", "snake": "snake", "kebab": "kebab", "constant": "constant", "screaming snake": "constant", "upper snake": "constant", "all caps": "constant"}
CASED = {**CUES, "screaming": "constant", "macro": "constant", "dash": "kebab", "hyphen": "kebab", "lisp": "kebab", "underscore": "snake", "dot": "dot", "path": "path", "slash": "path", "flat": "flat", "title": "title", "proper": "title", "upper": "constant"}
MISHEARD = [(re.compile(p, re.I), r) for p, r in (
    (r"\b(?:camel|camo|kamel|cammel)[ -]?(?:case[ds]?|kase|kiss)\b", "camel case"), (r"\b(?:pascale?|paschal|pass call)[ -]?case[ds]?\b", "pascal case"), (r"\bsnake[ -]?(?:case[ds]?|kase|ace)\b", "snake case"),
    (r"\b(?:kebab|kebob|kabob|kabab|cabob)[ -]?case[ds]?\b", "kebab case"), (r"\bscreaming[ -]case\b", "screaming snake case"), (r"\b(?:upper|lower)case\b", lambda m: m[0][:5] + " case"),
    (r"\bsemi[ -]colon\b", "semicolon"), (r"\bback[ -](tick|slash)\b", r"back\1"), (r"\bunder[ -]score\b", "underscore"), (r"\bnew[ -]?line\b", "newline"), (r"\bx[ -]ray\b", "xray"), (r"\bampers[ae]nt\b|\band sign\b", "ampersand"),
    (r"\b(?:closed|clothes) (?=(?:paren|bracket|brace|curly|square|quote))", "close "), (r"\bd[ou]nder(?: score)?\b", "dunder"), (r"\basterix\b", "asterisk"), (r"\bequal(?= sign\b)", "equals"))]


class Kept(str):
    """A part of a name whose letters stay as they are: he spelled it, or it was written as code already."""


def together(parts):
    """The parts of a name, with "u r l" as one of them."""
    out, run = [], ""
    for p in [*parts, None]:
        if p is not None and not isinstance(p, Kept) and len(p) == 1 and p.isalpha():
            run += p
            continue
        out += [run] * bool(run) + [p] * (p is not None)
        run = ""
    return out


def named(parts, style):
    """["user", "id"] in camel is userId."""
    parts = together(parts)
    if style in ("camel", "pascal", "snake", "constant"):       # "version two point one": a dot would end the name
        parts = [Kept(p.replace(".", "_")) if re.fullmatch(r"\d+\.\d+", p) else p for p in parts]
    if style in ("camel", "pascal", "snake", "constant", "kebab") and len(parts) > 1 and parts[0] in WORDY:
        parts[0] = WORDY[parts[0]]
    up = lambda p: p if isinstance(p, Kept) else p[:1].upper() + p[1:]
    if style in ("camel", "pascal"):
        return "".join(p if not n and style == "camel" else up(p) for n, p in enumerate(parts))
    if style == "constant":
        return "_".join(p.upper() for p in parts)
    if style == "snake" and len(parts) == 2 and len(parts[0]) == 1 and parts[1].isdigit():         # "x one" is x1
        return "".join(parts)
    return " ".join(map(up, parts)) if style == "title" else dict(snake="_", kebab="-", dot=".", path="/", flat="")[style].join(parts)


# ---- marks --------------------------------------------------------------------
# kind: open and close; dot sticks to both sides; bin stands between two spaces; pre sticks to what follows; sign is pre or bin; post sticks to what was before
MARKS = {}
for says, text, kind in (
    ("equals|equal|equals sign", "=", "eq"), ("double equals|double equal|equals equals|equal equal", "==", "bin"), ("triple equals|triple equal|equals equals equals", "===", "bin"),
    ("is equal to|equal to|is equals to|strict equals|strictly equals", "==", "same"), ("not equal|not equals|not equal to|not equals to|is not equal to|does not equal|isn't equal to|doesn't equal", "!=", "differs"), ("bang equals|exclamation equals", "!=", "bin"), ("bang double equals|bang equals equals|not double equals", "!==", "bin"),
    ("greater than or equal to|greater than or equals|greater than or equal|greater or equal|greater than equals|greater equals", ">=", "bin"), ("less than or equal to|less than or equals|less than or equal|less or equal|less than equals|less equals", "<=", "bin"),
    ("greater than|is greater than", ">", "bin"), ("less than|is less than", "<", "bin"), ("is greater than or equal to", ">=", "bin"), ("is less than or equal to", "<=", "bin"),
    ("plus equals|plus equal", "+=", "bin"), ("minus equals|minus equal|dash equals", "-=", "bin"), ("times equals|star equals", "*=", "bin"), ("slash equals|divide equals|divided by equals", "/=", "bin"), ("percent equals|modulo equals", "%=", "bin"),
    ("pipe equals", "|=", "bin"), ("ampersand equals", "&=", "bin"), ("colon equals", ":=", "bin"), ("dot dot equals", "..=", "dot"),
    ("arrow", "->", "arrow"), ("thin arrow|dash greater than", "->", "bin"), ("fat arrow|double arrow|equals greater than", "=>", "bin"), ("left arrow", "<-", "bin"),
    ("dot", ".", "dot"), ("dot dot", "..", "dot"), ("dot dot dot|ellipsis", "...", "pre"), ("spread", "...", "spread"), ("question mark dot|question dot|optional chain", "?.", "dot"), ("double colon|colon colon", "::", "dot"), ("backslash", "\\", "dot"),
    ("comma", ",", "post"), ("semicolon", ";", "post"), ("colon", ":", "colon"), ("question mark", "?", "ask"), ("double question mark|question mark question mark|nullish", "??", "bin"), ("no space", "", "dot"),
    ("double ampersand|ampersand ampersand|and and", "&&", "bin"), ("double pipe|pipe pipe|or or", "||", "bin"), ("shift left|double less than|less than less than", "<<", "bin"), ("shift right|double greater than|greater than greater than", ">>", "bin"),
    ("plus plus|double plus", "++", "step"), ("dash dash|minus minus|double dash|double minus", "--", "step"), ("star star|double star|double asterisk", "**", "sign"), ("slash slash|double slash", "//", "bin"),
    ("minus", "-", "sign"), ("dash|hyphen", "-", "sign"), ("minus sign", "-", "sign"), ("plus", "+", "sign"), ("plus sign", "+", "sign"), ("star|asterisk", "*", "sign"), ("times|multiplied by", "*", "bin"), ("slash|forward slash", "/", "sign"), ("divided by", "/", "bin"),
    ("percent|percent sign|modulo|modulus", "%", "bin"), ("pipe|pipe sign|vertical bar", "|", "bin"), ("caret", "^", "bin"), ("ampersand", "&", "sign"), ("tilde", "~", "pre"), ("bang|exclamation mark|exclamation point", "!", "pre"),
    ("hash|hash sign|hashtag|hash tag|pound sign", "#", "hash"), ("at|at sign", "@", "pre"), ("dollar|dollar sign", "$", "pre")):
    MARKS |= {tuple(s.split()): (text, kind) for s in says.split("|")}
for names, (a, b) in {"paren parens parenthesis parentheses parent parents": "()", "bracket brackets|square bracket|square brackets|square": "[]", "brace braces curly curlies|curly brace|curly braces|curly bracket|curly brackets": "{}", "angle|angle bracket|angle brackets": "<>"}.items():
    for name in [tuple(x.split()) for part in names.split("|") for x in ([part] if part.split()[0] in ("square", "angle") or part.startswith("curly ") else part.split())]:
        MARKS |= {(o, *name): (a, "open") for o in ("open", "left")} | {(c, *name): (b, "close") for c in ("close", "right", "end")}
        MARKS |= {(*o, *name): (a + b, "both") for o in (("open", "close"), ("open", "and", "close"), ("empty",))}
MARKS |= {("parens",): ("()", "both"), ("empty", "string"): ('""', "word")}
LONGEST = max(map(len, MARKS))
WRITTEN = {**{t: s for s, (t, k) in reversed(MARKS.items())}, "=": ("equals",), "==": ("double", "equals"), "!=": ("bang", "equals"), "->": ("thin", "arrow")}       # "=" in what was heard is "equals"
WEAK = {(x,) for x in "dash hyphen minus plus star asterisk times slash percent modulo modulus pipe caret tilde ampersand bang hash at dollar arrow spread angle ellipsis nullish equal parens".split()}        # these are words as well: hashMap, starRating
NEEDS = {"%", "*", "|", "^"}                             # nothing in front of it, so it is a word: "percent complete"
HASHED = set("map maps set table code codes key keys value function password ed".split())
QUOTES = {("quote",): '"', ("double", "quote"): '"', ("open", "quote"): '"', ("single", "quote"): "'", ("open", "single", "quote"): "'", ("backtick",): "`", ("open", "backtick"): "`", ("triple", "quote"): '"""', ("string",): "", ("f", "string"): "f", ("raw", "string"): "r"}
ENDS = [tuple(x.split()) for x in ("end string", "end of string", "close string", "end the string", "end quote", "close quote", "unquote", "close single quote", "close backtick", "end backtick")]
# In a string only these are marks. The rest are words there: "press dash to go on"
INSIDE = {tuple(s.split()): t for says, t in (("comma", ", "), ("exclamation mark|exclamation point", "! "), ("question mark", "? "), ("full stop", ". "), ("colon", ": "), ("semicolon", "; "), ("percent sign", "% "), ("dot", "."), ("slash|forward slash", "/"), ("backslash", "\\"),
                                              ("underscore", "_"), ("hyphen|dash sign", "-"), ("at sign", "@"), ("hash sign|hashtag", " #"), ("dollar sign", " $"), ("newline", "\\n"), ("equals sign", "="), ("ampersand", "&"),
                                              ("open paren", " ("), ("close paren", ") "), ("open bracket", " ["), ("close bracket", "] "), ("open brace", " {"), ("close brace", "} "), ("open curly", " {"), ("close curly", "} ")) for s in says.split("|")}

# ---- words of the languages ---------------------------------------------------
PY = "if elif else while for def class return import from with try except finally raise pass break continue lambda not async await yield assert del global nonlocal match"
JS = "if else while for do function const let var class return import export default from try catch finally throw new async await yield break continue switch case typeof delete extends static"
CS = "if else while for foreach do class struct enum interface record namespace using return try catch finally throw new async await break continue switch case public private protected internal static readonly const var void override virtual abstract sealed string int bool double float long char decimal object"
START = dict(python=PY, js=JS, ts=JS + " interface type enum implements public private protected readonly declare namespace abstract", cs=CS, java=CS + " import package final extends implements", go="if else for func return import package type struct interface go defer var const range switch case break continue select chan map default",
             rust="if else while for loop fn let mut pub struct enum impl trait use mod return match async await move static const type unsafe where break continue", c="if else while for do return struct enum typedef const static void int char bool break continue switch case class public private namespace using new delete unsigned",
             **{"": "if elif else while for def function const let var class return import from try except raise throw new async await break continue not"})
START = {k: set(v.split()) for k, v in START.items()}
SQL = ("left join|right join|inner join|outer join|full outer join|cross join|left outer join|order by|group by|insert into|delete from|create table|alter table|drop table|create index|if exists|if not exists|primary key|foreign key|not null|is not null|is null|union all|is not|not in|not like|not exists|"
       "select|distinct|from|join|on|where|and|or|not|having|limit|offset|insert|into|values|update|set|delete|create|drop|alter|as|in|is|like|between|exists|union|case|when|then|else|end|null|true|false|default|desc|asc|returning|references|unique|with|begin|commit|rollback|using")
SQL = sorted((tuple(x.split()) for x in SQL.split("|")), key=len, reverse=True)
MEMBER = {"cs": "pascal", "go": "pascal"}              # Go: what another package may use begins with a capital
USUAL = {**dict.fromkeys(("js", "ts", "cs", "java", "go"), "camel"), **dict.fromkeys(("python", "rust", "sql", "c", "", "shell"), "snake"), "css": "kebab"}
TYPES = {"class", "struct", "enum", "interface", "trait", "impl", "extends", "implements", "new", "record", "raise", "except", "throw", "type"}         # a name behind these begins with a capital
DECLARES = {"const", "let", "var", "static", "if", "elif", "while", "type", "public", "private", "protected", "readonly", "mut", "pub", "export", "final", "int", "char", "bool", "unsigned", "assert", "else", "and", "or", "string", "double", "float", "long", "decimal", "object"}        # "let x equals" has the word in front, "return code equals" is a name
ASKS = {"if", "elif", "while", "assert", "return", "until"}     # "equals" behind these compares
HEADS = {"if", "for", "foreach", "while", "switch", "catch"}
TIGHT = {"func", "fn", "super"}
SIZES = {**{x: x for x in "px em rem vh vw fr deg ms ch pt".split()}, "pixel": "px", "pixels": "px", "percent": "%", "degrees": "deg", "seconds": "s", "second": "s", "milliseconds": "ms"}
ONLY = dict(python=dict(true="True", false="False", none="None"), cs=dict(string="string"))
SIMPLE = {"string", "String", "int", "bool", "boolean", "double", "float", "long", "char", "byte", "object"}      # types with a small letter: int[] and not int []
KNOWN = dict(python={"is instance": "isinstance", "is subclass": "issubclass", "get attr": "getattr", "set attr": "setattr", "has attr": "hasattr", "data class": "dataclass", "static method": "staticmethod", "class method": "classmethod", "default dict": "defaultdict"},
             go={"println": "Println", "print line": "Println", "printf": "Printf", "print f": "Printf", "sprintf": "Sprintf", "errorf": "Errorf"})
OBJECTS = dict(java=dict(string="String")) | dict.fromkeys(("js", "ts"), dict(json="JSON", jason="JSON", math="Math", object="Object", promise="Promise", array="Array", number="Number", date="Date"))       # only in front of a dot
COMMANDS = set("cd ls cat rm cp mv mkdir del copy move rd rmdir xcopy taskkill ipconfig touch less more tail head vim nano code dir type echo grep find du chmod chown source python node bash sh open start tar sudo git ssh scp curl".split())
GIT = set("status add commit push pull fetch checkout switch branch merge rebase log diff stash clone init reset restore show tag remote bisect blame".split())


def language(said="", title=""):
    """The language he named, or the one of the file in the title of the window. Nothing when neither says."""
    said = " ".join(str(said or "").casefold().split()).lstrip(".")
    if said:
        return SAID.get(said) or EXT.get(said, "")
    m = FILE.search(str(title or "")[:400])
    return EXT[m[1].casefold()] if m else ""


def heard(text):
    """What was said, as (the word in small letters, as it was written down). The marks a speech program puts behind words are its own and no code."""
    text = "".join(c if unicodedata.category(c)[0] != "C" else " " for c in str(text))
    for wrong, right in MISHEARD:
        text = wrong.sub(right, text)
    out, before = [], ""
    for raw in text.split():
        if re.fullmatch(r"\d+,", before) and re.match(r"\d", raw):           # "one comma two" comes as "1, 2"
            out.append(("comma", "comma"))
        before = raw
        bare = raw.strip("\"“”").rstrip(",.?!;:…") if re.search(r"\w", raw) else raw
        if raw in ",.?!;:":                  # a pause
            continue
        if raw in WRITTEN:
            out += [(w, w) for w in WRITTEN[raw]]
        elif re.fullmatch(r"-?\d{1,3}(?:,\d{3})+|-?\d+(?:\.\d+)?", bare):
            out += [("minus", "minus")] * bare.startswith("-") + [(bare.lstrip("-").replace(",", ""), raw)]
        elif bare:
            bits = [x for x in re.split(r"(\.|-)", bare) if x] if re.fullmatch(r"\w+(?:[.-]\w+)+", bare) else [bare]          # "index.html", "well-known"
            for n, b in enumerate(bits):
                if b == ".":
                    out.append(("dot", "\0."))          # \0: in a string it stands there without a space, as it was written
                elif b != "-":
                    out.append((b.lower().replace("’", "'"), ("\0-" if n and bits[n - 1] == "-" else "\0" if n else "") + (b if n < len(bits) - 1 else b + raw[raw.rfind(b) + len(b):].rstrip("\"”"))))
    return out


BRACKETS = {"(": " open paren ", ")": " close paren ", "[": " open bracket ", "]": " close bracket ", "{": " open brace ", "}": " close brace "}


def written(text, lang):
    """Some speech programs write the marks themselves: print(x), git commit -m "fix bug". They count like the ones he says, and none gets lost."""
    text = text.strip()
    if m := re.fullmatch(r'["“]([^"“”]*)["”]', text):         # quotes around all of it are not his
        text = m[1]
    if not re.search(r"(?i)\b(?:string|quote|backtick)\b", text):
        text = re.sub(r'(?<!\w)["“]([^"“”]*\w[^"“”]*)["”]', r" quote \1 end quote ", text)
    if lang != "shell" and re.search(r"\w[(\[{]|[(\[{]\w", text):
        text = re.sub(r"(?<=[)\]}])\.(?=\w)", " dot ", re.sub(r"(?<=[)\]}])\s*:", " colon ", text))
        text = "".join(BRACKETS.get(c, " comma " if c == "," else " semicolon " if c == ";" else c) for c in text)
    return text


def number(words, i, digits=True):
    """The number that begins at i, and how many words it takes. "one hundred and five" is 105, "four two" is 42."""
    w = words[i]
    if re.fullmatch(r"\d+(?:\.\d+)?", w):
        text, j = w, i + 1
    elif w in ONES or w in TENS:
        total, group, j, text, last = 0, 0, i, "", None
        while j < len(words):
            w = words[j]
            if w in ONES and last in (None, "hundred", "thousand") or w in ONES and last == "tens" and 0 < ONES[w] < 10:
                group, last = group + ONES[w], "ones"
            elif w in TENS and last in (None, "hundred", "thousand"):
                group, last = group + TENS[w], "tens"
            elif w == "hundred" and last == "ones":
                group, last = group * 100, "hundred"
            elif w in ("thousand", "million") and last not in (None, "thousand"):
                total, group, last = total + group * (1000 if w == "thousand" else 1_000_000), 0, "thousand"
            elif w == "and" and last in ("hundred", "thousand") and j + 1 < len(words) and (words[j + 1] in ONES or words[j + 1] in TENS):
                pass
            elif digits and w in ONES and last in ("ones", "tens") or digits and w in TENS and last in ("ones", "tens"):       # "one two three", "nineteen eighty four", "eighty eighty"
                text, total, group, last = text + str(total + group), 0, ONES.get(w, TENS.get(w)), "ones" if w in ONES else "tens"
            else:
                break
            j += 1
        text += str(total + group)
    else:
        return None
    if j + 1 < len(words) and words[j] == "point":
        k, after = j + 1, ""
        while k < len(words) and (words[k] in ONES and ONES[words[k]] < 10 or words[k].isdigit()):
            after, k = after + str(ONES.get(words[k], words[k])), k + 1
        if after:
            return f"{text}.{after}", k - i
    return text, j - i


def spelled(words, i):
    """"alpha bravo", "a b", "capital k three": the letters and how many words they take."""
    out, j = "", i
    while j < len(words):
        big = words[j] in ("capital", "cap", "upper") and j + 1 < len(words)
        w = words[j + big]
        one = w if len(w) == 1 and w.isalnum() else LETTERS.get(w) or (str(ONES[w]) if w in ONES and ONES[w] < 10 else "")
        if not one:
            break
        out, j = out + (one.upper() if big else one), j + 1 + big
    return out, j - i


def cue(words, i, bare):
    """Which way of writing begins here, and how many words say so. bare: also without the word "case"."""
    for n in (2, 1):
        name = " ".join(words[i:i + n])
        if name in CASED and words[i + n:i + n + 1] == ["case"] and i + n + 1 < len(words):
            return CASED[name], n + 1
        if bare and name in CUES and i + n < len(words) and not mark(words, i + n):
            return CUES[name], n
    return (("flat", 2) if words[i:i + 2] in (["no", "spaces"], ["no", "space"]) and i == 0 and len(words) > 2 else None)


def mark(words, i):
    """The mark that is said at i: (how it is written, its kind, how many words)."""
    for n in range(min(LONGEST, len(words) - i), 0, -1):
        if hit := MARKS.get(tuple(words[i:i + n])):
            return *hit, n
    return None


def quoted(words, i):
    """A string that begins at i: (its quote, where its text begins, where that ends, where it goes on). Nothing without an end: then "string" and "quote" are words."""
    for n in (3, 2, 1):
        q = QUOTES.get(tuple(words[i:i + n]))
        if q is None:
            continue
        same = {'"': [("quote",), ("double", "quote")], "'": [("single", "quote")], "`": [("backtick",)], '"""': [("triple", "quote")]}.get(q, [])
        for ends in (ENDS + same, [("and", "string")]):         # the last one is how "end string" is often heard
            for j in range(i + n, len(words)):
                for e in ends:
                    if tuple(words[j:j + len(e)]) == e:
                        again = words.index("string", i + 1, j) if words[i] == "string" and "string" in words[i + 1:j] else 0
                        if again and (mark(words, i + 1) or words[again - 1] in ("equals", "comma", "paren")):
                            return None         # the name of the type: "name colon string equals string sam end string"
                        return q, i + n, j, j + len(e)
        return None
    return None


def prose(pairs, lang="", code=False):
    """The text of a string or a comment. code: "open brace name close brace" holds code, as in an f-string."""
    words, out, i = [w for w, _ in pairs], "", 0
    if words[:1] and cue(words, 0, False):               # a key: "string snake case user id end string"
        return convert(" ".join(w for w, _ in pairs), lang)
    while i < len(words):
        hit = next(((INSIDE[t], n) for n in (2, 1) if (t := tuple(words[i:i + n])) in INSIDE), None)
        if hit and pairs[i][1] == "\0.":
            out, i = out + ".", i + 1
        elif hit and code and hit[0] == " {" and (end := next((j for j in range(i, len(words) - 1) if INSIDE.get(tuple(words[j:j + 2])) == "} "), 0)):
            out, i = out + ("" if words[max(0, i - 1):i] in (["dollar"], ["sign"]) or not out or out[-1] in " /$" else " ") + "{" + convert(" ".join(words[i + 2:end]), lang) + "}\1", end + 2
        elif hit:
            text = hit[0]
            glued = text[-1] != " "
            out = (out if text[0] == " " or not glued else out.rstrip("\1")) + (" " if text[0] == " " and out and out[-1] not in " (/" else "") + text.strip() + ("" if glued else "\1")
            i += hit[1]
            out += "" if not glued else "\2"
        elif words[i] == "dunder" and i + 1 < len(words):
            out, i = join(out, f"__{words[i + 1]}__"), i + 2
        elif words[i] in ("capital", "cap") and i + 1 < len(words) and words[i + 1] not in ("of", "city", "letter", "letters", "gains", "one"):
            out, i = join(out, words[i + 1][:1].upper() + words[i + 1][1:]), i + 2
        else:
            raw = pairs[i][1]
            out, i = out.rstrip("\1") + raw[1:] if raw[0] == "\0" else join(out, raw), i + 1
    return out.replace("\1", "").replace("\2", "")


def join(a, b):
    return a.rstrip("\1") + ("" if not a or a[-1] in "\2" else " ") + b


def string(pairs, q, lang):
    code = q in ("f", "`")
    text = prose(pairs, lang, code)
    text = text[:-1] if text[-1:] in ".," and pairs and pairs[-1][1][-1:] == text[-1] and pairs[-1][1][-1:] in ".," else text       # the speech program's own full stop
    text = text.replace("$ {", "${").replace("dollar {", "${").replace("dollar{", "${") if q == "`" else text
    pre, q = (q, '"') if q in ("f", "r") else ("", q or ("'" if lang == "sql" else '"'))
    return pre + q + (text.replace(q, q * 2 if lang == "sql" else "\\" + q) if q in text else text) + q


class Line:
    """One go through the words. out: [text, may a space stand before it, may one stand after it, kind]"""

    def __init__(self, pairs, lang, style):
        self.pairs, self.words, self.lang, self.out, self.i = pairs, [w for w, _ in pairs], lang, [], 0
        self.style, self.once = style or USUAL[lang], ""
        self.stack, self.asks, self.begun, self.choice = [], False, "", 0

    kind = property(lambda self: self.out[-1][3] if self.out else "")
    full = property(lambda self: self.kind in ("word", "num", "str", "close", "after", "under"))        # there is something in front that an operator can work on

    def put(self, text, kind, before=True, after=True):
        self.out.append([text, before, after, kind])

    def read(self):
        while self.i < len(self.words):
            next(step for step in (self.line, self.text, self.cased, self.special, self.sql, self.sign, self.sound, self.keyword, self.value, self.name) if step())
        out, last = "", ["", False, False, ""]
        for bit in self.out:
            out, last = out + " " * (last[2] and bit[1]) + bit[0], bit
        return out

    # what begins or ends a line, and text
    def line(self):
        w, fresh = self.words[self.i], self.kind in ("", "line")
        nxt = mark(self.words, self.i + 1)
        if w == "newline":
            self.put("\n", "line", False, False)
            self.asks, self.begun = False, ""
        elif w == "indent" and fresh and not (nxt and nxt[1] in ("eq", "bin", "dot", "same", "differs")):
            self.put(" " * (2 if self.lang in ("js", "ts") else 4), "line", False, False)        # never the Tab key: in a window that goes to the next box
        else:
            return False
        self.i += 1
        return True

    def text(self):
        if not (q := quoted(self.words, self.i)):
            return False
        self.put(string(self.pairs[q[1]:q[2]], q[0], self.lang), "str", self.kind != "under")
        self.i = q[3]
        return True

    def comment(self, sign, skip):
        end = next((j for j in range(self.i + skip, len(self.words)) if self.words[j] == "newline"), len(self.words))
        body = self.pairs[self.i + skip:end]
        todo = [w for w, _ in body[:2]] == ["to", "do"]
        self.put((sign + " " + "TODO " * todo + " ".join(r.replace("\0", "") for _, r in body[2 * todo:])).rstrip(), "note")
        self.i = end
        return True

    # names
    def cased(self):
        c = cue(self.words, self.i, not self.full)
        if not c:
            return False
        self.i += c[1]
        if c[0] in ("camel", "snake"):          # goes on for the rest: "camel user id dot to string"
            self.style = c[0]
        return self.name(c[0])

    def special(self):
        w, rest = self.words[self.i], self.words[self.i + 1:]
        if w == "spell" and (got := spelled(self.words, self.i + 1))[1]:
            return self.name(first=Kept(got[0]), skip=1 + got[1])
        if w in ("capital", "cap") and rest and (len(rest[0]) == 1 or rest[0] in LETTERS and len(self.words) == 2 or w == "cap" and not mark(self.words, self.i + 1)):
            return self.name(first=Kept(rest[0].upper() if len(rest[0]) == 1 else LETTERS.get(rest[0], "").upper() or rest[0].title()), skip=2)
        if w == "underscore" or w == "double" and rest[:1] == ["underscore"]:
            self.put("_" * (1 + (w == "double")), "under", not (self.kind in ("under", "word") and not self.out[-1][0] in self.keys()))
            self.i += 1 + (w == "double")
            return True
        if w == "dunder" and rest:
            parts = self.gather(self.i + 1)
            self.i += self.words[self.i:self.i + 1] == ["dunder"]          # "dunder init dunder": the second one is its end
            self.put(f"__{''.join(parts)}__", "word", self.kind != "under")
            return True
        if w in ("zero", "0") and rest[:1] == ["x"] and (got := spelled(self.words, self.i + 2))[1]:
            self.put("0x" + got[0], "num")
            self.i += 2 + got[1]
            return True
        if w == "comment" and self.lang in MARK and rest and not self.stack and not ((m := mark(self.words, self.i + 1)) and tuple(rest[:m[2]]) not in WEAK - {("equal",)}):       # "comment equals x" is a name
            return self.comment(MARK[self.lang], 1)
        return False

    def keys(self):
        return START.get(self.lang, ())

    def stops(self, j):
        """Does what is said at j end a name?"""
        w = self.words[j]
        return w in ("newline", "underscore", "dunder") or bool(quoted(self.words, j)) or bool(cue(self.words, j, False)) or bool(self.meant(j, True)) or bool(self.between(j))

    def gather(self, j, said=False):
        """The words of one name from j on. said: he named the way it is written, then fewer words end it. The first word always belongs to it: "dot is active", "camel case dot product"."""
        parts, first = [], j
        while j < len(self.words):
            w = self.words[j]
            if j > first:
                m = self.meant(j, True, said)
                if w in ("newline", "underscore", "dunder") or quoted(self.words, j) or cue(self.words, j, False) or m or not said and self.between(j):
                    break
            if j > first and self.lang == "sql" and not said and len(w) == 1 and w.isalpha() and len(self.words[j - 1]) > 1 and len((self.words[j + 1:j + 2] or ["me"])[0]) > 1:
                break                           # "from users u"
            if w == "spell" and (got := spelled(self.words, j + 1))[1]:
                parts, j = parts + [Kept(got[0])], j + 1 + got[1]
                continue
            if w in ("capital", "cap") and j + 1 < len(self.words) and len(self.words[j + 1]) == 1:
                parts, j = parts + [Kept(self.words[j + 1].upper())], j + 2
                continue
            if n := number(self.words, j):
                parts, j = parts + [n[0]], j + n[1]
                continue
            raw = re.sub(r"\W", "", self.pairs[j][1]) if not w.isascii() or "_" in w or re.search(r"[a-z][A-Z]|[A-Z]{2}[a-z]{2}", self.pairs[j][1]) else ""
            if raw and said:
                parts += [x.lower() for x in re.findall(r"[A-Z]?[^\W_A-Z]+|[A-Z]+(?![a-z])", raw)]
            else:
                parts.append(Kept(raw) if raw else re.sub(r"\W", "", w))
            j += 1
        self.i = j
        return [p for p in parts if p]

    def name(self, style="", first=None, skip=0):
        prev, words = self.out[-1] if self.out else None, self.words
        self.i += skip
        dot = self.kind == "dot"
        rest = [] if first is not None and (self.i >= len(words) or self.stops(self.i)) else self.gather(self.i, bool(style))
        parts = [first] * (first is not None) + rest
        if not parts:
            return True
        plain, before = " ".join(parts), self.words[self.i:self.i + 1] == ["dot"]
        kind = style or ("pascal" if (self.once or self.begun == "class" and self.lang == "python" and self.stack and not dot) and len(plain) > 1 else MEMBER.get(self.lang) if dot or self.begun == "using" else "") or self.style
        if self.lang in ("c", "sql") and not dot:           # these do not take every letter there is
            parts = [type(p)(re.sub(r"[^A-Za-z0-9_.]", "", unicodedata.normalize("NFKD", p.replace("ß", "ss")))) for p in parts]
            parts = [p for p in parts if p] or ["name"]
        text = named(parts, kind)
        if text[:1].isdigit() and not dot and self.lang and kind != "kebab" and not text.isdigit():
            text = "_" + text                   # no name begins with a digit
        if not style:
            text = text if dot else ONLY.get(self.lang, {}).get(plain, text)
            text = KNOWN.get(self.lang, {}).get(plain, text)
            text = OBJECTS.get(self.lang, {}).get(plain, text) if (before or self.lang == "java" and self.words[self.i:self.i + 2] == ["close", "angle"]) and not dot else text
        self.once = ""
        self.put(text, "word", not (prev and prev[3] in ("under", "word") and (prev[3] == "under")))
        return True

    # words of the language
    def sql(self):
        if self.lang != "sql" or self.kind == "dot":
            return False
        hit, m = next((k for k in SQL if tuple(self.words[self.i:self.i + len(k)]) == k), None), mark(self.words, self.i)
        if hit and m and m[2] > len(hit):
            return False                        # "not equal"
        if hit:
            self.put(" ".join(hit).upper(), "key" if hit[-1] not in ("null", "true", "false") else "word")
            self.i += len(hit)
        return bool(hit)

    def between(self, j):
        """A word that stands between two things, such as "and": (how it is written, how many words). Only with something behind it: in "is logged in colon" it belongs to the name."""
        words, lang = self.words, self.lang
        w, two, begun = words[j], words[j:j + 2], self.begun
        if lang == "sql":
            hit = next((k for k in SQL if tuple(words[j:j + len(k)]) == k), None)
            return (" ".join(hit).upper(), len(hit)) if hit else None
        n = 2 if two in (["is", "not"], ["not", "in"]) else 1
        if j + n >= len(words) or words[j + n] == "newline" or (m := self.meant(j + n, False)) and m[1] not in ("open", "both", "pre", "sign", "step") or m and tuple(words[j + n:j + n + 2]) in (("open", "close"), ("empty", "parens")) \
                or m and m[1] == "open" and (after := mark(words, j + n + m[2])) and after[1] == "close":
            return None
        if w in ("and", "or"):
            return (dict.fromkeys(CURLY, dict([("and", "&&"), ("or", "||")])).get(lang, {}).get(w, w)), 1
        if two in (["is", "not"], ["is", "null"], ["is", "nil"], ["is", "undefined"], ["is", "true"], ["is", "false"]) and lang in CURLY and not (lang == "cs" and two[1] in ("null", "not")):
            return ("!=" if n == 2 else "==") + "=" * (lang in ("js", "ts")), n
        if w == "is" and lang in ("python", "", "cs") or two == ["not", "in"] and lang in ("python", ""):
            return " ".join(words[j:j + n]), n
        fits = {"in": lang not in ("go", "c", "java") and (begun in ("for", "if", "elif", "while", "return", "foreach", "assert") or bool(self.stack)), "of": begun == "for" and lang in ("js", "ts"), "as": begun in ("import", "from", "with", "except", "use") or lang in ("ts", "rust", "cs"),
                "import": begun == "from", "from": begun in ("import", "export", "raise", "yield"), "if": lang in ("python", "") and ("else" in words[j:] or bool(self.stack)), "else": lang in ("python", "") and any(b[0] == "if" for b in self.out[1:]),
                "for": begun == "impl" or lang in ("python", "") and bool(self.stack) and "in" in words[j:], "extends": lang in ("js", "ts", "java"), "implements": lang in ("ts", "java"), "struct": begun == "type", "interface": begun == "type"}
        return (w, 1) if fits.get(w) else None

    def keyword(self):
        words, w, lang = self.words, self.words[self.i], self.lang
        if self.kind == "dot" and not (self.begun == "from" and w == "import"):
            return False
        if self.full and self.out[-1][0] != "}":
            hit = self.between(self.i)
            if not hit:
                return False
            text, n = hit
            if text == "for" and self.begun == "impl" or text in ("extends", "implements"):
                self.once = "yes"
        else:
            n, text = 1, w
            if w in ("deaf", "death") and lang == "python" and not self.out:
                text = "def"
            elif words[self.i:self.i + 2] in (["else", "if"], ["l", "if"], ["el", "if"]) and lang == "python" and self.kind in ("", "line"):
                text, n = "elif", 2
            elif w in ("func", "funk", "function") and lang == "go":
                text = "func"
            elif words[self.i:self.i + 2] == ["f", "n"] and lang == "rust":
                text, n = "fn", 2
            elif words[self.i:self.i + 2] == ["for", "each"] and lang == "cs" and words[self.i + 2:self.i + 3] == ["open"]:
                text, n = "foreach", 2
            elif w == "function" and lang == "rust":
                text = "fn"
            if text == "not" and lang in CURLY and self.i + 1 < len(words) and self.kind_of(self.i + 1, text):
                self.put("!", "pre", True, False)
                self.i += 1
                return True
            if text not in self.keys() or not self.kind_of(self.i + n, text) or lang == "java" and w == "string" and words[self.i + 1:self.i + 2] in ([], ["builder"], ["buffer"], ["comma"], ["utils"]):
                return False
            text = "String" if lang == "java" and w == "string" else text
            self.once = "yes" if text in TYPES and not (text == "type" and lang not in ("ts", "rust", "go")) else ""
        if self.kind in ("", "line") or self.out[-1][0] == "}":
            self.begun = text
        if text == "import" and self.begun == "from" and self.kind == "dot":
            self.out[-1][2] = True              # "from . import x"
        self.asks = self.asks and text not in ("else", "for") or text in ASKS
        self.put(text, "key", True, True)
        self.i += n
        return True

    def kind_of(self, j, key):
        """Is it the word of the language here? "return code equals five" and "class dot name" begin with a name."""
        words = self.words
        if j >= len(words):
            return True
        m = mark(words, j)
        if m and m[1] in ("eq", "dot", "same", "differs") and m[0] != "..." and not (key in ("from", "import") and m[0] in (".", "..")):
            return False
        if key == "new" and self.words[self.i - 1:self.i] not in (["throw"], ["raise"]):       # "new item" is a name, unless something is made: new Item(
            after = next((mark(words, k) for k in range(j, len(words)) if mark(words, k)), None)
            return bool(after and after[0] in ("(", "()", "<", "{", ".", "["))
        if key in DECLARES or key == "not" and self.asks or key == "return" and len(words[j]) == 1:
            return True
        while j < len(words) and not (m := self.meant(j, True)):
            if words[j] in self.keys() or words[j] in ("newline", "underscore"):
                return True
            j += 1
        return not (m and m[1] == "eq" and m[0] == "=")

    # marks
    def meant(self, j, full, said=False):
        """The mark at j, unless the word is only a word here. full: something stands in front of it."""
        words, m = self.words, mark(self.words, j)
        if not m:
            return None
        text, kind, n = m
        weak, alone, nxt = tuple(words[j:j + n]) in WEAK, len(words) == n, j + n < len(words) and words[j + n] != "newline"
        if not weak or alone:
            return m
        behind = nxt and (not (after := mark(words, j + n)) or after[1] in ("open", "pre", "sign", "both") or bool(quoted(words, j + n)))
        if said:                                # in a name that he asked for only "count minus one" at its end is a sum
            return m if text in "+-*" and full and nxt and (v := number(words, j + n)) and (j + n + v[1] >= len(words) or mark(words, j + n + v[1])) else None
        if kind == "hash":
            return m if nxt and words[j + 1] not in HASHED and not after and not full else None
        if text == "@":
            return m if not self.out and nxt and self.lang in ("python", "ts", "java") else None
        if text == "$":
            return m if self.lang in ("js", "ts") and nxt and words[j + 1] != "amount" else None
        if text in ("=", "()", "->", "=>"):
            return m
        if not behind or text in NEEDS and not full and not (text == "*" and self.lang not in ("js", "ts", "cs", "java") and words[j] != "times"):
            return m if self.lang == "sql" and text == "*" else None
        return m

    def sign(self):
        m = self.meant(self.i, self.full)
        if not m or self.kind == "dot" and (m[1] == "eq" or tuple(self.words[self.i:self.i + m[2]]) in WEAK and m[0] not in "/*"):         # "dot hash" and "name dot equals", but "dot slash"
            return False
        text, kind, n, lang, full = *m, self.lang, self.full
        js = lang in ("js", "ts")
        if text == "#" and lang == "python" and self.i + n < len(self.words) or text == "//" and lang in CURLY and self.i + n < len(self.words) or text == "--" and lang == "sql":
            return self.comment(text, n)
        self.i += n
        self.once = "" if kind not in ("open",) else self.once
        if lang == "sql" and text == "*" and (not full or self.kind == "dot"):
            self.put("*", "word", self.kind != "dot")
        elif kind == "open":
            call = text in "([<" and (full and not (lang == "sql" and self.out[-2:-1] and self.out[-2][0].endswith("INTO")) or self.kind == "dot" or self.kind == "key" and self.out[-1][0] in (TIGHT | SIMPLE if text != "<" else TIGHT) or self.out and self.out[-1][0] == "!" and lang == "rust")
            self.stack.append(text + ("!" if call else "?" if self.kind == "key" and self.out[-1][0] in HEADS else ""))
            self.put(text, "open", not call, text == "{" and lang in ("js", "ts", "cs", "rust", "java") and self.kind != "pre")
        elif kind == "close":
            had = next((x for x in reversed(self.out) if x[3] in ("open", "close")), None)
            wide = text == "}" and had is not None and self.kind != "open" and next((x[2] for x in self.opened()), False)
            was = self.stack.pop() if self.stack else ""
            self.asks = self.asks and not (js or lang in ("cs", "java", "c")) or self.asks and bool(self.stack)
            self.put(text, "head" if was == "(?" and lang in CURLY else "close", wide)        # behind "if (x)" something new begins
        elif kind == "both":
            self.put(text, "close", not (full and text != "{}" or self.kind == "dot" or self.kind == "key" and text != "{}" and self.out[-1][0] in TIGHT | SIMPLE))
        elif kind == "eq":
            if lang == "python" and self.stack[-1:] == ["(!"]:
                self.put("=", "op", False, False)
            elif self.asks and lang != "sql":
                self.put("===" if js else "==", "op")
            else:
                self.put("=", "op")
        elif kind in ("same", "differs"):
            self.put({"sql": dict(same="=", differs="<>")[kind]}.get(lang, text + "=" * js), "op")
        elif kind == "arrow":
            text = {"js": "=>", "ts": "=>", "cs": "=>", "go": "<-"}.get(lang, text)
            self.put(text, "op", lang != "c", lang != "c") if lang != "go" or full else self.put(text, "pre", True, False)
        elif kind == "dot":
            self.put(text, "dot", not full and self.kind != "dot", False) if text or self.out else None
        elif kind in ("post", "colon", "ask"):
            nxt = mark(self.words, self.i)
            if kind == "colon" and self.choice or kind == "ask" and lang != "rust" and self.i < len(self.words) and not (nxt and nxt[1] in ("colon", "close", "post", "dot")):
                self.choice += 1 if kind == "ask" else -1
                self.put(text, "op")
            else:
                self.put(text, "after" if kind == "ask" else "post", False, not (kind == "colon" and self.stack[-1:] == ["[!"]))
            self.asks = self.asks and not (text in ":;" and not self.stack)
        elif kind == "step":
            after = self.i < len(self.words) and not mark(self.words, self.i)
            self.put(text, "pre" if after and not full else "after", not full, not (after and not full))
        elif text == "!" and lang == "rust" and self.kind == "word" and (nxt := mark(self.words, self.i)) and nxt[1] in ("open", "both"):       # vec![1, 2]
            self.put("!", "dot", False, False)
        elif kind in ("pre", "hash", "spread") or kind == "sign" and not full:
            self.put(text, "pre", True, False)
        else:
            self.put(text, "op")
        if text == "{":
            self.asks = False
        return True

    def opened(self):
        """The bracket that is closed now, as it was written."""
        deep = 0
        for bit in reversed(self.out):
            deep += (bit[3] == "close" and len(bit[0]) == 1) - (bit[3] == "open")
            if deep < 0:
                return [bit]
        return []

    # values
    def sound(self):
        """"x equals for": where a value has to come and nothing follows, it was a number."""
        w = self.words[self.i]
        if w not in SOUNDS or self.full or self.kind not in ("op", "open", "post", "pre") or self.i + 1 < len(self.words) and not (self.meant(self.i + 1, True) or self.words[self.i + 1] == "newline"):
            return False
        self.put(SOUNDS[w], "num")
        self.i += 1
        return True

    def value(self):
        if self.words[self.i] == "point" and not self.full and self.kind not in ("", "line", "dot") and (n := number(self.words, self.i + 1)) and re.fullmatch(r"\d+", n[0]):          # "x equals point five"
            self.put("0." + n[0], "num")
            self.i += 1 + n[1]
            return True
        prefix = self.words[self.i] == "negative" and self.i + 1 < len(self.words)
        n = number(self.words, self.i + prefix)
        if not n:
            return False
        end = self.i + prefix + n[1]
        if self.lang == "css" and self.words[end:end + 1] and self.words[end] in SIZES and self.kind != "word":
            self.put("-" * prefix + n[0] + SIZES[self.words[end]], "num", self.kind != "sign")
            self.i = end + 1
            return True
        if not prefix and "." not in n[0] and end < len(self.words) and not self.stops(end) and self.words[end] not in self.keys() and not (self.lang == "css" and self.kind != "word"):
            return False                        # "two factor" is a name
        self.put("-" * prefix + n[0], "num", self.kind != "under")
        self.i = end
        return True


VERBS = "get set new remove add copy move rename clear test start stop restart wait write read out select where sort group measure import export invoke install uninstall update enable disable format resolve join split compare".split()
VERBS = {**{(v,): v.title() for v in VERBS}, ("for", "each"): "ForEach", ("foreach",): "ForEach", ("convert", "to"): "ConvertTo", ("convert", "from"): "ConvertFrom"}
NOUNS = {tuple(x.split()): "".join(w.title() for w in x.split()) for x in ("child item|item|item property|content|location|process|service|host|output|error|warning|object|module|variable|command|help|member|date|history|string|null|path|expression|"
         "job|random|unique|computer info|execution policy|package|alias|sleep|table|list|event log|acl|credential|file|command").split("|")} | {("web", "request"): "WebRequest", ("rest", "method"): "RestMethod", ("csv",): "Csv", ("json",): "Json", ("childitem",): "ChildItem"}


def cmdlet(words, i):
    """"get dash child item" is Get-ChildItem: (the command, how many words). Only those everybody has: "sort dash n" is another program."""
    for v in (2, 1):
        if (verb := VERBS.get(tuple(words[i:i + v]))) and words[i + v:i + v + 1] in (["dash"], ["hyphen"]):
            for n in (2, 1):
                if noun := NOUNS.get(tuple(words[i + v + 1:i + v + 1 + n])):
                    return f"{verb}-{noun}", v + 1 + n
    return None


def shell(pairs):
    """A line for a terminal: words with spaces between them, and what sticks to what. "git commit dash m string first try end string"."""
    words, out, i, flag, first = [w for w, _ in pairs], "", 0, False, True
    glue = True                                 # the next thing stands without a space
    ENV = {"home", "path", "user", "pwd", "shell", "editor"}

    def put(text, before=True, after=True):
        nonlocal out, glue
        out += (" " if before and not glue else "") + text
        glue = not after
    while i < len(words):
        w, nxt = words[i], words[i + 1] if i + 1 < len(words) else ""
        q, c, m = quoted(words, i), cue(words, i, False) or (cue(words, i, True) if w in ("snake", "kebab", "camel", "pascal") and nxt else None), mark(words, i)
        if first and (known := cmdlet(words, i)):
            put(known[0])
            i, first, flag = i + known[1], False, False
        elif q:
            put(string(pairs[q[1]:q[2]], q[0] if q[0] != "f" else "", ""))
            i, flag = q[3], False
        elif c:
            end = next((j for j in range(i + c[1] + 1, len(words)) if mark(words, j) or words[j] == "newline" or quoted(words, j)), len(words))
            put(named([number([x], 0)[0] if number([x], 0) else x for x in words[i + c[1]:end]], c[0]))
            i, first = end, False
        elif w in ("newline", "indent"):
            put("\n" if w == "newline" else "    ", False, False)
            i, first, flag = i + 1, True, False
        elif w == "space":
            out, glue, i = out + " ", True, i + 1
        elif w == "spell" and (got := spelled(words, i + 1))[1]:
            put(got[0])
            i += 1 + got[1]
        elif w in ("capital", "cap") and len(nxt) == 1:
            put(nxt.upper())
            i, first = i + 2, False
        elif w == "underscore":
            put("_", False, False)
            i += 1
        elif m and m[0] in ("-", "--"):
            behind = i + m[2]
            long = behind < len(words) and len(words[behind]) > 1
            joins = m[0] == "-" and flag and long and len(words[behind]) > 2          # --dry-run, but --rm -it
            put(m[0], not joins, m[0] == "--" and (behind >= len(words) or bool(mark(words, behind))))         # "git add -- ."
            i, flag = behind, joins or m[0] == "--"
            if m[0] == "-" and not long:         # "dash l a" is -la, "dash capital r" is -R
                got, n = "", 0
                while behind + n < len(words) and (big := words[behind + n] in ("capital", "cap")) | (len(words[behind + n]) == 1 and words[behind + n].isalpha()):
                    if big and len((words[behind + n + 1:behind + n + 2] or [""])[0]) != 1:
                        break
                    got, n = got + (words[behind + n + 1].upper() if big else words[behind + n]), n + 1 + big
                put(got, False)
                i += n
        elif m and m[0] in "~^" and out.endswith("HEAD"):         # HEAD~1
            put(m[0], False, False)
            i += m[2]
        elif words[i:i + 2] == ["one", "line"] and out.endswith(" --"):
            put("oneline")
            i, flag = i + 2, False
        elif w == "plus" and len(nxt) == 1:       # chmod +x
            put("+", True, False)
            i += 1
        elif m and m[0] in (".", "..", "//", "...", "/", "\\", "~", ":", "::", "@", "$", "=", "#", "*", ",") and not (m[0] in "@" and w == "at" and m[2] == 1):
            text, own = m[0], first or bool(re.search(r"(?:^|[|;&] ?)(?:\w+)$", out)) and (out.split() or [""])[-1] in COMMANDS
            i += m[2]
            own = own or bool(re.search(r"(?:^|[|;&] ?)[A-Z]\w+-[A-Z]\w+$", out)) or bool(re.search(r" --?[\w-]+$", out)) and (text in ("/", "..") or text == "." and bool(after := mark(words, i)) and after[0] == "/")         # "rm -rf ./build": behind a flag a path begins
            last = i >= len(words) or words[i] in ("pipe", "semicolon", "newline", "and", "ampersand", "double", "greater")
            if text == "@" and not first and not re.search(r"(?:^| )(?:install|add|i|remove|uninstall|update|npx|-\w+)$", out):         # me@host, but npm install @types/node
                put("@", False, False)
            elif text in "$@#*" or text == "." and last or text in (".", "..") and own or text == "/" and own or text == "~":
                put(text, True, text in ".*" and last)
            else:
                put(text, False, text == "," or text == ".." and last)
            flag = False
            if text == "$" and i < len(words) and words[i] in ENV:
                put(words[i].upper(), False)
                i += 1
        elif m and not (tuple(words[i:i + m[2]]) in WEAK and w not in ("pipe", "ampersand", "bang")):
            text, kind = m[0], m[1]
            put(text, kind not in ("close", "post", "dot"), kind not in ("open", "pre", "dot"))
            i, first, flag = i + m[2], text in ("|", "&&", "||", ";"), False
            if not first:
                continue
        else:
            n = number(words[:i + 1] if out.endswith("kill -") else words, i)         # kill -9 1234
            raw, joined = pairs[i][1].replace("\0", ""), pairs[i][1][:2] == "\0-"            # joined: "Get-ChildItem", "my-app" came in one piece
            text = "git" if first and w in ("get", "git") and nxt in GIT else n[0] if n else re.sub(r"[,.?!;:]+$", "", "HEAD" if w == "head" and re.search(r"(?:^|[|&;] ?)git [^|&;]*$", out) else raw if "_" in raw or raw.startswith("HEAD") or re.search(r"[a-z][A-Z]", raw) or raw[:1] == "/" else raw.casefold())
            put("-" + text.lstrip("-") if joined else text, not joined)
            i, first = i + (n[1] if n else 1), False
    return out.strip(" ") if not out.startswith("    ") else out


def convert(text, lang="", case=""):
    """What was said, as code. lang: python, js, ts, cs, java, go, rust, c, sql, shell or nothing. case: write all of it as one name in this way."""
    pairs = heard(text if case else written(str(text), lang))
    if lang == "css":                           # a dash between two words is part of the name: margin-top
        pairs = [x for n, x in enumerate(pairs) if not (x[0] in ("dash", "hyphen") and 0 < n < len(pairs) - 1 and all(y.isalpha() and y not in ("dash", "hyphen") and y not in ONES and y not in TENS and not mark([y], 0) for y in (pairs[n - 1][0], pairs[n + 1][0])))]
    words = [w for w, _ in pairs]
    if case:
        case = " ".join(str(case).casefold().replace("-", " ").replace("_", " ").split()).removesuffix(" case").removesuffix("case")
        if case not in CASED and case != "no spaces":
            raise ValueError(f"there is no {case[:30]} case")
        if not cue(words, 0, True):
            words = [*(CASED[case] if case in CASED else "flat").split(), "case", *words]
            pairs = [(w, w) for w in words[:2]] + pairs
    if not words:
        return ""
    if " ".join(words) in ("backtick", "underscore", "quote", "single quote"):         # by itself it is the mark
        return {"backtick": "`", "underscore": "_", "quote": '"', "single quote": "'"}[" ".join(words)]
    if lang == "shell" and not case:
        c = cue(words, 0, False)
        return shell(pairs) if not c else Line(pairs, "", "").read()
    return Line(pairs, lang, "").read()
