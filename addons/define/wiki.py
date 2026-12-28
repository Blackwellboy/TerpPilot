"""Reads what Wiktionary sends: meanings, which come as HTML, and synonyms, which stand in the source of a page. All of it is text from outside, so only plain words get through."""
import re
import unicodedata
from html.parser import HTMLParser

LONG = 160                      # letters of one meaning: it is said out loud
WORD = re.compile(r"[^\W\d_]+(?:(?: |'|-|' )[^\W\d_]+)*")
OLD = re.compile(r"(?i)^\([^)]*\b(?:obsolete|archaic|dated|rare|historical|nonstandard)\b[^)]*\)")
WRONG = re.compile(r"(?i)^\([^)]*\b(?:nonstandard|proscribed)\b[^)]*\) ?(?:alternative|informal|variant) (?:spelling|form) of\b|^(?:\([^)]*\) ?)?(?:[a-z]+ ){0,2}(?:misspelling|misconstruction|(?:obsolete|archaic|nonstandard|eye dialect) (?:spelling|form)) of\b")
ODD = {"proper noun", "letter", "symbol", "punctuation mark", "prefix", "suffix", "infix"}       # said only when there is nothing else
RUDE = re.compile(r"(?i)\b(?:obsolete|archaic|dated|rare|vulgar|offensive|derogatory|slur|nonstandard|misspelling)\b")
INNER = re.compile(r"\{\{(?:l|link|m|mention)\|[a-z-]+\|([^{}|]*)[^{}]*\}\}")               # a link that stands in such a list
LISTED = re.compile(r"\{\{(?:syn|synonyms)\|([^{}]*)\}\}")
LINKED = re.compile(r"\{\{(?:l|link|m|col|col[2-5]|ws)\|([^{}]*)\}\}|\[\[([^\[\]|#]+)[^\[\]]*\]\]")


class Plain(HTMLParser):
    """The words of a piece of HTML. No tag, address or comment, no script or style, and no list of finer meanings below the one that is wanted."""
    HIDE = {"script", "style", "template", "noscript", "iframe", "svg", "math", "ol", "ul", "dl", "table"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.hidden, self.deep = [], "", 0

    def handle_starttag(self, tag, attrs):
        if self.hidden:
            self.deep += tag == self.hidden
        elif tag in self.HIDE or tag == "sup" and "reference" in (dict(attrs).get("class") or ""):
            self.hidden, self.deep = tag, 1
        elif tag in ("br", "p", "div", "li"):
            self.out.append(" ")
        elif tag == "sup":                      # 10 to the 3 is not 103
            self.out.append("^")

    def handle_startendtag(self, tag, attrs):
        if tag not in self.HIDE:
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag == self.hidden:
            self.deep -= 1
            self.hidden = self.hidden if self.deep else ""

    def handle_data(self, data):
        if not self.hidden:
            self.out.append(data)


def plain(html):
    """HTML as one line of plain text, cut at a word."""
    if not isinstance(html, str):
        return ""
    reader = Plain()
    try:
        reader.feed(html[:20_000])
        reader.close()
    except AssertionError:                      # how the parser gives up on a broken <![
        return ""
    text = "".join(" " if x.isspace() else x for x in "".join(reader.out) if x.isspace() or unicodedata.category(x)[0] != "C")
    text = re.sub(r"(?i)\b(?:https?://|www\.)\S+", "", re.sub(r"[<>{}\[\]`]", "", text))        # what was written as &lt; is no tag either
    text = re.sub(r" +([,.;:)])", r"\1", " ".join(text.split())).strip(" ;:")
    return text if len(text) <= LONG else text[:LONG].rsplit(" ", 1)[0].rstrip(" ,;:.") + "..."


def entries(data, language):
    """[(part of speech, [meaning, ...]), ...] for one language, in the order of the page."""
    out = []
    for groups in data.values() if isinstance(data, dict) else ():
        for g in groups if isinstance(groups, list) else ():
            if isinstance(g, dict) and g.get("language") == language and isinstance(g.get("definitions"), list):
                some = [plain(d.get("definition")) for d in g["definitions"] if isinstance(d, dict)]
                if some := [x for x in some if re.search(r"\w", x)]:
                    out.append((plain(g.get("partOfSpeech")).lower()[:30] or "word", some))
    return out


def chosen(found):
    """At most three meanings: two of the first entry and one of the next. Old and odd ones only when there is nothing else."""
    found = [e for e in found if e[0] not in ODD] or found
    found = [(part, new) for part, some in found if (new := [x for x in some if not OLD.match(x)])] or found
    first = [(found[0][0], found[0][1][:2])]
    return first + [(part, some[:3 - len(first[0][1])][:1]) for part, some in found[1:2]]


def section(source, title, level=2):
    """The lines below "==English==", up to the next heading that is as high."""
    out, on = [], False
    for line in source.splitlines():
        if head := re.fullmatch(r"(={2,6})([^=]+)\1\s*", line):
            if on and len(head[1]) <= on:
                break
            if not on and head[2].strip() == title and (not level or len(head[1]) == level):
                on = len(head[1])
                continue
        if on:
            out.append(line)
    return "\n".join(out)


def terms(inside, word):
    """The words in "en|cheerful|content<q:formal>|q2=rare|Thesaurus:happy"."""
    parts, named = [], {}
    for p in inside.split("|")[1:]:
        if m := re.match(r"\s*([a-z]+\d*)\s*=(.*)", p, re.S):
            named[m[1]] = m[2]
        else:
            parts.append(p.strip())
    out, n = [], 0
    for p in parts:
        if p == ";":
            continue
        n += 1
        about = " ".join([*re.findall(r"<(?:q|qq|l|ll|lb):([^<>]*)>", p), *(named.get(f"{k}{n}", "") for k in ("q", "qq", "l", "ll", "lb"))])
        p = re.sub(r"<[^<>]*>", "", re.sub(r"\[\[(?:[^\[\]|]*\|)?([^\[\]|]*)\]\]", r"\1", p)).replace("\u2019", "'").strip()
        for p in map(str.strip, p.split(",")):              # "big,large" is two of them
            if WORD.fullmatch(p) and len(p) <= 40 and p.casefold() != word.casefold() and not RUDE.search(about):
                out.append(p)
    return list(dict.fromkeys(out))


def linked(text, word):
    """The words in a list of links."""
    out = []
    for m in LINKED.finditer(text):
        inside = m[1] if m[1] is not None else f"|{m[2]}"
        if m[0].startswith("{{ws|") and not re.match(r"[a-z]{2,3}\|", inside):       # older pages leave the language out
            inside = "|" + inside
        some = terms(inside, word)
        out += some if m[0].startswith("{{col") else some[:1]
    return list(dict.fromkeys(out))


def synonyms(source, language, word):
    """([words for one meaning, words for the next, ...], the title of a thesaurus page or "")."""
    page = section(source, language)
    groups = [g for m in LISTED.finditer(INNER.sub(r"\1", page)) if (g := terms(m[1], word))]
    if not groups and (some := linked(section(page, "Synonyms", 0), word)):
        groups = [some]
    more = re.search(r"\bThesaurus:([^|\[\]{}#<>\n]{1,40})", page)
    return groups, more[1].strip() if more and WORD.fullmatch(more[1].strip()) else ""
