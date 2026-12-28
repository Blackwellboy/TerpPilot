"""Turns changed lines into sentences that can be followed by ear. All of it is rules: the same change is always told in the same words.

code() says one line: "x = y + 1" is "x equals y plus 1". tell() says what one change did: "In load, timeout goes from 30 to 60."
"""
import difflib
import re

from .patch import Hunk
from .risks import HASH, HID, LONG

many = lambda n, one, more="": f"{n:,} {one if n == 1 else more or one + 's'}"
SAYS = {"==": "is equal to", "===": "is exactly equal to", "!=": "is not equal to", "!==": "is not exactly equal to", "<=": "is at most", ">=": "is at least", "<": "is less than", ">": "is more than", "=": "equals", ":=": "equals",
        "+=": "plus equals", "-=": "minus equals", "*=": "times equals", "/=": "divided equals", "|=": "or equals", "&=": "and equals", "??=": "equals, if missing,", "||=": "or equals", "&&=": "and equals", "&&": "and", "||": "or", "!": "not", "??": "or if missing",
        "?.": "dot", "->": "gives", "=>": "gives", "::": "double colon", "**": "to the power of", "**=": "to the power of, equals,", "*": "times", "/": "divided by", "//": "divided, rounded down, by", "%": "modulo", "+": "plus", "-": "minus", "&": "ampersand", "|": "or", "^": "caret",
        "~": "tilde", "<<": "shifted left by", ">>": "shifted right by", "...": "dot dot dot", "..": "to", "@": "at", "?": "question mark", "\\": "backslash", "$": "dollar", "#": "hash", "++": "plus plus", "--": "minus minus", "=~": "matches", "<-": "gets"}
KEY = {"def": "function", "fn": "function", "func": "function", "fun": "function", "elif": "else if", "elsif": "else if", "elseif": "else if", "impl": "implementation", "pub": "public", "mut": "mutable", "const": "constant", "enum": "enum",
       "int": "int", "str": "string", "bool": "bool", "async": "async", "var": "var"}
OPENERS = {"if", "elif", "elsif", "elseif", "while", "for", "switch", "catch", "return", "in", "and", "or", "not", "else", "case", "when", "match", "yield", "await", "assert", "except", "raise", "throw", "is", "with", "foreach", "until", "unless", "import", "from", "as", "lambda", "typeof", "new"}
TOKEN = re.compile(r"""(?P<str>[rbfuRBFU]{0,2}(?:\"{3}.*?(?:\"{3}|$)|'{3}.*?(?:'{3}|$)|"(?:[^"\\]|\\.)*(?:"|$)|'(?:[^'\\]|\\.)*(?:'|$)|`(?:[^`\\]|\\.)*(?:`|$)))|(?P<num>(?<![\w)\]])\.\d+|0[xX][0-9a-fA-F_]+|\d[\d_]*(?:\.\d[\d_]*)*(?:[eE][+-]?\d+)?(?:[a-zA-Z%]{1,3}\b)?)|"""
                   r"""(?P<name>[^\W\d][\w]*)|(?P<op>\?\?=|\|\|=|&&=|===|!==|\*\*=|\.\.\.|==|!=|<=|>=|\+=|-=|\*=|/=|\|=|&=|:=|&&|\|\||\?\?|\?\.|->|=>|=~|<-|::|\*\*|//|<<|>>|\.\.|\+\+|--|[^\w\s])""")
LINES = {"hash": re.compile(r"(?:^|\s)#+(?!\[|!)\s?(.*)"), "slash": re.compile(r"(?:^|(?<=[\s;{}),]))//+\s?(.*)|(?:^|\s)/\*+\s?(.*?)(?:\*/)?$|^\s*\*(?!/)\s(.*)|^\s*(\*/)\s*$"), "dash": re.compile(r"(?:^|\s)--\s?(.*)"), "html": re.compile(r"<!--\s?(.*?)(?:-->|$)")}
PROSE = {"md", "txt", "rst", "adoc", "mdx", "tex", "license", "readme", "log", "csv"}
MARKUP = {"html", "htm", "xml", "svg", "vue", "xaml", "csproj", "jsx", "tsx", "svelte"}
KEYED = {"json", "yaml", "yml", "css", "scss", "less", "json5"}
MODS = r"(?:(?:export|default|public|private|protected|internal|abstract|final|sealed|static|partial|virtual|override|async|inline|extern|unsafe|synchronized|readonly|open|data|pub(?:\([\w:]+\))?)\s+)*"
DEFS = [(k, re.compile(p)) for k, p in (("function", r"\s*(?:async\s+)?def\s+(?:self\.)?([\w?!]+)"), ("function", rf"\s*{MODS}function\s*\*?\s*([\w$-]+)"), ("function", rf"\s*{MODS}func\s+(?:\([^)]*\)\s*)?(\w+)"), ("function", rf"\s*{MODS}(?:const\s+)?fn\s+(\w+)"),
        ("function", rf"\s*{MODS}(?:suspend\s+)?fun\s+(?:[\w<>]+\.)?(\w+)"), ("function", r"\s*(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?(?:\([^)]*\)|\w+)\s*=>"),
        ("class", rf"\s*{MODS}class\s+(\w+)"), ("interface", rf"\s*{MODS}interface\s+(\w+)"), ("enum", rf"\s*{MODS}enum\s+(?:class\s+)?(\w+)"), ("struct", rf"\s*{MODS}struct\s+(\w+)"), ("type", r"\s*(?:export\s+)?type\s+(\w+)\s*(?:=|struct|interface)"),
        ("trait", rf"\s*{MODS}trait\s+(\w+)"), ("implementation", r"\s*impl\b(?:<[^>]*>)?\s+(?:[\w:<>]+\s+for\s+)?(\w+)"), ("table", r"(?i)\s*create\s+(?:or\s+replace\s+)?table\s+(?:if\s+not\s+exists\s+)?[\"`\[]?([\w.]+)"),
        ("function", r"\s*(?:(?:public|private|protected|internal|static|final|virtual|override|abstract|async|inline|extern|unsafe|synchronized)\s+)+[\w<>\[\],.?:*&]+(?:\s+[\w<>\[\],.?:*&]+)?\s+\*?(\w+)\s*\([^;]*$"),
        ("function", r"\s+(?:(?:async|static|get|set)\s+)*(?!(?:if|for|while|switch|catch|with|function|return|else)\b)(\w+)\s*\([^()]*\)\s*(?::\s*[^={()]{1,80})?\{\s*$"))]
CLIKE = ("function", re.compile(r"(?!(?:if|for|while|switch|return|else|typedef)\b)[A-Za-z_][\w:<>*&]*(?:\s+[\w:<>*&]+){0,3}\s+\*?(\w+)\s*\([^;]*\)?\s*\{?\s*$"))
SECTION = {"md": ("section", re.compile(r"#{1,6}\s+([^=]{1,80}?)\s*#*$")), "toml": ("section", re.compile(r"\[+([\w.\" -]{1,80})\]+\s*$")), "ini": ("section", re.compile(r"\[([^\]]{1,80})\]\s*$"))}
IMPORT = [re.compile(p) for p in (r"\s*from\s+([\w.]+)\s+import\b(.*)", r"\s*import\s+(?:type\s+)?(?:.{1,200}?\s+from\s+)?[\"']([^\"']+)[\"']", r"\s*(?:const|let|var)\s+.{1,200}?=\s*require\(\s*[\"']([^\"']+)[\"']\s*\)", r"\s*import\s+(?:static\s+)?([\w.*]+(?:\s+as\s+\w+)?(?:\s*,\s*[\w.]+)*)\s*;?\s*$", r"\s*using\s+([\w.]+)\s*;",
                                  r"\s*(?:pub\s+)?use\s+([\w:]+)", r"\s*#\s*include\s+[<\"]([^>\"]+)[>\"]", r"\s*require(?:_relative)?\s+[\"']([^\"']+)[\"']")]
CALL = re.compile(r"(?<![\w.])((?:[A-Za-z_$][\w$]*(?:\.|\?\.|::))*[A-Za-z_$][\w$]*)\s*\(")
NOCALL = OPENERS | {"def", "function", "fn", "func", "fun", "class", "print", "len", "str", "int", "range", "super", "self", "list", "dict", "set", "tuple", "bool", "float"}
HAS = [(one, re.compile(p)) for one, p in (("check", r"\s*(?:\}\s*)?(?:el)?(?:se )?if\b|\s*(?:unless|guard|switch|match)\b"), ("loop", r"\s*(?:for|while|foreach|loop)\b|.*\.(?:forEach|map)\("), ("place that catches errors", r"\s*(?:\}\s*)?(?:except|catch|rescue)\b"),
                                          ("error that is raised", r"\s*(?:raise|throw|panic!)\b"), ("return", r"\s*return\b"))]


def clean(x, most=60):
    """A name from a repository as it can be said: one line, nothing invisible, not endless."""
    x = " ".join("".join(c if c.isprintable() and not "\u200b" <= c <= "\u206f" else " " for c in str(x)).split())
    return x if len(x) <= most else x[:most].rstrip() + " and so on"


def human(name):
    """maxRetries, MAX_RETRIES and max_retries are all "max retries"."""
    if name in (HID, LONG):
        return "a hidden value" if name == HID else "a long code"
    if m := re.fullmatch(r"__(\w+?)__", name):
        return "dunder " + human(m[1])
    lead, body = ("underscore " if name[:1] == "_" and name.strip("_") else ""), name.strip("_")
    body = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])|_+", " ", body)
    words = body.split()
    shout = len(words) > 1 and body.isupper() or body.isupper() and len(body) > 5
    return lead + " ".join(w.lower() if shout or w[1:].islower() or len(w) == 1 else w for w in words) if words else "underscore"


def remark(line, ends):
    """(the code, the comment in it or None)"""
    kinds = ["hash"] if ends in HASH else ["dash"] if ends in ("sql", "lua", "hs") else ["html"] if ends in ("html", "htm", "xml", "svg", "md", "xaml") else [] if ends in PROSE | {"json"} else ["slash", "hash"] if ends == "php" else ["slash"]
    flat = re.sub(r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`", lambda m: "_" * len(m[0]), line)
    for k in kinds:
        if m := LINES[k].search(flat):
            at = next((n for n in range(1, len(m.groups()) + 1) if m[n] is not None), 1)
            return line[:m.start()], line[m.start(at):m.end(at)].strip()
    return line, None


def clip(text, most):
    words = text.split()
    return text if len(words) <= most else " ".join(words[:most]).rstrip(",") + ", and so on"


def quote(x):
    body = re.sub(r"^[rbfuRBFU]{0,2}(\"{3}|'{3}|[\"'`])(.*?)(?:\1)?$", r"\2", x, flags=re.S).strip()
    if HID in body or LONG in body:
        body = body.replace(HID, "a hidden value").replace(LONG, "a long code")
        return body
    if not body:
        return "an empty text"
    if len(body) > 8 and sum(c in "\\^$()|[]?*+{}" for c in body) > len(body) / 6:
        return "a pattern of signs"             # a regular expression: nobody can follow that by ear
    return "quote " + clean(re.sub(r"\\[nrt]", " ", body), 300) if re.search(r"\w", body) else "quote " + " ".join(SAYS.get(c, c) for c in body[:12])


def code(line, ends="py", most=40, exact=False):
    """One line of code in words. exact: nothing is left out or cut, and brackets that decide the meaning are named."""
    line = line.replace("\t", " ").strip()[:1500]
    if ends in PROSE:
        text = re.sub(r"^#{1,6} ", "heading: ", re.sub(r"^\s*(?:[-*+]|\d+\.) ", "", line)) if not exact else line
        return clean(clip(re.sub(r"\]\([^)]*\)|[*`\[|]|(?<!\w)_|_(?!\w)", " ", text), most if not exact else 10**6), 1500).replace(HID, "a hidden value").replace(LONG, "a long code")
    body, note = remark(line, ends)
    if note is not None and not body.strip():
        return clip(f"comment: {clean(note, 1500)}" if note.strip(" */-=#") else "an empty comment", 10**6 if exact else most)
    if ends in MARKUP and (m := re.match(r"\s*<(/?)([A-Za-z][\w.:-]*)", body)):
        body = body[m.end():].strip()
        head = ("end of tag " if m[1] else "tag ") + human(m[2])
        rest = re.sub(r"</[\w.:-]+>\s*$", "", body).strip()
        inner = rest.partition(">")
        out = [head, say(inner[0].rstrip("/ "), ends, exact), "with the text " + clean(inner[2], 300) if inner[2].strip() else ""]
        return clip(", ".join(x for x in out if x), 10**6 if exact else most)
    out = say(body, ends, exact) + (f", comment: {clean(note, 600)}" if note and exact else "")
    return clip(out, 10**6 if exact else most) or "a closing bracket"


def say(body, ends, exact):
    toks = [(m.lastgroup, m[0]) for m in TOKEN.finditer(body)]
    while toks and toks[-1][1] in "{;,:" and toks[-1][0] == "op" and len(toks) > 1:
        toks.pop()                              # at the end of a line these say nothing by ear
    while toks and not exact and toks[0][1] in ("}", ")", "]"):
        toks.pop(0)
    out, open_, last, asked, naming = [], [], ("op", ""), False, any(x in ("def", "fn", "func", "function", "fun") for _, x in toks[:4])
    for i, (kind, x) in enumerate(toks):
        after = toks[i + 1] if i + 1 < len(toks) else ("", "")
        value = last[0] in ("name", "num", "str") and last[1] not in OPENERS or last[1] in (")", "]", "}")       # something stands before it, so a sign joins two
        if kind == "str":
            word = quote(x)
            if ends in KEYED and (after[1] == ":" or i == 0 and len(toks) == 1 and re.search(r":\s*[\[{]?\s*$", body)):
                word = human(word.removeprefix("quote ")) if re.fullmatch(r"quote [\w-]+", word) else word.removeprefix("quote ")
            elif after[1] and after[1] not in ")],}:":
                word += ","
        elif kind == "num":
            word = x.replace("_", "")
        elif kind == "name":
            word = KEY.get(x) or (human(x) if x not in ("None", "True", "False") else x.lower())
            if x in ("self", "this") and naming and open_ == ["call"] and not exact:
                last = (kind, x)
                continue
        elif x == "(":
            close = after[1] == ")"
            if value and last[0] != "num":
                close = close or naming and after[1] in ("self", "this") and toks[i + 2:i + 3] == [("op", ")")]
                word = ("with no parameters" if naming else "called") if close else "taking" if naming and "call" not in open_ else "of"
                open_.append("call")
            else:
                end = matching(toks, i)
                bare = last[1] in OPENERS and end >= len(toks) - 1 or close
                open_.append("" if bare else "group")
                word = "" if bare and not close else "empty brackets" if close else "open bracket"
        elif x == "[":
            word = "at" if value else "an empty list" if after[1] == "]" else "list of"
            open_.append("at" if value else "list")
        elif x == "{":
            word = "empty braces" if after[1] == "}" else "with"
            open_.append("brace")
        elif x in (")", "]", "}"):
            was = open_.pop() if open_ else ""
            more = after[1] and after[1] not in (")", "]", "}", ",", ";", ":", "{", ".")
            word = "close bracket" if was == "group" else "," if last[1] not in ("(", "[", "{") and (more or exact and after[1] == ".") else ""
            if x == ")" and was == "call" and naming and "call" not in open_:
                naming = False
        elif x == ",":
            word = "," if last[1] not in ("self", "this") or not naming or exact else ""
        elif x == ";":
            word = ","
        elif x == ":":
            word = "to" if open_ and open_[-1] == "at" else "otherwise" if asked else "is" if last[0] == "str" or ends in KEYED or open_ and open_[-1] == "brace" else ","
            asked = False
        elif x == "?":
            asked = after[1] not in (":", ")", ",", "")
            word = ", then" if asked else "or nothing"
        elif x == ".":
            word = "dot"
        elif x == "=" and open_ and open_[-1] == "call" and naming:
            word = "normally"
        elif x == "@" and not out:
            word = "decorator"
        elif x in ("*", "**", "&") and not value:
            word = {"*": "star", "**": "double star", "&": "reference to"}[x]
        elif x == "/" and not value:
            word = "slash"
        elif x == "<" and last[0] == "name" and re.search(r"\w<[\w\s,.<>\[\]?]*>", body) and " < " not in body:
            word = "of"
            open_.append("type")
        elif x == ">" and "type" in open_:
            open_.remove("type")
            word = ""
        else:
            word = SAYS.get(x, x if exact and x.isprintable() else "")
        last = (kind, x)
        if word:
            out.append(word)
    return re.sub(r"(?:\s*,)+", ",", re.sub(r" +([,?])", r"\1", " ".join(out))).strip(" ,")


def matching(toks, i):
    deep = 0
    for n in range(i, len(toks)):
        deep += (toks[n][1] in "([{") - (toks[n][1] in ")]}") if toks[n][0] == "op" else 0
        if not deep:
            return n
    return len(toks)


# ---- names in the code ---------------------------------------------------------------
def symbol(text, ends):
    """(kind, name, what stands in its brackets) when this line begins a function, a class or a section."""
    text = text[:400].rstrip()
    if ends in PROSE | KEYED | {"toml", "ini", "cfg", "conf", "env", "xml", "html"}:
        rules = [SECTION[ends]] if ends in SECTION else []
    else:
        rules = DEFS + ([CLIKE] if ends in ("c", "h", "cc", "cpp", "hpp", "cxx") else [])
    for kind, rule in rules:
        if m := rule.match(text):
            args = re.search(r"\((.*)\)", text[m.end(1):]) if kind == "function" else None
            return kind, m[1], args and args[1]
    return None


def own(name):
    """A name on its own. The line in front of a private one only matters where the code itself is read."""
    return human(name if name.startswith("__") else name.lstrip("_") or name)


def named(kind, name):
    return f"the {kind} {clean(own(name) if kind != 'section' else name)}"


def where(h, first, ends):
    """The function or class around a line: from the lines above it in the piece, and then from what Git wrote over it. "" when it is in none."""
    deep = len(first.text) - len(first.text.lstrip())
    above = []
    for x in h.lines:
        if x is first:
            break
        above.append(x.text)
    if not first.text.strip():
        deep = 99
    for text in [*reversed(above), h.head]:
        got = symbol(text, ends)
        if got and (len(text) - len(text.lstrip()) < deep or got[0] == "section"):
            return got[1]
    return ""


def args(text):
    """The parameters in a head: {name: how it is written}."""
    out, deep, now = {}, 0, ""
    for c in (text or "") + ",":
        deep += (c in "([{<") - (c in ")]}>")
        if c == "," and deep <= 0:
            if m := re.search(r"[A-Za-z_$][\w$]*(?=\s*(?:[:=?]|$))", now.strip()):
                out[m[0]] = " ".join(now.split())
            now = ""
        else:
            now += c
    return {k: v for k, v in out.items() if k not in ("self", "this", "cls")}


def listed(names, most=3):
    names = list(dict.fromkeys(names))
    shown = names[:most] + ([f"{len(names) - most} more"] if len(names) > most else [])
    return shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " and " + shown[-1] if shown else ""


def split(files):
    """Two functions that lie so close together that Git tells them in one piece are two changes."""
    for f in files:
        out = []
        for h in f.hunks if f.kind not in ("new", "deleted") else ():
            now = Hunk(h.new, h.head)
            out.append(now)
            for i, x in enumerate(h.lines):
                if x.sign == " " and any(y.sign != " " for y in now.lines) and symbol(x.text, f.ends) and any(y.sign != " " for y in h.lines[i:]):
                    now = Hunk(x.n)
                    out.append(now)
                now.lines.append(x)
            now.bare = h.bare
        f.hunks = out or f.hunks


# ---- what a change did -----------------------------------------------------------------
def tell(c, moved=True):
    """One change in one to three short sentences."""
    f, h = c.file, c.hunk
    if f.module:
        return {"new": "Another repository was put into this one here", "deleted": "The other repository in here was taken out"}.get(f.kind, "This is another repository inside this one. It now stands at a different version") + "."
    if f.clash and not h:
        return "This file is in the middle of a merge, and the two sides are not brought together yet."
    if f.kind == "deleted":
        return "The whole file was deleted" + (f", {many(f.removed, 'line')}." if f.removed else ".")
    if f.kind == "new":
        return new(f)
    if not h:
        out = []
        if f.kind in ("renamed", "copied"):
            a, b = f.old.rsplit("/", 1), f.path.rsplit("/", 1)
            same = a[-1] == b[-1]
            out.append(f"The file was {'moved here from ' + (clean(a[0].rsplit('/', 1)[-1]) if len(a) > 1 else 'the top folder') if same else ('renamed from ' if f.kind == 'renamed' else 'copied from ') + clean(a[-1])}" + (". Nothing in it changed" if not f.hunks and not f.binary else ""))
        if f.mode[0] != f.mode[1] and all(f.mode):
            out.append("It can now be started as a program" if f.mode[1] == "100755" else "It is a link to another place now" if f.mode[1] == "120000" else "It is no program to start any more" if f.mode[0] == "100755" else "It is another kind of file now")
        return (". ".join(out) or "The file changed") + "."
    lines, more = list(h.lines), []
    for sign, run, other in h.moved if moved else ():
        name = next((got for x in run if (got := symbol(x.text, f.ends))), None)
        what = f"{many(len(run), 'line')}{', ' + named(*name[:2]) + ',' if name else ''} moved "
        place = "another place in this file" if other is f else clean(other.name)
        more.append(what + (f"here from {place}" if sign == "+" else f"from here to {place}"))
        ids = {id(x) for x in run}
        lines = [x for x in lines if id(x) not in ids]
    changed = [x for x in lines if x.sign != " " and x.text.strip()]
    if more and not changed:
        return ". ".join(more) + "."
    first = next((x for x in lines if x.sign != " " and x.text.strip()), next(x for x in h.lines if x.sign != " "))
    at, text = where(h, first, f.ends), did(h, lines, f.ends)
    if at and named("function", at)[13:] not in text:
        text = f"In {clean(own(at) if f.ends not in SECTION else at)}, {text[0].lower() if not re.match(r'[A-Z]{2}|HTTP', text) else text[0]}{text[1:]}"
    if h.veiled and veiled(h).casefold() not in text.casefold():
        more.insert(0, veiled(h))
    return ". ".join([text.rstrip("."), *more]) + "."


def veiled(h):
    """Something changed that is never read out. That it did change has to be said."""
    return "What I keep hidden is different now, a password or a long code" + (f", in {h.veiled} lines" if h.veiled > 1 else "")


def new(f):
    if f.binary or not f.hunks:
        return "A new file" + (" that is no text." if f.binary else ", and it is empty." if not f.part else ". I did not open it.")
    rows, made = f.hunks[0].lines, {}
    for x in rows[:5000]:
        if got := symbol(x.text, f.ends):
            if f.ends == "md" or got[0] != "function" or len(x.text) - len(x.text.lstrip()) < 2 or not any(k != "function" for k in made):
                made.setdefault(got[0], []).append(clean(own(got[1]) if got[0] != "section" else got[1]))
    has = [f"the {k if len(dict.fromkeys(v)) == 1 else k + ('es' if k == 'class' else 's')} {listed(v)}" for k, v in sorted(made.items(), key=lambda x: x[0] == "function")][:3]
    text = f"A new file, {many(len(rows), 'line')}" + (" as far as I read it" if f.part else "") + "."
    if has:
        return text + " It has " + listed(has) + "."
    first = next((x for x in rows if x.text.strip(" -=#/*\r{[(") and not x.text.startswith("#!")), None)
    return text + (f" It begins: {code(first.text, f.ends, 20)}." if first else "")


def imports(text):
    text = text[:400]
    for n, p in enumerate(IMPORT):
        if m := p.match(text):
            names = [re.sub(r"\s+as\s+.*", "", x).strip(" ()\\") for x in m[2].split(",")] if n == 0 else []
            return [f"{human(x)} from {m[1].strip('.') or 'this folder'}" for x in names if x and x != "*"] or [x.strip() for x in m[1].split(",")]
    return []


def did(h, lines, ends):
    """The heart of it. out and into: what went and what came, without empty lines."""
    out, into = ([x.text.rstrip() for x in lines if x.sign == s and x.text.strip()] for s in "-+")
    if not out and not into:
        n = [sum(x.sign == s for x in h.lines) for s in "-+"]
        return "Only empty lines " + ("came in" if n[1] > n[0] else "went" if n[0] > n[1] else "changed")
    if out == into and h.veiled:
        return veiled(h)
    if out == into:
        raw = [[x.text.rstrip("\r") for x in lines if x.sign == s] for s in "-+"]
        if raw[0] == raw[1]:
            return "Only the line break at the end of the file changed" if h.bare and not any(x.text.endswith("\r") for x in lines if x.sign != " ") else "Only the invisible line endings changed, nothing you can read"
        return "Only empty lines or spaces at the end of lines changed"
    if [x.strip() for x in out] == [x.strip() for x in into]:
        a, b = (sum(len(x) - len(x.lstrip()) for x in y) for y in (out, into))
        return f"{many(len(into), 'line')} moved {'further in' if b > a else 'further out' if a > b else 'sideways'}, with the same words"
    flat = lambda rows: re.sub(r"\s+", "", "".join(rows))
    if flat(out) == flat(into):
        return f"Only spaces and line breaks changed, in {many(max(len(out), len(into)), 'line')}"
    if ends in PROSE:
        return prose(out, into)
    notes = [[remark(x, ends) for x in y] for y in (out, into)]
    if [a.strip() for a, _ in notes[0] if a.strip()] == [a.strip() for a, _ in notes[1] if a.strip()]:
        said = [x for _, x in notes[1] if x and x.strip(" */-=#")]
        kept = {x for _, x in notes[0]}
        said = [x for x in said if x not in kept] or said
        return f"Only comments changed: {clip(clean(' '.join(said[:2]), 400), 24)}" if said else "Comments were taken out, no code"
    if all(map(imports, out + into)):
        a, b = ([y for x in z for y in imports(x)] for z in (out, into))
        come, gone = [x for x in b if x not in a], [x for x in a if x not in b]
        return " and ".join(x for x in ("Now imports " + listed(map(clean, come)) if come else "", ("no" if come else "No") + " longer imports " + listed(map(clean, gone)) if gone else "") if x) or "The imports are in another order"
    was, now = ([(got, x) for x in y if (got := symbol(x, ends))] for y in (out, into))
    names = [{(k, n): (a, x) for (k, n, a), x in y} for y in (was, now)]
    come, gone, both = [x for x in names[1] if x not in names[0]], [x for x in names[0] if x not in names[1]], [x for x in names[1] if x in names[0] and names[0][x][1].strip() != names[1][x][1].strip()]
    if len(come) == len(gone) == 1 and come[0][0] == gone[0][0] and alike(out, into, gone[0][1], come[0][1]):
        rest = did_pairs([x for x in out if gone[0][1] not in x], [x for x in into if come[0][1] not in x], ends)
        return upper(f"{named(*gone[0])} is now called {clean(own(come[0][1]))}") + (f". {rest}" if rest else "")
    if both and not come and not gone and both[0][0] == "function":
        a, b = (args(names[n][both[0]][0]) for n in (0, 1))
        plus, less = [x for x in b if x not in a], [x for x in a if x not in b]
        same = [x for x in b if x in a and a[x] != b[x]]
        text = [f"takes one more parameter, {code(b[plus[0]], ends, 12).replace(' equals ', ', normally ')}" if len(plus) == 1 else f"also takes {listed(map(human, plus))}" if plus else "", f"no longer takes {listed(map(human, less))}" if less else "",
                f"takes in another way {listed(map(human, same))}" if same and not plus and not less else ""]
        if any(text):
            others = [[x for x in y if not symbol(x, ends)] for y in (out, into)]
            rest = did_pairs(*others, ends) or (counts(*others, ends) if any(others) else "")
            return upper(f"{named(*both[0])} " + " and ".join(x for x in text if x)) + (f". {upper(rest)}" if rest else "")
    if come or gone:
        what = lambda rows: listed([named(*x) for x in rows])
        head = " and ".join(x for x in (f"{what(come)} {'is' if len(come) == 1 else 'are'} new" if come else "", f"{what(gone)} {'is' if len(gone) == 1 else 'are'} gone" if gone else "") if x)
        body = f", {many(len(into), 'line')}" if come and not gone and not out else f", {many(len(out), 'line')}" if gone and not come and not into else f". {many(len(into), 'line')} in, {len(out)} out"
        if len(come) == 1 and not gone and not out and len(into) <= 3 and len(into) > 1:
            body += f". It does: {code(into[1], ends, 24)}"
        return upper(head) + body
    return did_pairs(out, into, ends) or counts(out, into, ends)


upper = lambda x: x[:1].upper() + x[1:]


def alike(out, into, old, new):
    """Is it the same function under another name, and not another one in its place?"""
    a, b = " ".join(out).replace(old, new), " ".join(into)
    return difflib.SequenceMatcher(None, a[:3000].split(), b[:3000].split()).ratio() > .6


def prose(out, into):
    plain = lambda x: code(x, "md", 10**6)
    if len(out) == len(into) == 1:
        a, b = plain(out[0]).split(), plain(into[0]).split()
        ops = [x for x in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if x[0] != "equal"]
        if len(ops) == 1 and len(a) > 3:
            _, i, j, k, m = ops[0]
            gone, come = " ".join(a[i:j]), " ".join(b[k:m])
            near = " ".join(b[max(0, k - 3):k])
            if j - i <= 12 and m - k <= 12:
                return upper((f"after {near}, " if near else "") + (f"the words {gone} are now {come}" if gone and come else f"it now also says {come}" if come else f"the words {gone} are gone"))
        return f"One line now says: {clip(' '.join(b), 30)}"
    if into and not out:
        return f"{many(len(into), 'new line')} of text: {clip(plain(into[0]), 24)}"
    if out and not into:
        return f"{many(len(out), 'line')} of text went: {clip(plain(out[0]), 18)}"
    return f"The text was rewritten, {many(len(out), 'line')} became {len(into)}. It now says: {clip(plain(into[0]), 24)}"


def tokens(x):
    return [(m.lastgroup, m[0]) for m in TOKEN.finditer(x)]


FIXED = {"True", "False", "true", "false", "None", "null", "nil", "undefined", "yes", "no", "on", "off"}


def about(toks, i, ends):
    """What the value at this place belongs to: "timeout" in "timeout = 30", in "load(timeout=30)" and in "timeout": 30."""
    n = i - 1
    while n > 0 and toks[n][1] in ("-", "[", "(") :
        n -= 1
    if n >= 1 and toks[n][1] in ("=", ":", "=>", ":=") and toks[n - 1][0] in ("name", "str"):
        if n >= 3 and toks[n - 2][1] == ":" and toks[n][1] == "=":          # x: int = 3
            n -= 2
        name = toks[n - 1]
        return human(re.sub(r"\W+", "_", name[1]).strip("_")) if name[0] == "str" else human(name[1])
    if n >= 1 and toks[n][1] == "=" and toks[n - 1][1] in ("]", ")"):
        return ""
    if n >= 0 and toks[0][0] == "name" and ends in ("txt", "in") and toks[n][1] in ("==", ">=", "~=", "<=", ">", "<"):
        return human(toks[0][1])
    return ""


def did_pairs(out, into, ends):
    """When the same number of lines went and came, and each is the old one with little changed: exactly what."""
    if not out or len(out) != len(into) or len(out) > 40:
        return ""
    swaps, single = [], []
    for a, b in zip(out, into):
        ta, tb = tokens(remark(a, ends)[0][:600]), tokens(remark(b, ends)[0][:600])
        if ta == tb:
            continue
        diff = [i for i in range(len(ta)) if ta[i] != tb[i]] if len(ta) == len(tb) else None
        swaps.append((ta, tb, diff, b, a))
    if not swaps:
        return "Only spaces or comments changed"
    if ends not in KEYED and all(d is not None and all(ta[i][0] == tb[i][0] == "name" and not {ta[i][1], tb[i][1]} & FIXED for i in d) for ta, tb, d, *_ in swaps):
        pairs = {(ta[i][1], tb[i][1]) for ta, tb, d, *_ in swaps for i in d}
        if len({a for a, _ in pairs}) == len(pairs) and (len(pairs) == 1 or len(swaps) > 1 and len(pairs) <= 2):
            said = " and ".join(f"{clean(human(a))} is now {clean(human(b))}" if human(a) != human(b) else f"{clean(human(a))} is written {b} now" for a, b in sorted(pairs))
            return upper(said) + (f", in {many(len(swaps), 'line')}" if len(swaps) > 1 else "" if len(swaps[0][0]) <= 3 else f": {code(swaps[0][3], ends, 24)}")
    fixed = lambda toks, i: toks[i][0] in ("num", "str") or toks[i][1] in FIXED or ends in KEYED and i > 0 and toks[i - 1][1] == ":" and toks[i][0] == "name"
    if len(swaps) <= 3:
        for ta, tb, d, b, a in swaps:
            if d is not None and len(d) == 1 and fixed(ta, d[0]) and fixed(tb, d[0]):
                x, y, name = ta[d[0]][1], tb[d[0]][1], about(tb, d[0], ends)
                minus = [("minus " if d[0] and t[d[0] - 1][1] == "-" and (d[0] < 2 or t[d[0] - 2][0] == "op") else "") for t in (ta, tb)]
                x, y = minus[0] + value(x), minus[1] + value(y)
                single.append(f"{name or 'a value'} goes from {x} to {y}" + ("" if name else f", in: {code(b, ends, 24)}"))
            elif d is not None and len(d) == 1 and ta[d[0]][0] == tb[d[0]][0] == "op" and ta[d[0]][1] in SAYS and tb[d[0]][1] in SAYS:
                single.append(f"{SAYS[ta[d[0]][1]]} became {SAYS[tb[d[0]][1]]}, in: {code(b, ends, 24)}")
            elif len(swaps) <= 2 and len(ta) <= 24 and len(tb) <= 30:
                single.append(f"{'the line' if not single else 'another line'} was: {code(a, ends, 26)}. Now it is: {code(b, ends, 30)}")
            else:
                return ""
        return ". ".join(map(upper, single)) if any(" was: " in x for x in single) else upper(", and ".join(single))
    if all(d is not None and len(d) == 1 and ta[d[0]][0] == tb[d[0]][0] and ta[d[0]][0] in ("num", "str") for ta, tb, d, *_ in swaps):
        got = [f"{about(tb, d[0], ends) or 'a value'} from {value(ta[d[0]][1])} to {value(tb[d[0]][1])}" for ta, tb, d, *_ in swaps[:2]]
        return f"{len(swaps)} values changed: {', '.join(got)} and {len(swaps) - 2} more"
    return ""


def value(x):
    if x[:1] in "\"'`" or re.match(r"[rbfuRBFU]{1,2}[\"'`]", x):
        return clip(quote(x).removeprefix("quote "), 14)
    return x.lower() if x in FIXED else x.replace("_", "")


def counts(out, into, ends):
    """Too much to say every line: how much, what kind of thing, and the beginning of it."""
    real = lambda rows: [x for x in rows if re.search(r"\w", x)]
    a, b = real(out), real(into)
    if b and not a and len(b) <= 2:
        return "New: " + ", then: ".join(code(x, ends, 26) for x in b)
    if a and not b and len(a) <= 2:
        return "Taken out: " + ", then: ".join(code(x, ends, 26) for x in a)
    if not a and not b:
        return "Only brackets changed"
    has = []
    for one, rule in HAS:
        n = sum(bool(rule.match(x[:400])) for x in b) - sum(bool(rule.match(x[:400])) for x in a)
        if n > 0:
            has.append((f"a {one}" if one[0] not in "aeiou" else f"an {one}") if n == 1 else many(n, one) if one[-1] not in "sd" else f"{n} {'places that catch errors' if one[0] == 'p' else 'errors that are raised'}")
    calls = [[human(x.split(".")[-1].split("::")[-1]) for y in z for x in CALL.findall(TEXTLESS.sub('""', remark(y, ends)[0][:400])) if x.split(".")[-1] not in NOCALL] for z in (out, into)]
    come, gone = [x for x in calls[1] if x not in calls[0]], [x for x in calls[0] if x not in calls[1]]
    head = many(len(into), "new line") if not out else many(len(out), "line") + " went" if not into else ("One line was" if len(into) == 1 else f"{len(into)} lines were") + " rewritten" if len(out) == len(into) else f"{many(len(out), 'line')} became {len(into)}"
    head += ", with " + listed(has) if has and into else ""
    if into and come:
        head += f". It {'now ' if out else ''}calls {listed(come)}" + (f" and no longer {listed(gone, 2)}" if gone else "")
    elif gone:
        head += f". It no longer calls {listed(gone)}"
    lead = b or a
    fresh = next((x for x in lead if x not in out and remark(x, ends)[0].strip()), lead[0]) if b else lead[0]
    return head + f". {'It begins' if b else 'It began'}: {code(fresh, ends, 20)}"


TEXTLESS = re.compile(r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'")
