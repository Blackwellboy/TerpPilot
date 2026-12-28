"""From page to page and from result to result, without a model: "next page", "go to page 3", "load more", "next result", "back to the results",
"open the first three in new tabs".

The upper half only looks at rows and addresses and gives an answer, or nothing when it is not certain: then the planner takes it. An arrow alone
is never a next page: a carousel, a calendar and a checkout have one, too. It needs page numbers beside it, or an address that counts pages.
The last list of each tab is kept in memory for half an hour, never in a file, and never from a private window or a site he hides."""
import contextlib
import copy
import re
import threading
import time
from urllib.parse import parse_qsl, unquote, urljoin, urlsplit

import disguise
import effects
import page as pages
import reflex
import surf
import undo
import webstate
import words
from page import comtypes                   # through there, because it first says how this program uses threads
from pc import Trouble
from pilot import Stop, Unsure

# ---- his words ----------------------------------------------------------------
GO = r"(?:(?:go|move|skip|turn|take me|bring me|jump) (?:on |over |ahead )?to |show me |show |open |click(?: on)? |load |get )?(?:the )?"
RESULTS = r"(?: (?:of|with) (?:the )?(?:results|search results|list|products|items|listings))?"
NTH = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}
TURN = re.compile(rf"{GO}(?P<way>next|previous|prev) (?:results )?page{RESULTS}")
BACKWARDS = re.compile(r"(?:go )?back (?:a|one) page of (?:the )?results")
PAGE = re.compile(rf"(?:{GO}(?:results )?page (?:number )?(?P<n>\w+(?: \w+)?)|{GO}(?P<nth>{'|'.join(NTH)}) page){RESULTS}")
THINGS = r"(?:results|search results|items|products|listings|posts|articles|offers|entries)"
MORE = re.compile(rf"(?:load|fetch)(?: me)?(?: some)? more(?: (?:of )?(?:the |these )?{THINGS})?|(?:show|get|give|see)(?: me)?(?: some)? more (?:of (?:the |these )?)?{THINGS}|more (?:search )?results")
ONE = r"(?:result|search result|hit on the list|(?:one|item|link|article|product|listing) (?:in|on|from|of) (?:the |that |this |my )?(?:list|results|search results))"
STEP = re.compile(rf"{GO}(?P<way>next|previous|prev) {ONE}")
BACK = re.compile(r"(?:(?:go|take me|bring me|get|get me|let's go|jump) )?back to (?:the |my |those |that )?(?:search results|results|results page|search results page|result list|list of results|results list)|show me the results again")
SOME = re.compile(rf"open(?: up)? (?:the )?(?:first|top) (?P<n>\w+)(?: (?P<what>{THINGS}|links|ones|of them|of those|of these))?(?P<tabs> (?:each )?in (?:(?:their|its) own|a new|new|separate|different|background|other) (?:tabs?|browser tabs))?")
ELSEWHERE = {"n\u00e4chste seite": "next", "page suivante": "next", "la page suivante": "next", "p\u00e1gina siguiente": "next", "la p\u00e1gina siguiente": "next", "siguiente p\u00e1gina": "next", "pr\u00f3xima p\u00e1gina": "next",
             "p\u00e1gina seguinte": "next", "pagina successiva": "next", "prossima pagina": "next", "vorherige seite": "previous", "p\u00e1gina anterior": "previous"}
MOST, KEEP = 10, 1800                       # how many tabs at once, and seconds a list is remembered


def asked_way(said):
    """What these plain words want, as a step, or nothing."""
    go = lambda act, **more: dict(do="trail", act=act, **more)
    if said in ELSEWHERE:
        return go(ELSEWHERE[said])
    if m := TURN.fullmatch(said):
        return go("next" if m["way"] == "next" else "previous")
    if BACKWARDS.fullmatch(said):
        return go("previous")
    if m := PAGE.fullmatch(said):
        n = NTH.get(m["nth"]) if m["nth"] else counted(m["n"])
        return go("page", n=n, more=True) if n else None                    # more: "page twenty" may go on as "page twenty three"
    if MORE.fullmatch(said):
        return go("more", more=True)
    if m := STEP.fullmatch(said):
        return go("next result" if m["way"] == "next" else "previous result")
    if BACK.fullmatch(said):
        return go("results")
    m = SOME.fullmatch(said)
    n = counted(m["n"]) if m and (m["tabs"] or m["what"] in ("results", "search results", "links")) else None
    return go("open", n=n, more=True) if n and n > 1 else None


def counted(said):
    """Three, 3 or twenty five. Not "half" or "max", which are numbers only for a volume."""
    if said.isdecimal():
        return int(said) if 0 < int(said) < 10000 else None
    return reflex.number(said) if said.split()[0] in reflex.NUMBERS or said.split()[0] in reflex.TENS else None


# ---- addresses ------------------------------------------------------------------
NOISE = re.compile(r"(?i)^(?:utm_\w+|gclid|fbclid|msclkid|srsltid|mc_[ce]id|igshid|ref|ref_\w*|_encoding|spm)$")
ADVERT = re.compile(r"(?i)googleadservices\.com/|doubleclick\.net/|/aclk\?|/sspa/|[/.]adclick|[?&]ad_?click|bing\.com/aclick")
COUNTS = re.compile(r"(?i)^(?:p|pg|page|pages|paged|pagenum|page_?(?:no|num|number|index|id)|_pgn|seite|pagina|start|first|from|offset|skip|b|s)$")
STEPS = re.compile(r"(?i)^(?:start|first|from|offset|skip|b|s)$")           # these count results and not pages


def opens(url):
    """A web address that may be opened, by the same rules as desktop.go."""
    try:
        parts = urlsplit(url or "")
        return parts.scheme in ("http", "https") and bool(parts.hostname) and not (parts.username or parts.password) and not re.search(r"[\s\"<>|^`]", url) and len(url) < 2000
    except ValueError:
        return False


TAKES = re.compile(r"(?i)add[-_]?to[-_]?(?:cart|basket|bag|wish-?list|list)|/(?:cart|basket|bag|warenkorb|panier|carrito|carrinho|carrello|wish-?list)/(?:add|remove|update|delete)|/(?:up|down)?vote\?")


def deeds(url, deep=0):
    """Does this address do something by itself once it is opened: into the basket, off a list, out of an account? Also when it only leads on to such a one."""
    try:
        if effects.LEAVES.search(url) or TAKES.search(url) or disguise.acts(url, ""):
            return True
        inside = [v for _, v in parse_qsl(urlsplit(url).query) if re.match(r"(?i)https?://|/\w", v)]
    except ValueError:                          # nobody can say where that leads
        return True
    return deep < 3 and any(deeds(v if "//" in v else "https://x.example" + v, deep + 1) for v in inside)


def stray(row, here):
    """A link that is called Next or More and is not the page's own way on: an advert, another site, or an address that does something."""
    url = row["value"] if row["role"] == "Hyperlink" else ""
    home = lambda x: ".".join((urlsplit(x or "").hostname or "").split(".")[-2:])
    return opens(url) and bool(ADVERT.search(url) or here and home(url) != home(here) or deeds(url))


def same_place(url):
    """An address without what does not matter: https or not, www, the place on the page, where a click came from."""
    try:
        parts = urlsplit(url or "")
        query = sorted((k, v) for k, v in parse_qsl(parts.query, True) if not NOISE.match(k))
        return (parts.hostname or "").removeprefix("www."), unquote(parts.path).rstrip("/"), tuple(query), parts.fragment if parts.fragment[:1] in ("/", "!") else ""
    except ValueError:
        return url, "", (), ""


def numbers_in(url):
    """The address with its numbers taken out, and the numbers."""
    head, _, rest = url.partition("//")
    host, slash, rest = rest.partition("/")
    found = [int(x) for x in re.findall(r"\d{1,9}(?!\d)", rest)]
    return f"{head}//{host}{slash}" + re.sub(r"\d{1,9}(?!\d)", "\0", rest), found


def counting(links):
    """What turns a page's number into its address, learned from at least two numbered links that differ in one number only: page=2, start=20, /page/2. Or nothing."""
    known = [(n, *numbers_in(url)) for n, url in links.items()]
    for a in range(len(known)):
        for b in range(a + 1, len(known)):
            (n, plan, one), (m, other, two) = known[a], known[b]
            differ = [i for i, (x, y) in enumerate(zip(one, two)) if x != y] if plan == other and len(one) == len(two) else []
            if len(differ) != 1:
                continue
            at = differ[0]
            each, left = divmod(two[at] - one[at], m - n)
            start = one[at] - each * n
            if left or each < 1:
                continue

            def make(k):
                values = iter([start + each * k if i == at else x for i, x in enumerate(one)])
                return re.sub("\0", lambda _: str(next(values)), plan) if start + each * k >= 0 else None
            if sum(make(k) == url for k, url in links.items()) >= max(2, len(links) - 1):       # page 1 often has no number at all
                return make
    return None


def paged(url, here):
    """Which number this address gives a page of the list at here, as (key, number), or nothing: it has to be the same list, and a word that counts."""
    try:
        a, b = urlsplit(url or ""), urlsplit(here or "")
    except ValueError:
        return None
    if not opens(url) or a.hostname != b.hostname:
        return None
    path = re.compile(r"(?i)/(?:page|seite|pagina|p|pg)[/-]?(\d{1,5})/?$")
    m, had = path.search(a.path), path.search(b.path)
    if m and path.sub("", a.path).rstrip("/") == path.sub("", b.path).rstrip("/"):
        return "/page", int(m[1]), int(had[1]) if had else 1
    if a.path.rstrip("/") != b.path.rstrip("/"):
        return None
    new, old = dict(parse_qsl(a.query, True)), dict(parse_qsl(b.query, True))
    key = next((k for k, v in new.items() if COUNTS.match(k) and re.fullmatch(r"\d{1,6}", v) and old.get(k) != v and (k not in old or old[k].isdigit())), None)
    if not key or any(new.get(k) != old.get(k) for k in ("q", "query", "search", "k", "term")):
        return None                             # another search is another list
    return key, int(new[key]), int(old[key]) if key in old else 0 if STEPS.match(key) else 1


# ---- the page's own pager -------------------------------------------------------
strong = lambda text: re.compile(rf"(?i)(?:{text})")
PAGES = r"(?:page|results?(?: page)?|posts?|entries|articles|items)"
NEXT = strong(rf"(?:go to |to |zur |aller \u00e0 la |ir a la |ir para a |vai alla )?(?:the )?(?:next {PAGES}|older(?: {PAGES})?|n\u00e4chste seite|n\u00e4chsten seite|\u00e4ltere (?:beitr\u00e4ge|artikel|eintr\u00e4ge)|page suivante|articles plus anciens|r\u00e9sultats suivants|"
              r"p\u00e1gina siguiente|siguiente p\u00e1gina|entradas (?:m\u00e1s )?antiguas|pagina successiva|prossima pagina|pagina seguente|articoli meno recenti|post pi\u00f9 vecchi|pr\u00f3xima p\u00e1gina|p\u00e1gina seguinte|p\u00e1gina pr\u00f3xima|(?:postagens|mensagens|posts) (?:mais )?antig[ao]s)")
PREVIOUS = strong(rf"(?:go to |to |zur |aller \u00e0 la |ir a la |ir para a |vai alla )?(?:the )?(?:prev(?:ious)? {PAGES}|newer(?: {PAGES})?|vorherige seite|vorherigen seite|vorige seite|neuere (?:beitr\u00e4ge|artikel|eintr\u00e4ge)|page pr\u00e9c\u00e9dente|articles plus r\u00e9cents|r\u00e9sultats pr\u00e9c\u00e9dents|"
                  r"p\u00e1gina anterior|anterior p\u00e1gina|entradas (?:m\u00e1s )?recientes|pagina precedente|articoli pi\u00f9 recenti|post pi\u00f9 recenti|(?:postagens|mensagens|posts) (?:mais )?recentes)")
NEXT_WORD = strong(r"next|more|weiter|n\u00e4chste[rs]?|vor|suivante?s?|siguientes?|successiv[oaie]|avanti|prossim[oa]|pr\u00f3xim[oa]s?|seguintes?|seguente|arrow ?right|chevron ?right|keyboard arrow right|navigate next|arrow forward")
PREVIOUS_WORD = strong(r"prev|previous|back|zur\u00fcck|vorherige[rs]?|pr\u00e9c\u00e9dente?s?|anterior(?:es)?|precedente|indietro|arrow ?left|chevron ?left|keyboard arrow left|navigate before|arrow back")
NEXT_SIGN, PREVIOUS_SIGN = set("\u203a>\u2192\u276f\u00bb\u25b6\u25ba\u25b8"), set("\u2039<\u2190\u276e\u00ab\u25c0\u25c4\u25c2")
NUMBERED = re.compile(r"(?i)(?P<here>current(?:ly on)?(?: page)?,? (?=page))?(?:(?:go to |current |to |zur |zu |aller \u00e0 la |ir a la |ir para a |vai (?:alla|a) )?(?:page|results? page|seite|p\u00e1gina|pagina)(?: number)?,? ?)?(?P<n>\d{1,5})(?P<now>(?:,| \(|:| -)? ?(?:current(?: page)?|you'?re on this page|is your current page|aktuelle seite|page (?:actuelle|courante)|p\u00e1gina a(?:c)?tual|pagina (?:corrente|attuale)|currently viewing page \d+ of \d+)\)?)?")
PER_PAGE = re.compile(r"(?i)\b(?:(?:items|results|products)? ?per page|pro seite|par page|por p\u00e1gina|per pagina)\b")
OF = re.compile(r"(?i)\b(?:page|seite|p\u00e1gina|pagina) (\d{1,5}) ?(?:of|von|sur|de|di|/) ?([\d.,]{1,7})\b")
RANGE = re.compile(r"(?i)\b\d[\d.,]* ?(?:-|\u2013|to|bis|\u00e0|a) ?\d[\d.,]* (?:of|von|sur|de|di)(?: (?:over|about))? [\d.,]+")
DOTS = re.compile(r"\s*(?:\u2026|\.{2,3}|\u22ef)\s*")
MONTH = re.compile(r"(?i)\b(?:jan|feb|m\u00e4r|mar|apr|avr|ma[iy]|jui?n|jul|ago|aug|ao\u00fb|sep|set|o[ck]t|out|nov|de[cz]|dic|d\u00e9c)\w* ?,? ?(?:20)\d\d\b")
FORM = re.compile(r"(?i)\b(?:check-?out|cart|basket|kasse|warenkorb|panier|carrito|carrello|survey|umfrage|quiz|exam|test|sign-?up|register|registration|onboarding|wizard|apply|application|booking|payment|order|purchase|step \d)\b")
STAGE = re.compile(r"(?i)\b(?:step|schritt|\u00e9tape|paso|passo|passaggio) \d+ ?(?:of|von|sur|de|di|/|:)|\b(?:review|place|complete|confirm) your (?:order|booking|purchase|answers|application)\b|\border (?:summary|total)\b|\?\W*$")
NO_PAGER = re.compile(r"(?i)\b(?:slide|slides|slideshow|step|question|rate|rating|stars?|size|quantity|qty|guests|adults|month|week|photo|image)\b")
PRESS = ("Hyperlink", "Button")


class Pager:
    """What was found: the numbers in one line, which one is showing, the most there are if that is known, and the controls for next and previous."""
    def __init__(self):
        self.numbers, self.now, self.last, self.next, self.previous, self.make = {}, None, None, None, None, None
        self.off = set()                    # "next" or "previous" is there and greyed out


def bare(row):
    """What is written on a control, without the arrows around it."""
    return " ".join(re.sub(r"[\u2039<\u2190\u276e\u00ab\u25c0\u25c4\u25c2\u203a>\u2192\u276f\u00bb\u25b6\u25ba\u25b8_]", " ", row["label"]).split()).strip(" .:")


def side(row):
    """Is this a next or a previous one by its words, and is that certain by itself: ("next", True), or nothing."""
    text = re.sub(r"(?i),? \(?(?:page|seite|p\u00e1gina|pagina) \d+\)?$", "", bare(row))
    if not text:
        signs = set(row["label"].replace(" ", ""))
        return ("next", False) if signs and signs <= NEXT_SIGN else ("previous", False) if signs and signs <= PREVIOUS_SIGN else None
    for rule, what in ((NEXT, ("next", True)), (PREVIOUS, ("previous", True)), (NEXT_WORD, ("next", False)), (PREVIOUS_WORD, ("previous", False))):
        if rule.fullmatch(text):
            return what
    return None


middle = lambda r: (r["at"][1] + r["at"][3]) / 2
real = lambda r: r["at"][2] - r["at"][0] > 2 and r["at"][3] - r["at"][1] > 2
level = lambda r, y: abs(middle(r) - y) <= 16


def far(line):
    """Is the last number only there to say how many there are, "1 2 3 ... 20", and nothing to press?"""
    ns = sorted(line)
    return len(ns) > 2 and ns[-1] - ns[-2] > 1 and line[ns[-1]][0]["role"] not in PRESS and not line[ns[-1]][1]


def lines(rows, here):
    """Every line of page numbers, the most certain one first: rising from left to right, close together, and most of them can be pressed."""
    found, sizes = [], [r for r in rows if r["role"] == "Text" and len(r["label"]) < 30 and PER_PAGE.search(r["label"])]
    for r in rows:
        if any(level(r, middle(x)) and 0 <= r["at"][0] - x["at"][2] < 300 for x in sizes):
            continue                            # "Items per page: 60 120 240" behind the pages
        m = NUMBERED.fullmatch(" ".join(r["label"].split())) if len(r["label"]) < 60 and r["role"] in (*PRESS, "Text", "ListItem") else None
        if m and int(m["n"]):
            pile = next((p for p in found if level(r, p[0])), None) or found.append((middle(r), {})) or found[-1]
            old = pile[1].get(int(m["n"]))
            if not old or r["role"] in PRESS and old[0]["role"] not in PRESS:
                pile[1][int(m["n"])] = r, bool(m["now"] or m["here"]) or r.get("selected") is True
    out = []
    for y, line in found:
        ns = sorted(line)
        spots = [line[n][0]["at"] for n in ns]
        links = {n: line[n][0]["value"] for n in ns if line[n][0]["role"] == "Hyperlink" and opens(line[n][0]["value"])}
        pressed = [n for n in ns if line[n][0]["role"] in PRESS]
        if len(ns) < 2 or not pressed or len(ns) - len(pressed) > 1 + far(line) or any(a[2] > b[0] + 4 or b[0] - a[2] > 160 for a, b in zip(spots, spots[1:])) or not any(b - a == 1 for a, b in zip(ns, ns[1:])):
            continue
        # a month is numbers as well, but in lines that go on below each other
        if any(p is not line and len(p) > 2 and abs(z - y) < 90 and (min(p) == max(line) + 1 or max(p) == min(line) - 1) for z, p in found):
            continue
        beside = [r for r in rows if level(r, y) and real(r)]
        if any(NO_PAGER.search(r["label"]) for r in beside if len(r["label"]) < 80) or any(MONTH.search(r["label"]) for r in rows if -90 < y - middle(r) < 40 and len(r["label"]) < 40):
            continue
        make = counting(links)
        arrows = any(side(r) for r in beside if r["role"] in PRESS)
        # icons nobody gave a name, right before the first and behind the last number, and one number that is plainly the page he is on
        blank = [r for r in beside if r["role"] in PRESS and not r["label"].strip() and (0 <= spots[0][0] - r["at"][2] < 90 or 0 <= r["at"][0] - spots[-1][2] < 90)]
        shown = [n for n, (r, now) in line.items() if now or r["role"] not in PRESS or r["enabled"] is False]
        if not (make or (arrows or blank and len(shown) == 1) and (1 in line or links) or any(paged(u, here) for u in links.values())):
            continue
        out.append((bool(make), y, line, beside, links, make))
    return sorted(out, key=lambda x: x[:2], reverse=True)


def pager(rows, here):
    """The page's own way through its results, or nothing."""
    ask = asks(rows)
    p, rows = Pager(), [r for r in rows if real(r) and not r.get("is_password") and not (r["role"] == "Hyperlink" and len(r["label"]) < 60 and (side(r) or NUMBERED.fullmatch(" ".join(r["label"].split()))) and stray(r, here))]
    away = bool(FORM.search(re.sub(r"[/_]", " ", urlsplit(here or "").path)))              # a checkout and a quiz have their Next as well
    ends = [(r, *s) for r in rows if r["role"] in PRESS and len(r["label"]) < 60 for s in [side(r)] if s]
    if len(ends) > 200:                         # which of so many turns the page nobody can say, and each is compared with all others
        return None
    found = lines(rows, here)
    if (ends or found) and not away and (ask or any(len(r["label"]) < 160 and r["role"] == "Text" and STAGE.search(r["label"]) for r in rows)):
        away = not results(rows, here)          # questions to answer and no list: the next page of a form sends the answers
    for made, y, line, beside, links, make in found:
        if away and not made:
            continue
        p.numbers, p.make = {n: r for n, (r, _) in line.items()}, make
        said = [n for n, (r, now) in line.items() if now]
        plain = [n for n, (r, _) in line.items() if (r["role"] not in PRESS or r["enabled"] is False) and not (far(line) and n == max(line))]
        mine = [n for n, url in links.items() if same_place(url) == same_place(here)]
        from_url = next((n for n in line for u in [make and make(n)] if u and same_place(u) == same_place(here)), None)
        p.now = next((x[0] for x in (said, plain, mine) if len(x) == 1), from_url)
        if not p.now and 1 in line and (at := next(filter(None, (paged(u, here) for u in links.values())), None)) and at[2] == (0 if STEPS.match(at[0]) else 1):
            p.now = 1                           # no number in the address: that is the first one
        left, right = min(r["at"][0] for r in p.numbers.values()), max(r["at"][2] for r in p.numbers.values())
        dots = any(DOTS.fullmatch(r["label"]) and r["at"][0] >= right - 4 for r in beside)
        reach = [(r, way) for r, way, _ in ends if level(r, y) and (r["at"][0] >= right - 6 if way == "next" else r["at"][2] <= left + 6) and max(r["at"][0] - right, left - r["at"][2]) < 420]
        # "\u203a" stands nearer to the numbers than "\u00bb", which goes to the very end
        for way in ("next", "previous"):
            near = sorted((r for r, w in reach if w == way), key=lambda r: abs(r["at"][0] - right) if way == "next" else abs(left - r["at"][2]))
            live = [r for r in near if r["enabled"]]
            if near and near[0] in live:
                setattr(p, way, near[0])
            elif near:
                p.off.add(way)
        if not p.now and 1 in line and "previous" in p.off and p.next:
            p.now = 1                           # there is no way back from here
        if p.now:
            p.next, p.previous = p.next or p.numbers.get(p.now + 1), p.previous or p.numbers.get(p.now - 1)
        # an icon that nobody gave a name, right behind the last number
        blank = [r for r in beside if r["role"] in PRESS and not r["label"].strip() and r["enabled"] and r["at"][2] - r["at"][0] < 90]
        after, before = [r for r in blank if 0 <= r["at"][0] - right < 90], [r for r in blank if 0 <= left - r["at"][2] < 90]
        p.off |= {way for way, x, on in (("next", right, 0), ("previous", left, 2)) if any(r["role"] in PRESS and not r["label"].strip() and not r["enabled"] and 0 <= (r["at"][on] - x) * (1 - on) < 90 for r in beside)}
        p.next, p.previous = p.next or (after[0] if len(after) == 1 and "next" not in p.off else None), p.previous or (before[0] if len(before) == 1 and "previous" not in p.off else None)
        if not dots and p.now == max(line) and not p.next or "next" in p.off and not dots:
            p.last = max(line)
        break
    text = next((m for r in rows if len(r["label"]) < 60 for m in [OF.search(r["label"])] if m), None)
    if text and p.numbers and p.now in (None, int(text[1])):
        p.now, p.last = int(text[1]), int(re.sub(r"\D", "", text[2]) or 0) or None
    for way in ("next", "previous"):
        if getattr(p, way) or way in p.off:
            continue
        good, off = [], False
        for r, w, sure in ends:
            if w != way or p.numbers and not sure:
                continue
            at = paged(r["value"], here) if r["role"] == "Hyperlink" else None
            counts = at and (at[1] > at[2] if way == "next" else at[1] < at[2])
            told = [m for o in rows if level(o, middle(r)) and len(o["label"]) < 60 for m in [OF.search(o["label"]) or RANGE.search(o["label"])] if m]
            if told and told[0].re is OF:
                p.now, p.last = int(told[0][1]), int(re.sub(r"\D", "", told[0][2]) or 0) or None
            if not counts and (away or not (sure or told)):
                continue
            if sure and not counts and not told and slides(r, ends, rows):
                continue                    # a carousel calls its arrows that, too
            if r["enabled"]:
                good.append((bool(counts), bool(told), r))
            else:
                off = True
        best = [r for *how, r in good if how == list(max(g[:2] for g in good))]
        if best and (len({same_place(r["value"]) if opens(r["value"]) else r["label"] for r in best}) == 1):
            setattr(p, way, best[-1])
        elif off and not good:
            p.off.add(way)
    return p if p.numbers or p.next or p.previous or p.off else None


def asks(rows):
    """Is there anything to fill in here but a search box? One question on a page is a form as well."""
    return any(r["role"] in ("RadioButton", "CheckBox", "ComboBox", "Spinner") or r["role"] == "Edit" and not re.search(r"(?i)search|such|cherch|busc|cerc|pesquis", f"{r['label']} {r.get('hint') or ''}") for r in rows)


def slides(row, ends, rows=()):
    """Two arrows at the left and the right end of one strip turn that strip, and not the page. A narrow strip is told by what it holds."""
    held = lambda o: any(r["role"] == "Hyperlink" and reads(r) and min(o["at"][2], row["at"][2]) - 4 <= r["at"][0] and r["at"][2] <= max(o["at"][0], row["at"][0]) + 4 and r["at"][1] < row["at"][3] and r["at"][3] > row["at"][1] for r in rows)
    return row["role"] == "Button" and any(o is not row and o["role"] == "Button" and way != side(row)[0] and abs(middle(o) - middle(row)) < 24 and (abs(o["at"][0] - row["at"][0]) > 420 or held(o)) for o, way, _ in ends)


LOAD = strong(r"(?:load|fetch) (?:\d+ )?more(?: \w+){0,2}|(?:show|see|view|get) (?:\d+ )?more (?:results|items|products|posts|articles|listings|offers|stories)|more results|(?:mehr|weitere) laden|(?:mehr|weitere) [\w-]+ (?:laden|anzeigen)|(?:mehr|weitere) (?:ergebnisse|produkte|artikel|beitr\u00e4ge)|"
              r"charger (?:plus|la suite)(?: de [\w' ]+)?|(?:afficher|voir) plus (?:de |d')[\w' ]+|plus de r\u00e9sultats|cargar m\u00e1s(?: \w+)?|(?:mostrar|ver) m\u00e1s (?:resultados|productos|art\u00edculos)|m\u00e1s resultados|carica (?:altr[oiea]|di pi\u00f9)(?: \w+)?|(?:mostra|vedi) altr[ie] \w+|altri risultati|"
              r"carregar mais(?: \w+)?|(?:mostrar|ver) mais (?:resultados|produtos|artigos)|mais resultados")
LOAD_PART = strong(r"(?:show|see|view) more|more|mehr (?:sehen|anzeigen)|voir plus|afficher plus|(?:ver|mostrar) m\u00e1s|(?:mostra|vedi) altro|(?:ver|mostrar) mais")
NOT_LIST = re.compile(r"(?i)\b(?:comments?|replies|reviews?|kommentare|antworten|commentaires|r\u00e9ponses|comentarios|coment\u00e1rios|commenti|recensioni|filters?|options?|brands?|details?|info(?:rmation)?|photos?|images?|"
                      r"credits?|money|funds|cash|coins?|tokens?|balance|guthaben|geld|cr\u00e9dits?|cr\u00e9ditos?|crediti?o?|argent|saldo|dinero|dinheiro|denaro|soldi)\b")          # the last ones cost something


def loads(rows, items=(), here=""):
    """The one button that adds to the list, or nothing. "Show more" alone also unfolds a filter or a text, so it has to stand right under the results."""
    rows = [r for r in rows if r["role"] in PRESS and r["enabled"] and real(r) and len(r["label"]) < 60 and not NOT_LIST.search(r["label"]) and not stray(r, here)]
    # "Load more (24)", "Show more results: 12 of 96"
    text = lambda r: re.sub(r"\s*[(:\u00b7].*$|\s*\.\.\.$|\s*\u2026$", "", bare(r)).strip()
    sure = [r for r in rows if LOAD.fullmatch(text(r))]
    if len(sure) == 1:
        return sure[0]
    if not items:
        return None
    left, right, end = min(i["at"][0] for i in items), max(i["at"][2] for i in items), max(i["at"][3] for i in items)
    under = [r for r in sure or [r for r in rows if LOAD_PART.fullmatch(text(r))] if -10 < r["at"][1] - end < 500 and left - 20 <= (r["at"][0] + r["at"][2]) / 2 <= max(right, left + 700) + 20]
    return under[0] if len(under) == 1 else None


# ---- a list of results ----------------------------------------------------------
SPONSOR = strong(r"ads?|(?:ad|advert(?:isement)?) (?:by|from) .+|sponsored(?: (?:results?|products?|items?))?|promoted|advertisement|anzeigen?|gesponsert|werbung|annonces?|sponsoris\u00e9e?s?|commandit\u00e9|patrocinad[oa]s?|an\u00fancios?|anuncios?|publicidad|sponsorizzat[oaie]|annunci?o?")


def shape(url, here):
    """What the addresses of one kind of thing on a site have in common: /product/*, /dp/#, story?id. Everything that leads elsewhere is one kind."""
    a = urlsplit(url)
    host = lambda x: ".".join((x or "").split(".")[-2:])
    if host(a.hostname) != host(urlsplit(here or "").hostname):
        return ("elsewhere",)
    out, parts = [], [x for x in a.path.split("/") if x]
    for n, x in enumerate(parts):
        out.append("#" if re.search(r"\d", x) else "*" if n and n == len(parts) - 1 or x.count("-") > 1 or len(x) > 24 else x)
    keys = tuple(sorted(k for k, v in parse_qsl(a.query) if re.fullmatch(r"(?i)\w*id|v|item|story", k)))
    return a.hostname, *out, keys


def results(rows, here):
    """The list of results on this page: one link for each, in the order they stand there and without adverts. Nothing when it is not certain which links are the list."""
    rows = [r for r in rows if real(r)]
    links, mine, asked = {}, same_place(here), set(parse_qsl(urlsplit(here or "").query))
    # the same search with something added is a filter, an order or a page of this list
    more = lambda url: asked and same_place(url)[:2] == mine[:2] and asked <= set(parse_qsl(urlsplit(url).query))
    site = next((item for home, item in reflex.ITEMS if home.search(here or "")), None)
    for n, r in enumerate(rows):
        url = r.get("value") or ""
        if r["role"] != "Hyperlink" or not opens(url) or same_place(url)[:3] == mine[:3] and same_place(url)[3] == mine[3] or not site and more(url) or site and not site.search(url):
            continue
        key = site.search(url)[1] if site else same_place(url)
        old = links.get(key)
        if not old:
            links[key] = dict(r, order=n, ad=bool(ADVERT.search(url)))
        elif reads(r) and (not reads(old) or len(words.clean(r["label"])) > len(words.clean(old["label"]))):
            links[key] = dict(r, order=old["order"], ad=old["ad"])          # its title rather than its picture or its price
    found = [r for r in links.values() if reads(r) and not (NUMBERED.fullmatch(r["label"]) or side(r) or LOAD.fullmatch(bare(r)))]
    if site:
        return clean_of_adverts(found, rows) if len(found) > 1 else []
    kinds = {}
    for r in found:
        # an advert among them shows where they stand, by the address it leads on to
        to = next((v for _, v in parse_qsl(urlsplit(r["value"]).query) if re.match(r"https?://|/\w", v)), "") if r["ad"] else ""
        kinds.setdefault(shape(urljoin(here or "", to) if to else r["value"], here), []).append(r)
    ranked = sorted(((worth(k), k) for k in map(even, kinds.values()) if k), key=lambda x: -x[0])
    if not ranked or len(ranked) > 1 and ranked[0][0] < 1.4 * ranked[1][0]:
        return []
    best = ranked[0][1]
    # one of another kind in the same column, such as a result on the site itself, is a result as well
    lefts, tall = {r["at"][0] for r in best}, sorted(r["at"][3] - r["at"][1] for r in best)[len(best) // 2]
    if max(lefts) - min(lefts) <= 8:
        have, tops = {id(r) for r in best}, sorted(r["at"][1] for r in best)
        gap = sorted(b - a for a, b in zip(tops, tops[1:]))[len(tops) // 2 - 1]         # it takes a place of its own, and is not the seller under a name
        found = [r for r in found if all(abs(r["at"][1] - y) >= .6 * gap for y in tops)]
        best += [r for r in found if id(r) not in have and min(abs(r["at"][0] - x) for x in lefts) <= 4 and best[0]["order"] < r["order"] < max(b["order"] for b in best) and
                 r["at"][3] - r["at"][1] >= .85 * tall and not re.fullmatch(r"\d[\d.,k]* \w+", r["label"])]
    return clean_of_adverts(sorted(best, key=lambda r: r["order"]), rows)


def reads(row):
    """Is this a name, and not a price, a number or a word such as Share?"""
    text = row["label"]
    return len(re.findall(r"[^\W\d_]", text)) >= 5 and not re.match(r"\W*(?:[$\u20ac\u00a3]|\d+[.,]\d\d|\d[.,]\d (?:out of|of|von|sur|de|su) \d)", text) and not re.fullmatch(r"[\d.,k]+ \w+(?: ago)?", text.strip()) and not re.match(r"(?i)(?:(?:user|customer|average) )?rating,? \d|scored \d|price, product page|shop on \w+(?: opens in .*)?$|[+] ?\d", text)


def even(group):
    """Those of one kind that stand like a list or a grid: under each other at one left edge, or in rows. Links in the middle of sentences do neither."""
    if len(group) < 3:
        return []
    edge = {}
    for r in group:
        key = next((x for x in edge if abs(x - r["at"][0]) <= 5), r["at"][0])
        edge.setdefault(key, []).append(r)
    column = max(edge.values(), key=len)
    if len(column) >= max(3, .6 * len(group)):
        tall = sorted(r["at"][3] - r["at"][1] for r in column)
        tall = tall[len(tall) // 2]
        return [r for r in column if r["at"][3] - r["at"][1] >= .75 * tall]            # the small links under a title are not results
    in_rows = [r for r in group if sum(abs(o["at"][1] - r["at"][1]) <= 60 and abs(o["at"][0] - r["at"][0]) > 90 for o in group) and (len(edge[next(x for x in edge if abs(x - r["at"][0]) <= 5)]) > 1 or len(group) <= 5)]
    return group if len(in_rows) >= .8 * len(group) and len(edge) <= 6 else []


def worth(group):
    """Menus are short words close together, results are long names with something between them."""
    tops = sorted({round(r["at"][1] / 10) * 10 for r in group})
    gaps = sorted(b - a for a, b in zip(tops, tops[1:]))
    gap = gaps[len(gaps) // 2] if gaps else 80
    long_ = sum(min(len(r["label"]), 80) for r in group)
    return long_ * (.3 if long_ / len(group) < 14 else 1) * (1.6 if gap >= 60 else 1 if gap >= 30 else .5)


def clean_of_adverts(items, rows):
    """An advert is one by its address, or by the word that stands in it or right over it."""
    paid, boxes = {id(i) for i in items if i["ad"]}, [r for r in rows if r["role"] in ("ListItem", "DataItem", "Group")]
    for r in rows:
        if len(r["label"]) > 60 or not SPONSOR.fullmatch(r["label"].strip(" \u00b7:.")):
            continue
        x, y = r["at"][0], middle(r)
        # the box of one of them that holds the word says it best: many put it at its lower end
        held = [min(((b["at"][3] - b["at"][1], n) for n, i in enumerate(items) if pages.inside(i["at"], b["at"])), default=None) for b in boxes if pages.inside(r["at"], b["at"]) and sum(pages.inside(i["at"], b["at"]) for i in items) == 1]
        if held:
            paid.add(id(items[min(held)[1]]))
            continue
        near = [(abs(middle(i) - y) + abs(i["at"][0] - x) / 2 + (0 if i["at"][1] >= y - 12 else 60), n) for n, i in enumerate(items) if i["at"][0] - 60 <= x <= i["at"][2] + 60 and abs(middle(i) - y) < 130]
        if near:
            paid.add(id(items[min(near)[1]]))
    return [i for i in items if id(i) not in paid]


def signs(rows):
    """What a page consists of, to see whether it has changed: its links and its longer words. Where they stand does not count."""
    return {(r["label"], same_place(r["value"]) if r["role"] == "Hyperlink" else "") for r in rows if len(r["label"]) > 9 or r["role"] == "Hyperlink" and len(r["label"]) > 3}


def turned(before, after):
    """Is this other content, and not the same page where only a clock or an advert went on?"""
    fresh = after - before
    return len(fresh) >= max(2, .15 * len(after))


def grown(before, after):
    """Has something been added to what was there?"""
    return len(after - before) >= 2 and len(after) > len(before) and len(before & after) >= .6 * len(before)


def sound(page):
    """Refuse to call it done when what came is an error page, whatever its address says."""
    if bad := webstate.wrong(page):
        raise Trouble(bad.rstrip("."))


def narrower(url, known):
    """Is this the same search as the known one, on another page of it or with a filter more?"""
    a, b = urlsplit(url), urlsplit(known)
    has = parse_qsl(a.query)
    return a[1:3] == b[1:3] and all(kv in has or COUNTS.match(kv[0]) for kv in parse_qsl(b.query))


# ---- what is kept, and what is done ---------------------------------------------
class List:
    """The results he saw in one tab. at: the one he is on, if that is known. hops: how many of them were opened in that tab since the list itself."""
    def __init__(self, url, items):
        self.url, self.items, self.at, self.hops, self.landed, self.when = url, items, None, 0, {}, time.time()

    def index(self, url):
        """Which of them is at this address, also when it led on to another one."""
        want = same_place(url)
        return next((n for n, (_, to) in enumerate(self.items) if same_place(to) == want), next((n for n, to in self.landed.items() if to == want), None))


class Trail:
    DO = {"trail"}
    PROMPT = """
    {"do":"trail","act":"next"}     the next page of results; also "previous", "page" with "n":3, "more" (load more). "next result", "previous result", "results" (back to them), and "open" with "n":3: the first three in new tabs."""
    SHORT = '''trail: {"do":"trail","act":"next"} page of results; previous, more, results (back to them).'''

    def __init__(self, host):
        self.host, self.lists, self.outcome = host, {}, ""
        self.looking = threading.Lock()

    def check(self):
        self.host.terppilot.check()

    def quick(self, said, window):
        if not (window is not None and hasattr(window, "tap") and str(window.app).casefold() in reflex.BROWSERS) or len(said) > 80:
            return None
        step = asked_way(said)
        if step and step["act"] in ("next result", "previous result", "results") and not any(at[0] == window.at["window_id"] and time.time() - x.when < KEEP for at, x in list(self.lists.items())):
            return None                         # there is no list to go through, so the brain finds out what he means
        return step

    def serve(self, step, window):
        act, self.outcome = str(step.get("act") or "").replace("_", " "), ""
        if window is None or not hasattr(window, "tap") or str(window.app).casefold() not in reflex.BROWSERS:
            raise Trouble("there is no web page in front")
        n = step.get("n")
        n = int(n) if str(n or "").isdecimal() else None
        page = window
        page.steady()                           # refuses a site that he hides
        if not page.doc:
            raise Unsure("there is no page here")
        if act in ("next", "previous", "page"):
            if act == "page" and not n:
                raise Trouble("say which page")
            return self.turn(page, act, n)
        if act == "more":
            return self.more(page)
        if act in ("next result", "previous result"):
            return self.walk(page, 1 if act == "next result" else -1)
        if act == "results":
            return self.back(page)
        if act == "open":
            return self.open(page, n or 3)
        raise Trouble(f"there is no step {act!r} for this")

    # ---- reading and pressing -------------------------------------------------
    def whole(self, page):
        """All of the page, also what is out of sight: its pager stands at the very end."""
        try:
            a = pages.client()
            return pages.rows_of(page.doc.FindAllBuildCache(4, a.kinds, a.wanted), pages.Known.of(page.at["window_id"]), True)
        except (comtypes.COMError, ValueError, AttributeError):
            raise Unsure("the page changed while I read it") from None

    def press(self, page, row):
        """Bring a control into view and press it, with the same question before it as for any other press."""
        try:
            surf.seen(page, row)
        except Trouble:
            raise Unsure(f"{row['label'][:40]!r} does not come into view") from None
        now = page.steady().rows.get(row["id"])
        if not now or now["label"] != row["label"]:
            raise Unsure("that control moved")
        what = self.host.terppilot.risk(dict(do="click", id=now["id"]), page)
        if what:
            if not self.host.approve(what):
                raise Trouble("I left it alone")
            asked, now = now, page.steady().rows.get(now["id"])         # a page can change while he thinks, and his yes was for what stood there
            if not now or (now["label"], now.get("value")) != (asked["label"], asked.get("value")):
                raise Trouble("the page changed while I asked, so I left it alone")
        self.check()
        self.host.terppilot.touch(now)
        page.click(now)

    def until(self, page, test, wait):
        """Read again until this is so. A page that says it is loading gets longer."""
        end, late = time.perf_counter() + wait, time.perf_counter() + 12
        while True:
            self.check()
            try:
                page.steady()
                if page.asks:
                    raise Trouble(f"the page asks something first: {page.asks[:160]!r}")
                if page.doc and test(self.whole(page)):
                    return True
            except pages.Private:
                raise
            except Stop:                        # it changed in the middle of being read, or there is no page to read between two of them
                pass
            now = time.perf_counter()
            if now > late or now > end and not page.coming():
                return False
            time.sleep(.12)

    def turn(self, page, act, n):
        rows, was, here = self.whole(page), undo.spot(page), page.url
        p = pager(rows, here)
        if not p:
            raise Unsure("no page numbers, and no next or previous page that is certain")
        if act == "page":
            row, address = p.numbers.get(n), p.make and p.make(n)
            if p.now == n:
                self.outcome = f"This is page {n} already."
                return None
            if not row and p.last and n > p.last:
                raise Trouble(f"there are only {p.last} pages")
            row = row if row and row["role"] in PRESS and row["enabled"] else p.next if p.now and n == p.now + 1 else p.previous if p.now and n == p.now - 1 else None
            if not row and not (address and opens(address)):
                raise Unsure(f"there is no way to page {n} to be seen")
        else:
            row, address = getattr(p, act), None
            if not row and act == "next" and ("next" in p.off or p.now and p.now == p.last):
                raise Trouble("this is the last page")
            if not row and act == "previous" and ("previous" in p.off or p.now == 1):
                raise Trouble("this is the first page")
            if not row:
                raise Unsure(f"there is no {act} page to be seen")
        want, before = n or p.now and p.now + (1 if act == "next" else -1), signs(rows)
        self.check()
        if row:
            self.press(page, row)
        else:
            page.visit(address)
        seen = {}

        def other(now):
            seen["rows"] = now
            sound(page)
            return turned(before, signs(now))
        if not self.until(page, other, 5):
            raise Trouble("I pressed it, but I cannot see that the page changed" if row else "the page still shows the same")
        after = pager(seen["rows"], page.url)
        if after and after.now and want and after.now != want:           # its numbers can come up a moment after its list
            self.until(page, lambda now: other(now) and (pager(now, page.url) or after).now == want, 2.5)
            after = pager(seen["rows"], page.url)
        undo.went(self.host.terppilot, self.host.desktop, was)
        if after and after.now and want and after.now != want:
            raise Trouble(f"it shows page {after.now} now, not page {want}")
        at = after and after.now
        self.outcome = (f"Page {at}" + (", the last one" if after.last == at else f" of {after.last}" if after.last else "") if at else dict(next="The next page", previous="The page before").get(act, "Another page")) + "."
        return None

    def more(self, page):
        rows = self.whole(page)
        items, before = results(rows, page.url), signs(rows)
        row = loads(rows, items, page.url)
        if not row:
            p = pager(rows, page.url)
            if p and p.next:
                return self.turn(page, "next", None)
            if p and (p.off & {"next"} or p.now and p.now == p.last):
                raise Trouble("there are no more, this is the last page")
            if not items:
                raise Unsure("there is no button for more, and no list")
            self.check()
            try:                                # one that goes on by itself when its end comes up
                page.doc.GetCurrentPattern(10004).QueryInterface(pages.U.IUIAutomationScrollPattern).SetScrollPercent(-1, 100)
            except (comtypes.COMError, ValueError, AttributeError):
                raise Unsure("the page does not scroll") from None
        else:
            self.press(page, row)
        count, seen = len(items), {}

        def added(now):
            seen["rows"] = now
            return grown(before, signs(now))
        if not self.until(page, added, 5 if row else 3):
            raise (Trouble if row else Unsure)("nothing more came")
        more = len(results(seen["rows"], page.url)) - count
        self.outcome = f"{more} more." if count and more > 0 else "There is more now."
        return None

    # ---- the list he came from --------------------------------------------------
    @staticmethod
    def place(page):
        return page.at["window_id"], next((t["id"] for t in page.tabs if t["selected"]), None)

    def fine(self, page, rows, items):
        """Of these links the ones that need no yes and only show something, as (name, address)."""
        look = copy.copy(page)                  # the gate goes by the rows of the window, and most of these are out of sight
        look.rows = {r["id"]: r for r in rows}
        return [(words.shown(r["label"])[:80], r["value"]) for r in items if not deeds(r["value"]) and not self.host.terppilot.risk(dict(do="click", id=r["id"]), look)]

    def keep(self, page, rows):
        """Remember the list on this page, if it has one."""
        import sent
        import sift
        items, at = results(rows, page.url), self.place(page)
        old = self.lists.get(at)
        # the last page of a search, or one filter more, can have two things on it: it is the list he looks at all the same, and no longer the one before
        few = old and narrower(page.url, old.url) and (sift.number_of(rows) is not None or pager(rows, page.url))
        if len(items) < 3 and not few or not opens(page.url) or sent.veiled(page.at["window_id"]) or webstate.wrong(page):
            return None
        known = List(page.url, self.fine(page, rows, items))
        if old and same_place(old.url) == same_place(page.url):         # the same list again: where he was in it still holds
            here = old.items[old.at][1] if old.at is not None else None
            known.landed = {known.index(old.items[n][1]): to for n, to in old.landed.items() if known.index(old.items[n][1]) is not None}
            known.at = known.index(here) if here else None
        now = time.time()
        self.lists = {k: x for k, x in self.lists.items() if now - x.when < KEEP and k != at} | {at: known}
        return known

    def noted(self, goal, r):
        """A request is finished: what he sees now may be a list, or one of its results. Looked at beside everything else, so that nothing waits for it."""
        page = self.host.terppilot.window
        if page is None or not hasattr(page, "tap") or str(page.app).casefold() not in reflex.BROWSERS or not opens(getattr(page, "url", "")):
            return
        clicked = [str(s.get("name") or "") for s in (r or {}).get("steps") or [] if s.get("do") == "click"]
        threading.Thread(target=self.look, args=(copy.copy(page), clicked[-1] if clicked else ""), daemon=True).start()

    def look(self, page, clicked=""):
        try:
            with self.looking:
                page.steady()
                self.follow(page, self.whole(page), clicked)
        except Exception:                       # private, closed, or on its way to somewhere else: then nothing is remembered
            pass

    def follow(self, page, rows, clicked=""):
        """Which list this page belongs to, or the new one that it is."""
        now, here = time.time(), self.place(page)
        known = {k: x for k, x in self.lists.items() if k[0] == here[0] and now - x.when < KEEP}
        mine = known.get(here)
        for x in sorted(known.values(), key=lambda x: x is not mine):
            if same_place(x.url) == same_place(page.url):
                break
            at = x.index(page.url)
            if at is None and clicked and x is mine:        # its link led on to another address
                same = [n for n, (name, _) in enumerate(x.items) if name == words.shown(clicked)[:80]]
                at = same[0] if len(same) == 1 else None
                x.landed.update({at: same_place(page.url)} if at is not None else {})
            if at is not None:
                x.at, x.when = at, now
                return x
        return self.keep(page, rows)

    def list_of(self, page):
        """The list that this page came from: that of this tab, or of another one in this window when the page is one of its results."""
        now, here = time.time(), self.place(page)
        known = {k: x for k, x in self.lists.items() if k[0] == here[0] and now - x.when < KEEP}
        order = sorted(known.items(), key=lambda kx: (kx[0] != here, -kx[1].when))
        return next(((k, x) for k, x in order if x.index(page.url) is not None), None) or next(((k, x) for k, x in order if k == here), None)

    def walk(self, page, way):
        hit = self.list_of(page)
        if not hit:
            raise Unsure("I do not know which list he means")
        key, known = hit
        there = known.index(page.url)
        at = there if there is not None else known.at if same_place(page.url) == same_place(known.url) else None
        if at is None:                          # he went on from there by himself, so nobody knows what is next for him
            raise Unsure("this page is not one of the results")
        to = at + way
        if not 0 <= to < len(known.items):
            raise Trouble(f"that was the {'last' if way > 0 else 'first'} of the {len(known.items)} results on that page")
        (name, url), was = known.items[to], undo.spot(page)
        self.check()
        page.visit(url)
        page.steady()
        known.at, known.when = to, time.time()
        if self.place(page) == key:
            known.hops += 1
        known.landed[to] = same_place(page.url)
        undo.went(self.host.terppilot, self.host.desktop, was)
        sound(page)
        self.outcome = f"Result {to + 1} of {len(known.items)}: {name}."
        return None

    def back(self, page):
        hit = self.list_of(page) or max(((k, x) for k, x in self.lists.items() if k[0] == page.at["window_id"] and time.time() - x.when < KEEP), key=lambda kx: kx[1].when, default=None)
        if not hit:
            raise Unsure("I do not know which results he means")
        key, known = hit
        if key[1] is None and known.index(page.url) is None and same_place(page.url) != same_place(known.url):
            raise Unsure("this browser does not tell its tabs apart, and this page is none of those results")
        there, was = (lambda: same_place(page.url) == same_place(known.url) and not webstate.wrong(page)), undo.spot(page)
        if there():
            self.outcome = "These are the results."
            return None
        self.check()
        if key != self.place(page):             # the result was opened in a tab of its own
            if not any(t["id"] == key[1] for t in page.tabs):
                raise Trouble("the tab with the results is closed")
            page = self.host.terppilot.window = self.host.desktop.tab(None, key[1], page, stay=False)
            page.steady()
        elif known.hops == 0:                   # one step back also brings back how far down he was
            try:
                page.travel("back")
            except pages.Private:
                raise
            except Stop:
                if page.asks:
                    raise
        if not there():
            self.check()
            page.visit(known.url)
            page.steady()
        if not there():
            sound(page)
            raise Trouble("the results did not come up again")
        known.hops, known.when = 0, time.time()
        undo.went(self.host.terppilot, self.host.desktop, was)
        # opened anew, a page that keeps its filters and its order to itself begins from the start
        now, had = set(), {same_place(to) for _, to in known.items}
        with contextlib.suppress(Unsure):       # still being built: nothing to say about it
            now = {same_place(r["value"]) for r in results(self.whole(page), page.url)}
        self.outcome = "Back at the results" + (", but the page shows others now. A filter or an order may be gone." if now and had and len(now & had) < .5 * len(had) else ".")
        return None

    def open(self, page, n):
        import sent
        if n > MOST:
            raise Trouble(f"I open at most {MOST} at a time")
        rows = self.whole(page)
        items = results(rows, page.url)
        if len(items) < 2:
            raise Unsure("it is not certain which links are the results")
        if sent.veiled(page.at["window_id"]):
            raise Trouble("this is a private window, and new tabs would open outside of it")
        fine, key, desk = self.fine(page, rows, items), self.place(page), self.host.desktop
        good, left = fine[:n], len(items) - len(fine)
        if not good:
            raise Unsure("these links do more than show a page")
        done, lost = [], 0
        try:
            for name, url in good:
                self.check()
                try:
                    desk.go(url, False, None)   # without a window: always a new tab, also on the same site
                    done.append(name)
                except Stop:
                    lost += 1
        finally:                                # also when he says stop: back to where he was
            if done or lost:
                with contextlib.suppress(Stop):
                    self.host.terppilot.window = desk.tab(None, key[1], page, stay=False)
        if not done:
            raise Trouble("none of them opened")
        self.outcome = f"Opened {len(done)} in new tabs: " + "; ".join(x[:50] for x in done) + "." + f" {lost} did not load." * bool(lost) + (f" I left out {left} that can do more than show a page." if left else f" There are only {len(good)} here." * (len(good) < n))
        return None

    # ---- the rest of what an add-on has -------------------------------------------
    def around(self):
        return ""

    def told(self, step):
        return self.outcome.rstrip(".") or "Done"

    def stop(self):
        pass                                    # it asks before every move whether he said stop

    def close(self):
        self.lists = {}
