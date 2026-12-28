"""Search the site he is on, in its own search box: "search this site for red shoes", "find a charger on this website".

It works on any site, without a model. The site's own box is told from all the others by its name, its place and what stands beside it. Boxes for
an e-mail address, for a town, or for one table or chat are left alone, and where it cannot be told, the planner gets the request.
It counts as done only when the address or the page shows his words, or the site itself says that it has nothing.
"""
import re
import time
from collections import namedtuple
from urllib.parse import parse_qsl, quote, quote_plus, unquote, unquote_plus, urlsplit

import disguise
import effects
import overlay
import reflex
import undo
import words
from page import comtypes                   # through there, because it first says how this program uses threads
from pc import Trouble
from pilot import No, Stop, Unsure, secret

# ---- his words ----------------------------------------------------------------
SITE = r"(?:(?:this|the) (?:(?:whole|entire|same) )?(?:web ?site|web[- ]?shop|web[- ]?store|site|online (?:shop|store))|this (?:(?:whole|entire) )?(?:shop|store|marketplace|forum|wiki|blog))"
AT = r"(?:on|in|at|through|across|within|inside|over)"
ASKS = [re.compile(x, re.I | re.S) for x in (
    rf"(?P<verb>search|look (?=on|in|through|across)|do a search (?=on|in|at))(?: ?{AT})? ?{SITE}(?:['\u2019]s search| search)? for (?P<w>.+)",
    r"(?P<verb>search)(?: up)? (?:on |in )?here for (?P<w>.+)",
    rf"use (?:{SITE}['\u2019]?s? (?:own )?search(?: box| bar)?|(?:the|this) search (?:box|bar) (?:on|of) {SITE}) (?:to (?:find|look for|look up|search for)|for) (?P<w>.+)",
    rf"(?P<verb>(?:do a )?search(?: up)?(?: for)?|look up|look for|find(?: me)?) (?P<w>.+?),? {AT} {SITE}",
    r"(?P<verb>search(?: up)?(?: for)?) (?P<w>.+?) on here")]
START = re.compile(r"\b(?:do a search|search|look|find|use)\b", re.I)
NAMES = re.compile(r"\b(?:site|website|web ?shop|web ?store|shop|store|marketplace|forum|wiki|blog|here)\b", re.I)       # without one of these it is not for this part
KIND = re.compile(r"(?:[\s,]+(?:please|thanks|thank you|for me|if you can|real quick|(?:can|could|would) you))+[\s.!?]*$|[\s.!?,;]+$", re.I)       # "now" stays: "Apocalypse Now"
# "... and sort them by price", "... no wait, boots": more than words to look for
MORE = re.compile(r"\b(?:and|then|but|or)\b,? (?:(?:then|also|just|please|maybe) )*(?:tell|open|go|click|play|scroll|read|write|close|show|find|type|press|turn|what|give|check|look|summari[sz]e|explain|pick|choose|select|see|describe|put|make|set|send|buy|order|sort|filter|add|"
                  r"compare|take|get me|let me|download|save|copy|book|if|when|on|in)\b|[,;.\u2014-]\s*(?:no|wait|actually|sorry|i mean|i meant|never ?mind|uh|um|then|which|what|and tell)\b|\bi mean\b|\bno wait\b", re.I)
PRICED = re.compile(r"\b(?:under|below|over|above|between|less than|more than|cheaper than|up to|at most) (?:[$\u20ac\u00a3] ?)?\d", re.I)        # the site's own filters do that better
ELSEWHERE = re.compile(rf"(?:(?:the )?(?:web|internet|net|bing|duckduckgo|wikipedia|{reflex.WHERE})|(?:my|the|this|that|all) [\w ]*?(?:tabs?|mails?|inbox|history|files?|folders?|page|chat|screen|bookmarks|downloads|window)) for\b", re.I)
MINE = re.compile(r"\b(?:my|mine|our|ours|someone|somebody)\b|\bi(?:'m| |$)", re.I)
# "Find the checkout button", "find the cheapest one", "look up the phone number": to be pressed, weighed or answered, not typed into a search box
WORK = re.compile(r"\b(?:buttons?|links?|icons?|pages?|sections?|menus?|tabs?|settings?|options?|forms?|carts?|baskets?|checkouts?|log ?ins?|sign ?(?:in|up|out)|log ?out|search(?: (?:box|bar|field))?|fields?|box(?:es)?|footers?|headers?|phone numbers?|numbers?|e-?mails?(?: address(?:es)?)?|address(?:es)?|contacts?|(?:opening |business )?hours|"
                  r"prices?|costs?|owners?|authors?|cheapest|best|nearest|closest|latest|newest|biggest|most|least|cheaper|better|bugs?|errors?|typos?|mistakes?|problems?|issues?|vulnerabilit\w+|info|information|details?|anything|something|everything|nothing|stuff|out|ways?|answers?|"
                  r"new|first|second|third|last|next|previous|one|ones|that|which|who|where|whether|if)\b", re.I)
ARTICLE = re.compile(r"(?:a|an|the|some|any|their|its) (?=[^\W_]{2})(?-i:(?![A-Z]))")        # "The Beatles" keeps it


def asked_for(said):
    """What he wants to have searched for on the site in front, in his own writing, or nothing. Only when it is certain."""
    if len(said) > 200 or not NAMES.search(said) or not (at := START.search(said)):
        return None
    while at and (front := " ".join(words.clean(said[:at.start()]))) and not reflex.START.fullmatch(front + " "):
        at = START.search(said, at.end())
    if not at:
        return None
    text = " ".join(said[at.start():].split())
    m = next((m for rule in ASKS for m in [rule.fullmatch(KIND.sub("", text))] if m), None)
    if not m:
        return None
    what, verb = re.sub(r"^(?:(?:um|uh|uhm|er)[ ,]+)+", "", m["w"], flags=re.I).strip(" ,:"), (m.groupdict().get("verb") or "search").casefold()
    if quoted := re.fullmatch(r'["\u201c\u201e]([^"\u201c\u201d]+)["\u201c\u201d]', what):
        return " ".join(quoted[1].split())[:120] if words.clean(quoted[1]) else None     # what stands in quotes is to be found, whatever it says
    plain = words.clean(what)
    if not plain or len(plain) > 12 or plain[-1] in reflex.UNFINISHED or words.trails(what) or MORE.search(what) or ELSEWHERE.match(what) or MINE.search(what) or PRICED.search(what) or reflex.NO_SEARCH.fullmatch(" ".join(plain)):
        return None
    if words.QUESTION.match(" ".join(plain)) and plain[:2] != ["how", "to"]:
        return None                             # he wants an answer, not a page of results
    if any(len(re.search(r"\S*$", x)[0]) > 3 for x in re.split(r"[.!?]\s+", what)[:-1]):     # two sentences. "Dr. Martens" is none
        return None
    if not verb.startswith(("search", "do a")) and WORK.search(what):
        return None
    return ARTICLE.sub("", what, count=1) if ARTICLE.match(what) else what


# ---- the page -------------------------------------------------------------------
LOOKS = (r"\bsearch(?:ing)?\b|\blooking for\b|\bfind\b|\bsuch(?:e|en|st|begriff\w*|wort|feld)\b|\bsuchanfrage|durchsuch|\bfinden\b|\brecherch\w*|\bcherche\w*|\btrouver\b|\bbusc(?:a|ar|as|ando|ador)\b|\bb[\u00fau]squeda|\bencuentra\b|"
         r"\b(?:quer|deseja) encontrar\b|\bcerc(?:a|are|hi|ando)\b(?! de\b)|\bricerca\w*|\btrova\b|\bpesquis\w*|\bprocur\w+|\bzoek\w*|\bszuka\w*|\u043f\u043e\u0438\u0441\u043a|\u641c\u7d22|\u641c\u5c0b|\u691c\u7d22|\uac80\uc0c9|\U0001f50d|\U0001f50e")
FINDS = re.compile(LOOKS, re.I)
IDS = re.compile(r"(?i)(?<!re)search|such(?:e|feld|begriff)|recherche|buscar|busqueda|ricerca|pesquis|zoek|(?:^|[\W_])(?:q|s|kw|query|keywords?)(?:$|[\W_])")       # what its maker called it, where its name says nothing
# Every one of these is a box that looks something up, too, but not on the whole site
FILTER = re.compile(r"\b(?:filter\w*|filtr\w+|refine|narrow)\b|dt-search|datatable", re.I)
PART = re.compile(r"\b(?:chats?|conversations?|messages in|thread|channel|members?|contacts?|table|columns?|rows?|list|results|reviews?|comments?|questions|q ?& ?a|(?:this|on|in) page|menu|settings|brands?|colou?rs?|sizes?|currenc(?:y|ies)|languages?|countr(?:y|ies)|emojis?|gifs?|"
                  r"stickers?|history|(?:my|your) \w+|unterhaltung|tabelle|liste|ergebnisse\w*|bewertung\w*|marken?|farben?|gr\u00f6\u00dfen?|tableau|r\u00e9sultats|avis|marques?|couleurs?|tabla|lista|resultados|rese\u00f1as|opiniones|marcas?|colou?r?es|tabella|risultati|recensioni|marche?|tabela|avalia\u00e7\u00f5es)\b", re.I)
PLACE = re.compile(r"\bwhere\b|\baddress|\blocations?\b|\bcity\b|\btown\b|\bzip\b|\bpost ?code|\bpostal|\bdestination|\bairports?\b|\bnear\b|\bnearby\b|\bstores\b|\bfind (?:us|a (?:store|shop|branch|dealer))|\bbranch(?:es)?\b|\bstra\u00dfe|\bort\b|\bplz\b|\bstadt\b|\badresse|\breiseziel|\bfiliale|\bwohin\b|"
                   r"\bville\b|\bmagasins?\b|\bo\u00f9\b|\bdirecci\u00f3n|\bciudad|\bdestino|\bd\u00f3nde\b|\btiendas\b|\bindirizzo|\bcitt\u00e0|\bdestinazione|\bdove\b|\bnegoz\w+|\bendere\u00e7o|\bcidade|\bonde\b|\blojas\b", re.I)
THINGS = re.compile(r"\b(?:products?|articles?|items?|keywords?|anything|everything|titles?|books?|jobs?|(?:this|the|our|entire) (?:site|website|shop|store)|catalog\w*|looking for|produkte?|artikel|suchbegriff\w*|produits?|mots?[ -]cl\u00e9s?|productos?|art\u00edculos?|prodott[oi]|articol[oi]|produtos?|artigos?)\b", re.I)
LETTER = re.compile(r"newsletter|subscri|\babonn|suscri|iscriv|inscrev|@|\be-?mail|\bcourriel|\bcorreo|\bpassw|\bcoupon|\bvoucher|\bpromo", re.I)
ASIDE = re.compile(r"\b(?:clear|reset|delete|remove|close|cancel|voice|speech|microphone|camera|image|photo|picture|advanced|saved|recent|history|settings|tips|help|results|l\u00f6schen|schlie\u00dfen|sprach\w*|bild\w*|erweiterte?|effacer|fermer|vocale?|avanc\u00e9e?|borrar|cerrar|voz|avanzada|"
                   r"cancella|chiudi|avanzata|limpar|fechar|avan\u00e7ada|jobs?|flights?|hotels?)\b", re.I)
OPENER = re.compile(rf"(?:\W|\b(?:open|show|toggle|expand|site|website|\u00f6ffnen|anzeigen|ouvrir|afficher|la|le|abrir|mostrar|apri|mostra|a|o|the|this|our)\b)*(?:{LOOKS})(?:\W|\b(?:open|button|icon|bar|box|field|toggle|site|website|this|the|our|docs|documentation|products|for|or|jump|to|ctrl|cmd|k|"
                    r"\u00f6ffnen|anzeigen|einblenden|ouvrir|abrir|apri)\b)*|magnif\w+(?: glass)?|lupe|loupe|lupa|lente", re.I)
PRESS = {"Button", "Hyperlink", "SplitButton", "MenuItem"}
WRITES = {"Edit", "ComboBox"}
ORDERS = re.compile(r"\b(?:commands?|befehle?|commandes?|comandos?|comandi|replace|ersetzen)\b", re.I)       # there Enter runs the first one that fits
SENDS = re.compile(r"(?:^|[\W_])(?:chat|message|msg|comment|reply|compose\w*|prompt|ask)(?:$|[\W_])", re.I)
PLAIN = re.compile(r"\W*(?:type|enter|write|start typing)(?: (?:here|something|anything|text|words?|a word|to begin))*\W*", re.I)
ABOUT = re.compile(r"\b(?:numbers?|numero|n\u00famero|nummer|code|title|name|date|query|order)\b", re.I)          # "Item number", "Job title": one thing about something
Found = namedtuple("Found", "box doubt")         # doubt: there is a box that may be it


def middle(row):
    return (row["at"][1] + row["at"][3]) / 2


def beside(rows, box, named=True):
    """The site's own button that starts the search in this box: on the same line, at its right end or behind it."""
    l, t, r, b = box["at"]
    near = [x for x in rows if x["role"] in PRESS and x.get("enabled") is not False and t - 4 <= middle(x) <= b + 4 and l + .5 * (r - l) <= x["at"][0] <= r + 90 and x["at"][2] - x["at"][0] < max(200, r - l)]
    hits = [x for x in near if not ASIDE.search(x["label"]) and (FINDS.search(x["label"]) and len(x["label"].split()) < 5 or not x["label"] and IDS.search(x.get("hint") or "") or not named and re.fullmatch(r"(?i)go|los|ok|ir|vai", x["label"].strip()))]
    return min(hits, key=lambda x: x["at"][0]) if hits else None


def over_table(rows, box):
    """Does a table begin right under this box? Then it most likely only sifts that."""
    l, _, r, b = box["at"]
    return sum(1 for x in rows if x["role"] == "DataItem" and b - 4 <= x["at"][1] <= b + 90 and x["at"][0] < r + 60) > 2


def weigh(rows, box):
    """How surely is this the site's search box: 0 for not at all, None for one that searches something and does not say clearly what."""
    name, hint = " ".join((box["label"] or "").split()), re.sub(r"(?<=[a-z])(?=[A-Z])", "-", box.get("hint") or "")
    lead = FINDS.search(name)
    if LETTER.search(name) and not (re.match(r"(?i)search (?:in )?(?:all |your )?e?-?mails?\b", name)) or not lead and LETTER.search(hint):
        return 0
    if lead and effects.TALKS.search(name[:lead.start()]) or re.search(r"(?i)\bor (?:send|write|ask|type a message)|\b(?:ask|message|reply|comment)\b", name):
        return 0                                # "Message #search-team", "Ask or search": that can send
    if ORDERS.search(name) or not lead and SENDS.search(hint):
        return 0
    if name and not lead and not PLAIN.fullmatch(name) and (not THINGS.search(name) or ABOUT.search(name)):
        return 0                                # "Your query", "First name", "Order number": it says what goes in there, and that is something else, whatever it is called inside or stands before "Search"
    if FILTER.search(f"{name} {hint}"):
        return 0
    if not THINGS.search(name) and (PART.search(name) and lead or PLACE.search(name)) or not name and PLACE.search(hint.replace("-", " ").replace("_", " ")):
        return None if lead else 0
    button = beside(rows, box)
    alone = not any(x is not box and x["role"] in WRITES and abs(middle(x) - middle(box)) < 20 for x in rows)
    sure = 4 * bool(lead) + 3 * bool(IDS.search(hint)) + (3 if alone else 1) * bool(button)
    if sure < 3:
        return 0
    return None if over_table(rows, box) else sure


def nameless(box):
    """Does nothing about this box say what goes in there? Then the magnifier that brought it up does. "Write to us" says it."""
    name, hint = " ".join((box["label"] or "").split()), re.sub(r"(?<=[a-z])(?=[A-Z])", "-", box.get("hint") or "")
    return (not name or bool(PLAIN.fullmatch(name))) and not LETTER.search(hint) and not SENDS.search(hint) and not FILTER.search(hint) and not PLACE.search(re.sub("[-_]", " ", hint))


def ends(rows):
    return min((r["at"][1] for r in rows), default=0), max((r["at"][3] for r in rows), default=0)


def high(rows, row, among=None):
    """Does it stand where sites have their head? among: what ends() says, for whoever asks about many."""
    top, end = among or ends(rows)
    return row["at"][1] - top < max(130, .22 * (min(end, top + 1600) - top))


def site_box(rows, picks=()):
    """The search box of the whole site among what is visible. picks: lists to choose from, such as the departments beside the box, which nobody can type into."""
    rows = [r for r in rows if r.get("at")]
    boxes = [r for r in rows if r["role"] in WRITES and r.get("web", True) and r.get("enabled") is not False and not r.get("is_password") and r["id"] not in picks and r["at"][2] - r["at"][0] > 30]
    weights = [(w, r) for r in boxes for w in [weigh(rows, r)] if w != 0]
    good = sorted(((w, r) for w, r in weights if w), key=lambda x: (-x[0], x[1]["at"][1]))
    if not good:
        return Found(None, bool(weights))
    top = [r for w, r in good if high(rows, r)]
    if len(good) == 1 or len(top) == 1 and good[0][0] - next(w for w, r in good if r is top[0]) < 4:
        return Found(top[0] if top else good[0][1], False)
    if good[0][0] - good[1][0] > 3:
        return Found(good[0][1], False)
    return Found(None, True)


def opener(rows):
    """The magnifier or the link that brings the search box up, if there is exactly one place for it."""
    rows = [r for r in rows if r.get("at")]
    among, boxes = ends(rows), [x for x in rows if x["role"] in WRITES]
    fits = lambda r: OPENER.fullmatch(r["label"].strip()) and not ASIDE.search(r["label"]) if r["label"].strip() else IDS.search(r.get("hint") or "") and "result" not in r["hint"].casefold()
    submits = lambda r: any(abs(middle(x) - middle(r)) < 20 and -20 < r["at"][0] - x["at"][2] < 90 for x in boxes)      # it hands in the box before it
    hits = [r for r in rows if r["role"] in PRESS and r.get("enabled") is not False and high(rows, r, among) and fits(r) and not submits(r)]
    apart = {(r["at"][0] // 60, r["at"][1] // 60) for r in hits}
    return min(hits, key=lambda r: r["role"] != "Button") if len(apart) == 1 else None


KEY = re.compile(r"(?i)q|s|k|kw|query|search\w*|\w*search|suche?|suchbegriff|keywords?|text|term|recherche|buscar?|busqueda|ricerca|pesquisa|zoek\w*")
DOING = re.compile(r"(?i)(?:^|[/._-])(?:send|ask|post|reply|quickreply|message|chat|compose|comment|share|tweet|submit|new|create|add|vote|subscribe|translate|say)(?:$|[/._-])")
WAY = re.compile(r"(?i)search|suche|recherche|buscar?|busqueda|ricerca|cerca|pesquisa|busca|zoek|find|catalogsearch|results?")


def same_site(a, b):
    a, b = (re.sub(r"^www\.", "", (urlsplit(x or "").hostname or "").casefold()) for x in (a, b))
    return bool(a) and a == b


def same_home(a, b):
    """Also search.shop.example for www.shop.example."""
    a, b = ((urlsplit(x or "").hostname or "").casefold().split(".")[-2:] for x in (a, b))
    return bool(a[0]) and a == b


def pattern(rows, url):
    """How this site writes a search as an address, as far as a link on the page or its own address shows it: what goes before the words, and what separates them. Never guessed."""
    home, bare = urlsplit(url), lambda x: re.sub(r"^www\.|:(?:80|443)$", "", x.netloc.casefold())
    seen = [(url, None)] + [(str(r.get("value") or ""), r["label"]) for r in rows if r["role"] == "Hyperlink"]
    for link, label in seen:
        parts = urlsplit(link)
        if parts.scheme not in ("http", "https") or not same_site(link, url) or effects.LEAVES.search(link) or label is not None and (parts.scheme == "http" != home.scheme or "@" in parts.netloc or bare(parts) != bare(home)):
            continue                            # nor without encryption where he has it, with somebody's name in it, or at another door of the same machine
        way = any(WAY.fullmatch(x) for x in re.split(r"[/._-]", unquote(parts.path)))
        for k, v in parse_qsl(parts.query):
            if KEY.fullmatch(k) and re.search(r"[^\W\d_]", v) and (way or label and flat(v) == flat(label) and not (re.fullmatch(r"(?i)text|term", k) or DOING.search(unquote(parts.path)))):
                return f"{parts.scheme}://{parts.netloc}{parts.path}?{k}="
        m = re.fullmatch(r"(.*/(?:search|suche|recherche|buscar|busca|cerca|zoeken))/([^/]+)/?", parts.path)
        if m and not parts.query and label and flat(m[2]) == flat(label):
            return f"{parts.scheme}://{parts.netloc}{m[1]}/"
    return None


def known(url):
    """For the few sites whose search address this program knows anyway."""
    host = (urlsplit(url or "").hostname or "").removeprefix("www.")
    if re.fullmatch(r"[\w-]+(?:\.m)?\.wikipedia\.org", host):
        return f"https://{host}/w/index.php?search="
    return next((x for x in reflex.ENGINES.values() if urlsplit(x).hostname.removeprefix("www.") == host), None)


def filled_in(front, text):
    return front + (quote_plus(text) if front.endswith("=") else quote(text, safe=""))


def public(url):
    """The name of this site for a web search, unless it is one that nobody outside can see."""
    parts = urlsplit(url or "")
    host = (parts.hostname or "").casefold().removeprefix("www.")
    try:
        odd = parts.port not in (None, 80, 443)
    except ValueError:
        odd = True
    if parts.scheme not in ("http", "https") or odd or "." not in host or ":" in host or re.search(r"(?:^|\.)(?:local|localhost|internal|intranet|lan|corp|home|arpa|test|\d+)$", host):
        return None
    return host


# ---- what came of it --------------------------------------------------------------
NOTHING = re.compile(r"\bno (?:(?:search |exact |matching )?(?:results?|matches|hits)\b(?! yet)|(?:products?|items?|articles?|listings?|posts?|pages?)\b.{0,30}\b(?:found|match\w*|for)\b)|(?<![\d.,])0 (?:(?:search )?results?|matches|hits|(?:products?|items?|articles?) (?:found|for)|ergebnisse|treffer|r\u00e9sultats?|resultados?|risultati)\b|"
                     r"\bnothing (?:was |were )?(?:found|match\w*)|\b(?:did|could|can|do)(?: ?not|n['\u2019]t) (?:find|match) (?:any|what|a )|\bkeine (?:passenden )?(?:ergebnisse|treffer|produkte|artikel)\b|\bnichts gefunden|\bleider nichts|\baucun(?:e)? (?:r\u00e9sultat|produit|article|correspondance)|"
                     r"\bsin resultados|\bno (?:hay|se han?|hemos|se) (?:encontr\w+|resultados|obtenido)|\bning\u00fan resultado|\bnessun[ao]? (?:risultat\w|prodott\w|articol\w)|\bnon abbiamo trovato|\bnenhum (?:resultado|produto|artigo)|\bn\u00e3o (?:encontr\w+|h\u00e1 resultados)|\bsem resultados", re.I)
RESULTS = re.compile(r"\bresults?\b|\bmatches\b|\bfound\b|\bsearch(?:ed)?\b|\bergebnisse?\b|\btreffer\b|\bsuche\b|\br\u00e9sultats?\b|\brecherche\b|\bresultados?\b|\bb\u00fasqueda\b|\brisultat[oi]\b|\bricerca\b|\bpesquisa\b", re.I)
TO_PRESS = re.compile(r"\W*(?:search (?!results?)|see |show |view |all |suche nach|alle |rechercher |voir |tous |buscar |ver |todos |cerca |vedi |tutti )", re.I)
BROKEN = re.compile(r"(?:^|\W)(?:404|403|429|50[0234])(?:\W|$)|\bnot found\b|\baccess denied\b|\btoo many requests\b|\bservice unavailable\b|\binternal server error\b|\bbad gateway\b", re.I)
Was = namedtuple("Was", "url title texts")


def flat(text):
    return " ".join(words.clean(str(text or "").replace("_", " ")))


def holds(text, whole):
    """Do his words stand in there, one behind the other?"""
    want = flat(text)
    return bool(want) and f" {want} " in f" {flat(whole)} "


def carrying(text, url):
    """Does this address hold his words?"""
    parts = urlsplit(url or "")
    return any(holds(text, v) for _, v in parse_qsl(parts.query) + parse_qsl(parts.fragment.partition("?")[2] or parts.fragment)) or holds(text, unquote(parts.path)) or holds(text, unquote_plus(parts.fragment))


def before(url, title, rows):
    return Was(url, title, {r["label"] for r in rows if r["role"] == "Text"})


def nothing(rows, was):
    """The site's own words for having nothing, with what stands beside them on that line, or nothing."""
    new = [r for r in rows if r["role"] == "Text" and r["label"] not in was.texts][:1500]           # each is held against all others, and a page can have any number of them
    for r in new:
        beside_it = [x["label"].strip() for x in sorted((x for x in new if x is r or abs(middle(x) - middle(r)) < 8 and len(x["label"]) < 120), key=lambda x: x["at"][0])]
        line = " ".join(dict.fromkeys(x for x in beside_it if not any(x != y and x in y for y in beside_it)))       # a heading is there whole and in its pieces
        if len(r["label"]) < 240 and (NOTHING.search(r["label"]) or len(line) < 240 and NOTHING.search(line)):
            return words.shown(line if len(line) < 200 and len(r["label"].split()) < 5 else r["label"])[:200]        # his words often stand in a piece of their own
    return None


def landed(text, url, title, rows, was):
    """True if the page now shows a search for his words, as far as it says so itself."""
    if url != was.url and carrying(text, url) or title != was.title and holds(text, title):
        return True
    if url != was.url:                          # many shops send "red shoes" on to their own page of that name
        want = {x.removesuffix("s") for x in flat(text).split()}
        if want and want <= {x.removesuffix("s") for x in flat(f"{title} {unquote(urlsplit(url).path)}").split()}:
            return True
    offers = [r["at"] for r in rows if r["role"] in ("ListItem", "Hyperlink", "Button", "MenuItem")][:1500]        # "Search for red shoes" in a list of suggestions, or "All results for red shoes" to press
    new = [r for r in rows if r["role"] == "Text" and r["label"] not in was.texts and len(r["label"]) < 240 and not TO_PRESS.match(r["label"]) and not any(a[0] <= r["at"][0] and a[1] <= r["at"][1] and a[2] >= r["at"][2] and a[3] >= r["at"][3] for a in offers)][:1500]
    return any(RESULTS.search(r["label"]) and (holds(text, r["label"]) or any(x is not r and abs(middle(x) - middle(r)) < 8 and holds(text, x["label"]) for x in new)) for r in new)


def chosen(rows, box, text, had=()):
    """A suggestion under the box that is picked already without him, so that Enter would open that and not search for his words. had: what was there before anything was typed is none."""
    l, _, r, b = box["at"]
    return next((x for x in rows if x["role"] in ("ListItem", "DataItem", "TreeItem", "MenuItem") and x.get("selected") and x["id"] not in had and x["at"][1] >= b - 6 and x["at"][0] < r and x["at"][2] > l and flat(x["label"]) != flat(text)), None)


class Sitesearch:
    DO, WHOLE = {"sitesearch"}, True            # WHOLE: quick() gets his words as they came, because "on this site" and "C++" matter here
    PROMPT = """
    {"do":"sitesearch","text":"red shoes"}     searches the site in front with its own search box, and says so when the site finds nothing"""

    def __init__(self, host):
        self.host, self.where, self.was = host, "", None        # was: the page before the search, to tell what is new

    def check(self):
        self.host.terppilot.check()

    def quick(self, said, window):
        if window is None or not hasattr(window, "tap") or str(getattr(window, "app", "")).casefold() not in reflex.BROWSERS:
            return None
        what = asked_for(said)
        return dict(do="sitesearch", text=what, more=True) if what else None        # more: what to search for has no clear end

    def serve(self, step, window):
        text = words.shown(step.get("text"))[:120]
        if not text:
            raise Trouble("say what to search for")
        if window is None or not hasattr(window, "tap") or str(window.app).casefold() not in reflex.BROWSERS:
            raise Trouble("there is no website in front")
        self.where, self.was, spot = "", None, undo.spot(window)
        try:
            told = self.search(window, text)
        except comtypes.COMError:               # nobody knows how far it got
            raise Trouble("the page went away in the middle")
        undo.went(self.host.terppilot, self.host.desktop, spot)
        return told

    def search(self, page, text):
        page.read()
        if not str(page.url).startswith("http"):
            raise Trouble("no website is open in this tab")
        site, me = (urlsplit(page.url).hostname or "").removeprefix("www."), self.host.terppilot
        self.where = f"{site} for {text}"
        self.human(page)
        if (me.lifted(text, me.spoken, page.text) or me.hidden(text, page.text)) and not self.host.approve(f'Search {site} for "{text}"'):
            raise No(f"search {site}")          # words from the screen that he did not say
        was = self.was = before(page.url, page.title, page.body)
        went = False
        front = known(page.url) or pattern(page.body, page.url)
        address = front and filled_in(front, text)
        if address and disguise.acts(address, me.spoken):
            address = None
        if "wikipedia.org/w/" in (address or ""):
            box = None                          # there the box is drawn anew when it is clicked, and further down it is out of sight
        else:
            found = site_box(page.body, self.picks(page))
            box = found.box or self.opened(page, found)
            if not box and found.doubt and not address:
                raise Unsure("it is not certain which box here searches the whole site")
        if box and secret(box, page):
            box = None
        if box:
            try:
                went = self.enter(page, box, text, was)
            except Stop as e:
                self.check()                    # "stop" is no reason to try another way
                if not address:
                    raise Trouble(str(e))
        if not went and address:
            new = me.carries(address, me.spoken)
            if new and not self.host.approve(f'Open {site} with "{words.shown(" ".join(new))[:200]}" in the address'):
                raise No(f"search {site}")
            self.check()
            page.visit(address)
            went = self.came(page, text, was, 3) or carrying(text, page.url)
        if went:
            return self.ending(page, site, self.was)
        self.human(page)
        if box:
            moved = page.url != was.url
            raise Trouble(f"I searched {site}, but it went to {page.title[:80]!r}, which does not mention {text!r}" if moved else f"I typed {text!r} into the search box of {site}, but no results came up")
        if address:
            raise Trouble(f"{site} did not show results for {text!r}")
        return self.outside(page, text, site)

    # ---- the box ------------------------------------------------------------
    def picks(self, page):
        """The lists among the boxes: they look the same as a box with suggestions, but take no typing."""
        out = set()
        for r in page.body:
            if r["role"] == "ComboBox" and r.get("web"):
                try:
                    if not r["el"].GetCurrentPattern(10014):
                        out.add(r["id"])
                except (comtypes.COMError, AttributeError):
                    out.add(r["id"])
        return out

    def opened(self, page, found):
        """The box that comes up behind the site's magnifier, or nothing."""
        button = None if found.doubt else opener(page.body)
        if not button or button["role"] == "Hyperlink" and str(button.get("value") or "").startswith("http") and not same_home(button["value"], page.url):
            return None                         # a link to somebody else's search: his words are for this site
        had = {r["id"] for r in page.body}
        self.push(page, button)
        end = time.perf_counter() + 4
        while time.perf_counter() < end:
            self.check()
            time.sleep(.08)
            rows, picks = page.steady().body, self.picks(page)
            if box := site_box(rows, picks).box:
                time.sleep(.2)                  # it may still be sliding in
                return page.steady().rows.get(box["id"]) or box
            fresh = [r for r in rows if r["role"] in WRITES and r["id"] not in had | picks and r.get("focused") and not r.get("is_password")]
            if len(fresh) == 1 and nameless(fresh[0]):
                return fresh[0]                 # one without a name that came with the cursor in it, behind a magnifier
        raise Unsure("the search button brought up no box")

    def push(self, page, button):
        """One of the site's buttons, by the same rules as any other press: what needs his yes is asked."""
        what = self.host.terppilot.risk(dict(do="click", id=button["id"]), page)
        if what and not self.host.approve(what):
            raise No(what)
        self.check()
        now = page.steady().rows.get(button["id"])
        if not now or now["label"] != button["label"] or now["role"] == "Hyperlink" and now.get("value") != button.get("value"):
            raise Stop("the search button changed in the last moment")
        page.click(now)

    def enter(self, page, box, text, was):
        """His words in the box in place of what was there, then Enter or the site's own button. Gives whether a search for them came up."""
        self.check()
        had = {r["id"] for r in page.body}
        page.set(box, text)
        time.sleep(.12)                         # its suggestions come now
        live = self.live(page, box)
        if flat(live["value"]) != flat(text) and flat(live["value"]).startswith(flat(text)) and live["focused"]:
            page.key("delete")                  # what the page has written behind his words by itself
            live = self.live(page, box)
        self.holds(live, text)
        button = beside(page.body, live, named=False)
        pressed = False
        if chosen(page.body, live, text, had):
            if button:
                self.push(page, button)
                pressed = True
            else:
                page.key("escape")
                time.sleep(.08)
                live = self.live(page, box)
                self.holds(live, text)
                if chosen(page.body, live, text, had):
                    raise Stop("a suggestion of the site is picked already, and Enter would open that instead")
        self.was = was._replace(texts=was.texts | before("", "", page.body).texts)       # what came up while typing is no result yet
        if not pressed:
            self.check()
            if live["focused"]:
                page.key("enter")
            elif button:                        # never Enter where the cursor is not in the box
                self.push(page, button)
                pressed = True
            else:
                raise Stop("the cursor did not stay in the search box")
        if self.came(page, text, self.was, 2.5):
            return True
        if not pressed and page.url == was.url and not page.loading():
            again = next((r for r in page.body if button and r["id"] == button["id"]), None)
            if again:                           # here Enter does nothing
                self.push(page, again)
                if self.came(page, text, self.was, 4):
                    return True
        if (page.url != was.url or page.loading()) and self.came(page, text, self.was, 3):
            return True
        if page.url == was.url:                 # the same search once more, or a page that finds while one types
            self.was = was
            return any(KEY.fullmatch(k) and flat(v) == flat(text) for k, v in parse_qsl(urlsplit(page.url).query)) or landed(text, page.url, page.title, page.body, was) or bool(nothing(page.body, was))
        return False

    def live(self, page, box):
        """That box as it is now. Some pages put another one in its place as soon as it is used."""
        page.steady()
        now = page.rows.get(box["id"]) or page.cursor()
        if not now or now["role"] not in WRITES:
            raise Stop("the search box went away")
        return now

    def holds(self, live, text):
        if " ".join(str(live["value"]).split()).casefold() != text.casefold():
            raise Stop(f"the search box shows {str(live['value'])[:80]!r} instead of what was typed")

    # ---- what came ------------------------------------------------------------
    def came(self, page, text, was, wait):
        """Wait until the page shows a search for his words, or says that it has nothing."""
        end = time.perf_counter() + wait
        while time.perf_counter() < end:
            self.check()
            try:
                page.steady()
                if landed(text, page.url, page.title, page.body, was) or nothing(page.body, was):
                    return True
            except Stop:                        # the page is just being built
                pass
            time.sleep(.06)
        return False

    def ending(self, page, site, was):          # not "outcome": that name is a sentence for pilot.py, see plainly() there
        """Nothing to say if results are there, else what the site says itself. Asked once the page has come to rest: many say "no results" for a moment while they look."""
        end, last, since = time.perf_counter() + 5, None, time.perf_counter()
        while time.perf_counter() < end:
            self.check()
            try:
                page.steady()
            except Stop:
                continue
            now = page.url, len(page.body)
            if now != last or page.loading():
                last, since = now, time.perf_counter()
            elif time.perf_counter() - since > .4:
                break
            time.sleep(.06)
        self.human(page)
        if BROKEN.search(page.title):
            raise Trouble(f"{site} answered the search with an error: {page.title[:80]!r}")
        if no := nothing(page.body, was):
            return f"{site} says: {no}"
        return None

    def human(self, page):
        if overlay.puzzle(page.body) or overlay.CHECKING.match(page.title or "") or len(page.body) < 25 and any(overlay.HUMAN.search(r["label"]) for r in page.body):
            raise Trouble("the site wants to know first that you are a person, and that is for you to do")

    # ---- without a box --------------------------------------------------------
    def outside(self, page, text, site):
        """This site shows no search. A web search that only gives pages of this site is offered, because his words then go to somebody else."""
        name = public(page.url)
        if not name:
            raise Trouble(f"{site or 'this page'} shows no search box")
        if not self.host.approve(f'Search Google for "{text}", only on {name}, because the site shows no search of its own'):
            raise No(f"search the web for {text!r}")
        self.check()
        now = self.host.terppilot.window = self.host.desktop.go(filled_in(reflex.ENGINES["google"], f"{text} site:{name}"), False, page)
        self.human(now)
        if not carrying(text, now.url):
            raise Trouble("the web search did not come up")
        self.where = f"the web for {text}, only on {name}"
        return None

    # ---- the rest of what an add-on has -----------------------------------------
    def around(self):
        return ""

    def told(self, step):
        return f"Searched {self.where or 'the site'}"

    def stop(self):
        pass                                    # it asks before every move whether he said stop

    def close(self):
        pass
