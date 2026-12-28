"""Names as they are said, and names as they are written: "feature slash log in page" is feature/login-page. And texts from a repository, made fit to be shown."""
import difflib
import re
import unicodedata

SIGNS = {"forward slash": "/", "slash": "/", "back slash": "/", "backslash": "/", "dash": "-", "hyphen": "-", "minus": "-", "underscore": "_", "under score": "_", "dot": ".", "period": ".", "point": "."}
SAID = re.compile(rf"\s*\b(?:{'|'.join(sorted(SIGNS, key=len, reverse=True))})\b\s*", re.I)
ONES = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
KEYS = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:sk|pk|rk)[-_](?:live|test|proj|ant|or|svcacct|admin|service)[-_][\w-]{16,}|\bsk-[A-Za-z0-9]{32,}|\bgh[pousr]_[A-Za-z0-9]{20,}|\bgithub_pat_\w{20,}|\bglpat-[\w-]{16,}|\bA(?:KIA|SIA)[A-Z0-9]{16}\b"
                  r"|\bxox[a-z]-[\w-]{10,}|\bAIza[\w-]{30,}|\b(?:hf|npm)_[A-Za-z0-9]{30,}|\beyJ[\w-]{15,}\.eyJ[\w-]{10,}\.[\w-]+|\b(?:postgres(?:ql)?|mysql|mariadb|mongodb|rediss?|amqps?|mssql|ftp|sftp|smtps?)(?:\+\w+)?://[^/\s:@\"']*:(?!(?:xxx+|\*+|\.+|<[^>]*>|\$[{(\w][^@\s]*|\{[^@\s]*)@)[^/\s@\"']+@")
ALIKE = set("асеорхуіјѕһԁԛԝАВЕКМНОРСТХІЈЅοναρυΑΒΕΖΗΙΚΜΝΟΡΤΥΧ")       # Russian and Greek letters that look like ours
LOGIN = re.compile(r"(?<=://)[^/\s]+@")


def signs(said):
    """The words for signs become the signs: "app dot py" is "app.py"."""
    return SAID.sub(lambda m: SIGNS[" ".join(m[0].casefold().split())], str(said)).strip()


def number(word):
    word = str(word).casefold().strip()
    if word.isdecimal():
        return int(word)
    first, _, more = word.replace("-", " ").partition(" ")
    return ONES[word] if word in ONES else TENS[first] + ONES.get(more, 0) if first in TENS and (not more or 0 < ONES.get(more, 0) < 10) else None


def squash(text):
    """Only what can be heard of a name: small letters and digits, without what stands between them. Numbers in words count as digits."""
    out, ten = [], False
    for x in re.findall(r"[^\W\d_]+|\d+", unicodedata.normalize("NFC", str(text)).casefold()):
        if x in TENS:
            out.append(str(TENS[x]))
        elif x in ONES:
            out[-1:] = [str(int(out[-1]) + ONES[x])] if ten and 0 < ONES[x] < 10 else out[-1:] + [str(ONES[x])]
        else:
            out.append(x)
        ten = x in TENS
    return "".join(out)


def ends(name):
    """A path from its last part backwards, each with and without what stands behind the dot: login.py, src/login.py ..."""
    parts = [x for x in re.split(r"[/\\]", name) if x]
    for n in range(1, min(len(parts), 6) + 1):
        tail = "/".join(parts[-n:])
        yield tail
        if "." in parts[-1][1:]:
            yield tail.rpartition(".")[0]


def match(said, real):
    """Which of the real names is meant. One is the answer, several are a question to him, none is none."""
    said, real = str(said).strip(), list(real)
    if said in real:
        return [said]
    low = {said.casefold(), signs(said).casefold()}
    if hits := [x for x in real if x.casefold() in low] or [x for x in real if re.split(r"[/\\]", x)[-1].casefold() in low]:
        return hits
    want = {squash(said), squash(signs(said))} - {""}
    if not want or len(real) > 60_000:          # so many files take too long to compare by ear
        return []
    heard = {x: squash(x) for x in real}
    if hits := [x for x in real if heard[x] in want] or [x for x in real if any(squash(e) in want for e in ends(x))] or [x for x in real if any(len(w) > 2 and w in heard[x] for w in want)]:
        return hits
    if len(real) > 3000:
        return []
    near = sorted(((max(difflib.SequenceMatcher(None, w, y).ratio() for w in want for y in (heard[x], squash(re.split(r"[/\\]", x)[-1]))), x) for x in real), reverse=True)
    return [x for r, x in near if r >= .75 and r > near[0][0] - .08]


def branch(said):
    """A new branch's name from what he said. One that is written like a branch already stays as it is."""
    name = signs(said)
    return re.sub(r"\s+", "-", name) if name == str(said).strip() else re.sub(r"\s+", "-", name.casefold())


def shown(text):
    """One line without characters that nobody can see or that turn the others around."""
    text = "".join(" " if c in "\t\r\n" else c for c in str(text) if c in "\t\r\n" or unicodedata.category(c) not in ("Cf", "Cc", "Cs", "Co", "Zl", "Zp"))
    return " ".join(text.split())


def tidy(text, n=80):
    """A text from the repository for him: short, on one line, without keys, and without a quote that could end ours."""
    text = LOGIN.sub("", KEYS.sub("(a key)", shown(text))).replace('"', "'")
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def honest(name):
    """Can he see all of this name when he reads it?"""
    return shown(name) == name and '"' not in name


def sure(name):
    """A name for a question. When it has letters in it that only look like others, the question says so. A name that is all Russian or all Chinese is fine."""
    odd = unicodedata.normalize("NFKC", name) != unicodedata.normalize("NFC", name) or any(not c.isascii() and unicodedata.category(c) in ("Sm", "Pd", "Po") for c in name)
    for word in re.findall(r"[^\W\d_]+", name):
        kinds = {unicodedata.name(c, "?").split()[0] for c in word}
        odd |= "LATIN" in kinds and bool(kinds & {"CYRILLIC", "GREEK", "ARMENIAN", "CHEROKEE", "COPTIC"}) or set(word) <= ALIKE
    return name + " (careful, it has letters that can look like others)" * odd


def count(n, one, more=""):
    return f"{n:,} {one if n == 1 else more or one + 's'}"


def some(names, n=3):
    """"app.py, run.py and 4 more"."""
    names = [tidy(re.split(r"[/\\]", x.rstrip("/"))[-1], 40) or "a file without a readable name" for x in names]
    if len(names) > n + 1:
        return ", ".join(names[:n]) + f" and {len(names) - n:,} more"
    return " and ".join(filter(None, [", ".join(names[:-1]), *names[-1:]]))


def either(names):
    names = [tidy(x, 60) + sure(x)[len(x):] for x in names]
    return " or ".join(filter(None, [", ".join(names[:4][:-1]), names[:4][-1]])) + (f", or one of {len(names) - 4} more" if len(names) > 4 else "")
