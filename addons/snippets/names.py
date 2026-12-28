"""From what is said to what stands in code: names, simple values, types and conditions, each the way the language writes them.

He says "parse config", and it is parse_config in Python, parseConfig in JavaScript and ParseConfig in C#. No model decides that, so it is the same every time.
"""
import json
import re
import unicodedata

ENDS = {x: lang for lang, all_ in dict(
    python="py pyw pyi ipynb", javascript="js mjs cjs jsx", typescript="ts mts cts tsx", csharp="cs csx", go="go", rust="rs", java="java", c="c h", cpp="cpp cc cxx hpp hh hxx",
    html="html htm xhtml", css="css scss less", sql="sql", powershell="ps1 psm1", bash="sh bash").items() for x in all_.split()}
SPOKEN = dict(python="Python", javascript="JavaScript", typescript="TypeScript", csharp="C#", go="Go", rust="Rust", java="Java", c="C", cpp="C++", html="HTML", css="CSS", sql="SQL", powershell="PowerShell", bash="Bash")
ALSO = {"py": "python", "js": "javascript", "java script": "javascript", "node": "javascript", "jsx": "javascript", "ts": "typescript", "type script": "typescript", "tsx": "typescript", "c#": "csharp", "c sharp": "csharp", "see sharp": "csharp",
        "cs": "csharp", "golang": "go", "go lang": "go", "rs": "rust", "c++": "cpp", "c plus plus": "cpp", "power shell": "powershell", "pwsh": "powershell", "ps1": "powershell", "shell": "bash", "sh": "bash", "shell script": "bash"}
UNIT = dict(javascript="  ", typescript="  ", html="  ", css="  ", go="\t")            # everywhere else four spaces
# How a language writes a function, a variable, a type and a field. Go: a field that others can see begins with a capital.
STYLE = dict(python="snake snake pascal snake", javascript="camel camel pascal camel", typescript="camel camel pascal camel", csharp="pascal camel pascal pascal", go="camel camel pascal pascal", rust="snake snake pascal snake",
             java="camel camel pascal camel", c="snake snake pascal snake", cpp="snake snake pascal snake", html="kebab kebab kebab kebab", css="kebab kebab kebab kebab", sql="snake snake snake snake", powershell="verb camel pascal pascal", bash="snake snake snake snake")
C_WORDS = "auto break case char const continue default do double else enum extern float for goto if inline int long register restrict return short signed sizeof static struct switch typedef union unsigned void volatile while bool true false"
RESERVED = {k: set(v.split()) for k, v in dict(
    python="False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield self",
    javascript="await break case catch class const continue debugger default delete do else enum export extends false finally for function if implements import in instanceof interface let new null package private protected public return static super switch this throw true try typeof var void while with yield arguments eval undefined",
    csharp="abstract as base bool break byte case catch char checked class const continue decimal default delegate do double else enum event explicit extern false finally fixed float for foreach goto if implicit in int interface internal is lock long namespace new null object operator out override params private protected public readonly ref return sbyte sealed short sizeof stackalloc static string struct switch this throw true try typeof uint ulong unchecked unsafe ushort using virtual void volatile while",
    go="break case chan const continue default defer else fallthrough for func go goto if import interface map package range return select struct switch type var nil true false error string int bool len any",
    rust="as async await break const continue crate dyn else enum extern false fn for gen if impl in let loop match mod move mut pub ref return self Self static struct super trait true try type unsafe use where while abstract become box do final macro override priv typeof unsized virtual yield",
    java="abstract assert boolean break byte case catch char class const continue default do double else enum extends final finally float for goto if implements import instanceof int interface long native new package private protected public return short static strictfp super switch synchronized this throw throws transient try void volatile while true false null",
    c=C_WORDS, cpp=C_WORDS + " and and_eq asm bitand bitor catch class compl concept const_cast constexpr co_await co_return co_yield decltype delete dynamic_cast explicit export false friend mutable namespace new noexcept not not_eq nullptr operator or or_eq private protected public reinterpret_cast requires static_assert static_cast template this thread_local throw true try typeid typename using virtual wchar_t xor xor_eq",
    sql="all alter and as asc between by case check column constraint create cross date default delete desc distinct drop else end except exists false foreign from full grant group having in index inner insert into is join key left like limit not null offset on or order outer primary references right select set table then to true union unique update user using values view when where with",
    powershell="args error false foreach home host input matches null pid profile psitem pwd this true",       # variables PowerShell keeps for itself; as names of functions with a dash nothing is in the way
    bash="if then else elif fi for while until do done case esac function in select time test echo set unset export read local return exit cd eval exec source shift trap wait kill type alias let declare printf true false").items()}
RESERVED["typescript"] = RESERVED["javascript"] | set("any boolean number string symbol type never unknown object".split())
NUMBERS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())} | dict(twenty=20, thirty=30, forty=40, fifty=50, sixty=60, hundred=100, thousand=1000)
CODE = re.compile(r"[^\w\s.']")                  # with one of these in it, it is code already and stays as it is
LONG = 300


def clean(text, lines=False):
    """Without what nobody can see: control characters, and the marks that turn the reading direction and make code look like other code."""
    text = str(text).replace("\r\n", "\n").replace("\r", "\n").replace("\u2028", "\n").replace("\u2029", "\n")
    text = "".join(c for c in text if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cf", "Cs"))
    return text if lines else " ".join(text.split())


def line(text, what="that"):
    """A bit of code that has to fit on one line."""
    text = clean(text)
    if len(text) > LONG:
        raise RuntimeError(f"{what} is too long for one line of code")
    return text


def language(said):
    """The language he names, or nothing."""
    said = clean(said or "").casefold().strip(". ")
    return said if said in SPOKEN else ALSO.get(said) or next((k for k, v in SPOKEN.items() if v.casefold() == said), None)


# The add-on code writes names as well, and the same words have to give the same name there: its number() and together() are these. An add-on cannot use another one's files.
ONES = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
WORDY = {str(n): w for w, n in ONES.items()}


def number(words, i):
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
            elif w in ONES and last in ("ones", "tens") or w in TENS and last in ("ones", "tens"):       # "one two three", "nineteen eighty four", "eighty eighty"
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


def together(words):
    """Numbers as digits, and "u r l" as one word."""
    out, run, i = [], "", 0
    while i < len(words):
        if n := number(words, i):
            out, run, i = [*out, *[run] * bool(run), n[0].replace(".", "_")], "", i + n[1]
        elif len(words[i]) == 1 and words[i].isalpha():
            run, i = run + words[i], i + 1
        else:
            out, run, i = [*out, *[run] * bool(run), words[i]], "", i + 1
    return out + [run] * bool(run)


def parts(text):
    """The words of a name, also of one that is written as code already: parseConfig is "parse config"."""
    text = unicodedata.normalize("NFC", clean(text)).replace("'", "").replace("\u2019", "")
    text = re.sub(r"\b[A-Z]{2,}s\b", lambda m: m[0].lower(), text)          # URLs
    text = re.sub(r"(?<=[^\W\d_])(?=[^\W\d_])(?:(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z]))", " ", text)
    return together(re.sub(r"(?<!\d)\.|\.(?!\d)|[^\w.]+|_", " ", text).lower().split())


def name(text, lang, kind="var", notes=None, old=False):
    """An identifier. kind: fn, var, type or field. old: it is there already, so one that he or the planner spelled as code stays as it is spelled."""
    text = clean(text)
    if old and re.fullmatch(r"[^\W\d]\w*", text) and (re.search(r"[a-z][A-Z]|_", text) or text[0].isupper()) and text not in RESERVED.get(lang, ()):
        return text
    dunder = lang == "python" and re.fullmatch(r"(?:dunder |__)(\w[\w ]*?)(?:__)?", text)
    words = parts(dunder[1] if dunder else text)
    if lang in ("c", "cpp", "sql", "bash", "powershell", "css", "html"):              # these do not take every letter there is
        words = [w for w in (re.sub(r"[^a-z0-9_]", "", unicodedata.normalize("NFKD", w.replace("ß", "ss"))) for w in words) if w]
    if not words:
        raise RuntimeError("that needs a name with letters in it, so say what it should be called")
    if len(words) > 1 and words[0] in WORDY:    # no name begins with a digit: "2 factor" is twoFactor
        words[0] = WORDY[words[0]]
    if len(words) > 8 or len("".join(words)) > 60:
        raise RuntimeError("that name is too long. Say a shorter one")
    way = STYLE[lang].split()[dict(fn=0, var=1, type=2, field=3)[kind]]
    big = [w[0].upper() + w[1:] for w in words]
    out = {"snake": "_".join(words) if len(words) != 2 or len(words[0]) > 1 or not words[1].isdigit() else "".join(words), "kebab": "-".join(words), "pascal": "".join(big), "camel": words[0] + "".join(big[1:]), "verb": big[0] + "-" * (len(big) > 1) + "".join(big[1:])}[way]
    if dunder:
        return f"__{out}__"
    if out[0].isdigit():
        out = "_" + out
    taken = RESERVED.get(lang, ())
    if (out.casefold() if lang in ("sql", "powershell") else out) in taken and not (lang == "powershell" and kind in ("fn", "type", "field")):
        if notes is not None:
            notes.append(f"{out} means something else in {SPOKEN[lang]}, so I wrote {out} with an underscore")
        out += "_"
    return out


# ---- values -----------------------------------------------------------------------
def quote(text, lang, more=""):
    """A text in quotes. What it holds stays text: in Bash and PowerShell a dollar sign would call something."""
    text = clean(text)
    if lang == "sql":
        return "'" + text.replace("'", "''") + "'"
    if lang == "bash":
        return '"' + re.sub(rf'([\\"$`{more}])', r"\\\1", text) + '"'
    if lang == "powershell":
        return '"' + re.sub(r'([`"$\u201c-\u201e])', r"`\1", text) + '"'
    return json.dumps(text, ensure_ascii=False)


SAME = dict(true="python:True powershell:$true sql:TRUE", false="python:False powershell:$false sql:FALSE", none="python:None csharp:null java:null javascript:null typescript:null go:nil rust:None c:NULL cpp:nullptr powershell:$null sql:NULL bash:")
SAME = {k: dict(x.split(":") for x in v.split()) for k, v in SAME.items()}
EMPTY = dict(list=dict(python="[]", javascript="[]", typescript="[]", powershell="@()", cpp="{}", csharp="null"), dict=dict(python="{}", javascript="{}", typescript="{}", powershell="@{}", cpp="{}", csharp="null"))


def plain_kind(value):
    """What sort of simple value this is, and the value: ("bool", True), ("int", 5), ("none", None), ("list", []), ("str", "utf-8")."""
    if value is None:
        return "none", None
    if isinstance(value, bool):
        return "bool", value
    if isinstance(value, (list, dict)):
        if value:
            raise RuntimeError("as a value I can only write a word, a number, true, false, nothing or an empty list")
        return ("list", []) if isinstance(value, list) else ("dict", {})
    if isinstance(value, (int, float)):
        return ("int" if isinstance(value, int) else "float"), value
    text = clean(value)
    said = text.casefold()
    if said in ("true", "false"):
        return "bool", said == "true"
    if said in ("none", "null", "nil", "nothing"):
        return "none", None
    if said in ("[]", "empty list", "an empty list", "empty array"):
        return "list", []
    if said in ("{}", "empty dict", "an empty dict", "empty dictionary", "empty object", "empty map"):
        return "dict", {}
    if said in ("empty string", "an empty string", "empty text", '""', "''"):
        return "str", ""
    if said in NUMBERS:
        return "int", NUMBERS[said]
    if re.fullmatch(r"-?(?:0|[1-9]\d{0,17})", said):
        return "int", int(said)
    if re.fullmatch(r"-?(?:0|[1-9]\d{0,17})\.\d{1,17}", said):
        return "float", float(said)
    m = re.fullmatch(r"(['\"])(.*)\1", text)
    return "str", m[2] if m else text


def literal(value, lang, more=""):
    kind, value = plain_kind(value)
    if kind in ("bool", "none"):
        word = "none" if value is None else str(value).casefold()
        return SAME[word].get(lang, word)
    if kind in EMPTY:
        return EMPTY[kind].get(lang, "")
    return quote(value, lang, more) if kind == "str" else format(value, "f").rstrip("0") if kind == "float" and "e" in repr(value) else repr(value)


def path(text, lang):
    """Something that is there already: "user id", "user dot name", config.retries."""
    bits = [b for b in re.split(r"\s*\.\s*|\s+dot\s+", clean(text)) if b]
    out = [name(b, lang, "field" if n else "var", old=True) for n, b in enumerate(bits)]
    if not out:
        raise RuntimeError("say what it is called")
    if out[0].rstrip("_") in ("self", "this") and len(out) > 1:
        out[0] = {"python": "self", "rust": "self"}.get(lang, "this")
    joined = ".".join(out)
    return "$" + joined if lang == "powershell" else f"${{{'_'.join(out)}}}" if lang == "bash" and len(out) > 1 else f"${joined}" if lang == "bash" else joined


def thing(text, lang, what="that"):
    """A value or a name in the middle of code. Code stays as it is."""
    if not isinstance(text, str):
        return literal(text, lang)
    text = line(text, what)
    if not text:
        raise RuntimeError(f"say {what}")
    if CODE.search(text) or "'" in text and re.fullmatch(r"'.*'", text):
        return text
    return literal(text, lang) if plain_kind(text)[0] != "str" or not re.search(r"[^\W\d]", text) else path(text, lang)


# ---- conditions -------------------------------------------------------------------
IS, NOT = r"(?:is|are)", r"(?:is not|isn't|are not|aren't)"
SAYS = [(re.compile(rf"(.+?) (?:{p}) (.+)"), op) for p, op in ((r"(?:is )?(?:greater|bigger|more|larger) than or equal to|is at least", ">="), (r"(?:is )?(?:less|smaller|fewer) than or equal to|is at most", "<="),
        (r"(?:is )?(?:greater|bigger|more|larger) than|is (?:above|over)", ">"), (r"(?:is )?(?:less|smaller|fewer) than|is (?:below|under)", "<"), (r"is not equal to|does not equal|doesn't equal|isn't|is not|not equals?", "!="), (r"is equal to|equals?(?: to)?|is", "=="))]
WITHIN = re.compile(rf"(.+?) (?:(?P<no>{NOT}|not)|{IS}) between (.+?) and (.+)")
HOLDS = [(re.compile(rf"(.+?) (?:{yes}|(?P<no>{no}))(?: (.+))?"), what) for what, yes, no in (
    ("empty", rf"{IS} empty", rf"{NOT} empty"), ("contains", "contains?|includes?", "(?:does not|doesn't|do not|don't) (?:contain|include)"), ("starts", "starts? with|begins? with", "(?:does not|doesn't) (?:start|begin) with"),
    ("ends", "ends? with", "(?:does not|doesn't) end with"), ("in", rf"{IS} in|in", rf"{NOT} in|not in"))]
HOW = dict(         # with {a} and {b}. What a language has no one sure way for is not here
    empty=dict(python="not {a}", javascript="{a}.length === 0", typescript="{a}.length === 0", java="{a}.isEmpty()", csharp="!{a}.Any()", go="len({a}) == 0", rust="{a}.is_empty()", cpp="{a}.empty()", powershell="-not {a}", sql="{a} = ''", bash='-z "{a}"'),
    full=dict(python="{a}", javascript="{a}.length > 0", typescript="{a}.length > 0", java="!{a}.isEmpty()", csharp="{a}.Any()", go="len({a}) > 0", rust="!{a}.is_empty()", cpp="!{a}.empty()", powershell="{a}", sql="{a} <> ''", bash='-n "{a}"'),
    contains=dict(python="{b} in {a}", javascript="{a}.includes({b})", typescript="{a}.includes({b})", java="{a}.contains({b})", csharp="{a}.Contains({b})", rust="{a}.contains(&{b})", powershell="{a} -contains {b}"),
    starts=dict(python="{a}.startswith({b})", javascript="{a}.startsWith({b})", typescript="{a}.startsWith({b})", java="{a}.startsWith({b})", csharp="{a}.StartsWith({b})", go="strings.HasPrefix({a}, {b})", powershell="{a}.StartsWith({b})"),
    ends=dict(python="{a}.endswith({b})", javascript="{a}.endsWith({b})", typescript="{a}.endsWith({b})", java="{a}.endsWith({b})", csharp="{a}.EndsWith({b})", go="strings.HasSuffix({a}, {b})", powershell="{a}.EndsWith({b})"))
UNSURE = re.compile(r"\b(?:between|contains?|includes?|empty|than|equals?|starts?|begins?|ends?|with|match(?:es)?|either|neither|nor|least|most|divisible|multiple|exists?)\b|(?<=\w )in(?= )|(?<=\w )(?:is|are|isn't|aren't|not|doesn't|don't)\b|\b(?:isn't|aren't|not|doesn't|don't)(?= )")
OPS = dict(powershell={"==": "-eq", "!=": "-ne", ">": "-gt", "<": "-lt", ">=": "-ge", "<=": "-le"}, sql={"==": "=", "!=": "<>"}, javascript={"==": "===", "!=": "!=="}, typescript={"==": "===", "!=": "!=="})
BASH = {">": "-gt", "<": "-lt", ">=": "-ge", "<=": "-le"}
JOIN = dict(python=("and", "or", "not "), sql=("AND", "OR", "NOT "), powershell=("-and", "-or", "-not "))


def condition(text, lang):
    """ "count is greater than five and user is not none". What is code already stays as it is."""
    if isinstance(text, bool):
        return "[[ true ]]" if lang == "bash" and text else literal(text, lang)
    text = line(text or "condition", "the condition")
    if re.search(r"[^\w\s.']", text):
        return f"[[ {text} ]]" if lang == "bash" and not re.match(r"[\[(!]|test\b", text) else text
    both, either, no = JOIN.get(lang, ("&&", "||", "!"))
    # comparisons with an "or" or an "and" in them come first, or the text would be cut in the middle of one
    text = re.sub(r"\bis (greater|bigger|more|larger|less|smaller|fewer) or equal(?: to| than)?\b", r"is \1 than or equal to", text)
    text = re.sub(r"(?:\bis )?\b(greater|bigger|more|larger|less|smaller|fewer) than or equals?(?: to)?\b", lambda m: "is at least" if m[1] in ("greater", "bigger", "more", "larger") else "is at most", text)
    text = re.sub(r"\bbetween (.+?) and\b", "between \\1 \0", text)
    ors = [re.split(r"\s+and\s+", y) for y in re.split(r"\s+or\s+", text)]
    if any(plain_kind(x)[0] != "str" and not isinstance(plain_kind(x)[1], bool) for y in ors for x in y if len(ors) + len(y) > 2):          # "x is 5 or 6"
        raise RuntimeError("say what each value is compared with, such as x is 5 or x is 6")
    ors = [[one(x.replace("\0", "and"), lang, no) for x in y] for y in ors]
    out = f" {either} ".join(f" {both} ".join(x) for x in ors)
    return f"[[ {out} ]]" if lang == "bash" else out


def side(text, lang):
    """What stands on one side of a comparison. A name with a word in it that compares was not understood, and code of it would run and be wrong."""
    text = re.sub(r"^(?:the|my) (?=\w)", "", text)
    if " " in text and UNSURE.search(text) or text in ("even", "odd", "positive", "negative"):
        raise RuntimeError(f'I do not know how to write "{text[:60]}" as a condition. Say it with is, is at least, is less than, or as code')
    return thing(text, lang)


def compare(left, op, right, lang):
    if lang == "bash":
        return f'"{left}" {BASH.get(op, op)} {right if right[0] == chr(34) or right[0].isdigit() else chr(34) + right + chr(34)}'
    return f"{left} {OPS.get(lang, {}).get(op, op)} {right}"


def one(text, lang, no):
    if m := re.fullmatch(r"not (.+)", text):
        rest = one(m[1], lang, no)
        if lang == "bash" and rest.startswith("-n ") and rest.count(" ") == 1:
            return "-z" + rest[2:]
        return f"! ( {rest} )" if lang == "bash" else no + (rest if re.fullmatch(r"[\w.$]+", rest) else f"({rest})")
    if m := WITHIN.fullmatch(text):
        value, low, high = side(m[1], lang), side(m[3], lang), side(m[4], lang)
        if lang in ("python", "sql"):
            out = f"{low} <= {value} <= {high}" if lang == "python" else f"{value} {'NOT ' * bool(m['no'])}BETWEEN {low} AND {high}"
            return f"not {out}" if m["no"] and lang == "python" else out
        both, either, _ = JOIN.get(lang, ("&&", "||", "!"))
        return f"({compare(value, '<', low, lang)} {either} {compare(value, '>', high, lang)})" if m["no"] else f"({compare(value, '>=', low, lang)} {both} {compare(value, '<=', high, lang)})"
    for rule, what in HOLDS:
        if (m := rule.fullmatch(text)) and bool(m[3]) == (what != "empty"):
            a, b = side(m[1], lang), side(m[3], lang) if m[3] else ""
            if what == "in" and lang == "sql":
                return f"{a} {'NOT ' * bool(m['no'])}IN ({b})"
            if what == "in":
                what, a, b = "contains", b, a
            how = HOW["full" if what == "empty" and m["no"] else what].get(lang)
            if not how:
                raise RuntimeError(f"{SPOKEN[lang]} has more than one way to write that, and it depends on what {a} is. Say it as code")
            out = how.format(a=a, b=b)
            if not m["no"] or what == "empty":
                return out
            return f"{b} not in {a}" if lang == "python" and what == "contains" else f"{a} -notcontains {b}" if lang == "powershell" and what == "contains" else f"{no}{out}"
    for rule, op in SAYS:
        if m := rule.fullmatch(text):
            left, right = side(m[1], lang), side(m[2], lang)
            if plain_kind(m[2])[0] == "none" and op in ("==", "!="):
                if lang == "bash":
                    return f'{"-z" if op == "==" else "-n"} "{left}"'
                if lang in ("python", "sql"):
                    return f"{left} {('is' if op == '==' else 'is not') if lang == 'python' else 'IS' if op == '==' else 'IS NOT'} {right}"
                if lang == "rust":
                    return f"{left}.is_{'none' if op == '==' else 'some'}()"
            return compare(left, op, right, lang)
    return f'-n "{side(text, lang)}"' if lang == "bash" else side(text, lang)


# ---- types ------------------------------------------------------------------------
KINDS = {x: k for k, all_ in dict(str="string str text strings texts", int="int integer number whole number ints integers numbers", float="float double decimal floats", bool="bool boolean booleans", dict="dict dictionary map hash object hashmap dicts dictionaries maps objects record",
                                  list="list array vector lists arrays", none="none nothing void null nil", any="any anything", date="date datetime time dates").items() for x in all_.split()} | {"whole number": "int"}
TYPES = {lang: dict(zip("str int float bool dict list any date none".split(), row.split("|"))) for lang, row in dict(
    python="str|int|float|bool|dict|list|object|datetime|None",
    typescript="string|number|number|boolean|Record<string, unknown>|unknown[]|unknown|Date|void",
    csharp="string|int|double|bool|Dictionary<string, object>|List<object>|object|DateTime|void",
    java="String|int|double|boolean|Map<String, Object>|List<Object>|Object|LocalDateTime|void",
    go="string|int|float64|bool|map[string]any|[]any|any|time.Time|",
    rust="String|i32|f64|bool|HashMap<String, String>|Vec<String>|String|SystemTime|()",
    c="const char *|int|double|bool|void *|void *|void *|time_t|void",
    cpp="std::string|int|double|bool|std::map<std::string, std::string>|std::vector<std::string>|std::string|std::time_t|void",
    powershell="string|int|double|bool|hashtable|object[]|object|datetime|void",
    sql="VARCHAR(255)|INTEGER|REAL|BOOLEAN|TEXT|TEXT|TEXT|DATE|").items()}
BOXED = {"int": "Integer", "double": "Double", "boolean": "Boolean"}
OF = dict(python="list[{}]", typescript="{}[]", csharp="List<{}>", java="List<{}>", go="[]{}", rust="Vec<{}>", c="{} *", cpp="std::vector<{}>", powershell="{}[]", sql="TEXT")
MAYBE = dict(python="{} | None", typescript="{} | null", csharp="{}?", java="{}", go="*{}", rust="Option<{}>", cpp="std::optional<{}>")
GUESS = {x: k for k, all_ in dict(str="name email path url title text message description label key host address city country password token body content file folder query color colour", int="count age index size port width height limit number total year",
                                  bool="strict enabled active verbose force debug visible done", float="price amount rate ratio").items() for x in all_.split()}


def type_(text, lang):
    """The type he means, as this language writes it. "list of strings", "user", "int or none"."""
    text = line(text, "the type")
    if re.search(r"[^\w\s]", text) or not text:
        return text
    said = re.sub(r"^(?:an?|the) ", "", text.casefold())
    if m := re.fullmatch(r"(?:optional (.+)|(.+) or (?:none|null|nothing|nil))", said):
        inner = type_(m[1] or m[2], lang)
        return MAYBE.get(lang, "{}").format(BOXED.get(inner, inner) if lang == "java" else inner)
    if m := re.fullmatch(r"(?:list|array|vector)s? of (.+)", said):
        inner = type_(m[1] if m[1] in KINDS else singular(m[1]), lang)
        return OF[lang].format(BOXED.get(inner, inner) if lang == "java" else inner).replace("* *", "**")
    return TYPES[lang][KINDS[said]] if said in KINDS else TYPES[lang]["any"] if lang == "sql" else name(text, lang, "type", old=True)


def guessed(words, default, lang):
    """The type of something nobody gave one, and whether that is only a guess."""
    if default is not ...:
        kind = plain_kind(default)[0]
        if kind != "none":
            return TYPES[lang][kind], False
    last = parts(words)[-1:] or [""]
    kind = "bool" if parts(words)[0:1] in (["is"], ["has"]) else GUESS.get(last[0])
    return TYPES[lang][kind or "any"], True


def singular(text):
    """One of them: "users" is user, "categories" category. A word that is no plural gives "item"."""
    *before, last = text.split() or [""]
    for end, new in (("ies", "y"), ("sses", "ss"), ("xes", "x"), ("ches", "ch"), ("shes", "sh"), ("s", "")):
        if last.endswith(end) and len(last) > len(end) + 1 and not last.endswith(("ss", "us", "is")):
            return " ".join([*before, last[:-len(end)] + new])
    return dict(children="child", people="person", data="row", indices="index", men="man", women="woman").get(last, "item")
