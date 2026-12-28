"""Whose headlines there are, and a small strict reader for the feeds they come in: RSS 2.0, RSS 1.0 (DW) and Atom.

Python's own XML readers follow what a file declares about itself, and a few lines of that can grow into gigabytes. This one knows no declarations:
a file with a DOCTYPE is refused, and only the five entities that every XML has, and numbers, become letters. Each letter is looked at a fixed number of times.
"""
import html
import re
import unicodedata
from collections import namedtuple
from datetime import datetime, timedelta, timezone

# said: how a sentence begins that tells what they wrote. pages: where their own pages are, so no other link is passed on.
Paper = namedtuple("Paper", "said pages news tech", defaults=("",))
PAPERS = {
    "BBC": Paper("The BBC", ("bbc.com", "bbc.co.uk"), "https://feeds.bbci.co.uk/news/rss.xml", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
    "The Guardian": Paper("The Guardian", ("theguardian.com",), "https://www.theguardian.com/world/rss", "https://www.theguardian.com/uk/technology/rss"),
    "DW": Paper("DW", ("dw.com",), "https://rss.dw.com/rdf/rss-en-top"),
    "France 24": Paper("France 24", ("france24.com",), "https://www.france24.com/en/rss"),
    "NPR": Paper("NPR", ("npr.org",), "https://feeds.npr.org/1001/rss.xml", "https://feeds.npr.org/1019/rss.xml"),
    "Al Jazeera": Paper("Al Jazeera", ("aljazeera.com",), "https://www.aljazeera.com/xml/rss/all.xml"),
    "Ars Technica": Paper("Ars Technica", ("arstechnica.com",), "", "https://feeds.arstechnica.com/arstechnica/index"),
    "Tagesschau": Paper("Tagesschau", ("tagesschau.de",), "https://www.tagesschau.de/index~rss2.xml")}
Item = namedtuple("Item", "paper title summary link at")       # at: when it came out, in UTC, or None

MOST, DEEP = 60, 40             # items of one feed, and how far things may lie in each other
FIELD, TAG = 6000, 20_000       # letters of one field that are kept, and that one tag may have
TITLE, SUMMARY = 160, 600       # letters that are told
TAGGED = re.compile(r"<(/?)([^\W\d][\w.:-]*)((?:\s+[\w.:-]+\s*=\s*(?:\"[^\"<]*\"|'[^'<]*'))*)\s*(/?)>")
ATTRIBUTE = re.compile(r"([\w.:-]+)\s*=\s*(?:\"([^\"<]*)\"|'([^'<]*)')")
ENTITY = re.compile(r"&(?:#(\d{1,7})|#x([0-9a-fA-F]{1,6})|(amp|lt|gt|quot|apos));")
KINDS = {"rss": "item", "rdf:RDF": "item", "feed": "entry"}
FIELDS = {"title": "title", "link": "link", "description": "summary", "summary": "summary", "pubDate": "at", "dc:date": "at", "published": "at", "updated": "changed"}
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
ZONES = dict(z=0, gmt=0, ut=0, utc=0, bst=1, cet=1, cest=2, est=-5, edt=-4, cst=-6, cdt=-5, mst=-7, mdt=-6, pst=-8, pdt=-7)


class Odd(ValueError):
    """No feed, or a broken one."""


def letters(text):
    """The entities of XML. What a file made up itself stays as it is written."""
    def one(m):
        n = int(m[1]) if m[1] else int(m[2], 16) if m[2] else 0
        return dict(amp="&", lt="<", gt=">", quot='"', apos="'")[m[3]] if m[3] else chr(n) if 0 < n < 0x110000 and not 0xD800 <= n < 0xE000 else " "
    return ENTITY.sub(one, text)


def pieces(text):
    """("open", name, attributes), ("close", name, ""), ("text", "", what it says), one after the other."""
    at = 0
    while at < len(text):
        if text[at] != "<":
            end = text.find("<", at)
            end = len(text) if end < 0 else end
            yield "text", "", letters(text[at:min(end, at + 2 * FIELD)])
            at = end
        elif text.startswith("<![CDATA[", at):
            end = text.find("]]>", at)
            if end < 0:
                raise Odd("it ends in the middle")
            yield "text", "", text[at + 9:min(end, at + 9 + FIELD)]
            at = end + 3
        elif text.startswith(("<!--", "<?"), at):
            mark = "-->" if text[at + 1] == "!" else "?>"
            end = text.find(mark, at + 2 + 2 * (mark == "-->"))
            if end < 0:
                raise Odd("it ends in the middle")
            at = end + len(mark)
        elif text.startswith("<!", at):
            raise Odd("it declares things of its own")
        else:
            m = TAGGED.match(text, at, at + TAG)
            if not m or m[1] and (m[3] or m[4]):
                raise Odd("there is a tag that is none")
            yield ("close" if m[1] else "open"), m[2], m[3]
            if m[4]:
                yield "close", m[2], ""
            at = m.end()


def entries(text):
    """The items of a feed as dicts of raw text, in its own order."""
    out, path, now, field = [], [], None, ""       # field: which one we are in. It lies right below the item, so the title of a picture in it is not its title
    kind = depth = None
    for what, name, said in pieces(text):
        if what == "open":
            if not path:
                if kind or name not in KINDS:
                    raise Odd("it is no feed")
                kind = KINDS[name]
            path.append(name)
            if len(path) > DEEP:
                raise Odd("it is too deep")
            if now is None and name == kind:
                now, depth = {}, len(path)
            elif now is not None and len(path) == depth + 1:
                field = FIELDS.get(name, "")
                field = "" if field in now else field
                if field:
                    now[field] = ""
                if name == "link" and kind == "entry":
                    has = {k: letters(a or b) for k, a, b in ATTRIBUTE.findall(said)}
                    if has.get("rel", "alternate") == "alternate" and has.get("href"):
                        now["link"] = has["href"]
                    else:
                        now.pop("link", None) if field else None        # a link to the picture. The one to the page may still come
                    field = ""
        elif what == "close":
            if not path or path.pop() != name:
                raise Odd("its tags do not fit together")
            if now is not None and len(path) < depth:
                out.append(now)
                now = None
                if len(out) == MOST:
                    return out
            elif now is not None and len(path) == depth:
                field = ""
        elif not path and said.strip(" \t\r\n\ufeff"):
            raise Odd("it is no feed")
        elif field and len(now[field]) < FIELD:
            now[field] = (now[field] + said)[:FIELD]
    if path or not kind:
        raise Odd("it ends in the middle")
    return out


def plain(text, most):
    """Words and nothing else: no HTML, no addresses, no character that is not seen, on one line, and not too long."""
    text = text[:FIELD]
    for _ in range(2):                          # "&amp;lt;b&amp;gt;" is a tag as well, one layer further down
        text = re.sub(r"(?is)<(script|style)\b[^<>]*>.*?(?:</\1\s*>|\Z)", " ", text)
        text = re.sub(r"(?i)</?(?:a|b|i|em|strong|span|u|sup|sub)\b[^<>]*>", "", text)      # within a word or a sentence
        text = html.unescape(re.sub(r"<[a-zA-Z/!?][^<>]*(?:>|\Z)", " ", text))
    text = re.sub(r"<[a-zA-Z/!?][^<>]*(?:>|\Z)", " ", text)
    text = "".join(" " if c.isspace() else "" if unicodedata.category(c)[0] == "C" else c for c in text)
    text = re.sub(r"(?i)\b(?:https?://|www\.)\S+", "(a link)", text)
    text = re.sub(r"[\"“”„«»]", "'", text)      # it is told between double quotes, so it cannot end them
    text = " ".join(text.split())
    if len(text) <= most:
        return text
    cut = text[:most]
    return (cut.rsplit(" ", 1)[0] if " " in cut[most // 2:] else cut).rstrip(" ,;:.-") + " ..."


def moment(text):
    """"Thu, 24 Dec 2026 09:40:34 -0500" or "2026-12-24T09:40:34Z" in UTC. None when it is neither, or has no zone: then nobody knows when it was."""
    text = text.strip()[:60]
    m = re.fullmatch(r"(?:[a-z]{3,9},? +)?(\d{1,2}) +([a-z]{3})[a-z]* +(\d{4}) +(\d\d):(\d\d)(?::(\d\d))? *([a-z]{1,4}|[+-]\d{4})", text, re.I | re.A)
    try:
        if m:
            zone = m[7].lower()
            ahead = timedelta(hours=ZONES[zone]) if zone in ZONES else (-1 if zone[0] == "-" else 1) * timedelta(hours=int(zone[1:3]), minutes=int(zone[3:]))
            at = datetime(int(m[3]), MONTHS.index(m[2].lower()) + 1, int(m[1]), int(m[4]), int(m[5]), int(m[6] or 0), tzinfo=timezone(ahead))
        else:
            at = datetime.fromisoformat(text)
        return at.astimezone(timezone.utc) if at.tzinfo else None
    except (ValueError, OverflowError):
        return None


def page(link, paper):
    """The address of its page, if it is on the publisher's own site and there is nothing odd in it. Else nothing."""
    m = re.fullmatch(r"https?://([a-z0-9.-]+)(/[\w./~%?&=+,;:@-]{0,300})?", link.strip(), re.I | re.A)
    if not m or not any(("." + m[1].lower()).endswith("." + own) for own in PAPERS[paper].pages):
        return ""
    return "https://" + m[1].lower() + (m[2] or "/")


def read(text, paper, now):
    """The items of a feed, ready to be told. A time that is still to come is none."""
    out = []
    for x in entries(text):
        title, at = plain(x.get("title", ""), TITLE), moment(x.get("at", "") or x.get("changed", ""))
        if title:
            out.append(Item(paper, title, plain(x.get("summary", ""), SUMMARY), page(x.get("link", ""), paper), at if at and at <= now + timedelta(minutes=10) else None))
    return out
