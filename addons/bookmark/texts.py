"""What a person would read out of a file: [Row], sentence by sentence, with the headings marked and without menus, links, code and pictures.

    rows(path)      reads it. Odd says why there is nothing to read

Word, LibreOffice and EPUB files are zips with markup in them. One forgiving reader goes through all of it: it fetches nothing and knows no entities of a file's own.
"""
import re
import zipfile
from collections import namedtuple
from html.parser import HTMLParser

Row = namedtuple("Row", "text head new")        # head: is it a heading. new: does a paragraph begin here
KINDS = {"txt", "text", "md", "markdown", "htm", "html", "xhtml", "docx", "odt", "epub"}
FILE, INNER, LETTERS = 60_000_000, 12_000_000, 6_000_000       # the most of one file, of one thing in a zip, and of all its text
LONGEST = 420                                   # letters. What has no full stop for longer is cut where one breathes
SHORT = re.compile(r"(?:\b(?:Mr|Mrs|Ms|Dr|Prof|St|Jr|Sr|vs|No|Nr|Fig|Inc|Ltd|Co|approx|e\.g|i\.e|z\.B|d\.h|U\.S|U\.K)|(?:^|\s)[A-Z]|^\d{1,3})\.$")         # a full stop that ends no sentence
ROMAN = re.compile(r"[IVXLC]+[.:]?")
CHAPTER = re.compile(r"(?i)(?:chapter|part|book|section|appendix|kapitel|teil)\s+(?:\d{1,3}|[ivxlc]+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b[^.!?]{0,60}[.:]?|(?:prologue|epilogue|preface|foreword|introduction|vorwort)[.:]?")
MARK = re.compile(r"(?:[-*+\u2022\u2023\u25aa]|\d{1,3}[.)])\s+")


class Odd(RuntimeError):
    """Why there is nothing to read out, in plain words."""


# ---- words -----------------------------------------------------------------
def tidy(text):
    """One line as it can be said. A long unbroken run of signs is a link, a key or a number nobody wants to hear, and a key must not be said at all."""
    text = re.sub(r"[\u00ad\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff\ufffc\x00-\x08\x0e-\x1f]", "", text)
    text = re.sub(r"(?i)\b(?:https?://|www\.)[^\s<>]+", lambda m: "a link" + re.search(r"[).,;:!?\"'\u201d]*$", m[0])[0], text)
    text = re.sub(r"[A-Za-z0-9+/_=-]{32,}", lambda m: "a long code" if re.search(r"\d", m[0]) else "" if re.fullmatch(r"[_=+/-]+", m[0]) else m[0], text)
    text = re.sub(r"\[(?:\d{1,3}|edit|citation needed)\]", "", text)
    return " ".join(text.split())


def sentences(text):
    out = []
    for bit in re.split(r"(?<=[.!?\u2026])[\"\u201d\u2019')\]]*\s+(?=[\"\u201c\u201e\u2018'(\[\u00bf\u00a1]*[^\W_a-z])|(?<=[\u3002\uff01\uff1f])", spared(text)):
        if out and SHORT.search(out[-1]):
            out[-1] += " " + bit
        elif bit.strip():
            out.append(bit.strip())
    return [x for s in out for x in cut(s)]


def spared(text):
    """The split takes away what it splits at, so a closing quote goes in front of its full stop. Nobody hears the difference."""
    return re.sub(r"([.!?\u2026])([\"\u201d\u2019')\]]+)(?=\s)", r"\2\1", text)


def cut(s):
    out = []
    while len(s) > LONGEST:
        at = max(s.rfind(x, 80, LONGEST) for x in (", ", "; ", ": "))
        at = at + 1 if at > 0 else s.rfind(" ", 80, LONGEST)
        at = at if at > 0 else LONGEST
        out.append(s[:at].strip())
        s = s[at:].strip()
    return out + [s] * bool(s)


def headed(text):
    """A heading as one says it: CAPITALS would be spelled by some voices, and without a full stop it runs into the next sentence."""
    if text.isupper() and len(text) > 4:
        text = " ".join(w if ROMAN.fullmatch(w) and n else w.capitalize() if not n else w.lower() for n, w in enumerate(text.split()))
    return text if text[-1:] in ".!?:" else text + "."


def made(blocks):
    """[Row] from [(is it a heading, text)]."""
    out, size = [], 0
    for head, text in blocks:
        text = tidy(text)
        if not re.search(r"\w", text):
            continue
        size += len(text)
        if size > LETTERS:
            raise Odd("it is too long for me")
        if head and len(text) <= 200:
            out.append(Row(headed(text), True, True))
        else:
            text += "" if re.search(r"[.!?:;,\u2026\u3002\uff01\uff1f][\"\u201d\u2019')\]]*$", text) else "."         # or it runs into the next one
            out += [Row(s, False, not n) for n, s in enumerate(sentences(text))]
    if not out:
        raise Odd("there is no text in it")
    return out


# ---- plain text and Markdown -----------------------------------------------
def decoded(raw):
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16", "replace")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:              # older than UTF-8
            text = raw.decode("cp1252", "replace")
    if "\0" in text[:4000]:
        raise Odd("it is not text")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def inline(text):
    """Markdown inside a line: a link is its words, a picture is nothing. Every rule here has a longest length, or an odd file could take minutes."""
    text = re.sub(r"!\[[^\]\n]{0,300}\]\([^)\n]{0,2000}\)|<!--.{0,500}?-->", "", text)
    text = re.sub(r"\[([^\[\]\n]{1,300})\](?:\([^()\s]{0,2000}(?:\([^()\s]{0,200}\)[^()\s]{0,200})?(?: \"[^\"\n]{0,200}\")?\)|\[[^\[\]\n]{0,100}\])", r"\1", text)
    text = re.sub(r"</?[A-Za-z][^<>\n]{0,200}>", "", text)
    text = re.sub(r"(?<!`)`{1,3}([^`\n]{1,300})`{1,3}", r"\1", text)
    return re.sub(r"(?<!\w)(\*{1,3}|_{1,3}|~~)(?=\S)([^\n]{0,300}?\S)\1(?!\w)", r"\2", text)


def menu(raw):
    """A line that is nothing but links, such as a table of contents."""
    left = re.sub(r"!?\[[^\[\]\n]{0,300}\]\([^()\n]{0,2000}\)", "", raw)
    return left != raw and not re.search(r"\w{2}", MARK.sub("", left.strip()))


def markdown(text):
    text = re.sub(r"\A---\n.*?\n(?:---|\.\.\.)\n", "", text, count=1, flags=re.S)      # what stands about the file at its top
    out, had, code = [], [], ""

    def close():
        had and out.append((False, " ".join(had)))
        had.clear()
    for raw in text.split("\n"):
        line = re.sub(r"^\s*(?:>\s?)+", "", raw).strip()
        if fence := re.match(r"(`{3,}|~{3,})", line):
            if not code:
                close()
                out.append((False, "Some code, left out."))
                code = fence[1]
            elif line.startswith(code):
                code = ""
        elif code:
            continue
        elif not line or re.fullmatch(r"\[[^\]]+\]:\s.*|(?:[-*_]\s*){3,}|\|?[\s:|-]+\|[\s:|-]*", line) or menu(line):
            if had and re.fullmatch(r"-{2,}", line) and len(had) == 1:          # underlined, so it was a heading
                out.append((True, had.pop()))
            close()
        elif re.fullmatch(r"=+|--", line) and had:
            out.append((True, " ".join(had)))
            had.clear()
        elif m := re.match(r"#{1,6}\s+(.+?)\s*#*$", line):
            close()
            out.append((True, inline(m[1])))
        elif line.startswith("|") and line.endswith("|") and len(line) > 2:
            close()
            out.append((False, ", ".join(filter(None, (inline(c).strip() for c in line[1:-1].split("|")))) + "."))
        else:
            if MARK.match(line):
                close()
                line = re.sub(r"^\[[ xX]\]\s+", "", line if line[0].isdigit() else MARK.sub("", line, count=1))
            had.append(inline(line))
    close()
    return out


def plain(text):
    """A text without any markup. Its lines are wrapped, and an empty one ends a paragraph, or each line is a paragraph of its own."""
    lines = [x.strip() for x in text.split("\n")]
    full = sorted(map(len, filter(None, lines)))
    wrapped = bool(full) and full[int(.95 * (len(full) - 1))] <= 100 and "" in lines
    out, had = [], []

    def close():
        if had:
            whole = re.sub(r"(?<=[^\W\d_])- (?=[a-z])", "-", " ".join(had)) if len(had) > 1 else had[0]
            out.append((len(had) == 1 and title(whole), whole))
        had.clear()
    for line in lines:
        if had and len(had) == 1 and re.fullmatch(r"={3,}|-{3,}|~{3,}", line):
            out.append((True, had.pop()))
        elif not line or re.fullmatch(r"[\W_]+", line):
            close()
        else:
            if not wrapped or MARK.match(line) or len(had) == 1 and CHAPTER.fullmatch(had[0]):
                close()
            had.append(line)
    close()
    return out


def title(line):
    """A line that stands alone: short, without a full stop, and begun like a title. "Yes," he said" is none."""
    words = line.split()
    return bool(CHAPTER.fullmatch(line) or ROMAN.fullmatch(line) or len(words) <= 10 and len(line) <= 80 and re.match(r"[\d(]*[.)]?\s*[^\W\d_]", line) and not re.search(r"[.!?,;:\"\u201d\u2019')\u2026-]$", line)
                and (line.isupper() or line[0].isdigit() or line[:1].isupper()) and not MARK.match(line) or re.fullmatch(r"\d{1,2}[.)]\s+[A-Z][^.!?]{2,60}", line) and len(words) <= 8)


# ---- markup ----------------------------------------------------------------
def without(text, begins, ends):
    """The text without what lies between these. One that never ends takes nothing with it but its own first sign."""
    out, at = [], 0
    for m in re.finditer(begins, text):
        if m.start() < at:
            continue
        out.append(text[at:m.start()])
        end = text.find(ends, m.end())
        if end < 0:
            return "".join(out) + re.sub(begins, "", text[m.end():])
        at = end + len(ends)
    return "".join(out) + text[at:]


def closed(text):
    """Only tags that end before the next one begins. Older Pythons take minutes over a file full of others."""
    text = without(text, "<!--", "-->")
    return re.sub(r"<(?![^<>]{0,20000}>)", "&lt;", text)


class Page(HTMLParser):
    """HTML as (heading, text, how much of it is links, is it in the article). Tags that never end do no harm: an outer one that ends closes them."""
    AWAY = set("script style nav footer aside form button select option menu template noscript svg math iframe object audio video canvas dialog head".split())
    BLOCK = set("p div section article main header li ul ol dl dt dd table tr blockquote figure figcaption pre address hr h1 h2 h3 h4 h5 h6 body title".split())
    EMPTY = set("br hr img input meta link area base col embed source track wbr".split())
    ROLES = {"navigation", "menu", "menubar", "banner", "contentinfo", "complementary", "search", "toolbar", "dialog"}

    def __init__(self, strict=True):
        super().__init__(convert_charrefs=True)
        self.strict, self.stack, self.out, self.now, self.links = strict, [], [], [], 0
        self.away = self.linked = self.inside = 0
        self.head = False

    def close_block(self):
        text = " ".join("".join(self.now).split())
        if text:
            self.out.append((self.head, text, self.links / max(1, len(text)), self.inside > 0))
        self.now, self.links = [], 0

    def handle_starttag(self, tag, attrs):
        has = dict(attrs)
        if tag == "body":                       # whatever was not ended before it ends here
            self.stack, self.away, self.linked, self.inside = [], 0, 0, 0
        if tag in self.BLOCK:
            self.close_block()
            self.head = bool(re.fullmatch("h[1-6]", tag))
        if tag == "br":
            self.now.append(" ")
        if tag in ("td", "th") and "".join(self.now).strip():
            self.now.append(", ")
        if tag in self.EMPTY:
            return
        gone = tag in ("script", "style", "head", "template") or self.strict and (tag in self.AWAY or has.get("role") in self.ROLES or "hidden" in has or has.get("aria-hidden") == "true"
                                                                                  or re.search(r"display:\s*none", has.get("style") or ""))
        kind = (tag, bool(gone), tag == "a" and "href" in has, tag in ("article", "main") or has.get("role") == "main")
        self.stack.append(kind)
        self.away, self.linked, self.inside = self.away + kind[1], self.linked + kind[2], self.inside + kind[3]

    def handle_startendtag(self, tag, attrs):
        if tag in self.EMPTY:
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in self.BLOCK:
            self.close_block()
            self.head = False
        if any(k[0] == tag for k in self.stack[-60:]):
            while self.stack:
                kind = self.stack.pop()
                self.away, self.linked, self.inside = self.away - kind[1], self.linked - kind[2], self.inside - kind[3]
                if kind[0] == tag:
                    break

    def handle_data(self, data):
        if not self.away:
            self.now.append(data)
            self.links += len(" ".join(data.split())) if self.linked else 0


def markup(text, book=False):
    """book: a chapter of a book. It has no menus, and a short text is no reason to look again."""
    def read(strict):
        page = Page(strict)
        page.feed(closed(text))
        page.close()
        page.close_block()
        return [x for x in page.out if x[2] < .7 or x[0] and x[2] <= 1 and len(x[1]) > 3]       # what is nearly all links is a menu. A heading may be one
    size = lambda some: sum(len(x[1]) for x in some if not x[0])
    some = read(True)
    if not book and size(some) < 200:
        some = max(some, read(False), key=size)         # a menu that never ends, or a page that calls all of it a form
    part = [x for x in some if x[3]]
    some = part if size(part) > .35 * size(some) else some
    return [(head, words) for head, words, *_ in some]


# ---- files that are zips ----------------------------------------------------
def member(z, name):
    try:
        with z.open(name) as f:
            raw = f.read(INNER + 1)
    except KeyError:
        raise Odd("it is damaged")
    if len(raw) > INNER:
        raise Odd("it is too big for me")
    return raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")


class Office(HTMLParser):
    """The text of a Word or LibreOffice file. What was struck out, comments, fields and the table of contents are not read."""
    AWAY = {"w:del", "w:movefrom", "w:instrtext", "mc:fallback", "text:tracked-changes", "office:annotation", "text:note", "text:table-of-content", "text:sequence-decls", "office:forms"}
    PARA = {"w:p", "text:p", "text:h"}

    def __init__(self, styles=None):
        super().__init__(convert_charrefs=True)
        self.styles, self.out, self.now = styles or {}, [], []
        self.gone, self.inside, self.row, self.kind, self.on = [], [], None, "", False

    def handle_startendtag(self, tag, attrs):       # <w:p/> has no text, and <w:del/> strikes out nothing that comes
        if tag in ("w:tab", "w:br", "w:cr", "text:s", "text:tab", "text:line-break"):
            self.now.append(" ")
        elif tag == "w:nobreakhyphen":
            self.now.append("-")
        elif tag == "w:pstyle":
            self.kind = self.styles.get(dict(attrs).get("w:val"), "")

    def handle_starttag(self, tag, attrs):
        if tag in self.AWAY:
            self.gone.append(tag)
        elif self.gone:
            return
        elif tag in self.PARA:
            self.inside.append((self.now, self.kind))           # a text box lies inside a paragraph
            self.now, self.kind = [], "head" if tag == "text:h" else ""
        elif tag in ("w:tr", "table:table-row"):
            self.row = []
        elif tag == "w:pstyle":
            self.handle_startendtag(tag, attrs)
        self.on = tag == "w:t" if tag.startswith("w:") else self.on

    def handle_endtag(self, tag):
        if self.gone:
            if tag == self.gone[-1]:
                self.gone.pop()
        elif tag == "w:t":
            self.on = False
        elif tag in self.PARA and self.inside:
            text = "".join(self.now).strip()
            if text and self.kind != "toc":
                if self.row is None:
                    self.out.append((self.kind == "head", text))
                else:
                    self.row.append(text)
            self.now, self.kind = self.inside.pop()
        elif tag in ("w:tr", "table:table-row") and self.row is not None:
            self.row and self.out.append((False, ", ".join(self.row) + "."))
            self.row = None

    def handle_data(self, data):
        if not self.gone and self.inside and (self.on or self.odt):
            self.now.append(data)
    odt = False


def office(z, kind):
    if kind == "docx":
        styles = {}
        if "word/styles.xml" in z.namelist():
            for m in re.finditer(r"(?s)<w:style\b([^>]*)>(.*?)</w:style>", member(z, "word/styles.xml")):
                known, name = re.search(r'w:styleId="([^"]*)"', m[1]), re.search(r'<w:name\s+w:val="([^"]*)"', m[2])
                if known and name:
                    name = name[1].casefold()
                    styles[known[1]] = "head" if name.startswith(("heading", "title")) else "toc" if name.startswith("toc") else ""
        page, text = Office(styles), member(z, "word/document.xml")
    else:
        page, text = Office(), member(z, "content.xml")
        page.odt = True
    page.feed(closed(text))
    page.close()
    return page.out


def tags(text, name):
    """The attributes of each such tag, whatever stands in front of its name."""
    for m in re.finditer(rf"(?s)<(?:[\w.-]+:)?{name}\b([^<>]*)>", text):
        yield {k.casefold(): a or b for k, a, b in re.findall(r"""([\w:.-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""", m[1])}


def inside(base, to):
    """Where that leads in the zip: %20 is a space, and .. goes up."""
    to = re.sub(rb"%([0-9A-Fa-f]{2})", lambda m: bytes([int(m[1], 16)]), to.split("#")[0].encode()).decode("utf-8", "replace")
    out = []
    for p in (base + "/" + to).split("/"):
        out = out[:-1] if p == ".." else out + [p] * (p not in ("", "."))
    return "/".join(out)


def epub(z):
    names = set(z.namelist())
    top = next((x.get("full-path", "") for x in tags(member(z, "META-INF/container.xml"), "rootfile")), "")
    text, base = member(z, top), top.rpartition("/")[0]
    things = {x.get("id"): x for x in tags(text, "item")}
    order = [things[x["idref"]] for x in tags(text, "itemref") if x.get("idref") in things and x.get("linear") != "no"]
    order = [inside(base, x.get("href", "")) for x in order if "nav" not in x.get("properties", "").split() and "html" in x.get("media-type", "html")]
    if "META-INF/encryption.xml" in names and {x.get("uri", "") for x in tags(member(z, "META-INF/encryption.xml"), "CipherReference")} & set(order):
        raise Odd("it is locked by the shop it came from")
    out, size = [], 0
    for name in dict.fromkeys(order):
        if name in names:
            some = markup(member(z, name), book=True)
            size += sum(len(x[1]) for x in some)
            if size > LETTERS:
                raise Odd("it is too long for me")
            out += some
    return out


def rows(path):
    kind = path.suffix[1:].casefold()
    if kind not in KINDS:
        raise Odd("I cannot read PDF files part by part" if kind == "pdf" else "that is no kind of file I can read out")
    if path.stat().st_size > FILE:
        raise Odd("it is too big for me")
    if kind in ("docx", "odt", "epub"):
        try:
            with zipfile.ZipFile(path) as z:
                return made(epub(z) if kind == "epub" else office(z, kind))
        except (zipfile.BadZipFile, zipfile.LargeZipFile, EOFError, NotImplementedError, ValueError) as e:
            raise Odd("it is damaged") from e
        except Odd:
            raise
        except RuntimeError as e:               # that is what zipfile says of a password
            raise Odd("it is locked with a password") from e
        except Exception as e:                  # zlib.error, which cannot be named here
            if type(e).__name__ == "error":
                raise Odd("it is damaged") from e
            raise
    if path.stat().st_size > INNER:
        raise Odd("it is too big for me")
    text = decoded(path.read_bytes())
    return made(markup(text) if "htm" in kind else markdown(text) if kind in ("md", "markdown") else plain(text))
